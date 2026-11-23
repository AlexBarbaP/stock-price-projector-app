"""Startup work of the identity module, called from the app lifespan."""

import structlog
from fastapi import FastAPI

from app.identity.adapters.outbound.sessions import SqlSessionRepository
from app.identity.application.commands.purge_expired_sessions import PurgeExpiredSessions

log = structlog.get_logger("auth")


async def purge_expired_sessions(app: FastAPI) -> None:
    """Delete expired sessions. Never stops the app from starting: a database that is not
    ready yet is reported by `/health/ready`, and the next login purges as well."""
    state = app.state
    try:
        async with state.session_factory() as session, session.begin():
            purge = PurgeExpiredSessions(
                SqlSessionRepository(session), state.clock, state.session_idle_timeout
            )
            purged = await purge()
    except Exception as e:
        log.warning("auth.session_purge_failed", error=type(e).__name__)
        return
    log.info("auth.sessions_purged", count=purged)
