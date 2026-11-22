"""Shared cursor-pagination shape. Every list endpoint is bounded from day one."""

from pydantic import BaseModel, Field

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25


class PageParams(BaseModel):
    cursor: str | None = None
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)


class CursorPage[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
