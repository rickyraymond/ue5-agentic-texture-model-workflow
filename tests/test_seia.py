import ast
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sensei/scripts"))
import seia


def fixture(path, missing=False):
    """One textured triangle with a flat tangent-space normal and packed G/B."""
    data = bytearray()
    views = []

    def add(blob):
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(blob)))
        data.extend(blob)
        data.extend(b"\0" * (-len(data) % 4))

    add(struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0))
    add(struct.pack("<9f", *([0, 0, 1] * 3)))
    add(struct.pack("<6f", 0, 0, 1, 0, 0, 1))
    for rgb in ((200, 80, 30), (128, 128, 255), (255, 130, 5)):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), rgb).save(buf, "PNG")
        add(buf.getvalue())
    mat = dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)))
    if not missing:
        mat["normalTexture"] = dict(index=1)
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), material=0)])],
               buffers=[dict(byteLength=len(data))], bufferViews=views,
               accessors=[dict(bufferView=i, componentType=5126, count=3, type=t)
                          for i, t in enumerate(["VEC3", "VEC3", "VEC2"])],
               materials=[mat], textures=[dict(source=i) for i in range(3)],
               images=[dict(bufferView=i+3, mimeType="image/png") for i in range(3)])
    doc["accessors"][0].update(min=[0, 0, 0], max=[1, 1, 0])
    meta = json.dumps(doc).encode()
    meta += b" " * (-len(meta) % 4)
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28+len(meta)+len(data), len(meta), b"JSON")
                     + meta + struct.pack("<I4s", len(data), b"BIN\0") + data)


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = self.root / "environments" / "pilot"
        self.cfg = seia.read(ROOT / "sensei/templates/environment/seia.json")
        self.cfg["budget_credits"] = 20
        self.paid = 0
        self.mode = "ok"
        cli = patch.object(seia, "tripo", self.cli)
        cli.start()
        self.addCleanup(cli.stop)

    def cli(self, args):
        if "--dry-run" in args:
            payload = dict(model="v3.1-20260211", face_limit=40000, texture=True, pbr=True)
            return dict(valid=True, model=payload["model"], candidates=1, pending_uploads=[],
                        steps=[dict(name="text-to-model", payload=payload)])
        self.paid += 1
        if self.mode == "timeout":
            raise ValueError("timeout")
        path = Path(args[args.index("-o")+1]) / "mock.glb"
        path.parent.mkdir(parents=True)
        fixture(path, missing=self.mode == "bad")
        return dict(model_file=str(path), task_id="example", credits_consumed=19)

    def job(self, asset="jar", token=None, prompt="tea jar"):
        return seia.transact(self.root, self.env, self.cfg, asset, {"prompt": prompt}, token)

    def ledger(self):
        return seia.read(self.root / ".seia/ledger.json")

    def test_approval_and_budget(self):
        self.cfg["budget_credits"] = 0
        token = self.job()["approval"]
        with self.assertRaisesRegex(ValueError, "budget"):
            self.job(token=token)
        self.cfg["budget_credits"] = 50
        with self.assertRaisesRegex(ValueError, "changed"):
            self.job(token=token)
        self.assertEqual(self.paid, 0)

    def test_actual_charge_and_cross_project_hit(self):
        first = self.job(token=self.job()["approval"])
        self.assertEqual(first["credits"], 19)
        self.assertEqual(first["pbr"]["triangles"], 1)
        self.assertFalse(self.job("vase", prompt="vase")["allowed"])
        self.env = self.env.parent / "alley"
        self.cfg.update(project="blackline", budget_credits=0)
        other = self.job(token=self.job()["approval"])
        self.assertEqual((other["origin"], other["credits"], self.paid), (first["id"], 0, 1))
        self.cfg["license"]["review"] = "restricted"
        self.assertFalse(self.job()["cache_hit"])

    def test_timeout_blocks_duplicate(self):
        self.mode = "timeout"
        with self.assertRaisesRegex(ValueError, "timeout"):
            self.job(token=self.job()["approval"])
        self.assertEqual(seia.usage(self.ledger(), "pilot")["reserved"], 20)
        self.cfg["budget_credits"] = 100
        with self.assertRaisesRegex(ValueError, "pending"):
            self.job("jar2", self.job("jar2")["approval"])
        self.assertEqual(self.paid, 1)

    def test_rejected_pbr_still_billed(self):
        self.mode = "bad"
        with self.assertRaisesRegex(ValueError, "missing normal"):
            self.job(token=self.job()["approval"])
        self.assertEqual(seia.usage(self.ledger(), "pilot")["spent"], 19)
        self.assertFalse(self.job()["cache_hit"])

    def test_local_content_and_integrity(self):
        file = self.root / "sample.glb"
        fixture(file)
        self.cfg.update(provider="local", budget_credits=0, license=dict(source="fixture", terms="test", review="internal"))
        args = (self.root, self.env, self.cfg, "sample", dict(glb=str(file)))
        plan = seia.transact(*args)
        record = seia.transact(*args, approval=plan["approval"])
        renamed = file.with_name("renamed.glb")
        renamed.write_bytes(file.read_bytes())
        self.assertTrue(seia.transact(*args[:3], "copy", dict(glb=str(renamed)))["cache_hit"])
        (self.root / ".seia/cache" / record["key"] / "model.glb").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "corrupt"):
            seia.transact(*args)
        self.assertEqual(self.paid, 0)

    def test_cache_loss_never_upgrades_to_paid(self):
        first = self.job(token=self.job()["approval"])
        self.cfg["budget_credits"] = 100
        plan = self.job("again")
        self.assertEqual(plan["estimated_credits"], 0)
        (self.root / ".seia/cache" / first["key"] / "record.json").unlink()
        with self.assertRaisesRegex(ValueError, "changed"):
            self.job("again", plan["approval"])
        self.assertEqual(self.paid, 1)

    def test_disabled_generation(self):
        self.env.mkdir(parents=True)
        (self.env / "brief.md").write_text("## Settings overrides\n- `use_3d_generation: off`")
        with self.assertRaisesRegex(ValueError, "disabled"):
            self.job(token=self.job()["approval"])
        self.assertEqual(self.paid, 0)

    def test_engine_policy(self):
        path = ROOT / "sensei/templates/environment/scripts/ue/build_assets.py"
        tree = ast.parse(path.read_text(encoding="utf8"))
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                     and n.name in ("wants_nanite", "_translucent_mats", "_disp_mats")]
        scope = dict(NANITE_MODE="dense", NANITE_MIN_FACES=20000,
                     MAN=dict(materials=[dict(name="window", kind="glass"),
                                         dict(name="wall", kind="opaque", params={"disp_tex": True})]))
        exec(compile(tree, str(path), "exec"), scope)
        wants = scope["wants_nanite"]
        self.assertFalse(wants(dict(faces=30000, materials=["window"])))
        self.assertTrue(wants(dict(faces=1, materials=["wall"])))
        self.assertTrue(wants(dict(faces=30000)))
        self.assertFalse(wants(dict(faces=30)))


if __name__ == "__main__":
    unittest.main()
