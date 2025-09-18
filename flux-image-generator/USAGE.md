# Flux Image Generator - Usage Guide (bfl.ai Version)

## Table of Contents
- [Installation](#installation)
- [Environment Configuration](#environment-configuration)
- [How It Works](#how-it-works)
- [Basic Usage](#basic-usage)
- [Parameters](#parameters)
- [Presets](#presets)
- [Examples](#examples)
- [Batch Processing](#batch-processing)
- [Prompt Engineering](#prompt-engineering)
- [Troubleshooting](#troubleshooting)
- [API Response Format](#api-response-format)
- [Performance Tips](#performance-tips)
- [Resources](#resources)
- [License](#license)

---

## Installation

### Quick Setup (Linux/macOS)
```bash
chmod +x setup.sh
./setup.sh
```

### Manual Setup
```bash
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
mkdir -p output
```

---

## Environment Configuration

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Edit `.env`:
```
BFL_API_KEY=your-bfl-api-key
# Optional:
# BFL_ENDPOINT=https://api.bfl.ai/v1/flux-kontext-pro
# POLL_INTERVAL=1.0
# TIMEOUT_SECONDS=300
```

Or export temporarily:
```bash
export BFL_API_KEY="your-bfl-api-key"
```

---

## How It Works

```
POST (prompt + aspect_ratio)  -> returns { id, polling_url }
          ↓
Poll polling_url (status: Pending → Processing → Ready)
          ↓
Extract result.sample (base64 image data or URL)
          ↓
Decode & optional resize → Save PNG
```

Key differences vs original Azure version:
| Aspect | Old (Azure) | New (bfl.ai) |
|--------|-------------|--------------|
| Flow | Direct image response | Async job + polling |
| Size param | size=WxH | aspect_ratio=W:H |
| Image field | data[0].b64_json | result.sample |
| Auth header | api-key | x-key |
| Env vars | AZURE_AI_* | BFL_* |

---

## Basic Usage

```bash
python flux_generator.py --prompt "A small furry elephant pet looks out from a cat house"
```

Specify output:
```bash
python flux_generator.py -p "Futuristic neon street at night" -o output/cyberpunk.png
```

Use preset:
```bash
python flux_generator.py -p "Surreal floating islands" --preset widescreen-hd
```

---

## Parameters

| Option | Sent to API? | Description |
|--------|--------------|-------------|
| --prompt / -p | Yes | Text prompt |
| --width / --height | Converted to aspect_ratio | Target ratio & optional resize |
| --preset | Converted | Shorthand for width/height |
| --output / -o | N/A | Output file path |
| --resize-mode | N/A | Local resize filter |
| --negative-prompt | Not currently | Reserved (future) |
| --guidance-scale | Not currently | Interface parity |
| --steps | Not currently | Interface parity |
| --seed | Not currently | Reserved (future reproducibility) |

Resize modes:
| Mode | Quality | Speed | Use |
|------|---------|-------|-----|
| lanczos | ⭐⭐⭐⭐⭐ | Slow | Default best |
| cubic | ⭐⭐⭐⭐ | Medium | Smooth |
| linear | ⭐⭐⭐ | Fast | Preview |
| nearest | ⭐ | Fastest | Pixel art |

---

## Presets

| Name | Resolution | Aspect (Simplified) |
|------|------------|---------------------|
| square-1024 | 1024x1024 | 1:1 |
| square-2048 | 2048x2048 | 1:1 |
| landscape-hd | 1920x1080 | 16:9 |
| landscape-4k | 3840x2160 | 16:9 |
| portrait-2k | 1440x2560 | 9:16 |
| portrait-4k | 2160x3840 | 9:16 |
| widescreen-hd | 1792x1024 | 7:4 |
| ultrawide | 3440x1440 | 43:18 |

Example:
```bash
python flux_generator.py -p "Epic sci-fi battlefield" --preset landscape-4k
```

---

## Examples

### 1. Cinematic Portrait
```bash
python flux_generator.py \
  -p "Professional cinematic portrait, volumetric light, dramatic contrast" \
  --width 1080 --height 1920
```

### 2. Abstract Art
```bash
python flux_generator.py \
  -p "Abstract expressionist explosion of color and flowing forms, vibrant, dynamic" \
  --preset square-1024
```

### 3. Stylized Environment
```bash
python flux_generator.py \
  -p "Mystical forest path with glowing mushrooms and soft fog" \
  --width 2048 --height 2048
```

### 4. Wide Cinematic Scene
```bash
python flux_generator.py \
  -p "Futuristic neon skyline panorama, rain reflections" \
  --preset ultrawide
```

---

## Batch Processing

Run built-in examples:
```bash
python examples.py
```

Custom batch:
```python
import asyncio
from flux_generator import FluxImageGenerator

async def run():
    gen = FluxImageGenerator()
    prompts = [
        "Golden hour mountain lake",
        "Cyberpunk alleyway with neon signs",
        "Ancient library with floating candles"
    ]
    for i, p in enumerate(prompts, 1):
        img = await gen.generate_image(prompt=p, width=1024, height=1024)
        gen.save_image(img, f"output/batch_{i}.png")

asyncio.run(run())
```

---

## Prompt Engineering

1. Combine subject + style + mood + detail
2. Use strong descriptive modifiers: "hyper-detailed", "cinematic", "volumetric light"
3. Control medium: "digital painting", "photorealistic", "oil on canvas"
4. Use atmosphere: "misty", "ethereal", "dramatic", "noir"

Structure template:
```
[Subject], [Environment], [Lighting], [Style], [Detail Modifiers], [Mood]
```

Example:
```
Ancient stone temple entrance, engulfed by bioluminescent jungle,
soft diffused moonlight, cinematic realism, ultra detailed, mystical mood
```

---

## Troubleshooting

| Symptom | Cause | Solution |
|---------|-------|----------|
| 401 Unauthorized | Invalid/missing key | Export BFL_API_KEY again |
| Hangs then timeout | Queue / slow job | Increase TIMEOUT_SECONDS |
| Missing polling_url | API schema change | Print raw creation response |
| RuntimeError (Failed) | Server-side failure | Capture printed JSON |
| Decoding error | Non-base64 result.sample | It may be a URL; fetch it |

Increase timeout:
```bash
TIMEOUT_SECONDS=600 python flux_generator.py -p "Ultra detailed cathedral interior"
```

---

## API Response Format

Creation response (simplified):
```json
{
  "id": "job_123",
  "polling_url": "https://api.bfl.ai/v1/jobs/job_123",
  "status": "Pending"
}
```

Polling (Ready):
```json
{
  "id": "job_123",
  "status": "Ready",
  "result": {
    "sample": "iVBORw0KGgoAAA..."  // or URL like https://...
  }
}
```

Status values observed: Pending, Processing, Ready, Error, Failed.

---

## Performance Tips

1. Start at moderate target size (1024) then upscale via presets for finals.
2. Cache prompts & settings that work in a note file.
3. Parallel runs: Avoid spamming; run sequentially to prevent rate issues.
4. Use faster resize modes (linear) for iterative concept exploration.

---

## Resources

- bfl.ai Docs: https://docs.bfl.ai/kontext/kontext_text_to_image
- Flux Project: https://github.com/black-forest-labs/flux
- Pillow Resampling: https://pillow.readthedocs.io/
- Prompt Crafting Guides: (general community resources)

---

## License

Demonstration utility. Follow bfl.ai terms of service & model usage policies.