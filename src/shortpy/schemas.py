from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, Field


class LinkCreate(BaseModel):
    target_url: AnyHttpUrl
    custom_code: str | None = Field(
        default=None,
        min_length=3,
        max_length=32,
        pattern=r"^[A-Za-z0-9_-]+$",
    )


class LinkRead(BaseModel):
    code: str
    target_url: str
    short_url: str
    clicks: int
    created_at: datetime


class ClickRead(BaseModel):
    created_at: datetime
    ip_address: str | None
    user_agent: str | None
    referer: str | None


class LinkStats(LinkRead):
    recent_clicks: list[ClickRead]
