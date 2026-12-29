#!/usr/bin/env python3
"""Mui Wo listings scraper: 28Hse + HomeSolutions + Spacious （千居）.

Public pages only, polite rate (one request per source page, daily).
Best-effort parsing: if a source yields nothing (layout change / block),
its previous listings are kept so the page never goes blank.
Criteria: Mui Wo only; village house 700 sq ft ideal; buy < HK$10M and
> 400 sq ft; exclude Home Ownership Scheme （居屋） and land （土地）.
Near-misses are kept with v=0, matching the original page behaviour.
"""
import json, re, sys, time, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "listings.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; mui-wo-listings/1.0; personal use)"}
TODAY = date.today().isoformat()

SOURCES = [
    ("28Hse", "售", "https://www.28hse.com/buy/a170/dg62"),
    ("28Hse", "租", "https://www.28hse.com/rent/a170/dg62"),
    ("HomeSolutions", None, "https://homesolutions.hk/?s=Mui+Wo&post_type=property-listing"),
    ("Spacious · 千居", "租",
     "https://www.spacious.hk/zh-tw/%E9%A6%99%E6%B8%AF/n/137-%E6%A2%85%E7%AA%A9/%E7%A7%9F%E5%B1%8B"),
    ("Spacious · 千居", "售",
     "https://www.spacious.hk/zh-tw/%E9%A6%99%E6%B8%AF/n/137-%E6%A2%85%E7%AA%A9/%E8%B2%B7%E5%B1%8B"),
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


def parse_source(src, kind, html):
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
        if "梅窩" not in window and "Mui Wo" not in window and src != "HomeSolutions":
            continue
        if "居屋" in window or "土地" in window:
            continue
        price = parse_price(window, kind)
        area = re.search(r"(?:實用面積[:：]?\s*|建築面積[:：]?\s*|實用\s*|建築\s*)([\d,]{3,6})\s*呎", window) \
            or re.search(r"([\d,]{3,6})\s*(?:Sq Ft|sqft|呎)", window)
        rooms = re.search(r"(\d)\s*(?:房|Bedroom)", window)
        baths = re.search(r"(\d)\s*(?:浴室|Bathroom)", window)
        title = re.search(r"(梅窩[^\s|]{0,12}|橫塘|鹿地塘|大地塘村|銀河灣畔|海灣樓|卓濤軒)", window)
        k = kind or ("租" if price and price < 100000 else "售")
        if not price or not area:
            continue
        size = int(area.group(1).replace(",", ""))
        if k == "售" and (price >= 10_000_000 or size <= 400):
            v = 0
        else:
            v = 1
        out.append({
            "t": title.group(1) if title else "梅窩盤源",
            "d": window[:80].strip(),
            "p": price,
            "pl": (f"${price/10000:g}萬" if k == "售" else f"${price:,}/月"),
            "s": size,
            "r": int(rooms.group(1)) if rooms else 0,
            "b": int(baths.group(1)) if baths else 0,
            "src": src, "k": k, "v": v, "u": url,
        })
    return out


def dedupe(items):
    seen, out = set(), []
    for x in items:
        key = (re.sub(r"\s", "", x["t"]), x["p"], x["s"], x["k"])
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
    for src, kind, url in SOURCES:
        try:
            items = parse_source(src, kind, fetch(url))
        except Exception as e:  # keep old data for this source
            print(f"[warn] {src} {kind} fetch failed: {e}", file=sys.stderr)
            items = []
        print(f"{src} {kind}: {len(items)} listings")
        if items:
            ok_sources.add((src, kind))
            fresh.extend(items)
        time.sleep(2)  # polite rate
    # keep previous listings from sources that failed / returned nothing
    kept = [x for x in prev
            if (x["src"].split(" ·")[0], x["k"]) not in ok_sources
            and not any(x["u"] == f["u"] for f in fresh)]
    merged = dedupe(fresh + kept)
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
