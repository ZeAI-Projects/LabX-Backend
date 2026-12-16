import json
import unittest
import uuid
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, call, patch

from fastapi import Request

from src.controllers import auth_controller
from src.models.auth_model import UserRole
from src.service import auth_service
from src.utils.helper_utils import SupabaseAuthError, get_jwt, verify_jwt


def make_request(
    payload: dict[str, str],
    *,
    authorization: str | None = None,
) -> Request:
    body = json.dumps(payload).encode()
    headers = [(b"content-type", b"application/json")]
    if authorization is not None:
        headers.append((b"authorization", authorization.encode()))
    received = False

    async def receive() -> dict[str, object]:
        nonlocal received
        if received:
            return {"type": "http.request", "body": b"", "more_body": False}
        received = True
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": headers,
            "query_string": b"",
            "server": ("testserver", 80),
            "client": ("testclient", 123),
            "scheme": "http",
        },
        receive,
    )


class AuthRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_send_otp_uses_supabase_without_changing_verification_state(
        self,
    ) -> None:
        user = SimpleNamespace(is_active=True, is_verified=True)
        database = AsyncMock()
        with (
            patch(
                "src.service.auth_service.auth_repository.get_user_by_email",
                new_callable=AsyncMock,
                return_value=user,
            ),
            patch(
                "src.service.auth_service.supabase_request",
                new_callable=AsyncMock,
            ) as supabase_request,
        ):
            await auth_service.send_otp(database, email="user@example.com")

        self.assertTrue(user.is_verified)
        supabase_request.assert_awaited_once_with(
            "POST",
            "/auth/v1/resend",
            json={"type": "signup", "email": "user@example.com"},
        )

    async def test_signup_otp_verification_still_uses_signup_type(self) -> None:
        user = object()
        database = AsyncMock()
        with (
            patch(
                "src.service.auth_service.supabase_request",
                new_callable=AsyncMock,
                return_value={},
            ) as supabase_request,
            patch(
                "src.service.auth_service.auth_repository.update_otp_verification",
                new_callable=AsyncMock,
                return_value=user,
            ) as update_verification,
        ):
            result = await auth_service.verify_otp(
                database,
                email="user@example.com",
                otp="123456",
            )

        self.assertIs(result, user)
        supabase_request.assert_awaited_once_with(
            "POST",
            "/auth/v1/verify",
            json={
                "email": "user@example.com",
                "token": "123456",
                "type": "signup",
            },
        )
        update_verification.assert_awaited_once_with(
            database,
            email="user@example.com",
            otp="123456",
        )

    async def test_recovery_verification_updates_password_and_clears_local_state(
        self,
    ) -> None:
        user = SimpleNamespace(is_active=True)
        database = AsyncMock()
        with (
            patch(
                "src.service.auth_service.auth_repository.get_user_by_email",
                new_callable=AsyncMock,
                return_value=user,
            ),
            patch(
                "src.service.auth_service.supabase_request",
                new_callable=AsyncMock,
                side_effect=[{"access_token": "supabase-recovery-token"}, {}],
            ) as supabase_request,
            patch(
                "src.service.auth_service.auth_repository.clear_password_recovery_state",
                new_callable=AsyncMock,
                return_value=user,
            ) as clear_recovery_state,
        ):
            result = await auth_service.verify_recover_otp(
                database,
                email="user@example.com",
                otp="123456",
                password="new-password",
            )

        self.assertIsNone(result)
        self.assertEqual(
            supabase_request.await_args_list,
            [
                call(
                    "POST",
                    "/auth/v1/verify",
                    json={
                        "email": "user@example.com",
                        "token": "123456",
                        "type": "recovery",
                    },
                ),
                call(
                    "PUT",
                    "/auth/v1/user",
                    json={"password": "new-password"},
                    authorization="Bearer supabase-recovery-token",
                ),
            ],
        )
        clear_recovery_state.assert_awaited_once_with(
            database,
            email="user@example.com",
        )

    async def test_recovery_repository_clears_otp_and_verification_fields(
        self,
    ) -> None:
        user = SimpleNamespace(
            otp_value="123456",
            otp_at=object(),
            is_verified=True,
        )
        database = AsyncMock()
        with patch(
            "src.repository.auth_repository.get_user_by_email",
            new_callable=AsyncMock,
            return_value=user,
        ):
            updated_user = await auth_service.auth_repository.clear_password_recovery_state(
                database,
                email="user@example.com",
            )

        self.assertIs(updated_user, user)
        self.assertIsNone(user.otp_value)
        self.assertIsNone(user.otp_at)
        self.assertFalse(user.is_verified)
        database.commit.assert_awaited_once()
        database.refresh.assert_awaited_once_with(user)

    async def test_invalid_and_expired_recovery_otps_do_not_reset_password(
        self,
    ) -> None:
        for error in (
            SupabaseAuthError(400, "Invalid OTP"),
            SupabaseAuthError(400, "OTP expired"),
        ):
            with self.subTest(message=error.message):
                database = AsyncMock()
                with (
                    patch(
                        "src.service.auth_service.auth_repository.get_user_by_email",
                        new_callable=AsyncMock,
                        return_value=SimpleNamespace(is_active=True),
                    ),
                    patch(
                        "src.service.auth_service.supabase_request",
                        new_callable=AsyncMock,
                        side_effect=error,
                    ) as supabase_request,
                    patch(
                        "src.service.auth_service.auth_repository.clear_password_recovery_state",
                        new_callable=AsyncMock,
                    ) as clear_recovery_state,
                ):
                    with self.assertRaises(SupabaseAuthError):
                        await auth_service.verify_recover_otp(
                            database,
                            email="user@example.com",
                            otp="123456",
                            password="new-password",
                        )

                supabase_request.assert_awaited_once()
                clear_recovery_state.assert_not_awaited()

    async def test_recovery_verification_requires_supabase_session(self) -> None:
        database = AsyncMock()
        with (
            patch(
                "src.service.auth_service.auth_repository.get_user_by_email",
                new_callable=AsyncMock,
                return_value=SimpleNamespace(is_active=True),
            ),
            patch(
                "src.service.auth_service.supabase_request",
                new_callable=AsyncMock,
                return_value={},
            ) as supabase_request,
            patch(
                "src.service.auth_service.auth_repository.clear_password_recovery_state",
                new_callable=AsyncMock,
            ) as clear_recovery_state,
        ):
            with self.assertRaisesRegex(SupabaseAuthError, "did not return"):
                await auth_service.verify_recover_otp(
                    database,
                    email="user@example.com",
                    otp="123456",
                    password="new-password",
                )

        supabase_request.assert_awaited_once()
        clear_recovery_state.assert_not_awaited()

    async def test_recovery_for_inactive_or_missing_local_user_is_rejected(
        self,
    ) -> None:
        for user in (None, SimpleNamespace(is_active=False)):
            with self.subTest(user=user):
                database = AsyncMock()
                with (
                    patch(
                        "src.service.auth_service.auth_repository.get_user_by_email",
                        new_callable=AsyncMock,
                        return_value=user,
                    ),
                    patch(
                        "src.service.auth_service.supabase_request",
                        new_callable=AsyncMock,
                    ) as supabase_request,
                ):
                    with self.assertRaises(ValueError):
                        await auth_service.verify_recover_otp(
                            database,
                            email="user@example.com",
                            otp="123456",
                            password="new-password",
                        )

                supabase_request.assert_not_awaited()

    async def test_recovery_controller_returns_success_without_access_token(
        self,
    ) -> None:
        request = make_request(
            {
                "email": "user@example.com",
                "otp": "123456",
                "password": "new-password",
            },
        )
        database = AsyncMock()
        with patch.object(
            auth_service,
            "verify_recover_otp",
            new_callable=AsyncMock,
        ) as verify_recover_otp:
            response = await auth_controller.verify_recover_otp(request, database)

        payload = json.loads(response.body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["data"], {})
        self.assertNotIn("access_token", payload["data"])
        verify_recover_otp.assert_awaited_once_with(
            database,
            email="user@example.com",
            otp="123456",
            password="new-password",
        )

    async def test_recovery_controller_rejects_supabase_invalid_otp(self) -> None:
        request = make_request(
            {
                "email": "user@example.com",
                "otp": "123456",
                "password": "new-password",
            },
        )
        with patch.object(
            auth_service,
            "verify_recover_otp",
            new_callable=AsyncMock,
            side_effect=SupabaseAuthError(400, "Invalid OTP"),
        ):
            response = await auth_controller.verify_recover_otp(
                request,
                AsyncMock(),
            )

        self.assertEqual(response.status_code, 401)

    async def test_forget_password_requests_supabase_recovery_email(self) -> None:
        with patch(
            "src.service.auth_service.supabase_request",
            new_callable=AsyncMock,
        ) as supabase_request:
            await auth_service.forget_password(email="user@example.com")

        supabase_request.assert_awaited_once_with(
            "POST",
            "/auth/v1/recover",
            json={"email": "user@example.com"},
        )

    async def test_verify_jwt_accepts_signed_application_token(self) -> None:
        settings = SimpleNamespace(
            jwt_secret_key="s" * 32,
            jwt_algorithm="HS256",
        )
        with patch("src.utils.helper_utils.get_settings", return_value=settings):
            token = get_jwt(
                {"user_id": str(uuid.uuid4())},
                timedelta(minutes=5),
                "refresh",
            )
            claims = verify_jwt(token)

        self.assertEqual(claims["token_type"], "refresh")

    async def test_verify_jwt_rejects_invalid_and_opaque_tokens(self) -> None:
        settings = SimpleNamespace(
            jwt_secret_key="s" * 32,
            jwt_algorithm="HS256",
        )
        with patch("src.utils.helper_utils.get_settings", return_value=settings):
            for token in ("not-a-jwt", "opaque-supabase-refresh-token"):
                with self.subTest(token=token):
                    with self.assertRaises(ValueError):
                        verify_jwt(token)

    async def test_refresh_controller_rejects_access_token_type(self) -> None:
        request = make_request(
            {},
            authorization="Bearer signed-access-token",
        )
        with (
            patch(
                "src.controllers.auth_controller.verify_jwt",
                return_value={"token_type": "access"},
            ),
            patch.object(
                auth_service,
                "refresh_token",
                new_callable=AsyncMock,
            ) as refresh_service,
        ):
            response = await auth_controller.refresh_token(request, AsyncMock())

        self.assertEqual(response.status_code, 401)
        refresh_service.assert_not_awaited()

    async def test_refresh_controller_passes_verified_refresh_claims_to_service(
        self,
    ) -> None:
        claims = {
            "token_type": "refresh",
            "user_id": str(uuid.uuid4()),
        }
        request = make_request(
            {},
            authorization="Bearer signed-refresh-token",
        )
        expected_tokens = {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "user_details": {},
        }
        with (
            patch(
                "src.controllers.auth_controller.verify_jwt",
                return_value=claims,
            ) as verify_token,
            patch.object(
                auth_service,
                "refresh_token",
                new_callable=AsyncMock,
                return_value=expected_tokens,
            ) as refresh_service,
        ):
            response = await auth_controller.refresh_token(request, AsyncMock())

        self.assertEqual(response.status_code, 200)
        verify_token.assert_called_once_with("signed-refresh-token")
        refresh_service.assert_awaited_once_with(
            unittest.mock.ANY,
            claims=claims,
        )

    async def test_register_and_login_service_contracts_remain_unchanged(self) -> None:
        user_id = uuid.uuid4()
        user = SimpleNamespace(
            id=user_id,
            name="Example User",
            username="example.user",
            email="user@example.com",
            role=UserRole.FOUNDER,
            is_active=True,
            is_verified=True,
        )
        database = AsyncMock()
        tokens = {"access_token": "app-access", "refresh_token": "app-refresh"}
        with (
            patch(
                "src.service.auth_service.auth_repository.get_user_by_email",
                new_callable=AsyncMock,
                side_effect=[None, user],
            ),
            patch(
                "src.service.auth_service.supabase_request",
                new_callable=AsyncMock,
                side_effect=[{"user": {"id": str(user_id)}}, {}],
            ) as supabase_request,
            patch(
                "src.service.auth_service.generate_unique_username",
                new_callable=AsyncMock,
                return_value="example.user",
            ),
            patch(
                "src.service.auth_service.auth_repository.create_user",
                new_callable=AsyncMock,
                return_value=user,
            ),
            patch(
                "src.service.auth_service.session_tokens",
                return_value=tokens,
            ) as session_tokens,
            patch("builtins.print"),
        ):
            registration = await auth_service.register(
                database,
                full_name="Example User",
                role=UserRole.FOUNDER,
                email="user@example.com",
                password="password",
            )
            login = await auth_service.login(
                database,
                email="user@example.com",
                password="password",
            )

        self.assertEqual(registration, tokens)
        self.assertEqual(login, tokens)
        self.assertEqual(supabase_request.await_count, 2)
        self.assertEqual(session_tokens.call_count, 2)


if __name__ == "__main__":
    unittest.main()
