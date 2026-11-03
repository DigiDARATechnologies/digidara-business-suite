"""Opt-in billing WhatsApp queue; platform sender is a read-only mounted secret."""
import hashlib,json,re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import httpx
import billing_notifications as b

DDL = ["""CREATE TABLE IF NOT EXISTS billing_whatsapp_preferences (
 tenant_id VARCHAR(64) PRIMARY KEY, phone VARCHAR(20) NULL, consent BOOLEAN NOT NULL DEFAULT FALSE,
 cancel_requested BOOLEAN NOT NULL DEFAULT FALSE, updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 consent_at DATETIME NULL, updated_by VARCHAR(64) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""", """CREATE TABLE IF NOT EXISTS billing_whatsapp_outbox (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id VARCHAR(64) NOT NULL,
 dedupe_key CHAR(64) NOT NULL UNIQUE, template_name VARCHAR(100) NOT NULL, params_json TEXT NOT NULL,
 recipient VARCHAR(20) NOT NULL, status VARCHAR(20) NOT NULL DEFAULT 'pending', attempts INT NOT NULL DEFAULT 0,
 next_attempt_at DATETIME NOT NULL, last_error VARCHAR(100) NULL, message_id VARCHAR(255) NULL,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, sent_at DATETIME NULL,
 INDEX billing_wa_due(status,next_attempt_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""]

CONTACT_DDL = """CREATE TABLE IF NOT EXISTS billing_whatsapp_checkout_contacts (
 tenant_id VARCHAR(64) PRIMARY KEY, phone VARCHAR(20) NOT NULL,
 payment_id VARCHAR(100) NOT NULL, payment_created_at BIGINT NOT NULL,
 updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""

def capture_checkout_contact(db,event,owner):
 pay=((event.get('payload') or {}).get('payment') or {}).get('entity') or {}
 phone=re.sub(r'[^0-9]','',str(pay.get('contact') or ''))
 if phone.startswith('00'):phone=phone[2:]
 if len(phone)==10 and pay.get('currency')=='INR':phone='91'+phone
 stamp=int(pay.get('created_at') or 0)
 if not re.fullmatch(r'[1-9][0-9]{7,14}',phone) or not stamp or not pay.get('id'):return
 c=db.cursor();c.execute("INSERT INTO billing_whatsapp_checkout_contacts (tenant_id,phone,payment_id,payment_created_at,updated_at) VALUES (%s,%s,%s,%s,UTC_TIMESTAMP()) ON DUPLICATE KEY UPDATE phone=IF(VALUES(payment_created_at)>=payment_created_at,VALUES(phone),phone),payment_id=IF(VALUES(payment_created_at)>=payment_created_at,VALUES(payment_id),payment_id),payment_created_at=GREATEST(payment_created_at,VALUES(payment_created_at)),updated_at=UTC_TIMESTAMP()",(str(owner['tenant_id']),phone,pay['id'],stamp));c.close()

def save_consent(db,tid,actor,consent):
 c=db.cursor();c.execute("INSERT INTO billing_whatsapp_preferences (tenant_id,consent,consent_at,updated_by,updated_at) VALUES (%s,%s,IF(%s,UTC_TIMESTAMP(),NULL),%s,UTC_TIMESTAMP()) ON DUPLICATE KEY UPDATE consent=VALUES(consent),consent_at=VALUES(consent_at),updated_by=VALUES(updated_by),updated_at=UTC_TIMESTAMP()",(str(tid),bool(consent),bool(consent),str(actor)));c.close();db.commit()
 return preferences(db,tid)

def preferences(db,tid):
 p=b.one(db,"SELECT consent,consent_at,updated_by FROM billing_whatsapp_preferences WHERE tenant_id=%s",(str(tid),)) or {'consent':True,'consent_at':None,'updated_by':None}
 contact=b.one(db,"SELECT phone FROM billing_whatsapp_checkout_contacts WHERE tenant_id=%s",(str(tid),))
 return {**p,'consent':bool(p['consent']) if p.get('updated_by') else True,'phone':contact['phone'] if contact else None}

def save_preferences(db,tid,actor,phone,consent):
 digits=re.sub(r'[ +()-]','',str(phone or ''))
 if digits and not re.fullmatch(r'[1-9][0-9]{7,14}',digits): raise ValueError('Enter a phone number with country code, e.g. +919994146080')
 if consent and not digits: raise ValueError('A WhatsApp number is required to enable billing alerts')
 c=db.cursor();c.execute("INSERT INTO billing_whatsapp_preferences (tenant_id,phone,consent,consent_at,updated_by,updated_at) VALUES (%s,%s,%s,IF(%s,UTC_TIMESTAMP(),NULL),%s,UTC_TIMESTAMP()) ON DUPLICATE KEY UPDATE phone=VALUES(phone),consent=VALUES(consent),consent_at=VALUES(consent_at),updated_by=VALUES(updated_by),updated_at=UTC_TIMESTAMP()",(str(tid),digits or None,bool(consent),bool(consent),str(actor)));c.close();db.commit()
 return preferences(db,tid)

def mark_cancel(db,tid,cancelled):
 c=db.cursor();c.execute("INSERT INTO billing_whatsapp_preferences (tenant_id,cancel_requested) VALUES (%s,%s) ON DUPLICATE KEY UPDATE cancel_requested=VALUES(cancel_requested)",(str(tid),bool(cancelled)));c.close();db.commit()

def queue(db,owner,key,template,params):
 p=preferences(db,owner['tenant_id'])
 if not p.get('consent') or not p.get('phone'): return 0
 c=db.cursor();c.execute("INSERT IGNORE INTO billing_whatsapp_outbox (tenant_id,dedupe_key,template_name,params_json,recipient,next_attempt_at) VALUES (%s,%s,%s,%s,%s,UTC_TIMESTAMP())",(str(owner['tenant_id']),key,template,json.dumps([str(x)[:500] for x in params]),p['phone']));count=c.rowcount;c.close();return count

def enqueue_event(db,event,owner,key):
 kind=event.get('event')
 if kind in ('subscription.resumed','subscription.activated'):
  c=db.cursor();c.execute("UPDATE billing_whatsapp_preferences SET cancel_requested=0 WHERE tenant_id=%s",(str(owner['tenant_id']),));c.close()
 pay=((event.get('payload') or {}).get('payment') or {}).get('entity') or {}
 if kind not in ('payment.captured','order.paid','subscription.charged','payment.failed'):return 0
 if pay.get('amount') is None or not pay.get('id'):return 0
 amount=f"{pay.get('currency','INR')} {int(pay['amount'])/100:,.2f}"
 if kind=='payment.failed':template='bizdara_payment_failed';params=[owner['name'],amount,b.PRODUCT,pay['id']]
 else:template='bizdara_payment_success';params=[owner['name'],amount,owner['plan'],b.PRODUCT,pay['id']]
 return queue(db,owner,key,template,params)

def expiry_reminders(today=None):
 # Run daily, and deduplicate each workspace/expiry/threshold independently.
 today=today or datetime.now(ZoneInfo('Asia/Kolkata')).date()
 db=b.connect()
 try:
  c=db.cursor();c.execute(EXPIRY_QUERY);rows=c.fetchall()
  if rows and not isinstance(rows[0],dict): rows=[dict(zip([x[0] for x in c.description],r)) for r in rows]
  c.close()
  for row in rows:
   end=row['current_period_end']
   if isinstance(end,str):end=datetime.fromisoformat(end)
   # Both products persist billing period timestamps as UTC without tzinfo.
   local_end=end.replace(tzinfo=timezone.utc).astimezone(ZoneInfo('Asia/Kolkata')) if end.tzinfo is None else end.astimezone(ZoneInfo('Asia/Kolkata'))
   days=(local_end.date()-today).days
   if days not in (3,1):continue
   key=hashlib.sha256(f"expiry:{row['tenant_id']}:{end.isoformat()}:{days}".encode()).hexdigest()
   queue(db,row,key,'bizdara_plan_expiring',[row['name'],b.PRODUCT,local_end.strftime('%d %b %Y')])
  db.commit()
 finally:db.close()

def expiry_still_due(db,row):
 current=b.one(db,EXPIRY_QUERY+" AND t.id=%s",(row['tenant_id'],))
 if not current:return False
 end=current['current_period_end']
 if isinstance(end,str):end=datetime.fromisoformat(end)
 if end.tzinfo is None:end=end.replace(tzinfo=timezone.utc)
 return end.astimezone(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y')==json.loads(row['params_json'])[-1]

def deliver(row,config):
 t=config['templates'].get(row['template_name'])
 if not t:raise ValueError('Unconfigured template')
 params=json.loads(row['params_json'])
 if len(params)!=t['parameters']:raise ValueError('Template parameter mismatch')
 payload={'messaging_product':'whatsapp','to':row['recipient'],'type':'template','template':{'name':row['template_name'],'language':{'code':t['language']},'components':[{'type':'body','parameters':[{'type':'text','text':p} for p in params]}]}}
 r=httpx.post(config['api_url']+'/'+config['phone_number_id']+'/messages',headers={'Authorization':'Bearer '+config['access_token']},json=payload,timeout=20)
 if not r.is_success:raise RuntimeError('MetaHTTP'+str(r.status_code))
 return r.json()['messages'][0]['id']

def drain(limit=25):
 with open('/run/secrets/bizdara-billing-whatsapp.json') as f:config=json.load(f)
 db=b.connect()
 try:
  if not b.one(db,"SELECT GET_LOCK('bizdara_billing_whatsapp',0) AS acquired")['acquired']:return
  for _ in range(limit):
   row=b.one(db,"SELECT * FROM billing_whatsapp_outbox WHERE status='pending' AND attempts<8 AND next_attempt_at<=UTC_TIMESTAMP() ORDER BY id LIMIT 1")
   if not row:break
   p=preferences(db,row['tenant_id'])
   # Re-check consent and recipient when sending, including queued messages.
   if not p.get('consent') or p.get('phone')!=row['recipient']:
    c=db.cursor();c.execute("UPDATE billing_whatsapp_outbox SET status='cancelled',last_error='ConsentOrRecipientChanged' WHERE id=%s",(row['id'],));c.close();db.commit();continue
   if row['template_name']=='bizdara_plan_expiring' and not expiry_still_due(db,row):
    c=db.cursor();c.execute("UPDATE billing_whatsapp_outbox SET status='cancelled',last_error='PlanOrRenewalChanged' WHERE id=%s",(row['id'],));c.close();db.commit();continue
   try:mid=deliver(row,config)
   except Exception as exc:
    c=db.cursor();c.execute("UPDATE billing_whatsapp_outbox SET attempts=attempts+1,last_error=%s,next_attempt_at=DATE_ADD(UTC_TIMESTAMP(),INTERVAL 30 MINUTE) WHERE id=%s",(type(exc).__name__[:100],row['id']));c.close()
   else:
    c=db.cursor();c.execute("UPDATE billing_whatsapp_outbox SET status='accepted',message_id=%s,sent_at=UTC_TIMESTAMP(),attempts=attempts+1,last_error=NULL WHERE id=%s",(mid,row['id']));c.close()
   db.commit()
 finally:
  try:b.one(db,"SELECT RELEASE_LOCK('bizdara_billing_whatsapp') AS released")
  finally:db.close()

EXPIRY_QUERY = "SELECT t.id AS tenant_id,t.name,t.current_period_end FROM tenants t LEFT JOIN billing_whatsapp_preferences p ON p.tenant_id=t.id WHERE (p.updated_by IS NULL OR p.consent=1) AND t.current_period_end>UTC_TIMESTAMP() AND t.current_period_end<DATE_ADD(UTC_TIMESTAMP(),INTERVAL 5 DAY) AND (p.cancel_requested=1 OR t.subscription_status IN ('cancelled','completed','expired'))"


def record_cancellation(tid,cancelled):
 db=b.connect()
 try: mark_cancel(db,tid,cancelled)
 finally: db.close()
