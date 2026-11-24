"""Application errors of the notifications module."""


class NotificationNotFoundError(Exception):
    """No notification has the given ID."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""
