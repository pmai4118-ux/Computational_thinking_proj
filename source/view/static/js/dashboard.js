/* Real-time Dashboard synchronization, 4-Level Progress/Rubric Gauge,
 * Pinned Cobalt Month-Grouped Heatmap, Recent Gaps, & Top 10 Sessions — interviewUS */
(() => {
  "use strict";
  const localeText = (text) => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback, params = {}) => {
    const val = window.__I18N__?.t?.(key, params);
    if (val && val !== key) return val;
    return String(fallback).replace(/\{([a-zA-Z_]\w*)\}/g, (m, name) =>
      Object.prototype.hasOwnProperty.call(params, name) ? String(params[name]) : m,
    );
  };

  const root = document.querySelector("[data-dashboard-root]");
  if (!root) return;

  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const initialScript = document.getElementById("dashboard-initial-data");

  let state = null;
  let profileData = null;
  let accountName = "";
  let selectedYear = null;
  let selectedDate = null;
  let visibleMonthLimit = 2;
  let ringRubricPinned = false;
  let ringHoverPreview = false;
  let activeProgressTab = "solved";
  let lastYearModalOpener = null;
  let pollTimer = null;
  let isFetching = false;
  let rangeRevision = 0;
  let queuedManualRefresh = false;
  let renderedHeatmapKey = null;
  let renderedHeatmapYear;
  let renderedActivityKey = null;
  const collapsedActivityGroups = new Set();

  const DIFFICULTY_ORDER = ["foundational", "applied", "intermediate", "advanced"];

  const CRITERION_TYPE_LABELS_VI = {
    behavior_explanation: "Giải thích hành vi mã nguồn",
    contract_preservation: "Giữ hợp đồng & hành vi bên gọi",
    test_design: "Thiết kế ca kiểm thử xác minh",
    failure_analysis: "Phân tích lỗi & tranh chấp đồng thời",
    invariant_preservation: "Bảo vệ bất biến dữ liệu chia sẻ",
    correctness_argument: "Lập luận tính đúng đắn",
    complexity_analysis: "Phân tích độ phức tạp thuật toán",
  };

  const CRITERION_TYPE_LABELS_EN = {
    behavior_explanation: "Code behavior explanation",
    contract_preservation: "Contract & caller preservation",
    test_design: "Verification test case design",
    failure_analysis: "Failure & concurrency analysis",
    invariant_preservation: "Shared data invariant preservation",
    correctness_argument: "Correctness reasoning",
    complexity_analysis: "Algorithmic complexity analysis",
  };

  const getWeekdays = () => isEn
    ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    : [localeText("Thứ 2"), localeText("Thứ 3"), localeText("Thứ 4"), localeText("Thứ 5"), localeText("Thứ 6"), localeText("Thứ 7"), "Chủ nhật"];

  const getWeekdaysCompact = () => isEn
    ? [
        ui("dash.weekday_mon", "Mon"),
        "",
        ui("dash.weekday_wed", "Wed"),
        "",
        ui("dash.weekday_fri", "Fri"),
        "",
        ui("dash.weekday_sun", "Sun"),
      ]
    : [
        ui("dash.weekday_mon", "T2"),
        "",
        ui("dash.weekday_wed", "T4"),
        "",
        ui("dash.weekday_fri", "T6"),
        "",
        ui("dash.weekday_sun", "CN"),
      ];

  const getMonthsShort = () => isEn
    ? ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    : ["Th1", "Th2", "Th3", "Th4", "Th5", "Th6", "Th7", "Th8", "Th9", "Th10", "Th11", "Th12"];

  const getMonthsLong = () => isEn
    ? ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    : ["Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6", "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"];

  const $ = (selector) => root.querySelector(selector);
  const $$ = (selector) => Array.from(root.querySelectorAll(selector));
  const enUnit = (count, singular, plural = `${singular}s`) =>
    Number(count) === 1 ? singular : plural;
  const enPlural = (count, singular, plural = `${singular}s`) =>
    `${count} ${enUnit(count, singular, plural)}`;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svgEl(tag, attrs = {}) {
    const ns = "http://www.w3.org/2000/svg";
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) {
      node.setAttribute(k, String(v));
    }
    return node;
  }

  function arrowSvg(size = 14) {
    if (!document.createElementNS) return el("span", "");
    const svg = svgEl("svg", {
      class: "ui-icon", width: size, height: size, viewBox: "0 0 24 24",
      fill: "none", stroke: "currentColor", "stroke-width": "1.75",
      "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true",
    });
    svg.append(svgEl("path", { d: "M5 12h14m-6-6 6 6-6 6" }));
    return svg;
  }

  function playSvg(size = 15) {
    if (!document.createElementNS) return el("span", "");
    const svg = svgEl("svg", {
      class: "ui-icon", width: size, height: size, viewBox: "0 0 24 24",
      fill: "none", stroke: "currentColor", "stroke-width": "1.75",
      "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true",
    });
    svg.append(svgEl("path", { d: "m7 4 12 8-12 8V4z" }));
    return svg;
  }

  function formatDateDmy(isoDate) {
    const parts = String(isoDate).split("-");
    if (parts.length !== 3) return isoDate;
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }

  function formatDateFull(isoDate, weekdayIndex) {
    const dmy = formatDateDmy(isoDate);
    const weekday = getWeekdays()[weekdayIndex] || "";
    return `${weekday ? weekday + ", " : ""}${dmy}`;
  }

  function formatTimeHm(isoTimestamp) {
    const parsed = isoTimestamp ? new Date(isoTimestamp) : new Date();
    if (Number.isNaN(parsed.getTime())) return "";
    return parsed.toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  }

  function isTargetedPractice(item) {
    if (!item) return false;
    const rawKind = String(item.kind_label || "");
    const rawTitle = String(item.title || "");
    return (
      rawKind === "Lượt luyện bổ trợ" ||
      rawKind === "Targeted practice" ||
      /^(Lượt luyện bổ trợ|Targeted practice)\b/i.test(rawTitle)
    );
  }

  function formatActivityTitle(item) {
    if (!item) return "";
    const rawTitle = String(item.title || "");
    const rawKind = String(item.kind_label || "");
    const isPractice = isTargetedPractice(item);
    const isInterview =
      rawKind === "Phiên luyện phỏng vấn" ||
      rawKind === "Mock interview session" ||
      /^(Phiên luyện phỏng vấn|Mock interview session)\b/i.test(rawTitle);

    const ordinalMatch = /#(\d+)/.exec(rawTitle);
    if ((isPractice || isInterview) && ordinalMatch) {
      const ordinal = ordinalMatch[1];
      const kindLabel = isPractice
        ? ui("dash.kind_practice", isEn ? "Targeted practice" : "Lượt luyện bổ trợ")
        : ui("dash.kind_interview", isEn ? "Mock interview session" : "Phiên luyện phỏng vấn");
      const dotIdx = rawTitle.indexOf(" · ");
      const createdSuffix = dotIdx >= 0 ? rawTitle.slice(dotIdx + 3).trim() : "";
      if (createdSuffix) {
        return `${kindLabel} #${ordinal} · ${createdSuffix}`;
      }
      return `${kindLabel} #${ordinal}`;
    }
    const localized = window.__I18N__?.localizeContent?.(rawTitle, "title") ?? localeText(rawTitle);
    return String(localized).replace(/\s*\(\d+\s+(?:questions?|câu hỏi)\)\s*$/i, "").trim();
  }

  function formatSessionTitle(item) {
    if (!item) return "";
    const rawTitle = String(item.title || "");
    const rawKind = String(item.kind_label || "");
    const isPractice =
      rawKind === "Lượt luyện bổ trợ" ||
      rawKind === "Targeted practice" ||
      /^(Lượt luyện bổ trợ|Targeted practice)\b/i.test(rawTitle);
    const isInterview =
      rawKind === "Phiên luyện phỏng vấn" ||
      rawKind === "Mock interview session" ||
      /^(Phiên luyện phỏng vấn|Mock interview session)\b/i.test(rawTitle);

    const ordinalMatch = /#(\d+)/.exec(rawTitle);
    if ((isPractice || isInterview) && ordinalMatch) {
      const ordinal = ordinalMatch[1];
      const kindLabel = isPractice
        ? ui("dash.kind_practice", isEn ? "Targeted practice" : "Lượt luyện bổ trợ")
        : ui("dash.kind_interview", isEn ? "Mock interview session" : "Phiên luyện phỏng vấn");
      if (item.created_label) {
        return `${kindLabel} #${ordinal} · ${item.created_label}`;
      }
      const qTotal = Math.max(1, Number(item.total_questions || 1));
      return isEn
        ? `${kindLabel} #${ordinal} (${enPlural(qTotal, "question")})`
        : `${kindLabel} #${ordinal} (${qTotal} câu hỏi)`;
    }
    return window.__I18N__?.localizeContent?.(rawTitle, "title") ?? localeText(rawTitle);
  }

  function formatSessionActionLabel(item) {
    const raw = String(item?.action_label || "");
    if (raw === "Tiếp tục phiên" || raw === "Continue session") {
      return isEn ? "Continue session" : "Tiếp tục phiên";
    }
    if (raw === "Xem tổng kết" || raw === "View summary") {
      return isEn ? "View summary" : "Xem tổng kết";
    }
    if (raw === "Xem trạng thái" || raw === "View status") {
      return isEn ? "View status" : "Xem trạng thái";
    }
    return localeText(raw);
  }

  function formatDayReadout(day) {
    if (!day) {
      return isEn
        ? "Hover or select a day cell to inspect activity details."
        : ui("phrase.f508bd453b16", "Di chuột hoặc chọn một ô ngày để xem chi tiết hoạt động.");
    }
    const label = formatDateFull(day.date, day.weekday_index);
    const prefix = day.is_today
      ? (isEn ? `Today (${formatDateDmy(day.date)})` : `Hôm nay (${label})`)
      : label;
    if (day.count <= 0) {
      return isEn ? `${prefix}: No practice activity.` : `${prefix}: Chưa có hoạt động luyện tập.`;
    }
    const details = [];
    if (day.answers_count > 0) details.push(isEn ? enPlural(day.answers_count, "answer") : `${day.answers_count} câu trả lời`);
    if (day.sessions_count > 0) details.push(isEn ? enPlural(day.sessions_count, "session") : `${day.sessions_count} phiên mở`);
    return isEn
      ? `${prefix}: ${enPlural(day.count, "activity", "activities")} (${details.join(" · ")})`
      : `${prefix}: ${day.count} hoạt động (${details.join(" · ")})`;
  }

  function formatDayTooltip(day) {
    const dmy = formatDateDmy(day.date);
    if (day.count <= 0) {
      return isEn ? `No activities on ${dmy}` : `Chưa có hoạt động ngày ${dmy}`;
    }
    return isEn
      ? `${enPlural(day.count, "activity", "activities")} on ${dmy}`
      : `${day.count} hoạt động ngày ${dmy}`;
  }

  /* ---- 1. Greeting, Sync, Actions & Streak ---- */
  function renderGreeting() {
    const heading = $("[data-dash-greeting]");
    const userPrefix = $("[data-dash-user-prefix]");
    if (heading) {
      heading.textContent = isEn ? "Today" : localeText("Hôm nay");
    }
    if (userPrefix) {
      if (accountName) {
        userPrefix.textContent = `${accountName} · `;
        userPrefix.hidden = false;
      } else {
        userPrefix.textContent = "";
        userPrefix.hidden = true;
      }
    }
  }

  function renderStreakCard(kpis) {
    const body = $("[data-dash-streak-body]");
    if (!body || !kpis) return;
    const current = Math.max(0, Number(kpis.current_streak_days || 0));
    const longest = Math.max(current, Number(kpis.longest_streak_days || 0));
    const isDemo = root.dataset?.demoMode === "true";

    if (current > 0) {
      const valP = el("p", "dash-streak-card__value");
      const valStrong = el("strong", "", String(current));
      valStrong.setAttribute("data-dash-streak-val", "");
      const unitSpan = el("span", "", isEn ? enUnit(current, "day") : "ngày");
      valP.append(valStrong, unitSpan);

      const metaText = isEn
        ? `Best ${enPlural(longest, "day")}${isDemo ? " · Demo data" : ""}`
        : `Kỷ lục ${longest} ngày${isDemo ? " · Dữ liệu minh họa" : ""}`;
      body.replaceChildren(valP, el("p", "dash-streak-card__meta", metaText));
    } else {
      body.replaceChildren(
        el(
          "p",
          "dash-streak-card__empty",
          isEn
            ? "Submit 1 answer today to start your streak"
            : "Nộp 1 câu hôm nay để bắt đầu chuỗi",
        ),
      );
    }
  }

  function renderMobileKpis(kpis) {
    if (!kpis) return;
    const answeredEl = $("[data-dash-mobile-answered]");
    const sevenDayEl = $("[data-dash-mobile-7d]");
    const rubricEl = $("[data-dash-mobile-rubric]");
    const scoredEl = $("[data-dash-mobile-scored]");
    if (answeredEl) {
      const totalAns = Math.max(0, Number(kpis.answered_questions_total || 0));
      answeredEl.textContent = isEn ? `${totalAns} Qs` : `${totalAns} câu`;
    }
    if (sevenDayEl) {
      const d7 = Math.max(0, Number(kpis.answered_last_7_days || 0));
      sevenDayEl.textContent = isEn ? `+${d7} in 7 days` : `+${d7} trong 7 ngày`;
    }
    if (rubricEl) {
      const hasAvg = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;
      rubricEl.textContent = hasAvg
        ? `${Math.round(Math.max(0, Math.min(100, Number(kpis.rubric_average_percent))))}%`
        : "—";
    }
    if (scoredEl) {
      const dec = Math.max(0, Number(kpis.decidable_evaluations_count || 0));
      scoredEl.textContent = ui("dash.scored_count", isEn ? `${dec} scored` : `${dec} câu đã chấm`, { n: dec });
    }
  }

  function renderHeroAndPriority(data) {
    renderGreeting();
    const datePrefix = $("[data-dash-date-prefix]");
    const todayDay = Array.isArray(data.heatmap?.days)
      ? data.heatmap.days.find((d) => d.is_today)
      : null;
    if (datePrefix && todayDay) {
      datePrefix.textContent = `${formatDateFull(todayDay.date, todayDay.weekday_index)} · `;
    }

    const syncText = $("[data-dash-sync-text]");
    if (syncText) {
      syncText.classList.remove("is-error");
      const timeStr = formatTimeHm(data.generated_at);
      syncText.textContent = data.has_pending_evaluations
        ? (isEn ? `Evaluating · ${timeStr}` : `Đang chấm bài · ${timeStr}`)
        : (isEn ? `Synced ${timeStr}` : `Đồng bộ ${timeStr}`);
    }

    const activeStatus = $("[data-dash-active-status]");
    const nextChip = $("[data-dash-next-chip]");
    const nextTitle = $("[data-dash-next-title]");
    const nextDesc = $("[data-dash-next-desc]");
    const nextActions = $("[data-dash-next-actions]");
    const mobileActions = $("[data-dash-mobile-actions]");

    const items = Array.isArray(data.recent_sessions) ? data.recent_sessions : [];
    const resumeItem = data.resume_session_id
      ? items.find((it) => it.session_id === data.resume_session_id)
      : null;

    if (activeStatus) {
      if (resumeItem) {
        activeStatus.textContent = isEn
          ? ` · Q ${resumeItem.current_index + 1}/${resumeItem.total_questions} in progress`
          : ` · Câu ${resumeItem.current_index + 1}/${resumeItem.total_questions} đang làm`;
        activeStatus.hidden = false;
      } else {
        activeStatus.textContent = "";
        activeStatus.hidden = true;
      }
    }

    if (data.resume_session_id) {
      if (nextChip) {
        nextChip.textContent = resumeItem
          ? (isEn
              ? `Next up · Q ${resumeItem.current_index + 1}/${resumeItem.total_questions}`
              : `Việc tiếp theo · Câu ${resumeItem.current_index + 1}/${resumeItem.total_questions}`)
          : (isEn ? "Next Action · In Progress" : "Việc tiếp theo · Đang thực hiện");
      }
      if (nextTitle) {
        if (resumeItem) {
          const localizedResumeTitle = formatSessionTitle(resumeItem);
          const prefix = isEn ? `Continue ${localizedResumeTitle} · ` : `Tiếp tục ${localizedResumeTitle} · `;
          const qChunk = el("span", "", isEn
            ? `Question ${resumeItem.current_index + 1} / ${resumeItem.total_questions}`
            : `Câu ${resumeItem.current_index + 1} / ${resumeItem.total_questions}`);
          qChunk.style.whiteSpace = "nowrap";
          nextTitle.replaceChildren(document.createTextNode(prefix), qChunk);
        } else {
          nextTitle.textContent = isEn ? "Resume interview session in progress" : "Tiếp tục phiên phỏng vấn đang thực hiện";
        }
      }
      if (nextDesc) {
        nextDesc.textContent = isEn
          ? "Submitted answers stay saved on the server · Current drafts autosave so you can resume anytime."
          : "Câu trả lời đã nộp được giữ trên máy chủ · Bản nháp hiện tại được lưu tự động để bạn tiếp tục ngay.";
      }
      if (nextActions) {
        const secBtn = el("a", "btn btn--secondary dash-next-btn-sec", isEn ? "New session" : "Tạo phiên mới");
        secBtn.href = "/setup";
        secBtn.setAttribute("data-dash-secondary-link", "");
        const priBtn = el("a", "btn btn--primary dash-next-btn-pri");
        priBtn.href = `/sessions/${encodeURIComponent(data.resume_session_id)}`;
        priBtn.setAttribute("data-dash-resume-link", "");
        const priLabel = el("span", "", ui("dash.continue_session", isEn ? "Continue session" : "Tiếp tục làm bài"));
        priLabel.setAttribute("data-dash-resume-label", "");
        priBtn.append(playSvg(15), priLabel);
        nextActions.replaceChildren(secBtn, priBtn);
      }
      if (mobileActions) {
        const mBtn = el("a", "btn btn--primary dash-mobile-next__btn");
        mBtn.href = `/sessions/${encodeURIComponent(data.resume_session_id)}`;
        mBtn.append(playSvg(16), el("span", "", ui("dash.continue_session", isEn ? "Continue session" : "Tiếp tục làm bài")));
        mobileActions.replaceChildren(mBtn);
      }
    } else {
      if (nextChip) nextChip.textContent = isEn ? "Next Action · Ready" : "Việc tiếp theo · Sẵn sàng";
      if (nextTitle) nextTitle.textContent = isEn ? "Start a new mock interview session" : "Bắt đầu phiên phỏng vấn thử mới";
      if (nextDesc) {
        nextDesc.textContent = isEn
          ? "Choose Java Backend or Python Backend to run a mock interview and receive verbatim evidence matching."
          : "Chọn hướng Java Backend hoặc Python Backend để làm phiên phỏng vấn và nhận đối chiếu trích dẫn sau phiên.";
      }
      if (nextActions) {
        const secBtn = el("a", "btn btn--secondary dash-next-btn-sec");
        secBtn.href = "/question-bank";
        secBtn.setAttribute("data-dash-resume-link", "");
        const secLabel = el("span", "", isEn ? "Single-question practice" : "Luyện nhanh 1 câu");
        secLabel.setAttribute("data-dash-resume-label", "");
        secBtn.append(secLabel);

        const priBtn = el("a", "btn btn--primary dash-next-btn-pri");
        priBtn.href = "/setup";
        priBtn.setAttribute("data-dash-primary-start", "");
        priBtn.append(playSvg(15), el("span", "", isEn ? "Start new session" : "Bắt đầu phiên mới"));
        nextActions.replaceChildren(secBtn, priBtn);
      }
      if (mobileActions) {
        const mBtn = el("a", "btn btn--primary dash-mobile-next__btn");
        mBtn.href = "/setup";
        mBtn.append(playSvg(16), el("span", "", isEn ? "Start new session" : "Bắt đầu phiên mới"));
        mobileActions.replaceChildren(mBtn);
      }
    }
  }

  /* ---- 2. LeetCode-Style 4-Level SVG Horseshoe Gauge & Difficulty Tiles ---- */
  function polarToCartesian(cx, cy, r, angleDeg) {
    const rad = (angleDeg * Math.PI) / 180;
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
  }

  function describeArc(cx, cy, r, startAngle, endAngle) {
    const start = polarToCartesian(cx, cy, r, startAngle);
    const end = polarToCartesian(cx, cy, r, endAngle);
    const largeArc = endAngle - startAngle > 180 ? 1 : 0;
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  }

  function normalizeBreakdown(kpis) {
    const raw = Array.isArray(kpis?.difficulty_breakdown) ? kpis.difficulty_breakdown : [];
    const byKey = new Map(raw.map((item) => [item.difficulty, item]));
    return DIFFICULTY_ORDER.map((diff) => {
      const found = byKey.get(diff);
      return found || {
        difficulty: diff,
        solved: 0,
        total: 0,
        family_solved: 0,
        family_total: 0,
        attempting: 0,
        decidable_evaluations_count: 0,
        rubric_average_percent: null,
      };
    });
  }

  function renderStatsCard(kpis) {
    if (!kpis) return;
    const breakdown = normalizeBreakdown(kpis);
    const useFamilies = Number(kpis.question_family_total ?? 0) > 0;
    const getTierTotal = (item) => Math.max(
      0,
      Number((useFamilies ? item.family_total : item.total) ?? item.total ?? 0),
    );
    const getTierSolved = (item) => Math.max(
      0,
      Number((useFamilies ? item.family_solved : item.solved) ?? item.solved ?? 0),
    );
    const svg = $("[data-dash-ring-svg]");

    // Allocate horseshoe sweep across tiers (Solved tab) or single Cobalt arc (Rubric tab)
    if (svg && document.createElementNS) {
      const cx = 100;
      const cy = 100;
      const r = 80;
      const startDeg = 136;
      const totalSweep = 268;
      const frag = document.createDocumentFragment();
      const showRubricArc = activeProgressTab === "rubric";

      if (showRubricArc) {
        frag.append(svgEl("path", {
          class: "dash-ring-arc-track dash-ring-arc-track--rubric",
          d: describeArc(cx, cy, r, startDeg, startDeg + totalSweep),
          "stroke-width": "10",
        }));
        const hasRubric = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;
        if (hasRubric) {
          const pct = Math.max(0, Math.min(100, Number(kpis.rubric_average_percent)));
          if (pct > 0) {
            const fillSpan = Math.max(4, (pct / 100) * totalSweep);
            frag.append(svgEl("path", {
              class: "dash-ring-arc-fill dash-ring-arc-fill--rubric",
              d: describeArc(cx, cy, r, startDeg, Math.min(startDeg + totalSweep, startDeg + fillSpan)),
              "stroke-width": "10",
            }));
          }
        }
      } else {
        const gapDeg = 8;
        const activeTiers = breakdown.filter((item) => getTierTotal(item) > 0);
        const segments = activeTiers.length > 0 ? activeTiers : breakdown;
        const gapCount = Math.max(0, segments.length - 1);
        const usableDeg = Math.max(40, totalSweep - gapDeg * gapCount);
        const minDeg = Math.min(28, usableDeg / Math.max(1, segments.length));
        const sumTotals = segments.reduce((acc, item) => acc + getTierTotal(item), 0);

        const rawSpans = segments.map((item) => {
          const total = getTierTotal(item);
          if (sumTotals <= 0) return usableDeg / segments.length;
          return Math.max(minDeg, (total / sumTotals) * usableDeg);
        });
        const spanSum = rawSpans.reduce((a, b) => a + b, 0) || usableDeg;
        const scale = usableDeg / spanSum;

        let cursor = startDeg;
        segments.forEach((item, idx) => {
          const segSpan = rawSpans[idx] * scale;
          const segStart = cursor;
          const segEnd = cursor + segSpan;
          cursor = segEnd + gapDeg;

          frag.append(svgEl("path", {
            class: `dash-ring-arc-track dash-ring-arc-track--${item.difficulty}`,
            d: describeArc(cx, cy, r, segStart, segEnd),
            "stroke-width": "9",
          }));

          const total = getTierTotal(item);
          const solved = Math.max(0, Math.min(total, getTierSolved(item)));
          if (total > 0 && solved > 0) {
            const fillSpan = solved >= total ? segSpan : Math.max(3, segSpan * (solved / total));
            frag.append(svgEl("path", {
              class: `dash-ring-arc-fill dash-ring-arc-fill--${item.difficulty}`,
              d: describeArc(cx, cy, r, segStart, Math.min(segEnd, segStart + fillSpan)),
              "stroke-width": "9",
            }));
          }
        });
      }

      svg.replaceChildren(frag);
    }

    const solvedCount = Math.max(
      0,
      Number((useFamilies ? kpis.unique_families_solved : kpis.unique_questions_solved) ?? 0),
    );
    const bankTotal = Math.max(
      0,
      Number((useFamilies ? kpis.question_family_total : kpis.question_bank_total) ?? 0),
    );
    const attCount = Math.max(
      0,
      Number((useFamilies ? kpis.unique_families_attempting : kpis.attempting_questions_count) ?? 0),
    );
    const decidableCount = Math.max(0, Number(kpis.decidable_evaluations_count ?? 0));
    const unresolvedCount = Math.max(0, Number(kpis.unresolved_evaluations_count ?? 0));
    const pendingCount = Math.max(0, Number(kpis.pending_evaluations_count ?? 0));
    const hasAvg = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;

    // Center Solved View
    const qSolved = $("[data-dash-q-solved]");
    const qTotal = $("[data-dash-q-total]");
    if (qSolved) qSolved.textContent = String(solvedCount);
    if (qTotal) qTotal.textContent = String(bankTotal);

    // Center Rubric View + Accurate Accessible Name
    const rubricDisplay = $("[data-dash-rubric-display]");
    const rubricSub = $("[data-dash-rubric-sub]");
    let clampedAvgStr = "";
    if (hasAvg) {
      const clamped = Math.max(0, Math.min(100, Number(kpis.rubric_average_percent)));
      clampedAvgStr = clamped.toFixed(1);
    }

    if (rubricDisplay) {
      if (hasAvg) {
        const rounded = Math.round(Math.max(0, Math.min(100, Number(kpis.rubric_average_percent))));
        rubricDisplay.replaceChildren(el("strong", "dash-ring-big", `${rounded}%`));
      } else {
        rubricDisplay.replaceChildren(el("strong", "dash-ring-big", "—"));
      }
    }

    const scoredText = ui(
      "dash.scored_count",
      isEn ? `${decidableCount} scored` : `${decidableCount} câu đã chấm`,
      { n: decidableCount },
    );
    const unresolvedText = ui(
      "dash.unresolved_count",
      isEn ? `${unresolvedCount} unresolved` : `${unresolvedCount} câu chưa đủ căn cứ`,
      { n: unresolvedCount },
    );
    const pendingText = ui(
      "dash.pending_count",
      isEn ? `Evaluating ${pendingCount} questions` : `Đang chấm ${pendingCount} câu`,
      { n: pendingCount },
    );
    const insufficientLabel = ui(
      "dash.stats_insufficient",
      isEn ? "Insufficient evidence" : "Chưa đủ căn cứ",
    );
    const notScoredLabel = ui(
      "dash.stats_not_scored",
      isEn ? "Not scored yet" : "Chưa có điểm",
    );

    if (rubricSub) {
      if (hasAvg) {
        rubricSub.textContent = isEn ? "Average score" : "Điểm trung bình";
      } else if (pendingCount > 0) {
        rubricSub.textContent = pendingText;
      } else if (unresolvedCount > 0) {
        rubricSub.textContent = insufficientLabel;
      } else {
        rubricSub.textContent = notScoredLabel;
      }
    }

    const rubricCountEl = $("[data-dash-rubric-count]");
    const rubricNoteEl = $("[data-dash-rubric-note]");
    const isDemo = root.dataset?.demoMode === "true";
    if (rubricCountEl) {
      if (decidableCount > 0) {
        rubricCountEl.textContent = scoredText;
      } else if (pendingCount > 0) {
        rubricCountEl.textContent = pendingText;
      } else if (unresolvedCount > 0) {
        rubricCountEl.textContent = unresolvedText;
      } else {
        rubricCountEl.textContent = notScoredLabel;
      }
    }
    if (rubricNoteEl) {
      if (hasAvg) {
        const baseNote = isEn
          ? "Average score across questions with sufficient rubric evidence."
          : "Điểm trung bình từ các câu có kết quả đủ căn cứ.";
        const unresSuffix = unresolvedCount > 0
          ? (isEn ? ` (${unresolvedText} excluded — not counted as 0.)` : ` (${unresolvedText}, không tính 0 điểm.)`)
          : "";
        const demoSuffix = isDemo ? (isEn ? " Demo data." : " Dữ liệu minh họa.") : "";
        rubricNoteEl.textContent = `${baseNote}${unresSuffix}${demoSuffix}`;
      } else if (unresolvedCount > 0) {
        rubricNoteEl.textContent = isEn
          ? "Unresolved answers stay separate from zero and are excluded until sufficient evidence is observed."
          : "Các câu chưa đủ căn cứ được tách riêng, không tính 0 điểm vào trung bình.";
      } else {
        rubricNoteEl.textContent = isEn
          ? "Complete and evaluate at least one answer to see your average rubric score here."
          : "Hoàn thành và chấm ít nhất một câu trả lời để xem điểm rubric trung bình tại đây.";
      }
    }

    // Update ringTrigger accessible name cleanly without opposing verb + aria-pressed contradiction
    const ringBtn = $("[data-dash-ring-trigger]");
    if (ringBtn) {
      let rubricAria = notScoredLabel;
      if (hasAvg) {
        rubricAria = `${clampedAvgStr}% (${scoredText}${unresolvedCount > 0 ? `, ${unresolvedText}` : ""})`;
      } else if (pendingCount > 0) {
        rubricAria = pendingText;
      } else if (unresolvedCount > 0) {
        rubricAria = `${insufficientLabel} (${unresolvedText})`;
      }
      ringBtn.setAttribute(
        "aria-label",
        ui(
          "dash.ring_aria_summary",
          isEn
            ? `Rubric score gauge view — Solved ${solvedCount}/${bankTotal}, ${attCount} attempting, Average rubric score: ${rubricAria}`
            : `Chế độ điểm rubric trên vòng tiến độ — Đã giải ${solvedCount}/${bankTotal}, ${attCount} đang làm, Điểm rubric trung bình: ${rubricAria}`,
          { solved: solvedCount, total: bankTotal, attempting: attCount, rubric: rubricAria },
        ),
      );
    }

    // 4 Difficulty Tiles (keep all 4 rendered; compact "Chưa mở" / "Upcoming" for total === 0)
    const diffList = $("[data-dash-diff-list]");
    if (diffList) {
      const statsCard = $("[data-dash-stats-card]");
      const frag = document.createDocumentFragment();
      for (const tier of breakdown) {
        const tierTotal = getTierTotal(tier);
        const tierSolved = getTierSolved(tier);
        const isEmpty = tierTotal <= 0;
        const tile = el("div", `dash-diff-tile dash-diff-tile--${tier.difficulty}${isEmpty ? " is-empty" : ""}`);
        tile.setAttribute("role", "listitem");
        tile.dataset.diffTier = tier.difficulty;

        const label = el("span", "dash-diff-tile__label", ui(`dash.diff.${tier.difficulty}`, tier.difficulty));
        if (isEmpty) {
          const upcoming = el(
            "span",
            "dash-diff-tile__upcoming",
            ui("dash.diff_upcoming", isEn ? "Upcoming" : "Chưa mở"),
          );
          upcoming.setAttribute("data-diff-upcoming", "");
          tile.append(label, upcoming);
        } else {
          const countWrap = el("span", "dash-diff-tile__count");
          const solvedStrong = el("strong", "", String(tierSolved));
          solvedStrong.setAttribute("data-diff-solved", "");
          const totalWrap = el("span", "dash-diff-tile__total");
          const totalNum = el("span", "", String(tierTotal));
          totalNum.setAttribute("data-diff-total", "");
          totalWrap.append(document.createTextNode("/"), totalNum);
          countWrap.append(solvedStrong, totalWrap);
          tile.append(label, countWrap);

          const highlight = () => {
            if (statsCard) statsCard.dataset.activeDiff = tier.difficulty;
            tile.classList.add("is-highlighted");
          };
          const clearHighlight = () => {
            if (statsCard && statsCard.dataset.activeDiff === tier.difficulty) {
              delete statsCard.dataset.activeDiff;
            }
            tile.classList.remove("is-highlighted");
          };
          tile.addEventListener("mouseenter", highlight);
          tile.addEventListener("mouseleave", clearHighlight);
        }

        frag.append(tile);
      }
      diffList.replaceChildren(frag);
    }
  }

  /* ---- 3. Recent Improvement Areas ---- */
  function renderRecentGaps() {
    const host = $("[data-dash-gaps-host]");
    if (!host) return;
    if (!profileData) return;

    const entries = Array.isArray(profileData.entries) ? profileData.entries : [];
    const skillMap = new Map();
    for (const sk of profileData.progression?.skills || []) {
      skillMap.set(sk.skill_id, sk.skill_label || sk.skill_id);
    }

    const gaps = entries
      .filter((entry) => entry.state === "needs_practice")
      .slice(0, 3);

    if (!gaps.length) {
      const empty = el("div", "dash-gaps-empty");
      const hasAnyEvaluated = entries.length > 0;
      const hasCompletedSessions = Boolean(state && Number(state.history_total || 0) > 0);

      let message;
      let linkHref;
      let linkLabel;

      if (hasAnyEvaluated) {
        message = isEn
          ? "No priority rubric gaps detected across your evaluated sessions."
          : "Chưa phát hiện tiêu chí thiếu cần ưu tiên trong các phiên đã chấm.";
        linkHref = "/profile";
        linkLabel = isEn ? "View Competency Profile" : "Xem Năng lực của tôi";
      } else if (hasCompletedSessions) {
        message = ui(
          "dash.gaps_no_evals",
          isEn
            ? "You have completed sessions, but no rubric evaluations are finalized yet. Open a session summary to check evaluation status or start a new session."
            : "Bạn đã có phiên hoàn tất nhưng chưa có bài làm nào được chấm rubric. Mở tổng kết phiên để xem trạng thái chấm hoặc bắt đầu phiên mới.",
        );
        linkHref = "/history";
        linkLabel = isEn ? "View full history" : "Xem tất cả lịch sử";
      } else {
        message = isEn
          ? "Complete at least one interview session to aggregate grounded strengths and practice gaps here."
          : "Hoàn tất ít nhất một phiên phỏng vấn để hệ thống tổng hợp điểm mạnh và điểm cần luyện thêm tại đây.";
        linkHref = "/setup";
        linkLabel = isEn ? "Open Mock Interview" : "Mở Phỏng vấn thử";
      }

      empty.append(el("p", "", message));
      const link = el("a", "v2-inline-link");
      link.href = linkHref;
      link.append(el("span", "", linkLabel), arrowSvg(14));
      empty.append(link);
      host.replaceChildren(empty);
      return;
    }

    const list = el("ul", "dash-gaps-list");
    for (const gap of gaps) {
      const li = el("li", "dash-gap-row");
      const copy = el("div", "dash-gap-row__copy");
      const critLabel = isEn
        ? (CRITERION_TYPE_LABELS_EN[gap.criterion_type] || gap.criterion_type)
        : (CRITERION_TYPE_LABELS_VI[gap.criterion_type] || gap.criterion_type);
      const rawSkill = skillMap.get(gap.skill_id) || gap.skill_id;
      const skillLabel = isEn ? localeText(rawSkill) : rawSkill;
      const dateSuffix = gap.latest_evaluated_at
        ? `${String(gap.latest_evaluated_at).slice(8, 10)}/${String(gap.latest_evaluated_at).slice(5, 7)}`
        : "";
      const evidenceCount = Number(gap.unmet_count || gap.observed_count || 1);
      const metaText = isEn
        ? `${evidenceCount} evidence${dateSuffix ? ` · ${skillLabel} (${dateSuffix})` : ` · ${skillLabel}`}`
        : `${evidenceCount} căn cứ · ${skillLabel}${dateSuffix ? ` (${dateSuffix})` : ""}`;

      copy.append(
        el("strong", "dash-gap-row__title", critLabel),
        el("span", "dash-gap-row__meta", metaText),
      );

      const action = el("a", "v2-inline-link");
      action.href = gap.latest_session_id
        ? `/sessions/${encodeURIComponent(gap.latest_session_id)}/exercises?skill_id=${encodeURIComponent(gap.skill_id)}`
        : "/learning-path";
      action.append(el("span", "", isEn ? "Review" : "Ôn tập"), arrowSvg(14));

      li.append(copy, action);
      list.append(li);
    }
    host.replaceChildren(list);
  }

  /* ---- 4. Pinned LeetCode-Style Cobalt Month-Grouped Heatmap ---- */
  function hideTooltip() {
    const tip = $("[data-dash-hm-tooltip]");
    if (tip) tip.hidden = true;
  }

  function showTooltipForCell(cell, text) {
    const tip = $("[data-dash-hm-tooltip]");
    const stage = cell.closest?.(".dash-hm-stage");
    if (!tip || !stage || typeof stage.getBoundingClientRect !== "function") return;
    tip.textContent = text;
    tip.hidden = false;

    const stageRect = stage.getBoundingClientRect();
    const cellRect = cell.getBoundingClientRect();
    const tipRect = tip.getBoundingClientRect();

    let left = cellRect.left - stageRect.left + cellRect.width / 2 - tipRect.width / 2;
    left = Math.max(4, Math.min(stageRect.width - tipRect.width - 4, left));
    let top = cellRect.top - stageRect.top - tipRect.height - 8;
    if (top < -4) top = cellRect.bottom - stageRect.top + 8;

    tip.style.transform = `translate(${Math.round(left)}px, ${Math.round(top)}px)`;
  }

  function syncWeekdayAxisLabels() {
    const weekdaysHost = $("[data-dash-hm-weekdays]");
    if (!weekdaysHost) return;
    const labels = getWeekdaysCompact();
    const spans = Array.from(weekdaysHost.children || []);
    if (spans.length === 7) {
      labels.forEach((lbl, idx) => {
        spans[idx].textContent = lbl;
      });
    }
  }

  function syncYearOptions(heatmap) {
    const select = $("[data-dash-range-select]");
    if (!select) return;
    const years = Array.isArray(heatmap.available_years) ? heatmap.available_years : [];
    const activeVal = selectedYear === null ? "" : String(selectedYear);
    const frag = document.createDocumentFragment();
    const pastOpt = document.createElement("option");
    pastOpt.value = "";
    pastOpt.textContent = ui("dash.heatmap_range_current", isEn ? "Past year" : "1 năm qua");
    pastOpt.selected = activeVal === "";
    frag.append(pastOpt);
    for (const yr of years) {
      const opt = document.createElement("option");
      opt.value = String(yr);
      opt.textContent = String(yr);
      opt.selected = activeVal === String(yr);
      frag.append(opt);
    }
    select.replaceChildren(frag);
    select.value = activeVal;
  }

  function renderHeatmap(heatmap) {
    const gridHost = $("[data-dash-heatmap-grid]");
    const scrollEl = $("[data-dash-heatmap-scroll]");
    const countEl = $("[data-dash-hm-count]");
    const phraseEl = $("[data-dash-hm-phrase]");
    if (!gridHost || !heatmap) return;

    const renderKey = JSON.stringify([isEn, heatmap]);
    if (renderedHeatmapKey === renderKey) return;
    const focusedDate = document.activeElement?.dataset?.date;
    const heatmapYear = heatmap.selected_year ?? null;
    const rangeChanged = renderedHeatmapYear !== heatmapYear;
    renderedHeatmapKey = renderKey;
    renderedHeatmapYear = heatmapYear;
    syncWeekdayAxisLabels();
    syncYearOptions(heatmap);
    gridHost.setAttribute("role", "group");

    const visibleDays = Array.isArray(heatmap.days) ? heatmap.days : [];
    const totalActs = Number(heatmap.total_activities_52w) || 0;
    const isPastYear = heatmap.selected_year === null || heatmap.selected_year === undefined;

    if (countEl) countEl.textContent = String(totalActs);
    if (phraseEl) {
      if (isPastYear) {
        const key = totalActs === 1 ? "dash.heatmap_past_year_one" : "dash.heatmap_past_year";
        phraseEl.textContent = ui(
          key,
          isEn ? (totalActs === 1 ? "activity in the past one year" : "activities in the past one year") : "hoạt động trong 1 năm qua",
        );
      } else {
        const key = totalActs === 1 ? "dash.heatmap_in_year_one" : "dash.heatmap_in_year";
        phraseEl.textContent = ui(
          key,
          isEn
            ? `${totalActs === 1 ? "activity" : "activities"} in ${heatmap.selected_year}`
            : `hoạt động trong năm ${heatmap.selected_year}`,
          { year: heatmap.selected_year },
        );
      }
    }

    if (selectedDate && !visibleDays.some((d) => !d.is_future && d.date === selectedDate)) {
      selectedDate = null;
    }

    // Group visible days into distinct calendar months (YYYY-MM)
    const monthsOrder = [];
    const monthBuckets = new Map();
    for (const day of visibleDays) {
      const monthKey = String(day.date || "").slice(0, 7);
      if (!monthBuckets.has(monthKey)) {
        monthBuckets.set(monthKey, []);
        monthsOrder.push(monthKey);
      }
      monthBuckets.get(monthKey).push(day);
    }

    const monthsShort = getMonthsShort();
    const frag = document.createDocumentFragment();
    const enabledEntries = [];

    for (const monthKey of monthsOrder) {
      const daysInMonth = monthBuckets.get(monthKey) || [];
      if (!daysInMonth.length) continue;

      const leadPads = Math.max(0, Math.min(6, Number(daysInMonth[0].weekday_index || 0)));
      const cols = Math.max(1, Math.ceil((leadPads + daysInMonth.length) / 7));

      const monthWrap = el("div", "dash-hm-month");
      monthWrap.style?.setProperty?.("--month-cols", String(cols));
      const monthGrid = el("div", "dash-hm-month__grid");

      for (let i = 0; i < leadPads; i++) {
        const pad = el("span", "dash-cell-pad");
        pad.setAttribute("aria-hidden", "true");
        monthGrid.append(pad);
      }

      for (const day of daysInMonth) {
        const btn = document.createElement("button");
        btn.type = "button";
        const classes = ["dash-cell", `dash-cell--l${day.level}`];
        if (day.is_today) classes.push("is-today");
        if (day.is_future) classes.push("is-future");
        if (selectedDate && selectedDate === day.date) {
          classes.push("is-selected");
        }
        btn.className = classes.join(" ");
        btn.dataset.date = day.date;
        btn.dataset.count = String(day.count);
        btn.dataset.answers = String(day.answers_count);
        btn.dataset.sessions = String(day.sessions_count);

        const summaryText = formatDayReadout(day);
        const tooltipText = formatDayTooltip(day);
        btn.setAttribute("aria-label", summaryText);

        if (day.is_future) {
          btn.disabled = true;
          btn.setAttribute("tabindex", "-1");
          btn.setAttribute("aria-disabled", "true");
        } else {
          btn.setAttribute("aria-pressed", String(selectedDate === day.date));
          const entryIdx = enabledEntries.length;
          enabledEntries.push({ day, btn, summaryText, tooltipText });

          const onInspect = () => {
            showTooltipForCell(btn, tooltipText);
          };
          btn.addEventListener("mouseenter", onInspect);
          btn.addEventListener("focus", onInspect);
          btn.addEventListener("mouseleave", hideTooltip);
          btn.addEventListener("blur", hideTooltip);
          btn.addEventListener("click", () => {
            setRovingTabindex(entryIdx);
            selectedDate = selectedDate === day.date ? null : day.date;
            visibleMonthLimit = 2;
            syncSelectedCells();
            if (selectedDate === day.date) {
              onInspect();
            } else {
              hideTooltip();
            }
            if (state) renderContributionActivity(state);
          });
          btn.addEventListener("keydown", (ev) => {
            let nextIdx = null;
            if (ev.key === "ArrowUp") {
              nextIdx = Math.max(0, entryIdx - 1);
            } else if (ev.key === "ArrowDown") {
              nextIdx = Math.min(enabledEntries.length - 1, entryIdx + 1);
            } else if (ev.key === "ArrowLeft") {
              nextIdx = Math.max(0, entryIdx - 7);
            } else if (ev.key === "ArrowRight") {
              nextIdx = Math.min(enabledEntries.length - 1, entryIdx + 7);
            } else if (ev.key === "Home") {
              nextIdx = 0;
            } else if (ev.key === "End") {
              nextIdx = enabledEntries.length - 1;
            }
            if (nextIdx === null) return;
            ev.preventDefault();
            moveRovingSelection(nextIdx);
          });
        }
        monthGrid.append(btn);
      }

      const monthIdx = Math.max(0, Math.min(11, Number(monthKey.slice(5, 7)) - 1));
      const monthLabel = el("span", "dash-hm-month__label", monthsShort[monthIdx] || monthKey);
      monthWrap.append(monthGrid, monthLabel);
      frag.append(monthWrap);
    }

    // Roving tabindex: ONLY ONE enabled cell has tabindex="0"
    const focusedIdx = focusedDate
      ? enabledEntries.findIndex((entry) => entry.day.date === focusedDate)
      : -1;
    let rovingIdx = focusedIdx;
    if (enabledEntries.length > 0) {
      if (rovingIdx < 0 && selectedDate) {
        rovingIdx = enabledEntries.findIndex((e) => e.day.date === selectedDate);
      }
      if (rovingIdx < 0) {
        rovingIdx = enabledEntries.findIndex((e) => e.day.is_today);
      }
      if (rovingIdx < 0) {
        rovingIdx = enabledEntries.length - 1;
      }
      enabledEntries.forEach((entry, idx) => {
        entry.btn.setAttribute("tabindex", idx === rovingIdx ? "0" : "-1");
      });
    }

    function setRovingTabindex(targetIdx) {
      if (!enabledEntries.length) return;
      const clamped = Math.max(0, Math.min(enabledEntries.length - 1, targetIdx));
      if (rovingIdx >= 0 && enabledEntries[rovingIdx]) {
        enabledEntries[rovingIdx].btn.setAttribute("tabindex", "-1");
      }
      rovingIdx = clamped;
      enabledEntries[rovingIdx].btn.setAttribute("tabindex", "0");
    }

    function moveRovingSelection(targetIdx) {
      if (!enabledEntries.length) return;
      setRovingTabindex(targetIdx);
      const target = enabledEntries[rovingIdx];
      selectedDate = target.day.date;
      visibleMonthLimit = 2;
      syncSelectedCells();
      target.btn.focus?.();
      target.btn.scrollIntoView?.({ block: "nearest", inline: "nearest" });
      showTooltipForCell(target.btn, target.tooltipText);
      if (state) renderContributionActivity(state);
    }

    gridHost.replaceChildren(frag);
    hideTooltip();

    if (focusedIdx >= 0) {
      enabledEntries[focusedIdx].btn.focus?.({ preventScroll: true });
    }

    if (scrollEl && rangeChanged && focusedIdx < 0) {
      const scrollRight = () => {
        if (scrollEl.scrollWidth > scrollEl.clientWidth) {
          scrollEl.scrollLeft = scrollEl.scrollWidth;
        }
      };
      if (typeof requestAnimationFrame === "function") {
        requestAnimationFrame(scrollRight);
      } else {
        scrollRight();
      }
    }
  }

  function renderHeatmap4Weeks(heatmap) {
    const host = $("[data-dash-hm4w-grid]");
    const hintEl = $("[data-dash-hm4w-hint]");
    if (!host || !heatmap) return;

    const allDays = Array.isArray(heatmap.days) ? heatmap.days : [];
    if (!allDays.length) {
      host.replaceChildren();
      if (hintEl) {
        hintEl.textContent = isEn
          ? "No activity in the last 4 weeks."
          : "Chưa có hoạt động trong 4 tuần này.";
      }
      return;
    }

    // Build 4 Monday-to-Sunday columns ending on the week containing today (or latest day)
    let anchorIdx = allDays.findIndex((d) => d.is_today);
    if (anchorIdx < 0) anchorIdx = allDays.length - 1;
    const anchorDay = allDays[anchorIdx];
    const endOfAnchorWeekIdx = Math.min(allDays.length - 1, anchorIdx + (6 - Number(anchorDay.weekday_index || 0)));
    const startIdx = Math.max(0, endOfAnchorWeekIdx - 27);
    const slice = allDays.slice(startIdx, endOfAnchorWeekIdx + 1);

    // Group slice into 4 week buckets (Monday = 0 .. Sunday = 6)
    const weeks = [];
    let currentWeek = new Array(7).fill(null);
    for (const day of slice) {
      const wd = Math.max(0, Math.min(6, Number(day.weekday_index || 0)));
      if (wd === 0 && currentWeek.some(Boolean)) {
        weeks.push(currentWeek);
        currentWeek = new Array(7).fill(null);
      }
      currentWeek[wd] = day;
    }
    if (currentWeek.some(Boolean)) weeks.push(currentWeek);
    while (weeks.length > 4) weeks.shift();
    while (weeks.length < 4) weeks.unshift(new Array(7).fill(null));

    const frag = document.createDocumentFragment();

    // Header row: Tuần / Week + 4 DD/MM week-start dates
    const headerRow = el("div", "dash-hm4w__row");
    headerRow.append(el("span", "dash-hm4w__axis", isEn ? "Week" : "Tuần"));
    for (const wk of weeks) {
      const first = wk.find(Boolean);
      const dm = first ? `${String(first.date).slice(8, 10)}/${String(first.date).slice(5, 7)}` : "";
      headerRow.append(el("span", "dash-hm4w__axis", dm));
    }
    frag.append(headerRow);

    const wdLabels = isEn
      ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
      : ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

    let total4w = 0;
    for (let wd = 0; wd < 7; wd++) {
      const row = el("div", "dash-hm4w__row");
      row.append(el("span", "dash-hm4w__axis", wdLabels[wd]));

      for (const wk of weeks) {
        const day = wk[wd];
        const btn = document.createElement("button");
        btn.type = "button";
        if (!day) {
          btn.className = "dash-hm4w__cell is-future";
          btn.disabled = true;
          btn.setAttribute("aria-hidden", "true");
          btn.setAttribute("tabindex", "-1");
        } else {
          if (!day.is_future) total4w += Number(day.count || 0);
          const cls = ["dash-hm4w__cell", `dash-cell--l${day.level}`];
          if (day.is_today) cls.push("is-today");
          if (day.is_future) cls.push("is-future");
          if (selectedDate && selectedDate === day.date) cls.push("is-selected");
          btn.className = cls.join(" ");
          btn.dataset.date = day.date;
          btn.setAttribute("aria-label", formatDayReadout(day));
          btn.title = formatDayTooltip(day);

          if (day.is_future) {
            btn.disabled = true;
            btn.setAttribute("aria-disabled", "true");
            btn.setAttribute("tabindex", "-1");
          } else {
            btn.setAttribute("aria-pressed", String(selectedDate === day.date));
            btn.addEventListener("click", () => {
              selectedDate = selectedDate === day.date ? null : day.date;
              visibleMonthLimit = 2;
              syncSelectedCells();
              if (state) renderContributionActivity(state);
            });
          }
        }
        row.append(btn);
      }
      frag.append(row);
    }

    host.replaceChildren(frag);
    if (hintEl) {
      hintEl.textContent = total4w > 0
        ? (isEn ? "Select a day to filter the activity list beside it." : "Chọn ngày để lọc danh sách bên cạnh.")
        : (isEn ? "No activity in the last 4 weeks." : "Chưa có hoạt động trong 4 tuần này.");
    }
  }

  function syncSelectedCells() {
    $$(".dash-cell:not(:disabled)").forEach((cell) => {
      const isSelected = cell.dataset.date === selectedDate;
      cell.classList.toggle("is-selected", isSelected);
      cell.setAttribute("aria-pressed", String(isSelected));
    });
    $$(".dash-hm4w__cell:not(:disabled)").forEach((cell) => {
      const isSelected = cell.dataset.date === selectedDate;
      cell.classList.toggle("is-selected", isSelected);
      cell.setAttribute("aria-pressed", String(isSelected));
    });
  }

  /* ---- 5. Practice Activities Timeline ---- */
  function activityIconSvg(kind) {
    if (!document.createElementNS) return el("span", "");
    const svg = svgEl("svg", {
      class: "ui-icon", width: 14, height: 14, viewBox: "0 0 24 24",
      fill: "none", stroke: "currentColor", "stroke-width": "1.75",
      "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true",
    });
    let d;
    if (kind === "completed_interview") {
      d = "M22 11.08V12a10 10 0 1 1-5.93-9.14M22 4 12 14.01l-3-3";
    } else if (kind === "completed_practice") {
      d = "M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z";
    } else if (kind === "unfinished") {
      d = "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM12 7v5l3 2";
    } else if (kind === "chevron") {
      d = "m6 9 6 6 6-6";
    } else {
      d = "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6";
    }
    svg.append(svgEl("path", { d }));
    return svg;
  }

  function formatPeriodDate(isoDate) {
    const parts = String(isoDate).split("-");
    if (parts.length !== 3) return { primary: isoDate, year: "" };
    const year = parts[0];
    const monthIdx = Math.max(0, Math.min(11, Number(parts[1]) - 1));
    const dayNum = Number(parts[2]);
    if (isEn) {
      return { primary: `${getMonthsLong()[monthIdx]} ${dayNum},`, year };
    }
    return { primary: `${String(dayNum).padStart(2, "0")}/${parts[1]}/`, year };
  }

  function formatTrackLabel(ev) {
    const raw = String(ev?.track_label || "").trim();
    if (raw === "Java Backend" || raw === "Python Backend") return raw;
    return "Python Backend";
  }

  function trackDotClass(trackLabel) {
    return trackLabel === "Java Backend"
      ? "dash-act-track-dot dash-act-track-dot--java"
      : "dash-act-track-dot dash-act-track-dot--python";
  }

  function buildActivityCategoryGroup(monthKey, iconKind, groupLabel, items) {
    const groupKey = `${monthKey}-${iconKind}`;
    const isExpanded = !collapsedActivityGroups.has(groupKey);
    const group = el("div", "dash-act-group");
    const iconWrap = el("span", "dash-act-node-icon");
    iconWrap.append(activityIconSvg(iconKind));

    const head = el("div", "dash-act-group-head");
    const toggleBtn = el("button", "dash-act-group-toggle");
    toggleBtn.type = "button";
    toggleBtn.setAttribute("aria-expanded", String(isExpanded));
    toggleBtn.setAttribute("aria-controls", `dash-activity-${groupKey}`);
    toggleBtn.setAttribute(
      "aria-label",
      ui("dash.activity_toggle_group", isEn ? "Collapse or expand activity group" : "Thu gọn hoặc mở rộng nhóm hoạt động"),
    );
    toggleBtn.append(activityIconSvg("chevron"));

    head.append(el("p", "dash-act-group-title", groupLabel), toggleBtn);

    const sublist = el("ul", "dash-act-sublist");
    sublist.id = `dash-activity-${groupKey}`;
    sublist.hidden = !isExpanded;
    for (const ev of items) {
      const li = el("li", "dash-act-session-row");
      const left = el("div", "dash-act-session-row__left");
      left.append(activityIconSvg(isTargetedPractice(ev) ? "completed_practice" : "completed_interview"));
      const link = el("a", "dash-act-link", formatActivityTitle(ev));
      link.href = ev.action_url;
      left.append(link);

      const right = el("div", "dash-act-session-row__right");
      const statusPillClass = ev.state === "completed"
        ? "dash-act-status-pill dash-act-status-pill--completed"
        : ev.state === "in_progress"
          ? "dash-act-status-pill dash-act-status-pill--in_progress"
          : "dash-act-status-pill dash-act-status-pill--ended";
      const statusPillText = ev.state === "completed"
        ? (isEn ? "Completed" : "Hoàn tất")
        : ev.state === "in_progress"
          ? (isEn ? "In progress" : "Đang dở")
          : (isEn ? "Ended early" : "Kết thúc sớm");
      right.append(el("span", statusPillClass, statusPillText));

      const trackLabel = formatTrackLabel(ev);
      const trackWrap = el("span", "dash-act-track");
      trackWrap.append(
        el("span", trackDotClass(trackLabel)),
        document.createTextNode(trackLabel),
      );
      right.append(trackWrap);

      li.append(left, right);
      sublist.append(li);
    }

    toggleBtn.addEventListener("click", () => {
      const open = toggleBtn.getAttribute("aria-expanded") !== "true";
      if (open) collapsedActivityGroups.delete(groupKey);
      else collapsedActivityGroups.add(groupKey);
      toggleBtn.setAttribute("aria-expanded", String(open));
      sublist.hidden = !open;
    });

    group.append(iconWrap, head, sublist);
    return group;
  }

  function buildActivityMonthBlock(monthKey, sessions) {
    const monthIdx = Math.max(0, Math.min(11, Number(monthKey.slice(5, 7)) - 1));
    const yearStr = monthKey.slice(0, 4);
    const period = el("div", "dash-act-period");

    const heading = el("h3", "dash-act-period-head");
    heading.append(
      document.createTextNode(`${getMonthsLong()[monthIdx]} `),
      el("span", "", yearStr),
    );
    period.append(heading);

    const rail = el("div", "dash-act-rail");

    const completedInterviews = sessions.filter((ev) => ev.state === "completed" && !isTargetedPractice(ev));
    const completedPractice = sessions.filter((ev) => ev.state === "completed" && isTargetedPractice(ev));
    const unfinishedActivities = sessions.filter((ev) => ev.state !== "completed");

    if (completedInterviews.length > 0) {
      const n = completedInterviews.length;
      const label = n === 1
        ? ui("dash.activity_completed_interviews_one", isEn ? "1 interview session · Now complete" : "1 phiên phỏng vấn · Hiện đã hoàn thành")
        : ui(
            "dash.activity_completed_interviews",
            isEn ? `${n} interview sessions · Now complete` : `${n} phiên phỏng vấn · Hiện đã hoàn thành`,
            { count: n },
          );
      rail.append(buildActivityCategoryGroup(monthKey, "completed_interview", label, completedInterviews));
    }

    if (completedPractice.length > 0) {
      const n = completedPractice.length;
      const label = n === 1
        ? ui("dash.activity_completed_practice_one", isEn ? "1 targeted practice session · Now complete" : "1 lượt luyện bổ trợ · Hiện đã hoàn thành")
        : ui(
            "dash.activity_completed_practice",
            isEn ? `${n} targeted practice sessions · Now complete` : `${n} lượt luyện bổ trợ · Hiện đã hoàn thành`,
            { count: n },
          );
      rail.append(buildActivityCategoryGroup(monthKey, "completed_practice", label, completedPractice));
    }

    if (unfinishedActivities.length > 0) {
      const n = unfinishedActivities.length;
      const label = n === 1
        ? ui("dash.activity_unfinished_one", isEn ? "1 activity · Still incomplete" : "1 hoạt động · Hiện chưa hoàn thành")
        : ui(
            "dash.activity_unfinished",
            isEn ? `${n} activities · Still incomplete` : `${n} hoạt động · Hiện chưa hoàn thành`,
            { count: n },
          );
      rail.append(buildActivityCategoryGroup(monthKey, "unfinished", label, unfinishedActivities));
    }

    period.append(rail);
    return period;
  }

  function renderContributionActivity(data) {
    const host = $("[data-dash-activity-host]");
    const filterPill = $("[data-dash-activity-filter]");
    const filterLabel = $("[data-dash-activity-filter-label]");
    const moreBtn = $("[data-dash-activity-more]");
    if (!host) return;

    const allEvents = Array.isArray(data?.activity_events) ? data.activity_events : [];
    const renderKey = JSON.stringify([isEn, selectedDate, selectedDate && accountName, visibleMonthLimit, allEvents]);
    if (renderedActivityKey === renderKey) return;
    renderedActivityKey = renderKey;

    // Update selected-date filter chip
    if (filterPill && filterLabel) {
      if (selectedDate) {
        filterLabel.textContent = ui(
          "dash.activity_filter_from",
          isEn ? `Showing from ${formatDateDmy(selectedDate)} backward` : `Từ ngày ${formatDateDmy(selectedDate)} trở về trước`,
          { date: formatDateDmy(selectedDate) },
        );
        filterPill.hidden = false;
      } else {
        filterPill.hidden = true;
      }
    }

    // Filter events from clicked date backward (inclusive)
    const filteredEvents = selectedDate
      ? allEvents.filter((ev) => String(ev.date || "") <= selectedDate)
      : allEvents;

    const frag = document.createDocumentFragment();

    // When a specific heatmap date is clicked and has 0 activity on that exact day,
    // display the empty-date header before listing earlier months backward.
    if (selectedDate) {
      const hasOnExactDate = filteredEvents.some((ev) => ev.date === selectedDate);
      if (!hasOnExactDate) {
        const emptyPeriod = el("div", "dash-act-period");
        const formatted = formatPeriodDate(selectedDate);
        const head = el("h3", "dash-act-period-head");
        head.append(document.createTextNode(`${formatted.primary} `), el("span", "", formatted.year));
        const emptyText = accountName
          ? ui(
              "dash.activity_empty_day_user",
              isEn ? `${accountName} has no activity yet for this period.` : `${accountName} chưa có hoạt động nào trong ngày này.`,
              { name: accountName },
            )
          : ui(
              "dash.activity_empty_day",
              isEn ? "No activity yet on this date." : "Chưa có hoạt động nào trong ngày này.",
            );
        emptyPeriod.append(head, el("p", "dash-act-empty", emptyText));
        frag.append(emptyPeriod);
      }
    }

    // Deduplicate by session_id (keeping each session's most recent activity on or before selectedDate)
    const uniqueSessions = [];
    const seenSessionIds = new Set();
    for (const ev of filteredEvents) {
      const sid = String(ev.session_id || "");
      if (!sid || seenSessionIds.has(sid)) continue;
      seenSessionIds.add(sid);
      uniqueSessions.push(ev);
    }

    // Group deduplicated sessions newest-first by calendar month (YYYY-MM)
    const monthOrder = [];
    const byMonth = new Map();
    for (const ev of uniqueSessions) {
      const mKey = String(ev.date || "").slice(0, 7);
      if (!mKey) continue;
      if (!byMonth.has(mKey)) {
        byMonth.set(mKey, []);
        monthOrder.push(mKey);
      }
      byMonth.get(mKey).push(ev);
    }

    if (monthOrder.length === 0) {
      if (!selectedDate) {
        const emptyBox = el("div", "dash-act-empty");
        emptyBox.append(
          el(
            "span",
            "",
            ui(
              "dash.activity_empty_year",
              isEn
                ? "No practice sessions yet."
                : "Chưa có phiên phỏng vấn nào.",
            ),
          ),
        );
        const startLink = el("a", "v2-inline-link");
        startLink.href = "/interview";
        startLink.append(
          el("span", "", isEn ? "Open Mock Interview" : "Mở Phỏng vấn thử"),
          arrowSvg(14),
        );
        emptyBox.append(startLink);
        frag.append(emptyBox);
      }
      host.replaceChildren(frag);
      if (moreBtn) moreBtn.hidden = true;
      return;
    }

    const shownMonths = monthOrder.slice(0, visibleMonthLimit);
    for (const mKey of shownMonths) {
      frag.append(buildActivityMonthBlock(mKey, byMonth.get(mKey) || []));
    }

    host.replaceChildren(frag);
    if (moreBtn) {
      moreBtn.hidden = shownMonths.length >= monthOrder.length;
    }
  }

  function renderAll(data) {
    state = data;
    renderHeroAndPriority(data);
    renderStreakCard(data.kpis);
    renderMobileKpis(data.kpis);
    renderStatsCard(data.kpis);
    renderHeatmap4Weeks(data.heatmap);
    renderHeatmap(data.heatmap);
    renderContributionActivity(data);
    renderRecentGaps();
    scheduleNextPoll();
  }

  async function loadAccountAndGaps() {
    const displayLocale = window.__I18N__?.getLocale?.() || (isEn ? "en" : "vi");
    const reqHeaders = { Accept: "application/json" };
    if (displayLocale === "vi" || displayLocale === "en") {
      reqHeaders["X-Display-Locale"] = displayLocale;
    }

    const mePromise = typeof window.fetch === "function"
      ? window.fetch("/auth/me", { credentials: "same-origin", headers: reqHeaders })
      : Promise.reject(new Error("no_fetch"));

    const profPromise = api && typeof api.getProfile === "function"
      ? api.getProfile()
      : (typeof window.fetch === "function"
          ? window.fetch("/api/profile", { credentials: "same-origin", headers: reqHeaders }).then((r) => (r.ok ? r.json() : null))
          : Promise.resolve(null));

    try {
      const [meRes, profRes] = await Promise.allSettled([mePromise, profPromise]);
      if (meRes.status === "fulfilled" && meRes.value && meRes.value.ok) {
        const meJson = await meRes.value.json();
        if (meJson?.authenticated && meJson.display_name) {
          accountName = String(meJson.display_name).trim();
          renderGreeting();
          if (state) renderContributionActivity(state);
        }
      }
      if (profRes.status === "fulfilled" && profRes.value) {
        profileData = profRes.value;
        renderRecentGaps();
      }
    } catch (_err) {
      // Non-critical progressive enhancement
    }
  }

  function scheduleNextPoll() {
    if (pollTimer !== null) {
      window.clearTimeout(pollTimer);
      pollTimer = null;
    }
    if (document.hidden || !api || typeof api.getDashboard !== "function") return;
    const intervalMs = state && state.has_pending_evaluations ? 4000 : 30000;
    pollTimer = window.setTimeout(() => {
      void refreshLive(false);
    }, intervalMs);
  }

  async function refreshLive(isManual = false) {
    if (!api || typeof api.getDashboard !== "function") return;
    if (isFetching) {
      queuedManualRefresh = queuedManualRefresh || isManual;
      return;
    }
    isFetching = true;
    const requestedRevision = rangeRevision;
    const refreshBtn = $("[data-dash-refresh]");
    if (refreshBtn) {
      refreshBtn.classList.add("is-loading");
      if (isManual) refreshBtn.disabled = true;
    }

    try {
      const fresh = await api.getDashboard(selectedYear);
      if (requestedRevision !== rangeRevision) return;
      selectedYear = fresh.heatmap?.selected_year ?? null;
      if (rangeSelect) rangeSelect.value = selectedYear === null ? "" : String(selectedYear);
      if (selectedYear !== (state?.heatmap?.selected_year ?? null)) {
        selectedDate = null;
        visibleMonthLimit = 2;
      }
      renderAll(fresh);
      if (isManual) void loadAccountAndGaps();
    } catch (_error) {
      if (requestedRevision !== rangeRevision) return;
      selectedYear = state?.heatmap?.selected_year ?? null;
      if (rangeSelect) rangeSelect.value = selectedYear === null ? "" : String(selectedYear);
      const syncText = $("[data-dash-sync-text]");
      if (syncText) {
        syncText.classList.add("is-error");
        syncText.textContent = localeText("Chưa cập nhật được dữ liệu mới · đang giữ số liệu gần nhất");
      }
      scheduleNextPoll();
    } finally {
      isFetching = false;
      if (refreshBtn) {
        refreshBtn.classList.remove("is-loading");
        refreshBtn.disabled = false;
      }
      if (requestedRevision !== rangeRevision || queuedManualRefresh) {
        const nextIsManual = queuedManualRefresh;
        queuedManualRefresh = false;
        void refreshLive(nextIsManual);
      }
    }
  }

  /* ---- Interactive Bindings ---- */
  const progressTabs = $$("[data-dash-progress-tab]");
  const diffPanel = $("[data-dash-diff-list]");
  const rubricPanel = $("[data-dash-rubric-panel]");
  const ringTrigger = $("[data-dash-ring-trigger]");

  function syncProgressView() {
    const showRubric = activeProgressTab === "rubric" || ringHoverPreview;
    if (ringTrigger) {
      const solvedView = $("[data-dash-ring-solved-view]");
      const rubricView = $("[data-dash-ring-rubric-view]");
      ringTrigger.classList.toggle("is-rubric-view", showRubric);
      ringTrigger.setAttribute("aria-pressed", String(activeProgressTab === "rubric"));
      solvedView?.setAttribute("aria-hidden", String(showRubric));
      rubricView?.setAttribute("aria-hidden", String(!showRubric));
    }
    if (progressTabs.length) {
      progressTabs.forEach((tab) => {
        const isActive = tab.dataset.dashProgressTab === activeProgressTab;
        tab.classList.toggle("is-active", isActive);
        tab.setAttribute("aria-selected", String(isActive));
      });
      if (diffPanel) diffPanel.hidden = activeProgressTab !== "solved";
      if (rubricPanel) rubricPanel.hidden = activeProgressTab !== "rubric";
    }
  }

  function setProgressTab(nextTab) {
    activeProgressTab = nextTab === "rubric" ? "rubric" : "solved";
    ringRubricPinned = activeProgressTab === "rubric";
    ringHoverPreview = false;
    syncProgressView();
    if (state?.kpis) renderStatsCard(state.kpis);
  }

  progressTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      setProgressTab(tab.dataset.dashProgressTab);
    });
  });

  if (ringTrigger) {
    const isFinePointer = (ev) => {
      if (ev && typeof ev.pointerType === "string" && ev.pointerType) {
        return ev.pointerType === "mouse";
      }
      return Boolean(window.matchMedia?.("(hover: hover) and (pointer: fine)")?.matches);
    };

    ringTrigger.addEventListener("pointerenter", (ev) => {
      if (!isFinePointer(ev) || progressTabs.length > 0) return;
      ringHoverPreview = true;
      syncProgressView();
    });
    ringTrigger.addEventListener("pointerleave", (ev) => {
      if (!isFinePointer(ev) || progressTabs.length > 0) return;
      ringHoverPreview = false;
      syncProgressView();
    });
    ringTrigger.addEventListener("click", () => {
      setProgressTab(activeProgressTab === "rubric" ? "solved" : "rubric");
    });
  }

  // Year Calendar Modal (V3_year_calendar_returning.png)
  const yearModal = $("[data-dash-year-modal]");
  const yearModalOpenBtn = $("[data-dash-year-modal-open]");
  const yearModalCloseEls = $$("[data-dash-year-modal-close]");

  function setYearModalOpen(open) {
    if (!yearModal) return;
    yearModal.hidden = !open;
    if (open) {
      lastYearModalOpener = document.activeElement || yearModalOpenBtn;
      const closeBtn = yearModal.querySelector?.("button[data-dash-year-modal-close]");
      closeBtn?.focus?.({ preventScroll: true });
      const scrollEl = $("[data-dash-heatmap-scroll]");
      if (scrollEl && scrollEl.scrollWidth > scrollEl.clientWidth) {
        scrollEl.scrollLeft = scrollEl.scrollWidth;
      }
    } else {
      hideTooltip();
      setHmInfoOpen(false, false);
      const returnTarget = lastYearModalOpener || yearModalOpenBtn;
      returnTarget?.focus?.({ preventScroll: true });
      lastYearModalOpener = null;
    }
  }

  yearModalOpenBtn?.addEventListener("click", () => setYearModalOpen(true));
  yearModalCloseEls.forEach((btn) => {
    btn.addEventListener("click", () => setYearModalOpen(false));
  });

  // Accessible click/keyboard toggleable Heatmap Info Disclosure + Escape Dismissal for Info & Cell Tooltip
  const hmInfoBtn = $("[data-dash-hm-info-btn]");
  const hmInfoPanel = $("[data-dash-hm-info-panel]");
  const hmInfoWrap = $("[data-dash-hm-info-wrap]");
  const setHmInfoOpen = (open, restoreFocus = false) => {
    if (!hmInfoBtn || !hmInfoPanel) return;
    hmInfoBtn.setAttribute("aria-expanded", String(open));
    hmInfoPanel.hidden = !open;
    if (!open && restoreFocus && document.activeElement !== hmInfoBtn) {
      hmInfoBtn.focus?.({ preventScroll: true });
    }
  };

  if (hmInfoBtn && hmInfoPanel) {
    hmInfoBtn.addEventListener("click", () => {
      const nextOpen = hmInfoBtn.getAttribute("aria-expanded") !== "true";
      setHmInfoOpen(nextOpen);
    });

    document.addEventListener?.("click", (ev) => {
      if (hmInfoPanel.hidden) return;
      const target = ev.target;
      if (hmInfoWrap && typeof hmInfoWrap.contains === "function" && hmInfoWrap.contains(target)) {
        return;
      }
      setHmInfoOpen(false);
    });
  }

  document.addEventListener?.("keydown", (ev) => {
    if (!ev || ev.key !== "Escape") return;
    let dismissed = false;
    if (hmInfoPanel && !hmInfoPanel.hidden) {
      const focusInsidePanel = Boolean(
        hmInfoPanel.contains?.(document.activeElement) && document.activeElement !== hmInfoBtn,
      );
      setHmInfoOpen(false, focusInsidePanel);
      dismissed = true;
    }
    const tip = $("[data-dash-hm-tooltip]");
    if (tip && !tip.hidden) {
      hideTooltip();
      dismissed = true;
    }
    if (yearModal && !yearModal.hidden) {
      if (!dismissed) {
        setYearModalOpen(false);
        dismissed = true;
      }
    } else if (selectedDate) {
      selectedDate = null;
      visibleMonthLimit = 2;
      syncSelectedCells();
      if (state) renderContributionActivity(state);
      dismissed = true;
    }
    if (dismissed) {
      ev.preventDefault?.();
    }
  }, true);

  const rangeSelect = $("[data-dash-range-select]");
  if (rangeSelect) {
    rangeSelect.addEventListener("change", () => {
      const rawVal = String(rangeSelect.value || "").trim();
      const nextYear = rawVal ? Number(rawVal) : null;
      if (nextYear === selectedYear) return;
      selectedYear = Number.isFinite(nextYear) ? nextYear : null;
      rangeRevision += 1;
      void refreshLive(false);
    });
  }

  $("[data-dash-activity-clear]")?.addEventListener("click", () => {
    selectedDate = null;
    visibleMonthLimit = 2;
    syncSelectedCells();
    hideTooltip();
    if (state) renderContributionActivity(state);
  });

  $("[data-dash-activity-more]")?.addEventListener("click", () => {
    visibleMonthLimit += 2;
    if (state) renderContributionActivity(state);
  });

  $("[data-dash-heatmap-scroll]")?.addEventListener("scroll", hideTooltip, { passive: true });

  $("[data-dash-refresh]")?.addEventListener("click", () => {
    void refreshLive(true);
  });

  document.addEventListener?.("visibilitychange", () => {
    if (!document.hidden) {
      void refreshLive(false);
    } else if (pollTimer !== null) {
      window.clearTimeout(pollTimer);
      pollTimer = null;
    }
  });

  window.addEventListener?.("focus", () => {
    void refreshLive(false);
  });

  window.addEventListener?.("pageshow", (event) => {
    if (event && event.persisted) {
      void refreshLive(false);
    }
  });

  document.addEventListener?.("ui:locale-changed", () => {
    isEn = document.documentElement?.lang === "en";
    if (state) renderAll(state);
    void refreshLive(true);
  });

  if (initialScript && initialScript.textContent) {
    try {
      const initialData = JSON.parse(initialScript.textContent);
      selectedYear = initialData.heatmap?.selected_year ?? null;
      renderAll(initialData);
    } catch (_parseErr) {
      void refreshLive(false);
    }
  } else {
    void refreshLive(false);
  }
  void loadAccountAndGaps();
})();
