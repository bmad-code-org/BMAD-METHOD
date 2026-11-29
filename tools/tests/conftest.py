from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Windows hands out the temp root as a short path (RUNNER~1). No test, output, or expected value
# should hold that form: every temp directory in the suite is created under the resolved root.
tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve())

_REAL_HOME = Path.home()


def _default_uv_cache() -> Path:
    if sys.platform == "darwin":
        return _REAL_HOME / "Library" / "Caches" / "uv"
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        return (Path(local_app_data) if local_app_data else _REAL_HOME / "AppData" / "Local") / "uv" / "cache"
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    return (Path(xdg_cache) if xdg_cache else _REAL_HOME / ".cache") / "uv"


def _default_uv_python_dir() -> Path:
    if sys.platform == "win32":
        app_data = os.environ.get("APPDATA")
        return (Path(app_data) if app_data else _REAL_HOME / "AppData" / "Roaming") / "uv" / "python"
    xdg_data = os.environ.get("XDG_DATA_HOME")
    return (Path(xdg_data) if xdg_data else _REAL_HOME / ".local" / "share") / "uv" / "python"


@pytest.fixture(autouse=True)
def _isolate_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if "UV_CACHE_DIR" not in os.environ:
        monkeypatch.setenv("UV_CACHE_DIR", str(_default_uv_cache()))
    if "UV_PYTHON_INSTALL_DIR" not in os.environ:
        monkeypatch.setenv("UV_PYTHON_INSTALL_DIR", str(_default_uv_python_dir()))
    fake_home = tmp_path / "isolated-home"
    fake_home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
