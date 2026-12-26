#!/usr/bin/env python3
"""自動從臺灣50與臺灣中型100成分股中隨機挑選 5 檔前一交易日台股 5 分鐘盤中走勢，
排除單張超過 95 萬元之高價股後，依實際振幅由低至高排入第 1～5 關寫入 data/daily_stages.json。"""
import json
import os
import random
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import yfinance as yf
from bs4 import BeautifulSoup

# 臺灣50 / 臺灣中型100 成分股公開清單頁面
INDEX_URLS = [
    "https://pchome.megatime.com.tw/group/mkt5/cidE002.html",  # 臺灣50成分股
    "https://pchome.megatime.com.tw/group/mkt5/cidE003.html",  # 臺灣中型100成分股
]

# 若網頁改版或連線失敗時的備用清單
FALLBACK_CANDIDATES = {
    "2609": "陽明",
    "2603": "長榮",
    "2615": "萬海",
    "0050": "元大台灣50",
    "2317": "鴻海",
    "2382": "廣達",
    "3231": "緯創",
    "2356": "英業達",
    "2881": "富邦金",
    "2882": "國泰金",
    "2891": "中信金",
    "2886": "兆豐金",
    "2303": "聯電",
    "2409": "友達",
    "3481": "群創",
    "2618": "長榮航",
    "2610": "華航",
    "1605": "華新",
    "1216": "統一",
    "2412": "中華電",
}

STAGE_CONFIGS = [
    {"desc": "第 1 關｜新手熱身（真實股價）", "stars": "★☆☆☆☆", "targetB": 0.05, "targetA": 0.15, "targetS": 0.3, "bonusA": 5000, "bonusS": 15000},
    {"desc": "第 2 關｜權值波動（真實股價）", "stars": "★★☆☆☆", "targetB": 0.15, "targetA": 0.35, "targetS": 0.6, "bonusA": 10000, "bonusS": 25000},
    {"desc": "第 3 關｜題材急拉（真實股價）", "stars": "★★★☆☆", "targetB": 0.25, "targetA": 0.55, "targetS": 1.0, "bonusA": 20000, "bonusS": 45000},
    {"desc": "第 4 關｜熱門震盪（真實股價）", "stars": "★★★★☆", "targetB": 0.35, "targetA": 0.8, "targetS": 1.5, "bonusA": 35000, "bonusS": 75000},
    {"desc": "第 5 關｜魔王洗盤（真實股價）", "stars": "★★★★★", "targetB": 0.45, "targetA": 1.1, "targetS": 2.0, "bonusA": 60000, "bonusS": 120000},
]

OUT_PATH = os.path.join("data", "daily_stages.json")


def round_tw_tick(price: float) -> float:
    if price >= 1000:
        return round(price / 5) * 5
    if price >= 500:
        return round(price)
    if price >= 100:
        return round(price * 2) / 2
    if price >= 50:
        return round(price, 1)
    return round(round(price * 20) / 20, 2)


def load_candidates() -> dict[str, str]:
    """抓取臺灣50與臺灣中型100成分股（約 150 檔）；失敗時退回備用清單。"""
    headers = {"User-Agent": "Mozilla/5.0"}
    pool: dict[str, str] = {}

    for url in INDEX_URLS:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            soup = BeautifulSoup(resp.text, "html.parser")

            # 方式 1：優先抓個股連結 /stock/sidXXXX.html
            for a in soup.select('a[href*="/stock/sid"]'):
                m = re.search(r"sid(\d{4})\.html", a.get("href", ""))
                name = a.get_text(strip=True)
                if m and name and name != "新聞" and not name.isdigit():
                    pool[m.group(1)] = name.rstrip(".")

            # 方式 2：若頁面結構不同，退回純文字規則比對「股名 代號」
            if len(pool) < 40:
                text = soup.get_text(" ", strip=True)
                for name, sym in re.findall(r"([^\s\d]+)\s+(\d{4})\.?", text):
                    if name not in ("新聞", "成交張"):
                        pool[sym] = name.rstrip(".")
        except Exception as exc:
            print(f"Warn: failed to fetch {url}: {exc}")

    if len(pool) >= 50:
        print(f"Loaded {len(pool)} constituents from TW50 + Mid100.")
        return pool

    print(f"Fallback to built-in list ({len(FALLBACK_CANDIDATES)} stocks).")
    return dict(FALLBACK_CANDIDATES)


def main():
    tz = ZoneInfo("Asia/Taipei")
    collected = []
    latest_date = None

    # 隨機打亂臺灣50 + 臺灣中型100名單
    items = list(load_candidates().items())
    random.shuffle(items)

    for sym, name in items:
        ticker = f"{sym}.TW"
        try:
            tk = yf.Ticker(ticker)
            df = tk.history(period="5d", interval="5m", auto_adjust=False)
            if df is None or df.empty:
                continue
            df.index = df.index.tz_convert(tz)
            dates = sorted(set(df.index.date))
            if not dates:
                continue
            target_day = dates[-1]
            day_df = df[df.index.date == target_day]
            if len(day_df) < 20:
                continue

            # 排除單張超過 100 萬元的高價股（保留本金 100 萬元可下單）
            last_price = float(day_df["Close"].iloc[-1])
            if last_price * 1000 > 950000:
                continue

            prev_days = [d for d in dates if d < target_day]
            if prev_days:
                last_close = float(df[df.index.date == prev_days[-1]]["Close"].iloc[-1])
            else:
                last_close = float(day_df["Open"].iloc[0])

            prices = [round_tw_tick(float(p)) for p in day_df["Close"].tolist()]
            times = [ts.strftime("%H:%M") for ts in day_df.index]
            hi, lo = max(prices), min(prices)
            amp = ((hi - lo) / max(0.01, last_close)) * 100
            vol_lots = int(round(day_df["Volume"].sum() / 1000))

            day_str = target_day.isoformat()
            if latest_date is None or day_str > latest_date:
                latest_date = day_str

            collected.append({
                "tradeDate": day_str,
                "symbol": sym,
                "name": name,
                "lastClose": round_tw_tick(last_close),
                "open": round_tw_tick(float(day_df["Open"].iloc[0])),
                "high": hi,
                "low": lo,
                "volumeLots": vol_lots,
                "amp": amp,
                "times": times,
                "prices": prices,
            })

            # 湊滿 5 檔最新交易日個股就提前結束，節省 GitHub Actions 執行時間
            same_day_now = [c for c in collected if c["tradeDate"] == latest_date]
            if len(same_day_now) >= 5:
                break
        except Exception as exc:
            print(f"Skip {sym}: {exc}")

    # 只保留最新交易日且筆數足夠的個股
    same_day = [c for c in collected if c["tradeDate"] == latest_date]
    if len(same_day) < 5:
        print(f"Not enough stocks for {latest_date} (found {len(same_day)}). Keeping existing JSON.")
        return

    # 已是隨機挑出的 5 檔，僅依振幅由低到高排入第 1～5 關
    picked = sorted(same_day[:5], key=lambda x: x["amp"])

    # 統一以第一檔時間軸作為標準（補齊長度）
    ref_times = max((p["times"] for p in picked), key=len)
    stages = []
    for idx, (item, cfg) in enumerate(zip(picked, STAGE_CONFIGS)):
        t_map = dict(zip(item["times"], item["prices"]))
        aligned = []
        last_val = item["open"]
        for tm in ref_times:
            if tm in t_map:
                last_val = t_map[tm]
            aligned.append(last_val)
        stages.append({
            "stage": idx + 1,
            "symbol": item["symbol"],
            "name": item["name"],
            "desc": cfg["desc"],
            "volStars": f"{cfg['stars']}（振幅 {item['amp']:.2f}%）",
            "lastClose": item["lastClose"],
            "open": item["open"],
            "high": max(aligned),
            "low": min(aligned),
            "volumeLots": item["volumeLots"],
            "targetB": cfg["targetB"],
            "targetA": cfg["targetA"],
            "targetS": cfg["targetS"],
            "bonusA": cfg["bonusA"],
            "bonusS": cfg["bonusS"],
            "prices": aligned,
        })

    # 若與現有 JSON 交易日相同則跳過覆寫（一天只更新一次）
    if os.path.exists(OUT_PATH):
        try:
            old = json.load(open(OUT_PATH, encoding="utf-8"))
            if old.get("tradeDate") == latest_date:
                print(f"Already up to date for {latest_date}. Skip write.")
                return
        except Exception:
            pass

    os.makedirs("data", exist_ok=True)
    out = {
        "tradeDate": latest_date,
        "updatedAt": datetime.now(tz).isoformat(timespec="seconds"),
        "timestamps": ref_times,
        "stages": stages,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"Updated {OUT_PATH} for {latest_date} with {[s['symbol'] for s in stages]}")


if __name__ == "__main__":
    main()
