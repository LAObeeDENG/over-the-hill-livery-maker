"""Build flat over the hill livery packs and locate a Steam profile for local testing."""

import argparse
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import zipfile


def image_name(value):
    # The original project's flat-pack convention also keeps archive paths portable.
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:png|jpe?g)", value, re.I):
        raise ValueError(f"Expected a flat PNG/JPEG filename, got {value!r}")
    return value


def car_id(value):
    if not isinstance(value, str) or not value or any(ch.isspace() for ch in value):
        raise ValueError("Use the car ID without spaces from section 7 of the official livery guide")
    return value


def init_pack(args):
    entry = {"car": car_id(args.car), "name": args.name, "texture": image_name(args.texture)}
    if args.icon:
        entry["icon"] = image_name(args.icon)
    if not args.name.strip():
        raise ValueError("Supply a display name")
    args.pack.mkdir(parents=True, exist_ok=True)
    with (args.pack / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"liveries": [entry]}, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


@contextmanager
def atomic_output(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temporary = Path(f.name)
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def export_texture(args):
    from PIL import Image, ImageCms, PngImagePlugin

    if args.output.suffix.lower() != ".png" or args.size < 1:
        raise ValueError("Specify a PNG output file and a positive output long edge in pixels")
    if args.output.resolve() in (args.art.resolve(), args.template.resolve()):
        raise ValueError("Keep the editable artwork and official template separate from the export")
    with Image.open(args.template) as template, Image.open(args.art) as art:
        if art.size != template.size:
            raise ValueError(f"Artwork {art.size} does not match the template canvas {template.size}")
        if art.mode not in ("RGB", "RGBA", "P"):
            raise ValueError("Convert the artwork to sRGB RGB/RGBA before exporting")
        if art.info.get("icc_profile"):
            profile = ImageCms.ImageCmsProfile(io.BytesIO(art.info["icc_profile"]))
            if "srgb" not in profile.profile.profile_description.casefold():
                raise ValueError("Convert the source ICC profile to sRGB in your editor before exporting")
        # Read the saved Photoshop composite, not a freshly re-composited PSD layer stack.
        texture = art.convert("RGBA")
    if texture.getchannel("A").getextrema() != (255, 255):
        raise ValueError("This paint workflow expects an opaque ground; inspect the composite alpha")
    width, height = texture.size
    size = tuple(max(1, round(v * args.size / max(width, height))) for v in (width, height))
    filter_mode = Image.Resampling.NEAREST if args.filter == "pixel" else Image.Resampling.LANCZOS
    texture = texture.resize(size, filter_mode)
    # Input is authored in sRGB, as in export_livery.py. Do not relabel wide-gamut art.
    texture.info.clear()
    info = PngImagePlugin.PngInfo()
    info.add(b"sRGB", b"\x00")
    with atomic_output(args.output) as temporary:
        texture.save(temporary, format="PNG", pnginfo=info)
    print(f"Exported {size[0]} x {size[1]} sRGB RGBA: {args.output}")


def pack_files(root, expected_car=None):
    from PIL import Image

    manifest = root / "manifest.json"
    if set(root.rglob("manifest.json")) != {manifest} or manifest.resolve().parent != root.resolve():
        raise ValueError(f"Expected a single manifest.json at the pack root: {root}")
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    entries = data.get("liveries") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest.json needs a nonempty liveries array")
    files = {"manifest.json": manifest}
    pairs = set()
    for entry in entries:
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) and entry[k].strip()
                                                  for k in ("car", "name", "texture")):
            raise ValueError("Each livery needs car, name and texture")
        car = car_id(entry["car"])
        if expected_car is not None and car.casefold() != car_id(expected_car).casefold():
            raise ValueError(f"Expected vehicle ID {expected_car!r}, found {car!r}")
        pair = (car.casefold(), entry["texture"].casefold())
        if pair in pairs:
            raise ValueError(f"Duplicate livery entry: {car} / {entry['texture']}")
        pairs.add(pair)
        images = [entry["texture"]]
        if entry.get("icon"):
            images.append(entry["icon"])
        for name in images:
            path = root / image_name(name)
            if name.casefold() in files:
                if files[name.casefold()].name != name:
                    raise ValueError(f"Conflicting filename case: {name}")
                continue
            if path.resolve().parent != root.resolve() or not path.is_file():
                raise ValueError(f"Missing or external file: {path}")
            with Image.open(path) as image:
                expected = "PNG" if path.suffix.lower() == ".png" else "JPEG"
                if image.format != expected:
                    raise ValueError(f"File extension does not match {image.format}: {name}")
                image.load()
                print(f"{name}: {image.width} x {image.height}, {image.mode}")
            files[name.casefold()] = path
    return list(files.values())


def make_zip(args, files):
    if args.output.suffix.lower() != ".zip":
        raise ValueError("Supply a .zip output filename")
    with atomic_output(args.output) as temporary:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.name)
        with zipfile.ZipFile(temporary) as archive:
            if archive.namelist() != [p.name for p in files] or archive.testzip() is not None:
                raise ValueError("ZIP contents or CRC failed verification")
    print(f"Packed: {args.output}")


def local_liveries(explicit, game_data):
    override = explicit or os.environ.get("OTH_LOCAL_LIVERIES")
    if override:
        return Path(override).expanduser().resolve()
    base = game_data or Path.home() / "AppData/LocalLow/Funselektor/over the hill"
    steam = base / "Steam"
    marker = "[PROFILE] Profile & Save path selected:"
    for log_name in ("Player.log", "Player-prev.log"):
        log = base / log_name
        if log.is_file():
            with log.open(encoding="utf-8-sig", errors="replace") as stream:
                selected = None
                for line in stream:
                    if marker in line:
                        selected = re.search(r"[/\\]Steam[/\\](\d+)[/\\]?\s*$", line)
            if selected and (steam / selected[1]).is_dir():
                return (steam / selected[1] / "LocalLiveries").resolve()
    candidates = [p for p in steam.iterdir() if p.is_dir() and p.name.isdecimal()] if steam.is_dir() else []
    if len(candidates) == 1:
        return (candidates[0] / "LocalLiveries").resolve()
    raise ValueError("Could not identify one Steam profile. Launch the intended profile or set --local-liveries.")


def install(files, root, local):
    # Only replace files owned by this manifest. Staging in the same directory permits atomic renames.
    destination = local / root.resolve().name
    if not destination.name or destination.resolve().parent != local or destination.is_symlink():
        raise ValueError(f"Invalid install destination: {destination}")
    if destination.resolve() == root.resolve():
        print(f"Already in the local library: {destination}")
        return
    destination.mkdir(parents=True, exist_ok=True)
    lock = destination / ".livery-install-lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"Install already in progress or interrupted; inspect {lock} before retrying") from None
    changed = []
    backup = lock / "previous"
    backup.mkdir()
    try:
        for path in files:
            target = destination / path.name
            if (target.exists() and not target.is_file()) or target.is_symlink():
                raise ValueError(f"Refusing to replace special file: {target}")
            # A game refresh must never discover a second manifest in staging or backups.
            shutil.copyfile(path, lock / (path.name + ".part"))
            if target.is_file():
                shutil.copyfile(target, backup / (path.name + ".bak"))
        try:
            # The game only sees complete files; switch the manifest after both images.
            for path in [*files[1:], files[0]]:
                os.replace(lock / (path.name + ".part"), destination / path.name)
                changed.append(path.name)
        except OSError:
            while changed:
                name = changed[-1]
                previous = backup / (name + ".bak")
                if previous.is_file():
                    os.replace(previous, destination / name)
                else:
                    (destination / name).unlink(missing_ok=True)
                changed.pop()
            raise
        changed.clear()
    finally:
        # If rollback itself failed, leave the backups and lock as recovery evidence.
        if not changed:
            shutil.rmtree(lock)
    print(f"Installed: {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("init", help="create a single-livery manifest in a new pack")
    new.add_argument("pack", type=Path)
    new.add_argument("--car", required=True)
    new.add_argument("--name", required=True)
    new.add_argument("--texture", default="body.png")
    new.add_argument("--icon", default="icon.png", help="pass an empty string to omit the icon")
    export = sub.add_parser("export", help="export the saved sRGB PSD/PNG composite")
    export.add_argument("art", type=Path)
    export.add_argument("--template", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--size", type=int, default=2048, help="long edge of the export in pixels")
    export.add_argument("--filter", choices=("pixel", "smooth"), default="smooth")
    check = sub.add_parser("check")
    pack = sub.add_parser("pack")
    pack.add_argument("--output", type=Path, required=True)
    locate = sub.add_parser("locate", help="print the local library without writing to it")
    deploy = sub.add_parser("install")
    for cmd in (check, pack, deploy):
        cmd.add_argument("pack", type=Path)
        cmd.add_argument("--car", help="require this vehicle ID (case-insensitive)")
    for cmd in (locate, deploy):
        cmd.add_argument("--local-liveries", type=Path, help="override LocalLiveries directory")
        cmd.add_argument("--game-data", type=Path, help="override the game save root containing Steam/ and Player.log")
    args = parser.parse_args()
    if args.command == "init":
        init_pack(args)
    elif args.command == "export":
        export_texture(args)
    elif args.command == "locate":
        print(local_liveries(args.local_liveries, args.game_data))
    else:
        files = pack_files(args.pack, args.car)
        if args.command == "pack":
            make_zip(args, files)
        elif args.command == "install":
            install(files, args.pack, local_liveries(args.local_liveries, args.game_data))
        else:
            print(f"Checked {len(files)} release files")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, ImportError) as error:
        sys.exit(str(error))
