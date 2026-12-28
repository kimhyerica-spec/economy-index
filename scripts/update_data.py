#!/usr/bin/env python3
"""
경제 지표 공포/탐욕 트래커 - 데이터 자동 갱신 스크립트
GitHub Actions가 매달 이 스크립트를 실행해서 index.html 안의 DATA를 최신 값으로 바꿉니다.

이 스크립트가 하는 일:
1. FRED(10년 금리, NFCI, VIX, 하이일드 스프레드) 공개 CSV를 받아온다
2. CNN Fear & Greed Index 공개 JSON을 받아온다
3. AAII 공식 페이지에서 이번 주 Bull/Bear 스프레드를 긁어온다
4. Cboe 공식 페이지에서 오늘자 Put/Call 비율을 긁어온다
5. FINRA 마진 통계 엑셀을 받아서 빚투(YoY%)를 계산한다
6. data/manual_history.json(과거 스크린샷 기록)과 합쳐서 월별 표를 만든다
7. index.html 안의 `const DATA = {...};` 부분만 새 값으로 바꿔서 저장한다

소스 하나가 실패해도 전체가 멈추지 않도록, 실패하면 그 항목만 이전 값을 그대로 쓴다.
"""
import json
import re
import csv
import io
import sys
from datetime import datetime, timezone
import calendar

import requests

REPO_ROOT = __file__.rsplit("/scripts/", 1)[0] if "/scripts/" in __file__ else "."
INDEX_HTML = f"{REPO_ROOT}/index.html"
MANUAL_HISTORY = f"{REPO_ROOT}/data/manual_history.json"

UA = "Mozilla/5.0 (compatible; market-tracker-bot/1.0)"
START_DATE = "2025-01-01"


def log(msg):
    print(f"[update_data] {msg}", file=sys.stderr)


# ---------- 1. 기존 index.html에서 현재 DATA 읽기 (실패 시 대비용 기본값) ----------
def load_existing_data():
    try:
        html = open(INDEX_HTML, encoding="utf-8").read()
        m = re.search(r"const DATA = (\{.*?\});\n", html)
        return html, json.loads(m.group(1))
    except Exception as e:
        log(f"기존 index.html 읽기 실패: {e}")
        return None, {"rows": [], "latest": {}, "fetched_at": ""}


# ---------- 2. FRED CSV ----------
def fetch_fred_series(series_id):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START_DATE}"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    reader = csv.reader(io.StringIO(r.text))
    next(reader)  # header
    out = []
    for row in reader:
        if len(row) < 2 or row[1] in ("", ".", "N/A"):
            continue
        out.append([row[0], float(row[1])])
    return out


# ---------- 3. CNN Fear & Greed ----------
def fetch_fear_greed():
    url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    r = requests.get(
        url,
        headers={"User-Agent": UA, "Referer": "https://www.cnn.com/markets/fear-and-greed"},
        timeout=30,
    )
    r.raise_for_status()
    d = r.json()
    score = d["fear_and_greed"]["score"]
    hist = [
        [datetime.utcfromtimestamp(p["x"] / 1000).strftime("%Y-%m-%d"), round(p["y"], 2)]
        for p in d["fear_and_greed_historical"]["data"]
    ]
    return score, hist


# ---------- 4. AAII Bull/Bear ----------
def fetch_aaii():
    url = "https://www.aaii.com/sentimentsurvey"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    text = r.text
    m_spread = re.search(r"Bull[\u2010-\u2015-]Bear Spread:\s*(-?\d+\.?\d*)\s*pp", text)
    m_week = re.search(r"Week ending ([A-Za-z]+ \d{1,2},\s*\d{4})", text)
    spread = float(m_spread.group(1)) if m_spread else None
    week = m_week.group(1) if m_week else None
    week_iso = None
    if week:
        try:
            week_iso = datetime.strptime(week.replace(",", ""), "%B %d %Y").strftime("%Y-%m-%d")
        except ValueError:
            week_iso = week
    return spread, week_iso


# ---------- 5. Cboe Put/Call ----------
def fetch_putcall():
    url = "https://www.cboe.com/markets/us/options/market-statistics/daily"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    text = re.sub(r"<[^>]+>", " ", r.text)  # 태그 제거해서 순수 텍스트로
    m = re.search(r"TOTAL PUT/CALL RATIO\s*[:|]?\s*(-?\d+\.\d+)", text, re.IGNORECASE)
    return float(m.group(1)) if m else None


# ---------- 6. FINRA 마진 부채 ----------
def fetch_margin_yoy():
    url = "https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(r.content), data_only=True)
    ws = wb["Customer Margin Balances"]
    rows = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        ym, debit = row[0], row[1]
        if ym is None or debit is None:
            continue
        rows.append((str(ym), float(debit)))
    rows.sort()
    d = dict(rows)
    yoy = {}
    for ym, val in rows:
        y, m = ym.split("-")
        prev_ym = f"{int(y) - 1}-{m}"
        if prev_ym in d:
            yoy[ym] = round((val - d[prev_ym]) / d[prev_ym] * 100, 2)
    return yoy  # {'2026-11': 12.06, ...}


# ---------- 월말 스냅샷 만들기 ----------
def last_on_or_before(series, target_date):
    best = None
    for d, v in series:
        if d <= target_date:
            best = (d, v)
        else:
            break
    return best


def month_range(start_ym, end_ym):
    y, m = map(int, start_ym.split("-"))
    ey, em = map(int, end_ym.split("-"))
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def build_rows(daily, margin_yoy, manual_history):
    now = datetime.now(timezone.utc)
    end_ym = f"{now.year:04d}-{now.month:02d}"
    rows = []
    for ym in month_range("2025-01", end_ym):
        y, m = map(int, ym.split("-"))
        last_day = calendar.monthrange(y, m)[1]
        target = f"{ym}-{last_day:02d}"
        row = {"ym": ym}
        for key in ["DGS10", "NFCI", "VIXCLS", "HY_OAS", "FearGreed"]:
            r = last_on_or_before(daily.get(key, []), target)
            row[key] = r[1] if r else None
        row["MarginYoY"] = margin_yoy.get(ym)
        if row["MarginYoY"] is None and margin_yoy:
            latest_margin_ym = max(margin_yoy.keys())
            if latest_margin_ym <= ym:
                row["MarginYoY"] = margin_yoy[latest_margin_ym]
                row["MarginYoY_note"] = f"{latest_margin_ym}(최신 발표) 값 사용"
        mh = manual_history.get(ym)
        if mh:
            row["AAII_spread"] = mh.get("AAII_spread")
            row["PutCall"] = mh.get("PutCall")
            suffix = "(스크린샷)" if mh.get("source") == "screenshot" else ""
            row["AAII_asof"] = f"{mh.get('asof_date', '')}{suffix}"
            row["PutCall_asof"] = f"{mh.get('asof_date', '')}{suffix}"
        else:
            row["AAII_spread"] = None
            row["PutCall"] = None
        if any(row.get(k) is not None for k in ["DGS10", "NFCI", "VIXCLS", "HY_OAS", "FearGreed", "MarginYoY", "AAII_spread", "PutCall"]):
            rows.append(row)
    return rows


def main():
    old_html, old_data = load_existing_data()
    old_rows_by_ym = {r["ym"]: r for r in old_data.get("rows", [])}
    old_latest = old_data.get("latest", {})

    # ---- 각 소스 수집 (실패하면 경고만 찍고 계속) ----
    daily = {}
    for series in ["DGS10", "NFCI", "VIXCLS"]:
        try:
            daily[series] = fetch_fred_series(series)
            log(f"FRED {series} OK ({len(daily[series])}건)")
        except Exception as e:
            log(f"FRED {series} 실패: {e}")
            daily[series] = []
    try:
        daily["HY_OAS"] = fetch_fred_series("BAMLH0A0HYM2")
        log(f"FRED HY_OAS OK ({len(daily['HY_OAS'])}건)")
    except Exception as e:
        log(f"FRED HY_OAS 실패: {e}")
        daily["HY_OAS"] = []

    fg_current, fg_hist = None, []
    try:
        fg_current, fg_hist = fetch_fear_greed()
        log(f"CNN Fear&Greed OK (현재 {fg_current})")
    except Exception as e:
        log(f"CNN Fear&Greed 실패: {e}")
        fg_current = old_latest.get("FearGreed_current")
    daily["FearGreed"] = fg_hist

    try:
        aaii_spread, aaii_week = fetch_aaii()
        log(f"AAII OK ({aaii_spread}pp, {aaii_week})")
    except Exception as e:
        log(f"AAII 실패: {e}")
        aaii_spread = old_latest.get("AAII_spread")
        aaii_week = old_latest.get("AAII_week_ending")

    try:
        putcall = fetch_putcall()
        log(f"Cboe Put/Call OK ({putcall})")
    except Exception as e:
        log(f"Cboe Put/Call 실패: {e}")
        putcall = old_latest.get("PutCall_total")

    try:
        margin_yoy = fetch_margin_yoy()
        log(f"FINRA margin OK ({len(margin_yoy)}개월)")
    except Exception as e:
        log(f"FINRA margin 실패: {e}")
        margin_yoy = {}

    # ---- 수동 기록(data/manual_history.json) 불러오고, 이번 달 값 추가 ----
    try:
        manual_history = json.load(open(MANUAL_HISTORY, encoding="utf-8"))
    except Exception:
        manual_history = {}

    now = datetime.now(timezone.utc)
    cur_ym = f"{now.year:04d}-{now.month:02d}"
    if aaii_spread is not None and putcall is not None:
        manual_history[cur_ym] = {
            "AAII_spread": aaii_spread,
            "PutCall": putcall,
            "asof_date": aaii_week or now.strftime("%Y-%m-%d"),
            "source": "live",
        }
        with open(MANUAL_HISTORY, "w", encoding="utf-8") as f:
            json.dump(manual_history, f, ensure_ascii=False, indent=2, sort_keys=True)
        log(f"manual_history.json에 {cur_ym} 기록 추가/갱신")

    rows = build_rows(daily, margin_yoy, manual_history)

    margin_latest_ym = max(margin_yoy.keys()) if margin_yoy else old_latest.get("Margin_yoy_latest", [None, None])[0]
    margin_latest_val = margin_yoy.get(margin_latest_ym) if margin_yoy else old_latest.get("Margin_yoy_latest", [None, None])[1]

    latest = {
        "date_fetched": now.strftime("%Y-%m-%d"),
        "DGS10": last_on_or_before(daily.get("DGS10", []), now.strftime("%Y-%m-%d")) or old_latest.get("DGS10"),
        "NFCI": last_on_or_before(daily.get("NFCI", []), now.strftime("%Y-%m-%d")) or old_latest.get("NFCI"),
        "VIXCLS": last_on_or_before(daily.get("VIXCLS", []), now.strftime("%Y-%m-%d")) or old_latest.get("VIXCLS"),
        "HY_OAS": last_on_or_before(daily.get("HY_OAS", []), now.strftime("%Y-%m-%d")) or old_latest.get("HY_OAS"),
        "FearGreed_current": fg_current,
        "FearGreed_rating": "fear" if (fg_current or 50) <= 44 else ("greed" if (fg_current or 50) >= 56 else "neutral"),
        "AAII_week_ending": aaii_week,
        "AAII_spread": aaii_spread,
        "PutCall_total": putcall,
        "PutCall_asof": f"{now.strftime('%Y-%m-%d')}(최근 거래일)",
        "Margin_yoy_latest": [margin_latest_ym, margin_latest_val],
    }

    new_data = {"rows": rows, "latest": latest, "fetched_at": now.strftime("%Y-%m-%d")}

    if old_html is None:
        log("index.html이 없어서 DATA만 출력합니다. index.html 템플릿을 레포에 올려주세요.")
        print(json.dumps(new_data, ensure_ascii=False))
        return

    new_html = re.sub(
        r"const DATA = \{.*?\};\n",
        "const DATA = " + json.dumps(new_data, ensure_ascii=False) + ";\n",
        old_html,
        count=1,
        flags=re.DOTALL,
    )
    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(new_html)
    log("index.html 갱신 완료")


if __name__ == "__main__":
    main()
