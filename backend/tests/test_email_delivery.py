import smtplib

import pytest

from app.core import email as email_service


class FakeSMTP:
    def __init__(self, *, disconnect_on_send=False):
        self.disconnect_on_send = disconnect_on_send
        self.message_accepted = False

    def ehlo(self):
        return 250, b"ok"

    def starttls(self, context):
        return 220, b"ready"

    def login(self, username, password):
        return 235, b"authenticated"

    def send_message(self, message):
        if self.disconnect_on_send:
            raise smtplib.SMTPServerDisconnected("disconnected before acceptance")
        self.message_accepted = True
        return {}

    def quit(self):
        if self.message_accepted:
            raise smtplib.SMTPServerDisconnected("closed after message acceptance")
        return 221, b"bye"


def configure_mail(monkeypatch):
    monkeypatch.setattr(email_service.settings, "smtp_username", "sender@example.org")
    monkeypatch.setattr(email_service.settings, "smtp_app_password", "test-app-password")
    monkeypatch.setattr(email_service.settings, "smtp_from_email", "sender@example.org")


def test_email_delivery_acceptance_survives_disconnect_on_quit(monkeypatch):
    configure_mail(monkeypatch)
    fake = FakeSMTP()
    monkeypatch.setattr(email_service.smtplib, "SMTP", lambda *args, **kwargs: fake)

    email_service.send_otp_email("student@example.org", "123456", "email_verification")

    assert fake.message_accepted


def test_email_delivery_disconnect_before_acceptance_is_reported(monkeypatch):
    configure_mail(monkeypatch)
    fake = FakeSMTP(disconnect_on_send=True)
    monkeypatch.setattr(email_service.smtplib, "SMTP", lambda *args, **kwargs: fake)

    with pytest.raises(email_service.MailDeliveryError):
        email_service.send_otp_email("student@example.org", "123456", "email_verification")
