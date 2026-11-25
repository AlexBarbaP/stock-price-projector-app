"""Import session: upload and parse, preview, cancel. Nothing here keeps the raw file."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.portfolio.application.errors import ImportNotFoundError, UnrecognisedFormatError
from app.portfolio.application.import_review import ImportReview, ImportReviewer
from app.portfolio.application.ports.outbound.broker_statement_parser import (
    BrokerStatementParser,
)
from app.portfolio.application.ports.outbound.imports import ImportRepository
from app.portfolio.domain.imports import (
    IgnoredRow,
    Import,
    ImportFormat,
    ParsedRow,
    RowError,
    RowStatus,
)
from app.portfolio.domain.product_matching import ProductMatch
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class ImportPreview:
    import_id: UUID
    format: ImportFormat
    rows: tuple[ParsedRow, ...]
    ignored: tuple[IgnoredRow, ...]
    errors: tuple[RowError, ...]
    products: tuple[ProductMatch, ...]
    statuses: tuple[RowStatus, ...]
    """One per row: `new` rows are written by confirm, `duplicate` ones skipped."""
    row_count: int
    new_count: int
    duplicate_count: int
    ignored_count: int
    error_count: int
    can_confirm: bool
    reasons: tuple[str, ...]
    created_at: datetime
    expires_at: datetime


def preview_of(imp: Import, review: ImportReview, now: datetime) -> ImportPreview:
    confirmability = imp.confirmability(now, review.matches)
    duplicates = review.statuses.count(RowStatus.DUPLICATE)
    return ImportPreview(
        import_id=imp.import_id,
        format=imp.format,
        rows=imp.rows,
        ignored=imp.ignored,
        errors=imp.errors,
        products=review.matches,
        statuses=review.statuses,
        row_count=len(imp.rows),
        new_count=len(imp.rows) - duplicates,
        duplicate_count=duplicates,
        ignored_count=len(imp.ignored),
        error_count=len(imp.errors),
        can_confirm=confirmability.can_confirm,
        reasons=confirmability.reasons,
        created_at=imp.created_at,
        expires_at=imp.expires_at,
    )


class CreateImport:
    def __init__(
        self,
        parsers: Sequence[BrokerStatementParser],
        imports: ImportRepository,
        clock: Clock,
        ids: IdGenerator,
        reviewer: ImportReviewer,
    ) -> None:
        self._reviewer = reviewer
        self._parsers = parsers
        self._imports = imports
        self._clock = clock
        self._ids = ids

    async def __call__(self, filename: str, content: str) -> ImportPreview:
        """Exactly one parser must claim the file, else `UnrecognisedFormatError` and nothing is
        stored. Only the parsed rows are stored; `content` and `filename` are dropped."""
        claimed = [p for p in self._parsers if p.detect(content)]
        if len(claimed) != 1:
            raise UnrecognisedFormatError
        now = self._clock.now()
        imp = Import.start(self._ids.new_id(), claimed[0].format, claimed[0].parse(content), now)
        await self._imports.delete_expired(now)
        await self._imports.add(imp)
        return preview_of(imp, await self._reviewer(imp), now)


async def live_import(imports: ImportRepository, import_id: UUID, now: datetime) -> Import:
    imp = await imports.get(import_id)
    if imp is None:
        raise ImportNotFoundError
    imp.ensure_live(now)
    return imp


class ShowImport:
    def __init__(self, imports: ImportRepository, clock: Clock, reviewer: ImportReviewer) -> None:
        self._imports = imports
        self._clock = clock
        self._reviewer = reviewer

    async def __call__(self, import_id: UUID) -> ImportPreview:
        """Raises `ImportNotFoundError` or `ImportExpiredError`."""
        now = self._clock.now()
        imp = await live_import(self._imports, import_id, now)
        return preview_of(imp, await self._reviewer(imp), now)


class CancelImport:
    def __init__(self, imports: ImportRepository, clock: Clock) -> None:
        self._imports = imports
        self._clock = clock

    async def __call__(self, import_id: UUID) -> None:
        """Delete the Import and change nothing else. Raises like `ShowImport`."""
        await live_import(self._imports, import_id, self._clock.now())
        await self._imports.delete(import_id)
