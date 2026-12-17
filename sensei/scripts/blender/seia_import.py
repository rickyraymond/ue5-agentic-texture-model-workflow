"""Run in Blender's Python console with the environment .blend open."""
import hashlib
import json
import re
from pathlib import Path

import bpy

from generated_intake import intake


def import_asset(asset, metres, axis="max", tier_px=2048, rot_z_deg=0):
    if not bpy.data.filepath or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", asset):
        raise ValueError("save an environment blend and use a valid asset ID")
    if metres <= 0 or axis not in ("max", "x", "y", "z"):
        raise ValueError("supply a positive size and max, x, y or z")
    env = Path(bpy.data.filepath).parent.parent
    folder = env / "generated" / asset
    record = json.loads((folder / "record.json").read_text(encoding="utf8"))
    model = folder / "model.glb"
    if (record["status"] != "ready" or record["asset"] != asset or record["environment"] != env.name
            or hashlib.sha256(model.read_bytes()).hexdigest() != record["sha256"]):
        raise ValueError("asset identity, status or hash mismatch")
    prefix = env.name.replace("-", "_")
    name = f"{prefix}_gen_{asset}_v01"
    if bpy.data.objects.get(name) or (env / "textures" / asset).exists():
        raise ValueError(f"version {asset} before importing again")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(model))
    added = set(bpy.data.objects) - before
    meshes = [o for o in added if o.type == "MESH"]
    if len(meshes) != 1 or any(o.type != "EMPTY" for o in added - set(meshes)):
        for obj in added:
            bpy.data.objects.remove(obj, do_unlink=True)
        raise ValueError("expected a single static prop, stage multipart GLBs manually")
    raw = meshes[0]
    world = raw.matrix_world.copy()
    raw.parent = None
    raw.matrix_world = world
    for obj in added - {raw}:
        bpy.data.objects.remove(obj, do_unlink=True)
    raw["seia_job"] = record["id"]
    raw["seia_provenance"] = json.dumps({k: record.get(k) for k in
                                        ("id", "origin", "project", "environment", "provider",
                                         "model", "task_id", "sha256", "license")})
    raw["seia_license_review"] = record["license"]["review"]
    report = intake(raw, asset, prefix, size=(axis, metres), tier_px=tier_px,
                    tri_budget=record["face_limit"], rot_z_deg=rot_z_deg)
    report["job"] = record["id"]
    (folder / "intake.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report
