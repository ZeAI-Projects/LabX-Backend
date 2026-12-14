import re
import uuid


FOUNDER_ROLE_ID = uuid.UUID("550e8400-e29b-41d4-a716-446655440002")


def validate_role(role_id: uuid.UUID) -> str | None:
    if role_id != FOUNDER_ROLE_ID:
        return "Unsupported role"
    return None


def validate_otp(otp: str) -> str | None:
    if re.fullmatch(r"[0-9]{1,10}", otp) is None:
        return "OTP must contain between 1 and 10 digits"
    return None
