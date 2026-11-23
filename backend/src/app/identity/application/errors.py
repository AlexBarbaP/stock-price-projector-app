"""Application errors of the identity module."""


class RegistrationClosedError(Exception):
    """An account already exists, so registration is closed."""


class WrongCredentialsError(Exception):
    """No account matches the identifier, or the password is wrong. Deliberately one error."""


class WrongCurrentPasswordError(Exception):
    """Changing the password: the current password given is not the account's password."""
