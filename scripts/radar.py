#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IB³ 媒體選題雷達（Google News 關鍵字全網監測）

用法：
    python scripts/radar.py daily
    python scripts/radar.py backfill 30

資料源：Google News RSS（新聞關鍵字，when:Nd）

輸出：
    reports/radar/<date>.md（每日）／reports/radar/backfill_<date>.md（回溯）
    state/radar_seen.txt（已見過的 URL，一行一個）
    data/radar_items.csv（累積所有找到的東西）
"""
import os
import sys
import csv
import json
import time
import datetime
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STATE = os.path.join(ROOT, "state")
REPORTS = os.path.join(ROOT, "reports", "radar")
SEEN_PATH = os.path.join(STATE, "radar_seen.txt")
ITEMS_PATH = os.path.join(DATA, "radar_items.csv")
REPO = "IB3News/bd-radar"
BASE_URL = f"https://github.com/{REPO}/blob/main"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TZ8 = datetime.timezone(datetime.timedelta(hours=8))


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


def _norm_date(s):
    try:
        return parsedate_to_datetime(s).astimezone(TZ8).strftime("%Y-%m-%d")
    except Exception:
        return ""


def gnews(q, days):
    """Google News RSS 搜尋 → list[dict]"""
    query = urllib.parse.quote(f"{q} when:{days}d")
    url = f"https://news.google.com/rss/search?q={query}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    raw = fetch(url)
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except Exception:
        return []
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not link:
            continue
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
        if source and title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()
        out.append({
            "kind": "news",
            "kw": q,
            "title": title,
            "url": link,
            "source": source,
            "date": _norm_date(it.findtext("pubDate") or ""),
        })
    return out


def load_seen():
    if not os.path.exists(SEEN_PATH):
        return set()
    with open(SEEN_PATH, encoding="utf-8") as f:
        return {ln.strip() for ln in f if ln.strip()}


def append_seen(urls):
    os.makedirs(STATE, exist_ok=True)
    with open(SEEN_PATH, "a", encoding="utf-8") as f:
        for u in urls:
            f.write(u + "\n")


def append_items(rows, today):
    new_file = not os.path.exists(ITEMS_PATH)
    os.makedirs(DATA, exist_ok=True)
    with open(ITEMS_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["first_seen", "kind", "keyword", "source",
                        "date", "title", "url"])
        for r in rows:
            w.writerow([today, r["kind"], r["kw"], r["source"],
                        r["date"], r["title"], r["url"]])


def build_daily_report(today, new):
    lines = [f"# 媒體選題雷達 — {today}", ""]
    if not new:
        lines.append("（今天沒有新增）")
        return "\n".join(lines) + "\n"
    lines.append(f"## 媒體新題（新增 {len(new)}）")
    lines.append("")
    for r in new:
        lines.append(f"- [{r['title']}]({r['url']}) — {r['source']} — {r['kw']}")
    return "\n".join(lines) + "\n"


def build_backfill_report(today, days, items):
    src = Counter(r["source"] for r in items if r["source"])
    kws = Counter(r["kw"] for r in items)
    lines = [f"# 媒體選題地圖 v1 — 回溯 {days} 天（至 {today}）", "",
             f"共 {len(items)} 則", "",
             "## 出現最多的來源 top 30", ""]
    for name, c in src.most_common(30):
        lines.append(f"- {name}：{c} 則")
    lines.append("")
    lines.append("## 出現最多的關鍵字 top 30")
    for name, c in kws.most_common(30):
        lines.append(f"- {name}：{c} 則")
    lines.append("")
    lines.append("## 最新 50 則（依日期）")
    for r in sorted([x for x in items if x.get("date")],
                    key=lambda x: x["date"], reverse=True)[:50]:
        lines.append(f"- [{r['title']}]({r['url']}) — {r['source']} — {r['kw']} — {r['date']}")
    return "\n".join(lines) + "\n"


def main():
    mode = (sys.argv[1].lower() if len(sys.argv) > 1 else "daily")
    if mode not in ("daily", "backfill"):
        mode = "daily"
    if mode == "backfill":
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    else:
        days = 1

    now = datetime.datetime.now(TZ8)
    today = now.strftime("%Y-%m-%d")

    cfg = json.load(open(os.path.join(DATA, "keywords.json"), encoding="utf-8"))
    news_q = list(cfg.get("news", [])) + list(cfg.get("peers", []))

    print(f"[{mode}] news_q={len(news_q)} days={days}", flush=True)

    found = []
    for i, kw in enumerate(news_q):
        r = gnews(kw, days)
        print(f"  GN [{i+1}/{len(news_q)}] {kw} → {len(r)}", flush=True)
        found.extend(r)
        time.sleep(0.5)

    seen = load_seen()
    new = []
    local = set()
    for r in found:
        u = r["url"]
        if u in seen or u in local:
            continue
        local.add(u)
        new.append(r)

    os.makedirs(REPORTS, exist_ok=True)

    if mode == "daily":
        text = build_daily_report(today, new)
        rel = f"reports/radar/{today}.md"
        with open(os.path.join(ROOT, rel), "w", encoding="utf-8") as f:
            f.write(text)
        append_items(new, today)
        append_seen([r["url"] for r in new])
        print(f"daily done: total={len(found)} new={len(new)}", flush=True)
        try:
            import tg_notify
            if new:
                head = f"【媒體選題雷達 {today[5:]}】新增 {len(new)} 則"
                body = "\n".join(f"・{r['title'][:60]}" for r in new[:12])
            else:
                head = f"【媒體選題雷達 {today[5:]}】今天沒有新增"
                body = ""
            tg_notify.send_message(head + "\n" + body +
                                   f"\n\n完整：{BASE_URL}/{rel}")
        except Exception as e:
            print("TG daily err:", type(e).__name__, e)
    else:
        text = build_backfill_report(today, days, new)
        rel = f"reports/radar/backfill_{today}.md"
        with open(os.path.join(ROOT, rel), "w", encoding="utf-8") as f:
            f.write(text)
        append_items(new, today)
        append_seen([r["url"] for r in new])
        print(f"backfill done: total={len(found)} new={len(new)}", flush=True)
        try:
            import tg_notify
            src = Counter(r["source"] for r in new if r["source"])
            top = "、".join(f"{n}({c})" for n, c in src.most_common(8))
            tg_notify.send_message(
                f"【媒體選題地圖 v1】回溯 {days} 天：{len(new)} 則\n"
                + (top + "\n" if top else "")
                + f"\n完整：{BASE_URL}/{rel}")
        except Exception as e:
            print("TG backfill err:", type(e).__name__, e)


if __name__ == "__main__":
    main()
