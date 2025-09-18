#!/usr/bin/env python3
"""
Flux Image Generator - Generate images using bfl.ai Flux (Kontext Pro) API

Refactored from Azure AI Foundry version to use the bfl.ai asynchronous
job + polling pattern:

1. POST https://api.bfl.ai/v1/flux-kontext-pro  (headers: x-key: <BFL_API_KEY>)
   Body (minimum): {"prompt": "...", "aspect_ratio": "1:1"}

2. Poll the returned polling_url until status == "Ready"
   Response JSON sample fields used:
     status -> "Pending" | "Processing" | "Ready" | "Error" | "Failed"
     result.sample -> base64 image string OR a URL (we handle both)

Environment Variables:
  BFL_API_KEY        (required)
  BFL_ENDPOINT       (optional, default: https://api.bfl.ai/v1/flux-kontext-pro)

CLI overrides: --endpoint, --api-key
"""
import os
import sys
import json
import base64
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
import math

import click
import httpx
from PIL import Image
from dotenv import load_dotenv
import io
from tqdm import tqdm

# Load environment variables
load_dotenv()


def _reduced_aspect_ratio(width: int, height: int) -> str:
    """Return aspect ratio string W:H reduced to simplest form."""
    if width <= 0 or height <= 0:
        return "1:1"
    g = math.gcd(width, height)
    return f"{width // g}:{height // g}"


class FluxImageGenerator:
    """Generate images using bfl.ai Flux (Kontext Pro) API"""

    def __init__(
        self,
        endpoint: str = None,
        api_key: str = None,
        poll_interval: float = 1.0,
        timeout_seconds: int = 300,
        provider: Optional[str] = None,
        azure_deployment: Optional[str] = None,
        azure_api_version: Optional[str] = None
    ):
        """
        Initialize the Flux Image Generator with pluggable providers.

        Providers:
            bfl (default): bfl.ai async job + polling (aspect_ratio based)
            azure: Azure AI Foundry Images (OpenAI-compatible) endpoint (synchronous)

        Environment Variables:
            FLUX_PROVIDER = bfl | azure

            # bfl
            BFL_API_KEY
            BFL_ENDPOINT (optional)

            # azure
            AZURE_AI_API_KEY
            AZURE_AI_ENDPOINT                (base endpoint, e.g. https://YOUR-RESOURCE-NAME.cognitiveservices.azure.com)
            AZURE_FLUX_DEPLOYMENT            (deployment name of Flux model)
            AZURE_API_VERSION                (optional, default 2024-05-01)

        Args:
            endpoint: Provider-specific endpoint override
            api_key: Provider-specific API key override
            poll_interval: (bfl only) polling interval seconds
            timeout_seconds: (bfl only) overall timeout seconds
            provider: 'bfl' | 'azure'
            azure_deployment: Azure deployment name override
            azure_api_version: Azure API version override
        """
        self.provider = (provider or os.getenv("FLUX_PROVIDER") or "bfl").lower()
        if self.provider in {"official", "bfl.ai"}:
            self.provider = "bfl"

        self.poll_interval = poll_interval
        self.timeout_seconds = timeout_seconds

        if self.provider == "bfl":
            self.endpoint = (endpoint or os.getenv('BFL_ENDPOINT') or "https://api.bfl.ai/v1/flux-kontext-pro").rstrip('/')
            self.api_key = api_key or os.getenv('BFL_API_KEY')
            if not self.api_key:
                raise ValueError("bfl.ai credentials not found. Set BFL_API_KEY (and optional BFL_ENDPOINT).")
            # POST endpoint (job creation)
            self.create_url = self.endpoint
            self.base_headers = {
                "x-key": self.api_key,
                "accept": "application/json",
                "Content-Type": "application/json"
            }
        elif self.provider == "azure":
            self.azure_endpoint = (endpoint or os.getenv("AZURE_AI_ENDPOINT") or "").rstrip('/')

            # NOTE:
            # The click option '--api-key' is currently bound to envvar BFL_API_KEY (see CLI definition),
            # which causes the bfl key to be injected into 'api_key' even when provider=azure.
            # If both BFL_API_KEY and AZURE_AI_API_KEY are set, we must prefer the Azure key here.
            azure_env_key = os.getenv("AZURE_AI_API_KEY")
            bfl_env_key = os.getenv("BFL_API_KEY")

            if api_key and api_key == bfl_env_key and azure_env_key:
                # Detected probable mis-binding: user did not explicitly pass an Azure key,
                # but we have an Azure key in the environment. Prefer the Azure key.
                self.azure_api_key = azure_env_key
            else:
                # Normal precedence: explicit param > AZURE env
                self.azure_api_key = api_key or azure_env_key

            self.azure_deployment = azure_deployment or os.getenv("AZURE_FLUX_DEPLOYMENT") or os.getenv("AZURE_MODEL_DEPLOYMENT")
            self.azure_api_version = azure_api_version or os.getenv("AZURE_API_VERSION") or "2024-05-01"

            if not self.azure_endpoint or not self.azure_api_key or not self.azure_deployment:
                raise ValueError("Azure credentials missing. Required: AZURE_AI_ENDPOINT, AZURE_AI_API_KEY, AZURE_FLUX_DEPLOYMENT.")
            # Azure uses direct synchronous generation returning base64
        else:
            raise ValueError(f"Unsupported provider '{self.provider}'. Use 'bfl' or 'azure'.")

        # bfl provider sets create_url/base_headers inside provider branch above.

    async def _create_job(self, client: httpx.AsyncClient, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Submit generation job and return JSON (expects id & polling_url)."""
        resp = await client.post(self.create_url, headers=self.base_headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        if "polling_url" not in data:
            raise ValueError(f"Unexpected create response (missing polling_url): {data}")
        return data

    async def _poll_job(self, client: httpx.AsyncClient, polling_url: str) -> Dict[str, Any]:
        """Poll until status Ready/Error/Failed or timeout."""
        elapsed = 0.0
        with tqdm(total=self.timeout_seconds, desc="Polling", unit="s") as bar:
            while elapsed < self.timeout_seconds:
                r = await client.get(polling_url, headers={"x-key": self.api_key, "accept": "application/json"})
                if r.status_code == 404:
                    await asyncio.sleep(self.poll_interval)
                    elapsed += self.poll_interval
                    bar.update(self.poll_interval)
                    continue
                r.raise_for_status()
                data = r.json()
                status = data.get("status")
                if status == "Ready":
                    return data
                if status in {"Error", "Failed"}:
                    raise RuntimeError(f"Generation failed: {json.dumps(data, ensure_ascii=False)}")
                await asyncio.sleep(self.poll_interval)
                elapsed += self.poll_interval
                bar.update(self.poll_interval)
        raise TimeoutError(f"Polling timed out after {self.timeout_seconds}s")

    def _extract_image_bytes(self, final_json: Dict[str, Any]) -> bytes:
        """
        Extract image bytes from final job JSON.
        Expected path: result.sample (base64 string or URL).
        """
        result = final_json.get("result") or {}
        sample = result.get("sample")
        if not sample:
            raise ValueError(f"No 'result.sample' field in final response: {final_json}")

        # Heuristic: if looks like URL (http/https), fetch it synchronously
        if isinstance(sample, str) and sample.startswith("http"):
            # Fetch via httpx (sync) for simplicity
            resp = httpx.get(sample, timeout=60)
            resp.raise_for_status()
            return resp.content

        # Assume base64
        try:
            return base64.b64decode(sample)
        except Exception as e:
            raise ValueError(f"Failed to decode base64 image data: {e}")

    async def generate_image(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        seed: Optional[int] = None,
        output_format: str = "png",
        # Img2img / inpaint parameters
        init_image_path: Optional[str] = None,
        mask_image_path: Optional[str] = None,
        strength: float = 0.75,
        mode: str = "txt2img"   # txt2img | img2img | inpaint | mask
    ) -> bytes:
        """
        Generate an image (txt2img / img2img / inpaint).
    
        Provider support:
          bfl   - txt2img (passes through experimental img2img/inpaint fields if present)
          azure - txt2img via /images/generations
                  img2img/inpaint via /images/edits (multipart form) when mode != txt2img and init_image_path supplied
    
        Args:
            prompt: Prompt text
            negative_prompt: Placeholder (not transmitted yet)
            width/height: Target dims or aspect ratio basis
            guidance_scale, num_inference_steps, seed: Interface placeholders
            init_image_path: Source image for edit modes
            mask_image_path: Optional mask (white keep / black modify)
            strength: 0..1 edit strength (heuristic)
            mode: txt2img|img2img|inpaint|mask
            output_format: png|jpeg (currently png enforced)
        """
        init_b64 = None
        init_bytes = None
        if init_image_path:
            if not os.path.isfile(init_image_path):
                raise ValueError(f"Init image not found: {init_image_path}")
            with open(init_image_path, "rb") as f:
                init_bytes = f.read()
            init_b64 = base64.b64encode(init_bytes).decode()
    
        mask_b64 = None
        mask_bytes = None
        if mask_image_path:
            if not os.path.isfile(mask_image_path):
                raise ValueError(f"Mask image not found: {mask_image_path}")
            with open(mask_image_path, "rb") as f:
                mask_bytes = f.read()
            mask_b64 = base64.b64encode(mask_bytes).decode()
    
        if self.provider == "azure":
            size_str = f"{width}x{height}"
            # Edit / img2img path
            if mode != "txt2img" and init_image_path:
                print(f"🎨 Prompt: '{prompt[:120]}...'")
                print(f"🛠  Azure edit mode: {mode}  size={size_str}")
                url = (
                    f"{self.azure_endpoint}/openai/deployments/"
                    f"{self.azure_deployment}/images/edits"
                    f"?api-version={self.azure_api_version}"
                )
                # Multipart form (similar to provided curl)
                files = {
                    "image": ("init.png", init_bytes, "image/png"),
                    "prompt": (None, prompt),
                    "n": (None, "1"),
                    "size": (None, size_str),
                    "output_format": (None, output_format)
                }
                if mask_bytes:
                    files["mask"] = ("mask.png", mask_bytes, "image/png")
                try:
                    resp = httpx.post(
                        url,
                        headers={
                            "api-key": self.azure_api_key,
                            # DO NOT set content-type manually; httpx sets multipart boundary
                        },
                        files=files,
                        timeout=180.0
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    try:
                        b64_data = data["data"][0]["b64_json"]
                    except (KeyError, IndexError):
                        raise ValueError(f"Unexpected Azure edit response structure: {data}")
                    print("✅ Azure edit complete")
                    return base64.b64decode(b64_data)
                except httpx.HTTPStatusError as e:
                    print(f"❌ Azure Edit HTTP Error: {e.response.status_code}")
                    print(f"Response: {e.response.text}")
                    print(f"🔍 Debug: endpoint={self.azure_endpoint} deployment={self.azure_deployment} version={self.azure_api_version}")
                    masked = (self.azure_api_key[:8] + '...' + self.azure_api_key[-4:]) if self.azure_api_key and len(self.azure_api_key) > 12 else '***'
                    print(f"🔍 Debug: api-key(masked)={masked}")
                    print(f"🔍 Debug: URL={url}")
                    raise
                except Exception as e:
                    print(f"❌ Azure edit error: {e}")
                    raise
            else:
                # Standard generations path
                print(f"🎨 Prompt: '{prompt[:120]}...'")
                print(f"📐 Requested size: {size_str}")
                print("🚀 Submitting request to Azure AI Foundry (synchronous generation)...")
                url = (
                    f"{self.azure_endpoint}/openai/deployments/"
                    f"{self.azure_deployment}/images/generations"
                    f"?api-version={self.azure_api_version}"
                )
                headers = {
                    "api-key": self.azure_api_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                }
                payload: Dict[str, Any] = {
                    "prompt": prompt,
                    "n": 1,
                    "size": size_str,
                    "output_format": output_format
                }
                try:
                    resp = httpx.post(url, headers=headers, json=payload, timeout=180.0)
                    resp.raise_for_status()
                    data = resp.json()
                    try:
                        b64_data = data["data"][0]["b64_json"]
                    except (KeyError, IndexError):
                        raise ValueError(f"Unexpected Azure response structure: {data}")
                    print("✅ Azure generation complete")
                    return base64.b64decode(b64_data)
                except httpx.HTTPStatusError as e:
                    print(f"❌ Azure HTTP Error: {e.response.status_code}")
                    print(f"Response: {e.response.text}")
                    print(f"🔍 Debug: endpoint={self.azure_endpoint} deployment={self.azure_deployment} version={self.azure_api_version}")
                    masked = (self.azure_api_key[:8] + '...' + self.azure_api_key[-4:]) if self.azure_api_key and len(self.azure_api_key) > 12 else '***'
                    print(f"🔍 Debug: api-key(masked)={masked}")
                    print(f"🔍 Debug: URL={url}")
                    print(f"🔍 Debug: payload={json.dumps(payload)}")
                    raise
                except Exception as e:
                    print(f"❌ Azure generation error: {e}")
                    raise
    
        # --- bfl provider path (extended scaffolding) ---
        aspect_ratio = _reduced_aspect_ratio(width, height)
        payload: Dict[str, Any] = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio
        }
    
        # Experimental pass-through
        if init_b64:
            payload["init_image"] = init_b64
            payload["mode"] = mode
            payload["strength"] = strength
        if mask_b64:
            payload["mask_image"] = mask_b64
            if mode == "txt2img":
                payload["mode"] = "inpaint"
    
        print(f"🎨 Prompt: '{prompt[:120]}...'")
        print(f"📐 Aspect Ratio: {aspect_ratio} (requested target {width}x{height})")
        if init_image_path:
            print(f"🖼  Init Image: {init_image_path} (mode={mode}, strength={strength})")
        if mask_image_path:
            print(f"🎭  Mask Image: {mask_image_path}")
        print("🚀 Submitting job to bfl.ai...")
    
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                create_data = await self._create_job(client, payload)
                job_id = create_data.get("id")
                polling_url = create_data.get("polling_url")
                print(f"🆔 Job ID: {job_id}")
                print(f"📡 Polling URL: {polling_url}")
    
                print("⏳ Polling for completion...")
                final_json = await self._poll_job(client, polling_url)
                print("✅ Job Ready. Extracting image...")
                image_bytes = self._extract_image_bytes(final_json)
                return image_bytes
            except httpx.HTTPStatusError as e:
                print(f"❌ HTTP Error: {e.response.status_code}")
                print(f"Response: {e.response.text}")
                raise
            except Exception as e:
                print(f"❌ Error generating image: {str(e)}")
                raise

    def save_image(self, image_data: bytes, output_path: str, target_size: Optional[Tuple[int, int]] = None, resize_mode: str = "lanczos") -> str:
        """
        Save (and optionally resize) image.

        Args:
            image_data: Raw bytes
            output_path: Destination path
            target_size: (width, height) if resizing desired
            resize_mode: lanczos|cubic|linear|nearest

        Returns:
            Absolute path
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        image = Image.open(io.BytesIO(image_data))
        original_size = image.size
        print(f"📏 Original returned size: {original_size}")

        if target_size and target_size != original_size:
            resize_filters = {
                'lanczos': Image.Resampling.LANCZOS,
                'cubic': Image.Resampling.BICUBIC,
                'linear': Image.Resampling.BILINEAR,
                'nearest': Image.Resampling.NEAREST
            }
            resample_filter = resize_filters.get(resize_mode, Image.Resampling.LANCZOS)
            print(f"🔄 Resizing to {target_size[0]}x{target_size[1]} via {resize_mode}...")
            image = image.resize(target_size, resample_filter)

        image.save(output_path, format='PNG', optimize=True)
        abs_path = str(output_path.absolute())
        print(f"✅ Saved: {abs_path}")
        return abs_path


@click.command()
@click.option('--prompt', '-p', required=True, help='Text prompt for image generation')
@click.option('--negative-prompt', '-np', default='', help='(Reserved) Negative prompt to avoid certain elements')
@click.option('--output', '-o', default=None, help='Output file path (default: output/flux_TIMESTAMP.png)')
@click.option('--width', '-w', default=1024, type=int, help='Target width (aspect ratio or size)')
@click.option('--height', '-h', default=1024, type=int, help='Target height (aspect ratio or size)')
@click.option(
    '--preset',
    type=click.Choice([
        'square-512', 'square-1024', 'square-2048', 'square-4096',
        'landscape-hd', 'landscape-2k', 'landscape-4k',
        'portrait-hd', 'portrait-2k', 'portrait-4k',
        'widescreen-hd', 'widescreen-2k', 'ultrawide'
    ], case_sensitive=False),
    help='Preset output resolution (used for optional client-side resize)'
)
@click.option(
    '--resize-mode',
    default='lanczos',
    type=click.Choice(['lanczos', 'cubic', 'linear', 'nearest'], case_sensitive=False),
    help='Resize algorithm (if resizing after download)'
)
@click.option('--guidance-scale', '-g', default=7.5, type=float, help='(Interface parity placeholder)')
@click.option('--steps', '-s', default=50, type=int, help='(Interface parity placeholder)')
@click.option('--seed', default=None, type=int, help='(Reserved) Seed for reproducibility')
@click.option('--init-image', type=click.Path(exists=True, dir_okay=False), help='Init image path for img2img / inpaint')
@click.option('--mask-image', type=click.Path(exists=True, dir_okay=False), help='Mask image path (white keep / black modify)')
@click.option('--mode', type=click.Choice(['txt2img','img2img','inpaint','mask'], case_sensitive=False), default='txt2img', help='Generation mode')
@click.option('--strength', default=0.75, type=float, help='Img2img strength (0.0-1.0)')
@click.option('--endpoint', envvar='BFL_ENDPOINT', help='Endpoint override (bfl: job endpoint / azure: base endpoint)')
@click.option('--api-key', envvar='BFL_API_KEY', help='API key override (bfl: BFL_API_KEY / azure: AZURE_AI_API_KEY)')
@click.option('--provider', envvar='FLUX_PROVIDER', type=click.Choice(['bfl', 'azure'], case_sensitive=False), help='Model provider: bfl (default) or azure')
@click.option('--azure-deployment', envvar='AZURE_FLUX_DEPLOYMENT', help='Azure deployment name (when provider=azure)')
@click.option('--azure-api-version', envvar='AZURE_API_VERSION', help='Azure API version (default 2024-05-01)')
def main(
    prompt: str,
    negative_prompt: str,
    output: Optional[str],
    width: int,
    height: int,
    preset: Optional[str],
    resize_mode: str,
    guidance_scale: float,
    steps: int,
    seed: Optional[int],
    init_image: Optional[str],
    mask_image: Optional[str],
    mode: str,
    strength: float,
    endpoint: Optional[str],
    api_key: Optional[str],
    provider: Optional[str],
    azure_deployment: Optional[str],
    azure_api_version: Optional[str]
):
    """
    Flux Image Generator (multi-provider)

    Providers:
        bfl   -> bfl.ai async job + polling (aspect_ratio)
        azure -> Azure AI Foundry synchronous (size WxH)

    Example:
        python flux_generator.py --provider bfl --prompt "A beautiful landscape" --width 2048 --height 2048
        python flux_generator.py --provider azure --prompt "A beautiful landscape" --width 1024 --height 1024
    """
    provider = (provider or os.getenv("FLUX_PROVIDER") or "bfl").lower()
    banner = "🚀 Flux Image Generator v2.1"
    print(f"{banner} | Provider: {provider}")
    print("=" * 60)

    # Preset resolutions (client-side resize target)
    presets = {
        'square-512': (512, 512),
        'square-1024': (1024, 1024),
        'square-2048': (2048, 2048),
        'square-4096': (4096, 4096),
        'landscape-hd': (1920, 1080),
        'landscape-2k': (2560, 1440),
        'landscape-4k': (3840, 2160),
        'portrait-hd': (1080, 1920),
        'portrait-2k': (1440, 2560),
        'portrait-4k': (2160, 3840),
        'widescreen-hd': (1792, 1024),
        'widescreen-2k': (2560, 1080),
        'ultrawide': (3440, 1440),
    }

    if preset:
        target_width, target_height = presets[preset]
        print(f"📐 Using preset '{preset}': {target_width}x{target_height}")
    else:
        target_width = width
        target_height = height

    if target_width < 256 or target_height < 256:
        print("❌ Minimum target resolution is 256x256")
        sys.exit(1)
    if target_width > 8192 or target_height > 8192:
        print("❌ Maximum target resolution is 8192x8192")
        sys.exit(1)

    if output is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = f"output/flux_{target_width}x{target_height}_{timestamp}.png"

    try:
        generator = FluxImageGenerator(
            endpoint=endpoint,
            api_key=api_key,
            provider=provider,
            azure_deployment=azure_deployment,
            azure_api_version=azure_api_version
        )

        async def generate():
            img_bytes = await generator.generate_image(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=target_width,
                height=target_height,
                guidance_scale=guidance_scale,
                num_inference_steps=steps,
                seed=seed,
                init_image_path=init_image,
                mask_image_path=mask_image,
                strength=strength,
                mode=mode
            )
            return img_bytes

        if provider == "azure":
            print("⏳ Generating image (Azure synchronous call)...")
        else:
            print("⏳ Generating image (asynchronous job + polling)...")
        image_data = asyncio.run(generate())

        # Save (with optional resize – if future API returns fixed resolution different from target)
        saved_path = generator.save_image(
            image_data,
            output,
            target_size=(target_width, target_height),
            resize_mode=resize_mode
        )

        print("=" * 60)
        print("🎉 Image generation complete!")
        print(f"📍 Location: {saved_path}")

        image = Image.open(saved_path)
        print(f"📊 Image info: {image.format} {image.size[0]}x{image.size[1]} {image.mode}")

    except ValueError as e:
        print(f"❌ Configuration error: {str(e)}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()