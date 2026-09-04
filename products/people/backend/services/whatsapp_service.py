import json
import re
import urllib.error
import urllib.request

from config import Config


class WhatsAppService:
    @staticmethod
    def _normalize_phone(phone_number):
        if not phone_number:
            return None

        digits = re.sub(r"\D", "", str(phone_number))
        if len(digits) == 10:
            return f"91{digits}"
        return digits or None

    @staticmethod
    def is_configured():
        return bool(Config.WHATSAPP_TOKEN and Config.PHONE_NUMBER_ID)

    @staticmethod
    def send_template(to_phone, template_name, body_parameters, language_code=None):
        recipient = WhatsAppService._normalize_phone(to_phone)
        if not recipient:
            return False, "WhatsApp recipient phone number is missing."

        if not WhatsAppService.is_configured():
            return False, "WhatsApp credentials are missing."

        language = language_code or Config.WHATSAPP_TEMPLATE_LANGUAGE
        url = (
            f"https://graph.facebook.com/{Config.WHATSAPP_API_VERSION}/"
            f"{Config.PHONE_NUMBER_ID}/messages"
        )

        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": str(value)}
                            for value in body_parameters
                        ],
                    }
                ],
            },
        }

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {Config.WHATSAPP_TOKEN}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                response_body = response.read().decode("utf-8")
                return True, response_body
        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace")
            return False, f"HTTP {error.code}: {error_body}"
        except Exception as error:
            return False, str(error)

    @staticmethod
    def send_leave_application_alert(leave_request):
        recipient = (
            leave_request.get("whatsapp_to")
            or Config.WHATSAPP_LEAVE_NOTIFY_TO
        )

        employee_name = leave_request.get("employee_name") or "Employee"
        request_id = leave_request.get("request_id") or "-"
        leave_type = leave_request.get("leave_type") or "Leave"
        start_date = leave_request.get("start_date") or "-"
        end_date = leave_request.get("end_date") or "-"
        total_days = leave_request.get("total_days") or "-"
        reason = leave_request.get("reason") or "-"
        contact_number = leave_request.get("contact_number") or "-"

        return WhatsAppService.send_template(
            recipient,
            Config.WHATSAPP_LEAVE_TEMPLATE,
            [
                employee_name,
                request_id,
                leave_type,
                start_date,
                end_date,
                total_days,
                reason,
                contact_number,
            ],
        )
