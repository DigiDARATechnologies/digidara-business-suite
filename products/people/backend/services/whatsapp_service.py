"""Phase D: global credentials and recipients do not prove tenant ownership.

No current configuration binds a WhatsApp destination to a tenant. All sends
remain disabled until a reviewed ownership model exists. HikCentral's owner
slug does not establish ownership of a WhatsApp destination.
"""

OUTBOUND_DISABLED = 'WhatsApp delivery disabled: tenant destination ownership is not configured.'


class WhatsAppService:
    @staticmethod
    def is_configured():
        return False

    @staticmethod
    def send_template(to_phone, template_name, body_parameters, language_code=None):
        return False, OUTBOUND_DISABLED

    @staticmethod
    def send_leave_application_alert(leave_request):
        return False, OUTBOUND_DISABLED
