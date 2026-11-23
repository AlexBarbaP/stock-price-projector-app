"""Application errors of the identity module."""


class RegistrationClosedError(Exception):
    """An account already exists, so registration is closed."""
