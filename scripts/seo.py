"""SEO / AEO / GEO post-build step.

Run by prepare-release.py after `npm run build`. For every public route it writes a
static HTML file with its own <title>, description, canonical, Open Graph / Twitter tags,
JSON-LD (Organization, SoftwareApplication, FAQPage, BreadcrumbList) and a crawler-readable
copy of the page text inside #root (React replaces it on load). It also writes
sitemap.xml, robots.txt, llms.txt and llms-full.txt.

Copy lives in scripts/seo-data.json; FAQs and use-case text are read from the sites' sources.
"""
import datetime
import html
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = json.loads((Path(__file__).with_name('seo-data.json')).read_text(encoding='utf-8'))
ORIGIN = DATA['origin']

FAQ_SOURCES = {'crm': 'crm-introduction/src/content.js', 'voiceai': 'voiceai-introduction/src/content.ts',
               'ivr': 'ivr-introduction/src/content.ts'}
USECASE_SOURCES = {'crm': 'crm-introduction/src/site.jsx', 'voiceai': 'voiceai-introduction/src/site.tsx'}
STRING = r'"((?:[^"\\]|\\.)*)"'


def unescape(s):
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\n', ' ')


def read_faqs(key):
    path = REPO / FAQ_SOURCES[key]
    if not path.is_file():
        return []
    text = path.read_text(encoding='utf-8')
    block = text.split('export const FAQS', 1)[-1].split('export const', 1)[0]
    return [[unescape(q), unescape(a)] for q, a in re.findall(r'q:\s*' + STRING + r',\s*a:\s*' + STRING, block)]


def read_usecases(key):
    path = REPO / USECASE_SOURCES[key]
    if not path.is_file():
        return {}
    text = path.read_text(encoding='utf-8')
    pattern = (r'id:\s*"([a-z-]+)",\s*name:\s*' + STRING + r',\s*short:\s*' + STRING +
               r'.*?headline:\s*' + STRING + r',\s*intro:\s*' + STRING + r',\s*points:\s*\[(.*?)\]')
    out = {}
    for uid, name, short, headline, intro, points in re.findall(pattern, text, re.S):
        out[uid] = {'name': unescape(name), 'short': unescape(short), 'headline': unescape(headline),
                    'intro': unescape(intro), 'points': [unescape(p) for p in re.findall(STRING, points)]}
    return out


def esc(s):
    return html.escape(s, quote=True)


def page_url(prefix, route):
    path = '/'.join(p for p in (prefix, route) if p)
    return ORIGIN + ('/' + path if path else '/')


def trim(text, limit=158):
    text = ' '.join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(' ', 1)[0].rstrip(',;:') + '…'


def build_pages():
    """Return [(site_key, prefix, route, page_dict)] including generated use-case pages."""
    pages = []
    for key, site in DATA['sites'].items():
        prefix = site['prefix']
        for route, page in site['pages'].items():
            page = dict(page)
            if isinstance(page.get('faqs'), str):
                page['faqs'] = read_faqs(page['faqs'])
            pages.append((key, prefix, route, page))
        if key in USECASE_SOURCES:
            product = site['app']['name']
            for uid, uc in read_usecases(key).items():
                pages.append((key, prefix, 'use-cases/' + uid, {
                    'title': f"{product} for {uc['name']}"[:60],
                    'description': trim(uc['intro']),
                    'h1': uc['headline'], 'summary': uc['intro'], 'points': uc['points'],
                    'links': [['All use cases', f'/{prefix}/use-cases'], ['Pricing', f'/{prefix}/pricing']],
                    'priority': '0.6', 'changefreq': 'monthly', 'parent': ('Use cases', 'use-cases'),
                }))
    return pages


def organization():
    return {
        '@type': 'Organization', '@id': ORIGIN + '/#organization', 'name': DATA['brand'], 'legalName': DATA['legalName'],
        'url': ORIGIN + '/', 'logo': {'@type': 'ImageObject', 'url': DATA['logo']}, 'description': DATA['organizationDescription'],
        'areaServed': DATA['areaServed'], 'sameAs': DATA['sameAs'],
        'contactPoint': {'@type': 'ContactPoint', 'contactType': 'customer support', 'telephone': DATA['phone'],
                         'email': DATA['email'], 'areaServed': 'IN', 'availableLanguage': ['English', 'Tamil']},
    }


def json_ld(site_key, prefix, route, page, url):
    site = DATA['sites'][site_key]
    graph = [organization()]
    if site_key == 'main' and route == '':
        graph.append({'@type': 'WebSite', '@id': ORIGIN + '/#website', 'url': ORIGIN + '/', 'name': DATA['brand'],
                      'inLanguage': 'en-IN', 'publisher': {'@id': ORIGIN + '/#organization'}})
    graph.append({'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': page['title'], 'description': page['description'],
                  'inLanguage': 'en-IN', 'isPartOf': {'@id': ORIGIN + '/#website'}, 'about': {'@id': ORIGIN + '/#organization'}})
    crumbs = [('BizDARA', ORIGIN + '/')]
    if prefix:
        app_name = site.get('app', {}).get('name') or page['title'].split('|')[0].strip()
        crumbs.append((app_name, page_url(prefix, '')))
    if 'parent' in page:
        crumbs.append((page['parent'][0], page_url(prefix, page['parent'][1])))
    if route:
        crumbs.append((page['h1'] if 'parent' in page else page['title'].split('|')[0].strip(), url))
    if len(crumbs) > 1:
        graph.append({'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': u} for i, (n, u) in enumerate(crumbs)]})
    app = site.get('app')
    if app and route == '':
        offers = [{'@type': 'Offer', 'name': name, 'price': price, 'priceCurrency': 'INR', 'url': page_url(prefix, 'pricing'),
                   'description': app['offerNote'], 'availability': 'https://schema.org/InStock'} for name, price in app['offers']]
        graph.append({'@type': 'SoftwareApplication', '@id': url + '#software', 'name': app['name'], 'url': url,
                      'applicationCategory': app['category'], 'operatingSystem': 'Web', 'description': app['description'],
                      'publisher': {'@id': ORIGIN + '/#organization'}, 'inLanguage': ['en', 'ta'],
                      **({'offers': offers} if offers else {})})
    faqs = page.get('faqs')
    if faqs:
        graph.append({'@type': 'FAQPage', '@id': url + '#faq', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faqs]})
    return json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def head_tags(site_key, prefix, route, page, url):
    kw = DATA['keywords'].get(site_key, DATA['keywords']['main'])
    title, desc = esc(page['title']), esc(page['description'])
    return ''.join([
        f'<title>{title}</title>',
        f'<meta name="description" content="{desc}"/>',
        f'<meta name="keywords" content="{esc(kw)}"/>',
        '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"/>',
        f'<link rel="canonical" href="{url}"/>',
        '<meta property="og:type" content="website"/>', '<meta property="og:site_name" content="BizDARA"/>',
        '<meta property="og:locale" content="en_IN"/>', f'<meta property="og:url" content="{url}"/>',
        f'<meta property="og:title" content="{title}"/>', f'<meta property="og:description" content="{desc}"/>',
        f'<meta property="og:image" content="{DATA["logo"]}"/>', '<meta property="og:image:alt" content="BizDARA logo"/>',
        '<meta name="twitter:card" content="summary"/>', f'<meta name="twitter:title" content="{title}"/>',
        f'<meta name="twitter:description" content="{desc}"/>', f'<meta name="twitter:image" content="{DATA["logo"]}"/>',
        f'<script type="application/ld+json">{json_ld(site_key, prefix, route, page, url)}</script>',
    ])


def static_body(page):
    # Crawler-readable copy of the page text. It is visually hidden (never painted), so visitors do not see an
    # unstyled flash before React mounts and replaces #root; crawlers that do not run JavaScript still read it.
    hidden = 'position:absolute;width:1px;height:1px;margin:-1px;padding:0;border:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap'
    parts = [f'<main data-seo-static aria-hidden="true" style="{hidden}">',
             f'<h1>{esc(page["h1"])}</h1>', f'<p>{esc(page["summary"])}</p>']
    if page.get('points'):
        parts.append('<ul>' + ''.join(f'<li>{esc(p)}</li>' for p in page['points']) + '</ul>')
    if page.get('faqs'):
        parts.append('<h2>Frequently asked questions</h2>')
        parts.extend(f'<h3>{esc(q)}</h3><p>{esc(a)}</p>' for q, a in page['faqs'])
    if page.get('links'):
        parts.append('<nav aria-label="Related pages"><ul>' + ''.join(
            f'<li><a href="{esc(ORIGIN + h)}">{esc(t)}</a></li>' for t, h in page['links']) + '</ul></nav>')
    parts.append(f'<p>BizDARA by {esc(DATA["legalName"])} · {esc(DATA["email"])} · {esc(DATA["phone"])}</p></main>')
    return ''.join(parts)


STRIP = [
    r'<title>.*?</title>',
    r'<meta\b[^>]*\b(?:name|property)=["\'](?:description|keywords|robots|og:[^"\']*|twitter:[^"\']*)["\'][^>]*>',
    r'<link\b[^>]*rel=["\']canonical["\'][^>]*>',
    r'<script\b[^>]*application/ld\+json[^>]*>.*?</script>',
]


def render(base_html, site_key, prefix, route, page):
    url = page_url(prefix, route)
    out = base_html
    for pattern in STRIP:
        out = re.sub(pattern, '', out, flags=re.I | re.S)
    tags = head_tags(site_key, prefix, route, page, url)
    out = out.replace('</head>', tags + '</head>', 1) if '</head>' in out else tags + out
    out = re.sub(r'<html\b(?![^>]*data-seo)', '<html data-seo="static"', out, count=1, flags=re.I)
    out = re.sub(r'<div id="root">(?:<main data-seo-static.*?</main>)?</div>', lambda m: '<div id="root">' + static_body(page) + '</div>', out, count=1, flags=re.S)
    return out


def sitemap(pages):
    today = datetime.date.today().isoformat()
    rows = []
    for _, prefix, route, page in pages:
        rows.append(f'  <url>\n    <loc>{esc(page_url(prefix, route))}</loc>\n    <lastmod>{today}</lastmod>\n'
                    f'    <changefreq>{page["changefreq"]}</changefreq>\n    <priority>{page["priority"]}</priority>\n  </url>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + '\n'.join(rows) + '\n</urlset>\n')


def robots():
    lines = ['# BizDARA: search engines and AI assistants are welcome.', 'User-agent: *', 'Allow: /', '']
    for bot in DATA['aiBots']:
        lines += [f'User-agent: {bot}', 'Allow: /', '']
    lines += [f'Sitemap: {ORIGIN}/sitemap.xml', f'# LLM-friendly summary: {ORIGIN}/llms.txt', '']
    return '\n'.join(lines)


def llms(pages, full=False):
    main = DATA['sites']['main']['pages']['']
    out = [f'# {DATA["brand"]}', '', f'> {DATA["organizationDescription"]}', '',
           f'Operated by {DATA["legalName"]}. Contact: {DATA["email"]}, {DATA["phone"]}. Serves businesses in {DATA["areaServed"]}.', '',
           '## Products', '']
    for key in ('crm', 'voiceai', 'ivr'):
        app = DATA['sites'][key]['app']
        out.append(f'- [{app["name"]}]({page_url(DATA["sites"][key]["prefix"], "")}): {app["description"]} {app["offerNote"]}')
    out += [f'- [BizDARA People]({page_url("people", "")}): HR and workforce management with attendance, leave and payroll.',
            f'- [BizDARA AI Finance]({page_url("finance", "")}): AI finance tools for small businesses.', '', '## Key pages', '']
    for _, prefix, route, page in pages:
        out.append(f'- [{page["title"]}]({page_url(prefix, route)}): {page["description"]}')
    if full:
        out += ['', '## Details', '']
        for _, prefix, route, page in pages:
            out += [f'### {page["h1"]} ({page_url(prefix, route)})', '', page['summary'], '']
            out += [f'- {p}' for p in page.get('points', [])]
            for q, a in page.get('faqs') or []:
                out += ['', f'**{q}**', a]
            out.append('')
    return '\n'.join(out) + '\n'


def apply(root):
    root = Path(root)
    pages = build_pages()
    bases = {}
    for key, site in DATA['sites'].items():
        base = root / site['prefix'] / 'index.html'
        if base.is_file():
            bases[key] = base.read_text(encoding='utf-8')
    for key, prefix, route, page in pages:
        if key not in bases:
            continue
        target = root / prefix / route / 'index.html'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(bases[key], key, prefix, route, page), encoding='utf-8')
    (root / 'sitemap.xml').write_text(sitemap(pages), encoding='utf-8')
    (root / 'robots.txt').write_text(robots(), encoding='utf-8')
    (root / 'llms.txt').write_text(llms(pages), encoding='utf-8')
    (root / 'llms-full.txt').write_text(llms(pages, full=True), encoding='utf-8')
    return [(p, r) for _, p, r, _ in pages]


if __name__ == '__main__':
    import sys
    for prefix, route in apply(sys.argv[1] if len(sys.argv) > 1 else 'dist'):
        print(page_url(prefix, route))
