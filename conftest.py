"""Keep all automated tests offline and diagnostics in temporary directories."""
import pytest
import requests
import three_stars_tracker


@pytest.fixture(autouse=True)
def offline_http(monkeypatch, tmp_path):
    attempted = []
    def denied(*args, **kwargs):
        attempted.append(True)
        raise AssertionError("Unexpected real HTTP in offline test")
    monkeypatch.setattr(requests.sessions.Session, "request", denied)
    original_init = three_stars_tracker.ThreeStarsTracker.__init__
    def temp_log(self, log_path, *args, **kwargs):
        original_init(self, tmp_path / "three_stars.csv", *args, **kwargs)
    monkeypatch.setattr(three_stars_tracker.ThreeStarsTracker, "__init__", temp_log)
    yield
    assert not attempted, "Unmocked HTTP attempted"
