#!/usr/bin/env python3
"""Generate an N-frame wiggly paint animation from a PNG image.

Usage example:
    python wiggly_paint.py --input input.png --output-dir out --frames 4

This script intentionally keeps dependencies minimal (Pillow only).
"""

from __future__ import annotations

import argparse
import math
import random
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

MeshQuad = tuple[float, float, float, float, float, float, float, float]
MeshEntry = tuple[tuple[int, int, int, int], MeshQuad]


@dataclass(frozen=True)
class WiggleSettings:
    amplitude: float
    cell_size: int
    shift: int
    rotate_deg: float
    quantize_colors: int


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _clamp_point(x: float, y: float, width: int, height: int) -> tuple[float, float]:
    return (
        _clamp(x, 0.0, width - 1.0),
        _clamp(y, 0.0, height - 1.0),
    )


def _pad_with_edge(image: Image.Image, pad: int) -> Image.Image:
    """Pad image by replicating nearest border pixels (clamp-to-edge)."""
    if pad <= 0:
        return image

    width, height = image.size
    padded = Image.new(image.mode, (width + 2 * pad, height + 2 * pad))
    padded.paste(image, (pad, pad))

    # Edge strips
    top = image.crop((0, 0, width, 1)).resize((width, pad), Image.Resampling.NEAREST)
    bottom = image.crop((0, height - 1, width, height)).resize((width, pad), Image.Resampling.NEAREST)
    left = image.crop((0, 0, 1, height)).resize((pad, height), Image.Resampling.NEAREST)
    right = image.crop((width - 1, 0, width, height)).resize((pad, height), Image.Resampling.NEAREST)

    padded.paste(top, (pad, 0))
    padded.paste(bottom, (pad, pad + height))
    padded.paste(left, (0, pad))
    padded.paste(right, (pad + width, pad))

    # Corner blocks
    tl = image.crop((0, 0, 1, 1)).resize((pad, pad), Image.Resampling.NEAREST)
    tr = image.crop((width - 1, 0, width, 1)).resize((pad, pad), Image.Resampling.NEAREST)
    bl = image.crop((0, height - 1, 1, height)).resize((pad, pad), Image.Resampling.NEAREST)
    br = image.crop((width - 1, height - 1, width, height)).resize((pad, pad), Image.Resampling.NEAREST)

    padded.paste(tl, (0, 0))
    padded.paste(tr, (pad + width, 0))
    padded.paste(bl, (0, pad + height))
    padded.paste(br, (pad + width, pad + height))
    return padded


def _shift_with_clamped_edges(image: Image.Image, dx: int, dy: int) -> Image.Image:
    """Shift image without wrap-around by sampling outside with nearest edge colors."""
    if dx == 0 and dy == 0:
        return image

    pad = max(abs(dx), abs(dy))
    extended = _pad_with_edge(image, pad)
    left = pad - dx
    top = pad - dy
    return extended.crop((left, top, left + image.width, top + image.height))


def _vertex_rng(seed: int, gx: int, gy: int) -> random.Random:
    """Create a deterministic RNG per grid vertex."""
    mix = seed ^ (gx * 73856093) ^ (gy * 19349663)
    return random.Random(mix)


def _build_vertex_offsets(
    cols: int,
    rows: int,
    amplitude: float,
    frame_index: int,
    total_frames: int,
    seed: int,
) -> list[list[tuple[float, float]]]:
    """Create smoothly varying per-vertex offsets for one frame."""
    offsets: list[list[tuple[float, float]]] = []
    phase = 2.0 * math.pi * (frame_index / max(1, total_frames))

    for gy in range(rows + 1):
        row: list[tuple[float, float]] = []
        for gx in range(cols + 1):
            vrng = _vertex_rng(seed, gx, gy)
            theta_x = vrng.uniform(0.0, 2.0 * math.pi)
            theta_y = vrng.uniform(0.0, 2.0 * math.pi)
            speed = vrng.uniform(0.85, 1.35)

            phase_t = phase * speed

            # Mix two sinusoidal components for a hand-drawn wobble look.
            dx = amplitude * (0.65 * math.sin(phase_t + theta_x) + 0.35 * math.sin(2.0 * phase_t + theta_y))
            dy = amplitude * (0.65 * math.cos(phase_t + theta_y) + 0.35 * math.cos(2.0 * phase_t + theta_x))
            row.append((dx, dy))
        offsets.append(row)

    return offsets


def _build_mesh(
    width: int,
    height: int,
    cell_size: int,
    amplitude: float,
    frame_index: int,
    total_frames: int,
    seed: int,
) -> list[MeshEntry]:
    """Build a PIL MESH transform list for a smooth displacement warp."""
    cols = max(1, math.ceil(width / cell_size))
    rows = max(1, math.ceil(height / cell_size))
    step_x = width / cols
    step_y = height / rows

    offsets = _build_vertex_offsets(cols, rows, amplitude, frame_index, total_frames, seed)

    mesh: list[MeshEntry] = []

    for gy in range(rows):
        for gx in range(cols):
            x0 = int(round(gx * step_x))
            y0 = int(round(gy * step_y))
            x1 = int(round((gx + 1) * step_x))
            y1 = int(round((gy + 1) * step_y))

            # Destination rectangle in output image.
            bbox = (x0, y0, x1, y1)

            # Source quad corners (UL, LL, LR, UR) for this destination cell.
            ul = _clamp_point(gx * step_x + offsets[gy][gx][0], gy * step_y + offsets[gy][gx][1], width, height)
            ll = _clamp_point(gx * step_x + offsets[gy + 1][gx][0], (gy + 1) * step_y + offsets[gy + 1][gx][1], width, height)
            lr = _clamp_point(
                (gx + 1) * step_x + offsets[gy + 1][gx + 1][0],
                (gy + 1) * step_y + offsets[gy + 1][gx + 1][1],
                width,
                height,
            )
            ur = _clamp_point((gx + 1) * step_x + offsets[gy][gx + 1][0], gy * step_y + offsets[gy][gx + 1][1], width, height)

            quad: MeshQuad = (ul[0], ul[1], ll[0], ll[1], lr[0], lr[1], ur[0], ur[1])
            mesh.append((bbox, quad))

    return mesh


def _apply_wiggle(
    image: Image.Image,
    frame_index: int,
    total_frames: int,
    seed: int,
    settings: WiggleSettings,
) -> Image.Image:
    """Apply mesh warp + tiny transform jitter for one animation frame."""
    width, height = image.size

    # Use a replicated edge border so out-of-image samples pick nearest boundary color.
    diagonal_pad = int(math.ceil((math.hypot(width, height) - min(width, height)) * 0.5))
    work_pad = max(2, diagonal_pad + int(math.ceil(settings.amplitude)) + settings.shift + 2)
    working = _pad_with_edge(image, work_pad)
    work_width, work_height = working.size

    mesh = _build_mesh(
        width=work_width,
        height=work_height,
        cell_size=settings.cell_size,
        amplitude=settings.amplitude,
        frame_index=frame_index,
        total_frames=total_frames,
        seed=seed,
    )

    warped = working.transform(working.size, Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)

    # Extra global micro-jitter to avoid a too-uniform procedural look.
    jitter_rng = random.Random(seed + frame_index * 7901)
    if settings.shift > 0:
        dx = jitter_rng.randint(-settings.shift, settings.shift)
        dy = jitter_rng.randint(-settings.shift, settings.shift)
        warped = _shift_with_clamped_edges(warped, dx, dy)

    if settings.rotate_deg > 0.0:
        angle = jitter_rng.uniform(-settings.rotate_deg, settings.rotate_deg)
        warped = warped.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)

    return warped.crop((work_pad, work_pad, work_pad + width, work_pad + height))


def _quantize_frame(frame: Image.Image, quantize_colors: int) -> Image.Image:
    if quantize_colors <= 0:
        return frame
    return frame.convert("RGB").quantize(colors=quantize_colors, method=Image.Quantize.MEDIANCUT).convert("RGBA")


def _render_frames(
    source: Image.Image,
    output_dir: Path,
    stem: str,
    frame_count: int,
    seed: int,
    settings: WiggleSettings,
) -> list[Image.Image]:
    output_dir.mkdir(parents=True, exist_ok=True)
    frame_images: list[Image.Image] = []

    for i in range(frame_count):
        frame = _apply_wiggle(
            image=source,
            frame_index=i,
            total_frames=frame_count,
            seed=seed,
            settings=settings,
        )
        frame = _quantize_frame(frame, settings.quantize_colors)

        out_file = output_dir / f"{stem}_{i:03d}.png"
        frame.save(out_file)
        frame_images.append(frame)

    return frame_images


def _save_gif_preview(frames: list[Image.Image], gif_path: Path, duration_seconds: float) -> None:
    if not frames:
        return

    duration_ms = max(1, int(round(duration_seconds * 1000.0)))
    rgb_frames = [frame.convert("RGB") for frame in frames]

    # Build one palette from all frames, then quantize each frame against it.
    w, h = rgb_frames[0].size
    count = len(rgb_frames)
    cols = max(1, int(math.ceil(math.sqrt(count))))
    rows = int(math.ceil(count / cols))
    contact_sheet = Image.new("RGB", (w * cols, h * rows))
    for i, frame in enumerate(rgb_frames):
        x = (i % cols) * w
        y = (i // cols) * h
        contact_sheet.paste(frame, (x, y))

    global_palette_image = contact_sheet.quantize(
        colors=256,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    global_palette = global_palette_image.getpalette() or []
    if len(global_palette) > 768:
        global_palette = global_palette[:768]
    elif len(global_palette) < 768:
        global_palette = global_palette + [0] * (768 - len(global_palette))

    paletted_frames: list[Image.Image] = []
    for frame in rgb_frames:
        paletted = frame.quantize(palette=global_palette_image, dither=Image.Dither.FLOYDSTEINBERG)
        paletted.putpalette(global_palette)

        paletted_frames.append(paletted)

    paletted_frames[0].save(
        gif_path,
        save_all=True,
        append_images=paletted_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=False,
        disposal=2,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate N-frame wiggly paint PNGs from one PNG image.")
    parser.add_argument("--input", required=True, type=Path, help="Input PNG path.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output directory for generated frames.")
    parser.add_argument("--frames", type=int, default=4, help="How many frames to generate (default: 4).")
    parser.add_argument("--seed", type=int, default=1337, help="Random seed for reproducible output.")
    parser.add_argument("--amplitude", type=float, default=1.0, help="Mesh warp strength in pixels (default: 1.0).")
    parser.add_argument("--cell-size", type=int, default=28, help="Warp grid cell size in pixels (default: 28).")
    parser.add_argument("--shift", type=int, default=0, help="Global random pixel offset per frame (default: 0).")
    parser.add_argument("--rotate", type=float, default=0.15, help="Global random rotation degree range +/- (default: 0.15).")
    parser.add_argument(
        "--gif-duration",
        type=float,
        default=0.2,
        help="GIF frame duration in seconds (default: 0.2).",
    )
    parser.add_argument(
        "--no-gif",
        action="store_true",
        help="Disable GIF preview export. By default, a GIF is generated.",
    )
    parser.add_argument(
        "--quantize-colors",
        type=int,
        default=0,
        help="Optional palette size for post-quantization; 0 disables (default: 0).",
    )
    return parser


def parse_args() -> argparse.Namespace:
    parser = _build_parser()
    args = parser.parse_args()

    if args.frames < 1:
        parser.error("--frames must be >= 1")
    if args.cell_size < 2:
        parser.error("--cell-size must be >= 2")
    if args.amplitude < 0:
        parser.error("--amplitude must be >= 0")
    if args.shift < 0:
        parser.error("--shift must be >= 0")
    if args.rotate < 0:
        parser.error("--rotate must be >= 0")
    if args.quantize_colors < 0:
        parser.error("--quantize-colors must be >= 0")
    if args.gif_duration <= 0:
        parser.error("--gif-duration must be > 0")

    return args


def main() -> int:
    args = parse_args()

    if not args.input.exists():
        raise FileNotFoundError(f"Input file not found: {args.input}")

    with Image.open(args.input) as im:
        source = im.convert("RGBA")

    settings = WiggleSettings(
        amplitude=args.amplitude,
        cell_size=args.cell_size,
        shift=args.shift,
        rotate_deg=args.rotate,
        quantize_colors=args.quantize_colors,
    )

    stem = args.input.stem
    frame_images = _render_frames(
        source=source,
        output_dir=args.output_dir,
        stem=stem,
        frame_count=args.frames,
        seed=args.seed,
        settings=settings,
    )

    gif_path = args.output_dir / f"{stem}_wiggly.gif"
    if not args.no_gif:
        _save_gif_preview(frame_images, gif_path, args.gif_duration)

    if args.no_gif:
        print(f"Generated {args.frames} frames in: {args.output_dir}")
    else:
        print(f"Generated {args.frames} frames in: {args.output_dir} and GIF: {gif_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
