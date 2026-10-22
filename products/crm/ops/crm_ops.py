#!/usr/bin/env python3
"""CRM backup, isolated restore/rollback drill, and monitored health checks.
No production restore is performed by this tool.
"""
import argparse,datetime,gzip,hashlib,json,os,secrets,shutil,smtplib,ssl,subprocess,tarfile,time,urllib.request
from email.message import EmailMessage
from pathlib import Path
ROOT=Path('/opt/crm-test');BACKUPS=ROOT/'ops-backups';STATE=ROOT/'ops-state'
def run(args,input=None,binary=False,timeout=180):
 p=subprocess.run(args,input=input,capture_output=True,text=not binary,timeout=timeout)
 if p.returncode: raise RuntimeError('Operation failed: '+str(args[:3]))
 return p.stdout

def env():
 data=json.loads(run(['docker','inspect','crm-test-backend']))[0]
 values=dict(value.split('=',1) for value in data['Config']['Env'] if '=' in value)
 for key in ['SMTP_HOST','SMTP_PORT','SMTP_USER','SMTP_PASS','SMTP_FROM_EMAIL']:
  values[key]=values.get('CRM_ACCOUNT_'+key) or values.get(key,'')
 return values

def mysql(sql,container='crm-test-mysql',password=None):
 if password is None:
  return run(['docker','exec','-i',container,'sh','-c','exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --batch --skip-column-names digidara_crm12'],input=sql)
 return run(['docker','exec','-i',container,'sh','-c','exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --batch --skip-column-names digidara_crm12'],input=sql)

def alert(message,dry=False):
 settings=env();recipient=settings.get('CRM_ALERT_EMAIL') or settings.get('SMTP_USER')
 if dry: print(json.dumps({'alert':'dry-run','recipient_configured':bool(recipient)}));return
 if not recipient or not settings.get('SMTP_PASS'): raise RuntimeError('Alert email is not configured.')
 STATE.mkdir(mode=0o700,exist_ok=True);file=STATE/'last-alert.json'
 if file.exists() and time.time()-json.loads(file.read_text())['timestamp']<3600:return
 msg=EmailMessage();msg['From']=settings.get('SMTP_FROM_EMAIL') or settings['SMTP_USER'];msg['To']=recipient;msg['Subject']='DigiDARA AI Powered CRM operations alert';msg.set_content(message)
 port=int(settings.get('SMTP_PORT','587'));context=ssl.create_default_context()
 server=smtplib.SMTP_SSL(settings['SMTP_HOST'],port,timeout=20,context=context) if port==465 else smtplib.SMTP(settings['SMTP_HOST'],port,timeout=20)
 with server:
  if port!=465:server.starttls(context=context)
  server.login(settings['SMTP_USER'],settings['SMTP_PASS']);server.send_message(msg)
 file.write_text(json.dumps({'timestamp':time.time()}));os.chmod(file,0o600)

def health(url,dry):
 failures=[]
 try:
  with urllib.request.urlopen(url,timeout=10) as response:
   if response.status!=200 or not json.load(response).get('ok'):failures.append('Public API health failed.')
 except Exception:failures.append('Public API is unreachable.')
 for name in ['crm-test-backend','crm-test-frontend','crm-test-followup-worker','crm-test-campaign-worker','crm-test-mysql']:
  try:
   item=json.loads(run(['docker','inspect',name]))[0]
   if not item['State']['Running'] or item['State'].get('Health',{}).get('Status')=='unhealthy':failures.append(name+' is not healthy.')
  except Exception:failures.append(name+' is missing.')
 try:
  probe="from flask import Flask;from config import Config;from extensions import db;from sqlalchemy import text;app=Flask('db-probe');app.config.from_object(Config);db.init_app(app);ctx=app.app_context();ctx.push();print(db.session.execute(text('SELECT 1')).scalar())"
  if run(['docker','exec','-w','/app','crm-test-backend','python','-c',probe],timeout=15).strip()!='1':failures.append('Backend database connectivity failed.')
 except Exception:failures.append('Backend database connectivity failed.')
 if shutil.disk_usage(ROOT).free<2*1024**3:failures.append('Less than 2 GB disk space remains.')
 completed=list(BACKUPS.glob('*/manifest.json')) if BACKUPS.exists() else []
 if not completed or time.time()-max(p.stat().st_mtime for p in completed)>26*3600:failures.append('Latest completed backup is missing or older than 26 hours.')
 if failures:alert('\n'.join(failures),dry)
 print(json.dumps({'healthy':not failures,'failures':failures}));return not failures

def backup():
 BACKUPS.mkdir(mode=0o700,exist_ok=True)
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S');folder=BACKUPS/(stamp+'.partial');folder.mkdir(mode=0o700)
 raw=run(['docker','exec','crm-test-mysql','sh','-c','exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines --triggers --hex-blob digidara_crm12'],binary=True)
 with gzip.open(folder/'database.sql.gz','wb') as out:out.write(raw)
 docs=run(['docker','exec','crm-test-backend','tar','czf','-','-C','/app/customer_documents','.'],binary=True);(folder/'documents.tar.gz').write_bytes(docs)
 tables=mysql('SHOW TABLES;').splitlines()
 if not all(name.replace('_','').isalnum() for name in tables):raise RuntimeError('Unexpected table name.')
 counts={name:int(mysql('SELECT COUNT(*) FROM `'+name+'`;').strip()) for name in tables}
 keys=mysql('SELECT storage_key FROM customer_documents WHERE storage_key IS NOT NULL AND storage_key<>\'\';').splitlines()
 with tarfile.open(folder/'documents.tar.gz') as tar:
  members={member.name.lstrip('./') for member in tar.getmembers() if member.isfile()}
  if not set(keys)<=members:raise RuntimeError('Document snapshot is missing referenced files.')
  document_hashes={member.name.lstrip('./'):hashlib.sha256(tar.extractfile(member).read()).hexdigest() for member in tar.getmembers() if member.isfile()}
 manifest={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'table_counts':counts,'document_keys':keys,'document_hashes':document_hashes,'files':{name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in ['database.sql.gz','documents.tar.gz']}}
 for name in manifest['files']:os.chmod(folder/name,0o600)
 (folder/'manifest.json').write_text(json.dumps(manifest,indent=2));os.chmod(folder/'manifest.json',0o600)
 final=BACKUPS/stamp;folder.rename(final);print(json.dumps({'backup':str(final),'tables':len(tables),'documents':len(keys)}));return final

def drill(folder,image,migration=None):
 folder=folder.resolve()
 if BACKUPS.resolve() not in folder.parents:raise RuntimeError('Restore drills only accept managed CRM backups.')
 manifest=json.loads((folder/'manifest.json').read_text())
 for name,digest in manifest['files'].items():
  if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Backup checksum mismatch.')
 name='crm-drill-'+secrets.token_hex(4);network=name+'-net';db_name=name+'-mysql';backend=name+'-backend';password=secrets.token_urlsafe(24);result={}
 run(['docker','network','create','--internal',network])
 try:
  run(['docker','run','-d','--name',db_name,'--network',network,'--network-alias','mysql','--memory','768m','--cpus','1','--tmpfs','/var/lib/mysql:rw,size=384m','-e','MYSQL_ROOT_PASSWORD='+password,'-e','MYSQL_DATABASE=digidara_crm12','mysql:8'])
  ready=False
  for i in range(50):
   try:mysql('SELECT 1;',db_name,password);ready=True;break
   except Exception:time.sleep(2)
  if not ready:raise RuntimeError('Restore database did not start.')
  mysql(gzip.open(folder/'database.sql.gz','rt').read(),db_name,password)
  if migration: mysql(Path(migration).read_text(encoding='utf-8-sig'),db_name,password)
  restored={table:int(mysql('SELECT COUNT(*) FROM `'+table+'`;',db_name,password).strip()) for table in manifest['table_counts']}
  if restored!=manifest['table_counts']:raise RuntimeError('Restored table counts differ from snapshot manifest.')
  docs=ROOT/'ops-state'/name;docs.mkdir(mode=0o700,parents=True)
  with tarfile.open(folder/'documents.tar.gz') as tar:tar.extractall(docs,filter='data')
  if not all((docs/key).is_file() for key in manifest['document_keys']):raise RuntimeError('Restored customer documents are missing.')
  if not all(hashlib.sha256((docs/key).read_bytes()).hexdigest()==digest for key,digest in manifest.get('document_hashes',{}).items()):raise RuntimeError('Restored document hashes differ.')
  os.chown(docs,10001,10001);os.chmod(docs,0o700)
  for restored_file in docs.rglob('*'):
   os.chown(restored_file,10001,10001);os.chmod(restored_file,0o700 if restored_file.is_dir() else 0o600)
  run(['docker','run','-d','--name',backend,'--network',network,'--memory','512m','--cpus','1','-v',str(docs)+':/app/customer_documents:ro','-e','DB_HOST=mysql','-e','DB_USER=root','-e','DB_PASSWORD='+password,'-e','DB_NAME=digidara_crm12','-e','SECRET_KEY='+secrets.token_urlsafe(32),'-e','JWT_SECRET_KEY='+secrets.token_urlsafe(32),image])
  healthy=False
  for i in range(25):
   try:
    out=run(['docker','exec',backend,'python','-c',"import urllib.request,json; print(json.load(urllib.request.urlopen('http://127.0.0.1:5002/api/health',timeout=2))['ok'])"])
    if out.strip()=='True':healthy=True;break
   except Exception:time.sleep(2)
  if not healthy:raise RuntimeError('Restored backend image did not pass health.')
  expected=manifest.get('document_hashes',{})
  probe="from flask import Flask;from services.customer_document_storage import read_document;import hashlib;app=Flask('doc-probe');app.config['CUSTOMER_DOCUMENT_DIR']='/app/customer_documents';ctx=app.app_context();ctx.push();expected="+repr(expected)+";print(all(hashlib.sha256(read_document(key)).hexdigest()==digest for key,digest in expected.items()))"
  if run(['docker','exec',backend,'python','-c',probe]).strip()!='True':raise RuntimeError('Backend cannot read restored document bytes.')
  result={'database_restored':True,'backend_document_read_verified':True,'table_counts_match':True,'documents_restored':len(manifest['document_keys']),'backend_image_health':True,'image':image,'network_external_access':False}
  (folder/('drill-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S')+'.json')).write_text(json.dumps(result,indent=2));print(json.dumps(result))
 finally:
  for container in [backend,db_name]:subprocess.run(['docker','rm','-f',container],capture_output=True)
  subprocess.run(['docker','network','rm',network],capture_output=True)
  path=ROOT/'ops-state'/name
  if path.exists() and path.resolve().parent==(ROOT/'ops-state').resolve():shutil.rmtree(path)
 return result

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['health','backup','drill']);parser.add_argument('--url',default='https://crm.digidaraaibusiness.com/api/health');parser.add_argument('--dry-run-alert',action='store_true');parser.add_argument('--backup');parser.add_argument('--image',default='crm-test-backend');parser.add_argument('--migration');args=parser.parse_args()
 try:
  if args.mode=='health':success=health(args.url,args.dry_run_alert)
  elif args.mode=='backup':backup();success=True
  else:drill(Path(args.backup),args.image,args.migration);success=True
 except Exception as error:
  message='CRM '+args.mode+' failed: '+str(error);print(message)
  if args.mode!='health':alert(message,args.dry_run_alert)
  success=False
 raise SystemExit(0 if success else 1)
