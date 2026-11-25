"""Outbound port: which external references are already stored (duplicate detection)."""

from collections.abc import Sequence
from typing import Protocol

from app.portfolio.domain.transaction import TransactionSource


class ImportedReferences(Protocol):
    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> frozenset[tuple[TransactionSource, str]]:
        """The (source, external reference) pairs some Transaction already carries; one query."""
        ...
