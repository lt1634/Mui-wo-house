#!/usr/bin/env python3
"""Mui Wo + Tung Chung listings scraper: 28Hse + HomeSolutions + Spacious （千居） + Four Seasons （四季物業）.

Public pages only, polite rate (one request per source page, daily).
Best-effort parsing: if a source yields nothing (layout change / block),
its previous listings are kept so the page never goes blank.
Criteria: Mui Wo buy < HK$4.2M, >400 sq ft, rent <=HK$20K. Tung Chung expanded:
buy <=HK$6.5M, >350 sq ft (HOS kept, labelled hos=1); rent >350, <=HK$25K.
Land （土地） excluded everywhere.
Buy listings outside the criteria are dropped, including kept/manual ones.
"""
import json, re, sys, time, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "listings.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; mui-wo-listings/1.0; personal use)"}
TODAY = date.today().isoformat()

SOURCES = [
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg62", "梅窩"),
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg62/page-2", "梅窩"),
    ("28Hse", "租", "https://www.28hse.com/rent/a170/dg62", "梅窩"),
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg61", "東涌"),
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg61/page-2", "東涌"),
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg61/page-3", "東涌"),
    ("28Hse", "租", "https://www.28hse.com/rent/a170/dg61", "東涌"),
    ("28Hse", "租", "https://www.28hse.com/rent/a170/dg61/page-2", "東涌"),
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg61/c4711", "東涌"),  # 藍天海岸專區
    ("28Hse", "租", "https://www.28hse.com/rent/a170/dg61/c4711", "東涌"),
    ("HomeSolutions", None, "https://homesolutions.hk/?s=Mui+Wo&post_type=property-listing", "梅窩"),
    ("Spacious · 千居", "租",
     "https://www.spacious.hk/zh-tw/%E9%A6%99%E6%B8%AF/n/137-%E6%A2%85%E7%AA%A9/%E7%A7%9F%E5%B1%8B", "梅窩"),
    ("Spacious · 千居", "售",
     "https://www.spacious.hk/zh-tw/%E9%A6%99%E6%B8%AF/n/137-%E6%A2%85%E7%AA%A9/%E8%B2%B7%E5%B1%8B", "梅窩"),
]

LINK_RE = {
    "28Hse": re.compile(r'href="(https://www\.28hse\.com/(?:buy|rent)/[a-z]+/property-\d+)"'),
    "HomeSolutions": re.compile(r'href="(https://homesolutions\.hk/property-listing/\d+-2/)"'),
    "Spacious · 千居": re.compile(
        r'href="(https://www\.spacious\.hk/[^"]*?/137-[^"]*?/\d+-[^"]*?)"'),
}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def strip_tags(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def parse_price(text, kind):
    m = re.search(r"\$\s*([\d,]+(?:\.\d+)?)\s*萬", text)
    if m:
        return int(float(m.group(1).replace(",", "")) * 10000)
    m = re.search(r"HK\$\s*([\d.]+)\s*M", text)
    if m:
        return int(float(m.group(1)) * 1_000_000)
    m = re.search(r"\$\s*([\d,]{4,})", text)
    if m:
        return int(m.group(1).replace(",", ""))
    return None


def parse_source(src, kind, html, area="梅窩"):
    out = []
    # Each listing link appears twice (photo + title); keep the longest
    # chunk per URL so the photo link does not truncate the details.
    chunks = {}
    for m in LINK_RE[src].finditer(html):
        url = m.group(1)
        chunk = html[m.start():m.start() + 3000]
        for nxt in LINK_RE[src].finditer(chunk, 10):
            if nxt.group(1) != url:
                chunk = chunk[:nxt.start()]
                break
        if len(chunk) > len(chunks.get(url, "")):
            chunks[url] = chunk
    for url, chunk in chunks.items():
        window = strip_tags(chunk.split(">", 1)[-1])  # drop partial <a ...> tag
        estates = ("海灣樓", "銀河灣畔", "卓濤軒", "梅窩中心", "銀輝大廈", "銀蔚苑", "海景大廈", "家樂閣")
        if area == "梅窩" and "梅窩" not in window and "Mui Wo" not in window and not any(e in window for e in estates) and src != "HomeSolutions":
            continue
        if area == "東涌" and "東涌" not in window:
            continue
        if "土地" in window or ("居屋" in window and area != "東涌"):
            continue
        hos = 1 if "居屋" in window else 0
        price = parse_price(window, kind)
        size_m = re.search(r"(?:實用面積[:：]?\s*|建築面積[:：]?\s*|實用\s*|建築\s*)([\d,]{3,6})\s*呎", window) \
            or re.search(r"([\d,]{3,6})\s*(?:Sq Ft|sqft|呎)", window)
        rooms = re.search(r"(\d)\s*(?:房|Bedroom)", window)
        baths = re.search(r"(\d)\s*(?:浴室|Bathroom)", window)
        title = re.search(r"(映灣園|藍天海岸|東堤灣畔|海堤灣畔|東環|昇薈|裕東苑|裕泰苑|梅窩[^\s|]{0,12}|橫塘|鹿地塘|大地塘村|銀河灣畔|海灣樓|卓濤軒|銀輝大廈|銀蔚苑|海景大廈|家樂閣)", window)
        k = kind or ("租" if price and price < 100000 else "售")
        if not price or not size_m:
            continue
        size = int(size_m.group(1).replace(",", ""))
        lim_p, lim_s, lim_r = (10_000_000, 350, 30000) if "藍天海岸" in window else ((6_500_000, 350, 25000) if area == "東涌" else (4_200_000, 400, 20000))
        if k == "售" and (price > lim_p or size <= lim_s):
            continue
        if k == "租" and (size <= lim_s or price > lim_r):
            continue
        v = 1
        out.append({
            "t": title.group(1) if title else f"{area}盤源",
            "d": window[:80].strip(),
            "p": price,
            "pl": (f"${price/10000:g}萬" if k == "售" else f"${price:,}/月"),
            "s": size,
            "r": int(rooms.group(1)) if rooms else 0,
            "b": int(baths.group(1)) if baths else 0,
            "src": src, "k": k, "v": v, "a": area, "u": url, **({"e": "藍天海岸"} if "藍天海岸" in window else {}), **({"hos": 1} if hos else {}),
        })
    return out


def parse_four_seasons(kind):
    """Four Seasons Property （四季物業， local Mui Wo agency) list pages.
    Sale: >400 sq ft and < HK$4.2M. Rent: 400-1200 sq ft and <= HK$20K.
    Their catalogue keeps old listings, so titles carry the reference no."""
    cs = "Mui_Wo" if kind == "售" else "Mui_Wo_r"
    out = []
    for page in range(1, 13):
        url = f"https://fourseasonspropertyltd.com/index.php?c=list&cs={cs}&&pageid={page}"
        try:
            html = fetch(url)
        except Exception as e:
            print(f"[warn] Four Seasons {kind} p{page}: {e}", file=sys.stderr)
            break
        blocks = re.split(r'class="npro"', html)[1:]
        if not blocks:
            break
        for b in blocks:
            m_id = re.search(r'c=msg&amp;id=(\d+)', b)
            m_size = re.search(r'Size \(sq\.ft\.\)</td>\s*<td[^>]*>([^<]+)</td>', b)
            m_price = re.search(r'Asking Price</td>\s*<td[^>]*>([^<]+)</td>', b)
            m_ref = re.search(r'Reference No\.</td>\s*<td[^>]*>\s*([^<\s]+)', b)
            if not (m_id and m_size and m_price):
                continue
            size_m = re.search(r'([\d,]+)', m_size.group(1))
            size = int(size_m.group(1).replace(",", "")) if size_m else 0
            ps = m_price.group(1).replace("$", "").strip()
            if ps.endswith("M"):
                price = int(float(ps[:-1]) * 1_000_000)
            elif ps.endswith("K"):
                price = int(float(ps[:-1]) * 1000)
            else:
                continue
            if kind == "售" and not (size > 400 and price < 4_200_000):
                continue
            if kind == "租" and not (400 <= size <= 1200 and price <= 20000):
                continue
            ref = m_ref.group(1) if m_ref else m_id.group(1)
            extra = m_size.group(1).replace("&#39;", "'").strip()
            out.append({
                "t": f"梅窩村屋（四季 {ref}）",
                "d": f"四季物業 {ref} · {extra}",
                "p": price,
                "pl": (f"${price/10000:g}萬" if kind == "售" else f"${price:,}/月"),
                "s": size, "r": 0, "b": 0,
                "src": "四季物業", "k": kind, "v": 1,
                "u": f"https://fourseasonspropertyltd.com/index.php?c=msg&id={m_id.group(1)}&",
            })
        time.sleep(1)
    return out


# House730 blocks scrapers (403); verified-current listings found via search
# are seeded manually and kept by the keep-previous logic on reruns.
MANUAL = [{
    "t": "梅窩鹿地塘村地下", "d": "House730 · 鹿地塘村 700呎地下 3房1廁 門前平台（放盤到期 2027-01-18）",
    "p": 13000, "pl": "$13,000/月", "s": 700, "r": 3, "b": 1,
    "src": "House730", "k": "租", "v": 1,
    "u": "https://www.house730.com/rent-property-9366000/%E5%A4%A7%E5%B6%BC%E5%B1%B1-%E5%A4%A7%E5%B6%BC%E5%B1%B1%E6%A2%85%E7%AA%A9/",
}]

MANUAL += [{'t': '梅窩大地塘村地下', 'd': '範梁地產櫥窗相片 2026-12-29 · 地下單位 3房 獨家代理', 'p': 3500000, 'pl': '$350萬', 's': 700, 'r': 3, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-1'}, {'t': '梅窩白銀鄉村', 'd': '範梁地產櫥窗相片 2026-12-29 · 1/F連露台 2房', 'p': 1680000, 'pl': '$168萬', 's': 440, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-2'}, {'t': '梅窩銀寶大廈', 'd': '範梁地產櫥窗相片 2026-12-29 · 542呎+268呎平台 2房', 'p': 4500000, 'pl': '$450萬', 's': 542, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-3'}, {'t': '梅窩白銀鄉村', 'd': '範梁地產櫥窗相片 2026-12-29 · 1/F連露台 3房', 'p': 2700000, 'pl': '$270萬', 's': 700, 'r': 3, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-4'}, {'t': '梅窩銀寶大廈', 'd': '範梁地產櫥窗相片 2026-12-29 · 2房2廁 連278呎天台', 'p': 4800000, 'pl': '$480萬', 's': 542, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-5'}, {'t': '梅窩鹿地塘村', 'd': '範梁地產櫥窗相片 2026-12-29 · 1/F連露台 3房', 'p': 2600000, 'pl': '$260萬', 's': 600, 'r': 3, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-6'}, {'t': '梅窩新龍圍村', 'd': '範梁地產櫥窗相片 2026-12-29 · 1/F連露台 2房', 'p': 4100000, 'pl': '$410萬', 's': 700, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-7'}, {'t': '梅窩白銀鄉村', 'd': '範梁地產櫥窗相片 2026-12-29 · 1/F連露台 2房', 'p': 1980000, 'pl': '$198萬', 's': 400, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 0, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-8'}, {'t': '梅窩鹿地塘村', 'd': '範梁地產櫥窗相片 2026-12-29 · 2/F連天台 3房 連租約', 'p': 4380000, 'pl': '$438萬', 's': 700, 'r': 3, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-9'}, {'t': '梅窩海景大廈', 'd': '範梁地產櫥窗相片 2026-12-29 · 3房 實用402呎', 'p': 4500000, 'pl': '$450萬', 's': 402, 'r': 3, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-10'}, {'t': '梅窩海景大廈', 'd': '範梁地產櫥窗相片 2026-12-29 · 403呎+279呎天台 2房', 'p': 4000000, 'pl': '$400萬', 's': 403, 'r': 2, 'b': 0, 'src': '範梁地產櫥窗', 'k': '售', 'v': 1, 'u': 'https://lt1634.github.io/Mui-wo-house/#findley-photo-11'}]

MANUAL += [{'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸1期5座高層 2房1浴 實用492呎', 'p': 19500, 'pl': '$19,500/月', 's': 492, 'r': 2, 'b': 1, 'src': '28Hse', 'k': '租', 'v': 1, 'a': '東涌', 'u': 'https://www.28hse.com/rent/apartment/property-4153070', 'e': '藍天海岸'}, {'t': '東涌藍天海岸', 'd': '28Hse · 第4期水藍天岸6座中層F室 2房 實用549呎', 'p': 21000, 'pl': '$21,000/月', 's': 549, 'r': 2, 'b': 1, 'src': '28Hse', 'k': '租', 'v': 1, 'a': '東涌', 'u': 'https://www.28hse.com/rent/apartment/a170/dg61/di61-116', 'e': '藍天海岸'}, {'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸第1期6座中層 2房1浴 實用490呎', 'p': 6300000, 'pl': '$630萬', 's': 490, 'r': 2, 'b': 1, 'src': '28Hse', 'k': '售', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.28hse.com/buy/apartment/property-4124864'}, {'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸第1期6座中層H室 2房1浴 實用490呎', 'p': 6500000, 'pl': '$650萬', 's': 490, 'r': 2, 'b': 1, 'src': '28Hse', 'k': '售', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.28hse.com/buy/apartment/property-4131272'}, {'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸第1期3座低層 3房2浴 實用792呎', 'p': 8300000, 'pl': '$830萬', 's': 792, 'r': 3, 'b': 2, 'src': '28Hse', 'k': '售', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.28hse.com/buy/apartment/property-3343820'}, {'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸第1期5座中層 3房 實用874呎', 'p': 9280000, 'pl': '$928萬', 's': 874, 'r': 3, 'b': 0, 'src': '28Hse', 'k': '售', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.28hse.com/buy/apartment/property-4061164'}, {'t': '東涌藍天海岸', 'd': '28Hse · 藍天海岸第1期1座中層G室 1房 實用399呎 連傢俬電器', 'p': 15000, 'pl': '$15,000/月', 's': 399, 'r': 1, 'b': 1, 'src': '28Hse', 'k': '租', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.28hse.com/rent/apartment/property-4128003'}, {'t': '東涌藍天海岸', 'd': 'Squarefoot · 藍天海岸第3期影岸‧紅8座高層H室 2房1浴 實用539呎', 'p': 19800, 'pl': '$19,800/月', 's': 539, 'r': 2, 'b': 1, 'src': 'Squarefoot', 'k': '租', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.squarefoot.com.hk/rent/apartment/property-106455'}, {'t': '東涌藍天海岸', 'd': 'Squarefoot · 藍天海岸第1期3座低層 3房2浴 實用874呎', 'p': 25000, 'pl': '$25,000/月', 's': 874, 'r': 3, 'b': 2, 'src': 'Squarefoot', 'k': '租', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.squarefoot.com.hk/cn/rent/apartment/property-106402'}, {'t': '東涌藍天海岸', 'd': 'Squarefoot · 藍天海岸第4期水藍‧天岸5座高層 3房2浴 實用749呎', 'p': 27800, 'pl': '$27,800/月', 's': 749, 'r': 3, 'b': 2, 'src': 'Squarefoot', 'k': '租', 'v': 1, 'a': '東涌', 'e': '藍天海岸', 'u': 'https://www.squarefoot.com.hk/rent/apartment/property-107035'}]

def dedupe(items):
    seen, out = set(), []
    for x in items:
        key = (x["p"], x["s"], x["k"])
        if key in seen:
            x = dict(x, d=x["d"] + "（疑似重複）")
        seen.add(key)
        out.append(x)
    return out


def main():
    prev = []
    if DATA.exists():
        prev = json.loads(DATA.read_text(encoding="utf-8")).get("listings", [])
    prev_by_url = {x["u"]: x for x in prev}
    fresh, ok_sources = [], set()
    for src, kind, url, area in SOURCES:
        try:
            items = parse_source(src, kind, fetch(url), area)
        except Exception as e:  # keep old data for this source
            print(f"[warn] {src} {kind} fetch failed: {e}", file=sys.stderr)
            items = []
        print(f"{src} {area} {kind}: {len(items)} listings")
        if items:
            ok_sources.add((src, kind))
            fresh.extend(items)
        time.sleep(2)  # polite rate
    for kind in ("售", "租"):
        items = parse_four_seasons(kind)
        print(f"四季物業 {kind}: {len(items)} listings")
        if items:
            ok_sources.add(("四季物業", kind))
            fresh.extend(items)
    fresh.extend(MANUAL)
    ok_sources.add(("House730", "租"))
    ok_sources.add(("範梁地產櫥窗", "售"))
    # keep previous listings from sources that failed / returned nothing
    kept = [x for x in prev
            if (x["src"].split(" ·")[0], x["k"]) not in ok_sources
            and not any(x["u"] == f["u"] for f in fresh)]
    for x in fresh + kept:
        x.setdefault("a", "梅窩")
    def _ok(x):
        if x.get("e") == "藍天海岸" or "藍天海岸" in x["t"] + x["d"]:
            x["e"] = "藍天海岸"
            return x["s"] > 350 and x["p"] <= (10_000_000 if x["k"] == "售" else 30000)
        if x["k"] != "售":
            return x.get("a") != "東涌" or (x["s"] > 350 and x["p"] <= 25000)
        return (x["p"] <= 6_500_000 and x["s"] > 350) if x.get("a") == "東涌" else (x["p"] < 4_200_000 and x["s"] > 400)
    merged = dedupe([x for x in fresh + kept if _ok(x)])
    for x in merged:
        old = prev_by_url.get(x["u"])
        x["first_seen"] = old.get("first_seen", TODAY) if old else TODAY
        x["is_new"] = x["first_seen"] == TODAY and bool(prev)
        x["price_changed"] = bool(old and old["p"] != x["p"])
        if x["price_changed"]:
            x["prev_price"] = old["p"]
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(
        {"updated": TODAY, "listings": merged}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"total {len(merged)} (new {sum(x['is_new'] for x in merged)}, "
          f"price-changed {sum(x['price_changed'] for x in merged)})")


if __name__ == "__main__":
    main()
