"""SnapMagic demo. Run: streamlit run apps/snapmagic/app.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Streamlit Cloud can keep imported modules in memory after it picks up new code. If any source file is newer than the
# copy that was loaded, drop the loaded copies so this run imports the new code.
_stamp = max(path.stat().st_mtime for folder in ("engine", "apps") for path in (ROOT / folder).rglob("*.py"))
if getattr(sys, "_founder_demo_stamp", _stamp) != _stamp and "pytest" not in sys.modules:
    for name in [name for name in sys.modules if name == "engine" or name.startswith(("engine.", "apps."))]:
        del sys.modules[name]
sys._founder_demo_stamp = _stamp

from apps.snapmagic import board  # noqa: E402
from engine.bi import run_board  # noqa: E402

# Python works out the numbers, the kit in kit/ draws the pages listed in board.py.
run_board("snapmagic", board.build)
