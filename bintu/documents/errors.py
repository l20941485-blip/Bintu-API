"""Typed rejection for uploads that must not be ingested."""

from __future__ import annotations


class DocumentRejected(Exception):
    """An upload was refused; carries an API-ready code, hint and HTTP status."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        hint: str = "",
        status_code: int = 422,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.status_code = status_code

    def as_detail(self) -> dict[str, str]:
        detail = {"code": self.code, "message": self.message}
        if self.hint:
            detail["hint"] = self.hint
        return detail
