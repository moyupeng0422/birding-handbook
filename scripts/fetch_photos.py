# -*- coding: utf-8 -*-
"""Fetch bird photos from dongniao.net using Playwright, compress and convert to base64."""
import sys, io, json, os, time, base64, argparse
from PIL import Image
from playwright.sync_api import sync_playwright

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

MAX_WIDTH = 400
QUALITY = 70
MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds, doubled each retry
REQUEST_DELAY = 0.3  # seconds between birds
BASE_URL = 'https://dongniao.net'
TAXONOMY_URL = BASE_URL + '/taxonomy.html'


def load_existing(output_path):
    if os.path.exists(output_path):
        with open(output_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_results(results, output_path):
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


def build_link_map(page):
    """Build a dict mapping bird name -> href from taxonomy page (one-time cost)."""
    link_map = page.evaluate("""() => {
        const links = document.querySelectorAll('a');
        const map = {};
        for (const link of links) {
            const text = link.textContent.trim();
            const href = link.href || '';
            if (text && href) map[text] = href;
        }
        return map;
    }""")
    return link_map


def find_bird_url(link_map, zh_name):
    """Look up bird URL from pre-built link map (exact or partial match)."""
    if zh_name in link_map:
        return link_map[zh_name]
    for name, href in link_map.items():
        if zh_name in name or name in zh_name:
            return href
    return None


def download_photo(context, bird_url, zh_name):
    """Open bird page, extract first photo, return base64 string or None."""
    bird_page = context.new_page()
    try:
        bird_page.goto(bird_url, timeout=30000, wait_until='domcontentloaded')
        time.sleep(0.5)

        img_url = bird_page.evaluate("""() => {
            const imgs = document.querySelectorAll('img');
            for (const img of imgs) {
                const src = img.src || '';
                if (/\\.(jpg|jpeg|png|webp)/i.test(src) && !/icon|logo|badge|store|play|avatar/i.test(src))
                    return src;
            }
            return null;
        }""")

        if not img_url:
            return None

        resp = bird_page.context.request.get(img_url)
        if resp.status != 200:
            return None

        img_data = resp.body()
        img = Image.open(io.BytesIO(img_data))
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')

        w, h = img.size
        if w > MAX_WIDTH:
            ratio = MAX_WIDTH / w
            img = img.resize((MAX_WIDTH, int(h * ratio)), Image.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=QUALITY, optimize=True)
        jpg_bytes = buf.getvalue()

        b64 = base64.b64encode(jpg_bytes).decode('ascii')
        size_kb = len(jpg_bytes) / 1024
        return 'data:image/jpeg;base64,' + b64, size_kb
    finally:
        bird_page.close()


def process_bird(link_map, context, zh_name, existing):
    if zh_name in existing and existing[zh_name]:
        print('  SKIP (already fetched)')
        return existing[zh_name], False

    bird_link = find_bird_url(link_map, zh_name)
    if not bird_link:
        print('NOT FOUND')
        return None, False

    if not bird_link.startswith('http'):
        bird_link = BASE_URL + bird_link

    for attempt in range(MAX_RETRIES):
        try:
            result = download_photo(context, bird_link, zh_name)
            if result is None:
                print('NO IMAGE')
                return None, False
            b64_data, size_kb = result
            print('OK (%.1fKB)' % size_kb)
            return b64_data, True
        except Exception as e:
            if attempt < MAX_RETRIES - 1:
                print('RETRY (%s)' % str(e)[:50])
                time.sleep(RETRY_BACKOFF * (2 ** attempt))
            else:
                print('ERROR: %s' % str(e)[:80])
                return None, False

    return None, False


def main():
    parser = argparse.ArgumentParser(description='Fetch bird photos from dongniao.net')
    parser.add_argument('--species', required=True, help='Path to species_data.json')
    parser.add_argument('--output', required=True, help='Output path for photos.json')
    args = parser.parse_args()

    with open(args.species, 'r', encoding='utf-8') as f:
        species_data = json.load(f)

    species_names = [s['zh'] for s in species_data]
    print('Species to fetch: %d' % len(species_names))

    results = load_existing(args.output)
    skipped = sum(1 for zh in species_names if zh in results and results[zh])
    if skipped:
        print('Already fetched: %d, remaining: %d' % (skipped, len(species_names) - skipped))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()

        print('Loading taxonomy index...')
        page = context.new_page()
        page.goto(TAXONOMY_URL, timeout=60000, wait_until='domcontentloaded')
        page.wait_for_load_state('domcontentloaded', timeout=30000)
        time.sleep(3)  # wait for dynamic content
        link_map = build_link_map(page)
        print('Index loaded, %d links found.' % len(link_map))

        success = skipped
        failed = 0
        for i, zh_name in enumerate(species_names):
            if zh_name in results and results[zh_name]:
                continue
            print('[%d/%d] %s ... ' % (i + 1, len(species_names), zh_name), end='', flush=True)
            result, ok = process_bird(link_map, context, zh_name, results)
            results[zh_name] = result
            if ok:
                success += 1
            else:
                failed += 1
            if (i + 1) % 10 == 0 or ok:
                save_results(results, args.output)
            time.sleep(REQUEST_DELAY)

        page.close()
        browser.close()

    total_kb = sum(len(v.encode('ascii')) / 1024 for v in results.values() if v)
    print('\nDone: %d/%d photos fetched, %d failed, total %.0fKB base64' % (
        success, len(species_names), failed, total_kb))


if __name__ == '__main__':
    main()