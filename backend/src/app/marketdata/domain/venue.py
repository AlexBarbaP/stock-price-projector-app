"""The display name of a venue (an exchange) beside its ISO 10383 market identifier code."""

_VENUE_NAMES = {
    "XAMS": "Euronext Amsterdam",
    "XBRU": "Euronext Brussels",
    "XCSE": "Nasdaq Copenhagen",
    "XDUB": "Euronext Dublin",
    "XETR": "XETRA",
    "XFRA": "Frankfurt Stock Exchange",
    "XHEL": "Nasdaq Helsinki",
    "XLIS": "Euronext Lisbon",
    "XLON": "London Stock Exchange",
    "XMAD": "Bolsa de Madrid",
    "XMIL": "Borsa Italiana",
    "XOSL": "Oslo Børs",
    "XPAR": "Euronext Paris",
    "XSTO": "Nasdaq Stockholm",
    "XSTU": "Stuttgart Stock Exchange",
    "XSWX": "SIX Swiss Exchange",
    "XWBO": "Wiener Börse",
}


def venue_name(exchange: str) -> str:
    """The venue's name for a market identifier code the app knows; any other code as it is."""
    return _VENUE_NAMES.get(exchange, exchange)
