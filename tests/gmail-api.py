import os
import pytest
from dotenv import load_dotenv
load_dotenv()
from pathlib import Path
from base64 import urlsafe_b64encode
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pytest_bdd import scenarios, given, when, then
from playwright.sync_api import sync_playwright

TOKEN_PATH = Path(".auth/token.json")
scenarios("features/gmail_api.feature")

EMAIL_RECIPIENT = "soviar.juraj@gmail.com"

# --------------------------
# Helpers
# --------------------------

def get_access_token(request_context, refresh_token):
    response = request_context.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.getenv("GMAIL_CLIENT_ID"),
            "client_secret": os.getenv("GMAIL_CLIENT_SECRET"),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
    )

    data = response.json()
    print("STATUS:", response.status, data)
    return data["access_token"]

def encode_email():
    base_path = Path(__file__).parent / "helpers"
    body_path = base_path / "emailBody.txt"
    email_body = body_path.read_text(encoding="utf-8")
    attachment_path = base_path / "attachment.pdf" 

    message = MIMEMultipart()
    message["From"] = '"Playwright Tester" <me@gmail.com>'
    message["To"] = EMAIL_RECIPIENT
    message["Subject"] = "Playwright test email"

    message.attach(MIMEText(email_body, "plain", "utf-8"))

    with open(attachment_path, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())

    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f'attachment; filename="{attachment_path.name}"'
    )

    message.attach(part)
    raw = urlsafe_b64encode(message.as_bytes()).decode("utf-8").rstrip("=")
    return raw

# --------------------------
# Step Definitions
# --------------------------

@pytest.fixture
def api_request_context():
    playwright = sync_playwright().start()
    context = playwright.request.new_context()
    yield context
    context.dispose()
    playwright.stop()

@pytest.fixture
def auth_context():
    return {}

@given("I have an APIRequestContext")
def step_given_api_request_context(api_request_context):
    pass

@when("I login via OAuth")
def oauth_login(api_request_context, auth_context):
    response = api_request_context.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.getenv("GMAIL_CLIENT_ID"),
            "client_secret": os.getenv("GMAIL_CLIENT_SECRET"),
            "code": os.getenv("GMAIL_AUTH_CODE"),
            "grant_type": "authorization_code",
            "redirect_uri": "http://localhost",
        },
    )

    data = response.json()
    print("OAuth response:", data)

    refresh_token = data.get("refresh_token")
    access_token = data.get("access_token")

    assert refresh_token, f"OAuth failed: {data}"

    auth_context["refresh_token"] = refresh_token
    auth_context["access_token"] = access_token

@when("I send an email")
def send_email(api_request_context, auth_context):
    refresh_token = auth_context["refresh_token"]

    access_token = get_access_token(api_request_context, refresh_token)
    encoded_email = encode_email()

    response = api_request_context.post(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        data={"raw": encoded_email},
    )

    assert response.status == 200
    data = response.json()

    auth_context["message_id"] = data["id"]
    print("Email sent:", data)

@then("the email exists in the sent folder")
def verify_email(api_request_context, auth_context):
    access_token = get_access_token(
        api_request_context,
        auth_context["refresh_token"]
    )

    message_id = auth_context["message_id"]

    response = api_request_context.get(
        f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status == 200

    data = response.json()

    assert "SENT" in data["labelIds"]
    print("Email verified in SENT")

@then("I logout by revoking access token")
def oauth_logout(api_request_context, auth_context):
    refresh_token = auth_context["refresh_token"]
    access_token = get_access_token(api_request_context, refresh_token)

    response = api_request_context.post(
        f"https://oauth2.googleapis.com/revoke?token={access_token}",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status == 200
    print("Token revoked")

