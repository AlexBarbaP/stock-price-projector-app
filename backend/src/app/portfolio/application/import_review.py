"""Review an Import against the wallet: product matches and duplicate flags, in a fixed number
of lookups whatever the row count."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from app.portfolio.application.ports.outbound.imported_references import ImportedReferences
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.imports import Import, RowStatus
from app.portfolio.domain.product_matching import ProductMatch
from app.portfolio.domain.transaction import TransactionSource


@dataclass(frozen=True, slots=True)
class ImportReview:
    matches: tuple[ProductMatch, ...]
    statuses: tuple[RowStatus, ...]
    """One per row, in row order."""
    recorded_at: tuple[datetime | None, ...]
    """One per row: when the stored Transaction a duplicate repeats was recorded; None for a
    new row, a repeat within the file, or a Transaction recorded before that was kept."""


class ImportReviewer:
    def __init__(self, matcher: ProductMatcher, references: ImportedReferences) -> None:
        self._matcher = matcher
        self._references = references

    async def __call__(self, imp: Import) -> ImportReview:
        matches = await self._matcher(imp)
        refs = imp.references()
        stored: Mapping[tuple[TransactionSource, str], datetime | None] = (
            await self._references.existing(refs) if refs else {}
        )
        recorded_at = tuple(stored.get((row.source, row.fingerprint)) for row in imp.rows)
        return ImportReview(matches, imp.row_statuses(stored.keys()), recorded_at)
