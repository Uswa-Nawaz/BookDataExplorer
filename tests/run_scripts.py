"""Lets pytest run the test scripts in this folder.

Each test_*.py file is a plain script that checks its results with assert.
Here every script becomes one pytest test.

Run from the project folder:  python -m pytest
"""
import runpy
from pathlib import Path

import pytest

SCRIPTS = sorted(Path(__file__).parent.glob("test_*.py"))


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda path: path.stem)
def test_script(script):
    runpy.run_path(str(script), run_name="__main__")
