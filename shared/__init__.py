"""Preserve source-checkout imports of the separately packaged helpers."""

from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[1] / "plugins" / "programming" / "shared"))
