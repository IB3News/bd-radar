# IB3News/bd-radar

IB³ NEWS 的兩條 GitHub Actions 產線（公開 repo → free standard runner）。

## 1. 競品雷達 — `.github/workflows/radar.yml`

- 每天 08:15（台北）自動跑；也可以手動 `workflow_dispatch`。
- 關鍵字全網掃描：
  - **Google News RSS**（新聞關鍵字）→ 今天誰寫了什麼題（同類內容站）
  - **DuckDuckGo lite**（課程關鍵字，每日輪替 1/3 詞）→ 新冒出來的課程頁／品牌（客戶同行）
- 只記「前幾天沒見過的」→ 狀態在 `state/radar_seen.txt`。
- 報告：`reports/radar/<日期>.md`；累積資料：`data/radar_items.csv`。
- 每日摘要發 Telegram。
- **回溯（競品地圖 v1）**：workflow_dispatch 填 `mode=backfill`、`days=30`。

## 2. BD 掃描農場 — `.github/workflows/bd-scan.yml`

- 每週一 08:15（台北）跑；也可以手動。
- Google 透明報告（Playwright）＋ Meta 廣告庫 API。
- 網域名單從 secret `BD_DOMAINS` 進來（一行一個網域），token 從 secret 進來 → 都不進 repo。
- 結果 CSV 以 Telegram 檔案回傳，不落地 repo。

## Secrets

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `FB_AD_LIBRARY_TOKEN`
- `BD_DOMAINS`（一行一個網域）

## 手動跑

Actions → 選 workflow → Run workflow。
