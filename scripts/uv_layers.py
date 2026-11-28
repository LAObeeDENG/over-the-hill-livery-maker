"""Inspect a local PSD and optionally export one pixel layer in atlas coordinates."""
import argparse
from pathlib import Path
import sys


def open_template(path, libraries):
    sys.path[:0] = [str(folder.resolve(strict=True)) for folder in libraries]
    try:
        from psd_tools import PSDImage
    except ImportError as exc:
        raise SystemExit(f"PSD inspection requires compatible psd-tools and Pillow: {exc}")
    return PSDImage.open(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("psd", type=Path)
    parser.add_argument("--library", action="append", type=Path, default=[],
                        help="Dependency directory, repeat in import priority order")
    parser.add_argument("--layer", type=int, help="1-based number from this PSD's layer list")
    parser.add_argument("--output", type=Path, help="Full-canvas PNG for local layout work")
    parser.add_argument("--alpha", action="store_true", help="Export the raw pixel alpha as grayscale")
    args = parser.parse_args()
    if (args.layer is None) != (args.output is None) or (args.alpha and args.layer is None):
        parser.error("Use --layer and --output together; --alpha also needs a layer.")
    if args.output and args.output.suffix.lower() != ".png":
        parser.error("Choose a PNG output separate from the PSD.")
    psd = open_template(args.psd, args.library)
    from PIL import Image
    layers = list(psd.descendants())
    if args.layer is None:
        print(f"{psd.width} x {psd.height}  {args.psd.name}")
        for i, layer in enumerate(layers, 1):
            visibility = "shown" if layer.is_visible() else "hidden"
            print(f"{i:3}  {visibility:6}  {layer.kind:10}  {layer.bbox}  {layer.name}")
        return

    if not 1 <= args.layer <= len(layers):
        parser.error("Choose a layer number from the listing.")
    layer = layers[args.layer - 1]
    if layer.kind != "pixel":
        parser.error(f"{layer.name} is a {layer.kind} layer. Choose a pixel layer or use a PSD editor.")
    pixels = layer.topil()
    if pixels is None:
        parser.error(f"No raster pixels in {layer.name}.")
    canvas = Image.new("RGBA", psd.size)
    canvas.paste(pixels.convert("RGBA"), (layer.left, layer.top))
    if args.alpha:
        canvas = canvas.getchannel("A")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.output)
    print(f"{layer.name} -> {args.output} ({canvas.width} x {canvas.height})")


if __name__ == "__main__":
    main()
