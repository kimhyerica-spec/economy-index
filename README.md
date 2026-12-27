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

## 자동 업데이트 켜기 (GitHub Actions)

이 레포에는 매달 자동으로 데이터를 다시 받아와 `index.html`을 갱신하는 워크플로가 이미 들어있습니다.

- `.github/workflows/update.yml`: 매달 20일(UTC 0시 = 한국시간 오전 9시)에 자동 실행. `Actions` 탭에서 수동으로도 실행 가능(`Run workflow` 버튼).
- `scripts/update_data.py`: FRED/CNN/AAII/Cboe/FINRA에서 최신 값을 받아와 `index.html` 안의 데이터만 바꿔치기합니다.
- `data/manual_history.json`: AAII Bull/Bear·Cboe Put/Call은 무료 소스에 과거 데이터가 없어서, 스크린샷으로 받은 과거 기록과 매달 새로 수집되는 값을 여기에 계속 누적합니다. **이 파일은 지우지 마세요.**

아래 4가지 파일/폴더를 전부 저장소에 올려야 자동화가 동작합니다. (업로드 화면에 폴더째로 끌어다 놓으면 폴더 구조가 그대로 유지됩니다.)

```
index.html
README.md
.github/workflows/update.yml
scripts/update_data.py
data/manual_history.json
```

올린 뒤, 저장소의 **Actions** 탭에 들어가서 "경제 지표 트래커 데이터 자동 갱신" 워크플로가 보이는지, 처음 한 번은 **Run workflow** 버튼으로 수동 실행해서 에러 없이 도는지 확인해보세요. 에러가 나면 **Actions** 탭 → 실패한 실행 클릭 → 로그를 캡처해서 보여주시면 같이 고쳐드릴게요.

## 참고

- GitHub Actions가 자동으로 `index.html`을 갱신 + 커밋 + 푸시까지 해주기 때문에, 비밀번호나 토큰을 따로 저장할 필요가 없습니다 (같은 레포 안에서 일어나는 작업이라 GitHub가 기본으로 주는 권한만 써요).
- 소스 하나(예: AAII 페이지 구조 변경)가 실패해도 나머지는 정상적으로 갱신되고, 실패한 항목만 이전 값을 그대로 유지합니다.
- 누군가 지표 설명/판단기준을 사이트에서 직접 수정한 내용은 그 사람의 브라우저에만 저장되고, 자동 갱신되는 원본 `index.html`에는 반영되지 않습니다.
