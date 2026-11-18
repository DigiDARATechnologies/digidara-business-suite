from datetime import datetime, timedelta
import hashlib
import secrets
from html import escape
from urllib.parse import urlparse
from flask import Blueprint,current_app,jsonify,request
from flask_jwt_extended import jwt_required
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import AccountToken,AuthSession,User,Tenant,Role
from routes.utils import current_user,current_tenant_id,permission_required,tenant_get_or_404
from services.account_email_service import configured,send_account_email
from services.password_policy import password_policy_error
from schemas import AccountTokenCompleteRequest
from security import validate_json

bp=Blueprint('account',__name__,url_prefix='/api')
GENERIC='If the account is eligible, an email with the next steps will be sent.'

def issue_account_token(user,purpose,minutes):
    now=datetime.utcnow()
    AccountToken.query.filter_by(user_id=user.id,purpose=purpose,consumed_at=None).update({'consumed_at':now},synchronize_session=False)
    raw=secrets.token_urlsafe(32)
    db.session.add(AccountToken(tenant_id=user.tenant_id,user_id=user.id,purpose=purpose,email_hash=hashlib.sha256(user.email.strip().lower().encode()).hexdigest(),token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=now+timedelta(minutes=minutes)))
    return raw

def send_link(user,purpose,token):
    base=(current_app.config.get('CRM_ACCOUNT_FRONTEND_URL') or current_app.config.get('CRM_FRONTEND_URL','')).rstrip('/')
    parsed=urlparse(base)
    if parsed.scheme not in ('http','https') or not parsed.netloc: raise RuntimeError('Account link origin is not configured.')
    label={'reset':'Reset your CRM password','verify':'Verify your CRM email','invite':'Accept your CRM workspace invitation'}[purpose]
    url=f'{base}/account/{purpose}#token={token}'
    # Do not depend on Gmail or another email client to auto-link a plain-text
    # URL containing a fragment. Some clients link only the part before '#',
    # which opens the resend form without the token. An explicit HTML anchor
    # preserves the complete client-side token while keeping it out of HTTP
    # requests, proxy logs, and referrer headers.
    safe_url=escape(url,quote=True);safe_label=escape(label)
    html=(
        '<div style="font-family:Arial,sans-serif;color:#17243a;line-height:1.6">'
        f'<h2>{safe_label}</h2><p>Use the button below to continue.</p>'
        f'<p><a href="{safe_url}" style="display:inline-block;padding:12px 20px;border-radius:8px;'
        'background:#36217d;color:#fff;text-decoration:none;font-weight:700">'
        f'{safe_label}</a></p>'
        '<p>This link expires and can be used once. If you did not request this, you can ignore this email.</p>'
        f'<p style="font-size:12px;color:#64748b">If the button does not open, copy this complete link:<br>'
        f'<a href="{safe_url}">{safe_url}</a></p></div>'
    )
    send_account_email(user.email,label,f'{label}:\n{url}\n\nThis link expires and can be used once. If you did not request this, you can ignore this email.',html)

def notify(user,purpose,minutes):
    # Tokens are committed before SMTP, so the emailed link cannot refer to rolled-back state.
    raw=issue_account_token(user,purpose,minutes);db.session.commit()
    try: send_link(user,purpose,raw);return True
    except Exception:
        current_app.logger.warning('Account email delivery failed purpose=%s user_id=%s',purpose,user.id)
        return False

def limited(email):
    from routes.auth import consume_signup_rate_limit
    return consume_signup_rate_limit(email)

@bp.post('/auth/password-reset/request')
@bp.post('/auth/email-verification/request')
def request_link():
    data=request.get_json(silent=True) or {};email=str(data.get('email') or '').strip().lower()
    retry=limited(email)
    if retry:
        response=jsonify({'message':'Too many requests. Please try again later.'});response.headers['Retry-After']=str(retry);return response,429
    if not configured(): return jsonify({'message':'Account email is temporarily unavailable.'}),503
    user=User.query.filter_by(email=email,is_active=1).first()
    purpose='reset' if '/password-reset/' in request.path else 'verify'
    if user and (purpose=='reset' or not user.email_verified_at):
        if not notify(user,purpose,30 if purpose=='reset' else 1440):
            # Keep the response indistinguishable from an unknown account.
            current_app.logger.warning('Account link requires delivery retry')
    return jsonify({'message':GENERIC}),202

def consume(purpose):
    data=request.get_json(silent=True) or {};raw=data.get('token')
    if not isinstance(raw,str) or not 20<=len(raw)<=200: return None,None
    row=AccountToken.query.filter_by(token_hash=hashlib.sha256(raw.encode()).hexdigest(),purpose=purpose).with_for_update().first()
    if not row or row.consumed_at or row.expires_at<=datetime.utcnow(): return None,None
    user=User.query.filter_by(id=row.user_id,tenant_id=row.tenant_id).with_for_update().first()
    tenant=db.session.get(Tenant,row.tenant_id)
    if not user or row.email_hash!=hashlib.sha256(user.email.strip().lower().encode()).hexdigest() or not tenant or tenant.status!='active' or (purpose!='invite' and not user.is_active): return None,None
    return row,user

@bp.post('/auth/password-reset/complete')
@bp.post('/auth/email-verification/complete')
@bp.post('/auth/invitation/accept')
@validate_json(AccountTokenCompleteRequest)
def complete():
    purpose='reset' if '/password-reset/' in request.path else 'verify' if '/email-verification/' in request.path else 'invite'
    data=request.get_json(silent=True) or {}
    if purpose in ('reset','invite'):
        password=data.get('password','')
        if not isinstance(password,str) or password!=data.get('password_confirmation'): return jsonify({'message':'Passwords do not match.'}),400
        policy_error=password_policy_error(password)
        if policy_error: return jsonify({'message':policy_error,'code':'weak_password'}),400
    row,user=consume(purpose)
    if not row: db.session.rollback();return jsonify({'message':'This link is invalid, expired or already used.'}),400
    if purpose in ('reset','invite'):
        # Personal-information check needs the account behind the token; the
        # token stays unconsumed so the user can retry with a better password.
        policy_error=password_policy_error(password,email=user.email,login_id=user.login_id,name=user.name)
        if policy_error: db.session.rollback();return jsonify({'message':policy_error,'code':'weak_password'}),400
    tenant=db.session.get(Tenant,user.tenant_id)
    if purpose=='invite':
        from services.account_capacity_service import require_employee_slot
        from services.entitlement_service import EntitlementError
        try: require_employee_slot(user.tenant_id,exclude_user_id=user.id)
        except EntitlementError as exc: db.session.rollback();return exc.response()
    if purpose in ('reset','invite'):
        user.set_password(password)
        AuthSession.query.filter_by(user_id=user.id,revoked_at=None).update({'revoked_at':datetime.utcnow(),'revoke_reason':purpose},synchronize_session=False)
    if purpose in ('verify','invite'):
        user.email_verified_at=datetime.utcnow();user.email_verification_required=False
        from services.plan_service import apply_verified_company_exemption
        apply_verified_company_exemption(tenant,user.email,verified=True,is_admin=user.role=='admin' and user.signup_method!='invite')
    if purpose=='invite':
        role='staff' if user.role=='employee' else user.role
        if not Role.query.filter_by(tenant_id=user.tenant_id,key=role,is_active=1).first(): db.session.rollback();return jsonify({'message':'This invitation is no longer available.'}),400
        user.is_active=1
    row.consumed_at=datetime.utcnow();db.session.commit()
    return jsonify({'message':'Email verified. You can continue to your workspace.' if purpose=='verify' else 'Your account is ready. Sign in with your password.'})

@bp.post('/employees/invitations')
@permission_required('employees','create')
def invite():
    from routes.employees import custom_role_plan_error,valid_role_or_error,make_login_id
    actor=current_user();data=request.get_json(silent=True) or {};email=str(data.get('email') or '').strip().lower()
    from routes.auth import EMAIL_PATTERN, normalized_signup_phone
    phone=normalized_signup_phone(data.get("phone"))
    if not EMAIL_PATTERN.fullmatch(email) or not str(data.get('name') or '').strip() or not phone: return jsonify({'message':'Name, email and a registered phone number are required.'}),400
    retry=limited(email)
    if retry: return jsonify({'message':'Too many invitation requests.'}),429
    role,error=valid_role_or_error(data.get('role','staff'))
    if error: return error
    plan_error=custom_role_plan_error(role)
    if plan_error: return plan_error
    if actor.role!='admin' and role.key!='staff': return jsonify({'message':'Only administrators can invite elevated roles.'}),403
    from services.account_capacity_service import require_employee_slot,require_role_assignment
    from services.entitlement_service import EntitlementError
    try:
        require_role_assignment(current_tenant_id(),role.key)
        require_employee_slot(current_tenant_id())
    except EntitlementError as exc:
        db.session.rollback();return exc.response()
    if not configured(): return jsonify({'message':'Account email is temporarily unavailable.'}),503
    if User.query.filter_by(email=email).first(): return jsonify({'message':'An account already exists with this email.'}),409
    user=User(tenant_id=current_tenant_id(),name=str(data['name']).strip()[:150],email=email,phone=phone,role=role.key,branch=str(data.get('branch') or '')[:100],department=str(data.get('department') or '')[:100],login_id=make_login_id(data['name'],email),is_active=0,signup_method='invite',email_verification_required=True,otp_enabled=1)
    user.set_password(secrets.token_urlsafe(32));db.session.add(user)
    try: db.session.flush();ok=notify(user,'invite',2880)
    except IntegrityError: db.session.rollback();return jsonify({'message':'An account already exists with this email.'}),409
    return jsonify({'message':'Invitation sent.' if ok else 'Invitation saved, but email delivery failed. Resend the invitation.', 'user_id':user.id}),201 if ok else 503

@bp.post('/employees/<int:user_id>/invitation/resend')
@permission_required('employees','create')
def resend_invite(user_id):
    user=tenant_get_or_404(User,user_id)
    if user.signup_method!='invite' or user.is_active or user.email_verified_at: return jsonify({'message':'This account has no pending invitation.'}),409
    if current_user().role!='admin' and user.role!='staff': return jsonify({'message':'Administrator access required.'}),403
    if limited(user.email): return jsonify({'message':'Too many requests.'}),429
    if not configured(): return jsonify({'message':'Account email is temporarily unavailable.'}),503
    return jsonify({'message':'Invitation sent.'}),200 if notify(user,'invite',2880) else 503

@bp.delete('/employees/<int:user_id>/invitation')
@permission_required('employees','delete')
def cancel_invite(user_id):
    user=tenant_get_or_404(User,user_id)
    if user.signup_method!='invite' or user.is_active or user.email_verified_at:
        return jsonify({'message':'This account has no pending invitation.'}),409
    if current_user().role!='admin' and user.role!='staff':
        return jsonify({'message':'Administrator access required.'}),403
    now=datetime.utcnow()
    AccountToken.query.filter_by(tenant_id=user.tenant_id,user_id=user.id,purpose='invite',consumed_at=None).update(
        {'consumed_at':now},synchronize_session=False)
    # A never-accepted invitation owns no CRM history. Removing this placeholder
    # releases both the reserved seat and the globally unique email for a later
    # corrected invitation.
    db.session.delete(user);db.session.commit()
    return jsonify({'message':'Invitation cancelled. The employee slot is available.'})

@bp.get('/public/support')
def support():
    return jsonify({
        'email': current_app.config.get('CRM_SUPPORT_EMAIL')
        or current_app.config.get('CRM_ACCOUNT_SMTP_FROM_EMAIL')
        or current_app.config.get('CRM_ACCOUNT_SMTP_USER')
        or current_app.config.get('SMTP_FROM_EMAIL')
        or current_app.config.get('SMTP_USER')
        or 'support@digidaraaiagents.com',
        'policies_approved': bool(current_app.config.get('CRM_POLICIES_APPROVED')),
        'signup_open': bool(current_app.config.get('CRM_SELF_SERVICE_SIGNUP_ENABLED', True)),
    })
