import pytest
from pydantic import ValidationError

from app.platform.pagination import MAX_PAGE_SIZE, CursorPage, PageParams


def test_defaults():
    p = PageParams()
    assert p.cursor is None
    assert 1 <= p.limit <= MAX_PAGE_SIZE


def test_limit_at_max_is_accepted():
    assert PageParams(limit=MAX_PAGE_SIZE).limit == MAX_PAGE_SIZE


@pytest.mark.parametrize("limit", [0, -1, MAX_PAGE_SIZE + 1])
def test_limit_out_of_bounds_rejected(limit: int):
    with pytest.raises(ValidationError):
        PageParams(limit=limit)


def test_page_shape():
    page = CursorPage[int](items=[1, 2], next_cursor="abc")
    assert page.model_dump() == {"items": [1, 2], "next_cursor": "abc"}
    assert CursorPage[int](items=[]).next_cursor is None
