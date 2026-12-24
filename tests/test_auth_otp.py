import json
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, call, patch

from fastapi import FastAPI

from src.controllers import auth_controller
from src.models import schemas
from src.repository import auth_repository
from src.routes.routes import router
from src.service import auth_service
from src.utils.helper_utils import (
    SupabaseAuthError,
    get_jwt,
    verify_jwt,
)
from src.validators.auth_validations import validate_bearer_refresh_token


def make_request(payload: dict[str, str]):
    return SimpleNamespace(
        json=AsyncMock(return_value=payload),
        headers={},
    )


def make_user(*, is_verified: bool):
    return SimpleNamespace(
        id="00000000-0000-0000-0000-000000000001",
        email="user@example.com",
        is_verified=is_verified,
        is_active=True,
        username="test.user",
        name="Test User",
        role=SimpleNamespace(value="employee"),
    )


class AuthenticationOtpTests(unittest.IsolatedAsyncioTestCase):
    async def test_send_otp_requests_supabase_password_recovery_email(self):
        with patch.object(
            auth_service,
            "supabase_request",
            new_callable=AsyncMock,
            return_value={},
        ) as supabase_request:
            await auth_service.send_otp(email="user@example.com")

        supabase_request.assert_awaited_once_with(
            "POST",
            "/auth/v1/recover",
            json={"email": "user@example.com"},
        )

    async def test_verify_otp_uses_email_or_recovery_type_without_returning_session(self):
        database = AsyncMock()
        for user, expected_type, verification_response in (
            (
                make_user(is_verified=False),
                "email",
                {
                    "access_token": "supabase-email-token",
                    "refresh_token": "supabase-email-refresh-token",
                    "token_type": "bearer",
                    "user": {"id": "email-user"},
                },
            ),
            (
                make_user(is_verified=True),
                "recovery",
                {
                    "access_token": "supabase-recovery-token",
                    "refresh_token": "supabase-recovery-refresh-token",
                    "token_type": "bearer",
                    "user": {"id": "recovery-user"},
                },
            ),
        ):
            with self.subTest(verification_type=expected_type):
                with (
                    patch.object(
                        auth_service.auth_repository,
                        "get_user_by_email",
                        new_callable=AsyncMock,
                        return_value=user,
                    ),
                    patch(
                        "src.service.auth_service.auth_repository.update_otp_verification",
                        new_callable=AsyncMock,
                        return_value=user,
                    ) as update_verification,
                    patch.object(
                        auth_service,
                        "supabase_request",
                        new_callable=AsyncMock,
                        return_value=verification_response,
                    ) as supabase_request,
                ):
                    response = await auth_controller.verify_otp(
                        make_request(
                            {"email": user.email, "otp": "123456"}
                        ),
                        database,
                    )

                payload = json.loads(response.body)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(payload["data"], {})
                self.assertNotIn("access_token", response.body.decode())
                self.assertNotIn("refresh_token", response.body.decode())
                supabase_request.assert_awaited_once_with(
                    "POST",
                    "/auth/v1/verify",
                    json={
                        "email": user.email,
                        "token": "123456",
                        "type": expected_type,
                    },
                )
                update_verification.assert_awaited_once_with(
                    database,
                    email=user.email,
                    mark_verified=True,
                )

    async def test_invalid_otp_does_not_update_local_verification(self):
        for error in (
            SupabaseAuthError(400, "Invalid OTP"),
            SupabaseAuthError(410, "OTP expired"),
        ):
            with self.subTest(error=error.message):
                user = make_user(is_verified=False)
                database = AsyncMock()
                with (
                    patch.object(
                        auth_service.auth_repository,
                        "get_user_by_email",
                        new_callable=AsyncMock,
                        return_value=user,
                    ),
                    patch(
                        "src.service.auth_service.auth_repository.update_otp_verification",
                        new_callable=AsyncMock,
                    ) as update_verification,
                    patch.object(
                        auth_service,
                        "supabase_request",
                        new_callable=AsyncMock,
                        side_effect=error,
                    ),
                ):
                    response = await auth_controller.verify_otp(
                        make_request({"email": user.email, "otp": "000000"}),
                        database,
                    )

                self.assertEqual(response.status_code, 401)
                update_verification.assert_not_awaited()

    async def test_verify_otp_requires_a_local_user_before_calling_supabase(self):
        database = AsyncMock()
        with (
            patch.object(
                auth_service.auth_repository,
                "get_user_by_email",
                new_callable=AsyncMock,
                return_value=None,
            ),
            patch.object(
                auth_service,
                "supabase_request",
                new_callable=AsyncMock,
            ) as supabase_request,
        ):
            with self.assertRaisesRegex(ValueError, "User not found"):
                await auth_service.verify_otp(
                    database,
                    email="user@example.com",
                    otp="123456",
                )

        supabase_request.assert_not_awaited()

    async def test_local_verification_update_only_marks_email_verified(self):
        for initially_verified, mark_verified in ((False, True), (True, False)):
            with self.subTest(mark_verified=mark_verified):
                user = make_user(is_verified=initially_verified)
                database = AsyncMock()
                with patch.object(
                    auth_repository,
                    "get_user_by_email",
                    new_callable=AsyncMock,
                    return_value=user,
                ):
                    updated_user = await auth_repository.update_otp_verification(
                        database,
                        email=user.email,
                        mark_verified=mark_verified,
                    )

                self.assertIs(updated_user, user)
                self.assertIs(user.is_verified, initially_verified or mark_verified)
                self.assertIsNone(user.otp_value)
                self.assertIsNotNone(user.otp_at)
                database.commit.assert_awaited_once()
                database.refresh.assert_awaited_once_with(user)

    async def test_otp_verification_does_not_return_supabase_session(self):
        user = make_user(is_verified=False)
        with (
            patch.object(
                auth_service.auth_repository,
                "get_user_by_email",
                new_callable=AsyncMock,
                return_value=user,
            ),
            patch(
                "src.service.auth_service.auth_repository.update_otp_verification",
                new_callable=AsyncMock,
                return_value=user,
            ) as update_verification,
            patch.object(
                auth_service,
                "supabase_request",
                new_callable=AsyncMock,
                return_value={},
            ),
        ):
            result = await auth_service.verify_otp(
                AsyncMock(),
                email=user.email,
                otp="123456",
            )

        self.assertIsNone(result)
        update_verification.assert_awaited_once()

    async def test_forget_password_verifies_recovery_otp_then_updates_password(self):
        with patch.object(
            auth_service,
            "supabase_request",
            new_callable=AsyncMock,
            side_effect=[{"access_token": "recovery-session-token"}, {}],
        ) as supabase_request:
            await auth_service.forget_password(
                email="user@example.com",
                otp="123456",
                new_password="new-secure-password",
            )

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
                    json={"password": "new-secure-password"},
                    authorization="Bearer recovery-session-token",
                ),
            ],
        )

    async def test_forget_password_does_not_update_password_for_invalid_otp(self):
        with patch.object(
            auth_service,
            "supabase_request",
            new_callable=AsyncMock,
            side_effect=SupabaseAuthError(400, "Invalid OTP"),
        ) as supabase_request:
            with self.assertRaisesRegex(SupabaseAuthError, "Invalid OTP"):
                await auth_service.forget_password(
                    email="user@example.com",
                    otp="000000",
                    new_password="new-secure-password",
                )

        supabase_request.assert_awaited_once()

    async def test_forget_password_controller_returns_empty_success_data(self):
        request_payload = {
            "email": "user@example.com",
            "otp": "123456",
            "new_password": "new-secure-password",
        }
        with patch.object(
            auth_service,
            "forget_password",
            new_callable=AsyncMock,
        ) as forget_password:
            response = await auth_controller.forget_password(
                make_request(request_payload),
            )

        payload = json.loads(response.body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["message"], "Password updated successfully")
        self.assertEqual(payload["data"], {})
        forget_password.assert_awaited_once_with(
            email="user@example.com",
            otp="123456",
            new_password="new-secure-password",
        )

    def test_authentication_routes_contain_exactly_six_operations(self):
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        openapi_paths = app.openapi()["paths"]
        expected_paths = {
            ("/api/v1/register", "POST"),
            ("/api/v1/login", "POST"),
            ("/api/v1/refresh-token", "GET"),
            ("/api/v1/send-otp", "POST"),
            ("/api/v1/verify-otp", "POST"),
            ("/api/v1/forget-password", "POST"),
        }
        authentication_path_names = {path for path, _ in expected_paths}
        authentication_paths = {
            (path, method.upper())
            for path, operations in openapi_paths.items()
            if path in authentication_path_names
            for method in operations
        }
        self.assertEqual(authentication_paths, expected_paths)
        self.assertNotIn("/api/v1/verify-recover-otp", openapi_paths)

    def test_verify_otp_request_contract_remains_email_and_otp(self):
        self.assertEqual(
            set(schemas.VerifyOtpRequest.model_fields),
            {"email", "otp"},
        )

    def test_forget_password_request_requires_email_otp_and_new_password(self):
        self.assertEqual(
            set(schemas.ForgetPasswordRequest.model_fields),
            {"email", "otp", "new_password"},
        )

    def test_jwt_validation_accepts_valid_token_and_rejects_invalid_token(self):
        token = get_jwt(
            {"user_id": "00000000-0000-0000-0000-000000000001"},
            timedelta(minutes=1),
            "refresh",
        )
        self.assertEqual(verify_jwt(token)["token_type"], "refresh")
        with self.assertRaisesRegex(ValueError, "Invalid or expired"):
            verify_jwt("not-a-jwt")

    def test_validate_bearer_refresh_token(self):
        self.assertEqual(validate_bearer_refresh_token("Bearer refresh-token"), "refresh-token")
        self.assertEqual(validate_bearer_refresh_token("bEaReR refresh-token "), "refresh-token")
        self.assertIsNone(validate_bearer_refresh_token(""))
        self.assertIsNone(validate_bearer_refresh_token("Basic token"))
        self.assertIsNone(validate_bearer_refresh_token("Bearer "))

    async def test_refresh_controller_rejects_invalid_token(self):
        request = make_request({})
        request.headers["Authorization"] = "Bearer not-a-jwt"
        with patch.object(
            auth_service,
            "refresh_token",
            new_callable=AsyncMock,
        ) as refresh_service:
            response = await auth_controller.refresh_token(
                request,
                AsyncMock(),
            )

        self.assertEqual(response.status_code, 401)
        refresh_service.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
