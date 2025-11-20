from fastapi import APIRouter, Depends, HTTPException, status

support_router = APIRouter()

@support_router.post("/ticket")
async def create_support_ticket():
    return {"message": "Create support ticket endpoint"}

@support_router.get("/tickets")
async def get_support_tickets():
    return {"message": "Get support tickets endpoint"}