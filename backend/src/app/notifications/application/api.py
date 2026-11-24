"""Published application interface of the notifications module.

Other modules (and `app.platform`) may import only this file.
"""

from typing import Protocol


class NotificationsApi(Protocol):
    async def report_unhandled_error(
        self, fingerprint: str, source: str, reference_id: str
    ) -> None:
        """Count or raise the "Unexpected error" notification for a failure fingerprint.

        Runs in its own transaction, so a rolled-back caller still gets reported. `source` is a
        request path template or a job name, never an exception message.
        """
        ...
