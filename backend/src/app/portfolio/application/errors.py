"""Application errors of the portfolio module."""

from app.portfolio.domain.imports import ImportFormat


class ConcurrentChangeError(Exception):
    """Another command changed the same ledger first; nothing was saved."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""


class SymbolNotTrackedError(Exception):
    """The Symbol is not tracked in the market data module."""


class HoldingNotFoundError(Exception):
    """No Transaction references the Symbol, so it has no Holding."""


class DuplicateTransactionError(Exception):
    """A Transaction with the same source and external reference is already stored."""


class UnrecognisedFormatError(Exception):
    """No registered parser, or more than one, claims the uploaded file. When none claims it,
    `closest_format` is the format whose header the file comes nearest to and `missing_columns`
    the columns of that format not found in the file's header; both empty when several do."""

    def __init__(
        self,
        closest_format: ImportFormat | None = None,
        missing_columns: tuple[str, ...] = (),
    ) -> None:
        super().__init__("The file is not in a supported broker export format.")
        self.closest_format = closest_format
        self.missing_columns = missing_columns


class ImportNotFoundError(Exception):
    """No Import with this ID is stored."""


class ProductNotFoundError(Exception):
    """The Import has no Product with this key."""


class ProductMatchRefusedError(Exception):
    """The chosen Symbol or Product can't be matched; `reason` says why."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class ImportNotConfirmableError(Exception):
    """Confirm refused; nothing was written. `reasons` say why; `rows` are the positions in the
    preview's rows (from 1) a ledger or Transaction rule refused, empty when none is at fault."""

    def __init__(self, reasons: tuple[str, ...], rows: tuple[int, ...] = ()) -> None:
        super().__init__(" ".join(reasons))
        self.reasons = reasons
        self.rows = rows


class MarketDataUnavailableError(Exception):
    """The market data provider could not answer right now."""
