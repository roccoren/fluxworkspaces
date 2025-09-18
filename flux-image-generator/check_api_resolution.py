#!/usr/bin/env python3
"""
bfl.ai 诊断脚本：测试不同宽高输入（转换为 aspect_ratio）在 Flux (Kontext Pro) 接口上的行为，
并记录：
  - 提交的最简比例
  - 轮询耗时
  - 返回图像是否为 base64 或 URL
  - 实际图像分辨率（若可获取）
  - 保存样例文件

使用环境变量：
  BFL_API_KEY       (必填)
  BFL_ENDPOINT      (可选，默认 https://api.bfl.ai/v1/flux-kontext-pro)
  POLL_INTERVAL     (可选，默认 1.0)
  TIMEOUT_SECONDS   (可选，默认 300)

示例:
  python3 check_api_resolution.py
"""

import os
import io
import math
import base64
import asyncio
import time
from typing import List, Tuple, Dict, Any

import httpx
from PIL import Image
from dotenv import load_dotenv

load_dotenv()


def reduce_ratio(w: int, h: int) -> str:
    if w <= 0 or h <= 0:
        return "1:1"
    g = math.gcd(w, h)
    return f"{w//g}:{h//g}"


async def submit_job(client: httpx.AsyncClient, endpoint: str, api_key: str, prompt: str, aspect_ratio: str) -> Dict[str, Any]:
    payload = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio
    }
    r = await client.post(
        endpoint,
        headers={
            "x-key": api_key,
            "accept": "application/json",
            "Content-Type": "application/json"
        },
        json=payload
    )
    r.raise_for_status()
    data = r.json()
    if "polling_url" not in data:
        raise ValueError(f"Create response missing polling_url: {data}")
    return data


async def poll_job(client: httpx.AsyncClient, api_key: str, polling_url: str, poll_interval: float, timeout: float) -> Dict[str, Any]:
    start = time.time()
    while True:
        if time.time() - start > timeout:
            raise TimeoutError(f"Polling timed out after {timeout}s")
        r = await client.get(
            polling_url,
            headers={
                "x-key": api_key,
                "accept": "application/json"
            }
        )
        r.raise_for_status()
        data = r.json()
        status = data.get("status")
        if status == "Ready":
            return data
        if status in {"Error", "Failed"}:
            raise RuntimeError(f"Job failed: {data}")
        await asyncio.sleep(poll_interval)


def extract_image_bytes(sample: str) -> bytes:
    if sample.startswith("http"):
        resp = httpx.get(sample, timeout=60)
        resp.raise_for_status()
        return resp.content
    return base64.b64decode(sample)


async def run_diagnostics():
    api_key = os.getenv("BFL_API_KEY")
    endpoint = (os.getenv("BFL_ENDPOINT") or "https://api.bfl.ai/v1/flux-kontext-pro").rstrip("/")
    poll_interval = float(os.getenv("POLL_INTERVAL", "1.0"))
    timeout_seconds = float(os.getenv("TIMEOUT_SECONDS", "300"))

    if not api_key:
        print("❌ 缺少 BFL_API_KEY。请在环境或 .env 中设置。")
        return

    # 测试的输入尺寸（用于生成 aspect_ratio + 本地期望）
    test_sizes: List[Tuple[int, int]] = [
        (1024, 1024),
        (2048, 2048),
        (1920, 1080),
        (1080, 1920),
        (1440, 2560),
        (3440, 1440),
        (1792, 1024),
    ]

    print("=" * 70)
    print("🔍 bfl.ai Flux (Kontext Pro) Aspect Ratio / 返回图像诊断")
    print("=" * 70)
    print(f"📍 Endpoint: {endpoint}")
    print(f"⏱ Poll Interval: {poll_interval}s  |  ⌛ Timeout: {timeout_seconds}s")
    print("=" * 70)

    os.makedirs("output/diagnostics", exist_ok=True)

    summary = []

    async with httpx.AsyncClient(timeout=60.0) as client:
        for (w, h) in test_sizes:
            ratio = reduce_ratio(w, h)
            print(f"\n📤 提交任务: 目标尺寸 {w}x{h} → aspect_ratio={ratio}")

            try:
                create_resp = await submit_job(client, endpoint, api_key, prompt="Diagnostic test image", aspect_ratio=ratio)
                polling_url = create_resp["polling_url"]
                job_id = create_resp.get("id")
                print(f"🆔 Job ID: {job_id}")
                print(f"📡 Polling: {polling_url}")

                t0 = time.time()
                final = await poll_job(client, api_key, polling_url, poll_interval, timeout_seconds)
                elapsed = time.time() - t0
                status = final.get("status")
                print(f"✅ Status: {status} (耗时 {elapsed:.1f}s)")

                sample = (final.get("result") or {}).get("sample")
                if not sample:
                    print("⚠️  未找到 result.sample 字段")
                    summary.append({
                        "target": f"{w}x{h}",
                        "ratio": ratio,
                        "status": status,
                        "returned_size": None,
                        "elapsed_s": round(elapsed, 2),
                        "note": "missing sample"
                    })
                    continue

                image_bytes = extract_image_bytes(sample)
                image = Image.open(io.BytesIO(image_bytes))
                actual_size = image.size
                save_name = f"output/diagnostics/diag_{ratio.replace(':','-')}_{actual_size[0]}x{actual_size[1]}.png"
                image.save(save_name)
                print(f"💾 保存: {save_name}")
                print(f"📏 实际返回尺寸: {actual_size[0]}x{actual_size[1]}")

                summary.append({
                    "target": f"{w}x{h}",
                    "ratio": ratio,
                    "status": status,
                    "returned_size": f"{actual_size[0]}x{actual_size[1]}",
                    "elapsed_s": round(elapsed, 2),
                    "note": "ok"
                })

            except Exception as e:
                print(f"❌ 失败: {e}")
                summary.append({
                    "target": f"{w}x{h}",
                    "ratio": ratio,
                    "status": "Error",
                    "returned_size": None,
                    "elapsed_s": None,
                    "note": str(e)
                })

            await asyncio.sleep(0.5)

    print("\n" + "=" * 70)
    print("📊 汇总")
    print("=" * 70)
    for item in summary:
        print(
            f"[{item['target']:>11} | {item['ratio']:>7}] "
            f"status={item['status']:<6} time={str(item['elapsed_s']):>5} "
            f"returned={item['returned_size'] or '-':>12} note={item['note']}"
        )

    # 保存 JSON 汇总
    import json
    with open("output/diagnostics/summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("\n📝 已写入: output/diagnostics/summary.json")
    print("✅ 诊断完成")


if __name__ == "__main__":
    asyncio.run(run_diagnostics())