# 當沖達人｜每日自動抓取真實股價部署包

## 內含檔案
- `index.html`：遊戲主網頁（每日開啟時自動讀取一次 `data/daily_stages.json` 並快取在瀏覽器，同一天不會重複抓取）
- `data/daily_stages.json`：最新一個交易日的 5 檔真實台股 5 分鐘走勢（已預載 2026-12-24 真實資料）
- `scripts/fetch_daily.py`：自動從 Yahoo Finance 抓取台股前一交易日 5 分鐘盤中走勢、過濾單張 100 萬內股票、依振幅排序選出 5 檔關卡
- `.github/workflows/update_daily.yml`：GitHub Actions 排程（每週一至週五台灣時間 **14:05** 自動執行一次）

## 3 步免費上線（GitHub Pages）
1. 在 GitHub 建立一個新的 **Public** Repository（例如 `daytrade-master`）。
2. 解壓縮本壓縮檔，將裡面**所有檔案與資料夾**（含隱藏的 `.github` 資料夾）上傳到 Repo 根目錄。
3. 到 Repo 的 **Settings → Pages**，將 Source 設為 `Deploy from a branch`，Branch 選 `main` / `(root)` 按 **Save**。
   - 幾分鐘後就能在 `https://<你的帳號>.github.io/<專案名>/` 開玩，之後每個交易日 14:05 會自動更新為當天最新 5 檔股價！
