"""Regression tests for the documented direct CLI invocation."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("script", ["e2e_smoke.py", "reingest.py", "reset_db.py"])
def test_cli_imports_backend_without_pythonpath(script: str, tmp_path: Path) -> None:
    """Import each script as Python does at launch; never execute destructive mains."""
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "import runpy, sys; sys.path.insert(0, sys.argv[1]); "
            "runpy.run_path(sys.argv[2])",
            str(scripts),
            str(scripts / script),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
