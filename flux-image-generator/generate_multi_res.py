#!/usr/bin/env python3
"""
Batch generate square images at multiple resolutions using FluxImageGenerator.

Resolutions covered (square 1:1):
  512x512
  1024x1024
  1536x1536
  2048x2048
  4096x4096

Usage:
  python generate_multi_res.py -p "史诗级幻想山谷，金色晨光，薄雾，超细节，电影感"
  python generate_multi_res.py -p "Some English prompt" --sizes 512,1024,4096 --output-dir output/custom_multi

Environment:
  BFL_API_KEY (required for provider bfl)
  Optional: FLUX_PROVIDER (default: bfl)

Notes:
  - The underlying API uses aspect_ratio (always 1:1 here).
  - Returned base image is optionally resized client-side to requested resolution.
"""

import os
import asyncio
import argparse
import re
from datetime import datetime
from typing import List

from dotenv import load_dotenv

# Local import (same directory)
from flux_generator import FluxImageGenerator

load_dotenv()


def parse_sizes(s: str) -> List[int]:
    """
    Parse a comma separated list of integers (e.g. "512,1024,2048").
    Validate bounds (256 .. 8192) and ensure ascending uniqueness.
    """
    sizes = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            raise ValueError(f"Invalid size entry: {part}")
        val = int(part)
        if val < 256 or val > 8192:
            raise ValueError(f"Size {val} out of supported range (256..8192)")
        sizes.append(val)
    # Deduplicate preserving order
    seen = set()
    filtered = []
    for v in sizes:
        if v not in seen:
            seen.add(v)
            filtered.append(v)
    return filtered


def slugify(text: str, max_len: int = 60) -> str:
    """
    Produce a filesystem-friendly slug from the prompt (basic ASCII fallback).
    """
    ascii_text = re.sub(r"\s+", "_", text.strip())
    ascii_text = re.sub(r"[^\w\-]+", "", ascii_text)
    if not ascii_text:
        ascii_text = "prompt"
    return ascii_text[:max_len]


async def generate_for_sizes(prompt: str, sizes: List[int], output_dir: str, resize_mode: str):
    provider = (os.getenv("FLUX_PROVIDER") or "bfl").lower()
    print(f"🚀 Multi-resolution generation | Provider: {provider}")
    print("=" * 70)
    print(f"📝 Prompt: {prompt}")
    print(f"🎯 Sizes: {', '.join(f'{s}x{s}' for s in sizes)}")
    print(f"📂 Output Directory: {output_dir}")
    print("=" * 70)

    # Validate API key for bfl
    if provider == "bfl":
        if not os.getenv("BFL_API_KEY"):
            raise RuntimeError("Missing BFL_API_KEY environment variable.")
    elif provider == "azure":
        # Basic Azure variable presence check (detailed validation inside FluxImageGenerator)
        missing = []
        if not os.getenv("AZURE_AI_ENDPOINT"):
            missing.append("AZURE_AI_ENDPOINT")
        if not os.getenv("AZURE_AI_API_KEY"):
            missing.append("AZURE_AI_API_KEY")
        if not (os.getenv("AZURE_FLUX_DEPLOYMENT") or os.getenv("AZURE_MODEL_DEPLOYMENT")):
            missing.append("AZURE_FLUX_DEPLOYMENT")
        if missing:
            raise RuntimeError(f"Missing Azure env vars: {', '.join(missing)}")

    gen = FluxImageGenerator(provider=provider)
    os.makedirs(output_dir, exist_ok=True)

    slug = slugify(prompt)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    summary = []

    for idx, size in enumerate(sizes, 1):
        print(f"\n[{idx}/{len(sizes)}] 📐 Target: {size}x{size}")
        try:
            img_bytes = await gen.generate_image(
                prompt=prompt,
                width=size,
                height=size
            )
            filename = f"{slug}_{size}x{size}_{timestamp}.png"
            path = os.path.join(output_dir, filename)
            saved = gen.save_image(
                img_bytes,
                path,
                target_size=(size, size),
                resize_mode=resize_mode
            )
            summary.append(("OK", size, saved))
        except Exception as e:
            print(f"❌ Failed {size}x{size}: {e}")
            summary.append(("ERR", size, str(e)))

    print("\n" + "=" * 70)
    print("📊 Summary")
    print("=" * 70)
    for status, size, detail in summary:
        print(f"{status:>3} | {size:>4}x{size:<4} | {detail}")
    print("=" * 70)
    print("✅ Completed multi-resolution generation.")


def main():
    parser = argparse.ArgumentParser(
        description="Generate multiple square resolutions (bfl / azure) with one prompt."
    )
    parser.add_argument(
        "-p", "--prompt",
        required=True,
        help="Prompt text (Chinese or English)."
    )
    parser.add_argument(
        "--sizes",
        default="512,1024,1536,2048,4096",
        help="Comma separated list of square sizes (default: 512,1024,1536,2048,4096)"
    )
    parser.add_argument(
        "--output-dir",
        default="output/multi",
        help="Directory to store generated images (default: output/multi)"
    )
    parser.add_argument(
        "--resize-mode",
        default="lanczos",
        choices=["lanczos", "cubic", "linear", "nearest"],
        help="Resampling filter for client-side resize (default: lanczos)"
    )

    args = parser.parse_args()

    try:
        sizes = parse_sizes(args.sizes)
        if not sizes:
            raise ValueError("No valid sizes parsed.")
    except Exception as e:
        parser.error(str(e))
        return

    asyncio.run(generate_for_sizes(
        prompt=args.prompt,
        sizes=sizes,
        output_dir=args.output_dir,
        resize_mode=args.resize_mode
    ))


if __name__ == "__main__":
    main()