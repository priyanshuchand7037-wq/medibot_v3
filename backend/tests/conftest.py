import pytest
from app.config import settings


@pytest.fixture(autouse=True)
def never_use_live_account_services(monkeypatch):
    # Unit/browser fixtures must never use the operator's Atlas/Firebase accounts.
    monkeypatch.setattr(settings, 'mongodb_uri', '')
    monkeypatch.setattr(settings, 'firebase_web_api_key', '')
    monkeypatch.setattr(settings, 'proxy_shared_secret', '')
