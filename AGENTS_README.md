# AI Agents Implementation Guide

This document provides an overview of the AI-powered agents implemented in the Content Creation Studio backend.

## Overview

The system includes three main AI agents:
1. **ResearchAgent** - Automated web research and analysis
2. **WritingAgent** - AI-powered content generation
3. **ImageGenerationAgent** - AI image generation with prompt enhancement

## Architecture

All agents follow a consistent architecture pattern:
- Service initialization (LLM, Embedding, Qdrant, Content)
- Main orchestration method (research/write/generate)
- Step-by-step pipeline execution
- Database storage via ContentService
- Vector storage in Qdrant for semantic search
- Structured error handling with success/error/message pattern

## 1. ResearchAgent

### Purpose
Performs automated web research with AI-powered analysis and summarization.

### Features
- Multi-query generation using LLM
- Web search with deduplication
- Context-aware research (uses past research)
- Comprehensive analysis with key findings
- Depth levels: basic, advanced, comprehensive

### Pipeline
1. Get context from previous research (Qdrant)
2. Generate 3-8 search queries based on depth
3. Execute multi-query web search
4. Analyze results with LLM
5. Structure research data
6. Save to PostgreSQL
7. Store embedding in Qdrant

### API Endpoints
- `POST /agent/research` - Start research task
- `GET /agent/research/{research_id}` - Get research by ID
- `GET /agent/research` - List all research
- `DELETE /agent/research/{research_id}` - Delete research

### Request Example
```json
{
  "topic": "Impact of AI on content creation",
  "depth": "advanced"
}
```

### Response Example
```json
{
  "message": "Research completed successfully",
  "research_id": 123,
  "summary": "...",
  "key_findings": ["...", "..."],
  "recommendations": ["...", "..."],
  "sources_count": 25
}
```

## 2. WritingAgent

### Purpose
Generates high-quality content based on research, with brand voice matching and SEO optimization.

### Features
- Research-based content generation
- Brand voice customization (from past content)
- Structured outline generation
- Grammar and tone improvement
- SEO metadata generation
- Multiple content types (article, blog, social)
- Three length options (short, medium, long)

### Pipeline
1. Get research data if provided
2. Get brand voice examples from Qdrant
3. Generate content outline
4. Generate full content based on outline
5. Improve content (grammar + tone)
6. Generate SEO metadata
7. Save to PostgreSQL
8. Store embedding in Qdrant

### API Endpoints
- `POST /agent/write` - Generate content
- `GET /agent/write/{content_id}` - Get content by ID

### Request Example
```json
{
  "research_id": 123,
  "topic": "Future of AI in Content Marketing",
  "content_type": "article",
  "tone": "professional",
  "length": "medium",
  "include_seo": true,
  "use_brand_voice": true
}
```

### Response Example
```json
{
  "message": "Content generated successfully",
  "content_id": 456,
  "title": "The Future of AI in Content Marketing",
  "content": "...",
  "word_count": 1250,
  "seo": {
    "seo_title": "...",
    "seo_description": "...",
    "keywords": ["ai", "content", "marketing"]
  }
}
```

### Content Types
- **article** - Long-form articles (5-8 sections)
- **blog** - Blog posts
- **social** - Social media content

### Tone Options
- professional
- casual
- friendly
- formal
- enthusiastic

### Length Options
- **short** - 3-5 sections, brief and concise
- **medium** - 5-8 sections, comprehensive
- **long** - 8-12 sections, detailed and thorough

## 3. ImageGenerationAgent

### Purpose
Generates AI images with prompt enhancement and style customization.

### Features
- LLM-powered prompt enhancement
- 12 supported styles
- 5 aspect ratios
- Negative prompt support
- Multi-image generation (1-4 images)
- Automatic metadata storage

### Pipeline
1. Validate options
2. Enhance prompt with LLM (optional)
3. Generate default negative prompt
4. Generate images via API
5. Save metadata to PostgreSQL
6. Store embedding in Qdrant

### API Endpoints
- `POST /agent/generate-image` - Generate images
- `GET /agent/generate-image/{image_id}` - Get image by ID
- `GET /agent/generate-image` - List all images
- `DELETE /agent/generate-image/{image_id}` - Delete image
- `GET /agent/styles` - Get supported styles and ratios

### Request Example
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

### Response Example
```json
{
  "message": "Images generated successfully",
  "image_id": 789,
  "original_prompt": "A futuristic cityscape at sunset",
  "enhanced_prompt": "A breathtaking futuristic cityscape at sunset...",
  "style": "cyberpunk",
  "images": [
    {
      "url": "https://...",
      "seed": 12345,
      "width": 1920,
      "height": 1080
    }
  ]
}
```

### Supported Styles
- realistic
- artistic
- cartoon
- anime
- 3d-render
- oil-painting
- watercolor
- sketch
- cyberpunk
- fantasy
- minimalist
- abstract

### Supported Aspect Ratios
- 1:1 (1024x1024) - Square
- 16:9 (1920x1080) - Landscape
- 9:16 (1080x1920) - Portrait
- 4:3 (1600x1200) - Standard
- 3:4 (1200x1600) - Vertical

### Image Generation API Integration

**Note:** The current implementation uses placeholder data. To enable actual image generation, integrate with one of the following:

#### Option 1: Stable Diffusion (Recommended)
```python
# Install: pip install replicate
import replicate

output = replicate.run(
    "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
    input={
        "prompt": enhanced_prompt,
        "negative_prompt": negative_prompt,
        "width": width,
        "height": height,
        "num_outputs": num_images
    }
)
```

#### Option 2: DALL-E (OpenAI)
```python
# Install: pip install openai
import openai

response = openai.Image.create(
    prompt=enhanced_prompt,
    n=num_images,
    size=f"{width}x{height}"
)
```

#### Option 3: Leonardo.ai
```python
# Use Leonardo.ai API
import requests

response = requests.post(
    "https://cloud.leonardo.ai/api/rest/v1/generations",
    headers={"Authorization": f"Bearer {api_key}"},
    json={
        "prompt": enhanced_prompt,
        "negative_prompt": negative_prompt,
        "num_images": num_images,
        "width": width,
        "height": height
    }
)
```

Update the `_generate_images` method in [ImageAgent.py](agents/ImageAgent.py:253) with your chosen implementation.

## Common Patterns

### Error Handling
All agents use a consistent error response format:
```json
{
  "success": false,
  "error": "ERROR_CODE",
  "message": "Human-readable error message"
}
```

### Success Response
```json
{
  "success": true,
  "content_id": 123,
  "content_data": {...},
  "metadata": {...}
}
```

### Authentication
All endpoints require JWT authentication via Bearer token:
```
Authorization: Bearer <token>
```

## Status Endpoint

Get aggregated statistics for all agents:

### Request
```
GET /agent/status
```

### Response
```json
{
  "status": "active",
  "user_id": 1,
  "research": {
    "total": 25,
    "active": 0,
    "completed": 25
  },
  "write": {
    "total": 50,
    "active": 0,
    "completed": 50,
    "breakdown": {
      "articles": 30,
      "blogs": 15,
      "social": 5
    }
  },
  "images": {
    "total": 100,
    "active": 0,
    "completed": 100
  },
  "available_agents": [
    "research",
    "write",
    "image",
    "video (coming soon)"
  ]
}
```

## Vector Storage

All agents store embeddings in Qdrant for semantic search:

### Collections
- `research_embeddings` - Research summaries and findings
- `content_embeddings` - Generated content (articles, blogs)
- `image_embeddings` - Image prompts and metadata

### Search Usage
Embeddings enable:
- Finding similar past research
- Brand voice matching (past content)
- Semantic content discovery
- Context-aware generation

## Database Schema

All content is stored in the `content` table with:
- `user_id` - Owner of the content
- `title` - Content title
- `body` - JSON-encoded content data
- `content_type` - Type: research, article, blog, social, image
- `status` - Status: draft, completed, published
- `metadata` - Additional metadata (JSON)
- `created_at`, `updated_at` - Timestamps

## Service Dependencies

Each agent requires:
- **ContentService** - Database operations
- **LLMService** - AI content generation (Groq)
- **EmbeddingService** - Vector embeddings (FastEmbed)
- **QdrantManager** - Vector storage
- **SearchService** - Web search (ResearchAgent only)

## Configuration

### Environment Variables
```env
# LLM Service
GROQ_API_KEY=your_groq_api_key

# Database
DATABASE_URL=postgresql://...

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_URL=http://localhost:6333

# Search Service
SEARCH_API_KEY=your_search_api_key
```

### Model Configuration
- **LLM Model**: openai/gpt-oss-120b (via Groq)
- **Embedding Model**: BAAI/bge-base-en-v1.5 (768 dimensions)
- **Temperature**: 0.3 (grammar) to 0.8 (titles)

## Future Enhancements

### Video Generation Agent
Coming soon - will follow the same architecture pattern:
- Video generation via API (RunwayML, Pika, etc.)
- Script generation with LLM
- Style and duration options
- Metadata storage and embedding

### Improvements
1. **Active Task Tracking** - Track in-progress generations
2. **Batch Operations** - Bulk content generation
3. **Scheduling** - Schedule content generation
4. **Version Control** - Content version history
5. **Collaboration** - Multi-user workflows
6. **Analytics** - Usage tracking and insights

## Testing

### Manual Testing
Use the provided API endpoints with tools like:
- Postman
- curl
- Thunder Client (VSCode)

### Example curl Request
```bash
curl -X POST http://localhost:8000/agent/research \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "topic": "AI trends in 2024",
    "depth": "advanced"
  }'
```

## Troubleshooting

### Common Issues

1. **Empty Embeddings**
   - Check FastEmbed model installation
   - Verify text input is not empty

2. **Qdrant Connection Failed**
   - Ensure Qdrant is running
   - Check QDRANT_HOST and QDRANT_PORT

3. **LLM Generation Failed**
   - Verify GROQ_API_KEY
   - Check API rate limits
   - Review prompt length

4. **Database Errors**
   - Verify PostgreSQL connection
   - Check content table schema
   - Review user_id ownership

## Support

For issues or questions:
1. Check logs for detailed error messages
2. Verify environment variables
3. Ensure all services are running
4. Review API documentation

## License

Internal use only - Content Creation Studio Backend
