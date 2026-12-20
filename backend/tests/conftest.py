import pytest

from backend.app.main import refresh_dataset


@pytest.fixture(autouse=True)
def isolated_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("SITEWISE_STATE_DIR", str(tmp_path))
    for name in (
        "DATABASE_URL",
        "SITEWISE_DATA",
        "SITEWISE_ADMIN_TOKEN",
        "STUDY_AREA_ID",
        "SITEWISE_CONNECTOR_KEY",
        "GEMINI_API_KEY",
        "VERCEL",
        "SITEWISE_SOURCES_DATABASE_URL",
        "SITEWISE_CRON_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)
    refresh_dataset()
    yield
    refresh_dataset()
