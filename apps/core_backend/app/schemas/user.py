from datetime import datetime

from app.models.user import UserRole
from pydantic import BaseModel


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
