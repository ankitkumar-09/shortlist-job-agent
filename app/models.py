from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(default="", max_length=350)
    location: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=80)
    remote: Literal["any", "only", "include", "onsite"] = "any"
    internship: bool = False
    new_days: int | None = Field(default=None, ge=1, le=365)


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    message: str = Field(min_length=1, max_length=1200)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["search_jobs", "get_job_details"]
    updates: Preferences
    rank: int = Field(default=1, ge=1, le=5)
