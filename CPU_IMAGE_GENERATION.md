# CPU Image Generation Guide

This guide optimizes image generation for CPU-only systems.

## Quick Setup for CPU

### 1. Install CPU-Optimized PyTorch

```bash
# Install CPU-only PyTorch (smaller download, faster)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# Install other dependencies
pip install diffusers transformers accelerate pillow safetensors
```

### 2. Use Lighter Model

For faster CPU generation, use Stable Diffusion 1.5:

```env
# .env file
DIFFUSION_MODEL=runwayml/stable-diffusion-v1-5
IMAGE_STORAGE_PATH=./generated_images
```

**Why SD 1.5?**
- Smaller model (~4GB vs ~5GB)
- Faster inference on CPU
- Good quality for most use cases

### 3. Performance Expectations

**Stable Diffusion 1.5 on CPU:**
- **512x512 (1:1)**: ~60-90 seconds per image
- **768x512 (16:9)**: ~90-120 seconds per image
- **1024x1024 (1:1)**: ~120-180 seconds per image

**First run**: Add 2-5 minutes for model download and loading.

## Optimization Tips

### 1. Reduce Image Size

Request smaller images for faster generation:

```json
{
  "prompt": "A serene mountain landscape",
  "aspect_ratio": "1:1",  // Faster than 16:9
  "num_images": 1          // Generate one at a time
}
```

### 2. Use Fewer Inference Steps

The implementation automatically uses 20 steps on CPU (vs 30 on GPU):
- 20 steps: ~60 seconds (good quality)
- 15 steps: ~45 seconds (acceptable quality)
- 30 steps: ~90 seconds (best quality)

To customize, edit [ImageAgent.py:553](agents/ImageAgent.py:553):

```python
num_steps = 15  # Faster, slightly lower quality
```

### 3. Batch Smartly

Generate 2-3 images sequentially rather than 4 at once:

```json
{
  "num_images": 2  // Better than 4 on CPU
}
```

### 4. Use Prompt Enhancement

Let the LLM improve your prompt (adds ~2 seconds but better results):

```json
{
  "prompt": "mountain landscape",
  "enhance_prompt": true  // Recommended
}
```

## Recommended Aspect Ratios for CPU

**Fastest (512x512):**
```json
{"aspect_ratio": "1:1"}  // ~60 seconds
```

**Balanced (smaller 16:9):**
Custom dimensions: 512x288 or 768x432
- Edit `_get_dimensions()` to add these sizes

**Avoid on CPU:**
- 1920x1080 (very slow, ~3-5 minutes)
- Multiple large images

## CPU-Friendly Workflow

### Option 1: Generate Small, Upscale Later

1. Generate 512x512 quickly
2. Use external upscaler (Topaz, waifu2x)
3. Final result: High quality in less total time

### Option 2: Overnight Batch

For large batches, run overnight:
- 100 images × 90 seconds = 2.5 hours
- Set up queue system
- Check results in the morning

### Option 3: Use Cloud API for High Volume

For >10 images/day, consider cloud APIs:
- Replicate: ~$0.002 per image
- Stability.ai: ~$0.002 per image
- Better cost/time than running CPU 24/7

## System Requirements for CPU

### Minimum
- **CPU**: 4 cores, 2.5GHz+
- **RAM**: 8GB (16GB recommended)
- **Storage**: 10GB free
- **Generation**: ~2-3 minutes per image

### Recommended
- **CPU**: 8 cores, 3.0GHz+ (Ryzen 5/7, Intel i5/i7)
- **RAM**: 16GB
- **Storage**: 20GB free
- **Generation**: ~60-90 seconds per image

### Optimal
- **CPU**: 12+ cores, 3.5GHz+ (Ryzen 9, Intel i9, Threadripper)
- **RAM**: 32GB
- **Storage**: 50GB free
- **Generation**: ~40-60 seconds per image

## Alternative: Tiny Model

For fastest CPU generation, use smaller models:

### Tiny Stable Diffusion
```env
DIFFUSION_MODEL=nota-ai/bk-sdm-tiny
```
- **Size**: ~1.5GB
- **Speed**: 2x faster than SD 1.5
- **Quality**: Lower, but usable

### Distilled Models
```env
DIFFUSION_MODEL=segmind/small-sd
```
- **Size**: ~2GB
- **Speed**: 1.5x faster
- **Quality**: Good balance

## Monitoring CPU Usage

Check resource usage during generation:

### Windows
```powershell
# Task Manager > Performance
# Watch CPU and RAM usage
```

### Linux/Mac
```bash
htop  # Install: sudo apt install htop
```

### Python Script
```python
import psutil
import time

# Before generation
start_cpu = psutil.cpu_percent(interval=1)
start_mem = psutil.virtual_memory().percent

# ... generate image ...

# After generation
end_cpu = psutil.cpu_percent(interval=1)
end_mem = psutil.virtual_memory().percent

print(f"CPU: {start_cpu}% -> {end_cpu}%")
print(f"RAM: {start_mem}% -> {end_mem}%")
```

## Troubleshooting CPU Generation

### "Generation is taking too long"

**Normal for CPU**:
- First image: 3-5 minutes (includes model loading)
- Subsequent images: 60-90 seconds

**If slower than expected**:
1. Check CPU usage (should be 80-100%)
2. Close other applications
3. Use smaller model (SD 1.5 instead of 2.1)
4. Reduce inference steps to 15

### "Out of memory"

**Solution 1**: Close other applications
```bash
# Windows: Close Chrome, Discord, etc.
# Linux: free -h  # Check available RAM
```

**Solution 2**: Use smaller model
```env
DIFFUSION_MODEL=runwayml/stable-diffusion-v1-5
```

**Solution 3**: Enable swap (Linux)
```bash
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### "CPU temperature high"

**Monitor temperature**:
- Keep below 80°C
- Good cooling essential
- Consider laptop cooling pad

**Reduce load**:
- Generate fewer images simultaneously
- Add delays between generations
- Improve case airflow

## Cost Analysis: CPU vs Cloud

### CPU (Local)
**Cost per image**: $0.0003 (electricity: ~90 seconds × $0.12/kWh)

**Pros**:
- Complete privacy
- No API limits
- Free after hardware
- Unlimited generations

**Cons**:
- Slower (60-90 seconds)
- Ties up computer
- Electricity cost

### Cloud API
**Cost per image**: $0.002-$0.020

**Pros**:
- Very fast (5-10 seconds)
- No local resources
- Latest models

**Cons**:
- Ongoing costs
- Requires internet
- Privacy concerns

### Break-even Point
- Daily usage <5 images: CPU is fine
- Daily usage 5-20 images: CPU recommended
- Daily usage 20-50 images: CPU or cloud both viable
- Daily usage >50 images: Cloud more cost-effective

## Best Practices for CPU

### 1. Generate During Idle Time
- Lunch breaks
- Overnight
- While in meetings
- Background during other work

### 2. Use Descriptive Prompts
Better prompts = fewer regenerations:
```
Good: "A serene mountain landscape at sunset with snow-capped peaks"
Bad: "mountain"
```

### 3. Leverage Styles
Use built-in styles for better results:
```json
{
  "prompt": "forest scene",
  "style": "watercolor"  // Adds style modifiers automatically
}
```

### 4. Start Small
Test with 1:1 aspect ratio before trying larger:
1. Generate 512x512 preview
2. If good, regenerate at higher resolution
3. Saves time on failed attempts

### 5. Reuse Seeds
Save good seeds for variations:
```json
// First generation returns seed: 42
// Later, request same seed for similar image
```

## Future Optimizations

### Potential Improvements
1. **ONNX Runtime**: 2x faster on CPU
2. **OpenVINO**: Intel CPU optimization
3. **Quantization**: Smaller model, faster inference
4. **Caching**: Reuse computations

### Experimental Features
- Multi-threading across cores
- Progressive generation (low-res preview first)
- Adaptive step count based on complexity

## Summary

**CPU image generation is viable for**:
- Low volume (<20 images/day)
- Privacy-focused workflows
- Learning and experimentation
- No GPU budget

**Key success factors**:
- Use SD 1.5 model
- Stick to 512x512 or 768x512
- Generate 1-2 images at a time
- Be patient (60-90 seconds is normal)
- Plan around idle time

**When to upgrade to GPU or cloud**:
- Need >20 images/day
- Speed is critical
- Want highest quality (SD XL)
- Batch processing required
