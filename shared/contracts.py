"""Shared contracts for Perspecta.

Single source of truth imported by agents/, engine/, infra/ and web
(via the API). DO NOT CHANGE without telling the whole team first.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PersonaName = Literal["blind", "low_vision", "elderly_tamil"]
ActionType = Literal["click", "type", "press", "scroll", "navigate", "done", "give_up"]
PersonaStatus = Literal["running", "success", "failed", "gave_up"]
AuditStatus = Literal["queued", "running", "done"]


class Observation(BaseModel):
    persona: PersonaName
    step: int
    url: str
    page_title: str
    a11y_tree: str | None = None
    screenshot_b64: str | None = None
    last_action_result: str


class Action(BaseModel):
    type: ActionType
    ref: str | None = None  # e.g. "e12" from the accessibility tree
    text: str | None = None
    thought: str
    reason: str


class AuditRequest(BaseModel):
    url: str
    task: str
    personas: list[PersonaName]


class Step(BaseModel):
    n: int
    action: Action
    screenshot_url: str | None = None


class Failure(BaseModel):
    step: int
    reason: str
    element_html: str
    wcag_ref: str
    fix_code: str


class PersonaResult(BaseModel):
    audit_id: str
    persona: PersonaName
    status: PersonaStatus
    steps: list[Step] = Field(default_factory=list)
    failure: Failure | None = None
    video_url: str | None = None
    duration_s: float = 0.0
    tokens: int = 0
    cost_usd: float = 0.0


class AuditReport(BaseModel):
    audit_id: str
    url: str
    task: str
    created_at: datetime
    status: AuditStatus
    results: list[PersonaResult] = Field(default_factory=list)
    axe_violations: list[dict] = Field(default_factory=list)
    score: int = Field(ge=0, le=100)
