#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Google 透明報告掃描（Playwright）

吃 env BD_DOMAINS（一行一網域）→ 輸出 transparency_scan.csv
輸出欄位 domain, ads_count, advertiser, verified, status, snippet, checked_at
判讀：0=沒投 / 1-5=小額 / 6-20=常態 / 21+=大額
"""
import os
import sys
import re
import csv
import time
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TPL = "https://adstransparency.google.com/?region=TW&domain={}"


def parse_page(txt):
    """回傳 (廣告數, 廣告主, 是否已驗證)。抓不到廣告數回 None。"""
    m = re.search(r"(\d[\d,]*)\s*則廣告", txt)
    n = int(m.group(1).replace(",", "")) if m else None
    verified = "已驗證" in txt
    adv = ""
    lines = [s.strip() for s in txt.splitlines() if s.strip()]
    for i, line in enumerate(lines):
        if line == "已驗證" and i > 0:
            cand = lines[i - 1]
            if 1 < len(cand) < 60:
                adv = cand
                break
    return n, adv, verified


def load_domains():
    raw = os.environ.get("BD_DOMAINS", "")
    doms = [ln.strip() for ln in raw.splitlines()
            if ln.strip() and not ln.strip().startswith("#")]
    if not doms and len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        doms = [ln.strip() for ln in open(sys.argv[1], encoding="utf-8")
                if ln.strip() and not ln.strip().startswith("#")]
    return doms


def main():
    domains = load_domains()
    out = sys.argv[2] if len(sys.argv) > 2 else "transparency_scan.csv"
    wait_ms = int(os.environ.get("WAIT_MS", "4500"))
    print(f"待查 {len(domains)} 個網域 → {out}", flush=True)
    if not domains:
        print("BD_DOMAINS 是空的，直接結束", flush=True)
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = browser.new_context(user_agent=UA, locale="zh-TW")
        page = ctx.new_page()
        with open(out, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["domain", "ads_count", "advertiser", "verified",
                        "status", "snippet", "checked_at"])
            for i, d in enumerate(domains, 1):
                status, n, adv, ver, snip = "ok", None, "", False, ""
                try:
                    page.goto(TPL.format(d), wait_until="domcontentloaded",
                              timeout=45000)
                    page.wait_for_timeout(wait_ms)
                    txt = page.inner_text("body")
                    n, adv, ver = parse_page(txt)
                    if n is None:
                        status = "no_parse"
                        snip = re.sub(r"\s+", " ", txt)[:180]
                except Exception as e:
                    status = "error:" + type(e).__name__
                w.writerow([d, "" if n is None else n, adv,
                            "Y" if ver else "", status, snip,
                            time.strftime("%Y-%m-%d %H:%M")])
                f.flush()
                print(f"[{i}/{len(domains)}] {d} → {n} 則 / {adv} ({status})",
                      flush=True)
                time.sleep(1.5)
        browser.close()

    try:
        rows = list(csv.DictReader(open(out, encoding="utf-8-sig")))
    except Exception:
        rows = []
    counts = []
    for r in rows:
        try:
            counts.append((r["domain"], int(r["ads_count"])))
        except Exception:
            pass
    counts.sort(key=lambda x: -x[1])
    with_ads = sum(1 for _, c in counts if c > 0)
    big = sum(1 for _, c in counts if c >= 21)
    top = "、".join(f"{d}({c})" for d, c in counts[:10])
    msg = (f"【Google 透明報告】{len(rows)} 個網域\n"
           f"有投 {with_ads} 家｜21+ 大額 {big} 家\n"
           f"Top：{top}")
    print(msg, flush=True)
    try:
        import tg_notify
        tg_notify.send_document(out, caption=msg)
    except Exception as e:
        print("TG err:", type(e).__name__, e)


if __name__ == "__main__":
    main()
