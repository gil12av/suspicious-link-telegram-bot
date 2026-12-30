import pytest

from core.config import config


@pytest.fixture(autouse=True)
def visits_on(monkeypatch):
    """Tests replace the network, so they exercise the code that opens sites."""
    monkeypatch.setattr(config, "visit_sites", True)
