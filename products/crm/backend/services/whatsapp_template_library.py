"""Global, code-versioned WhatsApp template blueprints.

These definitions are suggestions only. Each tenant submits its own copy to
its own WABA and Meta remains authoritative for category and approval status.
"""

BLUEPRINTS = [
    {"key": "lead_welcome", "group": "lead_enquiries", "title": "Lead welcome", "category": "UTILITY", "body": "Hi {{1}}, thank you for contacting {{2}} about {{3}}. We received your enquiry and our team will respond soon.", "samples": ["Priya", "Acme Learning", "Data Analytics"], "trigger": "lead_created"},
    {"key": "lead_details", "group": "lead_enquiries", "title": "Requested details", "category": "UTILITY", "body": "Hi {{1}}, here are the details you requested about {{2}}: {{3}}.", "samples": ["Priya", "Data Analytics", "Classes start on 15 October"]},
    {"key": "registration_received", "group": "lead_enquiries", "title": "Registration received", "category": "UTILITY", "body": "Hi {{1}}, we received your registration for {{2}}. Your reference number is {{3}}.", "samples": ["Priya", "Data Analytics", "REG-1042"]},
    {"key": "task_assigned", "group": "tasks_appointments", "title": "Task assigned", "category": "UTILITY", "body": "Hi {{1}}, a task has been assigned to you: {{2}}. Due: {{3}}. Please check your CRM workspace.", "samples": ["Arun", "Call the new lead", "10 October 2026"], "trigger": "task_assigned"},
    {"key": "appointment_confirmation", "group": "tasks_appointments", "title": "Appointment confirmation", "category": "UTILITY", "body": "Hi {{1}}, your appointment with {{2}} is confirmed for {{3}}.", "samples": ["Priya", "Acme Learning", "10 October at 3:00 PM"]},
    {"key": "appointment_reminder", "group": "tasks_appointments", "title": "Appointment reminder", "category": "UTILITY", "body": "Hi {{1}}, this is a reminder for your appointment with {{2}} at {{3}}.", "samples": ["Priya", "Acme Learning", "3:00 PM today"]},
    {"key": "appointment_reschedule", "group": "tasks_appointments", "title": "Appointment rescheduled", "category": "UTILITY", "body": "Hi {{1}}, your appointment with {{2}} has been rescheduled to {{3}}.", "samples": ["Priya", "Acme Learning", "11 October at 11:00 AM"]},
    {"key": "support_status", "group": "tasks_appointments", "title": "Support status update", "category": "UTILITY", "body": "Hi {{1}}, your request {{2}} is now {{3}}.", "samples": ["Priya", "SUP-1042", "resolved"]},
    {"key": "requested_info_followup", "group": "ai_followups", "title": "Requested information follow-up", "category": "UTILITY", "body": "Hi {{1}}, following up on the {{2}} information you requested. Would you like help with the next step?", "samples": ["Priya", "Data Analytics"]},
    {"key": "agreed_action_reminder", "group": "ai_followups", "title": "Appointment or agreed-action reminder", "category": "UTILITY", "body": "Hi {{1}}, a reminder about our agreed next step for {{2}} on {{3}}.", "samples": ["Priya", "your application", "10 October"]},
    {"key": "sales_reengagement", "group": "ai_followups", "title": "General sales re-engagement", "category": "MARKETING", "body": "Hi {{1}}, are you still interested in {{2}}? Reply to learn about the options available to you.", "samples": ["Priya", "Data Analytics"]},
    {"key": "offer_followup", "group": "ai_followups", "title": "Campaign or offer follow-up", "category": "MARKETING", "body": "Hi {{1}}, we wanted to remind you about {{2}} from {{3}}. Reply if you would like more details.", "samples": ["Priya", "our October offer", "Acme Learning"]},
    {"key": "account_verification", "group": "authentication", "title": "Account verification code", "category": "AUTHENTICATION", "body": "{{1}} is your verification code.", "samples": ["123456"], "otp": True, "campaign_eligible": False},
    {"key": "login_code", "group": "authentication", "title": "Login code", "category": "AUTHENTICATION", "body": "{{1}} is your login code.", "samples": ["123456"], "otp": True, "campaign_eligible": False, "trigger": "login_otp"},
    {"key": "password_reset", "group": "authentication", "title": "Password reset code", "category": "AUTHENTICATION", "body": "{{1}} is your password reset code.", "samples": ["123456"], "otp": True, "campaign_eligible": False},
    {"key": "two_step_verification", "group": "authentication", "title": "Two-step verification code", "category": "AUTHENTICATION", "body": "{{1}} is your two-step verification code.", "samples": ["123456"], "otp": True, "campaign_eligible": False},
    {"key": "service_update", "group": "service_updates", "title": "Service update", "category": "UTILITY", "body": "Hi {{1}}, an update for {{2}}: {{3}}.", "samples": ["Priya", "your service request", "Work is now complete"]},
]

GROUPS = [
    {"key": "all", "label": "All templates"},
    {"key": "ai_followups", "label": "AI follow-ups"},
    {"key": "lead_enquiries", "label": "Lead & enquiries"},
    {"key": "tasks_appointments", "label": "Tasks & appointments"},
    {"key": "authentication", "label": "Authentication / OTP"},
    {"key": "service_updates", "label": "Other service updates"},
]

TRIGGERS = [
    {"key": "lead_created", "label": "New lead welcome", "description": "Send once after an eligible lead is created."},
    {"key": "task_assigned", "label": "Task assigned to staff", "description": "Send once to the assigned staff member's number."},
    {"key": "ai_followup", "label": "AI scheduled follow-up", "description": "Use the existing schedule and stop rules."},
    {"key": "login_otp", "label": "Login verification code", "description": "OTP is generated securely at sign-in time."},
]


def blueprint_for(key):
    return next((item for item in BLUEPRINTS if item["key"] == key), None)
