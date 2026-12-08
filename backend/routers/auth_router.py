
from fastapi import APIRouter, HTTPException, Depends, Request, Response
from pydantic import BaseModel, Field

from config import (
    AUTH_DEV_OTP_ENABLED,
    AUTH_REFRESH_TOKEN_EXPIRE_DAYS,
    AUTH_REFRESH_COOKIE_NAME,
    AUTH_COOKIE_SECURE,
    PRIVACY_NOTICE_VERSION,
    TERMS_CONDITIONS_VERSION
)

from repositories.auth_repository import (
    get_user_by_mobile,
    record_user_consents
)

from services.auth_service import (
    request_dev_otp,
    verify_dev_otp,
    normalize_indian_mobile,
    ensure_refresh_storage_ready,
    issue_refresh_token_for_user,
    refresh_user_session,
    revoke_refresh_token,
)

from dependencies.auth import get_current_user


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


# -----------------------------
# Request models
# -----------------------------

class OTPRequest(BaseModel):
    mobile_number: str = Field(min_length=1, max_length=20)
    privacy_notice_accepted: bool
    terms_accepted: bool


class OTPVerificationRequest(BaseModel):
    mobile_number: str = Field(min_length=1, max_length=20)
    otp: str = Field(pattern=r"^\d{6}$")


# -----------------------------
# Request OTP
# -----------------------------

@router.post("/request-otp")
def send_otp(request: OTPRequest):

    if not request.privacy_notice_accepted or not request.terms_accepted:
        raise HTTPException(
            status_code=400,
            detail="Please accept the Privacy Notice and Terms before continuing."
        )

    # This stage supports synthetic test accounts only.
    if not AUTH_DEV_OTP_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="OTP service is not configured."
        )

    try:
        mobile_number = normalize_indian_mobile(
            request.mobile_number
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    try:
        user = get_user_by_mobile(mobile_number)

        if not user or user.get("mobile_is_test") != 1:
            raise HTTPException(
                status_code=400,
                detail="Unable to process OTP request for this account."
            )

        # Record both consent decisions using backend-controlled versions.
        record_user_consents(
            user_id=user["user_id"],
            privacy_version=PRIVACY_NOTICE_VERSION,
            terms_version=TERMS_CONDITIONS_VERSION
        )

        result = request_dev_otp(mobile_number)

        # OTP is displayed only in the backend development terminal.
        return {
            "status": "success",
            "message": result.get(
                "message",
                "Development OTP generated successfully."
            ),
            "expires_in_minutes": result.get("expires_in_minutes")
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("OTP request failed:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to process OTP request."
        )


# -----------------------------
# Verify OTP and issue JWT
# -----------------------------

def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=AUTH_REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=AUTH_COOKIE_SECURE,
        max_age=AUTH_REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=AUTH_REFRESH_COOKIE_NAME,
        path="/api/auth",
        httponly=True,
        samesite="lax",
        secure=AUTH_COOKIE_SECURE,
    )


@router.post("/verify-otp")
def verify_otp(request: OTPVerificationRequest, response: Response):

    if not AUTH_DEV_OTP_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="Development OTP verification is disabled."
        )

    try:
        mobile_number = normalize_indian_mobile(
            request.mobile_number
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    try:
        ensure_refresh_storage_ready()

        result = verify_dev_otp(
            mobile_number,
            request.otp
        )

        refresh_token = issue_refresh_token_for_user(
            result["user"]["user_id"]
        )
        _set_refresh_cookie(response, refresh_token)

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except RuntimeError as error:
        print("OTP verification storage error:", error)
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    except Exception as error:
        print("OTP verification failed:", error)

        raise HTTPException(
            status_code=500,
            detail="Authentication server error while verifying OTP. Please try again shortly."
        )


@router.post("/refresh")
def refresh_access_token(request: Request, response: Response):
    """Exchange a valid 7-day HttpOnly refresh cookie for a fresh access JWT."""
    raw_token = request.cookies.get(AUTH_REFRESH_COOKIE_NAME)
    if not raw_token:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=401,
            detail="Session expired. Please sign in again.",
        )

    try:
        refreshed = refresh_user_session(raw_token)
        _set_refresh_cookie(response, refreshed["refresh_token"])

        return {
            "status": "success",
            "access_token": refreshed["access_token"],
            "token_type": refreshed["token_type"],
            "expires_in_minutes": refreshed["expires_in_minutes"],
            "user": refreshed["user"],
        }

    except ValueError:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=401,
            detail="Your session has expired. Please sign in again.",
        )

    except Exception as error:
        print("Token refresh failed:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to refresh authentication session.",
        )


@router.post("/logout")
def logout_session(request: Request, response: Response):
    """Revoke the active 7-day refresh token and clear its cookie."""
    raw_token = request.cookies.get(AUTH_REFRESH_COOKIE_NAME)
    try:
        revoke_refresh_token(raw_token)
    except Exception as error:
        print("Logout revocation failed:", error)

    _clear_refresh_cookie(response)
    return {
        "status": "success",
        "logged_out": True,
    }


# -----------------------------
# Get authenticated user
# -----------------------------

@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):

    return {
        "status": "success",
        "user": {
            "user_ref": current_user["user_ref"],
            "display_name": current_user["display_name"],
            "mobile_number": current_user["mobile_number"],
            "mobile_verified": bool(current_user["mobile_verified"])
        }
    }
        