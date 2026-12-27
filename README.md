# 경제 지표 공포/탐욕 트래커

10년 금리, NFCI, AAII Bull/Bear 심리, CBOE Put/Call 비율, FINRA 빚투(마진부채 YoY), VIX, CNN Fear & Greed Index, FRED 하이일드 스프레드까지 8개 "역발상 매수/경계" 지표를 한 페이지에서 추적하는 정적 대시보드입니다.

- 모든 데이터와 로직이 `index.html` 하나에 들어있는 self-contained 페이지입니다 (Chart.js만 CDN에서 불러옵니다).
- 카드 클릭 → 지표 설명 팝업 (직접 수정 가능, 브라우저 localStorage에 저장)
- 월별 상세 기록 표: 열 제목 클릭으로 정렬, 판단기준 행 직접 수정 가능
- 데이터 출처는 전부 공식/공개 소스입니다: FRED, AAII, Cboe, FINRA, CNN

## GitHub Pages로 배포하는 방법

1. GitHub에서 새 레포지토리를 만듭니다 (예: `market-tracker`).
2. 이 폴더의 `index.html`을 레포 루트에 올립니다.
   ```bash
   git init
   git add index.html README.md
   git commit -m "market tracker dashboard"
   git branch -M main
   git remote add origin https://github.com/<your-id>/market-tracker.git
   git push -u origin main
   ```
3. GitHub 저장소 페이지에서 **Settings → Pages**로 들어갑니다.
4. **Source**를 `Deploy from a branch`로 두고, Branch는 `main` / 폴더는 `/ (root)`로 선택 후 저장합니다.
5. 몇 분 뒤 `https://<your-id>.github.io/market-tracker/` 주소로 접속하면 대시보드가 보입니다. 이 링크를 회사 사람들과 공유하면 됩니다.

## 참고

- 이 파일은 "지금 시점" 데이터 스냅샷입니다. 자동으로 매달 갱신되지는 않습니다 — 최신 데이터로 다시 받고 싶으면 저(Claude)에게 다시 요청해서 새 `index.html`을 받아 같은 방법으로 덮어써서 올리면 됩니다.
- 누군가 직접 수정(판단기준/설명)한 내용은 그 사람의 브라우저에만 저장되고, 깃허브 페이지의 원본 파일에는 반영되지 않습니다.
