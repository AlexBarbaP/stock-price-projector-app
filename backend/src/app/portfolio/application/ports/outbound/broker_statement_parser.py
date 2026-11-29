"""Outbound port: one parser per broker export format."""

from dataclasses import dataclass
from typing import Protocol

from app.portfolio.domain.imports import ImportFormat, ParseResult


@dataclass(frozen=True, slots=True)
class ColumnCheck:
    """The header columns a format looks for to claim a file, as its export writes them, and
    those of them the file's header does not have."""

    looked_for: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def found_share(self) -> float:
        """How much of the format's header the file has, 0 to 1: ranks the formats only."""
        if not self.looked_for:
            return 0.0
        return 1 - len(self.missing) / len(self.looked_for)


class BrokerStatementParser(Protocol):
    @property
    def format(self) -> ImportFormat: ...

    def detect(self, content: str) -> bool:
        """Whether the file is in this parser's format; never raises. `content` may start with a
        byte-order mark; both `detect` and `parse` tolerate it."""
        ...

    def check_columns(self, content: str) -> ColumnCheck:
        """The columns this format looks for and those the file's header lacks (all of them
        when the file has no readable header); never raises."""
        ...

    def parse(self, content: str) -> ParseResult:
        """Turn the file into rows, ignored rows and row errors, and nothing else.

        Never raises: a problem becomes a row error, or an unrecognised format. A row that
        `ParsedRow` refuses (see its sign convention; the parser converts the broker's signs)
        becomes a row error. Lines are numbered from 1 at the file's first line, header
        included, in `ParsedRow`, `IgnoredRow` and `RowError` alike. A DEGIRO fingerprint includes
        the same-day sequence number, so partial fills are not marked as duplicates: a repeated
        fingerprint is skipped as a duplicate.
        """
        ...

    def market_exchange(self, broker_code: str) -> str | None:
        """The Market Data exchange identifier of a broker exchange code; None when unknown."""
        ...
