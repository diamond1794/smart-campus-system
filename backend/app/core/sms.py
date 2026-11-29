import base64
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

logger = logging.getLogger(__name__)


class SmsDeliveryError(Exception):
    """SMS configuration or delivery failed."""


def send_otp_sms(phone: str, code: str, purpose: str) -> None:
    if not settings.hubtel_client_id or not settings.hubtel_client_secret or not settings.hubtel_sender_id:
        raise SmsDeliveryError("Hubtel SMS is not configured")
    if len(settings.hubtel_sender_id) > 11:
        raise SmsDeliveryError("Hubtel sender ID must be 11 characters or fewer")

    action = "finish creating your student account" if purpose == "phone_verification" else "reset your password"
    message = {
        "From": settings.hubtel_sender_id,
        "To": phone.removeprefix("+"),
        "Content": (
            f"Your STU Smart Campus verification code is {code}. "
            f"Use it within {settings.otp_expiry_minutes} minutes to {action}."
        ),
    }
    credentials = f"{settings.hubtel_client_id}:{settings.hubtel_client_secret}".encode("utf-8")
    authorization = base64.b64encode(credentials).decode("ascii")
    request = Request(
        settings.hubtel_sms_url,
        data=json.dumps(message).encode("utf-8"),
        headers={"Authorization": f"Basic {authorization}", "Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
        if str(result.get("status")) != "0":
            logger.warning("Hubtel rejected OTP SMS (status=%s)", result.get("status"))
            raise SmsDeliveryError("SMS provider rejected the message")
    except HTTPError as exc:
        logger.warning("Hubtel OTP request failed (HTTP %s)", exc.code)
        raise SmsDeliveryError("Could not send SMS right now") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        logger.warning("OTP SMS delivery failed (%s)", type(exc).__name__)
        raise SmsDeliveryError("Could not send SMS right now") from exc
