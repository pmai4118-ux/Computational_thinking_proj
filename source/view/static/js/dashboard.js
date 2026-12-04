/* Real-time Dashboard synchronization & Notebook V2 Weekly Rhythm / Heatmap — interviewUS */
(() => {
  "use strict";

  const root = document.querySelector("[data-dashboard-root]");
  if (!root) return;

  const api = window.InterviewApi;
  const initialScript = document.getElementById("dashboard-initial-data");

  let state = null;
  let activeRange = "52w"; // "52w" | "90d"
  let selectedDate = null;
  let pollTimer = null;
  let isFetching = false;

  const WEEKDAYS_VI = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"];
  const MONTHS_SHORT_VI = [
    "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6",
    "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12",
  ];

  const $ = (selector) => root.querySelector(selector);
  const $$ = (selector) => Array.from(root.querySelectorAll(selector));

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clampPercent(value) {
    if (!Number.isFinite(value)) return 0;
    return Math.max(0, Math.min(100, value));
  }

  function formatDateVi(isoDate, weekdayIndex) {
    const parts = String(isoDate).split("-");
    if (parts.length !== 3) return isoDate;
    const weekday = WEEKDAYS_VI[weekdayIndex] || "";
    return `${weekday ? weekday + ", " : ""}${parts[2]}/${parts[1]}/${parts[0]}`;
  }

  function formatTimeHms(isoTimestamp) {
    const parsed = isoTimestamp ? new Date(isoTimestamp) : new Date();
    if (Number.isNaN(parsed.getTime())) return "";
    return parsed.toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    });
  }

  function formatDayReadout(day) {
    if (!day) return "Di chuột hoặc chọn một ô ngày để xem chi tiết hoạt động.";
    const label = formatDateVi(day.date, day.weekday_index);
    const prefix = day.is_today ? `Hôm nay (${label})` : label;
    if (day.count <= 0) {
      return `${prefix}: Chưa có hoạt động luyện tập.`;
    }
    const details = [];
    if (day.answers_count > 0) details.push(`${day.answers_count} câu trả lời`);
    if (day.sessions_count > 0) details.push(`${day.sessions_count} phiên mở`);
    return `${prefix}: ${day.count} hoạt động (${details.join(" · ")})`;
  }

  function renderHeroAndPriority(data) {
    const syncText = $("[data-dash-sync-text]");
    if (syncText) {
      syncText.classList.remove("is-error");
      const timeStr = formatTimeHms(data.generated_at);
      syncText.textContent = data.has_pending_evaluations
        ? `Đang chấm bài · cập nhật lúc ${timeStr}`
        : `Đồng bộ lúc ${timeStr}`;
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
      if (nextChip) nextChip.textContent = "Việc tiếp theo · Đang dở";
      if (nextTitle) {
        nextTitle.textContent = resumeItem
          ? `Tiếp tục ${resumeItem.title} · Câu ${resumeItem.current_index + 1} / ${resumeItem.total_questions}`
          : "Tiếp tục phiên phỏng vấn đang dở";
      }
      if (nextDesc) {
        nextDesc.textContent = "Câu trả lời đã nộp được giữ trên máy chủ · Bản nháp hiện tại được lưu tự động để bạn tiếp tục ngay.";
      }
      if (nextActions) {
        const secBtn = el("a", "btn btn--secondary", "Tạo phiên mới");
        secBtn.href = "/setup";
        const priBtn = el("a", "btn btn--primary");
        priBtn.href = `/sessions/${encodeURIComponent(data.resume_session_id)}`;
        priBtn.setAttribute("data-dash-resume-link", "");
        const priLabel = el("span", "", "Tiếp tục làm bài");
        priLabel.setAttribute("data-dash-resume-label", "");
        priBtn.append(priLabel);
        nextActions.replaceChildren(secBtn, priBtn);
      }
    } else {
      if (nextChip) nextChip.textContent = "Việc tiếp theo · Sẵn sàng";
      if (nextTitle) nextTitle.textContent = "Bắt đầu phiên phỏng vấn thử mới";
      if (nextDesc) {
        nextDesc.textContent = "Chọn hướng Java Backend hoặc Python Backend để làm phiên phỏng vấn và nhận đối chiếu trích dẫn sau phiên.";
      }
      if (nextActions) {
        const secBtn = el("a", "btn btn--secondary");
        secBtn.href = "/learning-path";
        secBtn.setAttribute("data-dash-resume-link", "");
        const secLabel = el("span", "", "Mở Lộ trình học");
        secLabel.setAttribute("data-dash-resume-label", "");
        secBtn.append(secLabel);

        const priBtn = el("a", "btn btn--primary", "Bắt đầu phiên mới");
        priBtn.href = "/setup";
        priBtn.setAttribute("data-dash-primary-start", "");
        nextActions.replaceChildren(secBtn, priBtn);
      }
    }
  }

  function renderKpis(kpis) {
    const qSolved = $("[data-dash-q-solved]");
    const qBank = $("[data-dash-q-bank]");
    const qBar = $("[data-dash-q-bar]");
    const qBarWrap = $("[data-dash-q-bar-wrap]");
    const qSplit = $("[data-dash-q-split]");
    const qWeek = $("[data-dash-q-week]");

    const qPct = kpis.question_bank_total > 0
      ? clampPercent((kpis.unique_questions_solved / kpis.question_bank_total) * 100)
      : 0;

    if (qSolved) qSolved.textContent = String(kpis.unique_questions_solved);
    if (qBank) qBank.textContent = `/ ${kpis.question_bank_total} câu`;
    if (qBar) qBar.style.width = `${qPct.toFixed(1)}%`;
    if (qBarWrap) qBarWrap.setAttribute("aria-valuenow", String(Math.round(qPct)));
    if (qSplit) qSplit.textContent = `${kpis.unique_questions_solved} câu đã trả lời`;
    if (qWeek) qWeek.textContent = `7 ngày qua: +${kpis.answered_last_7_days} câu`;

    const rAvg = $("[data-dash-rubric-avg]");
    const rBar = $("[data-dash-rubric-bar]");
    const rBarWrap = $("[data-dash-rubric-bar-wrap]");
    const rBand = $("[data-dash-rubric-band]");
    const rMeta = $("[data-dash-rubric-meta]");

    const hasAvg = kpis.rubric_average_percent !== null && kpis.rubric_average_percent !== undefined;
    const avgVal = hasAvg ? clampPercent(Number(kpis.rubric_average_percent)) : 0;

    if (rAvg) rAvg.textContent = hasAvg ? avgVal.toFixed(1) : "—";
    if (rBar) rBar.style.width = `${avgVal.toFixed(1)}%`;
    if (rBarWrap) {
      rBarWrap.setAttribute("aria-valuenow", String(Math.round(avgVal)));
      rBarWrap.setAttribute("aria-valuetext", hasAvg ? `${avgVal.toFixed(1)}%` : "Chưa có dữ liệu");
    }
    if (rBand) {
      rBand.textContent = kpis.rubric_band_label;
      rBand.classList.toggle("is-empty", !hasAvg);
    }
    if (rMeta) {
      if (kpis.pending_evaluations_count > 0) {
        rMeta.textContent = `Đang chấm ${kpis.pending_evaluations_count} câu`;
      } else if (kpis.decidable_evaluations_count > 0) {
        const suffix = kpis.unresolved_evaluations_count > 0
          ? ` · giữ riêng ${kpis.unresolved_evaluations_count} chưa rõ`
          : "";
        rMeta.textContent = `Mẫu: ${kpis.decidable_evaluations_count} câu đã chấm${suffix}`;
      } else if (kpis.unresolved_evaluations_count > 0) {
        rMeta.textContent = `${kpis.unresolved_evaluations_count} câu chưa đủ bằng chứng`;
      } else {
        rMeta.textContent = "Hoàn tất phiên để chấm điểm";
      }
    }

    const sCurr = $("[data-dash-streak-current]");
    const sBar = $("[data-dash-streak-bar]");
    const sBarWrap = $("[data-dash-streak-bar-wrap]");
    const sGoal = $("[data-dash-streak-goal]");
    const sRem = $("[data-dash-streak-rem]");

    const sPct = kpis.streak_goal_days > 0
      ? clampPercent((kpis.current_streak_days / kpis.streak_goal_days) * 100)
      : 0;
    const sRemaining = Math.max(0, kpis.streak_goal_days - kpis.current_streak_days);

    if (sCurr) sCurr.textContent = String(kpis.current_streak_days);
    if (sBar) sBar.style.width = `${sPct.toFixed(1)}%`;
    if (sBarWrap) sBarWrap.setAttribute("aria-valuenow", String(Math.round(sPct)));
    if (sGoal) sGoal.textContent = `Mục tiêu mốc ${kpis.streak_goal_days} ngày`;
    if (sRem) sRem.textContent = `Còn ${sRemaining} ngày`;

    const footerCurrent = $("[data-dash-footer-current]");
    const footerLongest = $("[data-dash-footer-longest]");
    if (footerCurrent) footerCurrent.textContent = `${kpis.current_streak_days} ngày liên tục`;
    if (footerLongest) footerLongest.textContent = `${kpis.longest_streak_days} ngày`;
  }

  function renderWeeklyStreak(heatmap) {
    const host = $("[data-dash-week-days]");
    if (!host) return;
    const days = Array.isArray(heatmap.days) ? heatmap.days.slice(-7) : [];
    const labels = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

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

      const status = day.is_future
        ? "Chưa đến ngày"
        : active
          ? `${day.count} hoạt động`
          : "Chưa luyện tập";
      item.setAttribute("aria-label", `${formatDateVi(day.date, day.weekday_index)}: ${status}`);
      if (day.is_today) item.setAttribute("aria-current", "date");

      const val = el("span", "dash-week-day__val", active ? String(day.count) : "–");
      val.setAttribute("aria-hidden", "true");

      const track = el("span", "dash-week-day__track");
      track.setAttribute("aria-hidden", "true");
      const bar = el("span", "dash-week-day__bar");
      const rawH = active ? Math.ceil((day.count / maxCount) * 92) : 2;
      bar.style.height = `${active ? Math.max(18, rawH) : 2}px`;
      track.append(bar);

      const label = el("span", "dash-week-day__label", labels[day.weekday_index] || "");
      label.setAttribute("aria-hidden", "true");

      item.append(val, track, label);
      fragment.append(item);
    }
    host.replaceChildren(fragment);

    const activeCount = days.filter((day) => day.count > 0 && !day.is_future).length;
    const total = $("[data-dash-week-count]");
    if (total) total.textContent = String(activeCount);

    const range = $("[data-dash-week-range]");
    if (range && days.length) {
      const shortDate = (day) => `${day.date.slice(8, 10)}/${day.date.slice(5, 7)}`;
      range.textContent = `Tuần ${shortDate(days[0])} – ${shortDate(days[days.length - 1])} · Đơn vị: hoạt động`;
    }

    const note = $("[data-dash-week-note]");
    if (note) {
      if (activeCount > 0 && peakDay) {
        const peakName = WEEKDAYS_VI[peakDay.weekday_index] || peakDay.date;
        note.textContent = `Tóm tắt: Bạn đã luyện ${activeCount}/7 ngày tuần này (${sumCount} hoạt động), cao nhất ${peakName} với ${peakDay.count} hoạt động.`;
      } else {
        note.textContent = "Tóm tắt: Tuần này chưa có hoạt động được ghi nhận. Mở một phiên hoặc nộp bài để bắt đầu giữ nhịp.";
      }
    }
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

    if (totalPill) {
      totalPill.textContent = is90d
        ? `${heatmap.total_activities_90d} hoạt động · 90 ngày`
        : `${heatmap.total_activities_52w} hoạt động · 52 tuần`;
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
          cell.textContent = `T${monthNum + 1}`;
          cell.title = MONTHS_SHORT_VI[monthNum] || "";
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
              : "Di chuột hoặc chọn một ô ngày để xem chi tiết hoạt động.";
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

  function buildStatusBadge(item) {
    if (item.state === "in_progress") {
      return el(
        "span",
        "badge badge--info",
        `Đang dở · Câu ${item.current_index + 1}/${item.total_questions}`,
      );
    }
    if (item.state === "completed") {
      return el(
        "span",
        "badge badge--met",
        item.has_pending_evaluations
          ? `Đang chấm · ${item.evaluated_count}/${item.total_questions} câu`
          : `✓ Hoàn tất · ${item.evaluated_count}/${item.total_questions} câu`,
      );
    }
    if (item.state === "ended_early") {
      return el(
        "span",
        "badge badge--unresolved",
        `Kết thúc sớm · ${item.evaluated_count}/${item.total_questions} câu`,
      );
    }
    if (item.state === "expired") {
      return el(
        "span",
        "badge badge--error",
        `Đã hết hạn · ${item.evaluated_count}/${item.total_questions} câu`,
      );
    }
    return el(
      "span",
      "badge badge--neutral",
      `Đã lưu · ${item.answered_count}/${item.total_questions} câu`,
    );
  }

  function renderSessions(data) {
    const countBadge = $("[data-dash-history-count]");
    const host = $("[data-dash-sessions-host]");
    if (!host) return;

    const items = Array.isArray(data.recent_sessions) ? data.recent_sessions : [];
    if (countBadge) {
      countBadge.textContent = `${items.length} / ${data.history_total} phiên`;
    }

    if (!items.length) {
      const box = el("div", "dash-empty-sessions");
      const copy = el("div", "dash-empty-sessions__copy");
      copy.append(
        el("strong", "", "Chưa có phiên luyện tập nào trên trình duyệt này."),
        el(
          "p",
          "text-secondary",
          "Bắt đầu phiên phỏng vấn thử đầu tiên để hệ thống ghi nhận kết quả theo tiêu chí, chuỗi ngày luyện tập và lịch sử chuyên cần tại đây.",
        ),
      );
      const actions = el("div", "action-row");
      const startBtn = el("a", "btn btn--secondary", "Thiết lập phiên đầu tiên");
      startBtn.href = "/setup";
      const bankBtn = el("a", "btn btn--ghost", "Xem Kho câu hỏi");
      bankBtn.href = "/question-bank";
      actions.append(startBtn, bankBtn);
      box.append(copy, actions);
      host.replaceChildren(box);
      return;
    }

    const list = el("ul", "session-list v2-session-list");
    for (const item of items) {
      const li = el("li", "session-item v2-session-row");
      li.dataset.sessionId = item.session_id;

      const content = el("div", "session-item__content");
      const head = el("div", "session-item__head");
      head.append(el("strong", "session-item__title", item.title), buildStatusBadge(item));

      const meta = el("span", "session-item__meta");
      meta.append(
        document.createTextNode(`Backend Developer · Tiếng Việt · ${item.total_questions} câu · Mã: `),
        el("code", "", item.session_id),
      );

      content.append(head, meta);

      const actionWrap = el("div", "action-row session-item__actions");
      const link = el("a", "btn btn--secondary btn--sm", item.action_label);
      link.href = item.action_url;
      actionWrap.append(link);

      li.append(content, actionWrap);
      list.append(li);
    }
    host.replaceChildren(list);
  }

  function renderAll(data) {
    state = data;
    renderHeroAndPriority(data);
    renderKpis(data.kpis);
    renderHeatmap(data.heatmap);
    renderWeeklyStreak(data.heatmap);
    renderSessions(data);
    scheduleNextPoll();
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
    } catch (_error) {
      const syncText = $("[data-dash-sync-text]");
      if (syncText) {
        syncText.classList.add("is-error");
        syncText.textContent = "Chưa cập nhật được dữ liệu mới · đang giữ số liệu gần nhất";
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
})();
