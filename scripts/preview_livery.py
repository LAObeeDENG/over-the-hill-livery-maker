"""Render a livery on the local game's stock mesh, without exporting game assets."""

import argparse
from importlib.util import find_spec
import os
import sys
import tempfile
from pathlib import Path


def local_transform(node):
    import numpy as np

    q = node.m_LocalRotation
    x, y, z, w = q.x, q.y, q.z, q.w
    rotation = np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - z*w), 2*(x*z + y*w)],
        [2*(x*y + z*w), 1 - 2*(x*x + z*z), 2*(y*z - x*w)],
        [2*(x*z - y*w), 2*(y*z + x*w), 1 - 2*(x*x + y*y)],
    ])
    transform = np.eye(4)
    size, origin = node.m_LocalScale, node.m_LocalPosition
    transform[:3, :3] = rotation @ np.diag([size.x, size.y, size.z])
    transform[:3, 3] = [origin.x, origin.y, origin.z]
    return transform


def stock_cars(game):
    import UnityPy

    directory = game / "over the hill_Data/StreamingAssets/aa/StandaloneWindows64"
    files = sorted(directory.glob("cars_assets_all_*.bundle"))
    if len(files) != 1:
        raise ValueError(f"Expected one stock cars bundle in {directory}, found {len(files)}")
    bundle = UnityPy.load(str(files[0]))
    prefix = "Assets/Prefabs/Cars/Car_"
    return {path[len(prefix):-len(".prefab")]: obj for path, obj in bundle.container.items()
            if path.startswith(prefix) and path.endswith(".prefab")}


def load_parts(prefab):
    import numpy as np
    from UnityPy.helpers.MeshHelper import MeshHandler

    components = prefab.read().m_Component
    root = next(c.component.read() for c in components if c.component.type.name == "Transform")
    geometry = {}
    parts = []

    def visit(node, parent):
        obj = node.m_GameObject.read()
        name = obj.m_Name.lower()
        if "cosmetic" in name:
            return
        world = parent @ local_transform(node)
        if name.endswith("_lod0"):
            # Polyana uses "bodu"; RustOx uses distinct rear-wheel/rear-tyre meshes.
            role = name.rsplit("_", 2)[-2] if name.count("_") >= 2 else ""
            if role in {"body", "bodu"} or role.startswith(("wheel", "tyre")):
                mesh_filter = next(c.component.read() for c in obj.m_Component
                                   if c.component.type.name == "MeshFilter")
                mesh_ref = mesh_filter.m_Mesh
                key = (mesh_ref.file_id, mesh_ref.path_id)
                if key not in geometry:
                    handler = MeshHandler(mesh_ref.read())
                    handler.process()
                    triangles = np.concatenate(handler.get_triangles()).astype(np.int32)
                    geometry[key] = (np.asarray(handler.m_Vertices), np.asarray(handler.m_UV0), triangles)
                vertices, uv, triangles = geometry[key]
                kind = "body" if role in {"body", "bodu"} else role
                if kind == "body" and uv.shape != (len(vertices), 2):
                    raise ValueError(f"Missing or unsupported body UV0 on {obj.m_Name}")
                parts.append((kind, vertices @ world[:3, :3].T + world[:3, 3], uv, triangles))
        for child in node.m_Children:
            visit(child.read(), world)

    visit(root, np.eye(4))
    roles = [part[0] for part in parts]
    if roles.count("body") != 1 or not any(role.startswith("wheel") for role in roles):
        raise ValueError(f"Unrecognized stock LOD0 assembly: {roles}. Inspect this vehicle's prefab.")
    return parts


def frame(parts, texture, view, size, margin):
    """Orthographic z-buffer with interpolated UV0; +Z is vehicle forward."""
    import numpy as np
    from PIL import Image

    def unit(vector):
        return vector / np.linalg.norm(vector)

    width, height = size
    eye = unit(np.array(view, dtype=float))
    right = unit(np.cross(eye, [0., 1., 0.]))
    axes = np.stack((right, -np.cross(right, eye), eye), axis=1)
    projected = [vertices @ axes for _, vertices, _, _ in parts]
    bounds = np.concatenate(projected)
    low, high = bounds.min(axis=0), bounds.max(axis=0)
    scale = margin * min(width/(high[0]-low[0]), height/(high[1]-low[1]))
    center = (low + high) / 2
    pixels = np.full((height, width, 3), (232, 235, 234), dtype=np.uint8)
    depth = np.full((height, width), -np.inf, dtype=np.float32)
    sun = unit(np.array([eye[0]*.5-.15, 1., eye[2]*.5+.25]))

    for (role, vertices, uv, indices), points in zip(parts, projected):
        uses_atlas = role == "body" or (role.startswith("wheel") and uv.shape == (len(vertices), 2))
        points = points - center
        points[:, :2] = points[:, :2] * scale + (width/2, height/2)
        normals = np.cross(vertices[indices[:, 1]] - vertices[indices[:, 0]],
                           vertices[indices[:, 2]] - vertices[indices[:, 0]])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
        normals *= np.where((normals @ eye) >= 0, 1., -1.)[:, None]
        light = .67 + .33 * np.clip(normals @ sun, 0, 1)
        for tri, face, lighting in zip(points[indices], indices, light):
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tri
            left, top = np.maximum([0, 0], np.floor(tri[:, :2].min(axis=0)).astype(int))
            end_x, end_y = np.minimum([width, height], np.ceil(tri[:, :2].max(axis=0)).astype(int)+1)
            determinant = (x1-x0)*(y2-y0) - (x2-x0)*(y1-y0)
            if left >= end_x or top >= end_y or abs(determinant) < 1e-8:
                continue
            sy, sx = np.ogrid[top:end_y, left:end_x]
            a = ((sx+.5-x0)*(y2-y0) - (sy+.5-y0)*(x2-x0)) / determinant
            b = ((sy+.5-y0)*(x1-x0) - (sx+.5-x0)*(y1-y0)) / determinant
            z = z0 + (z1-z0)*a + (z2-z0)*b
            region = depth[top:end_y, left:end_x]
            visible = (a >= -1e-6) & (b >= -1e-6) & (a+b <= 1.000001) & (z > region)
            if not visible.any():
                continue
            region[visible] = z[visible]
            if uses_atlas:
                coords = uv[face]
                mapped = coords[0] + (coords[1]-coords[0])*a[visible, None] + (coords[2]-coords[0])*b[visible, None]
                tx = np.clip((mapped[:, 0]*texture.shape[1]).astype(int), 0, texture.shape[1]-1)
                ty = np.clip(((1.-mapped[:, 1])*texture.shape[0]).astype(int), 0, texture.shape[0]-1)
                colors = texture[ty, tx]
            else:
                colors = np.array((45, 48, 54) if role.startswith("tyre") else (137, 142, 146))
            pixels[top:end_y, left:end_x][visible] = (colors*lighting).astype(np.uint8)
    return Image.fromarray(pixels)


def save_png(image, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        image.save(path, format="PNG")
        os.replace(path, target)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="Over the Hill install directory")
    parser.add_argument("--packages", type=Path, help="Compatible UnityPy, NumPy, Pillow package directory")
    parser.add_argument("--list-vehicles", action="store_true", help="List the actual stock car prefab names")
    parser.add_argument("--vehicle", help="Car prefab name printed by --list-vehicles")
    parser.add_argument("--texture", type=Path, help="Exported vehicle livery PNG")
    parser.add_argument("--output", type=Path, help="Six-view inspection board PNG, outside the game pack")
    parser.add_argument("--icon", type=Path, help="Also render a 512 x 512 garage icon PNG")
    args = parser.parse_args()
    packages = args.packages
    if packages is not None and not packages.is_dir():
        parser.error(f"Package directory does not exist: {packages}")
    if packages is None and not all(find_spec(name) for name in ("UnityPy", "PIL", "numpy")):
        existing = args.game / "mymod/tools/preview/packages"
        if existing.is_dir():
            packages = existing
    if packages is not None:
        sys.path.insert(0, str(packages.resolve()))
    if not args.list_vehicles:
        if not all((args.vehicle, args.texture, args.output)):
            parser.error("Rendering requires --vehicle, --texture and --output")
        paths = [p for p in (args.texture, args.output, args.icon) if p]
        if len({p.resolve() for p in paths}) != len(paths) or any(p.suffix.lower() != ".png" for p in paths):
            parser.error("Use distinct .png paths for the texture, inspection board and icon")

    try:
        cars = stock_cars(args.game)
        if args.list_vehicles:
            print("\n".join(sorted(cars)))
            return
        vehicle = next((key for key in cars if key.casefold() == args.vehicle.casefold()), None)
        if vehicle is None:
            parser.error(f"Unknown vehicle {args.vehicle}. Available: {', '.join(sorted(cars))}")
        parts = load_parts(cars[vehicle])
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        parser.exit(1, f"Could not import the preview runtime ({exc}). See references/preview.md.\n")

    with Image.open(args.texture) as source:
        rgb = np.asarray(source.convert("RGB"))
    shots = [
        ("Left side", (-1, .055, .003), .94),
        ("Right side", (1, .055, -.003), .94),
        ("Front quarter", (-.84, .32, .85), .87),
        ("Rear quarter", (.78, .39, -.85), .87),
        ("Roof", (0, 1, -.01), .9),
        ("Chase distance", (.04, .48, -1), .47),
    ]
    width, height, label_height = 680, 350, 30
    board = Image.new("RGB", (width*2, (height+label_height)*3), "#f7f8f4")
    pens = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=17)
    for i, (label, view, margin) in enumerate(shots):
        left, top = i % 2 * width, i // 2 * (height + label_height)
        pens.text((left+12, top+4), f"{vehicle}   /   {label}", fill="#23333c", font=font)
        board.paste(frame(parts, rgb, view, (width, height), margin), (left, top+label_height))
    save_png(board, args.output)
    if args.icon:
        icon = frame(parts, rgb, (-1, .31, .49), (768, 768), .945)
        save_png(icon.resize((512, 512), Image.Resampling.LANCZOS), args.icon)
    print(f"{vehicle}: {len(parts)} stock mesh instances. Inspection board: {args.output}")


if __name__ == "__main__":
    main()
