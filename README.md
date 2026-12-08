# 매일 쌀먹 — 오늘의 네이버페이 적립 · 경품 · 추천코드

👉 https://recon987.github.io/daily-ssalmeok/

매일 아침 9시와 오후 2시(한국시간)에 자동으로 갱신되는 쌀먹(앱테크) 모음 페이지입니다.

## 무엇이 있나

| 섹션 | 내용 | 갱신 |
| --- | --- | --- |
| 오늘의 네이버페이 클릭 적립 | 앱치킨 네이버페이 포인트 페이지에서 오늘자 '누르기만 하면 되는' 적립 링크만 추려 카드로 표시 (인스타그램 팔로우·유튜브 구독 등 SNS 조건은 제외) | 자동 (09:00·14:00 KST) |
| 진행 중인 공공·대기업 경품·퀴즈 | 마감 전 이벤트를 D-day 순으로 표시. 마감이 지나면 자동으로 숨김 | `data/events.json` 수정 + 응모 노트에서 신규 자동 반영 |
| 설문 패널 추천코드 | 헤이폴 · 티패널 · 한국갤럽패널 추천코드 원클릭 복사 | 고정 |
| 자동 쌀먹 프롬프트 | AI 어시스턴트에게 붙여 넣는 4단계 세팅 프롬프트 전체 복사 | 고정 |

## 구조

```
index.html                 화면 (모바일 우선)
assets/style.css, app.js   스타일 · 렌더링 스크립트
data/daily.json            자동 생성 (scripts/update_data.py)
data/events.json           경품·퀴즈 이벤트 목록 (직접 관리)
scripts/update_data.py     적립 링크 수집 + 마감 이벤트 정리
.github/workflows/update.yml  갱신 → 커밋 → GitHub Pages 배포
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

`deadline`(KST 날짜)이 지나면 다음 자동 실행 때 `expired`로 옮겨지고 페이지에서 빠집니다.

같은 자동 실행이 이용자 워크스페이스의 경품 응모 노트(`scheduled-actions/🎁-공공·대기업-경품-이벤트-자동-응모/notes.md`)도 읽어, 아직 마감 전이고 `events.json`에 없는 이벤트(상태 `발표대기`·`응모 완료`)를 자동으로 추가합니다. 노트가 없는 곳(GitHub Actions 러너)에서는 이 단계를 건너뜁니다.

## 로컬에서 보기

```bash
python3 -m http.server 8000
# http://localhost:8000
```

## 데이터 출처

- 네이버페이 적립 링크: [앱치킨 네이버페이 포인트 페이지](https://appchicken.co.kr/naverpay)
- 추천코드는 이 페이지 주인의 추천 코드입니다. 각 사이트 정책에 따라 혜택·적립 조건이 달라질 수 있고, 이벤트는 조기 종료될 수 있습니다.
