import os
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from fastapi import HTTPException

from config import Settings
from src.auth import get_authenticated_user_id


MOCK_USER_ID = uuid.UUID("550e8400-e29b-41d4-a716-446655440001")
JWT_SECRET = "test-only-signing-secret-long-enough-for-hs256"


def settings(
    *,
    app_env: str,
    mock_auth_enabled: bool = False,
    mock_user_id: uuid.UUID | None = None,
):
    return SimpleNamespace(
        app_env=app_env,
        mock_auth_enabled=mock_auth_enabled,
        mock_user_id=mock_user_id,
        supabase_secret_key=JWT_SECRET,
        supabase_service_role_key="",
    )


class AuthenticationTests(unittest.IsolatedAsyncioTestCase):
    def test_development_settings_read_mock_user_from_environment(self):
        with patch.dict(
            os.environ,
            {
                "APP_ENV": "development",
                "MOCK_AUTH_ENABLED": "true",
                "MOCK_USER_ID": str(MOCK_USER_ID),
            },
        ):
            configured = Settings(_env_file=None)

        self.assertEqual(configured.app_env, "development")
        self.assertTrue(configured.mock_auth_enabled)
        self.assertEqual(configured.mock_user_id, MOCK_USER_ID)

    async def test_development_uses_configured_mock_user_without_bearer_token(self):
        with patch(
            "src.auth.get_settings",
            return_value=settings(
                app_env="development",
                mock_auth_enabled=True,
                mock_user_id=MOCK_USER_ID,
            ),
        ):
            authenticated_user_id = await get_authenticated_user_id()

        self.assertEqual(authenticated_user_id, MOCK_USER_ID)

    async def test_production_requires_and_validates_bearer_jwt(self):
        token = jwt.encode({"sub": str(MOCK_USER_ID)}, JWT_SECRET, algorithm="HS256")
        production_settings = settings(
            app_env="production",
            mock_auth_enabled=True,
            mock_user_id=MOCK_USER_ID,
        )
        with patch("src.auth.get_settings", return_value=production_settings):
            authenticated_user_id = await get_authenticated_user_id(
                f"Bearer {token}"
            )

        self.assertEqual(authenticated_user_id, MOCK_USER_ID)

    async def test_production_does_not_accept_mock_user_without_token(self):
        with patch(
            "src.auth.get_settings",
            return_value=settings(
                app_env="production",
                mock_auth_enabled=True,
                mock_user_id=MOCK_USER_ID,
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                await get_authenticated_user_id()

        self.assertEqual(raised.exception.status_code, 401)

    async def test_production_rejects_invalid_bearer_jwt(self):
        with patch(
            "src.auth.get_settings",
            return_value=settings(
                app_env="production",
                mock_auth_enabled=True,
                mock_user_id=MOCK_USER_ID,
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                await get_authenticated_user_id("Bearer invalid-token")

        self.assertEqual(raised.exception.status_code, 401)

    async def test_development_mock_auth_disabled_requires_bearer_token(self):
        with patch(
            "src.auth.get_settings",
            return_value=settings(
                app_env="development",
                mock_auth_enabled=False,
                mock_user_id=MOCK_USER_ID,
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                await get_authenticated_user_id()

        self.assertEqual(raised.exception.status_code, 401)

    async def test_missing_mock_uuid_requires_bearer_token(self):
        with patch(
            "src.auth.get_settings",
            return_value=settings(
                app_env="development",
                mock_auth_enabled=True,
                mock_user_id=None,
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                await get_authenticated_user_id()

        self.assertEqual(raised.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
