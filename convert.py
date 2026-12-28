"""Google Merchant XML feed -> OpenAI (ChatGPT) product feed, JSONL.gz"""
import sys, re, json, gzip, html, os
import xml.etree.ElementTree as ET
G = '{http://base.google.com/ns/1.0}'
LIM = 5000
AV = {'in stock': 'in_stock', 'out of stock': 'out_of_stock', 'preorder': 'pre_order', 'backorder': 'backorder'}

def plain(t):
    t = re.sub(r'<\s*(br|/div|/p|/li|/h\d)[^>]*>', '\n', t or '', flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    t = '\n'.join(l.strip() for l in t.splitlines())
    return re.sub(r'\n{2,}', '\n', t).strip()[:LIM]

def money(v):
    m = re.match(r'\s*([\d.]+)\s*([A-Z]{3})', v or '')
    return (float(m.group(1)), m.group(2)) if m else (None, None)

BRAND_FIX = {'GODOX': 'Godox'}
USED = re.compile(r'(2\.? ?el\b|ikinci el|teşhir)', re.I)

def gtin_ok(c):
    if not re.fullmatch(r'\d{8}|\d{12,14}', c or ''):
        return False
    d = [int(x) for x in c]
    s = sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(reversed(d[:-1])))
    return (10 - s % 10) % 10 == d[-1]

def main(src, dst):
    seen, rows, skip = set(), 0, 0
    gt = json.load(open('gtin.json')) if os.path.exists('gtin.json') else {}
    with gzip.open(dst, 'wt', encoding='utf-8') as out:
        for _, el in ET.iterparse(src):
            if el.tag != 'item':
                continue
            g = lambda k: (el.findtext(G + k) or '').strip()
            iid = g('id')
            price, cur = money(g('price'))
            title = (el.findtext('title') or '').strip()
            if not iid or iid in seen or not price or not title or not g('image_link'):
                skip += 1; el.clear(); continue
            seen.add(iid)
            sale, _ = money(g('sale_price'))
            eff = sale if sale and sale < price else price
            r = {
                'item_id': iid, 'title': title[:150],
                'description': plain(el.findtext('description')) or title,
                'url': (el.findtext('link') or '').strip(),
                'brand': BRAND_FIX.get(g('brand'), g('brand')) or 'Foto Ekspres',
                'seller_name': 'Foto Ekspres', 'seller_url': 'https://www.fotoekspres.com',
                'image_url': g('image_link'),
                'availability': AV.get(g('availability').lower(), 'unknown'),
                'price': f'{price:.2f} {cur}',
                'condition': 'used' if USED.search(title) else (g('condition') or 'new'),
                'target_countries': ['TR'],
                'is_eligible_search': True, 'is_eligible_checkout': False,
                'shipping_price': f'{0 if eff >= 3999 else 143:.2f} {cur}',
                'accepts_returns': True, 'return_deadline_in_days': 14,
            }
            if sale and sale < price: r['sale_price'] = f'{sale:.2f} {cur}'
            if g('mpn'): r['mpn'] = g('mpn')
            code = g('gtin') or gt.get(iid, '')
            if gtin_ok(code): r['gtin'] = code
            if g('product_type'): r['product_category'] = g('product_type')
            imgs = [i.text.strip() for i in el.findall(G + 'additional_image_link') if i.text]
            if imgs: r['additional_image_urls'] = imgs[:10]
            out.write(json.dumps(r, ensure_ascii=False) + '\n'); rows += 1
            el.clear()
    print(f'{rows} urun yazildi, {skip} atlandi (tekrar/eksik)')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
