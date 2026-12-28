import time
import uuid

import pytest
import redis

from app import create_app
from config import Config
from services.redis_client import redis_search_client


@pytest.fixture
def client():
    return create_app().test_client()


@pytest.fixture
def pages(monkeypatch):
    """Index a few pages under a unique prefix, and remove them afterwards."""
    try:
        redis_search_client.ping()
    except redis.exceptions.ConnectionError:
        pytest.skip("Redis Stack is not running")

    run_id = uuid.uuid4().hex
    index = f"test-{run_id}"
    site = f"https://{run_id}.test"
    documents = {
        f"{site}/zebra": {
            "title": "Zebra facts",
            "description": "All about zebras",
            "content": "A zebra has stripes. Vitamin C keeps it healthy.",
        },
        f"{site}/python": {
            "title": "Python eval explained",
            "description": "",
            "content": "javascript: basics and the user-agent header",
        },
    }

    monkeypatch.setattr(Config, "INDEX_NAME", index)
    redis_search_client.execute_command(
        "FT.CREATE", index, "ON", "JSON", "PREFIX", "1", f"url:{site}", "SCHEMA",
        "$.title", "AS", "title", "TEXT",
        "$.description", "AS", "description", "TEXT",
        "$.content", "AS", "content", "TEXT",
    )
    try:
        for url, document in documents.items():
            redis_search_client.json().set(f"url:{url}", "$", document)
        wait_until_indexed(index, len(documents))
        yield site
    finally:
        redis_search_client.execute_command("FT.DROPINDEX", index)
        redis_search_client.delete(*(f"url:{url}" for url in documents))


def wait_until_indexed(index, count):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if redis_search_client.execute_command("FT.SEARCH", index, "*")[0] == count:
            return
        time.sleep(0.02)
    pytest.fail("Pages were not indexed in time")
