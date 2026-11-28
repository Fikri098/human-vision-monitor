"""Syntax check for the classic-script frontend application."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "frontend" / "app.js"
NODE = shutil.which("node")


@pytest.mark.skipif(
    NODE is None, reason="Node.js is required to check frontend JavaScript syntax"
)
def test_frontend_app_javascript_syntax() -> None:
    result = subprocess.run(
        [NODE, "--check", str(APP_JS)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
