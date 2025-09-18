# Flux Image Generator (Multi-Provider: bfl.ai / Azure AI Foundry)

Generate images using either:
- bfl.ai Flux (Kontext Pro) asynchronous job + polling
- Azure AI Foundry (OpenAI-compatible Images endpoint) synchronous generation

## ✨ Features

- Pluggable provider selection via `--provider` or `FLUX_PROVIDER`
- bfl.ai async job submission + robust polling UX (progress bar)
- Azure synchronous generation path (direct base64 response)
- Aspect-ratio abstraction for bfl; size WxH for Azure
- High-quality client-side resizing (Lanczos, Bicubic, etc.)
- Unified CLI surface across providers
- Forward-compatible parameters (seed/guidance/steps placeholders)

## 🔧 Installation

```bash
pip install -r requirements.txt
```

Optional (uncomment in requirements if you need them):
- `azure-identity` for token-based Azure auth
- `azure-ai-inference` for official SDK (not required here)

## 🌐 Providers

| Provider | Invocation | Transport | Resolution Param | Return Payload | Auth Header |
|----------|------------|-----------|------------------|----------------|-------------|
| bfl | `--provider bfl` (default) | Async job + polling | aspect_ratio (reduced) | `result.sample` (base64 or URL) | `x-key` |
| azure | `--provider azure` | Direct synchronous | size=WxH | `data[0].b64_json` | `api-key` |

Switch provider:
```bash
# bfl (default)
python flux_generator.py -p "Ancient glowing ruins in a forest"

# Azure
python flux_generator.py --provider azure -p "Ancient glowing ruins in a forest" --width 1024 --height 1024
```

Or set env:
```bash
export FLUX_PROVIDER=azure
```

## 🔐 Environment Variables (Per Provider)

Copy `.env.example` to `.env` and fill what you need.

bfl (default):
```
BFL_API_KEY=your-bfl-api-key
# BFL_ENDPOINT=https://api.bfl.ai/v1/flux-kontext-pro
# POLL_INTERVAL=1.0
# TIMEOUT_SECONDS=300
```

Azure:
```
FLUX_PROVIDER=azure
AZURE_AI_ENDPOINT=https://YOUR-RESOURCE.cognitiveservices.azure.com
AZURE_AI_API_KEY=your-azure-key
AZURE_FLUX_DEPLOYMENT=your-flux-deployment-name
# AZURE_API_VERSION=2024-05-01
```

You can export directly:
```bash
export BFL_API_KEY="your-bfl-api-key"
export FLUX_PROVIDER=azure
export AZURE_AI_ENDPOINT="https://xxx.cognitiveservices.azure.com"
export AZURE_AI_API_KEY="xxx"
export AZURE_FLUX_DEPLOYMENT="flux-img-deploy"
```

## 🚀 Basic Usage (bfl)

```bash
python flux_generator.py --prompt "A small furry elephant pet looks out from a cat house"
```

Workflow:
1. POST `{prompt, aspect_ratio}` to `BFL_ENDPOINT`
2. Poll `polling_url` → `Pending / Processing → Ready`
3. Extract `result.sample` (base64 or URL) and save

## 🚀 Basic Usage (Azure)

```bash
python flux_generator.py --provider azure \
  --prompt "A small furry elephant pet looks out from a cat house" \
  --width 1024 --height 1024
```

Workflow:
1. POST `{prompt, n:1, size:"WxH"}` to OpenAI-compatible Azure images endpoint
2. Get base64 in `data[0].b64_json`
3. Save as PNG

## 🎯 Resolution & Aspect Ratio

bfl path:
- `--width/--height` (or `--preset`) reduced to simplest ratio (e.g. 2560x1440 → 16:9)
- Sent as `aspect_ratio`
- Local resize enforces target pixel size (if needed)

azure path:
- Raw `--width/--height` converted to `size="WxH"`
- Returned image already near requested size (still optionally resized for consistency)

Example (portrait 9:16, bfl):
```bash
python flux_generator.py -p "Professional cinematic portrait" --width 1080 --height 1920
```

Example (azure):
```bash
python flux_generator.py --provider azure -p "Professional cinematic portrait" --width 1080 --height 1920
```

## 🛠 Presets

Use `--preset` for common layouts (applies to both providers for unified UX; azure still uses WxH):

```bash
python flux_generator.py -p "Surreal floating islands" --preset widescreen-hd
```

## 🧩 CLI Parameters (Current Behavior)

| Option | Sent (bfl) | Sent (azure) | Purpose |
|--------|------------|--------------|---------|
| prompt | Yes | Yes | Text prompt |
| width/height | Builds aspect_ratio | size=WxH | Dimensions abstraction |
| negative-prompt | No (reserved) | No (reserved) | Future filtering |
| guidance-scale | No | No | Interface parity |
| steps | No | No | Interface parity |
| seed | No | No | Forward reproducibility |
| provider | Flow control | Flow control | Provider select |
| azure-deployment | N/A | Yes (path segment) | Target Azure deployment |
| azure-api-version | N/A | Yes (query) | API version override |

## 🧪 Advanced Example

```bash
python flux_generator.py \
  --prompt "Futuristic neon city street, rain reflections, cinematic lighting" \
  --preset landscape-4k \
  --output output/cyberpunk.png
```

Azure variant:
```bash
python flux_generator.py \
  --provider azure \
  --prompt "Futuristic neon city street, rain reflections, cinematic lighting" \
  --width 1536 --height 1024
```

## 📁 Output

- PNG files saved under `output/`
- Filenames embed resolution + timestamp

## 🔄 Migration Notes

From legacy Azure-only or bfl-only scripts:
- Added `--provider` (defaults to bfl)
- Added Azure deployment support (`--azure-deployment` / `AZURE_FLUX_DEPLOYMENT`)
- bfl path unchanged except internal refactor for pluggable providers
- Environment variable namespace clarified

## 🛡 Troubleshooting

| Issue | Provider | Cause | Action |
|-------|----------|-------|--------|
| Missing polling_url | bfl | API change | Print raw JSON; update code |
| TimeoutError | bfl | Long queue | Increase TIMEOUT_SECONDS |
| HTTP 401 | both | Invalid key | Re-set API key env |
| RuntimeError (Failed) | bfl | Generation failed | Inspect printed JSON |
| KeyError b64_json | azure | Response schema shift | Print full JSON; verify deployment |
| 404 deployment | azure | Wrong deployment name | Check `AZURE_FLUX_DEPLOYMENT` |
| 400 size invalid | azure | Unsupported WxH | Use common sizes (e.g. 1024x1024) |

## 🔍 Verification Tips

bfl quick test:
```bash
python flux_generator.py -p "Test marble sphere on velvet" --width 512 --height 512
```

azure quick test:
```bash
python flux_generator.py --provider azure \
  -p "Test marble sphere on velvet" --width 1024 --height 1024
```

## 📜 License / Usage

Demonstration & integration reference. Respect provider model & usage policies.

## 🔗 Reference

- bfl.ai docs: https://docs.bfl.ai/kontext/kontext_text_to_image
- Azure AI Foundry: https://learn.microsoft.com/azure/ai-services/
- Flux project: https://github.com/black-forest-labs/flux
- Pillow Resampling: https://pillow.readthedocs.io/

---
Happy generating! 🎨
## 🧪 Image-to-Image / Edit / Inpainting Support (bfl + Azure edits)

CLI now supports edit workflows for:
- bfl (experimental pass-through fields; upstream may ignore until officially enabled)
- Azure (via `/images/edits` multipart endpoint when `--mode != txt2img` and `--init-image` supplied)

### New / Relevant CLI Options
| Option | Description | Modes |
|--------|-------------|-------|
| `--init-image` | Source image (PNG/JPG) | img2img, inpaint, mask |
| `--mask-image` | Mask (white=keep, black=modify) | inpaint, mask |
| `--mode` | `txt2img` (default) \| `img2img` \| `inpaint` \| `mask` | All |
| `--strength` | 0.0–1.0 prompt influence (heuristic) | img2img/inpaint/mask |

> Azure: When mode != txt2img the script switches to `/images/edits` (multipart form) automatically (mirrors provided curl).
> bfl: Fields are added to JSON payload (`init_image`, `mask_image`, `mode`, `strength`) if present.

### Azure Generation (txt2img)
```bash
python flux_generator.py --provider azure \
  -p "Add a cat on the ground" \
  --width 1024 --height 1024 \
  -o output/azure_gen.png
```

Equivalent curl (reference):
```bash
curl "$AZURE_AI_ENDPOINT/openai/deployments/$AZURE_FLUX_DEPLOYMENT/images/generations?api-version=2025-04-01-preview" \
  -H "api-key: $AZURE_AI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt":"Add a cat on the ground",
    "n":1,
    "size":"1024x1024",
    "output_format":"png"
  }' > generation_result.json
```

### Azure Edit (img2img / inpaint)
Add or modify content in an existing image (auto multipart):
```bash
python flux_generator.py --provider azure \
  -p "Add a cat on the ground" \
  --mode img2img \
  --init-image input/generated_image.png \
  --width 1024 --height 1024 \
  -o output/azure_edit.png
```

With mask (inpaint):
```bash
python flux_generator.py --provider azure \
  -p "Replace sky with vivid aurora borealis" \
  --mode inpaint \
  --init-image input/landscape.png \
  --mask-image input/sky_mask.png \
  --width 1024 --height 1024 \
  -o output/azure_inpaint.png
```

Reference curl for Azure edits (multipart):
```bash
curl "$AZURE_AI_ENDPOINT/openai/deployments/$AZURE_FLUX_DEPLOYMENT/images/edits?api-version=2025-04-01-preview" \
  -H "api-key: $AZURE_AI_API_KEY" \
  -F "image=@generated_image.png" \
  -F "prompt=Add a cat on the ground" \
  -F "n=1" \
  -F "size=1024x1024"
```

### bfl Image-to-Image (experimental)
```bash
python flux_generator.py \
  -p "Convert to cinematic dusk lighting, volumetric rays, filmic grading" \
  --mode img2img \
  --init-image input/base_concept.png \
  --strength 0.55 \
  -o output/bfl_restyle.png
```

### Inpainting (bfl or Azure)
```bash
python flux_generator.py \
  -p "Add glowing neon signage" \
  --mode inpaint \
  --init-image input/street.png \
  --mask-image input/sign_mask.png \
  --strength 0.6 \
  -o output/inpaint_result.png
```

### Parameter Guidance
| Parameter | Guidance |
|-----------|----------|
| `--strength` | 0.3–0.6 retain structure; 0.7–0.9 stronger reinterpretation |
| `--mask-image` | White=preserve (keep), black=change area |
| Resolution | Azure uses `size=WxH`; bfl reduces to aspect_ratio then local resize |
| Metadata | (Planned) embed prompt + mode + provider hash in PNG tEXt |

### Constraints & Recommendations
- Keep init/mask reasonably sized (<12MB) for responsiveness.
- Align mask dimensions exactly with init image.
- Start with mid strength (0.5–0.6).
- For region edits describe only changed region & lighting context.

### Error Cases
| Symptom | Cause | Action |
|---------|-------|-------|
| Init image not found | Path incorrect | Verify path |
| Mask image not found | Path incorrect | Verify path |
| HTTP 400 Azure edits | Unsupported size or bad multipart | Check size & mask format (PNG recommended) |
| Provider ignores edit fields (bfl) | Upstream not yet live | Monitor docs / remove experimental fields |

### Quick Reference
```bash
# Azure txt2img
python flux_generator.py --provider azure -p "Snowy castle at sunrise" --width 1024 --height 1024

# Azure edit (img2img)
python flux_generator.py --provider azure -p "Add dramatic sunset lighting" \
  --mode img2img --init-image input/base.png --width 1024 --height 1024

# Azure inpaint
python flux_generator.py --provider azure -p "Place a red flag on the tower" \
  --mode inpaint --init-image input/castle.png --mask-image input/flag_mask.png --width 1024 --height 1024

# bfl experimental img2img
python flux_generator.py -p "Painterly watercolor style" \
  --mode img2img --init-image input/photo.png --strength 0.4
```

> Experimental fields may evolve. Re-check provider release notes before production use.

### 🔄 Azure Edit Example: Add a Tiger to Existing Image

Source image: `output/multi/flux_chinese_mount_1024x1024_20250918_051713.png` (1024x1024)

#### CLI (img2img edit)
```bash
python flux_generator.py \
  --provider azure \
  -p "Add a realistic tiger in the foreground, consistent lighting, natural integration" \
  --mode img2img \
  --init-image output/multi/flux_chinese_mount_1024x1024_20250918_051713.png \
  --width 1024 --height 1024 \
  -o output/multi/flux_chinese_mount_with_tiger_1024x1024_edit.png
```

Result file (expected): `output/multi/flux_chinese_mount_with_tiger_1024x1024_edit.png`

#### Equivalent Azure curl (edit endpoint)
```bash
curl "$AZURE_AI_ENDPOINT/openai/deployments/$AZURE_FLUX_DEPLOYMENT/images/edits?api-version=2025-04-01-preview" \
  -H "api-key: $AZURE_AI_API_KEY" \
  -F "image=@output/multi/flux_chinese_mount_1024x1024_20250918_051713.png" \
  -F "prompt=Add a realistic tiger in the foreground, consistent lighting, natural integration" \
  -F "n=1" \
  -F "size=1024x1024" \
  -F "output_format=png" > tiger_edit.json

b64=$(jq -r '.data[0].b64_json' tiger_edit.json)
echo "$b64" | base64 --decode > output/multi/flux_chinese_mount_with_tiger_1024x1024_edit.png
echo "Saved: output/multi/flux_chinese_mount_with_tiger_1024x1024_edit.png"
```

Notes:
- Ensure `AZURE_AI_ENDPOINT`, `AZURE_FLUX_DEPLOYMENT`, and `AZURE_AI_API_KEY` are set.
- Omit `--mask-image` for full-frame style/object insertion; supply a mask to constrain placement region.
- If object integration looks unnatural, iterate prompt (e.g. “integrated naturally with correct lighting and perspective” or add environmental descriptors).
