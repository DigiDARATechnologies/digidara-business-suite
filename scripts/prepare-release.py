"""Prepare Nginx-compatible static routes; no server configuration changes."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys

ROUTES = ('about', 'contact', 'solutions', 'story', 'pricing', 'ai-people-management',
          'ai-finance', 'help', 'privacy', 'terms')
PRODUCTS = ('crm', 'voiceai', 'ivr', 'automation', 'people', 'finance')

def validate(root):
    root = Path(root).resolve()
    for route in ('', *ROUTES, *PRODUCTS):
        html = root / route / 'index.html'
        content = html.read_text(encoding='utf-8')
        assets = re.findall(r'(?:src|href)=["\'](/[^"\'#?]+)', content)
        if not any('/assets/' in url for url in assets):
            raise ValueError(f'No built assets in {html}')
        for url in assets:
            target = (root / url.lstrip('/')).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise ValueError(f'Missing or unsafe asset: {url}')

def prepare(root, sha):
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Expected full commit SHA')
    root = Path(root)
    for route in ROUTES:
        (root / route).mkdir(exist_ok=True)
        shutil.copy2(root / 'index.html', root / route / 'index.html')
    for route in ('', *ROUTES, *PRODUCTS):
        page = root / route / 'index.html'
        html = page.read_text(encoding='utf-8')
        canonical = '<link rel="canonical" href="https://bizdara.com' + ('/' + route if route else '/') + '"/>'
        html = re.sub(r'<link\b[^>]*rel=["\']canonical["\'][^>]*>', '', html, flags=re.I)
        html = html.replace('</head>', canonical + '</head>') if '</head>' in html else canonical + html
        page.write_text(html, encoding='utf-8')
    spec = importlib.util.spec_from_file_location('seo', Path(__file__).with_name('seo.py'))
    seo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seo)
    seo.apply(root)  # per-page meta, JSON-LD, sitemap.xml, robots.txt, llms.txt
    validate(root)
    (root / 'VERSION').write_text(sha + '\n', encoding='utf-8')
    (root / 'release.json').write_text(json.dumps({'commit': sha, 'routes': ['', *ROUTES, *PRODUCTS]}, indent=2) + '\n', encoding='utf-8')

if __name__ == '__main__':
    prepare('dist', sys.argv[1])
