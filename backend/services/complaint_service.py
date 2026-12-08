from datetime import datetime, timezone
import time
from typing import Any

from repositories.complaint_repository import (
    get_complaint_by_id_for_user,
    get_complaint_by_number_for_user,
    get_complaint_ownership_info,
    get_latest_complaint_by_user_id,
)
from services.complaint_access_service import ComplaintAccessService
from services.complaint_normalizer import normalize_complaint_number
from services.privacy_filter import sanitize_complaint_record


class ComplaintService:
    """
    Direct MySQL complaint retrieval, privacy filtering, and cross-user
    authorization orchestration engine.

    Enforces ownership or verified single-complaint OTP grants, strips PII and
    internal database fields, and never calls Ollama/LLM.
    """

    def __init__(self, access_service: ComplaintAccessService | None = None):
        self.access_service = access_service or ComplaintAccessService()

    @staticmethod
    def validate_complaint_number(complaint_number: str | None) -> str | None:
        """Return canonical GCC-YYYY-NNNNNN if unambiguous and valid, else None."""
        return normalize_complaint_number(complaint_number)

    @staticmethod
    def sanitize_complaint(complaint: dict[str, Any]) -> dict[str, Any]:
        """Return a privacy-filtered complaint dictionary without internal fields or PII."""
        return sanitize_complaint_record(complaint)

    def get_latest_complaint_for_user(self, user_id: int) -> dict[str, Any] | None:
        complaint = get_latest_complaint_by_user_id(user_id)
        return self.sanitize_complaint(complaint) if complaint else None

    def get_complaint_by_number(
        self,
        complaint_number: str,
        user_id: int,
    ) -> dict[str, Any] | None:
        normalized = self.validate_complaint_number(complaint_number)
        if not normalized:
            return None

        complaint = get_complaint_by_number_for_user(normalized, user_id)
        return self.sanitize_complaint(complaint) if complaint else None

    @staticmethod
    def format_complaint_answer(
        complaint: dict[str, Any],
        followup_field: str | None = None,
    ) -> str:
        """Format a concise, privacy-filtered complaint response."""
        number = complaint["complaint_number"]
        title = complaint["title"]
        description = complaint.get("description") or ""
        status = complaint["status"]
        department = complaint.get("department_name") or "Not available"
        sector = complaint.get("sector_name") or "Not available"
        submitted_at = complaint["submitted_at"]
        last_updated_at = complaint["last_updated_at"]
        resolved_at = complaint.get("resolved_at")
        history = complaint.get("status_history", [])

        if followup_field == "submitted_at":
            return (
                f"Your complaint {number} ({title}) was submitted on "
                f"{submitted_at}. Its current status is {status}."
            )

        if followup_field == "last_updated_at":
            return (
                f"Your complaint {number} ({title}) was last updated on "
                f"{last_updated_at}. Its current status is {status}."
            )

        if followup_field == "resolved_at":
            if resolved_at:
                return (
                    f"Your complaint {number} ({title}) was resolved on "
                    f"{resolved_at}."
                )
            return (
                f"Your complaint {number} ({title}) has not been marked as "
                f"resolved yet. Current status: {status}."
            )

        if followup_field == "department":
            return (
                f"Your complaint {number} ({title}) is assigned to "
                f"{department} (Sector: {sector}). Current status: {status}."
            )

        if followup_field == "location":
            return (
                f"For privacy protection, residential addresses and exact "
                f"location details for complaint {number} are not displayed."
            )

        if followup_field == "history":
            if not history:
                return (
                    f"Complaint {number} currently has status {status}, "
                    f"with no additional status history entries recorded."
                )
            lines = [f"Status history for complaint {number} (current status: {status}):"]
            for item in history:
                remark_part = f" — {item['remarks']}" if item.get("remarks") else ""
                lines.append(f"- {item['new_status']} ({item['changed_at']}){remark_part}")
            return "\n".join(lines)

        if followup_field == "status":
            latest_note = ""
            if history:
                latest_item = history[-1]
                latest_note = f"\nLatest update: {latest_item['new_status']} ({latest_item['changed_at']})"
            return (
                f"Your complaint {number} ({title}) is currently {status}.\n"
                f"Last updated: {last_updated_at}{latest_note}"
            )

        answer = (
            f"Complaint {number} concerns: {title}.\n"
            + (f"Details: {description}\n" if description else "")
            + "\n"
            f"Current status: {status}\n"
            f"Department: {department}\n"
            f"Sector: {sector}\n"
            f"Submitted: {submitted_at}\n"
            f"Last updated: {last_updated_at}"
        )

        if resolved_at:
            answer += f"\nResolved: {resolved_at}"

        if history:
            answer += "\n\nComplaint status history:"
            for item in history:
                remark_part = f" — {item['remarks']}" if item.get("remarks") else ""
                answer += f"\n- {item['new_status']} ({item['changed_at']}){remark_part}"

        return answer

    @staticmethod
    def _get_active_grant(
        authorized_complaints: dict[str, Any] | None,
        complaint_number: str,
        requesting_user_id: int,
    ) -> dict[str, Any] | None:
        if not authorized_complaints:
            return None

        grant = authorized_complaints.get(complaint_number)
        if not grant or grant.get("requesting_user_id") != requesting_user_id:
            return None

        expires_at = grant.get("expires_at")
        if not expires_at:
            return None

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)

        if expires_at <= now:
            authorized_complaints.pop(complaint_number, None)
            return None

        return grant

    def handle_complaint_query(
        self,
        user: dict[str, Any],
        complaint_number: str | None = None,
        invalid_complaint_number: str | None = None,
        followup_field: str | None = None,
        session_id: str | None = None,
        authorized_complaints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a direct MySQL complaint retrieval or initiate cross-user OTP."""
        if invalid_complaint_number:
            return {
                "answer": (
                    f"'{invalid_complaint_number}' appears incomplete or does not match "
                    f"the GCC complaint number format (for example, GCC-2026-000010). "
                    f"Please provide the complete complaint number."
                ),
                "status": "unanswered",
                "reason": "invalid_complaint_number",
                "active_complaint_number": None,
                "challenge": None,
                "db_duration_ms": 0.0,
            }

        user_id = user.get("user_id") if isinstance(user, dict) else None
        if user_id is None:
            return {
                "answer": (
                    "Please sign in with your registered mobile number to "
                    "securely access complaint details."
                ),
                "status": "auth_required",
                "reason": "authentication_required",
                "active_complaint_number": None,
                "challenge": None,
                "db_duration_ms": 0.0,
            }

        t0 = time.perf_counter()
        try:
            if complaint_number:
                normalized = self.validate_complaint_number(complaint_number)
                if not normalized:
                    return {
                        "answer": (
                            f"'{complaint_number}' does not match the GCC complaint "
                            f"number format (for example, GCC-2026-000010). Please "
                            f"provide the complete complaint number."
                        ),
                        "status": "unanswered",
                        "reason": "invalid_complaint_number",
                        "active_complaint_number": None,
                        "challenge": None,
                        "db_duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                    }

                # 1. Check active single-complaint verified grant in this session.
                active_grant = self._get_active_grant(
                    authorized_complaints, normalized, user_id
                )
                if active_grant:
                    raw = get_complaint_by_id_for_user(
                        active_grant["complaint_id"],
                        active_grant["target_user_id"],
                    )
                    db_ms = round((time.perf_counter() - t0) * 1000, 2)
                    if raw:
                        sanitized = self.sanitize_complaint(raw)
                        return {
                            "answer": self.format_complaint_answer(
                                sanitized,
                                followup_field=followup_field,
                            ),
                            "status": "answered",
                            "reason": "authorized_cross_user_lookup",
                            "active_complaint_number": sanitized["complaint_number"],
                            "challenge": None,
                            "db_duration_ms": db_ms,
                        }

                # 2. Check ownership without fetching or exposing details first.
                ownership = get_complaint_ownership_info(normalized)
                if not ownership:
                    db_ms = round((time.perf_counter() - t0) * 1000, 2)
                    return {
                        "answer": (
                            "I couldn't find a complaint matching that complaint "
                            "number. Please check the number or contact GCC at 1913."
                        ),
                        "status": "unanswered",
                        "reason": "complaint_not_found_for_user",
                        "active_complaint_number": None,
                        "challenge": None,
                        "db_duration_ms": db_ms,
                    }

                if ownership["owner_user_id"] == user_id:
                    raw = get_complaint_by_id_for_user(
                        ownership["complaint_id"],
                        user_id,
                    )
                    db_ms = round((time.perf_counter() - t0) * 1000, 2)
                    if not raw:
                        return {
                            "answer": (
                                "I couldn't find that complaint under your registered "
                                "account. Please check the complaint number or contact "
                                "GCC at 1913."
                            ),
                            "status": "unanswered",
                            "reason": "complaint_not_found_for_user",
                            "active_complaint_number": None,
                            "challenge": None,
                            "db_duration_ms": db_ms,
                        }

                    sanitized = self.sanitize_complaint(raw)
                    return {
                        "answer": self.format_complaint_answer(
                            sanitized,
                            followup_field=followup_field,
                        ),
                        "status": "answered",
                        "reason": "mysql_complaint_lookup",
                        "active_complaint_number": sanitized["complaint_number"],
                        "challenge": None,
                        "db_duration_ms": db_ms,
                    }

                # 3. Complaint belongs to another registered user -> offer OTP confirmation.
                challenge = None
                if session_id:
                    challenge = self.access_service.initiate_challenge(
                        session_id=session_id,
                        requesting_user_id=user_id,
                        ownership_info=ownership,
                    )

                db_ms = round((time.perf_counter() - t0) * 1000, 2)

                if not challenge:
                    return {
                        "answer": (
                            "I couldn't find that complaint under your registered "
                            "account, and verification is currently unavailable for "
                            "that complaint. Please contact GCC at 1913."
                        ),
                        "status": "unanswered",
                        "reason": "cross_user_verification_unavailable",
                        "active_complaint_number": None,
                        "challenge": None,
                        "db_duration_ms": db_ms,
                    }

                return {
                    "answer": (
                        f"I couldn't find complaint {normalized} under your registered "
                        f"account. Would you like to verify access using the mobile "
                        f"number registered with this complaint ({challenge['masked_mobile']})?"
                    ),
                    "status": "cross_user_otp_required",
                    "reason": "cross_user_otp_required",
                    "active_complaint_number": None,
                    "challenge": challenge,
                    "db_duration_ms": db_ms,
                }

            # 4. Latest complaint for the currently authenticated user only.
            complaint = self.get_latest_complaint_for_user(user_id)
            db_ms = round((time.perf_counter() - t0) * 1000, 2)

            if not complaint:
                return {
                    "answer": (
                        "There are currently no complaints associated with your "
                        "account."
                    ),
                    "status": "answered",
                    "reason": "no_complaints_found",
                    "active_complaint_number": None,
                    "challenge": None,
                    "db_duration_ms": db_ms,
                }

            return {
                "answer": self.format_complaint_answer(
                    complaint,
                    followup_field=followup_field,
                ),
                "status": "answered",
                "reason": "latest_complaint_lookup",
                "active_complaint_number": complaint["complaint_number"],
                "challenge": None,
                "db_duration_ms": db_ms,
            }

        except Exception as error:
            db_ms = round((time.perf_counter() - t0) * 1000, 2)
            print("Complaint lookup failed:", error)
            return {
                "answer": (
                    "I'm sorry, but I'm unable to retrieve your complaint details "
                    "right now. Please try again later."
                ),
                "status": "unanswered",
                "reason": "complaint_lookup_error",
                "active_complaint_number": None,
                "challenge": None,
                "db_duration_ms": db_ms,
            }
