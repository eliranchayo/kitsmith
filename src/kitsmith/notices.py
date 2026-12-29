"""Notices: every automatic change or risk the user must hear about (what, where, why)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Notice:
    what: str
    where: str
    why: str

    def line(self) -> str:
        return f"- {self.what} ({self.where}): {self.why}"


def write_notices(notices: list[Notice], path: Path, title: str = "Notices") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(n.line() for n in notices) if notices else "- none"
    path.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")
    return path
