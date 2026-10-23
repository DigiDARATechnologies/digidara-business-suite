#!/usr/bin/env python3
"""Root-owned landing-only deployment helper. Never restarts application services."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote

BASE = Path('/www/wwwroot/digidaraaibusiness.com')
WORKSPACE = Path('/home/gh-runner/actions-runner/_work/digidara-business-suite/digidara-business-suite/dist')
ROUTES = ('', 'about', 'contact', 'solutions', 'story', 'ai-people-management',
          'ai-finance', 'help', 'privacy', 'terms', 'crm', 'voiceai', 'automation', 'people', 'finance')

def validate(source, sha):
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Expected full commit SHA')
    if source.resolve() != WORKSPACE or source.is_symlink():
        raise ValueError('Unexpected artifact directory')
    for item in source.rglob('*'):
        if item.is_symlink() or not (item.is_file() or item.is_dir()):
            raise ValueError('Artifact contains links or special files')
    if (source / 'VERSION').read_text().strip() != sha:
        raise ValueError('Artifact VERSION does not match commit')
    for route in ROUTES:
        content = (source / route / 'index.html').read_text(encoding='utf-8')
        assets = re.findall(r'(?:src|href)=["\'](/[^"\'#?]+)', content)
        if not any('/assets/' in url for url in assets):
            raise ValueError('Missing assets in ' + route)
        for url in assets:
            asset = (source / url.lstrip('/')).resolve()
            if not asset.is_relative_to(source.resolve()) or not asset.is_file():
                raise ValueError('Missing or unsafe asset ' + url)

def activate(target):
    temporary = BASE / 'current-next'
    if temporary.exists() or temporary.is_symlink():
        raise ValueError('Unexpected pending activation; inspect manually')
    temporary.symlink_to(target)
    os.replace(temporary, BASE / 'current')

def fetch(host, path):
    return subprocess.check_output(['curl', '--fail', '--silent', '--show-error',
        '--location', '--connect-timeout', '5', '--max-time', '20', '--retry', '2',
        '--resolve', f'{host}:443:127.0.0.1', f'https://{host}/{quote(path, safe="/?=&%")}'])

def smoke(release, sha):
    for host in ('digidaraaibusiness.com', 'www.digidaraaibusiness.com'):
        if fetch(host, f'VERSION?release={sha}').decode().strip() != sha:
            raise ValueError('Live VERSION mismatch')
        for route in ROUTES:
            if route == 'automation':
                headers = subprocess.check_output(['curl', '--fail', '--silent', '--show-error', '--head',
                    '--connect-timeout', '5', '--max-time', '20', '--resolve', f'{host}:443:127.0.0.1',
                    f'https://{host}/automation']).decode().lower()
                if 'location: https://automation.digidaraaibusiness.com' not in headers:
                    raise ValueError('Existing Automation redirect changed')
                continue
            expected = (release / route / 'index.html').read_bytes()
            actual = fetch(host, (route + '/' if route else '') + f'?release={sha}')
            if actual != expected:
                raise ValueError('Unexpected HTML at ' + host + '/' + route)
            for asset in re.findall(rb'(?:src|href)=["\'](/[^"\'#?]+)', expected):
                path = asset.decode().lstrip('/')
                if hashlib.sha256(fetch(host, path)).digest() != hashlib.sha256((release / path).read_bytes()).digest():
                    raise ValueError('Asset mismatch: ' + path)

def deploy(source, sha):
    validate(source, sha)
    previous = (BASE / 'current').resolve(strict=True)
    if not previous.is_relative_to(BASE / 'releases'):
        raise ValueError('Unexpected current release')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    release = BASE / 'releases' / (stamp + '-' + sha[:12])
    backups = BASE / 'backups'
    backups.mkdir(exist_ok=True)
    record = backups / (stamp + '-' + sha[:12] + '.json')
    record.write_text(json.dumps({'previous_release': str(previous), 'requested_commit': sha}, indent=2)+'\n')
    if (BASE / 'deployment.json').exists():
        shutil.copy2(BASE / 'deployment.json', backups / (record.stem + '-deployment.json'))
    # Preserve existing hashed assets so browsers open before activation still work.
    shutil.copytree(previous, release)
    shutil.copytree(source, release, dirs_exist_ok=True)
    for item in [release, *release.rglob('*')]:
        os.chmod(item, 0o755 if item.is_dir() else 0o644)
    activate(release)
    try:
        smoke(release, sha)
    except Exception:
        activate(previous)
        print('Health check failed; restored previous release:', previous, file=sys.stderr)
        raise
    metadata = {'commit': sha, 'release': str(release), 'previous_release': str(previous), 'deployed_at_utc': stamp}
    with tempfile.NamedTemporaryFile(mode='w', dir=BASE, delete=False) as output:
        json.dump(metadata, output, indent=2)
        output.write('\n')
        metadata_path = output.name
    os.chmod(metadata_path, 0o644)
    os.replace(metadata_path, BASE / 'deployment.json')
    print('Deployed', sha, 'to', release)

if __name__ == '__main__':
    import fcntl
    sha, source = sys.argv[1:]
    with open('/run/lock/business-landing-deploy.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        deploy(Path(source), sha)
