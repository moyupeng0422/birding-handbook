# -*- coding: utf-8 -*-
"""Build HTML birding handbook from template + JSON data."""
import json, sys, io, os, re, base64, argparse
from PIL import Image

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

_img_dims = {}


def get_img_dims(data_uri):
    if data_uri in _img_dims:
        return _img_dims[data_uri]
    try:
        b64 = data_uri.split(',', 1)[1]
        img = Image.open(io.BytesIO(base64.b64decode(b64)))
        _img_dims[data_uri] = img.size
        return img.size
    except:
        return (0, 0)


def is_landscape(data_uri):
    w, h = get_img_dims(data_uri)
    return w > h


def get_diff(zh, group):
    if 'diffs' in group and zh in group['diffs']:
        return group['diffs'][zh]
    sentences = re.split(r'[。；]', group['analysis'])
    for s in sentences:
        if zh in s:
            return s.strip() + '。'
    return ''


def build_photo_js(photos):
    lines = ['var photoData = {']
    items = []
    for zh, uri in photos.items():
        if uri:
            items.append('  "%s": "%s"' % (zh, uri))
    lines.append(',\n'.join(items))
    lines.append('};')
    return '\n'.join(lines)


def merge_photos(location_configs):
    merged = {}
    for loc in location_configs:
        photos_path = os.path.join(loc['data_dir'], 'photos.json')
        if not os.path.exists(photos_path):
            photos_path = os.path.join(loc['data_dir'], 'photos', 'photos.json')
        if os.path.exists(photos_path):
            with open(photos_path, 'r', encoding='utf-8') as f:
                loc_photos = json.load(f)
            for zh, uri in loc_photos.items():
                if uri and zh not in merged:
                    merged[zh] = uri
    return merged


def build_locations_data(location_configs, merged_photos):
    locations = []
    for loc in location_configs:
        data_dir = loc['data_dir']
        with open(os.path.join(data_dir, 'species_data.json'), 'r', encoding='utf-8') as f:
            species_data = json.load(f)
        similar_path = os.path.join(data_dir, 'similar_groups.json')
        similar_groups = json.load(open(similar_path, 'r', encoding='utf-8')) if os.path.exists(similar_path) else []
        locations.append({
            'title': loc['title'],
            'storageKey': loc['storage_key'],
            'totalCount': len(species_data),
            'familyNav': build_family_nav(species_data),
            'birdList': build_bird_list(species_data, merged_photos, similar_groups),
            'similarGroups': build_similar_groups(species_data, merged_photos, similar_groups),
        })
    return locations


def build_loc_tabs(location_configs):
    tabs = []
    for i, loc in enumerate(location_configs):
        short_name = loc['title'].replace('观鸟手册', '').replace('手册', '').strip()
        cls = 'loc-tab active' if i == 0 else 'loc-tab'
        tabs.append('<span class="%s" data-loc-idx="%d">%s</span>' % (cls, i, short_name))
    return ''.join(tabs)


def build_family_nav(species_data):
    families = ['all']
    seen = {}
    for s in species_data:
        if s['family'] not in seen:
            families.append(s['family'])
            seen[s['family']] = True
    tags = []
    for f in families:
        label = '全部' if f == 'all' else f
        cls = 'family-tag active' if f == 'all' else 'family-tag'
        tags.append('<span class="%s" data-family="%s">%s</span>' % (cls, f, label))
    tags.insert(1, '<span class="family-tag" data-family="target">目标</span>')
    return ''.join(tags)


def img_tag(zh, extra_cls=''):
    return '<img class="lazy-img %s" data-src="%s" alt="%s" loading="lazy">' % (extra_cls, zh, zh)


def build_card(sp, photos, similar_groups, species_data):
    photo = photos.get(sp['zh'])
    landscape = photo and is_landscape(photo)
    body_cls = 'card-body card-body-v' if landscape else 'card-body'
    if photo:
        img_cls = 'card-img card-img-v' if landscape else 'card-img'
        img_html = img_tag(sp['zh'], img_cls)
    else:
        img_html = '<div class="card-img-placeholder">暂无照片</div>'

    related = [g for g in similar_groups if sp['zh'] in g['species']]

    details_html = []
    for g in related:
        gi = similar_groups.index(g)
        others = [z for z in g['species'] if z != sp['zh']]
        compare_items = []
        for z in others:
            osp = next((s for s in species_data if s['zh'] == z), None)
            if not osp:
                continue
            op = photos.get(z)
            diff = get_diff(z, g)
            cmp_landscape = op and is_landscape(op)
            cmp_cls = 'inline-compare-item'
            img_cls = 'inline-compare-img'
            img_tag_html = img_tag(z, img_cls) if op else ''
            item = '<div class="%s">' % cmp_cls + img_tag_html + \
                   '<div class="slide-text"><div class="inline-compare-name">%s</div>' % z + \
                   '<div class="inline-compare-en">%s &middot; %s</div>' % (osp["en"], osp["latin"])
            if diff:
                item += '<div class="inline-compare-diff">%s</div>' % diff
            item += '</div></div>'
            compare_items.append(item)
        details_html.append(
            '<details class="card-similar-panel" data-panel-group="%d">' % gi +
            '<summary class="panel-summary"><span class="arrow">&#9654;</span> %s</summary>' % g["title"] +
            '<div class="panel-analysis">%s</div>' % g["analysis"] +
            '<div class="inline-compare-grid">%s</div>' % "".join(compare_items) +
            '</details>'
        )

    return (
        '<div class="card bird-card" data-zh="%s" data-en="%s" data-latin="%s">' % (sp["zh"], sp["en"], sp["latin"]) +
        '<button class="target-btn" data-bird="%s" title="设为目标鸟种">☆</button>' % sp["zh"] +
        '<div class="%s">' % body_cls +
        img_html +
        '<div class="card-info">'
        '<div class="card-name-row">'
        '<input type="checkbox" class="card-checkbox" data-bird="%s">' % sp["zh"] +
        '<span class="card-name">%s</span>' % sp["zh"] +
        '<span class="card-cnt">%s次</span>' % sp["count"] +
        '</div>'
        '<div class="card-en">%s &middot; %s</div>' % (sp["en"], sp["latin"]) +
        '<div class="features">'
        '<div class="feat-item"><span class="feat-label look">外观</span>%s</div>' % sp["features"]["外观"] +
        '<div class="feat-item"><span class="feat-label habit">习性</span>%s</div>' % sp["features"]["习性"] +
        '</div>'
        '</div></div>'
        + ("".join(details_html) if details_html else "")
        + '</div>'
    )


def build_bird_list(species_data, photos, similar_groups):
    families = []
    seen = {}
    for s in species_data:
        if s['family'] not in seen:
            families.append(s['family'])
            seen[s['family']] = True
    parts = []
    for fam in families:
        fam_species = [s for s in species_data if s['family'] == fam]
        cards = ''.join(build_card(sp, photos, similar_groups, species_data) for sp in fam_species)
        parts.append(
            '<div class="fam-group" data-family="%s">' % fam +
            '<div class="fam-title">%s <span class="fam-count">%d种</span></div>' % (fam, len(fam_species)) +
            cards +
            '</div>'
        )
    return ''.join(parts)


def build_similar_groups(species_data, photos, similar_groups):
    parts = []
    for gi, group in enumerate(similar_groups):
        slides = []
        for zh in group['species']:
            sp = next((s for s in species_data if s['zh'] == zh), None)
            if not sp:
                continue
            photo = photos.get(zh)
            diff_text = get_diff(zh, group)
            slide_landscape = photo and is_landscape(photo)
            slide_cls = 'swipe-slide'
            img_cls = 'slide-img'
            slide_img = img_tag(zh, img_cls) if photo else ''
            slide = (
                '<div class="%s">' % slide_cls
                + slide_img
                + '<div class="slide-text">'
                + '<div class="slide-name">%s</div>' % zh
                + '<div class="slide-en">%s &middot; %s</div>' % (sp["en"], sp["latin"])
                + '<div class="slide-diff">%s</div>' % diff_text
                + '</div></div>'
            )
            slides.append(slide)
        if not slides:
            continue
        dots = ''.join(
            '<span class="swipe-dot%s" data-index="%d"></span>' % (' active' if i == 0 else '', i)
            for i in range(len(slides))
        )
        parts.append(
            '<div class="similar-group" id="sg-%d">' % gi +
            '<div class="group-title-bar">%s</div>' % group["title"] +
            '<div class="analysis-box"><div class="analysis-title">辨析要点</div>%s</div>' % group["analysis"] +
            '<div class="swipe-container">'
            '<div class="swipe-track">%s</div>' % "".join(slides) +
            '<div class="swipe-indicators">%s</div>' % dots +
            '</div></div>'
        )
    return ''.join(parts)


def main():
    parser = argparse.ArgumentParser(description='Build HTML birding handbook')
    parser.add_argument('--data-dir', help='Directory containing species_data.json, photos.json, similar_groups.json')
    parser.add_argument('--template', required=True, help='Path to template.html')
    parser.add_argument('--output', required=True, help='Output HTML file path')
    parser.add_argument('--title', default='观鸟手册', help='Handbook title (e.g. 瓦屋山观鸟手册)')
    parser.add_argument('--footer', default='', help='Footer text')
    parser.add_argument('--storage-key', default='birding_seen', help='localStorage key for seen state')
    parser.add_argument('--locations', help='JSON file for multi-location build: [{title, footer, storage_key, data_dir}]')
    args = parser.parse_args()

    with open(args.template, 'r', encoding='utf-8') as f:
        template = f.read()

    if args.locations:
        # === Multi-location build ===
        with open(args.locations, 'r', encoding='utf-8') as f:
            location_configs = json.load(f)

        merged_photos = merge_photos(location_configs)
        locations = build_locations_data(location_configs, merged_photos)
        loc_tabs = build_loc_tabs(location_configs)
        first = locations[0]

        photo_js = build_photo_js(merged_photos)
        locations_js = 'var locationsData = %s;' % json.dumps(locations, ensure_ascii=False)

        output = template.replace('{{TITLE}}', args.title)
        output = output.replace('{{FOOTER}}', args.footer or '')
        output = output.replace('{{STORAGE_KEY}}', args.storage_key)
        output = output.replace('{{TOTAL_COUNT}}', str(first['totalCount']))
        output = output.replace('{{FAMILY_NAV}}', first['familyNav'])
        output = output.replace('{{BIRD_LIST}}', first['birdList'])
        output = output.replace('{{SIMILAR_GROUPS}}', first['similarGroups'])
        output = output.replace('{{PHOTO_DATA}}', photo_js + '\n' + locations_js)
        output = output.replace('{{LOC_TABS}}', loc_tabs)
        output = output.replace('id="locTabs" style="display:none"', 'id="locTabs"')

        unique_photos = sum(1 for v in merged_photos.values() if v)
        total_species = sum(loc['totalCount'] for loc in locations)
        print('Output: %s' % args.output)
        print('Mode: multi-location (%d locations)' % len(locations))
        print('Total species: %d, Photos: %d unique' % (total_species, unique_photos))
        for i, loc in enumerate(locations):
            print('  [%d] %s: %d species' % (i, loc['title'], loc['totalCount']))
    else:
        # === Single-location build ===
        with open(os.path.join(args.data_dir, 'species_data.json'), 'r', encoding='utf-8') as f:
            species_data = json.load(f)
        photos_path = os.path.join(args.data_dir, 'photos.json')
        if not os.path.exists(photos_path):
            photos_path = os.path.join(args.data_dir, 'photos', 'photos.json')
        with open(photos_path, 'r', encoding='utf-8') as f:
            photos = json.load(f)
        similar_path = os.path.join(args.data_dir, 'similar_groups.json')
        similar_groups = json.load(open(similar_path, 'r', encoding='utf-8')) if os.path.exists(similar_path) else []

        output = template.replace('{{TITLE}}', args.title)
        output = output.replace('{{FOOTER}}', args.footer)
        output = output.replace('{{STORAGE_KEY}}', args.storage_key)
        output = output.replace('{{TOTAL_COUNT}}', str(len(species_data)))
        output = output.replace('{{FAMILY_NAV}}', build_family_nav(species_data))
        output = output.replace('{{BIRD_LIST}}', build_bird_list(species_data, photos, similar_groups))
        output = output.replace('{{SIMILAR_GROUPS}}', build_similar_groups(species_data, photos, similar_groups))
        output = output.replace('{{PHOTO_DATA}}', build_photo_js(photos))
        output = output.replace('{{LOC_TABS}}', '')

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(output)

    size_kb = len(output.encode('utf-8')) / 1024
    if args.locations:
        photo_kb = sum(len(v.encode('utf-8')) / 1024 for v in merged_photos.values() if v)
        print('Size: %.0fKB' % size_kb)
        print('Photo data: %.0fKB (deduplicated)' % photo_kb)
    else:
        photo_kb = sum(len(v.encode('utf-8')) / 1024 for v in photos.values() if v)
        unique_photos = sum(1 for v in photos.values() if v)
        total_refs = 0
        for sp in species_data:
            if sp['zh'] in photos:
                total_refs += 1
        for g in similar_groups:
            for z in g['species']:
                if z in photos:
                    total_refs += 1
        print('Output: %s' % args.output)
        print('Size: %.0fKB' % size_kb)
        print('Species: %d, Photos: %d unique (%d references)' % (len(species_data), unique_photos, total_refs))
        print('Photo data: %.0fKB (stored once)' % photo_kb)
    print('Done!')


if __name__ == '__main__':
    main()