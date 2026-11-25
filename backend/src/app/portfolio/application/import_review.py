"""Review an Import against the wallet: product matches and duplicate flags, in a fixed number
of lookups whatever the row count."""

from dataclasses import dataclass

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


class ImportReviewer:
    def __init__(self, matcher: ProductMatcher, references: ImportedReferences) -> None:
        self._matcher = matcher
        self._references = references

    async def __call__(self, imp: Import) -> ImportReview:
        matches = await self._matcher(imp)
        refs = imp.references()
        stored: frozenset[tuple[TransactionSource, str]] = (
            await self._references.existing(refs) if refs else frozenset()
        )
        return ImportReview(matches, imp.row_statuses(stored))
