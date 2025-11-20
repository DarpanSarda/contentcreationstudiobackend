from fastapi import APIRouter, Depends, HTTPException, status

analytics_router = APIRouter()

@analytics_router.get("/overview")
async def get_analytics_overview():
    return {"message": "Get analytics overview endpoint"}

@analytics_router.get("/overview")
async def get_analytics_overview():
    return {"message": "Get analytics overview endpoint"}

@analytics_router.get("/content/{content_id}")
async def get_content_analytics(content_id: int):
    return {"message": f"Get analytics for content with ID {content_id} endpoint"}

@analytics_router.get("/platforms")
async def get_platform_analytics():
    return {"message": "Get analytics for platform endpoint"}

