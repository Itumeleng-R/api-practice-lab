"""
Basic tests for APIClient.

These are integration-style tests that expect the mock server to be
running at http://127.0.0.1:8000 (see README for how to start it).

Run with:
    pytest tests/
"""

import pytest
from client.api_client import APIClient

BASE_URL = "http://127.0.0.1:8000"


@pytest.fixture
def client():
    return APIClient(
        base_url=BASE_URL,
        client_id="lab-client-id",
        client_secret="lab-client-secret",
    )


def test_token_acquisition(client):
    token = client._get_token()
    assert token
    assert client._token_cache.is_valid()


def test_invalid_credentials_rejected():
    bad_client = APIClient(BASE_URL, "wrong-id", "wrong-secret")
    with pytest.raises(Exception):
        bad_client._get_token()


def test_list_users(client):
    users = client.list_users()
    assert isinstance(users, list)
    assert len(users) >= 2


def test_create_and_fetch_user(client):
    created = client.create_user(username="test.user", role="tester")
    assert created["username"] == "test.user"

    fetched = client.get_user(created["id"])
    assert fetched == created


def test_get_nonexistent_user_raises(client):
    with pytest.raises(Exception):
        client.get_user("does-not-exist")


def test_duplicate_username_rejected(client):
    client.create_user(username="dupe.test", role="tester")
    with pytest.raises(Exception):
        client.create_user(username="dupe.test", role="tester")
