"""Phase B behavior against the same isolated MySQL fixture as Phase A."""
import datetime
import importlib
from concurrent.futures import ThreadPoolExecutor

import jwt
import pytest

from test_phase_a import state, PASSWORD, issue
from config import Config


def login(state, uid=1):
    response = state['call']('POST', '/api/login', None,
                             json={'email': f'user{uid}@example.invalid', 'password': PASSWORD})
    assert response.status_code == 200
    return response.json


def refresh(state, token):
    return state['call']('POST', '/api/refresh-token', None, json={'refresh_token': token})


def protected(state, token, path='/api/me/profile'):
    return state['app'].test_client().get(path, headers={'Authorization': 'Bearer ' + token})


def test_login_stores_only_digest(state):
    session = login(state)
    row = state['sql']('SELECT * FROM refresh_tokens', rows=True)[0]
    assert row['token'] is None and len(row['token_hash']) == 64
    assert session['refresh_token'] not in str(row)
    assert row['family_id'] and row['membership_id'] == 1
    assert protected(state, session['token']).status_code == 200
    payload = jwt.decode(session['token'], Config.JWT_SECRET, algorithms=['HS256'], options={'verify_aud': False})
    assert payload['exp'] - payload['iat'] == 900


def test_current_session_uses_employee_display_name_not_login_username(state):
    session = login(state)
    response = protected(state, session['token'], '/api/session')
    assert response.status_code == 200
    user = response.json['user']
    assert user['username'] == 'user1'
    assert user['name'] == 'Test Worker'
    assert user['employee_number'] == 1
    assert user['has_people_password'] is True


def test_current_session_identifies_google_linked_accounts(state):
    # Google-only accounts retain an internal random hash, not a password the
    # person has chosen. Model that distinct state explicitly.
    state['sql']("UPDATE users SET password_set_at=NULL WHERE id=1")
    state['sql']("""INSERT INTO user_identities
                  (tenant_id,user_id,provider,issuer,provider_subject,provider_email,email_verified)
                  VALUES (1,1,'google','https://accounts.google.com','subject-1','user1@example.invalid',1)""")
    session = login(state)
    response = protected(state, session['token'], '/api/session')
    assert response.status_code == 200
    assert response.json['user']['has_google_identity'] is True
    assert response.json['user']['has_people_password'] is False


def test_production_login_uses_http_only_refresh_cookie_not_json(state, monkeypatch):
    monkeypatch.setattr(Config, 'ENVIRONMENT', 'production')
    response = state['call']('POST', '/api/login', None,
                             json={'email': 'user1@example.invalid', 'password': PASSWORD})
    assert response.status_code == 200
    assert 'refresh_token' not in response.json
    cookie = response.headers['Set-Cookie']
    assert 'people_refresh=' in cookie and 'HttpOnly' in cookie and 'Secure' in cookie and 'SameSite=Lax' in cookie


def test_refresh_without_valid_access_rotates_and_preserves_expiry(state):
    first = login(state)
    expiry = state['sql']('SELECT expires_at FROM refresh_tokens', rows=True)[0]['expires_at']
    # Expired Authorization does not prevent refresh-credential authentication.
    response = state['app'].test_client().post('/api/refresh-token',
        headers={'Authorization': 'Bearer expired-or-invalid'}, json={'refresh_token': first['refresh_token']})
    assert response.status_code == 200 and response.headers['Cache-Control'] == 'no-store'
    second = response.json
    assert second['refresh_token'] != first['refresh_token']
    third = refresh(state, second['refresh_token'])
    assert third.status_code == 200
    rows = state['sql']('SELECT * FROM refresh_tokens ORDER BY id', rows=True)
    assert len(rows) == 3 and rows[0]['rotated_at'] and rows[1]['rotated_at']
    assert rows[2]['rotated_at'] is None and all(row['expires_at'] == expiry for row in rows)
    assert len({row['family_id'] for row in rows}) == 1


def test_replay_revokes_descendants_and_access_but_not_other_session(state):
    first = login(state); other = login(state)
    second = refresh(state, first['refresh_token']).json
    assert refresh(state, first['refresh_token']).status_code == 401
    assert refresh(state, second['refresh_token']).status_code == 401
    assert protected(state, second['token']).status_code == 401
    assert refresh(state, other['refresh_token']).status_code == 200
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens WHERE reuse_detected_at IS NOT NULL', rows=True)[0]['n'] >= 1


@pytest.mark.parametrize('mutation', [
    "UPDATE refresh_tokens SET expires_at=DATE_SUB(CURRENT_TIMESTAMP,INTERVAL 1 MINUTE)",
    "UPDATE refresh_tokens SET revoked_at=CURRENT_TIMESTAMP",
    "UPDATE users SET account_status='Suspended' WHERE id=1",
    "UPDATE tenant_memberships SET status='INACTIVE' WHERE id=1",
    "UPDATE employees SET status='Terminated' WHERE id=101",
    "UPDATE tenants SET status='SUSPENDED' WHERE id=1",
])
def test_inactive_sessions_cannot_refresh(state, mutation):
    session = login(state)
    state['sql'](mutation)
    assert refresh(state, session['refresh_token']).status_code == 401


def test_reactivated_account_cannot_restore_revoked_family(state):
    session = login(state)
    state['sql']("UPDATE users SET account_status='Suspended' WHERE id=1")
    state['sql']("UPDATE users SET account_status='Active' WHERE id=1")
    assert refresh(state, session['refresh_token']).status_code == 401


def test_foreign_membership_and_invalid_credentials(state):
    session = login(state)
    # Simulate a corrupt/misbound session record; never trust client tenant claims.
    state['sql']('UPDATE refresh_tokens SET membership_id=4 WHERE user_id=1')
    assert refresh(state, session['refresh_token']).status_code == 401
    assert refresh(state, 'x' * 64).status_code == 401
    assert refresh(state, None).status_code == 401
    assert state['call']('POST','/api/refresh-token',None,json=[]).status_code == 401


def test_logout_idempotent_and_scoped(state):
    first = login(state); second = login(state)
    for _ in range(2):
        assert state['call']('POST','/api/logout',None,json={'refresh_token': first['refresh_token']}).status_code == 200
    assert protected(state, first['token']).status_code == 401
    assert refresh(state, first['refresh_token']).status_code == 401
    assert refresh(state, second['refresh_token']).status_code == 200
    assert state['call']('POST','/api/logout',None,json={}).status_code == 200


def test_logout_all_revokes_only_current_user(state):
    first = login(state); second = login(state); foreign = login(state, 4)
    response = state['app'].test_client().post('/api/logout-all', headers={'Authorization': 'Bearer ' + first['token']})
    assert response.status_code == 200
    assert refresh(state, first['refresh_token']).status_code == 401
    assert refresh(state, second['refresh_token']).status_code == 401
    assert refresh(state, foreign['refresh_token']).status_code == 200


def test_concurrent_refresh_has_one_winner_then_family_is_revoked(state):
    first = login(state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: refresh(state, first['refresh_token']), range(2)))
    assert sorted(result.status_code for result in results) == [200, 401]
    winner = next(result.json for result in results if result.status_code == 200)
    assert refresh(state, winner['refresh_token']).status_code == 401
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens WHERE revoked_at IS NULL', rows=True)[0]['n'] == 0


@pytest.mark.parametrize('path', ['/api/change-password', '/api/employees/update-password'])
def test_password_change_revokes_every_session(state, path):
    first = login(state); second = login(state)
    new_password = 'New-PhaseB-Password!'
    response = state['app'].test_client().post(path, headers={'Authorization': 'Bearer ' + first['token']},
        json={'current_password': PASSWORD, 'new_password': new_password})
    assert response.status_code == 200
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens WHERE revoked_at IS NULL', rows=True)[0]['n'] == 0
    assert refresh(state, second['refresh_token']).status_code == 401
    assert protected(state, first['token']).status_code == 401
    assert state['call']('POST','/api/login',None,json={'email':'user1@example.invalid','password':new_password}).status_code == 200


def test_reset_revokes_every_session(state):
    first = login(state); second = login(state)
    payload = issue(state)
    assert state['call']('POST','/api/reset-password-now',None,json=payload).status_code == 200
    assert refresh(state, first['refresh_token']).status_code == 401
    assert refresh(state, second['refresh_token']).status_code == 401
    assert protected(state, first['token']).status_code == 401
    assert state['call']('POST','/api/login',None,json={'email':payload['email'],'password':payload['password']}).status_code == 200


def test_employee_offboarding_revokes_session(state):
    first = login(state)
    assert state['call']('DELETE','/api/employees/101',3).status_code == 200
    assert refresh(state, first['refresh_token']).status_code == 401


def test_demotion_uses_authoritative_permissions_on_refresh(state):
    first = login(state,2)
    assert protected(state, first['token'], '/api/activity/admin/all').status_code == 200
    assert state['call']('PUT','/api/credentials/2',3,json={'role':'Employee'}).status_code == 200
    second = refresh(state, first['refresh_token'])
    assert second.status_code == 200
    assert protected(state, second.json['token'], '/api/activity/admin/all').status_code == 403


def test_migration_scrubs_legacy_and_is_idempotent(state):
    from db import get_db_connection
    migration = importlib.import_module('migrations.versions.004_phase_b_refresh_sessions')
    state['sql']("INSERT INTO refresh_tokens (user_id,token,expires_at) VALUES (1,'legacy-plaintext',DATE_ADD(CURRENT_TIMESTAMP,INTERVAL 7 DAY))")
    conn = get_db_connection()
    try: migration.upgrade(conn); migration.upgrade(conn)
    finally: conn.close()
    row = state['sql']('SELECT * FROM refresh_tokens WHERE token_hash IS NULL',rows=True)[0]
    assert row['token'] is None and row['revoked_at'] is not None
    assert refresh(state, 'legacy-plaintext').status_code == 401


def test_legacy_access_token_requires_login(state):
    session = login(state)
    claims = jwt.decode(session['token'], Config.JWT_SECRET, algorithms=['HS256'], options={'verify_aud': False})
    claims.pop('session_id')
    assert protected(state, jwt.encode(claims, Config.JWT_SECRET, algorithm='HS256')).status_code == 401


def test_refresh_rollback_leaves_no_partial_rotation(state, monkeypatch):
    import session_security
    first = login(state)
    def fail(*args, **kwargs): raise RuntimeError('injected failure')
    with monkeypatch.context() as patch:
        patch.setattr(session_security, 'issue_session', fail)
        assert refresh(state, first['refresh_token']).status_code == 401
    row = state['sql']('SELECT * FROM refresh_tokens',rows=True)[0]
    assert row['rotated_at'] is None and row['revoked_at'] is None
    assert refresh(state, first['refresh_token']).status_code == 200


@pytest.mark.parametrize('uid,path,body', [
    (1, '/api/credentials/1', {'password': 'Admin-Changed-Password!'}),
    (3, '/api/settings/password', {'username': 'user3', 'password': 'Admin-Changed-Password!'}),
])
def test_administrator_password_events_revoke_sessions(state, uid, path, body):
    session = login(state, uid)
    assert state['call']('PUT', path, 3, json=body).status_code == 200
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens WHERE user_id=%s AND revoked_at IS NULL', (uid,), True)[0]['n'] == 0
    assert refresh(state, session['refresh_token']).status_code == 401
    assert protected(state, session['token']).status_code == 401


def test_membership_reactivation_does_not_restore_old_session(state):
    session = login(state)
    state['sql']("UPDATE tenant_memberships SET status='INACTIVE' WHERE id=1")
    state['sql']("UPDATE tenant_memberships SET status='ACTIVE' WHERE id=1")
    assert refresh(state, session['refresh_token']).status_code == 401


def test_refresh_racing_logout_cannot_leave_a_usable_family(state):
    session = login(state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rotation = pool.submit(refresh, state, session['refresh_token'])
        logout = pool.submit(state['call'], 'POST', '/api/logout', None, json={'refresh_token': session['refresh_token']})
        result = rotation.result()
        assert logout.result().status_code == 200
    assert result.status_code in (200, 401)
    if result.status_code == 200:
        assert refresh(state, result.json['refresh_token']).status_code == 401
    assert protected(state, session['token']).status_code == 401


def test_refresh_rate_limit_and_safe_logs(state, caplog):
    caplog.set_level('INFO', logger='people.sessions')
    session = login(state)
    assert refresh(state, session['refresh_token']).status_code == 200
    for _ in range(29):
        assert refresh(state, 'x' * 64).status_code == 401
    assert refresh(state, 'x' * 64).status_code == 429
    assert 'refresh_success' in caplog.text and 'refresh_rejection' in caplog.text
    assert session['refresh_token'] not in caplog.text and session['token'] not in caplog.text
