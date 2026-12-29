"""glTF 2.0 export for characters (mesh, skeleton joints, skin weights, materials)."""

import json
import struct
from pathlib import Path
from typing import Any, Dict, List

from .character import CharacterDef, assemble_rest_mesh
from .math3d import inverse

_FLOAT = 5126
_UINT = 5125
_UBYTE = 5121
_ARRAY_BUFFER = 34962
_ELEMENT_ARRAY_BUFFER = 34963


def _pad4(data: bytes) -> bytes:
    extra = (-len(data)) % 4
    return data + (b"\x00" * extra)


def export_gltf(defn: CharacterDef, out_path: str, seg: int = 12) -> str:
    """Write `<out_path>.gltf` + `<out_path>.bin` and return the .gltf path."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    assembled = assemble_rest_mesh(defn, seg=seg)
    mesh = assembled.as_mesh()
    normals = mesh.vertex_normals()

    bin_parts: List[bytes] = []
    offset = 0
    buffer_views: List[dict[str, Any]] = []
    accessors: List[dict[str, Any]] = []

    def add_view(data: bytes, target: int | None = None) -> int:
        nonlocal offset
        padded = _pad4(data)
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            view["target"] = target
        buffer_views.append(view)
        bin_parts.append(padded)
        offset += len(padded)
        return len(buffer_views) - 1

    n_verts = len(assembled.vertices)
    # POSITION
    pos_bytes = b"".join(struct.pack("<3f", float(v[0]), float(v[1]), float(v[2])) for v in assembled.vertices)
    pos_view = add_view(pos_bytes, _ARRAY_BUFFER)
    accessors.append({
        "bufferView": pos_view, "componentType": _FLOAT, "count": n_verts, "type": "VEC3",
        "min": [min(v[i] for v in assembled.vertices) for i in range(3)],
        "max": [max(v[i] for v in assembled.vertices) for i in range(3)],
    })
    pos_acc = 0
    # NORMAL
    nrm_bytes = b"".join(struct.pack("<3f", float(n[0]), float(n[1]), float(n[2])) for n in normals)
    nrm_view = add_view(nrm_bytes, _ARRAY_BUFFER)
    accessors.append({"bufferView": nrm_view, "componentType": _FLOAT, "count": n_verts, "type": "VEC3"})
    nrm_acc = 1
    # JOINTS_0 / WEIGHTS_0
    bone_names = list(defn.skeleton.order())
    bone_index = {name: i for i, name in enumerate(bone_names)}
    joint_bytes = b"".join(struct.pack("<4B", bone_index.get(assembled.vertex_bone[i], 0), 0, 0, 0)
                           for i in range(n_verts))
    jnt_view = add_view(joint_bytes, _ARRAY_BUFFER)
    accessors.append({"bufferView": jnt_view, "componentType": _UBYTE, "count": n_verts, "type": "VEC4"})
    jnt_acc = 2
    weight_bytes = b"".join(struct.pack("<4f", 1.0, 0.0, 0.0, 0.0) for _ in range(n_verts))
    wgt_view = add_view(weight_bytes, _ARRAY_BUFFER)
    accessors.append({"bufferView": wgt_view, "componentType": _FLOAT, "count": n_verts, "type": "VEC4"})
    wgt_acc = 3

    material_names: List[str] = []
    for name in assembled.face_materials:
        if name not in material_names:
            material_names.append(name)
    mat_index = {name: i for i, name in enumerate(material_names)}
    mat_by_name: Dict[str, dict[str, Any]] = {}
    for name in material_names:
        material = defn.materials.get(name)
        rgb = material.rgb() if material is not None else (0.8, 0.8, 0.8)
        mat_by_name[name] = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [rgb[0], rgb[1], rgb[2], 1.0],
                "metallicFactor": float(getattr(material, "metallic", 0.0) if material else 0.0),
                "roughnessFactor": float(getattr(material, "roughness", 0.85) if material else 0.85),
            },
        }

    primitives: List[dict[str, Any]] = []
    for name in material_names:
        indices: List[int] = []
        for fi, face in enumerate(assembled.faces):
            if assembled.face_materials[fi] != name:
                continue
            for k in range(1, len(face) - 1):
                indices.extend((face[0], face[k], face[k + 1]))
        if not indices:
            continue
        idx_bytes = struct.pack(f"<{len(indices)}I", *indices)
        idx_view = add_view(idx_bytes, _ELEMENT_ARRAY_BUFFER)
        accessors.append({"bufferView": idx_view, "componentType": _UINT, "count": len(indices), "type": "SCALAR"})
        idx_acc = len(accessors) - 1
        primitives.append({
            "attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc, "JOINTS_0": jnt_acc, "WEIGHTS_0": wgt_acc},
            "indices": idx_acc,
            "material": mat_index[name],
            "mode": 4,
        })

    # Inverse bind matrices: column-major 4x4 for each joint.
    rest = defn.skeleton.rest_world()
    ibm_bytes = b""
    for name in bone_names:
        inv = inverse(rest[name])
        # Our matrices are row-major: element (r, c) = inv[r*4 + c]. glTF wants column-major.
        col_major = [inv[r * 4 + c] for c in range(4) for r in range(4)]
        ibm_bytes += struct.pack("<16f", *[float(x) for x in col_major])
    ibm_view = add_view(ibm_bytes)
    accessors.append({"bufferView": ibm_view, "componentType": _FLOAT, "count": len(bone_names), "type": "MAT4"})
    ibm_acc = len(accessors) - 1

    # Nodes: 0 = character mesh node, 1..N = joints.
    children: Dict[str, List[str]] = {name: [] for name in bone_names}
    for name in bone_names:
        bone = defn.skeleton.by_name[name]
        if bone.parent is not None:
            children[bone.parent].append(bone.name)
    nodes: List[dict[str, Any]] = [{"name": defn.name, "mesh": 0, "skin": 0}]
    joint_node_index = {name: 1 + i for i, name in enumerate(bone_names)}
    for name in bone_names:
        bone = defn.skeleton.by_name[name]
        node: dict[str, Any] = {"name": name}
        if bone.parent is not None:
            parent = defn.skeleton.by_name[bone.parent]
            node["translation"] = [bone.head[0] - parent.head[0], bone.head[1] - parent.head[1], bone.head[2] - parent.head[2]]
        else:
            node["translation"] = [bone.head[0], bone.head[1], bone.head[2]]
        kids = children.get(name) or []
        if kids:
            node["children"] = [joint_node_index[k] for k in kids]
        nodes.append(node)
    root_joints = [joint_node_index[name] for name in bone_names if defn.skeleton.by_name[name].parent is None]

    gltf = {
        "asset": {"version": "2.0", "generator": "pvse.studio3d"},
        "scene": 0,
        "scenes": [{"nodes": [0] + root_joints}],
        "nodes": nodes,
        "meshes": [{"name": defn.id or defn.name, "primitives": primitives}],
        "skins": [{"joints": [joint_node_index[n] for n in bone_names], "inverseBindMatrices": ibm_acc, "skeleton": root_joints[0]}],
        "materials": [mat_by_name[name] for name in material_names],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"uri": out.with_suffix(".bin").name, "byteLength": offset}],
    }
    out.write_text(json.dumps(gltf, indent=2), encoding="utf-8")
    out.with_suffix(".bin").write_bytes(b"".join(bin_parts))
    return str(out)
