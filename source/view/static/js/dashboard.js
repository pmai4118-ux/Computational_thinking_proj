/* Real-time Dashboard synchronization, Weekly Rhythm, Recent Gaps, & Heatmap — interviewUS */
(() => {
  "use strict";
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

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
  let pollTimer = null;
  let isFetching = false;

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
    : [
        localeText("Tháng 1"), localeText("Tháng 2"), localeText("Tháng 3"), localeText("Tháng 4"), localeText("Tháng 5"), localeText("Tháng 6"),
        localeText("Tháng 7"), localeText("Tháng 8"), localeText("Tháng 9"), localeText("Tháng 10"), localeText("Tháng 11"), localeText("Tháng 12"),
      ];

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

  function arrowSvg(size = 14) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS ? document.createElementNS(ns, "svg") : null;
    if (!svg) return el("span", "");
    svg.setAttribute("class", "ui-icon");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.75");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M5 12h14m-6-6 6 6-6 6");
    svg.append(path);
    return svg;
  }

  function playSvg(size = 15) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS ? document.createElementNS(ns, "svg") : null;
    if (!svg) return el("span", "");
    svg.setAttribute("class", "ui-icon");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.75");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "m7 4 12 8-12 8V4z");
    svg.append(path);
    return svg;
  }

  function formatDateVi(isoDate, weekdayIndex) {
    const parts = String(isoDate).split("-");
    if (parts.length !== 3) return isoDate;
    const weekday = getWeekdays()[weekdayIndex] || "";
    return `${weekday ? weekday + ", " : ""}${parts[2]}/${parts[1]}/${parts[0]}`;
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
    const label = formatDateVi(day.date, day.weekday_index);
    const prefix = day.is_today ? (isEn ? `Today (${day.date})` : `Hôm nay (${label})`) : label;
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
        const priLabel = el("span", "", isEn ? "Continue session" : "Tiếp tục làm bài");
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

  function renderKpis(kpis, historyTotal) {
    const qSolved = $("[data-dash-q-solved]");
    const qUnit = $("[data-dash-q-unit]");
    const qMeta = $("[data-dash-q-meta]");

    if (qSolved) qSolved.textContent = String(kpis.unique_questions_solved);
    if (qUnit) qUnit.textContent = isEn ? enUnit(kpis.unique_questions_solved, "question") : "câu";
    if (qMeta) {
      qMeta.textContent = isEn
        ? `Last 7 days: +${kpis.answered_last_7_days} · ${enPlural(historyTotal, "session")}`
        : `7 ngày qua · ${historyTotal} phiên (+${kpis.answered_last_7_days} câu)`;
    }

    const rAvg = $("[data-dash-rubric-avg]");
    const rMeta = $("[data-dash-rubric-meta]");
    const hasAvg = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;
    const avgVal = hasAvg ? Math.max(0, Math.min(100, Number(kpis.rubric_average_percent))) : 0;

    if (rAvg) rAvg.textContent = hasAvg ? `${avgVal.toFixed(1)}%` : "—";
    if (rMeta) {
      if (kpis.pending_evaluations_count > 0) {
        rMeta.textContent = isEn
          ? `Evaluating ${enPlural(kpis.pending_evaluations_count, "saved answer")}`
          : `Đang chấm ${kpis.pending_evaluations_count} câu đã lưu`;
      } else if (kpis.decidable_evaluations_count > 0) {
        const suffix = kpis.unresolved_evaluations_count > 0
          ? (isEn ? ` · Excludes ${kpis.unresolved_evaluations_count} unresolved` : ` · Không tính ${kpis.unresolved_evaluations_count} chưa rõ`)
          : "";
        rMeta.textContent = isEn
          ? `${enPlural(kpis.decidable_evaluations_count, "scored answer")}${suffix}`
          : `Mẫu ${kpis.decidable_evaluations_count} câu đã chấm${suffix}`;
      } else if (kpis.unresolved_evaluations_count > 0) {
        rMeta.textContent = isEn
          ? `${kpis.unresolved_evaluations_count} unresolved (not scored as 0)`
          : `${kpis.unresolved_evaluations_count} câu chưa đủ căn cứ (≠ 0)`;
      } else {
        rMeta.textContent = isEn ? "Complete a session to score" : ui("phrase.f2f9684162fb", "Hoàn tất phiên để chấm điểm");
      }
    }

    const sCurr = $("[data-dash-streak-current]");
    const sUnit = $("[data-dash-streak-unit]");
    const sMeta = $("[data-dash-streak-meta]");

    if (sCurr) sCurr.textContent = String(kpis.current_streak_days);
    if (sUnit) sUnit.textContent = isEn ? enUnit(kpis.current_streak_days, "day") : "ngày";
    if (sMeta) {
      sMeta.textContent = isEn
        ? `Longest: ${enPlural(kpis.longest_streak_days, "day")} · Goal: ${enPlural(kpis.streak_goal_days, "day")}`
        : `Liên tiếp · Kỷ lục ${kpis.longest_streak_days} ngày (mục tiêu ${kpis.streak_goal_days} ngày)`;
    }

    const footerCurrent = $("[data-dash-footer-current]");
    const footerLongest = $("[data-dash-footer-longest]");
    if (footerCurrent) footerCurrent.textContent = isEn ? enPlural(kpis.current_streak_days, "day") : `${kpis.current_streak_days} ngày liên tục`;
    if (footerLongest) footerLongest.textContent = isEn ? enPlural(kpis.longest_streak_days, "day") : `${kpis.longest_streak_days} ngày`;
  }

  function renderWeeklyStreak(heatmap) {
    const host = $("[data-dash-week-days]");
    if (!host) return;
    const days = Array.isArray(heatmap.days) ? heatmap.days.slice(-7) : [];
    const labels = isEn ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] : ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

    let maxCount = 1;
    let sumCount = 0;
    let peakDay = null;
    for (const d of days) {
      if (!d.is_future) {
        sumCount += Number(d.count || 0);
        if (d.count > maxCount) maxCount = d.count;
        if (d.count > 0 && (!peakDay || d.count > peakDay.count)) {
          peakDay = d;
        }
      }
    }

    const fragment = document.createDocumentFragment();
    for (const day of days) {
      const active = day.count > 0 && !day.is_future;
      const item = el("li", "dash-week-day");
      item.classList.toggle("is-active", active);
      item.classList.toggle("is-today", Boolean(day.is_today));
      item.classList.toggle("is-future", Boolean(day.is_future));

      const status = isEn
        ? (day.is_future ? "Upcoming" : active ? enPlural(day.count, "activity", "activities") : "Not practiced")
        : (day.is_future ? "Chưa đến ngày" : active ? `${day.count} hoạt động` : "Chưa luyện tập");
      item.setAttribute("aria-label", `${formatDateVi(day.date, day.weekday_index)}: ${status}`);
      if (day.is_today) item.setAttribute("aria-current", "date");

      const val = el("span", "dash-week-day__val", active ? String(day.count) : "–");
      val.setAttribute("aria-hidden", "true");

      const track = el("span", "dash-week-day__track");
      track.setAttribute("aria-hidden", "true");
      const bar = el("span", "dash-week-day__bar");
      const rawH = active ? Math.ceil((day.count / maxCount) * 84) : 2;
      bar.style.height = `${active ? Math.max(20, rawH) : 2}px`;
      track.append(val, bar);

      const label = el("span", "dash-week-day__label", labels[day.weekday_index] || "");
      label.setAttribute("aria-hidden", "true");

      item.append(track, label);
      fragment.append(item);
    }
    host.replaceChildren(fragment);

    const activeCount = days.filter((day) => day.count > 0 && !day.is_future).length;
    const range = $("[data-dash-week-range]");
    if (range && days.length) {
      const shortDate = (day) => `${day.date.slice(8, 10)}/${day.date.slice(5, 7)}`;
      range.textContent = isEn
        ? `Week ${shortDate(days[0])} – ${shortDate(days[days.length - 1])} · Unit: activities`
        : `Tuần ${shortDate(days[0])} – ${shortDate(days[days.length - 1])} · Đơn vị: hoạt động`;
    }

    const note = $("[data-dash-week-note]");
    if (note) {
      if (activeCount > 0 && peakDay) {
        const peakName = getWeekdays()[peakDay.weekday_index] || peakDay.date;
        note.textContent = isEn
          ? `Summary: Practiced ${activeCount}/7 days this week (${enPlural(sumCount, "activity", "activities")}), peaking on ${peakName} (${peakDay.count}).`
          : `Tóm tắt: Bạn đã luyện ${activeCount}/7 ngày tuần này (${sumCount} hoạt động), cao nhất ${peakName} với ${peakDay.count} hoạt động.`;
      } else {
        note.textContent = isEn
          ? "Start a session or submit an answer to log today's practice."
          : "Mở một phiên hoặc nộp bài để ghi nhận ngày luyện tập.";
      }
    }
  }

  function renderRecentGaps() {
    const host = $("[data-dash-gaps-host]");
    if (!host || !profileData) return;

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
      empty.append(
        el(
          "p",
          "",
          hasAnyEvaluated
            ? (isEn
                ? "No priority rubric gaps detected across your evaluated sessions."
                : "Chưa phát hiện tiêu chí thiếu cần ưu tiên trong các phiên đã chấm.")
            : (isEn
                ? "Complete at least one interview session to aggregate grounded strengths and practice gaps here."
                : "Hoàn tất ít nhất một phiên phỏng vấn để hệ thống tổng hợp điểm mạnh và điểm cần luyện thêm tại đây."),
        ),
      );
      const link = el("a", "v2-inline-link");
      link.href = hasAnyEvaluated ? "/profile" : "/setup";
      link.append(
        el("span", "", hasAnyEvaluated ? (isEn ? "View Competency Profile" : "Xem Năng lực của tôi") : (isEn ? "Open Mock Interview" : "Mở Phỏng vấn thử")),
        arrowSvg(14),
      );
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
      const skillLabel = localeText(rawSkill);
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

  function renderHeatmap(heatmap) {
    const canvas = $("[data-dash-heatmap-canvas]");
    const monthsHost = $("[data-dash-heatmap-months]");
    const gridHost = $("[data-dash-heatmap-grid]");
    const totalPill = $("[data-dash-heatmap-total]");
    const readout = $("[data-dash-heatmap-readout]");
    if (!canvas || !monthsHost || !gridHost) return;

    const allDays = Array.isArray(heatmap.days) ? heatmap.days : [];
    const is90d = activeRange === "90d";
    const visibleDays = is90d ? allDays.slice(-91) : allDays;
    const totalCols = Math.max(1, Math.ceil(visibleDays.length / 7));

    canvas.dataset.range = activeRange;
    root.querySelectorAll(".dash-heatmap-weekdays > span").forEach((node, n) => {
      if (n % 2 === 0) {
        node.textContent = isEn
          ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][n]
          : ["T2", "T3", "T4", "T5", "T6", "T7", "CN"][n];
      }
    });

    if (totalPill) {
      totalPill.textContent = is90d
        ? (isEn ? `${enPlural(heatmap.total_activities_90d, "activity", "activities")} · 90 days` : `${heatmap.total_activities_90d} hoạt động · 90 ngày`)
        : (isEn ? `${enPlural(heatmap.total_activities_52w, "activity", "activities")} · 52 weeks` : `${heatmap.total_activities_52w} hoạt động · 52 tuần`);
    }

    const monthFrag = document.createDocumentFragment();
    let prevMonth = -1;
    let lastLabeledCol = -4;

    for (let col = 0; col < totalCols; col++) {
      const cell = el("span", "dash-heatmap-month-label");
      const firstDayOfWeek = visibleDays[col * 7];
      if (firstDayOfWeek && firstDayOfWeek.date) {
        const monthNum = Number(firstDayOfWeek.date.slice(5, 7)) - 1;
        if (monthNum !== prevMonth && col - lastLabeledCol >= (is90d ? 2 : 3)) {
          const monthsShort = getMonthsShort();
          cell.textContent = isEn ? monthsShort[monthNum] : `T${monthNum + 1}`;
          cell.title = monthsShort[monthNum] || "";
          cell.setAttribute("aria-label", cell.title);
          lastLabeledCol = col;
        }
        prevMonth = monthNum;
      }
      monthFrag.append(cell);
    }
    monthsHost.replaceChildren(monthFrag);

    const gridFrag = document.createDocumentFragment();
    let selectedDayObj = null;

    for (const day of visibleDays) {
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
      btn.title = summaryText;
      btn.setAttribute("aria-label", summaryText);

      if (day.is_future) {
        btn.disabled = true;
        btn.setAttribute("aria-disabled", "true");
      } else {
        const showDetails = () => {
          if (readout) readout.textContent = summaryText;
        };
        btn.addEventListener("mouseenter", showDetails);
        btn.addEventListener("focus", showDetails);
        btn.addEventListener("click", () => {
          selectedDate = selectedDate === day.date ? null : day.date;
          $$(".dash-cell.is-selected").forEach((item) => item.classList.remove("is-selected"));
          if (selectedDate === day.date) {
            btn.classList.add("is-selected");
            showDetails();
          } else if (readout) {
            const todayObj = visibleDays.find((d) => d.is_today);
            readout.textContent = todayObj
              ? formatDayReadout(todayObj)
              : ui("phrase.f508bd453b16", "Di chuột hoặc chọn một ô ngày để xem chi tiết hoạt động.");
          }
        });
      }

      gridFrag.append(btn);
    }
    gridHost.replaceChildren(gridFrag);

    if (readout) {
      if (selectedDayObj) {
        readout.textContent = formatDayReadout(selectedDayObj);
      } else {
        const todayObj = visibleDays.find((d) => d.is_today);
        if (todayObj) readout.textContent = formatDayReadout(todayObj);
      }
    }
  }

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

    const items = Array.isArray(data.recent_sessions) ? data.recent_sessions : [];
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
    renderKpis(data.kpis, data.history_total || 0);
    renderHeatmap(data.heatmap);
    renderWeeklyStreak(data.heatmap);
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

  for (const tab of $$("[data-dash-range]")) {
    tab.addEventListener("click", () => {
      const nextRange = tab.dataset.dashRange === "90d" ? "90d" : "52w";
      if (nextRange === activeRange) return;
      activeRange = nextRange;
      for (const btn of $$("[data-dash-range]")) {
        const active = btn.dataset.dashRange === activeRange;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-pressed", String(active));
      }
      if (state) renderHeatmap(state.heatmap);
    });
  }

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
