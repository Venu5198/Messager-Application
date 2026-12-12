"""Pytest configuration and isolated test MongoDB database fixture."""

import os
import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test database and storage BEFORE importing app
_TEST_STORAGE = tempfile.mkdtemp(prefix="lan_messenger_test_storage_")
os.environ["MONGODB_DATABASE"] = "lan_messenger_test"
os.environ["STORAGE_PATH"] = _TEST_STORAGE
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-suite-only"
os.environ["AI_PROVIDER"] = "deterministic"
os.environ["GROK_API_KEY"] = ""

from backend.app.config import get_settings  # noqa: E402
from backend.app.dependencies import rate_limiter  # noqa: E402
from backend.app.main import create_app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_storage():
    yield
    shutil.rmtree(_TEST_STORAGE, ignore_errors=True)


@pytest.fixture()
def client():
    """Provide a FastAPI TestClient backed by a clean MongoDB test database per test."""
    get_settings.cache_clear()
    rate_limiter.reset()
    app = create_app()

    # Drop all collections in the test database before each test via synchronous PyMongo client
    settings = get_settings()
    from pymongo import MongoClient

    sync_client = MongoClient(settings.mongodb_url)
    sync_client.drop_database(settings.mongodb_database)
    sync_client.close()

    with TestClient(app) as tc:
        yield tc

    # Clean storage files created during the test
    for sub in ("attachments", "voice"):
        subdir = Path(_TEST_STORAGE) / sub
        if subdir.exists():
            for item in subdir.iterdir():
                if item.is_file():
                    item.unlink(missing_ok=True)
