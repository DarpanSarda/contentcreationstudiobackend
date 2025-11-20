from fastapi import APIRouter, Depends, HTTPException, status

research_router = APIRouter()

@research_router.get("/")
async def get_all_research():
    return {"message": "Get all research endpoint"}

@research_router.get("/{research_id}")
async def get_research_by_id(research_id: int):
    return {"message": f"Get research with ID {research_id} endpoint"}

@research_router.delete("/{research_id}")
async def delete_research(research_id: int):
    return {"message": f"Delete research with ID {research_id} endpoint"}