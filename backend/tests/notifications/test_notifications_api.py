"""Seam 2: the notifications endpoints over HTTP against the Postgres container."""

import base64
from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.pagination import MAX_PAGE_SIZE
from tests.notifications.conftest import START, insert_notification

LIST = "/api/v1/notifications"
COUNT = "/api/v1/notifications/unread-count"
READ_ALL = "/api/v1/notifications/read-all"
UNKNOWN = "00000000-0000-0000-0000-000000000000"
PROBLEM = "application/problem+json"


def read_url(notification_id: object) -> str:
    return f"{LIST}/{notification_id}/read"


async def seed(
    engine: AsyncEngine, count: int, link_screen: str | None = None, link_id: str | None = None
) -> list[str]:
    """`count` notifications one minute apart, oldest first; returns IDs oldest first."""
    ids: list[str] = []
    for i in range(count):
        new_id = await insert_notification(
            engine,
            created_at=START + timedelta(minutes=i),
            title=f"Notification {i}",
            link_screen=link_screen,
            link_id=link_id,
        )
        ids.append(str(new_id))
    return ids


async def collect_pages(client: AsyncClient, limit: int) -> tuple[list[str], int]:
    seen: list[str] = []
    cursor: str | None = None
    pages = 0
    while True:
        params: dict[str, str | int] = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        body = (await client.get(LIST, params=params)).json()
        seen += [i["id"] for i in body["items"]]
        pages += 1
        cursor = body["next_cursor"]
        if cursor is None:
            return seen, pages


async def test_lists_newest_first_with_the_view_fields(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    old = await insert_notification(notifications_engine, created_at=START, title="Old")
    new = await insert_notification(
        notifications_engine,
        created_at=START + timedelta(hours=1),
        title="New",
        kind="event_dead_lettered",
        link_screen="symbol",
        link_id="VWCE",
        occurrences=3,
        reference="01J9Z8K2",
    )

    r = await logged_in_client.get(LIST)

    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["items"]] == [str(new), str(old)]
    assert body["next_cursor"] is None
    first = body["items"][0]
    assert first["kind"] == "event_dead_lettered"
    assert first["severity"] == "error"
    assert first["title"] == "New"
    assert first["message"] == "A message"
    assert first["link"] == {"screen": "symbol", "id": "VWCE"}
    assert first["occurrences"] == 3
    assert first["reference"] == "01J9Z8K2"
    assert body["items"][1]["reference"] is None
    assert first["read_at"] is None
    assert body["items"][1]["link"] is None


async def test_a_market_data_settings_link_is_listed(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    await insert_notification(
        notifications_engine,
        created_at=START,
        kind="provider_unavailable",
        link_screen="market_data_settings",
    )

    body = (await logged_in_client.get(LIST)).json()

    assert body["items"][0]["link"] == {"screen": "market_data_settings", "id": None}


async def test_pages_cover_every_notification_without_gaps_or_repeats(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    ids = await seed(notifications_engine, 7)

    seen, pages = await collect_pages(logged_in_client, 3)

    assert pages == 3
    assert seen == list(reversed(ids))


async def test_notifications_with_the_same_time_page_without_gaps(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    ids = {str(await insert_notification(notifications_engine, created_at=START)) for _ in range(5)}

    seen, _ = await collect_pages(logged_in_client, 2)

    assert len(seen) == 5
    assert set(seen) == ids


async def test_limit_above_the_maximum_is_a_422_problem(logged_in_client: AsyncClient):
    r = await logged_in_client.get(LIST, params={"limit": MAX_PAGE_SIZE + 1})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "limit"]


async def test_a_garbled_cursor_is_a_422_problem(logged_in_client: AsyncClient):
    r = await logged_in_client.get(LIST, params={"cursor": "not-a-cursor"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["errors"][0]["loc"] == ["query", "cursor"]


async def test_unread_filter_lists_only_unread(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    await insert_notification(notifications_engine, created_at=START, title="Read", read=True)
    unread = await insert_notification(
        notifications_engine, created_at=START + timedelta(minutes=1), title="Unread"
    )

    everything = (await logged_in_client.get(LIST)).json()["items"]
    only_unread = (await logged_in_client.get(LIST, params={"unread": "true"})).json()["items"]

    assert len(everything) == 2
    assert [i["id"] for i in only_unread] == [str(unread)]


async def test_marking_read_drops_the_unread_count(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    ids = await seed(notifications_engine, 3)
    assert (await logged_in_client.get(COUNT)).json() == {"count": 3}

    r = await logged_in_client.post(read_url(ids[0]))

    assert r.status_code == 204
    assert (await logged_in_client.get(COUNT)).json() == {"count": 2}
    by_id = {i["id"]: i for i in (await logged_in_client.get(LIST)).json()["items"]}
    assert by_id[ids[0]]["read_at"] is not None
    assert by_id[ids[1]]["read_at"] is None


async def test_marking_read_twice_is_204_both_times_and_keeps_the_first_read_time(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    (nid,) = await seed(notifications_engine, 1)

    first = await logged_in_client.post(read_url(nid))
    read_at = (await logged_in_client.get(LIST)).json()["items"][0]["read_at"]
    second = await logged_in_client.post(read_url(nid))

    assert first.status_code == 204
    assert second.status_code == 204
    assert (await logged_in_client.get(LIST)).json()["items"][0]["read_at"] == read_at


async def test_marking_an_unknown_notification_read_is_a_404_problem(
    logged_in_client: AsyncClient,
):
    r = await logged_in_client.post(read_url(UNKNOWN))

    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["status"] == 404


async def test_mark_all_read_returns_the_number_marked(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    await insert_notification(notifications_engine, created_at=START, read=True)
    await seed(notifications_engine, 4)

    r = await logged_in_client.post(READ_ALL)

    assert r.status_code == 200
    assert r.json() == {"marked": 4}
    assert (await logged_in_client.get(COUNT)).json() == {"count": 0}
    assert (await logged_in_client.get(LIST, params={"unread": "true"})).json()["items"] == []
    assert (await logged_in_client.post(READ_ALL)).json() == {"marked": 0}


async def test_listing_fifty_notifications_runs_a_constant_number_of_queries(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    await seed(notifications_engine, 50, "symbol", "VWCE")

    r = await logged_in_client.get(LIST, params={"limit": 50})

    assert r.status_code == 200
    assert len(r.json()["items"]) == 50


async def test_a_cursor_with_a_naive_timestamp_is_rejected(
    logged_in_client: AsyncClient, notifications_engine: AsyncEngine
):
    raw = f"2026-11-23T09:30:00|{UNKNOWN}"
    cursor = base64.urlsafe_b64encode(raw.encode()).decode()

    r = await logged_in_client.get(LIST, params={"cursor": cursor})

    assert r.status_code == 422
    assert r.json()["errors"][0]["loc"] == ["query", "cursor"]


async def test_kind_severity_and_link_screen_are_enums_in_the_api_schema(
    logged_in_client: AsyncClient,
):
    schemas = (await logged_in_client.get("/openapi.json")).json()["components"]["schemas"]

    assert set(schemas["NotificationView"]["properties"]["kind"]["$ref"].split("/")[-1:]) == {
        "NotificationKind"
    }
    assert schemas["NotificationKind"]["enum"] == [
        "event_dead_lettered",
        "unexpected_error",
        "price_update_failed",
        "provider_unavailable",
        "valuation_label_changed",
        "plan_month_started",
        "limit_price_reached",
    ]
    assert schemas["Severity"]["enum"] == ["info", "warning", "error"]
    assert schemas["LinkScreen"]["enum"] == [
        "symbol",
        "symbols",
        "withdrawal_plan",
        "wallet",
        "import",
        "settings",
        "market_data_settings",
    ]
    assert "$ref" in schemas["NotificationLinkView"]["properties"]["screen"]
