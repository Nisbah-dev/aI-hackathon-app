from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_workspace(monkeypatch, tmp_path):
    monkeypatch.setenv("SITEWISE_STATE_DIR", str(tmp_path))
    for key in ("SITEWISE_WORKSPACE_TOKEN", "SITEWISE_ADMIN_TOKEN", "GEMINI_API_KEY", "DATABASE_URL", "SITEWISE_DATA"):
        monkeypatch.delenv(key, raising=False)
    entry = Path(__file__).resolve().parents[2] / "streamlit_app.py"
    app = AppTest.from_file(str(entry), default_timeout=30).run()
    assert not app.exception
    for page in ("Scenario analytics", "Investment allocation", "AI copilot", "Data sources", "Municipal report"):
        app.radio[0].set_value(page).run()
        assert not app.exception
        if page in ("Scenario analytics", "Investment allocation", "AI copilot"):
            app.button[0].click().run()
            assert not app.exception
            assert not app.error
