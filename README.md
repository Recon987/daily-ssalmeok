<div align="center">

# 오늘의 쌀먹 (Daily Ssalmeok)

**매일 09:00 · 14:00 KST 자동 갱신** — 네이버페이 클릭 적립 링크, 공공·대기업 경품·퀴즈,
설문 패널 추천코드, 자동 쌀먹 세팅 프롬프트를 한 페이지에 모았습니다.

[![오늘의 쌀먹 바로 열기](https://img.shields.io/badge/%EC%98%A4%EB%8A%98%EC%9D%98%20%EC%8C%80%EB%A8%B9%20%EB%B0%94%EB%A1%9C%20%EC%97%B4%EA%B8%B0-0f9d58?style=for-the-badge&logo=githubpages&logoColor=white)](https://recon987.github.io/daily-ssalmeok/)

[![자동 갱신](https://img.shields.io/badge/%EC%9E%90%EB%8F%99%20%EA%B0%B1%EC%8B%A0-09%3A00%20%C2%B7%2014%3A00%20KST-2f6f4f?style=flat-square)](https://github.com/Recon987/daily-ssalmeok/actions)
![모바일 우선](https://img.shields.io/badge/%EB%AA%A8%EB%B0%94%EC%9D%BC%20%EC%9A%B0%EC%84%A0-555555?style=flat-square)
![설치 없음](https://img.shields.io/badge/%EC%84%A4%EC%B9%98%20%EC%97%86%EC%9D%8C-555555?style=flat-square)

**▶ https://recon987.github.io/daily-ssalmeok/**

</div>

---

## 한눈에 보는 기능

### 1. 오늘의 네이버페이 클릭 적립 링크

- 매일 **09:00 · 14:00 KST**에 자동으로 갱신됩니다.
- [앱치킨 네이버페이 포인트 페이지](https://appchicken.co.kr/naverpay)에서 오늘자 적립 항목을 긁어, **누르기만 하면 되는 링크만** 카드로 보여 줍니다.
- 인스타그램 팔로우, 유튜브 구독처럼 **SNS 조건이 붙은 항목은 제외**됩니다(제외 목록도 데이터에 함께 남습니다).
- 카드를 누르면 적립 페이지가 열리고, 왼쪽 동그라미를 누르면 **오늘 한 것으로 표시**됩니다. 이 체크는 브라우저(localStorage)에 날짜별로 저장되어 다음에 열어도 그대로 남습니다.
- 상단에는 오늘의 **링크 수 · 합계(최대) 포인트 · 완료 개수**가 표시됩니다.

### 2. 진행 중인 공공·대기업 경품·퀴즈

- 공공기관·지자체·대기업의 경품·퀴즈 이벤트를 **마감 D-day 순**으로 정렬해 보여 줍니다.
- **마감이 지난 이벤트는 자동으로 숨겨집니다**(다음 갱신 때 `expired`로 이동).
- 이벤트 목록은 `data/events.json`에서 직접 관리하고, 응모 노트에 새로 추가된 이벤트도 자동으로 반영됩니다.

### 3. 설문 패널 추천코드 원클릭 복사

| 패널 | 혜택 | 추천코드 |
| --- | --- | --- |
| 헤이폴 | 가입 시 200P · 네이버페이 100원 단위 전환 | `bLjGhjK` |
| 티패널 | 가입 축하 500원 · 15일·말일 정산 | `958AECF0` |
| 한국갤럽패널 | 신규 가입 추천 보상 · 1,000P부터 전환 | `recon987` |

코드 버튼을 누르면 클립보드에 복사되고, 옆의 버튼으로 가입 페이지까지 바로 이동할 수 있습니다.

### 4. 자동 쌀먹 세팅용 프롬프트 전체 복사

- AI 어시스턴트에게 그대로 붙여 넣으면 **설문 패널 가입 → 경품 자동 응모 → 쇼핑 리뷰 루틴 → 쌀먹 대시보드**까지 세팅해 주는 4단계 프롬프트입니다.
- **전체 복사** 버튼 한 번이면 내용 전부가 클립보드로 들어가고, 추천코드도 미리 들어 있습니다.

---

## 폴더 구조

```
index.html                    화면 (모바일 우선, 설치 없이 열리는 정적 페이지)
assets/style.css, app.js      스타일 · 렌더링 스크립트
data/daily.json               오늘의 적립 링크 (자동 생성 — 직접 고치지 마세요)
data/events.json              경품·퀴즈 이벤트 목록 (직접 관리)
scripts/update_data.py        적립 링크 수집 + 마감 이벤트 정리
setup/                        워크플로 설치용 사본과 안내
.github/workflows/update.yml  갱신 → 데이터 커밋 → GitHub Pages 배포 (설치: setup/README.md)
```

## 데이터 갱신 스크립트

`scripts/update_data.py`는 표준 라이브러리만 써서(러너에 추가 설치 없이) 두 가지를 합니다.

1. `appchicken.co.kr/naverpay`에서 오늘자 네이버페이 클릭 적립 항목을 긁어 `data/daily.json`을 만듭니다. 인스타그램 팔로우·유튜브 구독 등 SNS 조건 항목은 걸러 내고, 제외한 목록도 `excluded`에 남깁니다.
2. `data/events.json`에서 마감일(`deadline`, KST)이 지난 이벤트를 `expired`로 옮깁니다.

GitHub Actions(`.github/workflows/update.yml`)가 매일 09:00·14:00 KST에 이 스크립트를 돌리고, 바뀐 데이터를 커밋한 뒤 Pages로 배포합니다. 이 워크플로 파일은 앱 권한 때문에 자동으로 올라가지 않으므로, 아직 없다면 [setup/README.md](setup/README.md)의 안내대로 `setup/update-workflow.yml` 사본을 한 번만 추가해 주세요. 그전까지는 `main`에 푸시할 때마다 Pages가 배포되고, 데이터 갱신은 직접 실행하면 됩니다.

```bash
python3 scripts/update_data.py
```

## 이벤트 추가하기

`data/events.json`의 `events` 배열에 아래 형식으로 넣고 `main`에 푸시하면 바로 배포됩니다.

```json
{
  "name": "이벤트 이름",
  "host": "주최 기관",
  "prize": "경품 · 인원",
  "deadline": "2026-12-20",
  "announce": "2026-12-24",
  "url": "https://..."
}
```

`deadline`이 지나면 다음 자동 실행 때 `expired`로 옮겨지고 페이지에서 빠집니다.

같은 자동 실행이 경품 응모 노트(`scheduled-actions/🎁-공공·대기업-경품-이벤트-자동-응모/notes.md`)도 읽어, 아직 마감 전이고 `events.json`에 없는 이벤트(상태 `발표대기`·`응모 완료`)를 자동으로 추가합니다. 노트가 없는 곳(GitHub Actions 러너)에서는 이 단계를 건너뜁니다.

## 로컬에서 보기

```bash
python3 -m http.server 8000
# http://localhost:8000
```

## 데이터 출처

- 네이버페이 적립 링크: [앱치킨 네이버페이 포인트 페이지](https://appchicken.co.kr/naverpay)
- 추천코드는 이 페이지 주인의 추천 코드입니다. 각 사이트 정책에 따라 혜택·적립 조건이 달라질 수 있고, 이벤트는 조기 종료될 수 있습니다.
