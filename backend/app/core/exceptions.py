"""
Custom application exceptions.

Specific exception types let the auth dependency return distinct, accurate
error messages for each JWT failure mode rather than a generic 401.
"""


class TokenExpiredError(Exception):
    """Raised when a JWT's ``exp`` claim is in the past."""


class InvalidTokenError(Exception):
    """Raised when a JWT has an invalid signature or is malformed."""
