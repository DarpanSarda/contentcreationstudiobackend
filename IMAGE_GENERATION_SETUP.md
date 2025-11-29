# Image Generation Setup Guide

This guide will help you set up the AI image generation feature using Stable Diffusion.

## Quick Start

### 1. Install Dependencies

```bash
# Install image generation dependencies
pip install -r requirements-image-gen.txt
```

### 2. Configure Environment

Add to your `.env` file:

```env
# Image Generation Configuration
DIFFUSION_MODEL=stabilityai/stable-diffusion-2-1
IMAGE_STORAGE_PATH=./generated_images
```

### 3. Test the Installation

```python
# Test script
import torch
from diffusers import StableDiffusionPipeline

print(f"PyTorch version: {torch.__version__}")
print(f"CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"CUDA device: {torch.cuda.get_device_name(0)}")
    print(f"CUDA memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
```

### 4. Generate Your First Image

```bash
curl -X POST http://localhost:8000/agent/generate-image \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A serene mountain landscape at sunset",
    "style": "realistic",
    "aspect_ratio": "16:9",
    "num_images": 1
  }'
```

## Hardware Requirements

### Minimum (CPU Only)
- **RAM**: 8GB
- **Storage**: 10GB free space
- **Generation Time**: 2-5 minutes per image
- **Quality**: Full quality

### Recommended (GPU)
- **GPU**: NVIDIA GPU with 6GB+ VRAM
- **RAM**: 16GB
- **Storage**: 10GB free space
- **Generation Time**: 10-30 seconds per image
- **Quality**: Full quality

### Optimal (High-End GPU)
- **GPU**: NVIDIA GPU with 12GB+ VRAM (RTX 3080/4080 or better)
- **RAM**: 32GB
- **Storage**: 20GB free space
- **Generation Time**: 5-15 seconds per image
- **Quality**: Full quality + advanced features

## Supported Models

### Stable Diffusion 2.1 (Default)
```env
DIFFUSION_MODEL=stabilityai/stable-diffusion-2-1
```
- **Size**: ~5GB
- **VRAM**: 4-6GB
- **Quality**: Excellent
- **Speed**: Fast
- **Best for**: General purpose

### Stable Diffusion 1.5
```env
DIFFUSION_MODEL=runwayml/stable-diffusion-v1-5
```
- **Size**: ~4GB
- **VRAM**: 3-5GB
- **Quality**: Very Good
- **Speed**: Very Fast
- **Best for**: Faster generation, lower VRAM

### Stable Diffusion XL
```env
DIFFUSION_MODEL=stabilityai/stable-diffusion-xl-base-1.0
```
- **Size**: ~7GB
- **VRAM**: 8-12GB
- **Quality**: Outstanding
- **Speed**: Slower
- **Best for**: Highest quality images

### Custom Models

You can use any HuggingFace diffusion model:

```env
DIFFUSION_MODEL=your-username/your-model-name
```

Popular community models:
- `prompthero/openjourney` - Midjourney-like style
- `dreamlike-art/dreamlike-photoreal-2.0` - Photorealistic
- `hakurei/waifu-diffusion` - Anime style

## Performance Optimization

### 1. Enable Memory Optimizations

The implementation automatically enables:
- Attention slicing (reduces VRAM usage)
- xformers (faster inference on NVIDIA GPUs)

### 2. Adjust Quality Settings

Edit [ImageAgent.py](agents/ImageAgent.py#L548):

```python
# Fast generation (15-20 steps)
num_inference_steps=20,  # Faster
guidance_scale=7.0,      # Slightly less faithful

# Balanced (30 steps) - Default
num_inference_steps=30,  # Good balance
guidance_scale=7.5,      # Standard

# High quality (50+ steps)
num_inference_steps=50,  # Slower but better
guidance_scale=8.0,      # Very faithful to prompt
```

### 3. Use Lower Precision (GPU Only)

The implementation uses `torch.float16` on CUDA automatically, reducing VRAM usage by 50%.

### 4. Batch Processing

For multiple images, they're generated sequentially to avoid OOM errors.

## Troubleshooting

### "CUDA out of memory"

**Solution 1: Use a smaller model**
```env
DIFFUSION_MODEL=runwayml/stable-diffusion-v1-5
```

**Solution 2: Reduce image size**
Request smaller aspect ratios (1:1 instead of 16:9)

**Solution 3: Use CPU**
Set environment variable:
```env
CUDA_VISIBLE_DEVICES=""
```

### "Model download is slow"

**Solution**: The first run downloads ~5GB. Subsequent runs use cached model.

Model cache location:
- Linux/Mac: `~/.cache/huggingface/`
- Windows: `C:\Users\{username}\.cache\huggingface\`

### "ImportError: cannot import diffusers"

**Solution**: Install dependencies
```bash
pip install -r requirements-image-gen.txt
```

### "Generation is too slow"

**On CPU**: Expected. Each image takes 2-5 minutes.

**On GPU**: Check CUDA installation:
```python
import torch
print(torch.cuda.is_available())  # Should be True
```

**Solution**: Install CUDA-enabled PyTorch:
```bash
# For CUDA 11.8
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118

# For CUDA 12.1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```

### "xformers warning"

This is optional. Install for 20-30% speedup on NVIDIA GPUs:
```bash
pip install xformers
```

## Advanced Configuration

### Custom Schedulers

Edit [ImageAgent.py](agents/ImageAgent.py#L107) to use different schedulers:

```python
from diffusers import (
    StableDiffusionPipeline,
    EulerAncestralDiscreteScheduler,  # More creative
    DPMSolverMultistepScheduler,      # Faster
    PNDMScheduler                      # Original
)

# After loading pipeline
self.pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(
    self.pipe.scheduler.config
)
```

### Image-to-Image

For image editing, use `StableDiffusionImg2ImgPipeline`:

```python
from diffusers import StableDiffusionImg2ImgPipeline

pipe = StableDiffusionImg2ImgPipeline.from_pretrained(...)
```

### ControlNet

For precise control (pose, depth, edges):

```python
from diffusers import StableDiffusionControlNetPipeline, ControlNetModel

controlnet = ControlNetModel.from_pretrained("lllyasviel/sd-controlnet-canny")
pipe = StableDiffusionControlNetPipeline.from_pretrained(
    "runwayml/stable-diffusion-v1-5",
    controlnet=controlnet
)
```

## API Reference

### Generate Image

**Endpoint**: `POST /agent/generate-image`

**Request**:
```json
{
  "prompt": "A futuristic cityscape at sunset",
  "style": "cyberpunk",
  "aspect_ratio": "16:9",
  "negative_prompt": "blurry, low quality",
  "enhance_prompt": true,
  "num_images": 2
}
```

**Response**:
```json
{
  "message": "Images generated successfully",
  "image_id": 123,
  "original_prompt": "A futuristic cityscape at sunset",
  "enhanced_prompt": "A futuristic cityscape at sunset, cyberpunk style, neon lights...",
  "style": "cyberpunk",
  "images": [
    {
      "url": "/images/1/20240115_120000_A_futuristic_cityscape_at_sunset_0.png",
      "path": "1/20240115_120000_A_futuristic_cityscape_at_sunset_0.png",
      "seed": 0,
      "width": 1920,
      "height": 1080,
      "format": "png"
    }
  ],
  "metadata": {
    "num_images": 2,
    "prompt_enhanced": true,
    "style": "cyberpunk",
    "aspect_ratio": "16:9"
  }
}
```

### Get Image

**Endpoint**: `GET /agent/generate-image/{image_id}`

Returns full image data including all generated variants.

### List Images

**Endpoint**: `GET /agent/generate-image?limit=20&offset=0`

Returns paginated list of user's images.

### Delete Image

**Endpoint**: `DELETE /agent/generate-image/{image_id}`

Deletes image metadata (files remain on disk for recovery).

### Get Styles

**Endpoint**: `GET /agent/styles`

Returns supported styles and aspect ratios.

## Best Practices

### 1. Prompt Engineering

**Good prompts**:
- Be specific and detailed
- Include style keywords
- Mention lighting, colors, composition
- Use artist names or art movements

**Example**:
```
"A majestic dragon perched on a mountain peak, golden hour lighting,
cinematic composition, detailed scales, fantasy art style,
trending on artstation, 8k resolution"
```

### 2. Negative Prompts

Always include quality-related negatives:
```
"blurry, low quality, distorted, deformed, ugly, bad anatomy,
watermark, signature, text"
```

### 3. Style Selection

Match style to content:
- Portraits → realistic, oil-painting
- Landscapes → realistic, watercolor
- Characters → anime, cartoon
- Concepts → cyberpunk, fantasy
- Product → 3d-render, minimalist

### 4. Aspect Ratios

Choose based on use case:
- Social media posts → 1:1
- Desktop wallpapers → 16:9
- Mobile wallpapers → 9:16
- Prints → 4:3

### 5. Batch Generation

Request 2-4 variations to get the best result.

## Cost Considerations

### Local Generation (Recommended)
- **Cost**: Free (electricity only)
- **Privacy**: Images never leave your server
- **Speed**: Fast with GPU
- **Scalability**: Limited by hardware

### Cloud APIs (Alternative)
- **Replicate**: ~$0.0023 per second (~$0.07 per image)
- **Stability.ai**: ~$0.002 per image
- **OpenAI DALL-E**: ~$0.02 per image

For high volume (>1000 images/month), local generation is more cost-effective.

## Security & Privacy

### Image Storage
- Images saved to `./generated_images/{user_id}/`
- User isolation via directory structure
- Static file serving requires authentication (configure as needed)

### Model Storage
- Models cached in `~/.cache/huggingface/`
- Shared across all users
- No user data in cached models

### Privacy
- All generation happens locally
- No data sent to external APIs
- Full control over generated content

## Production Deployment

### 1. Use GPU Instances
- AWS: p3.2xlarge (V100), g4dn.xlarge (T4)
- GCP: n1-standard-4 + NVIDIA T4
- Azure: NC6s v3 (V100)

### 2. Load Balancing
- Use Redis queue for generation tasks
- Separate worker processes for GPU utilization
- Scale workers based on queue depth

### 3. Caching
- Cache generated images in CDN
- Store embeddings for duplicate detection
- Implement rate limiting per user

### 4. Monitoring
- Track generation time
- Monitor GPU memory usage
- Log failed generations
- Alert on model loading failures

## Support

For issues:
1. Check logs for detailed errors
2. Verify CUDA installation (GPU users)
3. Ensure sufficient disk space
4. Review hardware requirements

## License

Stable Diffusion models have specific licenses. Check model cards on HuggingFace before commercial use.

**Recommended for commercial use**:
- Stable Diffusion 2.1 (CreativeML OpenRAIL++-M)
- Stable Diffusion XL (CreativeML OpenRAIL++-M)
