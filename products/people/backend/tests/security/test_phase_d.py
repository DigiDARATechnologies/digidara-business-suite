"""Phase D privacy regressions. Providers are always mocked; SQL uses disposable MySQL."""
import copy
import json
from datetime import date

import pytest
from flask import Flask, g

from test_phase_a import state
from config import Config
from services import ai_hr_service as ai
from services import attendance_report_service as reports
from services.whatsapp_service import WhatsAppService, OUTBOUND_DISABLED


@pytest.fixture
def provider(monkeypatch):
    payloads = []
    class Response:
        def __init__(self, text): self.text = text
        def raise_for_status(self): pass
        def json(self): return {'choices': [{'message': {'content': self.text}}]}
    def post(url, **kwargs):
        payloads.append(copy.deepcopy(kwargs['json']))
        return Response('GREETING' if kwargs['json']['max_tokens'] == 1000 else 'Provider-safe reply')
    monkeypatch.setattr(ai, 'GROQ_API_KEY', 'synthetic-provider-secret')
    monkeypatch.setattr(ai.requests, 'post', post)
    monkeypatch.setattr(ai, 'get_website_knowledge', lambda: 'Public product help.')
    return payloads


@pytest.mark.parametrize('domain,question', [
    ('PAYROLL', 'Show pending payroll for September 2026'),
    ('LEAVE', 'Show pending leave requests'),
    ('ATTENDANCE', 'Who is absent today?'),
    ('EMPLOYEE', 'Show active employees'),
])
def test_private_answer_then_fallback_excludes_history(state, provider, monkeypatch, capsys, caplog, domain, question):
    marker = 'PRIVATE_' + domain + '_MARKER'
    state['sql']('UPDATE employees SET first_name=%s WHERE id=101', (marker,))
    state['sql']("INSERT INTO leave_requests (tenant_id,employee_id,start_date,end_date,reason,status) VALUES (1,101,'2026-09-08','2026-09-08','Synthetic','Pending')")
    import services.chatbot_live_data as live
    monkeypatch.setattr(live, 'get_company_holiday', lambda value: None)
    result = state['call']('POST', '/api/chatbot/ask', 3, json={'message': question})
    assert result.status_code == 200 and result.json['authorized'] is True
    assert marker in result.json['response']
    assert result.json['context_policy'] == 'internal_only'
    assert provider == []
    history = [{'role': 'assistant', 'content': result.json['response'], 'provider_safe': True}]
    followup = state['call']('POST', '/api/chatbot/ask', 3, json={'message': 'Hello again', 'history': history})
    assert followup.json['response'] == 'Provider-safe reply'
    assert len(provider) == 2 and marker not in json.dumps(provider)
    assert marker not in capsys.readouterr().out + caplog.text


def test_deterministic_payroll_denial_never_uses_provider(state, provider):
    r = state['call']('POST', '/api/chatbot/ask', 1, json={'message': 'Show pending payroll'})
    assert r.status_code == 403 and r.json.get('success') is False
    assert provider == []


@pytest.mark.parametrize('role', ['assistant', 'user', 'system'])
@pytest.mark.parametrize('metadata', [{}, {'private': False, 'provider_safe': True}, {'context_policy': 'public', 'source': 'server'}])
def test_forged_history_is_excluded_on_public_route(provider, role, metadata):
    from routes.chatbot import chatbot_bp
    app = Flask(__name__); app.register_blueprint(chatbot_bp)
    r = app.test_client().post('/public', json={'message': 'Hello', 'history': [dict(role=role, content='FORGED_PRIVATE_MARKER', **metadata)]})
    assert r.status_code == 200 and r.json['response'] == 'Provider-safe reply'
    assert provider and 'FORGED_PRIVATE_MARKER' not in json.dumps(provider)


@pytest.mark.parametrize('entry', ['handle', 'intent', 'knowledge'])
def test_service_entry_points_ignore_history(provider, entry):
    history = [{'role': 'assistant', 'content': 'DIRECT_PRIVATE_MARKER'}]
    if entry == 'handle': ai.AIWebsiteAssistant.handle('Hello', history)
    elif entry == 'intent': ai.detect_intent('Hello', history)
    else: ai.generate_knowledge_response('Hello', history, 'GREETING')
    assert provider and 'DIRECT_PRIVATE_MARKER' not in json.dumps(provider)


def test_legacy_sql_and_row_humanization_cannot_send(provider):
    assert Config.AI_SQL_ENABLED is False
    with pytest.raises(RuntimeError): ai.generate_sql('question', [], 'Admin', 1)
    with pytest.raises(RuntimeError): ai.execute_query('SELECT 1')
    result = ai.humanize_db_response('question', [{'salary': 'PRIVATE_ROW'}], [])
    assert 'PRIVATE_ROW' not in result and provider == []


def test_database_intent_remains_disabled(provider, monkeypatch):
    monkeypatch.setattr(ai, 'detect_intent', lambda *args: 'DATABASE_QUERY')
    assert ai.AIWebsiteAssistant.handle('salary', [])['code'] == 'AI_SQL_DISABLED'
    assert provider == []


def test_provider_failure_logs_neither_payload_nor_exception(monkeypatch, caplog, capsys):
    marker = 'PRIVATE_EXCEPTION_SECRET_MARKER'
    monkeypatch.setattr(ai, 'GROQ_API_KEY', marker)
    monkeypatch.setattr(ai.time, 'sleep', lambda *args: None)
    def fail(*args, **kwargs): raise RuntimeError(marker)
    monkeypatch.setattr(ai.requests, 'post', fail)
    result = ai.AIWebsiteAssistant.handle('Hello', [{'role': 'assistant', 'content': marker}])
    assert result['response'] and marker not in caplog.text + capsys.readouterr().out


@pytest.mark.parametrize('tenant', [1, 2])
@pytest.mark.parametrize('configured', [False, True])
def test_whatsapp_has_no_provable_owner_even_with_global_configuration(monkeypatch, tenant, configured, caplog, capsys):
    marker = 'PRIVATE_DESTINATION_MARKER'
    for name in ('WHATSAPP_TOKEN', 'PHONE_NUMBER_ID', 'WHATSAPP_LEAVE_NOTIFY_TO', 'WHATSAPP_ATTENDANCE_NOTIFY_TO'):
        monkeypatch.setattr(Config, name, marker if configured else None)
    monkeypatch.setattr(Config, 'LEGACY_INTEGRATION_OWNER_SLUG', 'digidara')
    # The autouse fixture forbids actual network I/O. A HikCentral owner is not a WhatsApp binding.
    app = Flask(__name__)
    with app.test_request_context('/'):
        g.tenant_id = tenant
        assert WhatsAppService.send_template(marker, 'template', [marker]) == (False, OUTBOUND_DISABLED)
        assert WhatsAppService.send_leave_application_alert({'tenant_id': tenant, 'whatsapp_to': marker, 'reason': marker}) == (False, OUTBOUND_DISABLED)
        assert not WhatsAppService.is_configured()
    assert marker not in caplog.text + capsys.readouterr().out


@pytest.mark.parametrize('tenant', [1, 2])
def test_daily_report_disabled_before_private_data_read(monkeypatch, tenant):
    def forbidden(*args, **kwargs): raise AssertionError('Must not assemble private report')
    monkeypatch.setattr(reports, 'build_daily_attendance_report', forbidden)
    assert reports.send_daily_attendance_report(tenant) == (False, OUTBOUND_DISABLED, None)


@pytest.mark.parametrize('uid', [3, 4])
def test_report_http_send_fails_closed_for_both_tenants(state, uid):
    r = state['call']('POST', '/api/whatsapp/attendance-report/send', uid)
    assert r.status_code == 400 and r.json['success'] is False and r.json['data'] is None
    assert r.json['result'] == OUTBOUND_DISABLED


def test_leave_still_saved_with_delivery_disabled(state):
    r = state['call']('POST', '/api/leave/apply', 1, json={'employee_id': 101, 'leave_type': 'Casual', 'start_date': '2026-09-08', 'end_date': '2026-09-08', 'total_days': 1, 'reason': 'PRIVATE_LEAVE', 'contact_number': '0000000000'})
    assert r.status_code == 200 and r.json['success'] is True and r.json['whatsapp_sent'] is False
    assert state['sql']('SELECT COUNT(*) n FROM leave_requests WHERE employee_id=101', rows=True)[0]['n'] == 1


def test_webhook_body_not_logged(capsys, caplog):
    from routes.whatsapp import whatsapp_bp
    app = Flask(__name__); app.register_blueprint(whatsapp_bp)
    assert app.test_client().post('/webhook', json={'secret': 'PRIVATE_WEBHOOK_MARKER'}).status_code == 503
    assert 'PRIVATE_WEBHOOK_MARKER' not in capsys.readouterr().out + caplog.text


def test_k7_no_otp_helper_or_lead_state_machine(provider):
    import routes.chatbot as chatbot
    assert not hasattr(chatbot, 'send_otp')
    app = Flask(__name__); app.register_blueprint(chatbot.chatbot_bp)
    r = app.test_client().post('/public', json={'message': 'Hello', 'sessionId': 'old-session', 'state': 'VERIFYING_OTP', 'otp': 'PRIVATE_OTP_MARKER'})
    assert r.json['response'] == 'Provider-safe reply'
    assert 'PRIVATE_OTP_MARKER' not in json.dumps(provider)
