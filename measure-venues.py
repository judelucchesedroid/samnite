"""Read-only evidence check for the Samnite essay. Python 3, standard library.

Run python3 measure-venues.py [path-to-pacha-booth] on the source Mac.
The December 2026 reference indexes count files, including repeats, equipment,
crowds, photographs and film stills. They do not log model calls. The Pacha
estimate is from reference/_check_geometry/report.md, using five frames from
https://www.youtube.com/watch?v=gO124Yb-47g and an assumed height of 175 cm.

The surface areas below use exported geometry in blender/out. These are
individual model surfaces at their native scale. Some continue under raised
structures. They are neither measured real estate nor walkable areas.
"""

import hashlib
import json
from pathlib import Path
import struct
import sys
from urllib.parse import urlsplit


def references(root):
    indexes = sorted(root.rglob("index.jsonl"))
    rows = {}
    for index in indexes:
        for line in index.read_text().splitlines():
            row = json.loads(line)
            path = Path(row["file"])
            if path in rows or path.suffix.lower() != ".jpg":
                raise ValueError(path)
            data = (root / path).read_bytes()
            rows[path] = (hashlib.sha256(data).digest(), urlsplit(row["page"]).hostname)
    print(f"{len(indexes)} indexes in reference/")
    booth = {"booth_now", "booth_front_video", "booth_behind_dj", "room_architecture"}
    for label, folders in [("All topics", None), ("Pacha booth and room", booth),
                           ("Amnesia", {"amnesia"}), ("Destino", {"destino"})]:
        selected = [r for p, r in rows.items() if not folders or p.parts[0] in folders]
        unique = len({digest for digest, _ in selected})
        youtube = sum(host == "www.youtube.com" for _, host in selected)
        print(f"{label}: {len(selected):,} JPGs, {unique:,} byte-distinct, {youtube} citing YouTube")
    solve = (root / "_check_geometry/solver_output.txt").read_text().splitlines()
    print(next(line for line in solve if line.startswith("nobs ")))
    print(f"Pacha booth estimate from report.md (680 × 290 cm): {680 * 290 / 2.54**2:,.0f} in²")


def surface(path, material, height):
    """Sum upward horizontal triangles at a local glTF Y level, in metres."""
    raw = path.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4sIIII", raw)
    if (magic, version, size, kind) != (b"glTF", 2, len(raw), 0x4E4F534A):
        raise ValueError(path)
    doc = json.loads(raw[20:20 + length])
    binary = memoryview(raw)[28 + length:]
    if len(doc["nodes"]) != 1 or {"scale", "matrix", "rotation"} & doc["nodes"][0].keys():
        raise ValueError(f"Check node transforms for {path}")

    def read(index):
        acc = doc["accessors"][index]
        view = doc["bufferViews"][acc["bufferView"]]
        fmt = {5123: "<H", 5125: "<I", 5126: "<3f"}[acc["componentType"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", struct.calcsize(fmt))
        return [struct.unpack_from(fmt, binary, start + i * stride) for i in range(acc["count"])]

    area, count = 0.0, 0
    for prim in doc["meshes"][0]["primitives"]:
        if doc["materials"][prim["material"]]["name"] != material:
            continue
        if prim.get("mode", 4) != 4:
            raise ValueError(f"Expected triangles in {path}")
        points = read(prim["attributes"]["POSITION"])
        indices = [i for (i,) in read(prim["indices"])]
        for k in range(0, len(indices), 3):
            a, b, c = (points[i] for i in indices[k:k + 3])
            level = a[1] if height is None else height
            if any(abs(p[1] - level) > 0.00001 for p in (a, b, c)):
                continue
            twice = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])
            if twice > 0:
                area += twice / 2
                count += 1
    if not count:
        raise ValueError(f"Missing {material} surface at {height} in {path}")
    return area, count


def models(out):
    print("Selected surfaces in the exported models")
    for label, model, material, level in [
        ("Cherry main slab", "room2/RoomFloor", "Floor", -0.48),
        ("Cherry booth floor", "room2/RoomFloor", "BoothFloor", 0),
        ("Magnesia base slab", "amnesia/ShellFloor", "FugueFloor", -0.70),
        ("Desatino main pool water", "wyrd/SitePool", "WyrdWater", -0.09),
        ("MLTVRS concrete floor", "orrery/HallFloor", "OrreryHallFloor", -1.20),
        ("Jolid Atkins main screed", "atkins/AtkinsShell", "AtkinsScreed", -0.62),
        ("Santa Mar Santa terrace slab", "santa/SantaTerraces", "SantaFloor", -0.85),
    ]:
        area, _ = surface(out / (model + ".glb"), material, level)
        print(f"{label}: {area:,.4f} m², {area / 0.0254**2:,.0f} in²")
    # blender/motley/garden.py builds one quad per board in YardDeck().
    # Each quad becomes two triangles. The three meshes share a unit scale.
    parts = [surface(out / f"motley/YardDeck{part}.glb", "MotleyYardDeck", None)
             for part in ("Near", "Far", "Bar")]
    area, triangles = map(sum, zip(*parts))
    print(f"CD-01 deck: {triangles // 2:,} planks, {area:,.4f} m², {area / 0.0254**2:,.0f} in²")


if __name__ == "__main__":
    project = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home() / "AI DEV WORK/pacha-booth"
    references(project / "reference")
    models(project / "blender/out")
