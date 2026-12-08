#!/usr/bin/env python3
"""매일 쌀먹 — 데이터 갱신 스크립트.

1) appchicken.co.kr/naverpay 에서 오늘자 네이버페이 '클릭만 하면 되는' 적립 링크를 긁어
   data/daily.json 을 만든다. (인스타그램 팔로우·유튜브 구독처럼 SNS 조건이 붙은 항목은 제외)
2) data/events.json 에서 마감이 지난 경품 이벤트를 expired 로 옮긴다.

표준 라이브러리만 사용한다. (GitHub Actions 러너에서 추가 설치 없이 실행)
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


def parse_links(page: str) -> tuple[list[dict], list[dict], str, str]:
    """(items, excluded, source_updated, date_label)"""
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

    # NEW 먼저, 그다음 적립액 큰 순 (동점은 원본 순서 유지)
    order = {id(it): i for i, it in enumerate(items)}
    items.sort(key=lambda it: (0 if it["is_new"] else 1, -it["points"], order[id(it)]))

    upd = re.search(r"실시간 업데이트 현황.*?<span[^>]*>(.*?)</span>", page, re.S | re.I)
    source_updated = strip_tags(upd.group(1)) if upd else ""

    date_m = re.search(r"(\d{1,2})월\s*(\d{1,2})일", source_updated or strip_tags(page[:4000]))
    date_label = f"{date_m.group(1)}월 {date_m.group(2)}일" if date_m else ""
    return items, excluded, source_updated, date_label


def write_daily(items: list[dict], excluded: list[dict], source_updated: str, date_label: str) -> bool:
    now = datetime.now(KST)
    old = {}
    if DAILY_PATH.exists():
        try:
            old = json.loads(DAILY_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = {}

    unchanged = (
        old.get("date") == now.strftime("%Y-%m-%d")
        and old.get("items") == items
        and old.get("source_updated") == source_updated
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


def sync_events_from_notes() -> bool:
    """이용자 워크스페이스의 경품 응모 노트(notes.md)에서 아직 마감 전인 이벤트를 가져와
    events.json 에 없는 것만 추가한다. 파일이 없는 곳(GitHub Actions)에서는 조용히 건너뛴다."""
    workspace = ROOT.parent
    notes_files = sorted(workspace.glob("scheduled-actions/*경품*자동*응모/notes.md"))
    if not notes_files or not EVENTS_PATH.exists():
        return False

    data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    events = data.get("events", [])
    known = {ev.get("url", "").strip() for ev in events}
    today = datetime.now(KST).strftime("%Y-%m-%d")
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
                {
                    "name": cells[1].replace("\\|", "|"),
                    "host": cells[2].replace("\\|", "|"),
                    "prize": cells[3].replace("\\|", "|"),
                    "deadline": m.group(1),
                    "announce": announce.replace("\\|", "|"),
                    "url": url,
                }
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
