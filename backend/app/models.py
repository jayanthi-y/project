from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


ChannelType = Literal["in_person", "call", "email", "video", "chat"]
OutcomeType = Literal["positive", "neutral", "follow_up", "risk"]


class InteractionCreate(BaseModel):
    hcp_name: str = Field(..., min_length=2, max_length=120)
    organization: str = Field(..., min_length=2, max_length=160)
    specialty: str = Field(..., min_length=2, max_length=120)
    channel: ChannelType
    interaction_date: datetime
    summary: str = Field(..., min_length=10, max_length=4000)
    products_discussed: list[str] = Field(default_factory=list)
    sentiment: OutcomeType = "neutral"
    follow_up_required: bool = False
    follow_up_date: datetime | None = None
    next_step: str | None = Field(default=None, max_length=500)


class InteractionUpdate(BaseModel):
    summary: str | None = Field(default=None, min_length=10, max_length=4000)
    products_discussed: list[str] | None = None
    sentiment: OutcomeType | None = None
    follow_up_required: bool | None = None
    follow_up_date: datetime | None = None
    next_step: str | None = Field(default=None, max_length=500)


class InteractionRecord(InteractionCreate):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=6000)


class InteractionDraft(BaseModel):
    hcp_name: str = ""
    organization: str = ""
    specialty: str = ""
    channel: ChannelType = "chat"
    interaction_date: datetime | None = None
    summary: str = ""
    products_discussed: list[str] = Field(default_factory=list)
    sentiment: OutcomeType = "neutral"
    follow_up_required: bool = False
    follow_up_date: datetime | None = None
    next_step: str = ""


class ChatResponse(BaseModel):
    assistant_message: str
    tool_trace: list[dict]
    interactions: list[InteractionRecord]
    draft_interaction: InteractionDraft | None = None
