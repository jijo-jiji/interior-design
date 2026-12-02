"""Backend tests never touch the real catalogue: they get a throwaway one."""

import hashlib
import os
import tempfile

import pytest

SAMPLE_QUOTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects_db.json")

os.environ["CATALOG_STORE_DIR"] = tempfile.mkdtemp(prefix="catalog-test-")
# Every quote sent in a test gets a client file (visualize_projects.link_quote): never in the real folder.
os.environ["VISUALIZE_PROJECTS_DIR"] = tempfile.mkdtemp(prefix="client-files-test-")
os.environ.pop("CATALOG_ADMIN_KEY", None)
os.environ.pop("STATIC_TRACE_LOGIN", None)  # the office's normal mode unless a test says otherwise


@pytest.fixture(autouse=True)
def _login_mode_back(monkeypatch):
    """Whatever a test's clients set (testing_modes.Online / Office), the next test
    starts in the office's normal mode again."""
    monkeypatch.setenv("STATIC_TRACE_LOGIN", os.environ.get("STATIC_TRACE_LOGIN", ""))


def _sample_quotes_sum() -> str | None:
    try:
        with open(SAMPLE_QUOTES, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return None


@pytest.fixture(autouse=True, scope="session")
def _sample_quotes_untouched():
    """The sample quotes (projects_db.json, in git) are what many tests start from: a
    test that saves into them instead of a copy fails here, so it is found."""
    before = _sample_quotes_sum()
    yield
    assert _sample_quotes_sum() == before, (
        "A test changed backend/projects_db.json: give it a copy (monkeypatch main.DB_PATH).")
