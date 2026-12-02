from typing import Optional
from pydantic import BaseModel, Field


class PlanBase(BaseModel):
    name: str = Field(..., example="Pro")
    price: float = Field(..., example=24.99)
    description: str = Field(..., example="Best for growing teams")
    max_projects: int = Field(..., example=100)
    max_team_size: int = Field(..., example=50)
    target_user: str = Field(..., example="mid")


class PlanCreate(PlanBase):
    pass


class PlanUpdate(PlanBase):
    pass


class SettingsUpdate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=100)
    support_email: str = Field(..., min_length=3, max_length=120)
    currency: str = Field("USD", pattern="^(USD|EUR|GBP|INR)$")
    items_per_page: int = Field(10, ge=5, le=50)
    maintenance_mode: bool = False


class InvoiceStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(paid|pending|overdue|refunded)$")


class ActivityCreate(BaseModel):
    actor: str
    action: str
    target: Optional[str] = None
    details: Optional[str] = None
