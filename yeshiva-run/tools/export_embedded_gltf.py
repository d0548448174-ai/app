#!/usr/bin/env python3
"""Turn a GLB into one self-contained glTF JSON text file with embedded buffers."""
import base64
import json
import sys
from pathlib import Path

import trimesh


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: export_embedded_gltf.py input.glb output.gltf.txt")
    source = Path(sys.argv[1])
    destination = Path(sys.argv[2])
    scene = trimesh.load(source, force="scene")
    exported = scene.export(file_type="gltf")
    model_data = exported.get("model.gltf")
    if model_data is None:
        raise RuntimeError("Trimesh did not create model.gltf")
    model = json.loads(model_data.decode("utf-8") if isinstance(model_data, bytes) else model_data)

    for buffer in model.get("buffers", []):
        uri = buffer.get("uri")
        if not uri:
            continue
        data = exported.get(uri)
        if data is None:
            raise RuntimeError(f"Missing GLTF buffer: {uri}")
        buffer["uri"] = "data:application/octet-stream;base64," + base64.b64encode(data).decode("ascii")

    if not model.get("buffers") or not all(
        item.get("uri", "").startswith("data:") for item in model["buffers"]
    ):
        raise RuntimeError("GLTF is not fully self-contained")

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(model, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    # Read it back to catch malformed or incomplete text output.
    check = json.loads(destination.read_text(encoding="utf-8"))
    if check.get("asset", {}).get("version") != "2.0":
        raise RuntimeError("Output is not a valid glTF 2.0 document")
    print(f"Created {destination} ({destination.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
