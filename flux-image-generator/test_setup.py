#!/usr/bin/env python3
"""
Multi-provider setup validation for Flux Image Generator (bfl / azure)

Checks:
  1. Dependencies
  2. Environment variables (provider-aware)
  3. Output directory
  4. Basic generator initialization
  5. Dry-run generation readiness (no actual network image fetch for azure unless credentials present)

Usage:
  python test_setup.py
Optional env:
  FLUX_PROVIDER = bfl | azure   (default: bfl)
"""

import os
import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def check_dependencies():
    """Check if all required dependencies are installed (core set)."""
    print("🔍 Checking dependencies...")

    required_modules = {
        'click': 'click',
        'httpx': 'httpx',
        'PIL': 'Pillow',
        'dotenv': 'python-dotenv',
        'tqdm': 'tqdm',
        'colorama': 'colorama'
    }
    # Optional (present in legacy script but not required now)
    optional_modules = {
        'aiohttp': 'aiohttp',
        'aiofiles': 'aiofiles'
    }

    missing = []
    for module, package in required_modules.items():
        try:
            __import__(module)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} - Not installed (required)")
            missing.append(package)

    for module, package in optional_modules.items():
        try:
            __import__(module)
            print(f"  ✅ {package} (optional)")
        except ImportError:
            print(f"  ⚠️  {package} - Not installed (optional)")

    if missing:
        print(f"\n⚠️  Missing required packages: {', '.join(missing)}")
        print("   Run: pip install -r requirements.txt")
        return False

    print("  ✅ All required dependencies installed\n")
    return True


def check_environment(provider: str):
    """Check environment variables depending on provider."""
    print(f"🔍 Checking environment configuration (provider={provider})...")

    if provider == "bfl":
        api_key = os.getenv("BFL_API_KEY")
        endpoint = os.getenv("BFL_ENDPOINT", "https://api.bfl.ai/v1/flux-kontext-pro")
        if not api_key:
            print("  ❌ BFL_API_KEY not set")
            return False
        masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 16 else "***"
        print(f"  ✅ BFL_API_KEY: {masked_key}")
        print(f"  ✅ BFL_ENDPOINT: {endpoint}")
        print("  ✅ Environment configured\n")
        return True

    if provider == "azure":
        endpoint = os.getenv('AZURE_AI_ENDPOINT')
        api_key = os.getenv('AZURE_AI_API_KEY')
        deployment = os.getenv('AZURE_FLUX_DEPLOYMENT') or os.getenv('AZURE_MODEL_DEPLOYMENT')
        version = os.getenv('AZURE_API_VERSION', '2024-05-01')

        missing = []
        if not endpoint: missing.append("AZURE_AI_ENDPOINT")
        if not api_key: missing.append("AZURE_AI_API_KEY")
        if not deployment: missing.append("AZURE_FLUX_DEPLOYMENT")
        if missing:
            print(f"  ❌ Missing: {', '.join(missing)}")
            return False

        masked_ep = endpoint[:32] + "..." if len(endpoint) > 35 else endpoint
        masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 16 else "***"
        print(f"  ✅ AZURE_AI_ENDPOINT: {masked_ep}")
        print(f"  ✅ AZURE_AI_API_KEY: {masked_key}")
        print(f"  ✅ AZURE_FLUX_DEPLOYMENT: {deployment}")
        print(f"  ✅ AZURE_API_VERSION: {version}")
        print("  ✅ Environment configured\n")
        return True

    print("  ❌ Unknown provider (expected bfl|azure)")
    return False


def check_directories():
    """Check if required directories exist"""
    print("🔍 Checking directories...")
    
    output_dir = Path("output")
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        print("  📁 Created output directory")
    else:
        print("  ✅ Output directory exists")
    
    print()
    return True


async def test_connection(provider: str):
    """Test initializing the generator (and minimal provider-specific readiness)."""
    print(f"🔍 Testing generator initialization (provider={provider})...")
    try:
        from flux_generator import FluxImageGenerator
        generator = FluxImageGenerator(provider=provider)
        # Do not actually fire a generation to avoid consumption
        print("  ✅ Successfully initialized FluxImageGenerator")
        if provider == "bfl":
            print("  ℹ️  bfl mode uses async job + polling; network test deferred to real generation.")
        else:
            print("  ℹ️  Azure mode will call synchronous images endpoint at runtime.")
        print()
        return True
    except ValueError as e:
        print(f"  ❌ Configuration error: {e}")
        return False
    except Exception as e:
        print(f"  ❌ Unexpected error: {e}")
        return False


async def test_small_generation(provider: str):
    """Dry-run style test indicating readiness (no real network call)."""
    print("🔍 Testing generation readiness (dry-run)...")
    try:
        from flux_generator import FluxImageGenerator
        FluxImageGenerator(provider=provider)  # re-init quick
        if provider == "azure":
            print("  ℹ️  To fully test, run an actual prompt with --provider azure")
        else:
            print("  ℹ️  To fully test, run an actual prompt (will poll job)")
        print("  ✅ Ready for real generation\n")
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def print_summary(results):
    """Print a summary of the test results"""
    print("=" * 60)
    print("📊 Setup Test Summary")
    print("=" * 60)
    
    all_passed = all(results.values())
    
    for test, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test}: {status}")
    
    print("=" * 60)
    
    if all_passed:
        print("🎉 All tests passed! Your setup is ready.")
        print("\nYou can now run:")
        print("  python flux_generator.py --prompt 'Your prompt here'")
    else:
        print("⚠️  Some tests failed. Please fix the issues above.")
        print("\nFor help, see USAGE.md")
    
    print("=" * 60)


async def main():
    """Run all setup tests."""
    provider = os.getenv("FLUX_PROVIDER", "bfl").lower()
    print("=" * 60)
    print(f"🧪 Flux Image Generator - Setup Test (provider={provider})")
    print("=" * 60)
    print()

    results = {}

    # Dependencies
    results['Dependencies'] = check_dependencies()

    # Environment
    results['Environment'] = check_environment(provider)

    # Directories
    results['Directories'] = check_directories()

    # Connection (only if env ok)
    if results['Environment']:
        results['Connection'] = await test_connection(provider)
    else:
        results['Connection'] = False
        print("⚠️  Skipping connection test (environment not configured)\n")

    # Generation readiness (only if connection ok)
    if results['Connection']:
        results['Generation'] = await test_small_generation(provider)
    else:
        results['Generation'] = False
        print("⚠️  Skipping generation test (connection not established)\n")

    print_summary(results)
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)