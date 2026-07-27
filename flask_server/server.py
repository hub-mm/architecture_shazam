# ./flask_server/server.py
import secrets
import traceback
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import request, jsonify, send_from_directory, abort, url_for
from flask_login import login_user, login_required, current_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from flask_server import app
from flask_server.models import (
    db,
    User,
    GeneratedImage,
    GeneratedModel,
    Analysis,
    Prompt,
    RenderTask,
)

@app.route("/static/images/<path:filename>")
@login_required
def serve_generated_image(filename):
    folder = Path(__file__).parent / "static" / "images"
    full_path = folder / filename
    owned = GeneratedImage.query.filter_by(
        user_id=current_user.id, filename=filename
    ).first()
    if not owned or not full_path.is_file():
        return abort(404)
    return send_from_directory(str(folder), filename)


@app.route("/static/models/<path:filename>")
@login_required
def serve_generated_model(filename):
    folder = Path(__file__).parent / "static" / "models"
    full_path = folder / filename
    owned = GeneratedModel.query.filter_by(
        user_id=current_user.id, filename=filename
    ).first()
    if not owned or not full_path.is_file():
        return abort(404)
    return send_from_directory(str(folder), filename)


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify(error="Missing fields"), 400
    if len(username) > 64 or len(email) > 120:
        return jsonify(error="Username or email is too long"), 400
    if "@" not in email:
        return jsonify(error="Invalid email address"), 400
    if len(password) < 8:
        return jsonify(error="Password must be at least 8 characters"), 400
    if User.query.filter_by(username=username).first():
        return jsonify(error="Username already exists"), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="Email already registered"), 400

    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Username or email already registered"), 409

    return jsonify(status="ok"), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify(error="Username and Password are required"), 400

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify(error="Invalid Username or Password"), 401

    login_user(user)
    return jsonify(status="ok", user={"id": user.id, "username": user.username}), 200


@app.route("/api/me")
def whoami():
    if not current_user.is_authenticated:
        return jsonify(user=None), 200
    return jsonify(user={"id": current_user.id, "username": current_user.username}), 200


@app.route("/api/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return jsonify(status="ok"), 200


@app.route("/api/track_snippet", methods=["POST"])
@login_required
def track_snippet():
    from flask_server.modules.helpers import get_spotify_search, get_itunes_search

    data = request.get_json() or {}
    song_name = data.get("songName", "").strip()
    if not song_name:
        return jsonify(error="Must provide a song name"), 400

    try:
        info_spotify = get_spotify_search(song_name)
        if not info_spotify.get("error") and info_spotify.get("preview_url"):
            return jsonify(info_spotify), 200
    except Exception:
        app.logger.info("Spotify lookup unavailable; trying iTunes", exc_info=True)

    try:
        info_itunes = get_itunes_search(song_name)
        if info_itunes:
            return jsonify(info_itunes), 200
    except Exception:
        app.logger.exception("iTunes lookup failed")

    return jsonify(error="No snippet found on Spotify or iTunes"), 404


@app.route("/api/analyse", methods=["POST"])
@login_required
def analyse():
    tmp_path = None
    try:
        import librosa

        from flask_server.modules.helpers import (
            get_features,
            get_song,
            get_origin,
            get_genres,
            get_instruments,
        )

        f = request.files.get("file")
        if not f:
            return jsonify(error="No file"), 400

        # Optional metadata (used when search + download preview)
        title = (request.form.get("title") or "").strip()
        artist = (request.form.get("artist") or "").strip()
        album = (request.form.get("album") or "").strip() or None
        release = (request.form.get("release") or "").strip() or None

        # Save to a temp file
        ext = Path(f.filename or "").suffix.lower() or ".mp3"
        allowed_extensions = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav"}
        if ext not in allowed_extensions:
            return jsonify(error="Unsupported audio format"), 400

        safe_name = (
            secure_filename(title) + ext if title else secure_filename(f.filename)
        )
        tmp = NamedTemporaryFile(suffix=Path(safe_name).suffix, delete=False)
        tmp_path = Path(tmp.name)
        tmp.close()
        f.save(tmp_path)

        # Audio features
        y, sr = librosa.load(tmp_path, sr=16_000, mono=True)
        features = get_features(y, sr)

        # If caller did not supply song info, try auto
        if not title or not artist:
            song_info = get_song(str(tmp_path))
            title = song_info.get("title") or title or Path(safe_name).stem
            artist = (song_info.get("artists") or ["—"])[0]
            album = song_info.get("album") or album
            release = song_info.get("release") or release

        genres = get_genres(str(tmp_path), {"title": title, "artists": [artist]})
        instruments = get_instruments(y, sr)
        origin = get_origin(artist) if artist else ("—", "—")

        # Save the analysis
        analysis = Analysis(
            user_id=current_user.id,
            title=title,
            artist=artist,
            album=album,
            release=release,
            features=features,
            genres=genres,
            instruments=instruments,
            origin=origin,
        )
        db.session.add(analysis)
        db.session.commit()

        return jsonify(analysisId=analysis.id), 200

    except Exception:
        app.logger.exception("analyse failed")
        return jsonify(error="Audio analysis failed"), 500
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


# Could refactor into helpers - not priority
@app.route("/api/describe", methods=["POST"])
@login_required
def describe():
    try:
        from flask_server.modules.generators.description_generation import (
            GenerateLLMDescription,
        )

        data = request.get_json(silent=True) or {}
        analysis_id = data.get("analysisId")
        if not analysis_id:
            return jsonify(error="Missing analysisId"), 400

        # Ensure row belongs to user
        analysis = (
            db.session.query(Analysis)
            .filter(Analysis.id == analysis_id, Analysis.user_id == current_user.id)
            .first()
        )
        if not analysis:
            return jsonify(error="Invalid analysisId"), 400

        building_type = (data.get("building_type") or "house").strip().lower()
        ALLOWED = {"house", "skyscraper", "apartments"}
        if building_type not in ALLOWED:
            return (
                jsonify(
                    error=f"Invalid building_type. Allowed: {', '.join(sorted(ALLOWED))}"
                ),
                400,
            )

        # LLM settings
        llm_name = "deepseek-r1:14b"
        temperature = 1.0
        max_tokens = 10_000

        # Generate concept text
        llm = GenerateLLMDescription(
            llm=llm_name, temperature=temperature, max_tokens=max_tokens
        )
        raw = llm.generate_description(
            features=analysis.features,
            genre_tags=analysis.genres,
            instrument_tags=analysis.instruments,
            song_info=(
                {"title": analysis.title, "artists": [analysis.artist]}
                if analysis.title and analysis.artist
                else None
            ),
            origin=analysis.origin,
            building_type=building_type,
        )

        # Save Prompt
        prompt = Prompt(
            analysis_id=analysis.id,
            building_type=building_type,
            llm=llm_name,
            temperature=temperature,
            max_tokens=max_tokens,
            raw_prompt=raw,
        )
        db.session.add(prompt)
        db.session.commit()

        return jsonify(promptId=prompt.id, building_type=building_type), 200

    except Exception:
        app.logger.exception("describe failed")
        return jsonify(error="Description generation failed"), 500


@app.route("/api/render", methods=["POST"])
@login_required
def render_image_or_model():
    try:
        data = request.get_json() or {}
        prompt_id = data.get("promptId")
        action = (data.get("action") or "image").strip().lower()
        seed = data.get("seed")
        steps = data.get("steps")
        freeze_value = data.get("freeze", False)
        freeze = (
            freeze_value
            if isinstance(freeze_value, bool)
            else str(freeze_value).lower() in {"1", "true", "yes"}
        )
        override_sdxl = data.get("sdxl_prompt")

        if action not in {"image", "model"}:
            return jsonify(error="Invalid action"), 400

        try:
            seed = int(seed) if seed is not None else None
            steps = int(steps) if steps is not None else None
        except (TypeError, ValueError):
            return jsonify(error="seed and steps must be integers"), 400

        if steps is not None and not 1 <= steps <= 100:
            return jsonify(error="steps must be between 1 and 100"), 400
        if seed is not None and not 0 <= seed <= 2**32 - 1:
            return jsonify(error="seed must be between 0 and 4294967295"), 400
        if seed is None:
            seed = secrets.randbits(32)
        if override_sdxl is not None:
            if not isinstance(override_sdxl, str) or not override_sdxl.strip():
                return jsonify(error="sdxl_prompt must be a non-empty string"), 400
            if len(override_sdxl) > 4_000:
                return jsonify(error="sdxl_prompt is too long"), 400
            override_sdxl = override_sdxl.strip()

        # Join prompt -> analysis (validate owner)
        prompt = (
            db.session.query(Prompt)
            .join(Analysis, Prompt.analysis_id == Analysis.id)
            .filter(Prompt.id == prompt_id, Analysis.user_id == current_user.id)
            .first()
        )
        if not prompt:
            return jsonify(error="Invalid promptId"), 400

        # helper: fetch last succeeded prompt for this promptId/action
        def latest_cached_prompt(pid: int, act: str) -> str | None:
            return (
                db.session.query(RenderTask.sdxl_prompt)
                .filter(
                    RenderTask.prompt_id == pid,
                    RenderTask.action == act,
                    RenderTask.status == "SUCCEEDED",
                    RenderTask.sdxl_prompt.isnot(None),
                    RenderTask.sdxl_prompt != "",
                )
                .order_by(RenderTask.id.desc())
                .limit(1)
                .scalar()
            )

        # Create a RenderTask record
        task = RenderTask(
            prompt_id=prompt.id,
            action=action,
            status="RUNNING",
            seed=seed,
        )
        db.session.add(task)
        db.session.commit()

        from flask_server.modules.generators.description_generation import (
            GenerateLLMDescription,
        )

        llm_sum = GenerateLLMDescription(
            llm=prompt.llm, temperature=0.1, max_tokens=10_000
        )

        # ----- IMAGE PATH -----
        if action == "image":
            from flask_server.modules.generators.image_generation import GenerateImage

            # Decide prompt: override > frozen cache > generate new
            if override_sdxl:
                sdxl_prompt = override_sdxl
            elif freeze:
                sdxl_prompt = latest_cached_prompt(
                    prompt.id, "image"
                ) or llm_sum.summarise_for_image(raw_description=prompt.raw_prompt)
            else:
                sdxl_prompt = llm_sum.summarise_for_image(
                    raw_description=prompt.raw_prompt
                )

            task.sdxl_prompt = sdxl_prompt
            task.inference_steps = int(steps or 10)
            db.session.commit()

            gen = GenerateImage(
                llm=prompt.llm,
                song_name=(prompt.analysis.title or "Untitled"),
                img_prompt=sdxl_prompt,
                num_inference_steps=task.inference_steps,
                seed=seed,
            )
            image_path = gen.save_image()
            gen.save_metadata(
                audio_tags=prompt.analysis.features,
                genre_tags=prompt.analysis.genres,
                instrument_tags=prompt.analysis.instruments,
                llm_description=prompt.raw_prompt,
                sdxl_prompt=sdxl_prompt,
            )

            with open(image_path, "rb") as f:
                blob = f.read()

            image_row = GeneratedImage(
                user_id=current_user.id,
                filename=Path(image_path).name,
                mime_type="image/png",
                data=blob,
            )
            db.session.add(image_row)

            task.status = "SUCCEEDED"
            task.output_filename = image_row.filename
            task.completed_at = datetime.utcnow()
            db.session.commit()

            url = url_for(
                "serve_generated_image", filename=image_row.filename, _external=False
            )
            return (
                jsonify(
                    {
                        "type": action,
                        "id": image_row.id,
                        "filename": image_row.filename,
                        "url": url,
                        "steps": task.inference_steps,
                        "seed": seed,
                        "sdxl_prompt": sdxl_prompt,
                        "prompt_id": prompt.id,
                        "frozen": bool(freeze or override_sdxl),
                    }
                ),
                200,
            )

        # ----- MODEL PATH -----
        elif action == "model":
            from flask_server.modules.services.meshy_service import MeshyService

            if override_sdxl:
                model_prompt = override_sdxl
            elif freeze:
                model_prompt = latest_cached_prompt(
                    prompt.id, "model"
                ) or llm_sum.summarise_for_3d(raw_description=prompt.raw_prompt)
            else:
                model_prompt = llm_sum.summarise_for_3d(
                    raw_description=prompt.raw_prompt
                )

            task.sdxl_prompt = model_prompt
            db.session.commit()

            try:
                meshy = MeshyService()
                saved = meshy.preview_then_texture(
                    prompt=model_prompt,
                    name_hint=prompt.analysis.title or "Model",
                    preview_kwargs={"seed": seed} if seed is not None else None,
                )
                mesh_rel = saved.get("relative")
                if not mesh_rel:
                    raise RuntimeError("Mesh generation failed (no file)")

                abs_path = Path(__file__).parent / "static" / mesh_rel
                with open(abs_path, "rb") as f:
                    blob = f.read()

                model_row = GeneratedModel(
                    user_id=current_user.id,
                    filename=Path(mesh_rel).name,
                    mime_type="model/gltf-binary",
                    data=blob,
                )
                db.session.add(model_row)

                task.status = "SUCCEEDED"
                task.output_filename = model_row.filename
                task.completed_at = datetime.utcnow()
                db.session.commit()

                url = url_for(
                    "serve_generated_model", filename=model_row.filename, _external=False
                )
                return (
                    jsonify(
                        {
                            "type": action,
                            "id": model_row.id,
                            "filename": model_row.filename,
                            "url": url,
                            "sdxl_prompt": model_prompt,
                            "seed": seed,
                            "prompt_id": prompt.id,
                            "frozen": bool(freeze or override_sdxl),
                        }
                    ),
                    200,
                )

            except Exception:
                traceback.print_exc()
                from flask_server.modules.generators.model_generation import Generate3d

                gen3d = Generate3d(prompt=model_prompt, seed=seed)
                mesh_rel = gen3d.save_meshes(prompt.analysis.title or "Model")
                if not mesh_rel:
                    task.status = "FAILED"
                    task.error = "Mesh generation failed"
                    task.completed_at = datetime.utcnow()
                    db.session.commit()
                    return jsonify(error="Mesh generation failed"), 500

                abs_path = Path(__file__).parent / "static" / mesh_rel
                with open(abs_path, "rb") as f:
                    blob = f.read()

                model_row = GeneratedModel(
                    user_id=current_user.id,
                    filename=Path(mesh_rel).name,
                    mime_type="model/obj",
                    data=blob,
                )
                db.session.add(model_row)

                task.status = "SUCCEEDED"
                task.output_filename = model_row.filename
                task.completed_at = datetime.utcnow()
                db.session.commit()

                url = url_for(
                    "serve_generated_model", filename=model_row.filename, _external=False
                )
                return (
                    jsonify(
                        {
                            "type": action,
                            "id": model_row.id,
                            "filename": model_row.filename,
                            "url": url,
                            "sdxl_prompt": model_prompt,
                            "seed": seed,
                            "prompt_id": prompt.id,
                            "frozen": bool(freeze or override_sdxl),
                        }
                    ),
                    200,
                )

    except Exception as e:
        app.logger.exception("render failed")
        try:
            if "task" in locals():
                task.status = "FAILED"
                task.error = str(e)
                task.completed_at = datetime.utcnow()
                db.session.commit()
        except Exception:
            pass
        return jsonify(error="Render failed"), 500


@app.route("/api/my_images", methods=["GET"])
@login_required
def list_images():
    imgs = GeneratedImage.query.filter_by(user_id=current_user.id).all()
    load_imgs = []
    for img in imgs:
        url = url_for("serve_generated_image", filename=img.filename, _external=False)
        load_imgs.append({"id": img.id, "filename": img.filename, "url": url})
    load_imgs.reverse()

    return jsonify(images=load_imgs), 200


@app.route("/api/my_models", methods=["GET"])
@login_required
def list_models():
    imgs = GeneratedModel.query.filter_by(user_id=current_user.id).all()
    load_models = []
    for model in imgs:
        url = url_for("serve_generated_model", filename=model.filename, _external=False)
        load_models.append({"id": model.id, "filename": model.filename, "url": url})
    load_models.reverse()

    return jsonify(models=load_models), 200


@app.route("/api/image", methods=["GET"])
@login_required
def view_image():
    last_img = (
        GeneratedImage.query.filter_by(user_id=current_user.id)
        .order_by(GeneratedImage.id.desc())
        .first()
    )

    if not last_img:
        return jsonify(error="No images found"), 404

    url = url_for("serve_generated_image", filename=last_img.filename, _external=False)
    return jsonify({"id": last_img.id, "filename": last_img.filename, "url": url}), 200


@app.route("/api/models", methods=["GET"])
@login_required
def view_model():
    last_model = (
        GeneratedModel.query.filter_by(user_id=current_user.id)
        .order_by(GeneratedModel.id.desc())
        .first()
    )

    if not last_model:
        return jsonify(error="No model found"), 404

    url = url_for(
        "serve_generated_model", filename=last_model.filename, _external=False
    )
    return (
        jsonify({"id": last_model.id, "filename": last_model.filename, "url": url}),
        200,
    )


@app.route("/api/images/<int:image_id>", methods=["DELETE"])
@login_required
def delete_image(image_id):
    img = GeneratedImage.query.filter_by(user_id=current_user.id, id=image_id).first()

    if not img:
        return jsonify(error="Image not found"), 404

    filename = img.filename
    db.session.delete(img)
    db.session.commit()

    image_path = Path(__file__).parent / "static" / "images" / filename
    image_path.unlink(missing_ok=True)
    metadata_path = image_path.with_name(f"metadata_{image_path.stem}.json")
    metadata_path.unlink(missing_ok=True)
    return jsonify(status="ok"), 200


@app.route("/api/models/<int:model_id>", methods=["DELETE"])
@login_required
def delete_model(model_id):
    m = GeneratedModel.query.filter_by(user_id=current_user.id, id=model_id).first()
    if not m:
        return jsonify(error="Model not found"), 404
    filename = m.filename
    db.session.delete(m)
    db.session.commit()

    model_path = Path(__file__).parent / "static" / "models" / filename
    model_path.unlink(missing_ok=True)
    return jsonify(status="ok"), 200


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_react(path):
    return send_from_directory(app.static_folder, "index.html")
