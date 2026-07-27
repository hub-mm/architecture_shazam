import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path


os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key"

from flask_server import app, db
from flask_server.models import GeneratedImage, User


class ApiTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.context = app.app_context()
        self.context.push()
        db.create_all()
        self.client = app.test_client()
        self.asset_paths = []

    def tearDown(self):
        for path in self.asset_paths:
            path.unlink(missing_ok=True)
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def register(self, username, email, password="password123"):
        return self.client.post(
            "/api/register",
            json={"username": username, "email": email, "password": password},
        )

    def login(self, username, password="password123"):
        return self.client.post(
            "/api/login",
            json={"username": username, "password": password},
        )

    def test_authentication_lifecycle_and_api_unauthorised_response(self):
        response = self.client.get("/api/my_images")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"error": "Authentication required"})

        self.assertEqual(
            self.register("alice", "ALICE@example.com").status_code,
            201,
        )
        self.assertEqual(self.login("alice").status_code, 200)
        self.assertEqual(
            self.client.get("/api/me").get_json()["user"]["username"],
            "alice",
        )
        self.assertEqual(self.client.post("/api/logout").status_code, 200)
        self.assertIsNone(self.client.get("/api/me").get_json()["user"])

    def test_registration_validation_and_cross_origin_writes(self):
        response = self.register("alice", "alice@example.com", "short")
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            "/api/register",
            json={
                "username": "alice",
                "email": "alice@example.com",
                "password": "password123",
            },
            headers={"Origin": "https://attacker.example"},
        )
        self.assertEqual(response.status_code, 403)

    def test_generated_images_are_only_visible_to_the_owner(self):
        self.register("alice", "alice@example.com")
        self.register("bob", "bob@example.com")

        alice = db.session.query(User).filter_by(username="alice").one()
        filename = f"test_{uuid.uuid4().hex}.png"
        image_path = Path(__file__).parents[1] / "flask_server/static/images" / filename
        image_path.write_bytes(b"\x89PNG\r\n\x1a\n")
        self.asset_paths.append(image_path)

        db.session.add(
            GeneratedImage(
                user_id=alice.id,
                filename=filename,
                mime_type="image/png",
                data=b"\x89PNG\r\n\x1a\n",
            )
        )
        db.session.commit()

        self.login("alice")
        response = self.client.get(f"/static/images/{filename}")
        self.assertEqual(response.status_code, 200)
        response.close()
        self.client.post("/api/logout")

        self.login("bob")
        self.assertEqual(
            self.client.get(f"/static/images/{filename}").status_code,
            404,
        )

    def test_render_parameters_are_validated_before_work_starts(self):
        self.register("alice", "alice@example.com")
        self.login("alice")

        response = self.client.post(
            "/api/render",
            json={"promptId": 1, "action": "video"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "Invalid action")

        response = self.client.post(
            "/api/render",
            json={"promptId": 1, "action": "image", "steps": 0},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("between 1 and 100", response.get_json()["error"])


class MigrationTests(unittest.TestCase):
    def test_fresh_database_contains_every_application_table(self):
        project_root = Path(__file__).parents[1]
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "fresh.sqlite"
            environment = os.environ.copy()
            environment.update(
                {
                    "DATABASE_URL": f"sqlite:///{database_path}",
                    "FLASK_SKIP_ROUTES": "1",
                    "SECRET_KEY": "migration-test-secret",
                }
            )
            result = subprocess.run(
                [sys.executable, "-m", "flask", "db", "upgrade"],
                cwd=project_root,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            with sqlite3.connect(database_path) as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                analysis_columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(analyses)")
                }

            self.assertTrue(
                {
                    "users",
                    "generated_images",
                    "generated_models",
                    "analyses",
                    "prompts",
                    "render_tasks",
                }.issubset(tables)
            )
            self.assertNotIn("audio_path", analysis_columns)


if __name__ == "__main__":
    unittest.main()
