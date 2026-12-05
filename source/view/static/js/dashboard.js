/* Real-time Dashboard synchronization, 4-Level Progress/Rubric Gauge,
 * Pinned Cobalt Month-Grouped Heatmap, Recent Gaps, & Top 10 Sessions — interviewUS */
(() => {
  "use strict";
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback, params = {}) => {
    const val = window.__I18N__?.t?.(key, params);
    return val && val !== key ? val : fallback;
  };

  const root = document.querySelector("[data-dashboard-root]");
  if (!root) return;

  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const initialScript = document.getElementById("dashboard-initial-data");

  let state = null;
  let profileData = null;
  let accountName = "";
  let activeRange = "52w";
  let selectedDate = null;
  let ringRubricPinned = false;
  let pollTimer = null;
  let isFetching = false;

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

  const getMonthsShort = () => isEn
    ? ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    : ["Th1", "Th2", "Th3", "Th4", "Th5", "Th6", "Th7", "Th8", "Th9", "Th10", "Th11", "Th12"];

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

  /* ---- 1. Greeting, Sync & Priority Card ---- */
  function renderGreeting() {
    const heading = $("[data-dash-greeting]");
    if (!heading) return;
    if (accountName) {
      heading.removeAttribute("data-i18n-phrase");
      heading.textContent = isEn
        ? `Hello ${accountName} — continue practicing today`
        : `Chào ${accountName} — tiếp tục luyện tập hôm nay`;
    } else {
      heading.textContent = isEn
        ? "Today — continue practicing"
        : localeText("Hôm nay — tiếp tục luyện tập");
    }
  }

  function renderHeroAndPriority(data) {
    renderGreeting();
    const syncText = $("[data-dash-sync-text]");
    if (syncText) {
      syncText.classList.remove("is-error");
      const timeStr = formatTimeHm(data.generated_at);
      syncText.textContent = data.has_pending_evaluations
        ? (isEn ? `Evaluating · ${timeStr}` : `Đang chấm bài · ${timeStr}`)
        : (isEn ? `Synced ${timeStr}` : `Đồng bộ ${timeStr}`);
    }

    const nextChip = $("[data-dash-next-chip]");
    const nextTitle = $("[data-dash-next-title]");
    const nextDesc = $("[data-dash-next-desc]");
    const nextActions = $("[data-dash-next-actions]");

    const items = Array.isArray(data.recent_sessions) ? data.recent_sessions : [];
    const resumeItem = data.resume_session_id
      ? items.find((it) => it.session_id === data.resume_session_id)
      : null;

    if (data.resume_session_id) {
      if (nextChip) nextChip.textContent = isEn ? "Next Action · In Progress" : "Việc tiếp theo · Đang dở";
      if (nextTitle) {
        if (resumeItem) {
          const prefix = isEn ? `Continue ${resumeItem.title} · ` : `Tiếp tục ${resumeItem.title} · `;
          const qChunk = el("span", "", isEn
            ? `Question ${resumeItem.current_index + 1} / ${resumeItem.total_questions}`
            : `Câu ${resumeItem.current_index + 1} / ${resumeItem.total_questions}`);
          qChunk.style.whiteSpace = "nowrap";
          nextTitle.replaceChildren(document.createTextNode(prefix), qChunk);
        } else {
          nextTitle.textContent = isEn ? "Resume interview session in progress" : "Tiếp tục phiên phỏng vấn đang dở";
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
        const priBtn = el("a", "btn btn--primary dash-next-btn-pri");
        priBtn.href = `/sessions/${encodeURIComponent(data.resume_session_id)}`;
        priBtn.setAttribute("data-dash-resume-link", "");
        const priLabel = el("span", "", ui("dash.continue_session", isEn ? "Continue session" : "Tiếp tục làm bài"));
        priLabel.setAttribute("data-dash-resume-label", "");
        priBtn.append(playSvg(15), priLabel);
        nextActions.replaceChildren(secBtn, priBtn);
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
        secBtn.href = "/learning-path";
        secBtn.setAttribute("data-dash-resume-link", "");
        const secLabel = el("span", "", isEn ? "Learning Path" : "Lộ trình học");
        secLabel.setAttribute("data-dash-resume-label", "");
        secBtn.append(secLabel);

        const priBtn = el("a", "btn btn--primary dash-next-btn-pri");
        priBtn.href = "/setup";
        priBtn.setAttribute("data-dash-primary-start", "");
        priBtn.append(el("span", "", isEn ? "Start new session" : "Bắt đầu phiên mới"), arrowSvg(16));
        nextActions.replaceChildren(secBtn, priBtn);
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
    const raw = Array.isArray(kpis.difficulty_breakdown) ? kpis.difficulty_breakdown : [];
    const byKey = new Map(raw.map((item) => [item.difficulty, item]));
    return DIFFICULTY_ORDER.map((diff) => {
      const found = byKey.get(diff);
      return found || {
        difficulty: diff,
        solved: 0,
        total: 0,
        attempting: 0,
        decidable_evaluations_count: 0,
        rubric_average_percent: null,
      };
    });
  }

  function renderStatsCard(kpis) {
    const breakdown = normalizeBreakdown(kpis);
    const svg = $("[data-dash-ring-svg]");

    // Draw 4-segment open-bottom horseshoe arc (135deg -> 405deg = 270deg sweep)
    if (svg && document.createElementNS) {
      const cx = 100;
      const cy = 100;
      const r = 82;
      const startDeg = 136;
      const totalSweep = 268;
      const gapDeg = 8;
      const usableDeg = totalSweep - gapDeg * (breakdown.length - 1);
      const minDeg = 32;

      const sumTotals = breakdown.reduce((acc, item) => acc + Math.max(0, Number(item.total || 0)), 0);
      const zeroCount = breakdown.filter((item) => Number(item.total || 0) <= 0).length;
      const nonZeroBudget = Math.max(0, usableDeg - zeroCount * minDeg);

      const spans = breakdown.map((item) => {
        const total = Math.max(0, Number(item.total || 0));
        if (sumTotals <= 0) return usableDeg / breakdown.length;
        if (total <= 0) return minDeg;
        return Math.max(minDeg, (total / sumTotals) * nonZeroBudget);
      });

      const spanSum = spans.reduce((a, b) => a + b, 0) || usableDeg;
      const scale = usableDeg / spanSum;

      const frag = document.createDocumentFragment();
      let cursor = startDeg;

      breakdown.forEach((item, idx) => {
        const segSpan = spans[idx] * scale;
        const segStart = cursor;
        const segEnd = cursor + segSpan;
        cursor = segEnd + gapDeg;

        // Background track arc
        frag.append(svgEl("path", {
          class: `dash-ring-arc-track dash-ring-arc-track--${item.difficulty}`,
          d: describeArc(cx, cy, r, segStart, segEnd),
          "stroke-width": "8",
        }));

        // Active solved progress arc
        const total = Math.max(0, Number(item.total || 0));
        const solved = Math.max(0, Math.min(total, Number(item.solved || 0)));
        if (total > 0 && solved > 0) {
          const fillSpan = Math.max(3, segSpan * (solved / total));
          frag.append(svgEl("path", {
            class: `dash-ring-arc-fill dash-ring-arc-fill--${item.difficulty}`,
            d: describeArc(cx, cy, r, segStart, Math.min(segEnd, segStart + fillSpan)),
            "stroke-width": "8",
          }));
        }
      });

      svg.replaceChildren(frag);
    }

    // Center Solved View
    const qSolved = $("[data-dash-q-solved]");
    const qTotal = $("[data-dash-q-total]");
    const attLabel = $("[data-dash-attempting-label]");
    if (qSolved) qSolved.textContent = String(kpis.unique_questions_solved ?? 0);
    if (qTotal) qTotal.textContent = String(kpis.question_bank_total ?? 0);
    if (attLabel) {
      const attCount = Number(kpis.attempting_questions_count ?? 0);
      attLabel.textContent = ui("dash.stats_attempting", isEn ? `${attCount} Attempting` : `${attCount} Đang làm`, { n: attCount });
    }

    // Center Rubric View (shown on hover / focus / tap)
    const rubricDisplay = $("[data-dash-rubric-display]");
    const rubricSub = $("[data-dash-rubric-sub]");
    const subsLabel = $("[data-dash-submissions-label]");
    const hasAvg = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;
    if (rubricDisplay) {
      if (hasAvg) {
        const clamped = Math.max(0, Math.min(100, Number(kpis.rubric_average_percent)));
        const [intPart, decPart] = clamped.toFixed(1).split(".");
        rubricDisplay.replaceChildren(
          el("strong", "dash-ring-big", intPart),
          el("span", "dash-ring-dec", `.${decPart}%`),
        );
      } else {
        rubricDisplay.replaceChildren(el("strong", "dash-ring-big", "—"));
      }
    }
    if (rubricSub) {
      if (hasAvg) {
        rubricSub.textContent = ui("dash.stats_rubric", isEn ? "Rubric score" : "Điểm rubric");
      } else if (Number(kpis.pending_evaluations_count || 0) > 0) {
        rubricSub.textContent = ui("dash.pending_count", isEn ? `Evaluating ${kpis.pending_evaluations_count}` : `Đang chấm ${kpis.pending_evaluations_count} câu`, { n: kpis.pending_evaluations_count });
      } else {
        rubricSub.textContent = ui("dash.stats_not_scored", isEn ? "Not scored yet" : "Chưa có điểm");
      }
    }
    if (subsLabel) {
      const totalSubs = Number(kpis.answered_questions_total ?? 0);
      subsLabel.textContent = totalSubs === 1
        ? ui("dash.stats_submissions_one", isEn ? "1 submission" : "1 lượt nộp")
        : ui("dash.stats_submissions_many", isEn ? `${totalSubs} submissions` : `${totalSubs} lượt nộp`, { n: totalSubs });
    }

    // 4 Difficulty Tiles
    const diffList = $("[data-dash-diff-list]");
    if (diffList) {
      const statsCard = $("[data-dash-stats-card]");
      const frag = document.createDocumentFragment();
      for (const tier of breakdown) {
        const tile = el("div", `dash-diff-tile dash-diff-tile--${tier.difficulty}`);
        tile.setAttribute("role", "listitem");
        tile.setAttribute("tabindex", "0");
        tile.dataset.diffTier = tier.difficulty;

        const label = el("span", "dash-diff-tile__label", ui(`dash.diff.${tier.difficulty}`, tier.difficulty));
        const countWrap = el("span", "dash-diff-tile__count");
        countWrap.append(
          el("strong", "", String(tier.solved)),
          el("span", "dash-diff-tile__total", `/${tier.total}`),
        );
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
        tile.addEventListener("focus", highlight);
        tile.addEventListener("blur", clearHighlight);

        frag.append(tile);
      }
      diffList.replaceChildren(frag);
    }

    // Streak stats in heatmap header
    const footerCurrent = $("[data-dash-footer-current]");
    const footerLongest = $("[data-dash-footer-longest]");
    if (footerCurrent) footerCurrent.textContent = String(kpis.current_streak_days ?? 0);
    if (footerLongest) footerLongest.textContent = String(kpis.longest_streak_days ?? 0);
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
    const stage = cell.closest(".dash-hm-stage");
    if (!tip || !stage) return;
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

  function renderHeatmap(heatmap) {
    const gridHost = $("[data-dash-heatmap-grid]");
    const scrollEl = $("[data-dash-heatmap-scroll]");
    const countEl = $("[data-dash-hm-count]");
    const phraseEl = $("[data-dash-hm-phrase]");
    const activeDaysEl = $("[data-dash-hm-active-days]");
    const readout = $("[data-dash-heatmap-readout]");
    if (!gridHost) return;

    const allDays = Array.isArray(heatmap.days) ? heatmap.days : [];
    const is90d = activeRange === "90d";
    const visibleDays = is90d ? allDays.slice(-91) : allDays;

    const totalActs = Number(is90d ? heatmap.total_activities_90d : heatmap.total_activities_52w) || 0;
    if (countEl) countEl.textContent = String(totalActs);
    if (phraseEl) {
      const key = is90d
        ? (totalActs === 1 ? "dash.heatmap_past_90d_one" : "dash.heatmap_past_90d")
        : (totalActs === 1 ? "dash.heatmap_past_year_one" : "dash.heatmap_past_year");
      phraseEl.textContent = ui(
        key,
        is90d
          ? (isEn ? "activities in the past 90 days" : "hoạt động trong 90 ngày qua")
          : (isEn ? "activities in the past one year" : "hoạt động trong 1 năm qua"),
      );
    }

    const activeDays = is90d
      ? (heatmap.total_active_days_90d ?? visibleDays.filter((d) => !d.is_future && d.count > 0).length)
      : (heatmap.total_active_days_52w ?? visibleDays.filter((d) => !d.is_future && d.count > 0).length);
    if (activeDaysEl) activeDaysEl.textContent = String(activeDays);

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
    let selectedDayObj = null;

    for (const monthKey of monthsOrder) {
      const daysInMonth = monthBuckets.get(monthKey) || [];
      if (!daysInMonth.length) continue;

      const monthWrap = el("div", "dash-hm-month");
      const monthGrid = el("div", "dash-hm-month__grid");

      // Leading weekday pads so row 0 is always Monday and row 6 is Sunday
      const leadPads = Math.max(0, Math.min(6, Number(daysInMonth[0].weekday_index || 0)));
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
          selectedDayObj = day;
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
          btn.setAttribute("aria-disabled", "true");
        } else {
          const onInspect = () => {
            if (readout) readout.textContent = summaryText;
            showTooltipForCell(btn, tooltipText);
          };
          btn.addEventListener("mouseenter", onInspect);
          btn.addEventListener("focus", onInspect);
          btn.addEventListener("mouseleave", hideTooltip);
          btn.addEventListener("blur", hideTooltip);
          btn.addEventListener("click", () => {
            selectedDate = selectedDate === day.date ? null : day.date;
            $$(".dash-cell.is-selected").forEach((item) => item.classList.remove("is-selected"));
            if (selectedDate === day.date) {
              btn.classList.add("is-selected");
              onInspect();
            } else {
              hideTooltip();
              if (readout) {
                const todayObj = visibleDays.find((d) => d.is_today);
                readout.textContent = todayObj
                  ? formatDayReadout(todayObj)
                  : formatDayReadout(null);
              }
            }
          });
        }
        monthGrid.append(btn);
      }

      const monthIdx = Math.max(0, Math.min(11, Number(monthKey.slice(5, 7)) - 1));
      const monthLabel = el("span", "dash-hm-month__label", monthsShort[monthIdx] || monthKey);
      monthWrap.append(monthGrid, monthLabel);
      frag.append(monthWrap);
    }

    gridHost.replaceChildren(frag);
    hideTooltip();

    if (readout) {
      if (selectedDayObj) {
        readout.textContent = formatDayReadout(selectedDayObj);
      } else {
        const todayObj = visibleDays.find((d) => d.is_today);
        readout.textContent = todayObj ? formatDayReadout(todayObj) : formatDayReadout(null);
      }
    }

    // Auto-scroll to the rightmost (most recent) month when horizontally scrollable (e.g. 390px mobile)
    if (scrollEl) {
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

  /* ---- 5. Recent Interview Sessions (Up to 10 Rows) ---- */
  function buildStatusChip(item) {
    if (item.state === "in_progress") {
      return el("span", "dash-status-chip dash-status-chip--progress", isEn ? "In progress" : "Đang dở");
    }
    if (item.state === "completed") {
      return el(
        "span",
        "dash-status-chip dash-status-chip--met",
        item.has_pending_evaluations
          ? (isEn ? "Scoring" : "Đang chấm")
          : (isEn ? "Completed" : "Hoàn tất"),
      );
    }
    if (item.state === "ended_early") {
      return el("span", "dash-status-chip dash-status-chip--ended", isEn ? "Ended early" : "Kết thúc sớm");
    }
    if (item.state === "expired") {
      return el("span", "dash-status-chip dash-status-chip--error", isEn ? "Expired" : "Đã hết hạn");
    }
    return el("span", "dash-status-chip dash-status-chip--ended", isEn ? "Saved" : "Đã lưu");
  }

  function renderSessions(data) {
    const host = $("[data-dash-sessions-host]");
    if (!host) return;

    const items = Array.isArray(data.recent_sessions) ? data.recent_sessions.slice(0, 10) : [];
    if (!items.length) {
      const box = el("div", "dash-empty-sessions");
      const copy = el("div", "dash-empty-sessions__copy");
      copy.append(
        el("strong", "", isEn ? "No practice sessions yet on this browser." : ui("phrase.689124faee37", "Chưa có phiên luyện tập nào trên trình duyệt này.")),
        el(
          "p",
          "text-secondary",
          isEn
            ? "Start your first mock interview session to track rubric results, active streaks, and practice consistency here."
            : "Bắt đầu phiên phỏng vấn thử đầu tiên để hệ thống ghi nhận kết quả theo tiêu chí, chuỗi ngày luyện tập và lịch sử chuyên cần tại đây.",
        ),
      );
      const actions = el("div", "action-row");
      const startBtn = el("a", "btn btn--secondary", isEn ? "Set up your first session" : "Thiết lập phiên đầu tiên");
      startBtn.href = "/setup";
      const bankBtn = el("a", "btn btn--ghost", isEn ? "Browse question bank" : "Xem kho câu hỏi");
      bankBtn.href = "/question-bank";
      actions.append(startBtn, bankBtn);
      box.append(copy, actions);
      host.replaceChildren(box);
      return;
    }

    const list = el("ul", "dash-session-list");
    for (const item of items) {
      const li = el("li", "dash-session-row");
      li.dataset.sessionId = item.session_id;

      const main = el("div", "dash-session-row__main");
      main.append(el("span", "dash-session-row__title", item.title));

      const right = el("div", "dash-session-row__right");
      const link = el("a", "v2-inline-link dash-session-row__link");
      link.href = item.action_url;
      link.append(el("span", "", localeText(item.action_label)), arrowSvg(14));

      right.append(buildStatusChip(item), link);
      li.append(main, right);
      list.append(li);
    }
    host.replaceChildren(list);
  }

  function renderAll(data) {
    state = data;
    renderHeroAndPriority(data);
    renderStatsCard(data.kpis);
    renderHeatmap(data.heatmap);
    renderSessions(data);
    renderRecentGaps();
    scheduleNextPoll();
  }

  async function loadAccountAndGaps() {
    if (typeof window.fetch !== "function") return;
    try {
      const [meRes, profRes] = await Promise.allSettled([
        window.fetch("/auth/me", { headers: { Accept: "application/json" } }),
        window.fetch("/api/profile", { headers: { Accept: "application/json" } }),
      ]);
      if (meRes.status === "fulfilled" && meRes.value.ok) {
        const meJson = await meRes.value.json();
        if (meJson?.authenticated && meJson.display_name) {
          accountName = String(meJson.display_name).trim();
          renderGreeting();
        }
      }
      if (profRes.status === "fulfilled" && profRes.value.ok) {
        profileData = await profRes.value.json();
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
    if (isFetching || !api || typeof api.getDashboard !== "function") return;
    isFetching = true;
    const refreshBtn = $("[data-dash-refresh]");
    if (refreshBtn) {
      refreshBtn.classList.add("is-loading");
      if (isManual) refreshBtn.disabled = true;
    }

    try {
      const fresh = await api.getDashboard();
      renderAll(fresh);
      if (isManual) void loadAccountAndGaps();
    } catch (_error) {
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
    }
  }

  /* ---- Interactive Bindings ---- */
  const ringTrigger = $("[data-dash-ring-trigger]");
  if (ringTrigger) {
    const solvedView = $("[data-dash-ring-solved-view]");
    const rubricView = $("[data-dash-ring-rubric-view]");
    const setRingView = (showRubric) => {
      ringTrigger.classList.toggle("is-rubric-view", showRubric);
      ringTrigger.setAttribute("aria-pressed", String(showRubric));
      solvedView?.setAttribute("aria-hidden", String(showRubric));
      rubricView?.setAttribute("aria-hidden", String(!showRubric));
    };

    ringTrigger.addEventListener("mouseenter", () => setRingView(true));
    ringTrigger.addEventListener("mouseleave", () => setRingView(ringRubricPinned));
    ringTrigger.addEventListener("focus", () => setRingView(true));
    ringTrigger.addEventListener("blur", () => {
      ringRubricPinned = false;
      setRingView(false);
    });
    ringTrigger.addEventListener("click", () => {
      ringRubricPinned = !ringRubricPinned;
      setRingView(ringRubricPinned);
    });
  }

  const rangeSelect = $("[data-dash-range-select]");
  if (rangeSelect) {
    rangeSelect.addEventListener("change", () => {
      const nextRange = rangeSelect.value === "90d" ? "90d" : "52w";
      if (nextRange === activeRange) return;
      activeRange = nextRange;
      if (state) renderHeatmap(state.heatmap);
    });
  }

  $("[data-dash-heatmap-scroll]")?.addEventListener("scroll", hideTooltip, { passive: true });

  $("[data-dash-refresh]")?.addEventListener("click", () => {
    void refreshLive(true);
  });

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      void refreshLive(false);
    } else if (pollTimer !== null) {
      window.clearTimeout(pollTimer);
      pollTimer = null;
    }
  });

  window.addEventListener("focus", () => {
    void refreshLive(false);
  });

  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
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
      renderAll(initialData);
    } catch (_parseErr) {
      void refreshLive(false);
    }
  } else {
    void refreshLive(false);
  }
  void loadAccountAndGaps();
})();
