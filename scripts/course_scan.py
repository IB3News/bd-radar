#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新招生頁掃描（DuckDuckGo lite）— BD 掃描農場（每週）

讀 data/course_keywords.json（30 詞）→ 每詞加「課程」查 DDG lite。
間隔 20 秒（實測 2.5 秒會限流、20 秒全通）；連續 3 次 0 筆＝限流，提早停。
輸出：course_scan.csv（keyword,title,url,is_new,checked_at）
      state/course_seen.txt（已見過 URL，一行一個）
"""
import os
import sys
import csv
import json
import time
import re
import datetime
import urllib.request
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STATE = os.path.join(ROOT, "state")
SEEN_PATH = os.path.join(STATE, "course_seen.txt")
OUT = os.path.join(os.getcwd(), "course_scan.csv")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

RESULT_RE_1 = re.compile(
    r'<a[^>]*class=["\']result-link["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    re.S)
RESULT_RE_2 = re.compile(
    r'<a[^>]*href=["\']([^"\']+)["\'][^>]*class=["\']result-link["\'][^>]*>(.*?)</a>',
    re.S)


def fetch(url, tries=2, timeout=40):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            print(f"  fetch fail ({type(e).__name__}: {str(e)[:120]})", flush=True)
            time.sleep(2 + 2 * attempt)
    return None


def _clean_html(s):
    return re.sub(r"<[^>]+>", "", s).strip()


def ddg(q):
    url = "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(q)
    raw = fetch(url)
    if not raw:
        return []
    t = raw.decode("utf-8", "ignore")
    seen = set()
    out = []
    for rx in (RESULT_RE_1, RESULT_RE_2):
        for m in rx.finditer(t):
            href = m.group(1).strip()
            title = _clean_html(m.group(2))
            if "uddg=" in href:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = qs.get("uddg", [href])[0]
            if href.startswith("//"):
                href = "https:" + href
            if not href.startswith("http") or href in seen:
                continue
            seen.add(href)
            out.append({"title": title, "url": href})
    return out


def load_seen():
    if not os.path.exists(SEEN_PATH):
        return set()
    with open(SEEN_PATH, encoding="utf-8") as f:
        return {ln.strip() for ln in f if ln.strip()}


def main():
    kws = json.load(open(os.path.join(DATA, "course_keywords.json"), encoding="utf-8"))
    print(f"course keywords: {len(kws)}", flush=True)

    rows = []
    zero = 0
    for i, kw in enumerate(kws, 1):
        r = ddg(kw + " 課程")
        print(f"  DDG [{i}/{len(kws)}] {kw} → {len(r)}", flush=True)
        for x in r:
            rows.append({"kw": kw, "title": x["title"], "url": x["url"]})
        if not r:
            zero += 1
            if zero >= 3:
                print("  DDG 連續 3 次 0 筆（限流）→ 提早停", flush=True)
                break
        else:
            zero = 0
        time.sleep(20)

    # dedupe
    seen_urls = set()
    ded = []
    for r in rows:
        if r["url"] in seen_urls:
            continue
        seen_urls.add(r["url"])
        ded.append(r)

    seen = load_seen()
    today = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")
    for r in ded:
        r["is_new"] = "Y" if r["url"] not in seen else ""
    new = [r for r in ded if r["is_new"]]

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["keyword", "title", "url", "is_new", "checked_at"])
        for r in ded:
            w.writerow([r["kw"], r["title"], r["url"], r["is_new"], today])

    os.makedirs(STATE, exist_ok=True)
    if new:
        with open(SEEN_PATH, "a", encoding="utf-8") as f:
            for r in new:
                f.write(r["url"] + "\n")

    print(f"course scan done: total={len(ded)} new={len(new)}", flush=True)
    try:
        import tg_notify
        from collections import Counter
        k = Counter(r["kw"] for r in new)
        top = "、".join(f"{a}({b})" for a, b in k.most_common(8))
        msg = (f"【新招生頁】{len(kws)} 詞 → {len(ded)} 則（新 {len(new)}）\n"
               + (top + "\n" if top else "")
               + "\n（BD 掃描農場・每週一）")
        tg_notify.send_document(OUT, caption=msg)
    except Exception as e:
        print("TG err:", type(e).__name__, e)


if __name__ == "__main__":
    main()
