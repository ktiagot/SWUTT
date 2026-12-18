"""
Shared pytest configuration and fixtures for ml-service tests.

IMPORTANT: This conftest.py ensures real heavy modules (torch, open_clip, PIL)
are imported into sys.modules BEFORE any test files can insert mocks via
'if mod_name not in sys.modules' guards. This prevents module-level mocking
from polluting the test suite when tests are collected alphabetically.
"""

# Import real modules to populate sys.modules before any test file
# can insert MagicMock replacements.
import torch  # noqa: F401
import open_clip  # noqa: F401
import PIL  # noqa: F401
import PIL.Image  # noqa: F401


import pytest
from hypothesis import settings

# Property tests run CLIP/OpenCV on CPU; per-example timing varies with machine
# load, so Hypothesis' 200 ms deadline only produces flaky failures.
settings.register_profile("default", deadline=None)
settings.load_profile("default")


@pytest.fixture(autouse=True)
def _isolate_api_globals(monkeypatch):
    """Keep API tests hermetic.

    api_swu registers its real model-loading startup handler on the FastAPI app
    at import time, so patching startup_event has no effect. Drop the
    registered handlers and reset the model globals so TestClient never loads
    real CLIP/FastSAM models (slow).
    """
    try:
        import api_swu
    except Exception:  # pragma: no cover - API module unavailable
        yield
        return

    monkeypatch.setattr(api_swu.app.router, "on_startup", [])
    monkeypatch.setattr(api_swu, "segmenter", None)
    yield
