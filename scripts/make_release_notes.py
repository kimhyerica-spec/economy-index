"""
월간 데이터 갱신이 끝난 뒤, GitHub Release 본문(release_notes.md)을 만드는 스크립트.

- index.html 안의 DATA(월별 데이터)와 cols(판단기준 + buyIf/sellIf 음영 기준)를 그대로 읽어서 씀
  → 사이트의 색칠 기준과 알림 내용이 항상 같게 유지됨
- 결과: release_notes.md 파일 + GitHub Actions 출력값(tag, title)
"""
import json
import os
import re
import sys

HTML_PATH = "index.html"
NOTES_PATH = "release_notes.md"


def load_html():
    with open(HTML_PATH, encoding="utf-8") as f:
        return f.read()


def parse_data(html):
    m = re.search(r"const DATA = (\{.*?\});", html, re.S)
    if not m:
        sys.exit("index.html에서 DATA를 찾지 못했습니다.")
    return json.loads(m.group(1))


def parse_cols(html):
    """index.html의 cols 배열에서 지표별 이름/단위/기준/음영 규칙을 읽는다."""
    block = re.search(r"const cols = \[(.*?)\n\];", html, re.S)
    if not block:
        sys.exit("index.html에서 cols를 찾지 못했습니다.")
    cols = []
    for line in block.group(1).splitlines():
        line = line.strip()
        if not line.startswith("{k:"):
            continue

        def field(name):
            fm = re.search(name + r":'((?:[^'\\]|\\.)*)'", line)
            return fm.group(1) if fm else ""

        cols.append({
            "k": field("k"),
            "label": field("label"),
            "suf": field("suf"),
            "criteria": field("criteriaFull"),
            "buyIf": field("buyIf"),
            "sellIf": field("sellIf"),
        })
    return [c for c in cols if c["k"] != "ym"]


def match_rule(rule, v):
    m = re.match(r"^\s*(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)\s*$", rule or "")
    if not m or v is None:
        return False
    n = float(m.group(2))
    op = m.group(1)
    return {">=": v >= n, "<=": v <= n, ">": v > n, "<": v < n}[op]


def signal_of(col, v):
    if not isinstance(v, (int, float)):
        return None
    if match_rule(col["buyIf"], v):
        return "buy"
    if match_rule(col["sellIf"], v):
        return "sell"
    return None


SIGNAL_TEXT = {"buy": "🟢 매수 시그널", "sell": "🔴 매도/경계 시그널", None: "－"}


def main():
    html = load_html()
    data = parse_data(html)
    cols = parse_cols(html)

    rows = sorted(data.get("rows", []), key=lambda r: r["ym"])
    if not rows:
        sys.exit("월별 데이터가 비어 있습니다.")
    cur = rows[-1]
    prev = rows[-2] if len(rows) >= 2 else {}
    ym = cur["ym"]
    fetched = data.get("fetched_at", "")

    repo = os.environ.get("GITHUB_REPOSITORY", "")  # 예: myname/market-tracker
    site_url = ""
    if "/" in repo:
        owner, name = repo.split("/", 1)
        site_url = f"https://{owner.lower()}.github.io/{name}/"

    lines = []
    lines.append(f"## 📬 {ym} 경제 지표 업데이트")
    lines.append("")
    lines.append(f"- 수집일: {fetched}")
    if site_url:
        lines.append(f"- 대시보드 바로가기: {site_url}")
    lines.append("")

    # 이번 달 시그널 요약
    on_now = [(c, cur.get(c["k"]), signal_of(c, cur.get(c["k"]))) for c in cols]
    active = [x for x in on_now if x[2]]
    new_ones = [x for x in active if signal_of(x[0], prev.get(x[0]["k"])) != x[2]]

    lines.append("### 이번 달 시그널")
    if not active:
        lines.append("- 기준에 해당하는 매수/매도 시그널이 없습니다. (모두 중립)")
    else:
        for c, v, s in active:
            tag = " **(신규)**" if (c, v, s) in new_ones else ""
            lines.append(f"- {SIGNAL_TEXT[s]} · {c['label']}: {v}{c['suf']}{tag}")
    lines.append("")

    # 전체 표
    lines.append("### 지표별 값")
    lines.append("")
    lines.append("| 지표 | 이번 달 | 지난달 | 시그널 | 판단기준 |")
    lines.append("|---|---|---|---|---|")

    def fmt(v, suf):
        return "-" if v is None else f"{v}{suf}"

    for c, v, s in on_now:
        pv = prev.get(c["k"])
        crit = re.sub(r"<[^>]+>", " ", c["criteria"]).replace("|", "/")
        lines.append(f"| {c['label']} | {fmt(v, c['suf'])} | {fmt(pv, c['suf'])} | {SIGNAL_TEXT[s]} | {crit} |")
    lines.append("")
    lines.append("> 값이 '-'인 지표는 이번 달 무료 출처에서 값을 가져오지 못한 경우입니다.")
    lines.append("> 이 알림은 GitHub Actions가 매월 자동으로 만든 것입니다.")

    with open(NOTES_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    tag = f"data-{ym}"
    title = f"{ym} 경제 지표 업데이트"
    if active:
        title += f" (시그널 {len(active)}개)"
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"tag={tag}\n")
            f.write(f"title={title}\n")
    print(f"tag={tag}")
    print(f"title={title}")


if __name__ == "__main__":
    main()
