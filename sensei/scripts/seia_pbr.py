"""Validate static, self-contained metallic/roughness GLBs before Blender intake."""
import io
import json
import struct
from pathlib import Path

from PIL import Image


def item(table, index, label):
    if type(index) is not int or not 0 <= index < len(table):
        raise ValueError(f"missing or invalid {label}")
    return table[index]


def validate(path):
    try:
        return inspect_glb(path)
    except (struct.error, KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"malformed GLB: {exc}") from exc


def inspect_glb(path):
    with Path(path).open("rb") as f:
        magic, version, size = struct.unpack("<4sII", f.read(12))
        if (magic, version, size) != (b"glTF", 2, Path(path).stat().st_size):
            raise ValueError("expected GLB 2.0 with correct length")
        n, kind = struct.unpack("<I4s", f.read(8))
        if kind != b"JSON" or n > size:
            raise ValueError("invalid GLB JSON chunk")
        doc = json.loads(f.read(n))
        n, kind = struct.unpack("<I4s", f.read(8))
        buffers = doc.get("buffers", [])
        if (kind != b"BIN\0" or f.tell() + n != size or len(buffers) != 1
                or "uri" in buffers[0] or not 0 <= n - buffers[0]["byteLength"] <= 3
                or any("uri" in image for image in doc.get("images", []))):
            raise ValueError("expected a self-contained GLB with embedded maps")
        offset = f.tell()
        textures = {}
        materials = {}
        triangles = 0
        for mesh in doc.get("meshes", []):
            for primitive in mesh["primitives"]:
                attrs = primitive["attributes"]
                if primitive.get("mode", 4) != 4 or "NORMAL" not in attrs:
                    raise ValueError("expected triangles with vertex normals")
                pos = item(doc["accessors"], attrs.get("POSITION"), "position accessor")
                count = item(doc["accessors"], primitive["indices"], "index accessor")["count"] if "indices" in primitive else pos["count"]
                if count <= 0 or count % 3:
                    raise ValueError("invalid triangle count")
                triangles += count // 3
                index = primitive.get("material")
                mat = item(doc.get("materials", []), index, "primitive material")
                pbr = mat.get("pbrMetallicRoughness", {})
                if "KHR_materials_unlit" in mat.get("extensions", {}):
                    raise ValueError("unlit material")
                maps = {}
                for role, ref in (("base_color", pbr.get("baseColorTexture")),
                                  ("normal", mat.get("normalTexture")),
                                  ("roughness_G_metallic_B", pbr.get("metallicRoughnessTexture"))):
                    if not ref:
                        raise ValueError(f"material {index} missing {role} texture")
                    uv = ref.get("texCoord", 0)
                    accessor = item(doc["accessors"], attrs.get(f"TEXCOORD_{uv}"), "UV accessor")
                    if accessor["count"] != pos["count"] or accessor["type"] != "VEC2":
                        raise ValueError("invalid UVs")
                    tex = item(doc["textures"], ref.get("index"), "texture")
                    src = tex.get("source")
                    image = item(doc["images"], src, "image")
                    if src not in textures:
                        view = item(doc["bufferViews"], image.get("bufferView"), "image view")
                        start, length = view.get("byteOffset", 0), view["byteLength"]
                        if view["buffer"] != 0 or start < 0 or length <= 0 or start + length > buffers[0]["byteLength"]:
                            raise ValueError("map outside buffer")
                        f.seek(offset + start)
                        with Image.open(io.BytesIO(f.read(length))) as im:
                            if im.format not in ("JPEG", "PNG") or im.mode not in ("RGB", "RGBA"):
                                raise ValueError("expected RGB(A) JPEG or PNG maps")
                            if Image.MIME[im.format] != image["mimeType"]:
                                raise ValueError("map encoding mismatch")
                            im.load()
                            textures[src] = list(im.size)
                    maps[role] = dict(image=src, size=textures[src], uv=uv, srgb=role == "base_color")
                if len({m["image"] for m in maps.values()}) != 3:
                    raise ValueError("base, normal and packed data must be separate")
                materials[str(index)] = dict(maps=maps, alpha=mat.get("alphaMode", "OPAQUE"))
        if not triangles:
            raise ValueError("empty mesh")
        return dict(triangles=triangles, materials=materials,
                    ue_normal="flip green once at UE import",
                    nanite_candidate=all(m["alpha"] in ("OPAQUE", "MASK") for m in materials.values()))
