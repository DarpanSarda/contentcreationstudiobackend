from pydantic import BaseModel
from typing import Optional, List, Dict, Any

class AuthRequest(BaseModel):
    email: str
    password: str
    username: Optional[str]=""