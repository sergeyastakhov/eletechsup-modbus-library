"""Packaging invariants: version, naming and independence from Home Assistant."""

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

import eletechsup_modbus_library

ROOT = Path(__file__).resolve().parents[1]


def test_version_matches_pyproject() -> None:
    """The version has one source of truth, checked against the manifest."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["version"] == eletechsup_modbus_library.__version__


def test_module_name_differs_from_integration_domain() -> None:
    """The import name must not collide with ``custom_components/eletechsup``."""
    assert eletechsup_modbus_library.__name__ == "eletechsup_modbus_library"
    assert eletechsup_modbus_library.__name__ != "eletechsup"


def test_py_typed_marker_is_shipped() -> None:
    """The package is typed for downstream users."""
    assert (ROOT / "src" / "eletechsup_modbus_library" / "py.typed").is_file()


def test_import_does_not_load_home_assistant() -> None:
    """The library never imports Home Assistant, even transitively."""
    script = (
        "import sys; sys.path.insert(0, 'src'); "
        "import eletechsup_modbus_library; "
        "raise SystemExit(1 if 'homeassistant' in sys.modules else 0)"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
