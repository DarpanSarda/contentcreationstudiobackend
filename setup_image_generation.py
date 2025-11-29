#!/usr/bin/env python3
"""
Setup script for image generation with CPU optimization.

This script:
1. Checks system requirements
2. Tests PyTorch installation
3. Downloads the model (with progress)
4. Validates the setup
5. Generates a test image

Usage:
    python setup_image_generation.py
"""

import sys
import os
from pathlib import Path


def check_python_version():
    """Check if Python version is 3.8+"""
    print("Checking Python version...")
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"❌ Python 3.8+ required. Current: {version.major}.{version.minor}")
        return False
    print(f"✅ Python {version.major}.{version.minor}.{version.micro}")
    return True


def check_dependencies():
    """Check if required packages are installed"""
    print("\nChecking dependencies...")

    required = {
        "torch": "PyTorch",
        "diffusers": "Diffusers",
        "transformers": "Transformers",
        "accelerate": "Accelerate",
        "PIL": "Pillow"
    }

    missing = []
    for module, name in required.items():
        try:
            __import__(module)
            print(f"✅ {name}")
        except ImportError:
            print(f"❌ {name} not installed")
            missing.append(name)

    if missing:
        print(f"\n❌ Missing packages: {', '.join(missing)}")
        print("\nInstall with:")
        print("  pip install -r requirements-image-gen.txt")
        return False

    return True


def check_system_resources():
    """Check RAM and disk space"""
    print("\nChecking system resources...")

    try:
        import psutil

        # Check RAM
        mem = psutil.virtual_memory()
        ram_gb = mem.total / (1024**3)
        print(f"📊 RAM: {ram_gb:.1f} GB total, {mem.available / (1024**3):.1f} GB available")

        if ram_gb < 8:
            print("⚠️  Warning: 8GB+ RAM recommended for image generation")

        # Check disk space
        disk = psutil.disk_usage(os.getcwd())
        disk_free_gb = disk.free / (1024**3)
        print(f"💾 Disk: {disk_free_gb:.1f} GB free")

        if disk_free_gb < 10:
            print("⚠️  Warning: 10GB+ free space recommended")

    except ImportError:
        print("⚠️  psutil not installed, skipping resource check")
        print("   Install with: pip install psutil")


def test_pytorch():
    """Test PyTorch installation and device"""
    print("\nTesting PyTorch...")

    try:
        import torch

        print(f"✅ PyTorch version: {torch.__version__}")

        # Check CUDA
        if torch.cuda.is_available():
            print(f"🎮 CUDA available: {torch.cuda.get_device_name(0)}")
            print(f"   VRAM: {torch.cuda.get_device_properties(0).total_memory / (1024**3):.1f} GB")
        else:
            print("💻 Running on CPU (no CUDA detected)")
            print("   Expected generation time: 60-90 seconds per image")

        # Test tensor creation
        x = torch.randn(3, 3)
        print(f"✅ Tensor operations working")

        return True

    except Exception as e:
        print(f"❌ PyTorch test failed: {e}")
        return False


def download_model():
    """Download and cache the model"""
    print("\nDownloading model (this may take a few minutes on first run)...")

    try:
        from diffusers import StableDiffusionPipeline
        import torch

        model_name = os.getenv("DIFFUSION_MODEL", "runwayml/stable-diffusion-v1-5")
        print(f"📦 Model: {model_name}")

        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32

        print("⏬ Downloading... (this will only happen once)")
        pipe = StableDiffusionPipeline.from_pretrained(
            model_name,
            torch_dtype=dtype,
            safety_checker=None,
            requires_safety_checker=False
        )

        print("✅ Model downloaded and cached")
        print(f"   Cache location: {Path.home() / '.cache' / 'huggingface'}")

        return True

    except Exception as e:
        print(f"❌ Model download failed: {e}")
        return False


def generate_test_image():
    """Generate a test image to validate setup"""
    print("\nGenerating test image...")

    try:
        from diffusers import StableDiffusionPipeline
        import torch
        from datetime import datetime

        model_name = os.getenv("DIFFUSION_MODEL", "runwayml/stable-diffusion-v1-5")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32

        # Load pipeline
        print("🔄 Loading model...")
        pipe = StableDiffusionPipeline.from_pretrained(
            model_name,
            torch_dtype=dtype,
            safety_checker=None,
            requires_safety_checker=False
        )
        pipe = pipe.to(device)

        if device == "cpu":
            pipe.enable_attention_slicing(1)
            print("✅ CPU optimizations enabled")

        # Generate test image
        prompt = "a beautiful sunset over mountains, landscape photography"
        print(f"🎨 Prompt: {prompt}")
        print(f"⏱️  Generating on {device.upper()}...")

        start_time = datetime.now()

        result = pipe(
            prompt=prompt,
            num_inference_steps=20,  # Faster for test
            guidance_scale=7.5,
            height=512,
            width=512
        )

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # Save image
        test_dir = Path("./test_images")
        test_dir.mkdir(exist_ok=True)

        image_path = test_dir / f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        result.images[0].save(image_path)

        print(f"✅ Test image generated in {duration:.1f} seconds")
        print(f"   Saved to: {image_path}")

        # Performance assessment
        if device == "cpu":
            if duration < 60:
                print("🚀 Excellent CPU performance!")
            elif duration < 120:
                print("✅ Good CPU performance")
            else:
                print("⚠️  Slower than expected - check CPU usage")
        else:
            if duration < 10:
                print("🚀 Excellent GPU performance!")
            elif duration < 30:
                print("✅ Good GPU performance")
            else:
                print("⚠️  Slower than expected GPU performance")

        return True

    except Exception as e:
        print(f"❌ Test image generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def create_env_file():
    """Create/update .env file with image generation settings"""
    print("\nConfiguring environment...")

    env_path = Path(".env")
    env_content = []

    # Read existing .env if it exists
    if env_path.exists():
        with open(env_path, 'r') as f:
            env_content = f.readlines()

    # Check if image settings already exist
    has_model = any("DIFFUSION_MODEL" in line for line in env_content)
    has_path = any("IMAGE_STORAGE_PATH" in line for line in env_content)

    if not has_model or not has_path:
        # Add image generation settings
        if not has_model:
            env_content.append("\n# Image Generation\n")
            env_content.append("DIFFUSION_MODEL=runwayml/stable-diffusion-v1-5\n")

        if not has_path:
            env_content.append("IMAGE_STORAGE_PATH=./generated_images\n")

        # Write back to .env
        with open(env_path, 'w') as f:
            f.writelines(env_content)

        print("✅ Updated .env file with image generation settings")
    else:
        print("✅ Image generation settings already in .env")


def main():
    """Run all setup checks"""
    print("=" * 60)
    print("Image Generation Setup - CPU Optimized")
    print("=" * 60)

    # Run checks
    checks = [
        ("Python Version", check_python_version),
        ("Dependencies", check_dependencies),
        ("System Resources", lambda: (check_system_resources(), True)[1]),
        ("PyTorch", test_pytorch),
    ]

    for name, check_func in checks:
        if not check_func():
            print(f"\n❌ Setup failed at: {name}")
            print("\nPlease fix the issues above and run again.")
            return False

    # Create .env if needed
    create_env_file()

    # Download model
    if not download_model():
        print("\n⚠️  Model download failed, but you can try generating images anyway")

    # Optional: Generate test image
    print("\n" + "=" * 60)
    response = input("Generate a test image to validate setup? (y/n): ")

    if response.lower() in ['y', 'yes']:
        generate_test_image()

    # Success!
    print("\n" + "=" * 60)
    print("✅ Setup complete!")
    print("=" * 60)

    print("\nNext steps:")
    print("1. Start the server: uvicorn main:app --reload")
    print("2. Use the /agent/generate-image endpoint")
    print("3. Check CPU_IMAGE_GENERATION.md for optimization tips")

    print("\nQuick test with curl:")
    print("""
    curl -X POST http://localhost:8000/agent/generate-image \\
      -H "Authorization: Bearer YOUR_TOKEN" \\
      -H "Content-Type: application/json" \\
      -d '{
        "prompt": "a serene mountain landscape",
        "style": "realistic",
        "aspect_ratio": "1:1",
        "num_images": 1
      }'
    """)

    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
