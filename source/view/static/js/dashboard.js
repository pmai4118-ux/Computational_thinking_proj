/* Live dashboard, weekly goals, question progress and submission history. */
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
  let selectedYear = null;
  const historyPage = window.location?.pathname === "/history";
  let selectedDate = historyPage ? new URL(window.location.href).searchParams.get("day") : null;
  function rememberActivity() {
    if (!historyPage) return;
    const url = new URL(window.location.href);
    for (const [key,value] of [["day",selectedDate],["year",selectedYear]]) {
      if (value) url.searchParams.set(key,value);
      else url.searchParams.delete(key);
    }
    window.history.replaceState(window.history.state,"",url);
  }
  let visibleActivityLimit = 3;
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
    const date = formatDateFull(day.date, day.weekday_index);
    const label = day.is_today ? (isEn ? `Today (${date})` : `Hôm nay (${date})`) : date;
    const count = Number(day.answers_count || 0);
    const submitted = isEn ? enPlural(count, "answer") : `${count} câu đã nộp`;
    const started = day.sessions_count > 0
      ? (isEn ? ` · ${enPlural(day.sessions_count, "session")} started` : ` · ${day.sessions_count} phiên đã mở`)
      : "";
    return `${label} · ${submitted}${started}`;
  }

  // The recommendation and editor share server-rendered, localized form markup.
  // Only replace it when the underlying account or practice state changes.
  let renderedPersonalKey;
  let fetchingPersonal = false;
  async function syncPersonal(data) {
    if (!$("[data-dash-personal]")) return;
    const key = JSON.stringify([
      data.goal, data.progress, data.suggestion, data.has_diagnostic, data.study,
      data.resume_session_id, data.recent_sessions?.find((s) => s.session_id === data.resume_session_id),
      data.kpis.answered_questions_total, data.kpis.evaluated_answers_count,
      data.kpis.current_streak_days, data.kpis.longest_streak_days, data.generated_at.slice(0, 10),
    ]);
    if (!renderedPersonalKey) renderedPersonalKey = key;
    if (renderedPersonalKey === key || fetchingPersonal || $("#goal-editor")?.open) return;
    fetchingPersonal = true;
    try {
      const response = await window.fetch("/dashboard", { credentials: "same-origin", cache: "no-store" });
      if (!response.ok || response.redirected) return;
      const dom = new DOMParser().parseFromString(await response.text(), "text/html");
      if ($("#goal-editor")?.open || state !== data || document.activeElement?.closest?.("[data-dash-personal]")) return;
      for (const part of $$("[data-dash-personal]")) {
        const fresh = dom.querySelector(`[data-dash-personal="${part.dataset.dashPersonal}"]`);
        if (!fresh) continue;
        part.replaceWith(fresh);
      }
      renderedPersonalKey = key;
    } catch {
      // Retry on the next automatic refresh. The last good server state stays usable.
    } finally {
      fetchingPersonal = false;
    }
  }

  function renderSync(_data) {
    // Sync timestamp hidden per UI preference.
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
        rubricNoteEl.textContent = `${baseNote}${unresSuffix}`;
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
      .sort((a, b) => String(b.latest_evaluated_at || "").localeCompare(String(a.latest_evaluated_at || "")))
      .slice(0, 1);

    if (!gaps.length) {
      const empty = el("div", "dash-gaps-empty");
      const message = entries.length
        ? (isEn ? "No priority gaps in your assessed work." : "Chưa có tiêu chí cần ưu tiên cải thiện trong các bài đã chấm.")
        : state?.kpis?.answered_questions_total
          ? (isEn ? "Your feedback will appear when grading is complete." : "Nhận xét sẽ xuất hiện khi bài làm được chấm xong.")
          : ui("dash.gaps_no_sessions", "Hoàn thành một phiên để xem điểm cần cải thiện.");
      empty.append(el("p", "", message));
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
    const focusedDate = gridHost.contains(document.activeElement) ? document.activeElement.dataset.date : null;
    const heatmapYear = heatmap.selected_year ?? null;
    const rangeChanged = renderedHeatmapYear !== heatmapYear;
    renderedHeatmapKey = renderKey;
    renderedHeatmapYear = heatmapYear;
    syncWeekdayAxisLabels();
    syncYearOptions(heatmap);
    gridHost.setAttribute("role", "group");

    const visibleDays = Array.isArray(heatmap.days) ? heatmap.days : [];
    const totalDays = Number(heatmap.total_active_days_52w) || 0;
    const activeCount = $("[data-active-days]");
    if (activeCount) activeCount.textContent = String(totalDays);
    const list = $("[data-practice-days]");
    if (list) {
      const active = visibleDays.filter(day => !day.is_future && day.answers_count > 0);
      list.replaceChildren(...active.reverse().map(day => el("li","",formatDayReadout(day))));
      if (!active.length) list.append(el("li","",ui("practice.none","—")));
    }
    const isPastYear = heatmap.selected_year === null || heatmap.selected_year === undefined;

    if (countEl) countEl.textContent = String(totalDays);
    if (phraseEl) {
      if (isPastYear) {
        const key = totalDays === 1 ? "dash.heatmap_past_year_one" : "dash.heatmap_past_year";
        phraseEl.textContent = ui(
          key,
          isEn ? (totalDays === 1 ? "practice day in the past one year" : "practice days in the past one year") : "ngày luyện trong 1 năm qua",
        );
      } else {
        const key = totalDays === 1 ? "dash.heatmap_in_year_one" : "dash.heatmap_in_year";
        phraseEl.textContent = ui(
          key,
          isEn
            ? `${totalDays === 1 ? "practice day" : "practice days"} in ${heatmap.selected_year}`
            : `ngày luyện trong năm ${heatmap.selected_year}`,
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

        const summaryText = day.is_future ? formatDateFull(day.date,day.weekday_index) : formatDayReadout(day);
        const tooltipText = summaryText;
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
            visibleActivityLimit = 3;
            syncSelectedCells();
            if (yearModal && !yearModal.hidden) {
              setYearModalOpen(false);
            } else if (selectedDate === day.date) {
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
      const monthLabel = el("span", "dash-hm-month__label", `${monthsShort[monthIdx]} ${monthKey.slice(0, 4)}`);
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
      target.btn.focus?.();
      target.btn.scrollIntoView?.({ block: "nearest", inline: "nearest" });
      showTooltipForCell(target.btn, target.tooltipText);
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

  let renderedFourWeeksKey = null;
  function renderHeatmap4Weeks(heatmap) {
    const host = $("[data-dash-hm4w-grid]");
    if (!host || !heatmap || heatmap.selected_year) return;

    // The current-year response ends on Sunday, including disabled future days.
    const days = (heatmap.days || []).slice(-28);
    const key = JSON.stringify([isEn, days]);
    if (renderedFourWeeksKey === key) return;
    renderedFourWeeksKey = key;
    const focusedDate = host.contains(document.activeElement) ? document.activeElement.dataset.date : null;
    const range = $("[data-dash-hm4w-range]");
    const total = $("[data-dash-hm4w-total]");
    const hint = $("[data-dash-hm4w-hint]");
    if (range && days.length) {
      const short = (day) => formatDateDmy(day.date).slice(0, 5);
      range.textContent = `${short(days[0])} – ${short(days[days.length - 1])}`;
    }
    if (total) {
      const n = days.filter((day) => !day.is_future && day.answers_count > 0).length;
      total.textContent = ui(n === 1 ? "goal.active_one" : "goal.active", `${n} ngày luyện`, { n });
    }

    const frag = document.createDocumentFragment();
    const labels = isEn ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] : ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
    for (const label of labels) frag.append(el("span", "dash-hm4w__axis", label));
    const enabled = [];
    const move = (index, focus) => {
      const next = Math.max(0, Math.min(index, enabled.length - 1));
      enabled.forEach((btn, i) => { btn.tabIndex = i === next ? 0 : -1; });
      if (focus) enabled[next]?.focus({ preventScroll: true });
    };
    for (const day of days) {
      const btn = el("button", `dash-hm4w__cell dash-cell--l${day.level}`, String(Number(day.date.slice(-2))));
      btn.type = "button";
      btn.dataset.date = day.date;
      btn.classList.toggle("is-selected", selectedDate === day.date);
      if (day.is_today) {
        btn.classList.add("is-today");
        btn.setAttribute("aria-current", "date");
      }
      frag.append(btn);
      if (day.is_future) {
        btn.classList.add("is-future");
        btn.disabled = true;
        btn.setAttribute("aria-label", formatDateFull(day.date, day.weekday_index));
        continue;
      }
      const index = enabled.push(btn) - 1;
      const readout = formatDayReadout(day);
      btn.setAttribute("aria-label", readout);
      btn.setAttribute("aria-pressed", String(selectedDate === day.date));
      const inspect = () => { if (hint) hint.textContent = readout; };
      const clear = () => { if (hint) hint.textContent = ui("goal.select_date", "Chọn một ngày để lọc lịch sử."); };
      btn.addEventListener("mouseenter", inspect);
      btn.addEventListener("focus", inspect);
      btn.addEventListener("mouseleave", clear);
      btn.addEventListener("blur", clear);
      btn.addEventListener("keydown", (event) => {
        const targets = {
          ArrowLeft: index - 1, ArrowRight: index + 1, ArrowUp: index - 7, ArrowDown: index + 7,
          Home: 0, End: enabled.length - 1,
        };
        if (!Object.hasOwn(targets, event.key)) return;
        event.preventDefault();
        move(targets[event.key], true);
      });
      btn.addEventListener("click", () => {
        move(index, false);
        selectedDate = selectedDate === day.date ? null : day.date;
        visibleActivityLimit = 3;
        syncSelectedCells();
        if (!restoreRecentYear() && state) renderContributionActivity(state);
      });
    }
    host.replaceChildren(frag);
    const current = enabled.findIndex((btn) => btn.dataset.date === (focusedDate || selectedDate));
    move(current < 0 ? enabled.length - 1 : current, Boolean(focusedDate));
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
    const d = kind === "book"
      ? "M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"
      : "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6";
    svg.append(svgEl("path", { d }));
    return svg;
  }

  const titles = JSON.parse(document.getElementById("dash-question-titles")?.textContent || "{}");
  function recentRow(event) {
    const practice = event.session_kind === "practice_single" || event.total_questions === 1;
    const diagnostic = event.session_kind === "diagnostic";
    const done = event.state === "completed";
    const active = event.state === "in_progress";
    const row = el("a", "dash-recent-item");
    row.href = event.action_url;
    row.dataset.sessionId = event.session_id;
    const icon = activityIconSvg(practice ? "book" : "mic");
    const info = el("span", "dash-recent-copy");
    const copyId = String(event.question_id || "").replace(/\.(vi|en)\.v1$/, ".v1");
    let name;
    if (practice) name = titles[copyId] || ui("dash.kind_practice", "Lượt luyện bổ trợ");
    else name = diagnostic ? ui("goal.diagnostic", "Kiểm tra đầu vào") : ui("goal.interview", "Phỏng vấn thử");
    if (!practice || !titles[copyId]) name += ` · ${event.track_label}`;
    const count = Number(event.answers_count || 0);
    const meta = isEn ? `${enPlural(count, "answer")} submitted` : `${count} câu đã nộp`;
    const date = formatDateDmy(event.date);
    info.append(el("strong", "", name), el("small", "", `${date} · ${meta}`));
    const label = done ? (isEn ? "Completed" : "Hoàn thành")
      : active ? (isEn ? "In progress" : "Đang làm")
      : event.state === "expired" ? (isEn ? "Expired" : "Hết hạn")
      : (isEn ? "Ended early" : "Dừng sớm");
    row.append(icon, info, el("span", done ? "dash-recent-state is-done" : "dash-recent-state", label));
    return row;
  }

  function renderContributionActivity(data) {
    const host = $("[data-dash-activity-host]");
    const filterPill = $("[data-dash-activity-filter]");
    const filterLabel = $("[data-dash-activity-filter-label]");
    const moreBtn = $("[data-dash-activity-more]");
    if (!host) return;
    rememberActivity();
    const allEvents = data?.activity_events || [];
    const key = JSON.stringify([isEn, selectedDate, visibleActivityLimit, allEvents]);
    if (renderedActivityKey === key) return;
    renderedActivityKey = key;

    if (filterPill && filterLabel) {
      filterPill.hidden = !selectedDate;
      filterLabel.textContent = selectedDate ? formatDateDmy(selectedDate) : "";
    }
    const events = allEvents.filter((event) =>
      event.event_type === "answers_submitted" && (!selectedDate || event.date === selectedDate)
    );
    const frag = document.createDocumentFragment();
    if (!events.length) {
      const empty = selectedDate
        ? ui("goal.no_answers", "Chưa nộp câu trả lời nào trong ngày này.")
        : ui("goal.activity_empty", "Khi bạn nộp câu đầu tiên, bài làm sẽ xuất hiện ở đây.");
      frag.append(el("p", "dash-act-empty", empty));
    }
    const focusedId = document.activeElement?.dataset?.sessionId;
    const wasMore = moreBtn && document.activeElement === moreBtn;
    const previousCount = host.childElementCount;
    const rows = events.slice(0, visibleActivityLimit).map(recentRow);
    for (const row of rows) frag.append(row);
    host.replaceChildren(frag);
    if (moreBtn) moreBtn.hidden = events.length <= visibleActivityLimit;
    if (focusedId) rows.find((row) => row.dataset.sessionId === focusedId)?.focus?.({ preventScroll: true });
    if (wasMore) rows[previousCount]?.focus?.({ preventScroll: true });
  }

  function renderAll(data) {
    state = data;
    renderSync(data);
    void syncPersonal(data);
    for (const key of ["current_streak_days","longest_streak_days"]) {
      const count = $("[data-" + key + "]");
      if (count) count.textContent = String(data.kpis[key]);
    }
    renderStatsCard(data.kpis);
    renderHeatmap4Weeks(data.heatmap);
    renderHeatmap(data.heatmap);
    renderContributionActivity(data);
    renderRecentGaps();
    scheduleNextPoll();
  }

  async function loadGaps() {
    if (!$("[data-dash-gaps-host]")) return;
    try {
      if (api?.getProfile) profileData = await api.getProfile();
      else if (window.fetch) {
        const result = await window.fetch("/api/profile", {
          headers: { Accept: "application/json", "X-Display-Locale": isEn ? "en" : "vi" },
        });
        if (result.ok) profileData = await result.json();
      }
      if (profileData) renderRecentGaps();
    } catch {
      // Keep the previous gap list while offline.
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
        visibleActivityLimit = 3;
      }
      const refreshGaps = isManual || fresh.kpis.evaluated_answers_count !== state?.kpis?.evaluated_answers_count;
      renderAll(fresh);
      if (refreshGaps) void loadGaps();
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
        tab.tabIndex = isActive ? 0 : -1;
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

  progressTabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      setProgressTab(tab.dataset.dashProgressTab);
    });
    tab.addEventListener("keydown", (event) => {
      const count = progressTabs.length;
      const positions = {
        ArrowLeft: (index + count - 1) % count, ArrowRight: (index + 1) % count,
        Home: 0, End: count - 1,
      };
      if (!Object.hasOwn(positions, event.key)) return;
      event.preventDefault();
      const next = progressTabs[positions[event.key]];
      setProgressTab(next.dataset.dashProgressTab);
      next.focus();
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

  // A past-year API response only contains submissions in that year.
  // Restore the current window when there is no longer a past date filter.
  function restoreRecentYear() {
    if (selectedYear === null) return false;
    selectedYear = null;
    rangeRevision += 1;
    void refreshLive(false);
    return true;
  }

  function setYearModalOpen(open) {
    if (!yearModal) return;
    if (open) {
      lastYearModalOpener = document.activeElement || yearModalOpenBtn;
      yearModal.hidden = false;
      yearModal.showModal?.();
      const closeBtn = yearModal.querySelector?.("button[data-dash-year-modal-close]");
      closeBtn?.focus?.({ preventScroll: true });
      const scrollEl = $("[data-dash-heatmap-scroll]");
      if (scrollEl && scrollEl.scrollWidth > scrollEl.clientWidth) {
        scrollEl.scrollLeft = scrollEl.scrollWidth;
      }
    } else {
      yearModal.close?.();
      yearModal.hidden = true;
      if (!selectedDate) restoreRecentYear();
      hideTooltip();
      setHmInfoOpen(false, false);
      const returnTarget = lastYearModalOpener || yearModalOpenBtn;
      returnTarget?.focus?.({ preventScroll: true });
      lastYearModalOpener = null;
    }
  }

  yearModalOpenBtn?.addEventListener("click", () => setYearModalOpen(true));
  yearModal?.addEventListener("cancel", (event) => {
    event.preventDefault();
    setYearModalOpen(false);
  });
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
    if ($("#goal-editor")?.open) return;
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
      clearDateFilter();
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

  function clearDateFilter() {
    selectedDate = null;
    visibleActivityLimit = 3;
    syncSelectedCells();
    hideTooltip();
    if (!restoreRecentYear() && state) renderContributionActivity(state);
  }

  $("[data-dash-activity-clear]")?.addEventListener("click", clearDateFilter);

  $("[data-dash-activity-more]")?.addEventListener("click", () => {
    visibleActivityLimit += 5;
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
  void loadGaps();
})();
