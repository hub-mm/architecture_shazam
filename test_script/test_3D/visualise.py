# ./test_script/test_3D/visualise.py
import trimesh

mesh = trimesh.load("meshy_out/01989aaf-5c26-7b5f-8884-c645b2a2c6b1_preview.glb")
mesh.show()
