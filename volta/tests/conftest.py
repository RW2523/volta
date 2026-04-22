import sys
from pathlib import Path

_root = Path(__file__).resolve().parents[1]
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pytest

from app.config import clear_settings_cache
from app.core.event_bus import reset_event_bus
from app.services.metrics import reset_metrics_registry


@pytest.fixture(autouse=True)
def _reset_globals() -> None:
    clear_settings_cache()
    reset_metrics_registry()
    reset_event_bus()
    yield
    clear_settings_cache()
    reset_metrics_registry()
    reset_event_bus()
