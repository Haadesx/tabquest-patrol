import subprocess
from pathlib import Path
import sys

from hypothesis import settings

from backend.tests import strategies  # noqa: F401


def test_hypothesis_profile_has_200_examples():
    assert settings().max_examples >= 200


def test_patrol_core_imports_without_gateway():
    code = (
        "import sys\n"
        "import backend.patrol_core as m\n"
        "bad = [n for n in sys.modules if n.split('.')[0] in ('kiro_crew', 'aiohttp') "
        "or n in ('backend.app_hooks', 'backend.routes', 'backend.storage')]\n"
        "assert not bad, bad\n"
        "print('ok')\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
        cwd=Path(__file__).resolve().parents[2])
    assert out.returncode == 0, out.stderr

