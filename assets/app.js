(function () {
  "use strict";

  var DATA_URL = "data/daily.json";
  var EVENTS_URL = "data/events.json";
  var STORE_PREFIX = "ssal:done:";

  var WEEK = ["일", "월", "화", "수", "목", "금", "토"];

  function kstNow() {
    // 브라우저 시간대와 무관하게 한국 시간 기준 오늘 날짜(YYYY-MM-DD)
    var parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit"
    }).format(new Date());
    return parts; // en-CA -> YYYY-MM-DD
  }

  // 'YYYY-MM-DD' -> UTC 자정 타임스탬프 (날짜 계산용, 시간대 영향 없음)
  function dayStamp(dateStr) {
    var p = String(dateStr).split("-");
    return Date.UTC(+p[0], +p[1] - 1, +p[2]);
  }

  function kstLabel(dateStr) {
    var d = new Date(dayStamp(dateStr));
    return d.getUTCMonth() + 1 + "월 " + d.getUTCDate() + "일 " + WEEK[d.getUTCDay()] + "요일";
  }

  function daysUntil(dateStr) {
    return Math.round((dayStamp(dateStr) - dayStamp(kstNow())) / 86400000);
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  var toastTimer = null;
  function toast(msg) {
    var t = document.getElementById("toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 1800);
  }

  function copyText(text, okMsg) {
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, text.length);
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      toast(ok ? okMsg : "복사가 안 됐어요. 길게 눌러 직접 복사해 주세요.");
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () {
        toast(okMsg);
      }).catch(fallback);
    } else {
      fallback();
    }
  }

  /* ---------- 완료 표시 ---------- */
  var doneKey = null;
  var doneMap = {};

  function loadDone(dateKey) {
    doneKey = STORE_PREFIX + dateKey;
    doneMap = {};
    try {
      var raw = localStorage.getItem(doneKey);
      if (raw) doneMap = JSON.parse(raw) || {};
    } catch (e) { doneMap = {}; }
  }

  function saveDone() {
    try { localStorage.setItem(doneKey, JSON.stringify(doneMap)); } catch (e) {}
  }

  /* ---------- 네이버페이 적립 목록 ---------- */
  var npayItems = [];

  function renderNpay(data) {
    npayItems = Array.isArray(data.items) ? data.items : [];
    var list = document.getElementById("npayList");
    list.innerHTML = "";

    if (!npayItems.length) {
      list.appendChild(el("p", "loading", "오늘 올라온 적립 링크를 찾지 못했어요. 잠시 뒤 새로고침해 주세요."));
      return;
    }

    var dateKey = data.date || kstNow();
    loadDone(dateKey);

    npayItems.forEach(function (item) {
      var key = item.url;
      var row = el("div", "row");

      var chk = el("button", "chk");
      chk.type = "button";
      chk.setAttribute("aria-label", "적립 완료 표시");
      chk.appendChild(el("span", null, "✓"));
      chk.addEventListener("click", function (e) {
        e.preventDefault();
        if (doneMap[key]) delete doneMap[key]; else doneMap[key] = 1;
        saveDone();
        row.classList.toggle("done", !!doneMap[key]);
        updateDoneCount();
      });
      row.appendChild(chk);

      var main = document.createElement("a");
      main.className = "row-main";
      main.href = item.url;
      main.target = "_blank";
      main.rel = "noopener noreferrer";

      var text = el("div", "row-text");
      var name = el("div", "row-name", item.name || "적립 링크");
      if (item.is_new) name.appendChild(el("span", "badge-new", "NEW"));
      text.appendChild(name);
      if (item.note) text.appendChild(el("div", "row-note", item.note));
      main.appendChild(text);

      if (item.points > 0) {
        main.appendChild(el("span", "pt", "+" + item.points + "원"));
      } else {
        main.appendChild(el("span", "pt zero", "적립"));
      }
      main.appendChild(el("span", "arrow", "›"));
      row.appendChild(main);

      if (doneMap[key]) row.classList.add("done");
      list.appendChild(row);
    });

    var total = npayItems.reduce(function (s, i) { return s + (i.points || 0); }, 0);
    document.getElementById("statCount").textContent = npayItems.length;
    document.getElementById("statPoints").textContent = total.toLocaleString() + "원";
    updateDoneCount();

    var foot = document.getElementById("npayFoot");
    var bits = [];
    if (data.source_updated) bits.push("원본 갱신 " + data.source_updated);
    if (data.excluded_count) bits.push("SNS 조건 " + data.excluded_count + "건 제외");
    bits.push("수집 " + (data.generated_at_kst || "–"));
    foot.textContent = bits.join(" · ") + ". 예산 소진 시 조기 마감될 수 있어요.";
  }

  function updateDoneCount() {
    var n = 0;
    npayItems.forEach(function (i) { if (doneMap[i.url]) n++; });
    document.getElementById("statDone").textContent = n;
  }

  /* ---------- 경품·퀴즈 ---------- */
  function renderEvents(data) {
    var list = document.getElementById("eventList");
    list.innerHTML = "";
    var events = (data && data.events) || [];

    events = events.filter(function (ev) {
      return ev.deadline && daysUntil(ev.deadline) >= 0;
    }).sort(function (a, b) {
      return String(a.deadline).localeCompare(String(b.deadline));
    });

    if (!events.length) {
      list.appendChild(el("p", "loading", "진행 중인 이벤트가 아직 없어요."));
      return;
    }

    events.forEach(function (ev) {
      var card = el("div", "ev");
      var top = el("div", "ev-top");
      var main = el("div", "ev-main");
      main.appendChild(el("div", "ev-name", ev.name));
      if (ev.host) main.appendChild(el("div", "ev-host", ev.host));
      top.appendChild(main);
      card.appendChild(top);

      if (ev.prize) card.appendChild(el("div", "ev-prize", "🎁 " + ev.prize));

      var meta = el("div", "ev-meta");
      var left = daysUntil(ev.deadline);
      meta.appendChild(el("span", null, "마감 " + ev.deadline + (left === 0 ? " (오늘)" : "") ));
      if (ev.announce) meta.appendChild(el("span", null, "발표 " + ev.announce));
      card.appendChild(meta);

      var foot = el("div", "ev-foot");
      var dday = el("span", "dday");
      if (left === 0) { dday.textContent = "D-DAY"; dday.classList.add("urgent"); }
      else if (left <= 2) { dday.textContent = "D-" + left; dday.classList.add("urgent"); }
      else if (left <= 5) { dday.textContent = "D-" + left; dday.classList.add("soon"); }
      else { dday.textContent = "D-" + left; }
      foot.appendChild(dday);

      var go = document.createElement("a");
      go.className = "btn btn-ghost";
      go.href = ev.url;
      go.target = "_blank";
      go.rel = "noopener noreferrer";
      go.textContent = "참여·확인";
      foot.appendChild(go);
      card.appendChild(foot);

      list.appendChild(card);
    });
  }

  /* ---------- 복사 버튼 ---------- */
  function bindCopy() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-copy]"), function (btn) {
      btn.addEventListener("click", function () {
        copyText(btn.getAttribute("data-copy"), "추천코드 " + btn.getAttribute("data-copy") + " 복사했어요");
      });
    });

    var promptBtn = document.getElementById("copyPrompt");
    if (promptBtn) {
      promptBtn.addEventListener("click", function () {
        var text = document.getElementById("promptText").textContent;
        copyText(text, "프롬프트 전체를 복사했어요");
      });
    }
  }

  /* ---------- 시작 ---------- */
  function boot() {
    var today = kstNow();
    document.getElementById("heroDate").textContent = kstLabel(today) + " 기준";

    bindCopy();

    fetch(DATA_URL, { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(renderNpay)
      .catch(function () {
        document.getElementById("npayList").innerHTML = "";
        document.getElementById("npayList").appendChild(
          el("p", "loading", "적립 링크를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.")
        );
      });

    fetch(EVENTS_URL, { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(renderEvents)
      .catch(function () {
        document.getElementById("eventList").innerHTML = "";
        document.getElementById("eventList").appendChild(el("p", "loading", "이벤트를 불러오지 못했어요."));
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
