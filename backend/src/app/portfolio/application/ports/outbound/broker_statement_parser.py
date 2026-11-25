"""Outbound port: one parser per broker export format."""

from typing import Protocol

from app.portfolio.domain.imports import ImportFormat, ParseResult


class BrokerStatementParser(Protocol):
    @property
    def format(self) -> ImportFormat: ...

    def detect(self, content: str) -> bool:
        """Whether the file is in this parser's format; never raises. `content` may start with a
        byte-order mark; both `detect` and `parse` tolerate it."""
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
