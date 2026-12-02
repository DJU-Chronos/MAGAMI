// 크롬 API를 쓰지 않는 순수 함수 모음.
// src/magami/extract.py의 parse_response · make_id · make_notice와 같은 규칙을 따른다.

const MAGAMI = (() => {
  const AI_FIELDS = [
    "is_notice", "title", "apply_start", "apply_end",
    "deadline", "deadline_time", "target", "how_to_apply",
  ];
  const SCHEMA_ORDER = ["id", "source", "channel", "url", "posted_at", ...AI_FIELDS, "collected_at"];

  const DATE_RE = /^\s*(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*일?\s*$/;
  const TIME_RE = /^\s*(\d{1,2})\s*[:시]\s*(\d{2})?\s*분?\s*$/;

  const pad = (n) => String(n).padStart(2, "0");

  function normalizeDate(value) {
    if (value === null || value === undefined) return null;
    const m = DATE_RE.exec(String(value));
    if (!m) return null;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    const dt = new Date(Date.UTC(y, mo - 1, d));
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return null;
    return `${y}-${pad(mo)}-${pad(d)}`;
  }

  function normalizeTime(value) {
    if (value === null || value === undefined) return null;
    const m = TIME_RE.exec(String(value));
    if (!m) return null;
    let h = Number(m[1]), mi = Number(m[2] || 0);
    if (h > 24 || mi > 59) return null;
    if (h === 24) { h = 23; mi = 59; }
    return `${pad(h)}:${pad(mi)}`;
  }

  function cleanText(value) {
    if (value === null || value === undefined) return null;
    const text = String(value).split(/\s+/).filter(Boolean).join(" ");
    if (!text || ["null", "none"].includes(text.toLowerCase())) return null;
    return text;
  }

  function toBool(value) {
    if (typeof value === "boolean") return value;
    return ["true", "1", "yes", "y"].includes(String(value).trim().toLowerCase());
  }

  function parseResponse(raw) {
    let text = String(raw).trim();
    const fence = /```(?:json)?\s*(\{[\s\S]*\})\s*```/.exec(text);
    if (fence) {
      text = fence[1];
    } else {
      const s = text.indexOf("{"), e = text.lastIndexOf("}");
      if (s === -1 || e === -1) throw new Error("AI 응답에서 JSON을 찾지 못했습니다.");
      text = text.slice(s, e + 1);
    }
    const data = JSON.parse(text);
    const f = {
      is_notice: toBool(data.is_notice),
      title: cleanText(data.title),
      apply_start: normalizeDate(data.apply_start),
      apply_end: normalizeDate(data.apply_end),
      deadline: normalizeDate(data.deadline),
      deadline_time: normalizeTime(data.deadline_time),
      target: cleanText(data.target),
      how_to_apply: cleanText(data.how_to_apply),
    };
    if (f.deadline === null && f.apply_end) f.deadline = f.apply_end;
    if (!f.is_notice) {
      for (const k of AI_FIELDS) if (k !== "is_notice" && k !== "title") f[k] = null;
    }
    return f;
  }

  async function sha1Hex(text) {
    const buf = await crypto.subtle.digest("SHA-1", new TextEncoder().encode(text));
    return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  function isInstagram(url) {
    const host = new URL(url).hostname;
    return host === "instagram.com" || host.endsWith(".instagram.com");
  }

  // 인스타그램 게시물 번호. 주소는 /p/번호/ 와 /계정/p/번호/ 두 가지. 게시물이 아니면 null
  function instagramCode(url) {
    if (!isInstagram(url)) return null;
    const parts = new URL(url).pathname.split("/").filter(Boolean);
    for (const i of [0, 1]) {
      if (["p", "reel", "reels", "tv"].includes(parts[i]) && parts[i + 1]) return parts[i + 1];
    }
    return null;
  }

  async function makeId(url) {
    if (!url) return "unknown_" + Date.now();
    const u = new URL(url);
    const parts = u.pathname.split("/").filter(Boolean);
    const post = instagramCode(url);
    if (post) return `instagram_${post}`;
    const ntt = u.searchParams.get("nttSn");
    if (ntt) return `homepage_${parts[0] || "main"}_${ntt}`;
    return "web_" + (await sha1Hex(url)).slice(0, 10);
  }

  // Gemini 오류를 사용자가 할 일로 바꿔 준다 (원래 오류도 함께)
  function geminiError(status, reason) {
    const badKey = /API key/i.test(reason);
    const help = badKey || status === 401 || status === 403 ? "API 키를 확인해 주세요 (설정)"
      : status === 404 ? "모델 이름을 확인해 주세요 (설정의 모델 칸을 비우면 기본 모델)"
      : status === 429 ? "사용량 한도를 넘었습니다. 잠시 뒤 다시 눌러 주세요"
      : status >= 500 ? "Gemini 서버가 바쁩니다. 잠시 뒤 다시 눌러 주세요"
      : "Gemini 호출 실패";
    return `${help} (${status}: ${reason})`;
  }

  // 게시일 후보(앞쪽 우선) 중 처음으로 날짜로 읽히고 오늘보다 늦지 않은 것. 시각이 있으면 한국 날짜로 바꾼다
  function pickPostedAt(candidates, today) {
    for (const value of candidates || []) {
      if (!value) continue;
      const text = String(value).trim();
      let day = normalizeDate(text);
      if (!day && /^\d{4}-\d{2}-\d{2}T/.test(text)) {
        const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(text);
        const dt = new Date(text);
        day = !hasZone ? normalizeDate(text.slice(0, 10)) : Number.isNaN(dt.getTime()) ? null : todayKst(dt);
      }
      if (day && day <= today) return day;
    }
    return null;
  }

  // 한국 시간 기준 ISO 문자열 (예: 2026-11-27T09:00:00+09:00)
  function nowKst(date = new Date()) {
    const k = new Date(date.getTime() + 9 * 3600 * 1000);
    return `${k.getUTCFullYear()}-${pad(k.getUTCMonth() + 1)}-${pad(k.getUTCDate())}` +
      `T${pad(k.getUTCHours())}:${pad(k.getUTCMinutes())}:${pad(k.getUTCSeconds())}+09:00`;
  }

  function todayKst(date = new Date()) {
    return nowKst(date).slice(0, 10);
  }

  async function makeNotice(fields, { url, channel = null, postedAt = null, source = "extension" }) {
    const notice = {
      id: await makeId(url),
      source,
      channel,
      url,
      posted_at: normalizeDate(postedAt),
      collected_at: nowKst(),
    };
    for (const k of AI_FIELDS) notice[k] = fields[k] ?? null;
    const ordered = {};
    for (const k of SCHEMA_ORDER) ordered[k] = notice[k];
    return ordered;
  }

  function buildUserMessage(text, { url, postedAt, today }) {
    const lines = ["## 공지"];
    if (url) lines.push(`- 원문 링크: ${url}`);
    if (postedAt) lines.push(`- 게시일: ${postedAt}`);
    lines.push(`- 오늘 날짜: ${today}`);
    lines.push("- 본문:");
    lines.push(String(text).trim());
    return lines.join("\n");
  }

  function addDays(isoDate, days) {
    const [y, m, d] = isoDate.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d + days));
    return `${dt.getUTCFullYear()}${pad(dt.getUTCMonth() + 1)}${pad(dt.getUTCDate())}`;
  }

  // 마감 시각이 있으면 그 시각에 끝나는 30분 일정 (src/magami/calendar_sync.py의 EVENT_MINUTES와 같게)
  const EVENT_MINUTES = 30;
  const calTime = (t) => `${t.getUTCFullYear()}${pad(t.getUTCMonth() + 1)}${pad(t.getUTCDate())}` +
    `T${pad(t.getUTCHours())}${pad(t.getUTCMinutes())}00`;

  // 구글 캘린더 "일정 추가" 화면 링크. 로그인 연동 없이 사용자가 직접 저장한다.
  function calendarUrl(notice) {
    if (!notice.deadline) return null;
    const ymd = notice.deadline.replaceAll("-", "");
    let dates;
    if (notice.deadline_time) {
      // 한국 시각 그대로 계산한다 (ctz=Asia/Seoul). 00:10 마감이면 전날 23:40에 시작
      const [y, m, d] = notice.deadline.split("-").map(Number);
      const [h, mi] = notice.deadline_time.split(":").map(Number);
      const end = new Date(Date.UTC(y, m - 1, d, h, mi));
      const start = new Date(end.getTime() - EVENT_MINUTES * 60000);
      dates = `${calTime(start)}/${calTime(end)}`;
    } else {
      dates = `${ymd}/${addDays(notice.deadline, 1)}`;
    }
    const details = [
      notice.apply_start || notice.apply_end
        ? `신청 기간: ${notice.apply_start || "?"} ~ ${notice.apply_end || "?"}` : null,
      notice.target ? `대상: ${notice.target}` : null,
      notice.how_to_apply ? `신청 방법: ${notice.how_to_apply}` : null,
      notice.url ? `원문: ${notice.url}` : null,
      "마감이로 정리함 — 원문과 꼭 대조하세요.",
    ].filter(Boolean).join("\n");
    const params = new URLSearchParams({
      action: "TEMPLATE",
      text: `[마감] ${notice.title || "공지"}`,
      dates,
      details,
      ctz: "Asia/Seoul",
    });
    return `https://calendar.google.com/calendar/render?${params.toString()}`;
  }

  // 사용자가 결과 카드에서 고친 값을 반영한다. 빈칸은 null, 날짜·시각은 형식을 다시 맞춘다.
  const EDITABLE = {
    title: cleanText, target: cleanText, how_to_apply: cleanText,
    apply_start: normalizeDate, apply_end: normalizeDate, deadline: normalizeDate, posted_at: normalizeDate,
    deadline_time: normalizeTime,
  };
  function applyEdits(notice, edits) {
    const out = { ...notice };
    for (const [key, fix] of Object.entries(EDITABLE)) {
      if (key in edits) out[key] = edits[key] === "" ? null : fix(edits[key]);
    }
    // AI가 '공지 아님'으로 봤어도 사용자가 마감일을 넣었으면 공지로 본다
    if (out.deadline) out.is_notice = true;
    return out;
  }

  // "내 마감 목록": 같은 공지(id)는 최신 값으로 바꾸고, 마감일 빠른 순(마감일 없으면 맨 뒤)으로 정렬
  function upsertSaved(list, notice) {
    const rest = (list || []).filter((n) => n.id !== notice.id);
    return sortSaved([...rest, notice]);
  }
  function sortSaved(list) {
    return [...list].sort((a, b) => (a.deadline || "9999-99-99").localeCompare(b.deadline || "9999-99-99"));
  }
  // 오늘 기준 남은 날짜 (D-day). 마감일 없으면 null
  function daysLeft(deadline, today) {
    if (!deadline) return null;
    const toUtc = (s) => { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d); };
    return Math.round((toUtc(deadline) - toUtc(today)) / 86400000);
  }

  return {
    AI_FIELDS, SCHEMA_ORDER, normalizeDate, normalizeTime, parseResponse,
    makeId, isInstagram, instagramCode, makeNotice, buildUserMessage, calendarUrl, nowKst, todayKst,
    applyEdits, geminiError, pickPostedAt, upsertSaved, sortSaved, daysLeft,
  };
})();
