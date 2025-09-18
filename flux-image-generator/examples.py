#!/usr/bin/env python3
"""
Example usage of the Flux Image Generator (multi-provider: bfl / azure)

Demonstrations:
1. Basic single image generation
2. Negative prompt placeholder (interface only)
3. Artistic / longer prompts
4. Seed-based reproducibility interface (seed reserved; future support)
5. Batch generation

Notes:
- For provider 'bfl': width/height -> reduced aspect_ratio; async job + polling.
- For provider 'azure': width/height -> size=WxH; synchronous image generation.
- Post-download client-side resize for consistent target resolution.
"""

import asyncio
import os
from pathlib import Path
from flux_generator import FluxImageGenerator
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Active provider (env override or default 'bfl')
provider = os.getenv("FLUX_PROVIDER", "bfl").lower()


async def example_basic():
    """Example 1: Basic 1:1 generation (fast)"""
    print("=" * 60)
    print("Example 1: Basic Image Generation (1:1)")
    print("=" * 60)

    generator = FluxImageGenerator(provider=provider)

    prompt = "A serene mountain landscape with a crystal clear lake reflecting snow-capped peaks, golden hour lighting"

    image_data = await generator.generate_image(
        prompt=prompt,
        width=1024,
        height=1024
    )

    output_path = "output/example_landscape.png"
    generator.save_image(image_data, output_path, target_size=(1024, 1024))
    print(f"✅ Example 1 complete: {output_path}\n")


async def example_with_negative_prompt():
    """Example 2: Negative prompt placeholder (not currently sent to API)"""
    print("=" * 60)
    print("Example 2: Negative Prompt (interface only)")
    print("=" * 60)

    generator = FluxImageGenerator(provider=provider)

    prompt = "A professional portrait of a businessperson in a modern office"
    negative_prompt = "blurry, low quality, distorted, cartoon, anime"

    image_data = await generator.generate_image(
        prompt=prompt,
        negative_prompt=negative_prompt,
        width=1440,
        height=2560  # 9:16 portrait
    )

    output_path = "output/example_portrait.png"
    generator.save_image(image_data, output_path, target_size=(1440, 2560))
    print(f"✅ Example 2 complete: {output_path}\n")


async def example_artistic():
    """Example 3: Artistic / Creative prompt with upscale target"""
    print("=" * 60)
    print("Example 3: Artistic Image Generation")
    print("=" * 60)

    generator = FluxImageGenerator(provider=provider)

    prompt = (
        "A surreal digital artwork of a floating city in the clouds, "
        "bioluminescent architecture, ethereal atmosphere, vibrant gradient colors, "
        "intricate fractal-inspired details, fantasy concept art"
    )

    image_data = await generator.generate_image(
        prompt=prompt,
        width=2048,
        height=2048
    )

    output_path = "output/example_artistic.png"
    generator.save_image(image_data, output_path, target_size=(2048, 2048))
    print(f"✅ Example 3 complete: {output_path}\n")


async def example_reproducible():
    """Example 4: Reproducibility (seed reserved for future API support)"""
    print("=" * 60)
    print("Example 4: Reproducible Interface (Seed Placeholder)")
    print("=" * 60)

    generator = FluxImageGenerator(provider=provider)

    prompt = "A futuristic cyberpunk street scene at night, neon lights, rain reflections"
    seed = 42  # Currently not transmitted; retained for forward compatibility

    image_data_1 = await generator.generate_image(
        prompt=prompt,
        width=1024,
        height=1024,
        seed=seed
    )
    generator.save_image(image_data_1, "output/example_seed_1.png", target_size=(1024, 1024))

    image_data_2 = await generator.generate_image(
        prompt=prompt,
        width=1024,
        height=1024,
        seed=seed
    )
    generator.save_image(image_data_2, "output/example_seed_2.png", target_size=(1024, 1024))

    print(f"✅ Example 4 complete (seed={seed} retained in call interface)\n")


async def example_batch():
    """Example 5: Batch generation with mixed aspect ratios"""
    print("=" * 60)
    print("Example 5: Batch Generation")
    print("=" * 60)

    generator = FluxImageGenerator(provider=provider)

    prompts = [
        ("A peaceful zen garden with cherry blossoms", (1024, 1024)),
        ("An abstract composition of geometric shapes and vibrant colors", (2048, 2048)),
        ("A cozy coffee shop interior with warm lighting", (1920, 1080)),
        ("A magical forest path with glowing mushrooms", (1440, 2560)),
    ]

    for i, (prompt, (w, h)) in enumerate(prompts, 1):
        print(f"\n📸 Generating image {i}/{len(prompts)}: {prompt[:60]}...")
        image_data = await generator.generate_image(
            prompt=prompt,
            width=w,
            height=h
        )
        output_path = f"output/example_batch_{i}.png"
        generator.save_image(image_data, output_path, target_size=(w, h))

    print(f"\n✅ Example 5 complete: Generated {len(prompts)} images\n")


async def main():
    """Run all examples sequentially."""
    print(f"\n🎨 Flux Image Generator Examples | Provider: {provider}")
    print("=" * 60)
    print("Demonstrating: basic, negative prompt placeholder, artistic, seed interface, batch.\n")

    if provider == "bfl":
        if not os.getenv('BFL_API_KEY'):
            print("❌ Error: Missing BFL_API_KEY environment variable.")
            print("Please set it in your environment or .env file.")
            return
    elif provider == "azure":
        missing = []
        if not os.getenv("AZURE_AI_ENDPOINT"):
            missing.append("AZURE_AI_ENDPOINT")
        if not os.getenv("AZURE_AI_API_KEY"):
            missing.append("AZURE_AI_API_KEY")
        if not os.getenv("AZURE_FLUX_DEPLOYMENT") and not os.getenv("AZURE_MODEL_DEPLOYMENT"):
            missing.append("AZURE_FLUX_DEPLOYMENT")
        if missing:
            print(f"❌ Missing Azure env vars: {', '.join(missing)}")
            print("Please set them in your .env file (see .env.example).")
            return
    else:
        print(f"❌ Unsupported provider '{provider}'")
        return

    Path("output").mkdir(exist_ok=True)

    try:
        await example_basic()
        await example_with_negative_prompt()
        await example_artistic()
        await example_reproducible()
        await example_batch()

        print("=" * 60)
        print("🎉 All examples completed successfully!")
        print("Check the 'output' directory for generated images.")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Error running examples: {str(e)}")
        print("Check network connectivity or API availability.")


if __name__ == "__main__":
    asyncio.run(main())