#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Meta 廣告檔案庫掃描（API token 版）

用招生語言關鍵字撈正在投廣告的粉專。
env：FB_AD_LIBRARY_TOKEN
關鍵字：data/meta_keywords.json（16 類）
輸出：meta_ads.csv（page_name,page_id,cats,hits,ad_count,sample_body,first_seen）
"""
import os
import sys
import csv
import json
import time
import random
import urllib.request
import urllib.parse
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = "v21.0"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def query(token, term, limit, pages=6):
    params = {
        "access_token": token,
        "search_terms": term,
        "search_type": "keyword_exact_phrase",
        "ad_reached_countries": '["TW"]',
        "ad_type": "ALL",
        "fields": "page_name,page_id,ad_creative_bodies,ad_delivery_start_time",
        "limit": "100",
    }
    url = f"https://graph.facebook.com/{VER}/ads_archive?" + urllib.parse.urlencode(params)
    out = []
    for _ in range(pages):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            print("  HTTP", e.code, e.read().decode()[:120])
            break
        except Exception as e:
            print("  ERR", type(e).__name__)
            break
        out.extend(d.get("data", []))
        nxt = (d.get("paging") or {}).get("next")
        if not nxt or len(out) >= limit:
            break
        url = nxt
        time.sleep(random.uniform(1.0, 3.0))
    return out[:limit]


def main():
    token = (os.environ.get("FB_AD_LIBRARY_TOKEN") or "").strip()
    if not token:
        print("找不到 FB_AD_LIBRARY_TOKEN")
        return 1
    out = sys.argv[1] if len(sys.argv) > 1 else "meta_ads.csv"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    kw = json.load(open(os.path.join(ROOT, "data", "meta_keywords.json"),
                        encoding="utf-8"))

    agg = {}
    total_terms = sum(len(v) for v in kw.values())
    done = 0
    for cat, terms in kw.items():
        for term in terms:
            done += 1
            rows = query(token, term, limit)
            print(f"[{done}/{total_terms}] {cat} / {term} → {len(rows)}",
                  flush=True)
            for r in rows:
                name = r.get("page_name") or ""
                if not name:
                    continue
                e = agg.setdefault(name, {
                    "page_name": name,
                    "page_id": r.get("page_id", ""),
                    "cats": set(),
                    "hits": set(),
                    "ad_count": 0,
                    "sample_body": "",
                    "first_seen": "",
                })
                e["cats"].add(cat)
                e["hits"].add(term)
                e["ad_count"] += 1
                body = (r.get("ad_creative_bodies") or [""])[0].replace("\n", " ")[:120]
                if body and not e["sample_body"]:
                    e["sample_body"] = body
                d = r.get("ad_delivery_start_time") or ""
                if d and (not e["first_seen"] or d < e["first_seen"]):
                    e["first_seen"] = d
            # 模擬真人：每詞之間隨機 5–20 秒；每 15 詞長休 60–180 秒
            if done % 15 == 0 and done < total_terms:
                pause = random.uniform(60, 180)
                print(f"  長休 {pause:.0f}s ...", flush=True)
                time.sleep(pause)
            else:
                time.sleep(random.uniform(10, 30))

    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["page_name", "page_id", "cats", "hits", "ad_count",
                    "sample_body", "first_seen"])
        for e in sorted(agg.values(), key=lambda x: -x["ad_count"]):
            w.writerow([e["page_name"], e["page_id"],
                        "/".join(sorted(e["cats"])),
                        "/".join(sorted(e["hits"])), e["ad_count"],
                        e["sample_body"], e["first_seen"]])
    print(f"完成：{len(agg)} 個粉專 → {out}", flush=True)

    top = sorted(agg.values(), key=lambda x: -x["ad_count"])[:10]
    top_txt = "、".join(f"{e['page_name']}({e['ad_count']})" for e in top)
    msg = (f"【Meta 廣告庫】{done} 個關鍵字\n"
           f"命中 {len(agg)} 個粉專\nTop：{top_txt}")
    print(msg, flush=True)
    try:
        import tg_notify
        tg_notify.send_document(out, caption=msg)
    except Exception as e:
        print("TG err:", type(e).__name__, e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
