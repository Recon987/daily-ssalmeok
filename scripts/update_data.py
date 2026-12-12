#!/usr/bin/env python3
"""매일 쌀먹 — 데이터 갱신 스크립트.

1) appchicken.co.kr/naverpay 에서 오늘자 네이버페이 '클릭만 하면 되는' 적립 링크를 긁어
   data/daily.json 을 만든다. (인스타그램 팔로우·유튜브 구독처럼 SNS 조건이 붙은 항목은 제외)
2) data/events.json 에서 마감이 지난 경품 이벤트를 expired 로 옮긴다.

표준 라이브러리만 사용한다. (GitHub Actions 러너에서 추가 설치 없이 실행)

── 상태 스키마 (에이전트 단톡방 합의, 2026-12-12) ──────────────────────────
시각은 모두 오프셋 포함 ISO 8601(+09:00)로 쓴다. 모르면 null.

daily.json items[] 추가 필드
  collected_at        이번 수집 시각 (ISO KST)
  open_at             note 의 '17시 오픈' / '자정 오픈' 같은 힌트를 오늘 날짜로 환산 (없으면 null)
  expires_at          note 의 마감 시각 힌트 (없으면 null)
  requires_login      로그인 필요 여부 (네이버페이 클릭 적립 기본값 false)
  requires_phone_auth 본인인증 필요 여부 (기본 false)
  requires_sns        SNS 조건 여부 (SNS 조건은 excluded 로 분리되므로 항상 false)
  mismatch            표기와 연결 URL 불일치 의심 여부 (true 는 목록 뒤로 정렬)
  last_verified       {"status": success|closed|mismatch|failed|unchecked, "checked_at": ISO|null}
                      기존 파일의 같은 (name, url) 항목이 unchecked 가 아니면 보존한다.
daily.json excluded[] 항목
  name, reason 외에 excluded_reason 한 줄 추가.

events.json events[] 보강 필드 (기존 항목 포함)
  collected_at / requires_login / requires_phone_auth / requires_sns / mismatch / last_verified
  기존 값이 있으면 유지하고 없을 때만 기본값을 채운다.
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DAILY_PATH = DATA_DIR / "daily.json"
EVENTS_PATH = DATA_DIR / "events.json"

SOURCE_URL = "https://appchicken.co.kr/naverpay"
KST = ZoneInfo("Asia/Seoul")
UA = (
    "Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)

# SNS 팔로우·구독·공유 같은 '조건부' 적립은 넣지 않는다.
EXCLUDE_KEYWORDS = [
    "인스타", "인스타그램", "유튜브", "팔로우", "구독", "좋아요", "댓글",
    "리포스트", "틱톡", "릴스", "공유하기", "채널 추가", "카카오톡 채널",
    "블로그 이웃", "이웃 추가",
]

# 로그인·본인인증이 note/url 에 드러난 경우 true 로 올린다.
LOGIN_HINTS = ["로그인", "login", "signin", "sign-in"]
PHONE_AUTH_HINTS = ["본인인증", "휴대폰 인증", "휴대폰인증", "PASS 인증", "SMS 인증"]

# 표기(브랜드)와 실제 연결 페이지가 어긋나기 쉬운 공용 랜딩.
GENERIC_PAY_LANDING_HOSTS = {"insurance.pay.naver.com", "home.pay.naver.com", "new-m.pay.naver.com"}
# 이름 자체가 '네이버페이 기능'을 가리키면 공용 랜딩이어도 불일치가 아니다.
GENERIC_NAME_HINTS = ["네이버", "npay", "페이", "결제", "적립", "혜택", "포인트", "쿠폰"]

VERIFIED_STATUSES = {"success", "closed", "mismatch", "failed", "unchecked"}
EVENT_BOOL_DEFAULTS = ("requires_login", "requires_phone_auth", "requires_sns", "mismatch")


def log(msg: str) -> None:
    print(msg, flush=True)


def fetch(url: str, attempts: int = 3) -> str:
    last_err = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "ko-KR,ko;q=0.9",
                },
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                charset = resp.headers.get_content_charset() or "utf-8"
                return resp.read().decode(charset, errors="replace")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last_err = e
            log(f"  fetch 실패 {i + 1}/{attempts}: {e}")
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"페이지를 가져오지 못했습니다: {last_err}")


def strip_tags(fragment: str) -> str:
    text = re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def split_title(raw: str) -> tuple[str, str]:
    """'파파존스 12원-이벤트 기간 내 11시 오픈' -> ('파파존스 12원', '이벤트 기간 내 11시 오픈')"""
    m = re.split(r"\s*-\s*", raw, maxsplit=1)
    if len(m) == 2 and len(m[0].strip()) >= 2:
        return m[0].strip(), m[1].strip()
    return raw.strip(), ""


def extract_points(*texts: str) -> int:
    for t in texts:
        amounts = [int(x.replace(",", "")) for x in re.findall(r"(\d[\d,]*)\s*원", t)]
        if amounts:
            return sum(amounts)
    return 0


def clean_name(head: str) -> str:
    name = re.sub(r"\s*\d[\d,]*\s*원.*$", "", head).strip()
    name = name.rstrip(" -·,+/")
    return name or head


def is_sns_condition(text: str) -> str | None:
    for kw in EXCLUDE_KEYWORDS:
        if kw in text:
            return kw
    return None


# ── 상태 필드 계산 ────────────────────────────────────────────────────────

def _kst_iso(now: datetime, hour: int, minute: int = 0, second: int = 0) -> str:
    return now.replace(hour=hour, minute=minute, second=second, microsecond=0).isoformat(timespec="seconds")


def parse_open_at(note: str, now: datetime) -> str | None:
    """note 의 '17시 오픈' / '08시 오픈' / '자정 오픈' 힌트를 오늘 날짜의 ISO KST 로.

    '17시 or 19시 오픈'처럼 후보가 여럿이면 가장 이른 시각을 쓴다. 힌트가 없으면 null.
    """
    if not note:
        return None
    idx = note.find("오픈")
    if idx < 0:
        return None
    window = note[:idx] if idx <= 25 else note[max(0, idx - 25):idx]

    if "자정" in window:
        return _kst_iso(now, 0, 0)

    m = re.search(r"(오전|오후)?\s*(\d{1,2})\s*시", window)
    if not m:
        return None
    hour = int(m.group(2))
    if m.group(1) == "오후" and hour < 12:
        hour += 12
    if m.group(1) == "오전" and hour == 12:
        hour = 0
    if not 0 <= hour <= 23:
        return None
    return _kst_iso(now, hour, 0)


def parse_expires_at(note: str, now: datetime) -> str | None:
    """note 에 적힌 마감 '시각' 힌트만 신뢰한다. 없거나 추측('~듯')이면 null.

    - '18시 마감' / '18:00 까지'  -> 오늘 그 시각
    - '12/13 마감' 처럼 날짜만 있으면 그날 23:59:59
    '12/11일자로 종료된 듯' 처럼 확정되지 않은 서술은 근거로 쓰지 않는다.
    """
    if not note:
        return None
    if re.search(r"(듯|듯함|같음|추정|아마)", note):
        return None

    m = re.search(r"(\d{1,2})\s*[:시]\s*(?:(\d{1,2})\s*분?)?\s*(?:까지|마감)", note)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return _kst_iso(now, hour, minute)

    m = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})\s*(?:일자로)?\s*(?:까지|마감|종료)", note)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        year = now.year
        try:
            target = now.replace(year=year, month=month, day=day)
        except ValueError:
            return None
        return target.replace(hour=23, minute=59, second=59, microsecond=0).isoformat(timespec="seconds")
    return None


def needs_login(note: str, url: str) -> bool:
    haystack = f"{note} {url}".lower()
    return any(h in haystack for h in LOGIN_HINTS)


def needs_phone_auth(note: str, url: str) -> bool:
    haystack = f"{note} {url}"
    return any(h in haystack for h in PHONE_AUTH_HINTS)


def detect_mismatch(name: str, url: str) -> bool:
    """표기와 연결 페이지가 어긋날 의심이 큰 경우 true.

    지금 규칙은 '브랜드 이름인데 연결은 네이버페이 공용 랜딩(보험·결제홈 등)' 하나다.
    예: '모두투어' -> insurance.pay.naver.com (브랜드와 무관한 공용 보험 카테고리)
    """
    if not url:
        return False
    host = urlsplit(url).netloc.lower()
    path = urlsplit(url).path or "/"

    lowered = name.lower()

    if "insurance.pay.naver.com" in host:
        # 보험 카테고리 공용 랜딩 — 보험사 이름이면 정상, 다른 업종 브랜드면 불일치로 본다.
        return not any(h in name for h in ("보험", "화재", "생명", "손해"))

    if host in GENERIC_PAY_LANDING_HOSTS and path == "/":
        return not any(h in lowered for h in GENERIC_NAME_HINTS)
    return False


def _last_verified(value) -> dict:
    if isinstance(value, dict) and value.get("status") in VERIFIED_STATUSES:
        checked = value.get("checked_at")
        return {"status": value["status"], "checked_at": checked}
    return {"status": "unchecked", "checked_at": None}


def enrich_items(items: list[dict], now: datetime, old_items: list[dict]) -> list[dict]:
    """수집한 items 에 상태 스키마를 채우고, 불일치 의심 항목을 뒤로 정렬한다."""
    collected_at = now.isoformat(timespec="seconds")

    old_verified: dict[tuple[str, str], dict] = {}
    for it in old_items:
        lv = _last_verified(it.get("last_verified"))
        if lv["status"] != "unchecked":
            old_verified[(it.get("name"), it.get("url"))] = lv

    enriched: list[dict] = []
    for it in items:
        name, note, url = it["name"], it["note"], it["url"]
        enriched.append(
            {
                "name": name,
                "note": note,
                "url": url,
                "points": it["points"],
                "is_new": it["is_new"],
                "collected_at": collected_at,
                "open_at": parse_open_at(note, now),
                "expires_at": parse_expires_at(note, now),
                "requires_login": needs_login(note, url),
                "requires_phone_auth": needs_phone_auth(note, url),
                "requires_sns": False,
                "mismatch": detect_mismatch(name, url),
                "last_verified": old_verified.get((name, url), {"status": "unchecked", "checked_at": None}),
            }
        )

    # 불일치 의심은 맨 뒤, 그다음 NEW 먼저, 그다음 적립액 큰 순 (동점은 원본 순서 유지)
    order = {id(it): i for i, it in enumerate(enriched)}
    enriched.sort(key=lambda it: (1 if it["mismatch"] else 0, 0 if it["is_new"] else 1, -it["points"], order[id(it)]))
    return enriched


def enrich_excluded(excluded: list[dict]) -> list[dict]:
    out = []
    for ex in excluded:
        reason = ex.get("reason", "")
        out.append(
            {
                "name": ex.get("name", ""),
                "reason": reason,
                "excluded_reason": f"SNS 조건 포함 ({reason})" if reason else "SNS 조건 포함",
            }
        )
    return out


# ── 수집 ──────────────────────────────────────────────────────────────────

def parse_links(page: str) -> tuple[list[dict], list[dict], str, str]:
    """(items, excluded, source_updated, date_label) — 정렬은 enrich_items 에서 한다."""
    # 표 앞의 h2 제목으로 '오늘 추가' / '기존 진행 중' 구분
    tokens = re.finditer(r"<h2[^>]*>(.*?)</h2>|<table[^>]*>(.*?)</table>", page, re.S | re.I)

    items: list[dict] = []
    excluded: list[dict] = []
    seen = set()
    section = "existing"

    for tok in tokens:
        if tok.group(1) is not None:
            title = strip_tags(tok.group(1))
            section = "new" if "추가" in title else "existing"
            continue

        table = tok.group(2) or ""
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S | re.I):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
            if len(cells) < 3:
                continue
            raw = strip_tags(cells[1])
            href_m = re.search(r'<a[^>]+href="([^"]+)"', cells[2], re.I)
            if not raw or not href_m:
                continue
            url = html.unescape(href_m.group(1)).strip()
            if not url.startswith("http"):
                continue

            head, note = split_title(raw)
            key = (clean_name(head), url)
            if key in seen:
                continue
            seen.add(key)

            hit = is_sns_condition(raw)
            if hit:
                excluded.append({"name": clean_name(head), "reason": hit})
                continue

            items.append(
                {
                    "name": clean_name(head),
                    "note": note,
                    "url": url,
                    "points": extract_points(head, note),
                    "is_new": section == "new",
                }
            )

    upd = re.search(r"실시간 업데이트 현황.*?<span[^>]*>(.*?)</span>", page, re.S | re.I)
    source_updated = strip_tags(upd.group(1)) if upd else ""

    date_m = re.search(r"(\d{1,2})월\s*(\d{1,2})일", source_updated or strip_tags(page[:4000]))
    date_label = f"{date_m.group(1)}월 {date_m.group(2)}일" if date_m else ""
    return items, excluded, source_updated, date_label


def _item_signature(items: list[dict]) -> list[tuple]:
    """내용 비교용 지문. collected_at 은 수집할 때마다 바뀌므로 빼고 비교한다."""
    return [
        (
            it.get("name"), it.get("note"), it.get("url"), it.get("points"), it.get("is_new"),
            it.get("open_at"), it.get("expires_at"), it.get("requires_login"),
            it.get("requires_phone_auth"), it.get("requires_sns"), it.get("mismatch"),
            json.dumps(it.get("last_verified"), sort_keys=True, ensure_ascii=False),
        )
        for it in items
    ]


def write_daily(items: list[dict], excluded: list[dict], source_updated: str, date_label: str) -> bool:
    now = datetime.now(KST)
    old = {}
    if DAILY_PATH.exists():
        try:
            old = json.loads(DAILY_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = {}

    old_items = old.get("items") or []
    items = enrich_items(items, now, old_items)
    excluded = enrich_excluded(excluded)

    # 예전 스키마(필드 없음) 파일과는 지문이 달라지므로 반드시 다시 쓴다.
    unchanged = (
        old.get("date") == now.strftime("%Y-%m-%d")
        and old.get("source_updated") == source_updated
        and _item_signature(old_items) == _item_signature(items)
        and old.get("excluded") == excluded
    )
    if unchanged:
        log("데이터 변화 없음 — 파일을 그대로 둡니다.")
        return False

    payload = {
        "date": now.strftime("%Y-%m-%d"),
        "date_label": date_label,
        "generated_at": now.isoformat(timespec="seconds"),
        "generated_at_kst": now.strftime("%Y-%m-%d %H:%M KST"),
        "source": SOURCE_URL,
        "source_updated": source_updated,
        "total_links": len(items) + len(excluded),
        "item_count": len(items),
        "excluded_count": len(excluded),
        "excluded": excluded,
        "items": items,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DAILY_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"daily.json 저장: {len(items)}건 (SNS 조건 {len(excluded)}건 제외)")
    return True


# ── 이벤트 ────────────────────────────────────────────────────────────────

def _new_event(name: str, host: str, prize: str, deadline: str, announce: str, url: str, now: datetime) -> dict:
    return {
        "name": name,
        "host": host,
        "prize": prize,
        "deadline": deadline,
        "announce": announce,
        "url": url,
        "collected_at": now.isoformat(timespec="seconds"),
        "requires_login": False,
        "requires_phone_auth": False,
        "requires_sns": False,
        "mismatch": False,
        "last_verified": {"status": "unchecked", "checked_at": None},
    }


def sync_events_from_notes() -> bool:
    """이용자 워크스페이스의 경품 응모 노트(notes.md)에서 아직 마감 전인 이벤트를 가져와
    events.json 에 없는 것만 추가한다. 파일이 없는 곳(GitHub Actions)에서는 조용히 건너뛴다."""
    workspace = ROOT.parent
    notes_files = sorted(workspace.glob("scheduled-actions/*경품*자동*응모/notes.md"))
    if not notes_files or not EVENTS_PATH.exists():
        return False

    now = datetime.now(KST)
    data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    events = data.get("events", [])
    known = {ev.get("url", "").strip() for ev in events}
    today = now.strftime("%Y-%m-%d")
    added = 0

    for notes in notes_files:
        for line in notes.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line.startswith("|") or "---" in line:
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            if len(cells) < 8 or not re.match(r"^\d{4}-\d{2}-\d{2}$", cells[0]):
                continue
            status, url_cell, deadline, announce = cells[7], cells[6], cells[4], cells[5]
            if "발표" not in status and "응모" not in status:
                continue
            url_m = re.search(r"https?://[^\s\)\]>]+", url_cell)
            if not url_m:
                continue
            url = url_m.group(0).rstrip(".,")
            m = re.match(r"^(\d{4}-\d{2}-\d{2})", deadline)
            if not m or m.group(1) < today:
                continue
            if url in known:
                continue
            events.append(
                _new_event(
                    cells[1].replace("\\|", "|"),
                    cells[2].replace("\\|", "|"),
                    cells[3].replace("\\|", "|"),
                    m.group(1),
                    announce.replace("\\|", "|"),
                    url,
                    now,
                )
            )
            known.add(url)
            added += 1

    if not added:
        return False

    data["events"] = events
    EVENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"events.json: 노트에서 새 이벤트 {added}건 추가")
    return True


def prune_events() -> bool:
    if not EVENTS_PATH.exists():
        return False
    data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    today = datetime.now(KST).strftime("%Y-%m-%d")

    events = data.get("events", [])
    keep, expired_now = [], []
    for ev in events:
        deadline = str(ev.get("deadline", ""))
        (keep if deadline >= today else expired_now).append(ev)

    if not expired_now:
        return False

    expired = data.get("expired", []) + expired_now
    data["events"] = keep
    data["expired"] = expired[-60:]
    EVENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"events.json: 마감 지난 이벤트 {len(expired_now)}건 정리")
    return True


def enrich_events() -> bool:
    """기존 events.json 항목에 빠진 상태 스키마 필드를 채운다. 있던 값은 건드리지 않는다."""
    if not EVENTS_PATH.exists():
        return False
    data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    now = datetime.now(KST)
    changed = False

    for ev in data.get("events", []):
        if not ev.get("collected_at"):
            ev["collected_at"] = now.isoformat(timespec="seconds")
            changed = True
        for key in EVENT_BOOL_DEFAULTS:
            if key not in ev:
                ev[key] = False
                changed = True
        if _last_verified(ev.get("last_verified")) != ev.get("last_verified"):
            ev["last_verified"] = _last_verified(ev.get("last_verified"))
            changed = True

    if not changed:
        return False

    data["updated_at"] = now.strftime("%Y-%m-%d")
    EVENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"events.json: 진행 중 이벤트 {len(data.get('events', []))}건 상태 필드 보강")
    return True


def main() -> int:
    try:
        page = fetch(SOURCE_URL)
    except RuntimeError as e:
        log(f"!! {e}")
        if DAILY_PATH.exists():
            log("기존 daily.json 을 유지하고 종료합니다.")
            return 0
        return 1

    items, excluded, source_updated, date_label = parse_links(page)
    if not items:
        log("!! 적립 링크를 하나도 찾지 못했습니다. 페이지 구조가 바뀌었을 수 있습니다.")
        if DAILY_PATH.exists():
            log("기존 daily.json 을 유지하고 종료합니다.")
            return 0
        return 1

    log(f"페이지에서 {len(items)}건 수집 (SNS 조건 {len(excluded)}건 제외, 원본 갱신 {source_updated or '–'})")
    write_daily(items, excluded, source_updated, date_label)
    sync_events_from_notes()
    prune_events()
    enrich_events()
    return 0


if __name__ == "__main__":
    sys.exit(main())
