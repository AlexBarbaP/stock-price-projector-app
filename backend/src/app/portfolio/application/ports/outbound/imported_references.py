"""Outbound port: which external references are already stored (duplicate detection)."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Protocol

from app.portfolio.domain.transaction import TransactionSource


class ImportedReferences(Protocol):
    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> Mapping[tuple[TransactionSource, str], datetime | None]:
        """The (source, external reference) pairs some Transaction already carries, each with
        when that Transaction was recorded (None when that was not kept); one query."""
        ...
