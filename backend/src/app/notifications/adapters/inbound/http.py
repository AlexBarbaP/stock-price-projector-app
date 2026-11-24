"""HTTP adapter of the notifications module: list, unread count, mark read, mark all read."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel

from app.notifications.adapters.outbound.notification_reader import SqlNotificationReader
from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.notifications.application.commands.mark_all_read import MarkAllRead
from app.notifications.application.commands.mark_read import MarkRead
from app.notifications.application.errors import InvalidCursorError, NotificationNotFoundError
from app.notifications.application.queries.list_notifications import ListNotifications
from app.notifications.application.queries.unread_count import UnreadCount
from app.notifications.application.queries.views import NotificationView
from app.platform.database import DbSession
from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import ProblemDetails, ProblemError, ValidationProblem

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/notifications", tags=["notifications"])


class UnreadCountResponse(BaseModel):
    count: int


class MarkedResponse(BaseModel):
    marked: int


def _list(session: DbSession) -> ListNotifications:
    return ListNotifications(SqlNotificationReader(session))


def _unread_count(session: DbSession) -> UnreadCount:
    return UnreadCount(SqlNotificationReader(session))


def _mark_read(request: Request, session: DbSession) -> MarkRead:
    return MarkRead(SqlNotificationRepository(session), request.app.state.clock)


def _mark_all_read(request: Request, session: DbSession) -> MarkAllRead:
    return MarkAllRead(SqlNotificationRepository(session), request.app.state.clock)


@router.get(
    "",
    responses={422: {"model": ValidationProblem, "description": "Invalid cursor or limit"}},
)
async def list_notifications(
    query: Annotated[ListNotifications, Depends(_list)],
    unread: bool = False,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> CursorPage[NotificationView]:
    """Notifications newest first; `unread=true` lists only the unread ones."""
    try:
        page = await query(unread_only=unread, cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise ProblemError(
            422,
            "Request validation failed.",
            errors=[{"loc": ["query", "cursor"], "msg": "Invalid cursor.", "type": "cursor"}],
        ) from e
    return CursorPage[NotificationView](items=page.items, next_cursor=page.next_cursor)


@router.get("/unread-count")
async def get_unread_notification_count(
    query: Annotated[UnreadCount, Depends(_unread_count)],
) -> UnreadCountResponse:
    return UnreadCountResponse(count=await query())


@router.post("/read-all")
async def mark_all_notifications_read(
    command: Annotated[MarkAllRead, Depends(_mark_all_read)],
) -> MarkedResponse:
    """Mark every unread notification read; answers how many changed."""
    return MarkedResponse(marked=await command())


@router.post(
    "/{notification_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={404: {"model": ProblemDetails, "description": "No such notification"}},
)
async def mark_notification_read(
    notification_id: UUID, command: Annotated[MarkRead, Depends(_mark_read)]
) -> Response:
    """Idempotent: marking a read notification read again keeps its first read time."""
    try:
        await command(notification_id)
    except NotificationNotFoundError as e:
        raise ProblemError(404, "Notification not found.") from e
    return Response(status_code=status.HTTP_204_NO_CONTENT)
