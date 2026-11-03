"""Durable transactional billing email. Called only after signature verification.
WhatsApp opt-in dispatch uses a separate platform-owned sender.
"""
import hashlib
import logging
from datetime import datetime, timezone
log = logging.getLogger("billing.notifications")
PRODUCT = 'Automation'
URL = 'https://automation.bizdara.com/dashboard?tab=billing'
DDL = """CREATE TABLE IF NOT EXISTS billing_email_outbox (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id VARCHAR(64) NOT NULL,
 dedupe_key CHAR(64) NOT NULL UNIQUE, recipient VARCHAR(255) NOT NULL,
 subject VARCHAR(255) NOT NULL, body TEXT NOT NULL,
 status VARCHAR(20) NOT NULL DEFAULT 'pending', attempts INT NOT NULL DEFAULT 0,
 next_attempt_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 last_error VARCHAR(100), created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 sent_at DATETIME NULL, INDEX billing_email_due(status,next_attempt_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""
EVENTS = {
 'subscription.authenticated': ('Auto-renewal authorised', 'Your recurring payment authorisation is complete. Plan access is activated only after a successful payment.'),
 'subscription.activated': ('Auto-renewal active', 'Your monthly subscription is active. Future charges follow the authorised billing schedule.'),
 'subscription.charged': ('Payment successful', 'Your subscription payment was received.'),
 'payment.captured': ('Payment successful', 'Your payment was received.'),
 'order.paid': ('Payment successful', 'Your payment was received.'),
 'payment.failed': ('Payment failed', 'This payment attempt failed. Please check billing before retrying; another attempt may already have succeeded.'),
 'subscription.pending': ('Renewal payment pending', 'Your renewal needs attention. Please check your payment method and billing status.'),
 'subscription.halted': ('Auto-renewal halted', 'Recurring collection has halted after payment trouble. Please check billing to restore your subscription.'),
 'subscription.paused': ('Auto-renewal paused', 'Recurring billing is paused. Please check billing for your remaining paid access.'),
 'subscription.resumed': ('Auto-renewal resumed', 'Recurring billing has resumed. Please check billing for your next charge.'),
 'subscription.cancelled': ('Auto-renewal cancelled', 'This recurring subscription was cancelled. Any already-paid access follows your plan expiry.'),
 'subscription.completed': ('Subscription completed', 'This subscription has reached the end of its billing schedule. Please check billing to renew.'),
 'subscription.updated': ('Subscription updated', 'Your subscription settings changed. Please review billing for the current plan and charge schedule.'),
}

def one(db, sql, args=()):
 c=db.cursor(); c.execute(sql,args); row=c.fetchone()
 if row is not None and not isinstance(row,dict): row=dict(zip([x[0] for x in c.description],row))
 c.close(); return row

def compose(event, workspace, plan):
 kind=event.get('event'); pair=EVENTS.get(kind)
 if not pair: return None
 p=event.get('payload') or {}; payment=(p.get('payment') or {}).get('entity') or {}; sub=(p.get('subscription') or {}).get('entity') or {}
 # Never describe an authorisation payment as a paid subscription cycle.
 if kind in ('payment.captured','order.paid') and (payment.get('invoice_id') or payment.get('subscription_id')): return None
 if kind in ('payment.captured','order.paid','subscription.charged') and payment.get('status') != 'captured': return None
 title,detail=pair
 reference=payment.get('id') or sub.get('id')
 if not reference: return None
 # One receipt per payment even if order.paid/payment.captured both arrive.
 semantic='paid' if title=='Payment successful' else kind
 key=hashlib.sha256((semantic+':'+reference+(':'+str(event.get('created_at') or sub.get('current_end')) if kind in ('subscription.updated','subscription.resumed','subscription.paused','subscription.pending') else '')).encode()).hexdigest()
 lines=[f'Hello {workspace},', '', detail, f'Product: BizDARA {PRODUCT}', f'Plan / item: {plan}', f'Reference: {reference}']
 if payment.get('amount') is not None: lines.append(f"Amount: {payment.get('currency','INR')} {int(payment['amount'])/100:,.2f}")
 if sub.get('current_end'):
  when=datetime.fromtimestamp(int(sub['current_end']),timezone.utc).strftime('%d %b %Y %H:%M UTC')
  lines.append(('Next scheduled charge: ' if kind in ('subscription.activated','subscription.charged','subscription.resumed') else 'Current billing period ends: ')+when)
 lines.extend(['',f'Manage billing: {URL}', '', 'BizDARA billing'])
 return key, f'BizDARA {PRODUCT}: {title}', '\n'.join(lines)

def enqueue(db,event):
 if event.get('event') not in EVENTS: return 0
 owner=resolve(db,event)
 if not owner: return 0
 from billing_whatsapp import capture_checkout_contact
 capture_checkout_contact(db,event,owner)
 message=compose(event,owner['name'],owner['plan'])
 if not message:
  db.commit(); return 0
 key,subject,body=message
 c=db.cursor(); c.execute("INSERT IGNORE INTO billing_email_outbox (tenant_id,dedupe_key,recipient,subject,body,next_attempt_at) VALUES (%s,%s,%s,%s,%s,UTC_TIMESTAMP())", (str(owner['tenant_id']),key,owner['email'],subject,body)); count=c.rowcount; c.close()
 from billing_whatsapp import enqueue_event
 enqueue_event(db,event,owner,key)
 db.commit(); return count

def safe_enqueue(event):
 if event.get('event') not in EVENTS: return 0
 db=connect()
 try: return enqueue(db,event)
 except Exception:
  db.rollback(); log.exception('Billing email queue failed; provider should retry notification enqueue')
  raise RuntimeError('Billing notification queue unavailable') from None
 finally: db.close()

def drain(limit=25):
 # Worker is serialised by MySQL advisory lock, including overlapping cron runs.
 db=connect()
 try:
  if not one(db,"SELECT GET_LOCK('bizdara_billing_email',0) AS acquired")['acquired']: return
  for _ in range(limit):
   row=one(db,"SELECT * FROM billing_email_outbox WHERE status='pending' AND attempts<8 AND next_attempt_at<=UTC_TIMESTAMP() ORDER BY id LIMIT 1")
   if not row: break
   try:
    deliver(row['recipient'],row['subject'],row['body'])
   except Exception as exc:
    # Never persist credentials, provider response bodies, or personal data in errors.
    c=db.cursor(); c.execute("UPDATE billing_email_outbox SET attempts=attempts+1,last_error=%s,next_attempt_at=DATE_ADD(UTC_TIMESTAMP(),INTERVAL 30 MINUTE) WHERE id=%s",(type(exc).__name__[:100],row['id'])); c.close()
   else:
    c=db.cursor(); c.execute("UPDATE billing_email_outbox SET status='sent',sent_at=UTC_TIMESTAMP(),attempts=attempts+1,last_error=NULL WHERE id=%s",(row['id'],)); c.close()
   db.commit()
 finally:
  try: one(db,"SELECT RELEASE_LOCK('bizdara_billing_email') AS released")
  finally: db.close()

def connect():
 from database import engine
 return engine.raw_connection()
def deliver(to,subject,body):
 from email_client import send_email
 send_email(to=to,subject=subject,body=body)
def resolve(db,event):
 p=event.get('payload') or {}; sub=(p.get('subscription') or {}).get('entity') or {}; pay=(p.get('payment') or {}).get('entity') or {}; order=(p.get('order') or {}).get('entity') or {}
 if not sub.get('id') and pay.get('subscription_id'): sub={'id':pay['subscription_id']}
 if sub.get('id'):
  owner=one(db,"SELECT id AS tenant_id,name,email,plan FROM tenants WHERE razorpay_subscription_id=%s",(sub['id'],))
  if event.get('event')=='subscription.charged' and not one(db,"SELECT id FROM billing_transactions WHERE razorpay_payment_id=%s AND status='paid'",(pay.get('id'),)): return None
  if owner and (sub.get('notes') or {}).get('plan_code'):
   owner['plan']=(sub.get('notes') or {})['plan_code']
  return owner
 oid=pay.get('order_id') or order.get('id')
 if not oid: return None
 if event.get('event') in ('payment.captured','order.paid') and not one(db,"SELECT id FROM billing_transactions WHERE razorpay_order_id=%s AND status='paid'",(oid,)): return None
 return one(db,"SELECT t.id AS tenant_id,t.name,t.email,b.pack_id AS plan FROM billing_transactions b JOIN tenants t ON t.id=b.tenant_id WHERE b.razorpay_order_id=%s",(oid,))
