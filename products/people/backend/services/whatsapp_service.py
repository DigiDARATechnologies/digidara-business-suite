"""Phase D/F2 containment: tenant metadata does not authorize provider delivery.

F2 records configuration and unverified destinations. Verification and delivery
hardening remain deferred, so all sender entry points stay fail-closed.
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
