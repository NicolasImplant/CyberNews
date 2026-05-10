from pydantic import BaseModel, Field
from typing import Literal


class TrapResponse(BaseModel):
    id: str
    label: str
    content: str
    year: int
    category: str
    accent_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    weight: Literal["normal", "bold"]
    speed_modifier: float = Field(gt=0)
    priority: int = Field(ge=1)


class TrapDocument(BaseModel):
    """Esquema interno del documento en Firestore (incluye campos no expuestos)."""
    label: str
    content: str
    year: int
    category: str
    accent_color: str
    weight: Literal["normal", "bold"]
    speed_modifier: float
    priority: int
    timestamp: int
    status: Literal["pending", "consumed"] = "pending"
