from services.mail_service import MailService


class FakeSmtp:
    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.login_args = None
        self.message = None

    def starttls(self):
        pass

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, message):
        self.message = message

    def quit(self):
        pass


def test_gmail_configuration_normalizes_grouped_app_password(monkeypatch):
    monkeypatch.setenv("MAIL_SERVER", "smtp.gmail.com")
    monkeypatch.setenv("MAIL_PORT", "587")
    monkeypatch.setenv("MAIL_USERNAME", "employee@example.com")
    monkeypatch.setenv("MAIL_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("MAIL_DEFAULT_SENDER", "incorrect@example.com")
    instances = []
    monkeypatch.setattr(
        "services.mail_service.smtplib.SMTP",
        lambda host, port, timeout=None: instances.append(FakeSmtp(host, port, timeout)) or instances[-1],
    )
    assert MailService.send_email("recipient@example.com", "Subject", "<p>Body</p>") is True
    assert instances[0].login_args == ("employee@example.com", "abcdefghijklmnop")
    assert instances[0].timeout == 10
    assert instances[0].message["From"] == "employee@example.com"


def test_gmail_rejects_non_app_password_length(monkeypatch):
    monkeypatch.setenv("MAIL_SERVER", "smtp.gmail.com")
    monkeypatch.setenv("MAIL_USERNAME", "employee@example.com")
    monkeypatch.setenv("MAIL_PASSWORD", "too-short")
    assert MailService.send_email("recipient@example.com", "Subject", "Body") is False


def test_shared_templates_brand_activation_and_password_reset(monkeypatch):
    messages = []
    monkeypatch.setattr(
        MailService,
        "send_email",
        lambda email, subject, html: messages.append((subject, html)) or True,
    )

    assert MailService.send_activation_email(
        "recipient@example.com", "https://people.example.com/activate?token=abc&next=home"
    ) is True
    assert MailService.send_otp_email("recipient@example.com", "123456") is True

    activation_subject, activation_html = messages[0]
    otp_subject, otp_html = messages[1]
    assert activation_subject == "Activate your DigiDARA People account"
    assert "DigiDARA People" in activation_html
    assert "Set password and activate account" in activation_html
    assert "token=abc&amp;next=home" in activation_html
    assert otp_subject == "Reset Your Password - DigiDARA People"
    assert "DigiDARA People" in otp_html
    assert "123456" in otp_html
