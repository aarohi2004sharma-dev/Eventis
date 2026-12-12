import pytest

from app.core.config import Settings


def test_production_requires_jwt_secret_key(monkeypatch):
    """Production environment must fail fast if JWT_SECRET_KEY is missing or blank."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError):
        Settings()

    monkeypatch.setenv("JWT_SECRET_KEY", "   ")
    with pytest.raises(RuntimeError):
        Settings()


def test_jwt_settings_are_configurable_from_environment(monkeypatch):
    """JWT secret, algorithm, and expiration minutes should load from env vars."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "configured-test-secret-value")
    monkeypatch.setenv("JWT_ALGORITHM", "HS512")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "45")

    configured = Settings()

    assert configured.jwt_secret_key == "configured-test-secret-value"
    assert configured.jwt_algorithm == "HS512"
    assert configured.access_token_expire_minutes == 45


def test_development_generates_non_empty_ephemeral_secret(monkeypatch):
    """Development mode without JWT_SECRET_KEY should provide a non-empty secret."""
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    dev_settings = Settings()

    assert isinstance(dev_settings.jwt_secret_key, str)
    assert len(dev_settings.jwt_secret_key) >= 16


@pytest.mark.parametrize("bad_algorithm", ["none", "NONE", "RS256", ""])
def test_insecure_or_unsupported_jwt_algorithm_is_rejected(monkeypatch, bad_algorithm):
    """Configuration must reject 'none' or unsupported JWT signing algorithms."""
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("JWT_ALGORITHM", bad_algorithm)

    with pytest.raises(ValueError):
        Settings()
