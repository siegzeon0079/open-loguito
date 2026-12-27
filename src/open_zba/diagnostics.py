"""Structured diagnostic codes and records for open-zba."""

from __future__ import annotations

from dataclasses import dataclass

OA004_ENCRYPTED_ARCHIVE = "OA004"


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A single structured finding emitted during detection or inspection."""

    code: str
    severity: str
    message: str
    location: str = ""

    def to_dict(self) -> dict[str, str]:
        """Serialize this diagnostic to a JSON-friendly dictionary."""
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "location": self.location,
        }


def make_oa004(message: str, *, location: str = "") -> Diagnostic:
    """Construct a standard ``OA004`` warning for encrypted/protected archives."""
    return Diagnostic(
        code=OA004_ENCRYPTED_ARCHIVE,
        severity="WARNING",
        message=message,
        location=location,
    )
