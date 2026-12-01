"""Update only the marked project section; fail closed on invalid API responses."""
import argparse
import io
import hashlib
import warnings
from PIL import Image, ImageOps
from urllib.request import build_opener, HTTPRedirectHandler
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
API = 'https://akash123.alwaysdata.net/api/projects'
START, END = '<!-- PROJECTS:START -->', '<!-- PROJECTS:END -->'

def clean(value):
    return html.escape(' '.join(value.split()), quote=True) if isinstance(value, str) else ''

def allowed(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in {'akashdreamer.uk', 'akash123.alwaysdata.net'} and not p.username and not p.password and p.port in (None, 443)

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise ValueError('Redirect outside allowed hosts')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url, limit):
    if not allowed(url):
        raise ValueError('Unapproved URL')
    with build_opener(SafeRedirect()).open(Request(url, headers={'User-Agent':'PortfolioProfileSync/4.1'}), timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Response exceeds size limit')
    return data

def optimize(raw):
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in {'PNG','JPEG','WEBP','GIF'} or im.width * im.height > 25_000_000:
                raise ValueError('Unsupported image or excessive dimensions')
            im = ImageOps.exif_transpose(im).convert('RGBA')
            im.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            im.save(out, 'WEBP', quality=84, method=6)
            return out.getvalue()

def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_bytes(data)
    temp.replace(path)

def image_url(project, root):
    value = project.get('imageUrl')
    if not isinstance(value, str) or not value.strip():
        return ''
    key = hashlib.sha256(str(project['id']).encode()).hexdigest()[:24]
    rel = f'assets/projects/{key}.webp'
    path = root / rel
    try:
        url = urljoin(API, value)
        atomic(path, optimize(fetch(url, 12_000_000)))
    except Exception as exc:
        print(f'Image {key}: {type(exc).__name__}; retaining cached image if available')
    if path.is_file():
        try:
            with Image.open(path) as im:
                im.verify()
            return rel
        except Exception:
            pass
    return ''

def render(payload, root=ROOT):
    if not isinstance(payload, dict) or payload.get('success') is not True or payload.get('statusCode', 200) != 200 or not isinstance(payload.get('data'), list):
        raise ValueError('Invalid or unsuccessful API response')
    projects = payload['data']
    if any(not isinstance(p, dict) or not clean(p.get('title')) or type(p.get('id')) not in (int, str) or not str(p.get('id')).strip() for p in projects):
        raise ValueError('Invalid project record')
    if len({str(p["id"]) for p in projects}) != len(projects):
        raise ValueError("Duplicate project IDs")
    blocks = []
    for p in sorted(projects, key=lambda p: p.get('isFeatured') is not True):
        lines = [f"<h3>{clean(p['title'])}</h3>"]
        img = image_url(p, root)
        if img:
            lines.append(f'<img src="{img}" width="100%" alt="{clean(p["title"])} project cover" />')
        meta = [clean(p.get('status'))]
        if p.get('isFeatured') is True:
            meta.append('Featured')
        for key, label in [('startDate', 'Started'), ('endDate', 'Ended')]:
            try:
                meta.append(label + ' ' + datetime.fromisoformat(p[key].replace('Z', '+00:00')).strftime('%B %Y'))
            except (KeyError, ValueError, TypeError, AttributeError):
                pass
        if any(meta):
            lines.append('<p><strong>' + ' · '.join(filter(None, meta)) + '</strong></p>')
        if clean(p.get('description')):
            lines.append('<p>' + clean(p['description']) + '</p>')
        tech = p.get('technologies')
        if isinstance(tech, list):
            names = [clean(t if isinstance(t, str) else t.get('name') if isinstance(t, dict) else None) for t in tech]
            if any(names):
                lines.append('<p><code>' + ' · '.join(filter(None, names)) + '</code></p>')
        blocks.append('\n\n'.join(lines))
    return '\n\n---\n\n'.join(blocks) or 'No projects are currently published.'

def update(text, payload, root=ROOT):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError('Project markers missing or invalid')
    return text.split(START)[0] + START + '\n\n' + render(payload, root) + '\n\n' + END + text.split(END)[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fixture', type=Path, help='Use local JSON for testing')
    args = parser.parse_args()
    if args.fixture:
        payload = json.loads(args.fixture.read_text(encoding='utf-8-sig'))
    else:
        payload = json.loads(fetch(API, 5_000_000))
    path = ROOT / 'README.md'
    old = path.read_text(encoding='utf-8')
    new = update(old, payload)
    if new != old:
        temp = path.with_suffix('.tmp')
        temp.write_text(new, encoding='utf-8')
        temp.replace(path)
    # Remove unreferenced managed images only after a successful API update.
    for image in (ROOT / 'assets/projects').glob('*.webp'):
        if re.fullmatch(r'[0-9a-f]{24}\.webp', image.name) and f'assets/projects/{image.name}' not in new:
            image.unlink()
    print('Project synchronization successful')

if __name__ == '__main__':
    main()
