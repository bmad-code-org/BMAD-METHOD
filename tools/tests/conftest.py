from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import platformdirs
import pytest
from platformdirs.unix import Unix

# Windows hands out the temp root as a short path (RUNNER~1). No test, output, or expected value
# should hold that form: every temp directory in the suite is created under the resolved root.
tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve())


def _safe_host_home() -> Path | None:
    try:
        return Path.home()
    except (RuntimeError, OSError):
        return None


_REAL_HOME = _safe_host_home()


def _default_uv_cache(fallback_root: Path) -> Path:
    if _REAL_HOME is None:
        return fallback_root / "uv-cache"
    return platformdirs.user_cache_path("uv", appauthor=False)


def _default_uv_python_dir(fallback_root: Path) -> Path:
    if _REAL_HOME is None:
        return fallback_root / "uv-python"
    if sys.platform == "win32":
        return platformdirs.user_data_path("uv", appauthor=False, roaming=True) / "python"
    # uv stores managed Pythons under XDG data home (~/.local/share/uv/python) on both Linux and macOS.
    return Unix("uv").user_data_path / "python"


@pytest.fixture(autouse=True)
def _isolate_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if "UV_CACHE_DIR" not in os.environ:
        monkeypatch.setenv("UV_CACHE_DIR", str(_default_uv_cache(tmp_path)))
    if "UV_PYTHON_INSTALL_DIR" not in os.environ:
        monkeypatch.setenv("UV_PYTHON_INSTALL_DIR", str(_default_uv_python_dir(tmp_path)))
    fake_home = tmp_path / "isolated-home"
    fake_home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
