"""Paint full-atlas PNG overlays into the original masks of a flat RGB template."""
import argparse
from collections import defaultdict
from pathlib import Path

from uv_layers import open_template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("--library", action="append", default=[], type=Path)
    parser.add_argument("--hide", type=int, action="append", default=[], metavar="LAYER")
    parser.add_argument("--paint", nargs=2, action="append", required=True,
                        metavar=("LAYER", "ART.png"), help="Repeat in painting order per layer")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    psd = open_template(args.template, args.library)
    from PIL import Image
    from psd_tools.constants import BlendMode, ColorMode

    if psd.color_mode != ColorMode.RGB or psd.depth != 8:
        parser.error("Use the PSD editor for this template's color mode or bit depth.")
    if args.output.suffix.lower() != ".png":
        parser.error("--output must be a PNG.")
    edits = defaultdict(list)
    for layer_id, art in args.paint:
        try:
            layer_id = int(layer_id)
        except ValueError:
            parser.error(f"Use a layer number from uv_layers.py: {layer_id}")
        art = Path(art)
        if art.resolve() == args.output.resolve():
            parser.error("Output and artwork paths must differ.")
        edits[layer_id].append(art)
    layers = list(psd.descendants())
    hidden = set(args.hide)
    if (hidden | edits.keys()) - set(range(1, len(layers) + 1)):
        parser.error("Unknown layer number. List this template with uv_layers.py.")
    canvas = Image.new("RGBA", psd.size)
    for number, layer in enumerate(layers, 1):
        if number in hidden or not layer.is_visible():
            if number in edits:
                parser.error(f"Paint target {number} ({layer.name}) is hidden.")
            continue
        if layer.name.strip().lower() in {"uv", "uvs", "wireframe", "uv layout"}:
            parser.error(f"Hide the visible guide {layer.name} with --hide {number}.")
        if (layer.kind != "pixel" or layer.blend_mode != BlendMode.NORMAL or layer.clipping
                or layer.has_mask() or layer.has_vector_mask() or layer.has_effects()
                or layer.opacity != 255 or layer.fill_opacity != 255):
            parser.error(f"{layer.name} needs PSD compositing. Save the merged copy in a PSD editor.")
        tile = layer.topil()
        if tile is None:
            parser.error(f"No pixel data for {layer.name}.")
        tile = tile.convert("RGBA")
        if number in edits:
            shape = tile.getchannel("A")
            for art in edits[number]:
                with Image.open(art) as overlay:
                    if overlay.format != "PNG" or overlay.size != psd.size:
                        parser.error(f"{art} must be a PNG on the {psd.size} template canvas.")
                    tile.alpha_composite(overlay.crop(layer.bbox).convert("RGBA"))
            tile.putalpha(shape)
        canvas.alpha_composite(tile, (layer.left, layer.top))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.output)
    print(f"Paint master: {args.output} ({psd.width} x {psd.height})")


if __name__ == "__main__":
    main()
