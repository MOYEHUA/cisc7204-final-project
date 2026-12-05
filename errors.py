"""Error types raised by the project.

Every user-facing failure carries an actionable message: what was expected,
what was found and what to change.  The CLI turns these into a non-zero exit
code instead of producing an empty report that looks successful.
"""

from __future__ import annotations


class HotelProjectError(Exception):
    """Base class for every error this project raises deliberately."""

    exit_code = 1


class InputError(HotelProjectError):
    """An input file is missing, unreadable or empty."""

    exit_code = 2


class SchemaError(HotelProjectError):
    """A required column is missing from an input table."""

    exit_code = 2

    def __init__(self, path: str, missing: list[str], available: list[str]) -> None:
        self.path = path
        self.missing = list(missing)
        self.available = list(available)
        message = (
            f"{path}: missing required column(s): {', '.join(self.missing)}. "
            f"Available columns ({len(self.available)}): {', '.join(self.available)}. "
            "Restore the expected column(s) or point --data-dir at the correct input."
        )
        super().__init__(message)


class SheetSelectionError(HotelProjectError):
    """The workbook does not contain exactly one usable worksheet."""
    exit_code = 2

    def __init__(self, path: str, candidates: list[dict], required: list[str]) -> None:
        self.path = path
        self.candidates = candidates
        lines = [
            f"{path}: cannot select exactly one worksheet containing all required "
            f"columns ({', '.join(required)})."
        ]
        for candidate in candidates:
            sheet = candidate["sheet"]
            line = f"  - sheet {sheet!r}: {candidate.get('column_count', 0)} column(s)"
            missing = candidate.get("missing") or []
            if candidate.get("usable"):
                line += " — ALL required columns present"
            elif missing:
                line += f" — missing {', '.join(missing)}"
            else:
                line += " — no header row could be read"
            lines.append(line)
        lines.append(
            "Keep exactly one worksheet with the documented schema, or split the "
            "workbook so only the data sheet is present."
        )
        super().__init__("\n".join(lines))


class InputIntegrityError(HotelProjectError):
    """An input file changed between the start and the end of the run.

    The run stops with a non-zero exit code: its numbers cannot be traced back
    to one stable input, so they must not be treated as a valid baseline.  The
    outputs already written are kept as failure evidence.
    """

    exit_code = 3

    def __init__(self, details: dict) -> None:
        self.details = details
        lines = [
            "Input integrity check failed: an input file changed while the run "
            "was in progress, so the results cannot be traced to a stable input.",
        ]
        for role, record in details.items():
            lines.append(
                f"  - {role}: {record['path']} "
                f"before={record['sha256_before']} after={record['sha256_after']}"
            )
        lines.append(
            "The partial outputs were kept as failure evidence and marked as failed "
            "in run_manifest.json; do not use them as a baseline. Re-run once the "
            "file is stable."
        )
        super().__init__("\n".join(lines))
