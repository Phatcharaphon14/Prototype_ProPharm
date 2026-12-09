"""Domain errors raised by the service layer.

Services never import FastAPI. They raise these exceptions and ``main.py`` translates them into HTTP
responses in one place (``{"detail": ...}`` with the status code below).
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail):
        super().__init__(detail if isinstance(detail, str) else str(detail.get("message", detail)))
        self.detail = detail  # str, or dict with a "message" key plus extra context for the client


class BadRequest(DomainError):
    status_code = 400


class Unauthorized(DomainError):
    status_code = 401


class NotFound(DomainError):
    status_code = 404


class Conflict(DomainError):
    status_code = 409


class InvalidRequest(DomainError):
    status_code = 422


class MemberNotFound(NotFound):
    def __init__(self):
        super().__init__("ไม่พบสมาชิก")
