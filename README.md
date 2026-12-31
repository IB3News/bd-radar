# IB3News/bd-radar

IB³ NEWS 的兩支 GitHub Actions 產線（公開 repo → free standard runner）。

## 1. 媒體選題雷達 — `.github/workflows/radar.yml`

- 每天 08:15（台北）自動跑；也可以手動 `workflow_dispatch`。
- Google News RSS 關鍵字全網掃（53 詞）→ 今天誰寫了什麼題（媒體新題）。
- 只記「前幾天沒見過的」→ 狀態在 `state/radar_seen.txt`。
- 報告：`reports/radar/<日期>.md`；累積資料：`data/radar_items.csv`。
- 每日摘要發 Telegram。
- **回溯（選題地圖 v1）**：workflow_dispatch 填 `mode=backfill`、`days=30`。
- 詞庫：`data/keywords.json`（news＋peers）。

## 2. BD 掃描農場 — `.github/workflows/bd-scan.yml`

- 每週一 08:15（台北）跑；也可以手動。
- Google 透明報告（Playwright；網域 196 個 → secret `BD_DOMAINS`）
- Meta 廣告庫 API（`data/meta_keywords.json`）
- 新招生頁：DuckDuckGo lite（`data/course_keywords.json`，30 詞，每詞隔 20 秒）
- 結果 CSV 以 Telegram 檔案回傳，不落地 repo（只有 `state/course_seen.txt` 進 repo）。

## Secrets

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `FB_AD_LIBRARY_TOKEN`
- `BD_DOMAINS`（一行一個網域）

## 手動跑

Actions → 選 workflow → Run workflow。
