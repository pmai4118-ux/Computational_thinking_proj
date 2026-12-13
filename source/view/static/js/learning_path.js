/* Notebook V2 Learning Path — D10b Zigzag Path, Horizontal Stage Bar & S9 Time-Budget Rail (12/2026) */
(() => {
  "use strict";
  const localeText = (text) => window.__I18N__?.tr?.(text) ?? text;
  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const $ = (id) => document.getElementById(id);
  const settings = $("learning-settings");
  const reader = $("lesson-dialog");
  const todayDialog = $("today-schedule-dialog");

  const roadmapLanguage = (() => {
    const requested = new URLSearchParams(location.search).get("language");
    if (requested === "python" || requested === "java") return requested;
    if (/^#lesson-JB\d\d$/.test(location.hash)) return "java";
    if (/^#lesson-PY\d\d$/.test(location.hash)) return "python";
    const preferred = $("roadmap")?.dataset.preferred;
    if (preferred === "java" || preferred === "python") return preferred;
    try {
      const saved = localStorage.getItem("interviewus.learning-tech");
      if (saved === "java" || saved === "python") return saved;
    } catch (_) {}
    return "python";
  })();
  let jdAnalysisId = (new URLSearchParams(location.search).get("jd_analysis_id") || "").trim();
  const languageName = roadmapLanguage === "python" ? "Python" : "Java";
  const draftKey = () => ["studyDraft", journey.scope, roadmapLanguage, catalog.version].join(".");
  let journey = {};
  let preview = null;
  let starting = false;
  const params = new URLSearchParams(location.search);
  const message = (key) => window.__I18N__.t("study." + key);

  function showStudyError(error) {
    $("learning-error").textContent = error?.message || message("error");
    $("learning-error").hidden = false;
    $("learning-reload").hidden = false;
  }

  async function startPractice(task) {
    if (starting || !task) return;
    starting = true;
    try {
      const result = await api.practiceStudyTask(roadmapLanguage, lastPlan.plan_id, task);
      location.assign(result.redirect_url);
    } catch (error) {
      starting = false;
      showStudyError(error);
    }
  }

  function studyTaskDisplayTitle(task) {
    if (task?.kind === "practice_question") {
      return isEn ? "Interview session" : "Phiên phỏng vấn";
    }
    return task?.title || task?.label || (isEn ? "Study task" : "Nhiệm vụ học tập");
  }

  function openStudyTask(task) {
    if (task.kind === "practice_question") return startPractice(task);
    openLesson(task.lesson_id);
    const target = [...reader.querySelectorAll("[data-task]")].find(el => el.dataset.task === task.item_key);
    if (target) {
      target.tabIndex = -1;
      target.focus({preventScroll:true});
      target.scrollIntoView({block:"center"});
    }
  }

  function renderContext() {
    const {goal, progress, study} = journey;
    const host = $("study-context");
    const settingsGoal = $("study-settings-goal");
    host.replaceChildren();
    settingsGoal.replaceChildren();
    const addLink = (parent, label, url) => {
      const link = node("a", label);
      link.href = url;
      parent.append(link);
      return link;
    };
    const matching = goal?.track === roadmapLanguage + "_backend";
    const role = goal?.track === "java_backend" ? "Java" : "Python";
    if (goal) {
      const label = role + " Backend · " + (goal.level === "intern" ? "Intern" : "Fresher");
      const days = window.__I18N__.t(goal.weekly_days === 1 ? "goal.weekly_one" : "goal.weekly", {n:goal.weekly_days});
      settingsGoal.append(node("span", label + " · " + days));
      if (!matching) {
        addLink(host, (isEn ? "Return to " : "Về mục tiêu ") + label, "/learning-path");
      } else if (progress) {
        const week = isEn ? "This week" : "Tuần này";
        const status = progress.practiced_today ? window.__I18N__.t("goal.progress_today")
          : progress.current_streak ? (isEn ? "Submit one answer to keep your streak" : "Nộp 1 câu để nối chuỗi")
          : (isEn ? "Submit one answer to count today" : "Nộp 1 câu để tính ngày luyện");
        const daysDone = progress.active_days > goal.weekly_days
          ? window.__I18N__.t("study.extra", {n:progress.active_days})
          : progress.active_days + "/" + goal.weekly_days + (isEn ? " days" : " ngày");
        host.append(node("span", week + " · " + daysDone, "study-week-tag"));
        host.append(node("span", status));
        if (goal.pending_days) settingsGoal.append(node("span", isEn
          ? "Next Monday · " + goal.pending_days + " days/week"
          : "Từ thứ Hai tới · " + goal.pending_days + " ngày/tuần"));
        if (study?.state === "independent" && lastPlan) {
          const link = node("button", message("link"), "btn btn--secondary btn--sm");
          link.type = "button";
          link.onclick = async () => {
            link.disabled = true;
            try {
              journey = await api.linkStudyPlan(roadmapLanguage, lastPlan.plan_id);
              renderPlan(journey.active_plan);
            } catch (e) { link.disabled = false; showStudyError(e); }
          };
          host.append(link);
        }
        if (study?.level_changed) host.append(node("span", message("level")));
      }
    } else {
      addLink(host, window.__I18N__.t("goal.setting"), "/goals?origin=learning&track="+roadmapLanguage+"_backend");
    }
    const changeGoal = addLink(settingsGoal, window.__I18N__.t(goal ? "goal.edit_title" : "goal.setting"),
      "/goals?origin=learning&track=" + (goal?.track || roadmapLanguage + "_backend"));
    changeGoal.onclick = () => {
      try { sessionStorage.setItem(draftKey(), JSON.stringify({...formState(),
        checked:[...$("completed-lessons").querySelectorAll("input:checked")].map(el=>el.value)})); } catch (_) {}
    };
    if (study?.state === "outdated") host.append(node("span", isEn
      ? "New catalog available. Review your plan." : "Danh mục đã thay đổi. Hãy xem lại kế hoạch."));
    const quick = $("study-quick");
    if (quick) quick.hidden = true;
    const browse = document.querySelector(".v2-today-browse-link");
    if (browse) {
      browse.hidden = false;
      browse.href = "#path-canvas-section";
      browse.textContent = isEn ? "Browse lessons" : "Duyệt bài học";
      browse.onclick = null;
    }
  }

  function resetPreview() {
    preview = null;
    $("study-preview").hidden = true;
    $("study-consent").hidden = true;
    $("learning-confirm").checked = false;
    $("learning-confirm").required = false;
    $("settings-preview").hidden = false;
    $("create-plan").dataset.i18n = "study.preview";
    $("create-plan").textContent = message("preview");
  }

  function showPreview(data) {
    const box = $("study-preview");
    const first = data.ordered_lessons?.[0];
    const firstTask = data.daily_tasks?.find((t) => t.kind !== "practice_question");
    const pace = data.pace;
    box.replaceChildren(node("strong", isEn ? "Plan preview" : "Kế hoạch dự kiến"));
    const add = line => box.append(inlineNode("p", line));
    if (pace) add(isEn ? "About " + pace.minutes_per_day + " min per study day" :
      "Khoảng " + pace.minutes_per_day + " phút/buổi nếu chia đều theo ngày luyện.");
    if (pace?.short_minutes) add(isEn ? "Practice alone exceeds your weekly budget by about " + pace.short_minutes + " min."
      : "Riêng phần luyện câu hỏi đã vượt quỹ tuần khoảng " + pace.short_minutes + " phút.");
    if (first) {
      add((isEn ? "First lesson · " : "Bài đầu · ") + (lessons.get(first.lesson_id)?.title || first.title));
      if (firstTask) add((isEn ? "Start with " : "Bắt đầu với ") + localeText(studyTaskDisplayTitle(firstTask)));
      const reason = node("details");
      reason.append(node("summary", isEn ? "Why this lesson?" : "Vì sao học bài này?"),
        richNode(localizePlanReason(first.why_this_lesson)));
      box.append(reason);
    } else add(isEn ? "No lessons left in this selection." : "Không còn bài cần học trong phạm vi này.");
    const short = data.shortfall_minutes;
    const deferred = data.ordered_lessons?.filter(item => item.remaining_minutes > 0) || [];
    if (deferred.length) {
      const list = node("details");
      list.append(node("summary", isEn
        ? deferred.length + (deferred.length === 1 ? " lesson needs more time" : " lessons need more time")
        : deferred.length + " bài chưa xếp đủ thời gian"));
      for (const item of deferred) {
        list.append(node("p", (lessons.get(item.lesson_id)?.title || item.title) + " · " +
          item.remaining_minutes + (isEn ? " min left" : " phút còn lại")));
      }
      box.append(list);
    }
    if (short) add(isEn ? "Short by about " + short + " min. Increase weekly hours, extend to " + data.estimated_weeks + " weeks or reduce the scope."
      : "Thiếu khoảng " + short + " phút. Tăng quỹ giờ, kéo dài lên " + data.estimated_weeks + " tuần hoặc thu hẹp phạm vi.");
    else add(isEn ? "Fits your estimated time budget." : "Đủ thời gian theo ước tính.");
    if (data.replaces_plan) add(isEn ? "Applying replaces your current " + languageName + " plan."
      : "Khi áp dụng, lịch này sẽ thay kế hoạch " + languageName + " hiện tại.");
    $("settings-preview").hidden = true;
    $("study-consent").hidden = false;
    $("learning-confirm").required = true;
    $("create-plan").dataset.i18n = "study.apply";
    $("create-plan").textContent = message("apply");
    box.hidden = false;
    box.focus({preventScroll:true});
    box.parentElement.scrollIntoView({block:"nearest"});
  }

  const catalogActivity = window.InterviewActivity?.mount("learning-activity", $("learning-loading"));
  const planActivity = window.InterviewActivity?.mount("plan-activity");

  let planGeneration = 0;
  let rawCatalog, catalog, lessons, resources, courses;
  let lessonOrdinalById = new Map();
  let lastProfile = null;
  let completed = new Set();
  let itemChecks = new Set();
  let activePhase = null;
  let rawLastPlan = null;
  let lastPlan = null;
  let selectedLesson = null;
  let snapshot = null;

  const pad2 = (n) => String(Math.max(0, Number(n) || 0)).padStart(2, "0");
  const normalize = (value) =>
    String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[đĐ]/g, "d")
      .toLowerCase();

  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = String(text);
    if (cls) el.className = cls;
    return el;
  };

  // Learning copy only. Submitted answers and evidence keep their own renderer.
  function richNode(text, cls = "") {
    const el = node("div", text, `learning-rich-text ${cls}`.trim());
    window.InterviewMarkdown?.formatRichText(el, text);
    return el;
  }
  function inlineNode(tag, text, cls = "") {
    const el = node(tag, text, cls);
    window.InterviewMarkdown?.formatInline(el, text);
    return el;
  }

  function svgIcon(name, size = 16, extraClass = "") {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.75");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const classList = ["ui-icon", ...String(extraClass || "").split(/\s+/).filter((c) => c && c !== "material-symbols-outlined")];
    svg.setAttribute("class", classList.join(" "));
    const aliases = {
      schedule: "clock",
      check_circle: "check-circle",
      radio_button_unchecked: "circle",
      open_in_new: "external",
      auto_stories: "book",
      menu_book: "book",
      school: "school",
      arrow_outward: "arrow-up-right",
      verified_user: "shield-check",
      verified: "check-circle",
      assignment: "file-text",
      code_blocks: "code",
      arrow_right: "chevron-right",
      smart_display: "video",
    };
    const keyName = aliases[name] || name;
    const paths = {
      "arrow-right": [["path", { d: "M5 12h14" }], ["path", { d: "m12 5 7 7-7 7" }]],
      "arrow-up-right": [["path", { d: "M7 17 17 7" }], ["path", { d: "M7 7h10v10" }]],
      "chevron-right": [["path", { d: "m9 18 6-6-6-6" }]],
      "check": [["path", { d: "M20 6 9 17l-5-5" }]],
      "check-circle": [["circle", { cx: "12", cy: "12", r: "9.5" }], ["path", { d: "m8.5 12.2 2.4 2.4 4.8-5" }]],
      "in-progress": [["circle", { cx: "12", cy: "12", r: "9.5" }], ["path", { d: "M12 6.5v5.5l3.5 2" }]],
      "dashed-circle": [["circle", { cx: "12", cy: "12", r: "9", "stroke-dasharray": "3.2 3.2" }]],
      "circle": [["circle", { cx: "12", cy: "12", r: "9" }]],
      "clock": [["circle", { cx: "12", cy: "12", r: "9.5" }], ["path", { d: "M12 7v5l3 2" }]],
      "box": [["rect", { x: "4", y: "4", width: "16", height: "16", rx: "3.5" }]],
      "box-checked": [
        ["rect", { x: "4", y: "4", width: "16", height: "16", rx: "3.5" }],
        ["path", { d: "m8.5 12.2 2.3 2.3 4.8-4.8" }],
      ],
      "flag": [
        ["path", { d: "M5 21V4" }],
        ["path", { d: "M5 4h11l-2.2 4L16 12H5" }],
      ],
      "external": [
        ["path", { d: "M15 3h6v6" }],
        ["path", { d: "M10 14 21 3" }],
        ["path", { d: "M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" }],
      ],
      "book": [
        ["path", { d: "M2 4h7a3 3 0 0 1 3 3v13a2.5 2.5 0 0 0-2.5-2.5H2V4z" }],
        ["path", { d: "M22 4h-7a3 3 0 0 0-3 3v13a2.5 2.5 0 0 1 2.5-2.5H22V4z" }],
      ],
      "terminal": [
        ["path", { d: "m4 17 6-6-6-6" }],
        ["path", { d: "M12 19h8" }],
      ],
      "school": [
        ["path", { d: "m22 10-10-5-10 5 10 5 10-5z" }],
        ["path", { d: "M6 12v5c0 1.66 2.69 3 6 3s6-1.34 6-3v-5" }],
      ],
      "shield-check": [
        ["path", { d: "m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3z" }],
        ["path", { d: "m9 12 2 2 4-4" }],
      ],
      "file-text": [
        ["path", { d: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" }],
        ["path", { d: "M14 2v6h6" }],
        ["path", { d: "M9 13h6" }],
        ["path", { d: "M9 17h4" }],
      ],
      "code": [
        ["path", { d: "m16 18 6-6-6-6" }],
        ["path", { d: "M8 6l-6 6 6 6" }],
      ],
      "info": [
        ["circle", { cx: "12", cy: "12", r: "9.5" }],
        ["path", { d: "M12 16v-4" }],
        ["path", { d: "M12 8h.01" }],
      ],
      "video": [
        ["rect", { x: "2", y: "4", width: "20", height: "16", rx: "3" }],
        ["path", { d: "m10 9 5 3-5 3V9z" }],
      ],
    }[keyName] || [["circle", { cx: "12", cy: "12", r: "9" }]];
    for (const [tag, attrs] of paths) {
      const child = document.createElementNS(ns, tag);
      for (const [k, v] of Object.entries(attrs)) child.setAttribute(k, v);
      svg.append(child);
    }
    return svg;
  }

  const key = () => `interviewus.${roadmapLanguage}-lessons.${catalog.version}`;
  const itemChecksKey = () => `interviewus.${roadmapLanguage}-item-checks.${catalog.version}`;
  const planKey = () => `interviewus.${roadmapLanguage}-plan.${catalog.version}`;

  function readStorage(name, fallback) {
    try {
      return JSON.parse(localStorage.getItem(name)) ?? fallback;
    } catch (_) {
      return fallback;
    }
  }
  function writeStorage(name, value) {
    try {
      localStorage.setItem(name, JSON.stringify(value));
    } catch (_) {
      if ($("plan-status")) {
        $("plan-status").textContent = localeText(
          "Trình duyệt chưa lưu được tiến độ; lựa chọn vẫn được giữ trong trang này."
        );
      }
    }
  }

  function sourceLink(resource) {
    const a = inlineNode("a", resource.title);
    const url = new URL(resource.url);
    if (url.protocol !== "https:" && url.protocol !== "http:") {
      throw new Error(localeText("Nguồn học liệu không hợp lệ."));
    }
    a.href = url.href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }

  let access;
  let shortAccess;
  function refreshAccess() {
    access = isEn
      ? {
          free_reading: "Free reading",
          free_public: "Free & public",
          free_reading_cloud_may_cost: "Free reading · cloud lab may cost",
          free_registration_announced_2024: "Free registration at source",
          paid_or_limited_preview: "Paid / limited preview",
          legacy_optional: "Optional supplementary",
        }
      : {
          free_reading: "Đọc miễn phí",
          free_public: "Miễn phí công khai",
          free_reading_cloud_may_cost: "Bài đọc miễn phí · cloud lab có thể tính phí",
          free_registration_announced_2024: "Cần đăng ký miễn phí tại nguồn",
          paid_or_limited_preview: "Trả phí / xem thử giới hạn",
          legacy_optional: "Tài liệu bổ trợ tùy chọn",
        };
    shortAccess = isEn
      ? {
          free_reading: { label: "Free", free: true },
          free_public: { label: "Free", free: true },
          free_reading_cloud_may_cost: { label: "Has paid cloud", free: false },
          free_registration_announced_2024: { label: "Free sign-up", free: true },
          paid_or_limited_preview: { label: "Paid / preview", free: false },
          legacy_optional: { label: "Supplementary", free: false },
        }
      : {
          free_reading: { label: "Miễn phí", free: true },
          free_public: { label: "Miễn phí", free: true },
          free_reading_cloud_may_cost: { label: "Có phần trả phí", free: false },
          free_registration_announced_2024: { label: "Đăng ký miễn phí", free: true },
          paid_or_limited_preview: { label: "Trả phí", free: false },
          legacy_optional: { label: "Bổ trợ", free: false },
        };
  }
  refreshAccess();

  const PHASE_EN = {
    "Python nền tảng": "Python Fundamentals",
    "Web & Dữ liệu Backend": "Web & Backend Data",
    "Bất đồng bộ & Hiệu năng": "Async & Performance",
    "Kiểm thử và Chất lượng mã": "Testing & Code Quality",
    "Kiểm thử & Triển khai": "Testing & Deployment",
    "Đóng gói, Bảo mật và Vận hành": "Packaging, Security & Operations",
    "Java nền tảng": "Java Fundamentals",
    "Web và dữ liệu": "Web & Data",
    "SQL & Dữ liệu": "SQL & Data",
    "Spring Backend": "Spring Backend",
    "Spring Boot & Web": "Spring Boot & Web",
    "Vận hành và mở rộng": "Operations & Scaling",
    "Kiến trúc & Vận hành": "Architecture & Ops",
    "Nâng cao tùy chọn": "Optional Advanced",
  };
  const phaseLabel = (phase) => (isEn && PHASE_EN[phase] ? PHASE_EN[phase] : phase);

  function syncBilingualNodes() {
    document.querySelectorAll("[data-bilingual-vi][data-bilingual-en]").forEach((el) => {
      el.textContent = isEn ? el.dataset.bilingualEn : el.dataset.bilingualVi;
    });
    document.querySelectorAll("[data-bilingual-placeholder-vi][data-bilingual-placeholder-en]").forEach((el) => {
      el.setAttribute("placeholder", isEn ? el.dataset.bilingualPlaceholderEn : el.dataset.bilingualPlaceholderVi);
    });
    document.querySelectorAll("[data-bilingual-aria-vi][data-bilingual-aria-en]").forEach((el) => {
      el.setAttribute("aria-label", isEn ? el.dataset.bilingualAriaEn : el.dataset.bilingualAriaVi);
    });
  }

  function enhanceSettingsSelects() {
    const selectGrid = $("settings-native-selects");
    if (!selectGrid) return;
    selectGrid.classList.add("sr-only");
    selectGrid.setAttribute("aria-hidden", "true");
    $("learning-track")?.setAttribute("tabindex", "-1");
    $("learning-mode")?.setAttribute("tabindex", "-1");
  }

  function formatDateVi(date) {
    const day = String(date.getDate()).padStart(2, "0");
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const year = date.getFullYear();
    return `${day}/${month}/${year}`;
  }

  function formatIsoDateVi(isoStr) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoStr || "").trim());
    if (!m) return String(isoStr || "");
    return isEn ? `${m[1]}-${m[2]}-${m[3]}` : `${m[3]}/${m[2]}/${m[1]}`;
  }

  function formatHoursEst(minutes) {
    const mins = Math.max(0, Number(minutes) || 0);
    const hours = mins / 60;
    const rounded = Math.round(hours * 10) / 10;
    const text = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
    return isEn ? `~${text} hrs (estimated)` : `khoảng ${text} giờ (ước tính)`;
  }

  function setupPracticeHref(extraParams = {}) {
    const params = new URLSearchParams();
    const selectedTrack = $("learning-track")?.value || "backend";
    const defaultLevel = journey.goal?.level || (selectedTrack === "advanced" ? "fresher" : "intern");
    params.set("track", `${roadmapLanguage}_backend`);
    params.set("level", defaultLevel);
    if (jdAnalysisId) params.set("jd_analysis_id", jdAnalysisId);
    for (const [k, v] of Object.entries(extraParams)) {
      if (v != null && v !== "") params.set(k, String(v));
    }
    return `/setup?${params.toString()}`;
  }

  function currentActiveLesson() {
    if (!catalog || !lessons) return null;
    if (lastPlan && Array.isArray(lastPlan.ordered_lessons)) {
      const nextPlanned = lastPlan.ordered_lessons.find((x) => !completed.has(x.lesson_id));
      if (nextPlanned && lessons.has(nextPlanned.lesson_id)) {
        return lessons.get(nextPlanned.lesson_id);
      }
    }
    return catalog.lessons.find((x) => !completed.has(x.id)) || catalog.lessons[0] || null;
  }

  function syncSettingsUI() {
    const track = $("learning-track")?.value || "backend";
    const mode = $("learning-mode")?.value || "full_track";
    const hours = Math.max(0.5, Math.min(8, Number($("learning-hours")?.value || 2)));
    const weeks = Math.max(1, Math.min(52, Number($("learning-weeks")?.value || 12)));
    const days = Number($("learning-days")?.value || 3);

    document.querySelectorAll("[data-track-chip]").forEach((btn) => {
      const selected = btn.dataset.trackChip === track;
      btn.classList.toggle("is-selected", selected);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });
    document.querySelectorAll("[data-mode-tab]").forEach((btn) => {
      const selected = btn.dataset.modeTab === mode;
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });
    document.querySelectorAll("[data-weeks]").forEach((btn) => {
      const selected = Number(btn.dataset.weeks) === weeks;
      btn.classList.toggle("is-selected", selected);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });
    document.querySelectorAll("[data-hours]").forEach((btn) => {
      const selected = Number(btn.dataset.hours) === hours;
      btn.classList.toggle("is-selected", selected);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });
    document.querySelectorAll("[data-days]").forEach((btn) => {
      const selected = Number(btn.dataset.days) === days;
      btn.classList.toggle("is-selected", selected);
      btn.classList.toggle("is-active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });

    if ($("settings-weeks-summary")) $("settings-weeks-summary").textContent = isEn ? `${weeks} weeks` : `${weeks} tuần`;
    if ($("settings-hours-pill")) $("settings-hours-pill").textContent = isEn ? `${hours} hrs / day` : `${hours} giờ / ngày`;
    if ($("settings-days-pill")) {
      $("settings-days-pill").textContent = isEn
        ? `${days} ${days === 1 ? "day" : "days"} / week`
        : `${days} ngày / tuần`;
    }
    if ($("settings-total-hours")) $("settings-total-hours").textContent = isEn
      ? `${hours * days * weeks} ${hours * days * weeks === 1 ? "hr" : "hrs"}` : `${hours * days * weeks} giờ`;
    if ($("learning-weeks-range")) $("learning-weeks-range").value = String(weeks);
    if ($("learning-hours-range")) $("learning-hours-range").value = String(hours);
    const totalLessonsCount = catalog?.lessons?.length || 12;
    const completedCount = $("completed-lessons")?.querySelectorAll("input:checked").length ?? completed.size;
    const targetCount = $("target-lessons")?.querySelectorAll("input:checked").length ?? 0;
    if ($("completed-lessons-count")) $("completed-lessons-count").textContent = `${completedCount}/${totalLessonsCount}`;
    if ($("target-lessons-count")) {
      $("target-lessons-count").textContent = isEn ? `${targetCount} selected` : `${targetCount} đã chọn`;
    }

    const start = new Date();
    const end = new Date(start.getTime() + weeks * 7 * 86400000);
    const fmtDate = (d) =>
      isEn
        ? d.toLocaleDateString("en-US", { month: "short", day: "2-digit", year: "numeric" })
        : formatDateVi(d);
    if ($("settings-date-start")) $("settings-date-start").textContent = fmtDate(start);
    if ($("settings-date-end")) {
      $("settings-date-end").textContent = isEn ? `${fmtDate(end)} (est.)` : `${formatDateVi(end)} (ước tính)`;
    }
    if (!lastPlan && $("budget-chip")) {
      $("budget-chip").textContent = isEn
        ? `${hours} hrs/day · ${weeks} weeks (estimated)`
        : `${hours} giờ/ngày · ${weeks} tuần (ước tính)`;
    }
    if ($("milestone-practice-link")) $("milestone-practice-link").href = setupPracticeHref();
    const hasProfileEntries = Boolean(lastProfile && Array.isArray(lastProfile.entries) && lastProfile.entries.length);
    if ($("baseline-start-btn")) {
      $("baseline-start-btn").href = hasProfileEntries ? setupPracticeHref() : setupPracticeHref({ mode: "diagnostic" });
    }
    if ($("dialog-baseline-start-btn")) {
      $("dialog-baseline-start-btn").href = setupPracticeHref({ mode: "diagnostic" });
    }

    if (catalog && lessons && $("settings-preview")) {
      const selectedTargets = [...($("target-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value);
      if (!selectedTargets.length && mode === "confirmed_gaps") {
        $("settings-preview").textContent = $("learning-profile")?.checked
          ? (isEn
              ? "Lesson count is calculated from your Competency Profile and prerequisites."
              : "Số bài sẽ được tính sau khi đối chiếu Hồ sơ năng lực và bài tiên quyết.")
          : (isEn
              ? "Enable Competency Profile matching to filter by observed skill gaps."
              : "Bật dùng Hồ sơ năng lực để lọc theo điểm cần củng cố.");
        return;
      }
      const ids = new Set();
      const collect = (id) => {
        if (ids.has(id) || !lessons.has(id)) return;
        ids.add(id);
        for (const dep of lessons.get(id).prerequisite_ids) collect(dep);
      };
      const roots = mode === "full_track" ? catalog.lessons.map(l=>l.id) : selectedTargets.length ? selectedTargets : catalog.tracks[track] || [];
      for (const id of roots) collect(id);
      let unitCount = 0;
      let practiceCount = 0;
      let estMinutes = 0;
      for (const id of ids) {
        const l = lessons.get(id);
        unitCount += l.units.length;
        practiceCount += l.practices.length;
        estMinutes += computeEffectiveLessonDuration(l).minutes;
      }
      const availMinutes = hours * days * weeks * 60;
      const baseSummary = isEn
        ? `${ids.size} lessons · ${unitCount} readings · ${practiceCount} practices (~${Math.round(estMinutes / 6) / 10} hrs est.)`
        : `${ids.size} bài học · ${unitCount} bài đọc · ${practiceCount} thực hành (khoảng ${Math.round(estMinutes / 6) / 10} giờ ước tính)`;
      if (estMinutes > availMinutes) {
        const needH = Math.round(estMinutes / 6) / 10;
        const availH = hours * days * weeks;
        $("settings-preview").textContent = isEn
          ? `${baseSummary} — Exceeds ${availH} hrs budget; excess lessons will be deferred with an S9 warning.`
          : `${baseSummary} — Vượt quỹ ${availH} giờ (cần khoảng ${needH} giờ ước tính); bài vượt quỹ giờ sẽ được cảnh báo để điều chỉnh.`;
      } else {
        $("settings-preview").textContent = baseSummary;
      }
    }
  }

  const PRACTICE_KIND_WEIGHTS = {
    official_assignment: 1.3,
    guided_source: 1.2,
    project_original: 1.0,
    public_reading_exercises: 0.85,
  };

  function apportionMinutesJs(totalMinutes, weights) {
    if (!weights.length || totalMinutes <= 0) return weights.map(() => 0);
    const safe = weights.map((w) => Math.max(0.01, Number(w) || 1));
    const sum = safe.reduce((a, b) => a + b, 0);
    const exact = safe.map((w) => (totalMinutes * w) / sum);
    const floors = exact.map((v) => Math.floor(v));
    let rem = totalMinutes - floors.reduce((a, b) => a + b, 0);
    const order = weights.map((_, i) => i).sort((a, b) => (exact[b] - floors[b]) - (exact[a] - floors[a]) || a - b);
    for (let k = 0; k < rem; k += 1) floors[order[k]] += 1;
    return floors;
  }

  function computeEffectiveLessonDuration(lesson, planItem = null) {
    if (!lesson) return { minutes: 0, note: "" };
    if (completed.has(lesson.id)) {
      return {
        minutes: 0,
        note: isEn
          ? `Completed (base ~${lesson.estimated_minutes} min)`
          : `Đã hoàn thành (gốc ~${lesson.estimated_minutes} phút)`,
      };
    }
    const baseTotal = Number(lesson.estimated_minutes) || 60;
    const verifyBase = baseTotal >= 60 ? 15 : Math.max(5, Math.floor(baseTotal / 6));
    const contentPool = Math.max(0, baseTotal - verifyBase);
    const readingPool = Math.round(contentPool * 0.35);
    const practicePool = contentPool - readingPool;

    const unitAlloc = apportionMinutesJs(
      readingPool,
      (lesson.units || []).map((u) => Math.max(1, (u.reading_ids || []).length))
    );
    const practiceAlloc = apportionMinutesJs(
      practicePool,
      (lesson.practices || []).map((p) => PRACTICE_KIND_WEIGHTS[p.kind] || 1.0)
    );

    let remReading = 0;
    (lesson.units || []).forEach((u, idx) => {
      const uDone =
        (resources && unitIsChecked(lesson, u, idx)) ||
        itemChecks.has(`unit:${u.id}`) ||
        itemChecks.has(u.id);
      if (!uDone) remReading += unitAlloc[idx] || 0;
    });
    let remPractice = 0;
    (lesson.practices || []).forEach((p, idx) => {
      const pDone =
        itemChecks.has(`${lesson.id}:p:${idx}`) ||
        itemChecks.has(`practice:${p.id}`) ||
        itemChecks.has(p.id);
      if (!pDone) remPractice += practiceAlloc[idx] || 0;
    });
    const remVerify = remReading > 0 || remPractice > 0 ? verifyBase : 0;
    const localRemaining = remReading + remPractice + remVerify;

    if (planItem && typeof planItem.estimated_minutes === "number") {
      const bd = planItem.duration_breakdown || {};
      const mult = Number(bd.competency_multiplier) || 1.0;
      const serverDeduct = Number(bd.completed_deduction_minutes) || 0;
      const localDeduct = Math.max(0, baseTotal - localRemaining);
      let mins = Number(planItem.estimated_minutes);
      if (localDeduct !== serverDeduct) {
        if (localRemaining === 0) mins = 0;
        else if (bd.calibration_mode === "fast_track_cap") mins = Math.min(60, localRemaining);
        else if (mult !== 1.0) mins = Math.max(15, 5 * Math.round((localRemaining * mult) / 5));
        else mins = localRemaining;
      }
      const note = (!isEn && bd.formula_note_vi)
        ? bd.formula_note_vi
        : isEn
          ? `Reading ${remReading}m + Practice ${remPractice}m + Verification ${remVerify}m${mult !== 1 ? ` × ${mult}x` : ""} = ~${mins} min`
          : `Đọc ${remReading}p + Thực hành ${remPractice}p + Kiểm chứng ${remVerify}p${mult !== 1 ? ` × ${mult}x` : ""} = ~${mins} phút`;
      return { minutes: mins, note };
    }

    const note = isEn
      ? `Reading ${remReading}m + Practice ${remPractice}m + Verification ${remVerify}m = ~${localRemaining} min`
      : `Đọc ${remReading}p + Thực hành ${remPractice}p + Kiểm chứng ${remVerify}p = ~${localRemaining} phút`;
    return { minutes: localRemaining, note };
  }

  function renderProfileBanner(profile) {
    lastProfile = profile;
    const pill = $("baseline-status-pill");
    const dialogPill = $("dialog-baseline-status-pill");
    const copy = $("baseline-summary-copy");
    const ctaLink = $("baseline-start-btn");
    const dialogCtaLink = $("dialog-baseline-start-btn");
    const ctaLabel = $("baseline-start-label");
    const profileHint = $("settings-profile-hint");
    const planLabel = $("baseline-plan-label");
    const card = $("baseline-diagnostic-card");

    const diagHref = setupPracticeHref({ mode: "diagnostic" });
    if (ctaLink) ctaLink.href = diagHref;
    if (dialogCtaLink) dialogCtaLink.href = diagHref;

    if (!pill || !copy || !ctaLabel) return;

    const entries = profile && Array.isArray(profile.entries) ? profile.entries : [];
    if (!entries.length) {
      const noDataText = isEn ? "No diagnostic check yet" : "Chưa làm kiểm tra đầu vào";
      pill.textContent = noDataText;
      if (dialogPill) dialogPill.textContent = isEn ? "No session data yet" : "Chưa có dữ liệu phiên";
      copy.textContent = isEn
        ? "Six questions to help choose what to study first."
        : "Làm 6 câu để biết nên ưu tiên học phần nào.";
      ctaLabel.textContent = isEn ? "Take diagnostic check" : "Làm kiểm tra đầu vào";
      card?.classList.remove("has-profile-data");
      if (profileHint) {
        profileHint.textContent = isEn
          ? "No completed evaluations on this account yet."
          : "Chưa có kết quả đánh giá trong tài khoản này.";
      }
      return;
    }

    const met = entries.filter((e) => e.state === "observed_strength").length;
    const needs = entries.filter((e) => e.state === "needs_practice").length;
    const unresolved = entries.filter((e) => e.state === "insufficient_evidence").length;
    const obsText = isEn ? `Observed ${entries.length} criteria` : `Đã quan sát ${entries.length} tiêu chí`;
    pill.textContent = obsText;
    if (dialogPill) dialogPill.textContent = obsText;
    card?.classList.add("has-profile-data");
    copy.textContent =
      needs > 0
        ? isEn
          ? `Found ${needs} priority skill gap(s) from recent sessions — configure roadmap to prioritize them.`
          : `Phát hiện ${needs} điểm cần củng cố từ các phiên gần đây — bấm Thiết lập lộ trình để ưu tiên.`
        : isEn
          ? `Observed ${met} strong criteria and ${unresolved} needing more evidence across sessions.`
          : `Hồ sơ hiện có ${met} tiêu chí vững, ${unresolved} chưa đủ bằng chứng (không tính 0 điểm).`;
    ctaLabel.textContent = isEn ? "Practice another session" : "Luyện phiên mới";
    if (ctaLink) ctaLink.href = setupPracticeHref();
    if (planLabel) planLabel.textContent = isEn ? "Schedule from profile" : "Xếp lịch theo hồ sơ";
    if (profileHint) {
      profileHint.textContent =
        needs > 0
          ? isEn
            ? `Your profile has ${needs} criteria to strengthen. Apply the plan to see which lessons match.`
            : `Hồ sơ có ${needs} tiêu chí cần củng cố. Áp dụng để xem bài nào phù hợp.`
          : isEn
            ? "No priority skill gaps detected in your current profile."
            : "Chưa phát hiện lỗ hổng ưu tiên trong hồ sơ hiện tại.";
    }
  }

  function updatePlanCardState(isConfigured) {
    const tagChip = $("plan-config-tag");
    const tagText = $("plan-config-tag-text");
    const tagIcon = $("plan-config-icon");
    if (!tagChip || !tagText || !tagIcon) return;
    tagChip.classList.toggle("is-configured", Boolean(isConfigured));
    tagText.textContent = isConfigured
      ? (isEn ? "Personalized" : "Đã thiết lập")
      : (isEn ? "Not configured" : "Chưa thiết lập");
    tagIcon.replaceChildren(svgIcon(isConfigured ? "check-circle" : "dashed-circle", 12));
  }


  function canonicalUrlKey(rawUrl) {
    try {
      return new URL(String(rawUrl || "").trim()).href;
    } catch (_) {
      return String(rawUrl || "").trim();
    }
  }

  function dedupLessonUnitsReadings(lesson) {
    if (!lesson || !Array.isArray(lesson.units)) return [];
    return lesson.units.map((unit, unitIndex) => {
      // Two units may use the same guide for different tasks. Keep each unit reachable.
      const seenUrls = new Set();
      const uniqueReadingIds = [];
      for (const rid of unit.reading_ids || []) {
        const r = resources?.get(rid);
        if (!r) continue;
        const urlKey = canonicalUrlKey(r.url);
        if (urlKey && seenUrls.has(urlKey)) continue;
        if (urlKey) seenUrls.add(urlKey);
        uniqueReadingIds.push(rid);
      }
      return { unit, unitIndex, readingIds: uniqueReadingIds };
    });
  }

  function lessonCheckIds(lesson) {
    const readings = dedupLessonUnitsReadings(lesson).flatMap(({ unit, unitIndex, readingIds }) =>
      readingIds.map((rid) => `${lesson.id}:u:${unit.id || unitIndex}:${resources.get(rid)?.id || rid}`)
    );
    return [...readings, ...lesson.practices.map((_, index) => `${lesson.id}:p:${index}`)];
  }

  function unitIsChecked(lesson, unit, unitIndex) {
    if (completed.has(lesson.id)) return true;
    const entry = dedupLessonUnitsReadings(lesson).find((x) => x.unitIndex === unitIndex);
    const readingIds = entry ? entry.readingIds : (unit.reading_ids || []);
    if (!readingIds.length) return false;
    return readingIds.every((rid) =>
      itemChecks.has(`${lesson.id}:u:${unit.id || unitIndex}:${resources.get(rid)?.id || rid}`)
    );
  }

  function renderChecks() {
    if (!$("completed-lessons") || !$("target-lessons")) return;
    $("completed-lessons").replaceChildren();
    $("target-lessons").replaceChildren();
    for (const lesson of catalog.lessons) {
      for (const host of ["completed-lessons", "target-lessons"]) {
        const label = node("label", null, "v2-check-row v2-checklist-item");
        const input = document.createElement("input");
        input.type = "checkbox";
        input.value = lesson.id;
        input.checked = host === "completed-lessons" && completed.has(lesson.id);
        const codeBadge = node("span", lesson.id, "v2-checklist-item__id");
        const titleSpan = inlineNode("span", lesson.title, "v2-checklist-item__title");
        const metaText = `${lesson.duration_minutes || 0} ${isEn ? "min" : "phút"}`;
        const metaSpan = node("span", metaText, "v2-checklist-item__meta");
        label.append(input, codeBadge, titleSpan, metaSpan);
        $(host).append(label);
      }
    }
  }

  // Horizontal Stage Bar (`Chặng 1..5` pills with progress counts, role="tablist")
  function renderPhases() {
    const phases = [...new Set(catalog.lessons.map((x) => x.phase))];
    const rail = $("phase-list");
    if (!rail) return;
    rail.replaceChildren();

    const current = currentActiveLesson();

    phases.forEach((phase, index) => {
      if (index > 0) {
        const conn = node("span", null, "v2-phase-stepper__conn");
        conn.setAttribute("aria-hidden", "true");
        rail.append(conn);
      }

      const group = catalog.lessons.filter((x) => x.phase === phase);
      const done = group.filter((x) => completed.has(x.id)).length;
      const isSelected = activePhase === phase;
      const isAllDone = group.length > 0 && done === group.length;
      const hasStarted =
        !isAllDone &&
        (done > 0 || group.some((x) => x.id === current?.id || lessonCheckIds(x).some((cid) => itemChecks.has(cid))));

      const button = node(
        "button",
        null,
        `v2-stage-tab${isSelected ? " is-active" : ""}${isAllDone ? " is-complete" : ""}${hasStarted ? " is-started" : ""}`
      );
      button.type = "button";
      button.setAttribute("role", "tab");
      button.setAttribute("aria-selected", String(isSelected));
      button.tabIndex = isSelected ? 0 : -1;

      const numBadge = node("span", null, "v2-stage-tab__num");
      numBadge.setAttribute("aria-hidden", "true");
      if (isAllDone) {
        numBadge.append(svgIcon("check", 15));
      } else {
        numBadge.textContent = pad2(index + 1);
      }

      const copyWrap = node("span", null, "v2-stage-tab__copy");
      const title = node("strong", phaseLabel(phase), "v2-stage-tab__title");
      title.title = `${isEn ? `Stage ${index + 1}` : `Chặng ${index + 1}`} · ${phaseLabel(phase)}`;

      let metaStr;
      if (isAllDone) {
        metaStr = isEn ? `Completed · ${done}/${group.length} lessons` : `Đã học · ${done}/${group.length} bài`;
      } else if (hasStarted || isSelected) {
        metaStr = isEn ? `In progress · ${done}/${group.length} lessons` : `Đang học · ${done}/${group.length} bài`;
      } else {
        metaStr = isEn ? `${done}/${group.length} lessons` : `${done}/${group.length} bài`;
      }
      const count = node("small", metaStr, "v2-stage-tab__meta");
      copyWrap.append(title, count);
      button.append(numBadge, copyWrap);

      button.addEventListener("click", () => {
        activePhase = phase;
        renderPhases();
        filterLessons();
        $("phase-list")?.querySelectorAll('[role="tab"]')[index]?.focus();
      });
      button.addEventListener("keydown", (event) => {
        let nextIdx = null;
        if (event.key === "ArrowRight") nextIdx = (index + 1) % phases.length;
        else if (event.key === "ArrowLeft") nextIdx = (index + phases.length - 1) % phases.length;
        else if (event.key === "Home") nextIdx = 0;
        else if (event.key === "End") nextIdx = phases.length - 1;
        if (nextIdx === null) return;
        event.preventDefault();
        activePhase = phases[nextIdx];
        renderPhases();
        filterLessons();
        $("phase-list")?.querySelectorAll('[role="tab"]')[nextIdx]?.focus();
      });

      rail.append(button);
    });
  }

  function formatPrereqHint(prereqIds) {
    if (!prereqIds || !prereqIds.length) return "";
    const labels = prereqIds.map((pid) => {
      const ord = lessonOrdinalById.get(pid);
      return ord ? (isEn ? `Lesson ${pad2(ord)}` : `Bài ${pad2(ord)}`) : pid;
    });
    return isEn ? `Recommended first: ${labels.join(", ")}` : `Nên học trước: ${labels.join(", ")}`;
  }

  // Main Zigzag Path (`<ol id="lesson-list">` with `<li>` lesson cards + end-of-stage milestone)
  function renderNodes() {
    const planItems = new Map((lastPlan?.ordered_lessons || []).map((x) => [x.lesson_id, x]));
    const current = currentActiveLesson();
    const order = lastPlan
      ? [
          ...lastPlan.ordered_lessons.map((x) => lessons.get(x.lesson_id)).filter(Boolean),
          ...catalog.lessons.filter((x) => !planItems.has(x.id)),
        ]
      : catalog.lessons;

    const listEl = $("lesson-list");
    if (!listEl) return;
    listEl.replaceChildren();

    for (const lesson of order) {
      const ordinal = lessonOrdinalById.get(lesson.id) || 1;
      const done = completed.has(lesson.id);
      const item = planItems.get(lesson.id);
      const checkIds = lessonCheckIds(lesson);
      const checkedCount = checkIds.filter((checkId) => itemChecks.has(checkId)).length;
      const isPrimaryCurrent = !done && current?.id === lesson.id;
      const inProgress = !done && (isPrimaryCurrent || checkedCount > 0);
      const isDeferred = !done && item?.status === "deferred";

      const stepLi = node(
        "li",
        null,
        `learning-lesson v2-path-step${checkedCount > 0 && !done ? " is-in-progress" : ""}${done ? " is-complete" : inProgress ? " is-current" : " is-upcoming"}${isPrimaryCurrent ? " is-primary-current" : ""}`
      );
      stepLi.id = `lesson-${lesson.id}`;
      stepLi.dataset.phase = lesson.phase;
      stepLi.dataset.lessonId = lesson.id;
      stepLi.dataset.search = normalize(
        `${lesson.id} ${lesson.title} ${lesson.phase} ${lesson.skill_ids.join(" ")} ${lesson.units.map((x) => x.title).join(" ")}`
      );

      // Decorative Path/Node & vertical spine segments (`aria-hidden="true"`)
      const nodeCol = node("div", null, "v2-path-node-col");
      nodeCol.setAttribute("aria-hidden", "true");
      const spineTop = node("span", null, "v2-path-spine v2-path-spine--top");
      const pathNode = node(
        "span",
        null,
        `v2-path-node${done ? " v2-path-node--done" : inProgress ? " v2-path-node--current" : " v2-path-node--upcoming"}`
      );
      if (done) {
        pathNode.append(svgIcon("check", 20));
      } else {
        pathNode.textContent = pad2(ordinal);
      }
      const spineBot = node("span", null, "v2-path-spine v2-path-spine--bottom");
      nodeCol.append(spineTop, pathNode, spineBot);

      // Card Slot + decorative horizontal connector
      const slot = node("div", null, "v2-path-slot");
      const connector = node("span", null, "v2-path-connector");
      connector.setAttribute("aria-hidden", "true");

      const needs = lesson.prerequisite_ids.filter(id => !completed.has(id));
      const card=node('article',null,'lesson-card');
      const meta=node('div',null,'lesson-card-meta');meta.append(node('span',phaseLabel(lesson.phase),'stitch-eyebrow'));
      const state = done
        ? (isEn ? 'Completed' : localeText('Đã tự đánh dấu'))
        : inProgress
          ? (isEn ? 'In progress' : localeText('Đang học dở'))
          : item?.status === 'deferred'
            ? (isEn ? 'Over budget' : localeText('Chưa đủ quỹ thời gian'))
            : item?.status === 'partially_scheduled'
              ? (isEn ? 'Partially scheduled' : localeText('Xếp lịch một phần'))
              : current?.id === lesson.id
                ? (isEn ? 'Start here' : localeText('Bắt đầu từ đây'))
                : lastPlan && !item
                  ? (isEn ? 'Outside plan' : localeText('Ngoài kế hoạch'))
                  : lesson.optional
                    ? (isEn ? 'Optional' : 'Tùy chọn')
                    : (isEn ? 'Lesson' : localeText('Bài học'));
      meta.append(node('span',state,`lesson-state${done?' is-done':inProgress?' is-in-progress':''}`));
      const trigger=inlineNode('button',lesson.title,'lesson-trigger');trigger.type='button';trigger.addEventListener('click',()=>openLesson(lesson.id));
      const descText = isEn
        ? `${lesson.units.length} sub-lessons · ${lesson.practices.length} sourced practices`
        : `${lesson.units.length} bài học nhỏ · ${lesson.practices.length} bài thực hành có nguồn`;
      card.append(meta,node('h3',null),node('p',descText,'lesson-description'));card.querySelector('h3').append(trigger);
      if(needs.length)card.append(node('p',`${isEn ? 'Prerequisites: ' : localeText('Nên học trước: ')}${needs.join(', ')}`,'lesson-prerequisite'));
      const percent = done ? 100 : checkIds.length ? Math.round(checkedCount / checkIds.length * 100) : 0;
      const progressBlock = node('div', null, 'lesson-progress');
      const progressCopy = node('div', null, 'lesson-progress__copy');
      progressCopy.append(node('span', isEn ? 'Completed' : localeText('Đã hoàn thành')), node('strong', `${percent}%`, 'lesson-progress__value'));
      const meter = node('progress', null, 'lesson-progress__meter');
      meter.max = 100;
      meter.value = percent;
      meter.setAttribute('aria-label', `${lesson.id}: ${percent}%`);
      progressBlock.title = isEn ? 'Based on your self-marked readings and practices.' : localeText('Theo bài đọc và thực hành bạn tự đánh dấu; không phải đánh giá năng lực.');
      progressBlock.append(progressCopy, meter);
      card.append(progressBlock);

      if (item && Number(item.priority) > 0 && item.why_this_lesson) {
        card.append(richNode(item.why_this_lesson, "lesson-why-note v2-lesson-card__why"));
      }

      const footer = node('div', null, 'lesson-card-footer');
      const duration = node('span', null, 'lesson-duration-tag');
      const effDur = computeEffectiveLessonDuration(lesson, item);
      if (effDur.note) duration.title = effDur.note;
      const durText = done
        ? (isEn ? `Done (~${lesson.estimated_minutes} min base)` : `Đã học (~${lesson.estimated_minutes} phút gốc)`)
        : (isEn ? `${effDur.minutes} min est.` : `${effDur.minutes} phút ước tính`);
      duration.append(glyph('schedule'), node('span', durText));
      const actions = node('div', null, 'lesson-card-actions');
      const action=node('button',done?(isEn?'Review lesson →':localeText('Xem lại bài học →')):(isEn?'Open lesson →':localeText('Mở bài học →')),current?.id===lesson.id?'btn btn--primary':'lesson-open');action.type='button';action.addEventListener('click',()=>openLesson(lesson.id));
      const completeButton = node('button', null, `btn btn--secondary lesson-complete-toggle${done ? ' is-checked' : ''}`);
      completeButton.type = 'button';
      completeButton.setAttribute('aria-pressed', String(done));
      completeButton.setAttribute('aria-label', `${isEn ? 'Mark completed' : localeText('Đánh dấu đã học')}: ${lesson.title}`);
      completeButton.title = done ? (isEn ? 'Unmark lesson' : localeText('Bỏ đánh dấu toàn bộ lesson')) : (isEn ? 'Mark all readings and practices completed' : localeText('Đánh dấu toàn bộ bài đọc và thực hành đã học'));
      completeButton.append(glyph(done ? 'check_circle' : 'radio_button_unchecked'), node('span', done ? (isEn ? 'Completed' : localeText('Đã học')) : (isEn ? 'Mark completed' : localeText('Đánh dấu đã học'))));
      completeButton.addEventListener('click', () => {
        const next = !completed.has(lesson.id);
        setLessonCompleted(lesson.id, next);
        refreshCompletion();
        const anchor = $(`lesson-${lesson.id}`)?.querySelector('.lesson-complete-toggle');
        anchor?.focus();
        if (next) celebrateCompletion(lesson.id, anchor);
        else if (window.LearningCelebration && typeof window.LearningCelebration.hide === 'function') {
          window.LearningCelebration.hide();
        }
      });
      actions.append(action, completeButton);
      footer.append(duration, actions);
      card.append(footer);

      slot.append(connector, card);
      stepLi.append(nodeCol, slot);
      listEl.append(stepLi);
    }

    // End-of-Stage Milestone Checkpoint (`<li>` at end of `<ol>`)
    const milestoneLi = node("li", null, "v2-path-step v2-path-step--milestone");
    milestoneLi.id = "stage-milestone-step";
    const mNodeCol = node("div", null, "v2-path-node-col");
    mNodeCol.setAttribute("aria-hidden", "true");
    const mSpineTop = node("span", null, "v2-path-spine v2-path-spine--top");
    const mNode = node("span", null, "v2-path-node v2-path-node--milestone");
    mNode.append(svgIcon("flag", 20));
    const mSpineBot = node("span", null, "v2-path-spine v2-path-spine--bottom");
    mNodeCol.append(mSpineTop, mNode, mSpineBot);

    const mSlot = node("div", null, "v2-path-slot");
    const mConn = node("span", null, "v2-path-connector");
    mConn.setAttribute("aria-hidden", "true");
    const mCard = node("article", null, "v2-milestone-card");
    const mEyebrow = node("p", "", "v2-milestone-card__eyebrow");
    mEyebrow.id = "milestone-eyebrow";
    const mTitle = node(
      "h3",
      isEn ? "Backend Practice Session · 6–7 questions" : "Phiên phỏng vấn Backend · 6–7 câu",
      "v2-milestone-card__title"
    );
    mTitle.id = "milestone-title";
    const mDesc = node("p", "", "v2-milestone-card__desc");
    mDesc.id = "milestone-desc";
    const mBtnWrap = node("div", null, "v2-milestone-card__actions");
    const mLink = node("a", isEn ? "Practice interview" : "Luyện phỏng vấn", "btn btn--secondary v2-milestone-btn");
    mLink.id = "milestone-practice-link";
    mLink.href = setupPracticeHref();
    mBtnWrap.append(mLink);
    mCard.append(mEyebrow, mTitle, mDesc, mBtnWrap);
    mSlot.append(mConn, mCard);
    milestoneLi.append(mNodeCol, mSlot);
    listEl.append(milestoneLi);

    filterLessons();
  }

  function filterLessons() {
    const term = normalize($("lesson-search")?.value?.trim() || "");
    const acrossStages = Boolean(term) && $("lesson-search-scope")?.value !== "stage";
    const visibleSteps = [];

    document.querySelectorAll(".learning-lesson").forEach((row) => {
      row.hidden = (!acrossStages && row.dataset.phase !== activePhase) || (Boolean(term) && !row.dataset.search.includes(term));
      row.classList.remove("is-left", "is-right", "is-first-visible", "is-last-visible");
      if (!row.hidden) visibleSteps.push(row);
    });

    const phases = [...new Set(catalog.lessons.map((x) => x.phase))];
    const phaseIdx = Math.max(0, phases.indexOf(activePhase));
    const planByIdForPhase = new Map((lastPlan?.ordered_lessons || []).map((it) => [it.lesson_id, it]));
    const group = catalog.lessons.filter((x) => x.phase === activePhase);
    const groupMinutes = group.reduce(
      (acc, l) => acc + (completed.has(l.id) ? 0 : computeEffectiveLessonDuration(l, planByIdForPhase.get(l.id)).minutes),
      0
    );

    const milestoneLi = $("stage-milestone-step");
    if (milestoneLi) {
      milestoneLi.hidden = Boolean(term) || group.length === 0;
      milestoneLi.classList.remove("is-left", "is-right", "is-first-visible", "is-last-visible");
      if (!milestoneLi.hidden) {
        if ($("milestone-eyebrow")) {
          $("milestone-eyebrow").textContent = isEn
            ? `Stage ${pad2(phaseIdx + 1)} Checkpoint`
            : `Mốc cuối chặng ${pad2(phaseIdx + 1)}`;
        }
        if ($("milestone-title")) {
          $("milestone-title").textContent = isEn
            ? `${languageName} Backend Interview · 6–7 questions`
            : `Phiên phỏng vấn Backend · 6–7 câu`;
        }
        if ($("milestone-desc")) {
          $("milestone-desc").textContent = isEn
            ? `Written answers with rubric feedback — check that you can explain all ${group.length} lessons from this stage.`
            : `Tự luận, phản hồi theo rubric — kiểm tra bạn trình bày được ${group.length} bài vừa học.`;
        }
        if ($("milestone-practice-link")) {
          $("milestone-practice-link").textContent = isEn ? "Practice interview" : "Luyện phỏng vấn";
          $("milestone-practice-link").href = setupPracticeHref();
        }
        visibleSteps.push(milestoneLi);
      }
    }

    // Assign alternating left/right zigzag classes & spine start/end flags
    visibleSteps.forEach((stepEl, idx) => {
      stepEl.classList.add(idx % 2 === 0 ? "is-left" : "is-right");
      if (idx === 0) stepEl.classList.add("is-first-visible");
      if (idx === visibleSteps.length - 1) stepEl.classList.add("is-last-visible");
    });

    const lessonMatchCount = term ? visibleSteps.length : group.length;
    if ($("active-phase-title")) {
      $("active-phase-title").textContent = term
        ? isEn
          ? `Search results (${lessonMatchCount} lessons)`
          : `Kết quả tìm kiếm (${lessonMatchCount} bài)`
        : isEn
          ? `Stage ${pad2(phaseIdx + 1)} · ${phaseLabel(activePhase)}`
          : `Chặng ${pad2(phaseIdx + 1)} · ${phaseLabel(activePhase)}`;
    }
    if ($("phase-progress-label")) {
      $("phase-progress-label").textContent = term
        ? acrossStages
          ? (isEn ? "Across all stages" : "Trong tất cả các chặng")
          : phaseLabel(activePhase)
        : isEn
          ? `${group.length} lessons + 1 checkpoint · ${formatHoursEst(groupMinutes)}`
          : `${group.length} bài + 1 mốc kiểm tra · ${formatHoursEst(groupMinutes)}`;
    }
    if ($("lesson-filter-status")) {
      const scopedLessonCount = acrossStages ? catalog.lessons.length : group.length;
      $("lesson-filter-status").textContent = isEn
        ? `Showing ${lessonMatchCount}/${scopedLessonCount} lessons`
        : `Hiển thị ${lessonMatchCount}/${scopedLessonCount} bài học`;
    }

    const empty = $("no-lessons");
    if (empty) empty.hidden = lessonMatchCount > 0;

    // Next-Stage Transition Footer
    const nextWrap = $("next-stage-wrap");
    if (nextWrap) {
      nextWrap.hidden = Boolean(term) || phases.length <= 1;
      if (!nextWrap.hidden) {
        const hasNextStage = phaseIdx < phases.length - 1;
        const targetIdx = hasNextStage ? phaseIdx + 1 : 0;
        const targetPhase = phases[targetIdx];
        const targetGroup = catalog.lessons.filter((x) => x.phase === targetPhase);
        if ($("next-stage-num")) $("next-stage-num").textContent = pad2(targetIdx + 1);
        if ($("next-stage-title")) {
          $("next-stage-title").textContent = hasNextStage
            ? isEn
              ? `Next: Stage ${pad2(targetIdx + 1)} · ${phaseLabel(targetPhase)}`
              : `Tiếp theo: Chặng ${pad2(targetIdx + 1)} · ${phaseLabel(targetPhase)}`
            : isEn
              ? `Completed final stage view · Stage 01 · ${phaseLabel(targetPhase)}`
              : `Đang ở chặng cuối · Xem lại Chặng 01 · ${phaseLabel(targetPhase)}`;
        }
        if ($("next-stage-meta")) {
          $("next-stage-meta").textContent = isEn
            ? `${targetGroup.length} lessons · preview anytime`
            : `${targetGroup.length} bài · bạn có thể xem trước bất cứ lúc nào`;
        }
        if ($("advance-next-stage-label")) {
          $("advance-next-stage-label").textContent = hasNextStage
            ? (isEn ? "Next Stage" : "Sang Chặng tiếp theo")
            : (isEn ? "Back to Stage 01" : "Về Chặng 01");
        }
        const advBtn = $("advance-next-stage-btn");
        if (advBtn) {
          advBtn.onclick = () => {
            activePhase = targetPhase;
            renderPhases();
            filterLessons();
            const prefersReduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
            $("path-canvas-section")?.scrollIntoView({
              behavior: prefersReduced ? "auto" : "smooth",
              block: "start",
            });
          };
        }
      }
    }
  }

  function renderProgressCard() {
    if (!catalog) return;
    const total = catalog.lessons.length;
    const doneTotal = catalog.lessons.filter((l) => completed.has(l.id)).length;
    const pct = total > 0 ? Math.round((doneTotal / total) * 100) : 0;

    if ($("self-progress-total")) {
      $("self-progress-total").textContent = isEn
        ? `${doneTotal} / ${total} lessons`
        : `${doneTotal} / ${total} bài`;
    }
    if ($("self-progress-fill")) {
      $("self-progress-fill").style.width = `${pct}%`;
    }

    const phasesHost = $("self-progress-phases");
    if (!phasesHost) return;
    phasesHost.replaceChildren();
    const phases = [...new Set(catalog.lessons.map((x) => x.phase))];
    phases.forEach((phase, idx) => {
      const group = catalog.lessons.filter((x) => x.phase === phase);
      const done = group.filter((x) => completed.has(x.id)).length;
      const row = node(
        "button",
        null,
        `v2-progress-phase-row${activePhase === phase ? " is-active" : ""}${done === group.length && group.length > 0 ? " is-complete" : ""}`
      );
      row.type = "button";
      const left = node("span", `${pad2(idx + 1)}  ${phaseLabel(phase)}`, "v2-progress-phase-row__name");
      const right = node("span", `${done}/${group.length}`, "v2-progress-phase-row__count");
      row.append(left, right);
      row.addEventListener("click", () => {
        activePhase = phase;
        renderPhases();
        filterLessons();
        renderProgressCard();
      });
      phasesHost.append(row);
    });
  }

  function renderSourcesCard() {
    if (!catalog) return;
    const host = $("course-list");
    if (host) {
      host.replaceChildren();
      const seenCourseUrls = new Set();
      for (const course of catalog.courses) {
        const cKey = canonicalUrlKey(course.url);
        if (cKey && seenCourseUrls.has(cKey)) continue;
        if (cKey) seenCourseUrls.add(cKey);
        const row = node("div", null, "v2-source-row");
        const link = sourceLink(course);
        link.className = "v2-source-row__link";
        link.title = `${course.provider} · ${access[course.access] || course.access}`;

        const badgeInfo = shortAccess[course.access] || {
          label: access[course.access] || course.access,
          free: false,
        };
        const chip = node(
          "span",
          badgeInfo.label,
          `v2-source-chip${badgeInfo.free ? " v2-source-chip--free" : " v2-source-chip--paid"}`
        );
        row.append(link, chip);
        host.append(row);
      }
    }
    if ($("catalog-provenance")) {
      $("catalog-provenance").textContent = isEn
        ? `Sources verified ${formatIsoDateVi(catalog.researched_at)}`
        : `Kiểm tra nguồn ${formatIsoDateVi(catalog.researched_at)}`;
    }
  }

  let celebrationTimer;
  const celebratedDays = new Set();
  function mountStudyCelebration() {
    const panel = $("study-celebration");
    if (!panel?.matches(":popover-open")) return;
    const parent = document.querySelector("dialog[open]") || document.body;
    if (panel.parentElement !== parent) { panel.hidePopover(); parent.append(panel); panel.showPopover(); }
  }
  for (const dialog of [reader, settings, todayDialog]) dialog?.addEventListener("close", () => {
    const panel = $("study-celebration");
    if (dialog.contains(panel)) { panel.hidePopover(); document.body.append(panel); }
  });
  function showStudyCelebration(title, copy) {
    const panel = $("study-celebration");
    if (!panel) return;
    const parent = document.querySelector("dialog[open]") || document.body;
    if (panel.matches(":popover-open")) panel.hidePopover();
    parent.append(panel);
    $("study-celebration-title").textContent = title;
    $("study-celebration-copy").textContent = copy;
    void panel.offsetWidth;
    panel.showPopover();
    clearTimeout(celebrationTimer);
    celebrationTimer = setTimeout(() => {
      if (panel.matches(":popover-open")) panel.hidePopover();
    }, 8000);
    window.LearningCelebration?.show({whole: true});
  }
  $("study-celebration-close")?.addEventListener("click", () => {
    $("study-celebration").hidePopover();
    window.LearningCelebration?.hide();
  });
  function celebrateStudyDay() {
    const milestone = `${lastPlan?.plan_id}:${lastPlan?.study_day_index}`;
    if (celebratedDays.has(milestone)) return false;
    try { if (sessionStorage.getItem(`study-celebrated:${milestone}`)) return false; } catch (_) {}
    celebratedDays.add(milestone);
    try { sessionStorage.setItem(`study-celebrated:${milestone}`, "1"); } catch (_) {}
    showStudyCelebration(isEn ? "Today's learning tasks completed!" : "Chúc mừng hoàn thành nhiệm vụ học tập hôm nay!",
      lastPlan?.next_study_day
        ? (isEn ? "Progress saved. Ready for the next session!" : "Tiến độ đã lưu. Sẵn sàng cho buổi tiếp theo!")
        : (isEn ? "All tasks in your study plan are complete." : "Bạn đã hoàn thành các nhiệm vụ trong lộ trình."));
    return true;
  }
  function updateNextDayControls() {
    const next = $("study-next-day");
    if (next) next.hidden = !lastPlan?.daily_completed || !lastPlan?.next_study_day || todayDialog?.classList.contains("is-week-view");
    if ($("today-open-settings")) $("today-open-settings").hidden = next ? !next.hidden : false;
  }
  $("study-next-day")?.addEventListener("click", async () => {
    const button = $("study-next-day");
    if (button.disabled) return;
    button.disabled = true;
    try {
      await saving;
      const state = await api.nextStudyDay(roadmapLanguage, lastPlan.plan_id, lastPlan.study_day_index);
      journey = state;
      renderPlan(state.active_plan);
      switchTodayTab("tasks");
      $("study-celebration")?.hidePopover();
    } catch (error) { showStudyError(error); }
    finally { button.disabled = false; }
  });

  function celebrateCompletion(id, anchor) {
    const lesson = lessons.get(id);
    const checkIds = lessonCheckIds(lesson);
    const count = checkIds.filter((checkId) => itemChecks.has(checkId)).length;
    if ($("learning-completion-announcement")) {
      $("learning-completion-announcement").textContent = completed.has(id)
        ? isEn
          ? `Marked ${lesson.title} as completed.`
          : `Đã đánh dấu hoàn thành ${lesson.title}.`
        : isEn
          ? `${lesson.title}: ${count}/${checkIds.length} items marked.`
          : `${lesson.title}: ${count}/${checkIds.length} mục đã đánh dấu.`;
    }
    if (completed.has(id)) window.InterviewSoundFX?.playCelebrate();
    else window.InterviewSoundFX?.playTick();
    if (anchor && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      anchor.classList.remove("ux-pulse-once");
      void anchor.offsetWidth;
      anchor.classList.add("ux-pulse-once");
      anchor.addEventListener("animationend", () => anchor.classList.remove("ux-pulse-once"), { once: true });
    }
  }

  let saving = Promise.resolve();
  function saveChecks(changes) {
    if (!api?.updateLearningProgress || !changes.length) return;
    const scope = {language: roadmapLanguage, catalog_version: catalog.version, plan_id: lastPlan?.plan_id};
    saving = saving.then(async () => {
      let response;
      for (const [item_key, completed] of changes) {
        response = await api.updateLearningProgress({...scope, item_key, completed});
      }
      if (!response?.persisted) throw new Error(message("error"));
      $("reader-save-error").hidden = true;
      let dayCelebrated = false;
      if (response.active_plan) {
        const prevCount = celebratedDays.size;
        renderPlan(response.active_plan);
        dayCelebrated = celebratedDays.size > prevCount;
      }
      if (!dayCelebrated) {
        const lessonId = changes.find(([key, done]) => done && key.startsWith("lesson:"))?.[0].slice(7);
        if (lessonId && response.completed_item_keys?.includes(`lesson:${lessonId}`)) {
          showStudyCelebration(isEn ? "Lesson completed!" : "Chúc mừng hoàn thành bài học!", lessons.get(lessonId)?.title || lessonId);
        }
      }
    }).catch(async error => {
      await load(false);
      if (reader.open) {
        refreshCompletion();
        $("reader-save-error").textContent = error.message || message("error");
        $("reader-save-error").hidden = false;
      }
      showStudyError(error);
    });
  }

  function setLessonCompleted(id, done) {
    if (done) completed.add(id);
    else completed.delete(id);
    const lesson = lessons.get(id);
    if (lesson) {
      for (const checkId of lessonCheckIds(lesson)) {
        if (done) itemChecks.add(checkId);
        else itemChecks.delete(checkId);
      }
    }
    writeStorage(key(), [...completed]);
    writeStorage(itemChecksKey(), [...itemChecks]);
    saveChecks([[`lesson:${id}`, done]]);
  }

  function refreshCompletion() {
    renderNodes();
    renderPhases();
    renderTodaySchedule();
    renderProgressCard();
    if (selectedLesson && $("lesson-complete")) $("lesson-complete").checked = completed.has(selectedLesson);
    if (selectedLesson && reader?.open && $("lesson-dialog-description")) {
      const openLessonObj = lessons.get(selectedLesson);
      if (openLessonObj) {
        const planItemOpen = (lastPlan?.ordered_lessons || []).find((it) => it.lesson_id === selectedLesson) || null;
        const openDur = computeEffectiveLessonDuration(openLessonObj, planItemOpen);
        const durNodes = $("lesson-dialog-description").querySelectorAll(".lesson-spec-item");
        const lastSpec = durNodes[durNodes.length - 1];
        const textSpan = lastSpec?.querySelector(".lesson-spec-text") || lastSpec?.querySelector("span");
        if (textSpan) {
          textSpan.textContent = completed.has(selectedLesson)
            ? (isEn ? `Completed (~${openLessonObj.estimated_minutes} min base)` : `Đã hoàn thành (~${openLessonObj.estimated_minutes} phút gốc)`)
            : (isEn ? `${openDur.minutes} min remaining` : `${openDur.minutes} phút ước tính`);
        }
      }
    }
    reader?.querySelectorAll("[data-check-id]").forEach((button) => {
      const checked = itemChecks.has(button.dataset.checkId);
      button.classList.toggle("is-checked", checked);
      button.setAttribute("aria-pressed", String(checked));
      button.replaceChildren(glyph('check'));
      button.title = checked
        ? isEn
          ? "Marked as completed"
          : localeText("Đã tự đánh dấu hoàn thành mục này")
        : isEn
          ? "Mark this item as viewed"
          : localeText("Đánh dấu đã xem mục này");
    });
  }

  function createCheckButton(checkId, label, serverSync = null) {
    const checked = itemChecks.has(checkId);
    const btn = node(
      "button",
      null,
      `stitch-check-btn${checked ? " is-checked" : ""}`
    );
    btn.type = "button";
    btn.dataset.checkId = checkId;
    btn.append(glyph('check'));
    btn.setAttribute("aria-pressed", String(checked));
    btn.setAttribute("aria-label", label);
    btn.title = checked
      ? isEn
        ? "Marked as completed"
        : localeText("Đã tự đánh dấu hoàn thành mục này")
      : isEn
        ? "Mark this item as viewed"
        : localeText("Đánh dấu đã xem mục này");
    btn.addEventListener("click", () => {
      const next = !itemChecks.has(checkId);
      if (next) itemChecks.add(checkId);
      else itemChecks.delete(checkId);
      const lesson = lessons.get(selectedLesson);
      const wasLessonDone = completed.has(lesson.id);
      const checkIds = lessonCheckIds(lesson);
      const isLessonDoneNow = Boolean(checkIds.length && checkIds.every((id) => itemChecks.has(id)));
      if (isLessonDoneNow) completed.add(lesson.id);
      else completed.delete(lesson.id);

      let syncItemKey = null;
      let syncCompleted = next;
      if (serverSync?.kind === "unit" && serverSync.unit?.id) {
        syncItemKey = `unit:${serverSync.unit.id}`;
        syncCompleted = unitIsChecked(lesson, serverSync.unit, serverSync.unitIndex);
        if (syncCompleted) itemChecks.add(syncItemKey);
        else itemChecks.delete(syncItemKey);
      } else if (serverSync?.kind === "practice" && serverSync.practiceId) {
        syncItemKey = `practice:${serverSync.practiceId}`;
        syncCompleted = next;
        if (syncCompleted) itemChecks.add(syncItemKey);
        else itemChecks.delete(syncItemKey);
      }

      writeStorage(key(), [...completed]);
      writeStorage(itemChecksKey(), [...itemChecks]);
      refreshCompletion();
      if (next) celebrateCompletion(lesson.id, btn);

      const changes = syncItemKey ? [[syncItemKey, syncCompleted]] : [];
      if (isLessonDoneNow !== wasLessonDone) changes.push([`lesson:${lesson.id}`, isLessonDoneNow]);
      saveChecks(changes);
    });
    return btn;
  }

  function glyph(name, cls = '', size = 16) {
    return svgIcon(name, size, cls);
  }

  function makeExternalButton(url, titleText, cls = 'stitch-source-cta') {
    const a = sourceLink({ url, title: '' });
    a.className = cls;
    a.replaceChildren(inlineNode('span', titleText), glyph('open_in_new', 'stitch-external-icon', 15));
    return a;
  }

  function buildSectionHeader(titleText, rightNode) {
    const head = node('div', null, 'lesson-section-head');
    const left = node('div', null, 'lesson-section-head__left');
    const accent = node('span', null, 'lesson-section-accent');
    accent.setAttribute('aria-hidden', 'true');
    left.append(accent, node('h3', titleText, 'reader-heading'));
    head.append(left);
    if (rightNode) head.append(rightNode);
    return head;
  }

  function openLesson(id) {
    const lesson = lessons.get(id);
    if (!lesson) return;
    selectedLesson = id;
    $('lesson-dialog-meta').textContent = `${id} · ${phaseLabel(lesson.phase)}`;
    window.InterviewMarkdown?.formatInline($('lesson-dialog-title'), lesson.title);

    const descHost = $('lesson-dialog-description');
    descHost.replaceChildren();
    const planItemForModal = (lastPlan?.ordered_lessons || []).find((it) => it.lesson_id === id) || null;
    const modalDur = computeEffectiveLessonDuration(lesson, planItemForModal);
    const specs = [
      ['auto_stories', isEn ? `${lesson.units.length} sub-lessons` : `${lesson.units.length} bài học nhỏ`],
      ['terminal', isEn ? `${lesson.practices.length} practices` : `${lesson.practices.length} bài thực hành`],
      ['schedule', completed.has(id)
        ? (isEn ? `Completed (~${lesson.estimated_minutes} min base)` : `Đã hoàn thành (~${lesson.estimated_minutes} phút gốc)`)
        : (isEn ? `${modalDur.minutes} min remaining` : `${modalDur.minutes} phút ước tính`)],
    ];
    specs.forEach(([iconName, text], idx) => {
      const span = node('span', null, 'lesson-spec-item');
      span.append(glyph(iconName, 'lesson-spec-icon', 16), node('span', text, 'lesson-spec-text'));
      descHost.append(span);
      if (idx < specs.length - 1) descHost.append(node('span', '•', 'lesson-spec-sep'));
    });

    const prereqHost = $('lesson-dialog-prereq');
    if (prereqHost) {
      prereqHost.replaceChildren();
      prereqHost.hidden = lesson.prerequisite_ids.length === 0;
      if (lesson.prerequisite_ids.length) {
        const iconTile = node('span', null, 'lesson-prereq-icon');
        iconTile.setAttribute('aria-hidden', 'true');
        iconTile.append(glyph('school'));
        const content = node('div', null, 'lesson-prereq-links');
        content.append(node('span', isEn ? 'Prerequisites:' : localeText('Nên học trước:'), 'lesson-prereq-label'));
        for (const dep of lesson.prerequisite_ids) {
          const depLesson = lessons.get(dep);
          const a = node('button', null, 'lesson-prereq-chip');
          a.type = 'button';
          a.append(
            node('span', `${dep} – ${depLesson ? depLesson.title : dep}`),
            glyph('arrow_outward', 'lesson-prereq-arrow', 14)
          );
          a.addEventListener('click', () => openLesson(dep));
          content.append(a);
        }
        prereqHost.append(iconTile, content);
      }
    }

    const host = $('lesson-body');
    host.replaceChildren();

    const readingSection = node('section', null, 'lesson-reader-section');
    readingSection.append(buildSectionHeader(
      isEn ? 'Source readings & guides' : localeText('Bài đọc & blog tại nguồn'),
      node('span', isEn ? 'OFFICIAL DOCS' : 'TÀI LIỆU CHÍNH THỨC', 'lesson-section-kicker')
    ));
    const list = node('ol', null, 'learning-units-list');
    dedupLessonUnitsReadings(lesson).forEach(({ unit, unitIndex, readingIds }) => {
      if (!readingIds.length) return;
      const li = node('li', null, 'unit-card');
      li.dataset.task = "unit:" + unit.id;
      const idxBadge = node('span', String(unitIndex + 1).padStart(2, '0'), 'unit-index-badge');
      const unitMain = node('div', null, 'unit-card__main');
      unitMain.append(inlineNode('h4', unit.title, 'unit-card__title'));

      for (const rid of readingIds) {
        const r = resources.get(rid);
        if (!r) continue;
        const block = node('div', null, 'learning-reading');
        const info = node('div', null, 'learning-reading__info');
        const metaRow = node('div', null, 'learning-reading__meta');
        const metaItems = [
          node('strong', r.provider, 'reading-provider'),
          node('span', access[r.access] || r.access),
          node('span', r.language, 'reading-lang-pill'),
        ];
        if (r.edition) {
          const editionLabel = r.edition === 'rolling_checked_2026'
            ? (isEn ? 'Rolling source · checked 2026' : 'Nguồn cập nhật liên tục · kiểm tra 2026')
            : r.edition;
          metaItems.push(node('span', editionLabel, 'reading-edition'));
        }
        metaItems.forEach((item, idx) => {
          metaRow.append(item);
          if (idx < metaItems.length - 1) metaRow.append(node('span', '•', 'reading-dot'));
        });
        info.append(metaRow);

        const dateParts = [];
        if (r.publication_date) dateParts.push(isEn ? `Published: ${r.publication_date}` : `Công bố: ${r.publication_date}`);
        if (r.updated_date) dateParts.push(isEn ? `Updated: ${r.updated_date}` : `Cập nhật: ${r.updated_date}`);
        const verifiedLine = node('div', null, 'learning-reading__verified');
        verifiedLine.append(
          glyph('verified_user', 'reading-verified-icon', 15),
          node('span', isEn
            ? `Source verified: ${r.verified_at}${dateParts.length ? ` · ${dateParts.join(' · ')}` : ''}`
            : `Kiểm tra nguồn: ${r.verified_at}${dateParts.length ? ` · ${dateParts.join(' · ')}` : ''}`)
        );
        info.append(verifiedLine);

        if (r.alternative_url) {
          const alt = makeExternalButton(r.alternative_url, isEn ? 'Official backup source' : localeText('Nguồn dự phòng chính thức'), 'reading-alt-link');
          info.append(alt);
        }

        const actions = node('div', null, 'learning-reading__actions');
        actions.append(
          makeExternalButton(r.url, r.title, 'stitch-source-cta'),
          createCheckButton(
            `${id}:u:${unit.id || unitIndex}:${r.id || rid}`,
            isEn ? `Mark ${r.title} as completed` : `Đánh dấu hoàn thành ${r.title}`,
            { kind: "unit", unit, unitIndex }
          )
        );
        block.append(info, actions);
        unitMain.append(block);
      }

      li.append(idxBadge, unitMain);
      list.append(li);
    });
    readingSection.append(list);
    host.append(readingSection);

    const practiceShell = node('section', null, 'practice-section-shell');
    practiceShell.append(buildSectionHeader(
      isEn ? 'Applied practice exercises' : localeText('Bài thực hành áp dụng'),
      node('span', isEn ? `${lesson.practices.length} practices` : `${lesson.practices.length} bài thực hành`, 'accent-pill practice-count-pill')
    ));
    const practiceList = node('div', null, 'practice-card-stack');
    lesson.practices.forEach((practice, pIdx) => {
      const seenPracticeUrls = new Set();
      const resourceIds = (practice.resource_ids || []).filter(rid => {
        const resource = resources.get(rid); if (!resource) return false;
        const url = canonicalUrlKey(resource.url); if (seenPracticeUrls.has(url)) return false;
        seenPracticeUrls.add(url); return true;
      });
      const block = node('article', null, 'learning-practice');
      block.dataset.task = "practice:" + practice.id;
      const cardHead = node('div', null, 'practice-card-head');
      const kindText = practice.kind === 'project_original'
        ? (isEn ? 'Project-authored exercise' : localeText('Bài vận dụng do nhóm biên soạn'))
        : practice.kind === 'official_assignment'
          ? (isEn ? 'Official source exercise' : localeText('Bài tập gốc tại nguồn'))
          : (isEn ? 'Source example / lab' : 'Ví dụ / lab trong nguồn');
      const kindIcon = practice.kind === 'project_original' ? 'assignment' : 'code_blocks';
      const kindPill = node('span', null, `practice-kind-pill${practice.kind === 'project_original' ? ' is-original' : ''}`);
      kindPill.append(glyph(kindIcon, 'practice-kind-icon', 15), node('span', kindText));
      cardHead.append(
        kindPill,
        createCheckButton(
          `${id}:p:${pIdx}`,
          isEn ? `Mark ${practice.title} as completed` : `Đánh dấu hoàn thành ${practice.title}`,
          { kind: "practice", practiceId: practice.id }
        )
      );

      const copyWrap = node('div', null, 'practice-card-copy');
      copyWrap.append(inlineNode('h4', practice.title), richNode(practice.instructions));

      block.append(cardHead, copyWrap);

      if (resourceIds.length) {
        if (practice.kind === 'project_original') {
          const refGroup = node('div', null, 'practice-refs-group');
          refGroup.append(node('span', isEn ? 'RELATED REFERENCES:' : 'TÀI LIỆU THAM KHẢO LIÊN QUAN:', 'practice-refs-label'));
          const refRow = node('div', null, 'practice-refs-row');
          resourceIds.forEach((rid) => {
            const r = resources.get(rid);
            const pill = sourceLink({ url: r.url, title: '' });
            pill.className = 'practice-ref-pill';
            pill.replaceChildren(
              glyph('menu_book', 'practice-ref-icon', 15),
              inlineNode('span', r.title),
              glyph('open_in_new', 'stitch-external-icon', 14)
            );
            refRow.append(pill);
          });
          refGroup.append(refRow);
          block.append(refGroup);
        } else {
          const primaryRes = resources.get(resourceIds[0]);
          const actionBox = node('div', null, 'practice-action-box');
          const boxLeft = node('div', null, 'practice-action-box__info');
          const iconTile = node('span', null, 'practice-action-icon');
          iconTile.setAttribute('aria-hidden', 'true');
          iconTile.append(glyph('terminal'));
          const boxText = node('div', null, 'practice-action-text');
          boxText.append(
            inlineNode('strong', primaryRes.title),
            node('small', `${primaryRes.provider} · ${access[primaryRes.access] || primaryRes.access}`)
          );
          boxLeft.append(iconTile, boxText);
          const primaryCta = makeExternalButton(primaryRes.url, isEn ? 'Open practice source' : localeText('Mở nguồn thực hành'), 'btn btn--primary stitch-practice-cta');
          actionBox.append(boxLeft, primaryCta);
          block.append(actionBox);

          if (resourceIds.length > 1) {
            const extraRow = node('div', null, 'practice-refs-row');
            resourceIds.slice(1).forEach((rid) => {
              const r = resources.get(rid);
              const pill = makeExternalButton(r.url, r.title, 'practice-ref-pill');
              extraRow.append(pill);
            });
            block.append(extraRow);
          }
        }
      }

      const costLine = node('p', null, 'practice-cost-note');
      costLine.append(
        glyph(practice.kind === 'project_original' ? 'verified' : 'info', 'practice-note-icon', 15),
        node('span', practice.cost_note)
      );
      block.append(costLine);
      practiceList.append(block);
    });
    practiceShell.append(practiceList);
    host.append(practiceShell);

    const courseBox = node('details', null, 'lesson-course-details');
    const courseSummary = node('summary', null, 'lesson-course-summary');
    const summaryLeft = node('span', null, 'lesson-course-summary__left');
    summaryLeft.append(glyph('arrow_right', 'lesson-course-arrow', 16), node('span', isEn ? 'Reference courses for this lesson' : localeText('Khóa học tham khảo cho lesson này')));
    courseSummary.append(summaryLeft, node('span', isEn ? `${lesson.course_ids.length} courses` : `${lesson.course_ids.length} khóa học`, 'lesson-course-count'));
    courseBox.append(courseSummary);

    const courseRows = node('div', null, 'lesson-course-list');
    for (const cid of lesson.course_ids) {
      const course = courses.get(cid);
      if (!course) continue;
      const row = node('div', null, 'lesson-course-item');
      const left = node('div', null, 'lesson-course-item__info');
      left.append(glyph('smart_display', 'lesson-course-video-icon', 18));
      const textWrap = node('div');
      textWrap.append(
        inlineNode('strong', course.title),
        node('small', `${access[course.access] || course.access} · ${course.edition}`)
      );
      left.append(textWrap);
      row.append(left, makeExternalButton(course.url, isEn ? 'View course' : 'Xem khóa học', 'stitch-source-cta stitch-source-cta--compact'));
      courseRows.append(row);
    }
    courseBox.append(courseRows);
    host.append(courseBox);

    if (lesson.completion_note) {
      const note = node('p', null, 'lesson-completion-note learning-note');
      note.append(glyph('verified', 'practice-note-icon', 15), inlineNode('span', lesson.completion_note));
      host.append(note);
    }

    $('lesson-complete').checked = completed.has(id);
    const index = catalog.lessons.findIndex((x) => x.id === id);
    $('next-lesson').hidden = index === catalog.lessons.length - 1;
    if (!reader.open) reader.showModal();
    else reader.scrollTop = 0;
    history.replaceState(null, '', `#lesson-${id}`);
  }
  function renderFeasibilityBanner(plan) {
    const banner = $("s9-feasibility-banner");
    if (plan?.schedule_basis === "tasks") { if (banner) banner.hidden = true; return; }
    const titleEl = $("s9-feasibility-title");
    const msgEl = $("s9-feasibility-message");
    if (!banner || !msgEl) return;
    if (!plan) {
      banner.hidden = true;
      return;
    }
    const feas = plan.feasibility || null;
    const isShort =
      plan.feasible === false ||
      (feas && (feas.status === "infeasible" || feas.status === "tight_defer_optional"));
    if (!isShort) {
      banner.hidden = true;
      return;
    }

    const remMins = feas?.remaining_estimated_minutes ?? plan.total_estimated_minutes ?? 0;
    const availMins = feas?.available_minutes ?? plan.available_minutes ?? 0;
    const needHrs = Math.round((remMins / 60) * 10) / 10;
    const availHrs = Math.round((availMins / 60) * 10) / 10;
    const deferredStages = Array.isArray(feas?.deferred_stage_numbers) ? feas.deferred_stage_numbers : [];

    if (titleEl) {
      titleEl.textContent = isEn
        ? "Schedule cannot fit the entire roadmap"
        : localeText("Lịch hiện tại chưa đủ cho toàn bộ lộ trình");
    }

    if (isEn) {
      const deferNote = deferredStages.length
        ? ` Suggested: defer Stage ${deferredStages.join(", ")} until after your interview, or adjust your weekly hours.`
        : " Adjust weeks, hours/week, or filter by priority skill gaps.";
      msgEl.textContent = `Needs ~${needHrs} hrs (estimated), while you have ~${availHrs} hrs available.${deferNote}`;
    } else {
      msgEl.textContent =
        feas?.s9_message ||
        `Cần khoảng ${needHrs} giờ (ước tính), bạn có khoảng ${availHrs} giờ khả dụng. Gợi ý điều chỉnh quỹ giờ mỗi tuần hoặc để chặng cuối sau buổi phỏng vấn.`;
    }
    banner.hidden = false;
  }

  function localizePlanReason(reasonText) {
    const raw = String(reasonText || "").trim();
    if (!raw || !isEn) return raw;
    const fromCat = window.__I18N__?.content?.(raw, "en");
    if (fromCat && fromCat !== raw) return fromCat;
    const stageMatch = /^Thuộc chặng (.+) trong mục tiêu học bạn đã xác nhận\.$/i.exec(raw);
    if (stageMatch) {
      return `Part of Stage "${phaseLabel(stageMatch[1].trim())}" in your confirmed learning goal.`;
    }
    const prereqMatch = /^Nền tảng tiên quyết trước khi học bài ([A-Z0-9]+)\s*\((.+)\)\.$/i.exec(raw);
    if (prereqMatch) {
      const depId = prereqMatch[1];
      const depTitle = lessons?.get(depId)?.title || window.__I18N__?.content?.(prereqMatch[2], "en") || prereqMatch[2];
      return `Prerequisite foundation before ${depId} (${depTitle}).`;
    }
    const directGapMatch = /^Khớp trực tiếp điểm thiếu ở (.+)$/i.exec(raw);
    if (directGapMatch) return `Directly addresses observed skill gap in ${directGapMatch[1]}`;
    const transferGapMatch = /^Ôn kiến thức chuyển giao từ điểm thiếu ở (.+)$/i.exec(raw);
    if (transferGapMatch) return `Transferable review for observed skill gap in ${transferGapMatch[1]}`;
    const unclearMatch = /^Làm rõ thêm căn cứ thực hành cho (.+)$/i.exec(raw);
    if (unclearMatch) return `Clarifies practical evidence for ${unclearMatch[1]}`;
    const jdQuoteMatch = /^Bám sát yêu cầu trong JD:\s*(.+)$/i.exec(raw);
    if (jdQuoteMatch) return `Aligned with target JD requirement: ${jdQuoteMatch[1]}`;
    if (raw === "Chuẩn bị cho yêu cầu bắt buộc trích từ tin tuyển dụng mục tiêu.") {
      return "Prepares for a must-have requirement from your target job posting.";
    }
    if (raw === "Chuẩn bị cho điểm cộng ưu tiên trích từ tin tuyển dụng mục tiêu.") {
      return "Prepares for a preferred bonus skill from your target job posting.";
    }
    if (raw === "Bổ sung căn cứ còn bỏ ngỏ trong lượt Mô phỏng tình huống.") {
      return "Clarifies open evidence from your Decision Replay session.";
    }
    const replayMatch = /^Khắc phục điểm mù từ Mô phỏng tình huống:\s*(.+)\.$/i.exec(raw);
    if (replayMatch) return `Addresses Decision Replay blind spot: ${replayMatch[1]}.`;
    if (raw === "Ôn tập rút gọn (Fast-Track) để giữ nhịp trước buổi phỏng vấn; hồ sơ hiện tại đã đạt căn cứ tốt.") {
      return "Concise Fast-Track review before your interview; your current profile already shows solid evidence.";
    }
    return raw;
  }

  function localizePlanWarning(warningText) {
    const raw = String(warningText || "").trim();
    if (!raw || !isEn) return raw;
    const fromCat = window.__I18N__?.content?.(raw, "en");
    if (fromCat && fromCat !== raw) return fromCat;
    const staticWarnings = {
      "Thời lượng là ước tính; hoàn thành bài tự học không phải xác nhận thành thạo.":
        "Durations are estimates; self-marking a lesson complete does not certify mastery.",
      "Ngân hàng phỏng vấn ưu tiên câu hỏi kiến trúc, SQL, thuật toán và bảo mật dùng chung cho Java; không suy diễn điểm cú pháp Python thành năng lực Java.":
        "The interview bank prioritizes shared architecture, SQL, algorithm, and security questions for Java; Python syntax scores are not inferred as Java proficiency.",
      "Một số tiêu chí đang ở trạng thái chưa đủ bằng chứng (không tính điểm 0); chỉ gợi ý bước ôn kiểm chứng ngắn gọn thay vì xếp toàn bộ lộ trình dài.":
        "Some criteria currently have insufficient evidence (never counted as 0 points); suggesting a brief verification review instead of scheduling the full roadmap.",
      "Hồ sơ hiện tại ghi nhận điểm mạnh ổn định; lộ trình chuyển sang chế độ ôn tập rút gọn (Fast-Track) thay vì học lại toàn bộ từ đầu.":
        "Your profile shows consistent strengths; switching to a concise Fast-Track review instead of repeating the full roadmap from scratch.",
      "Chưa có điểm thiếu phù hợp có căn cứ; khởi tạo chặng nền tảng ngắn gọn, không tự gán kỹ năng yếu.":
        "No confirmed skill gaps yet; starting with a concise foundational slice without assuming weak skills.",
      "Một số bài đã tự đánh dấu vẫn liên quan điểm thiếu trong hồ sơ; tự đánh dấu không xóa bằng chứng đánh giá.":
        "Some self-marked lessons still relate to observed gaps in your profile; self-marking does not erase rubric evaluation evidence.",
    };
    if (staticWarnings[raw]) return staticWarnings[raw];
    const deferDeadline = /^Phần còn lại cần khoảng ([\d.]+) giờ \(ước tính\); với (\d+) giờ\/tuần, từ nay đến ([\d/]+) bạn có khoảng ([\d.]+) giờ\. Gợi ý: ưu tiên Chặng 1 đến Chặng 4, để Chặng 5 sau buổi phỏng vấn\.$/i.exec(raw);
    if (deferDeadline) {
      return `Remaining lessons need ~${deferDeadline[1]} hrs (estimated); at ${deferDeadline[2]} hrs/wk until ${deferDeadline[3]}, you have ~${deferDeadline[4]} hrs. Suggested: prioritize Stages 1–4 and defer Stage 5 until after your interview.`;
    }
    const deferWeeks = /^Phần còn lại cần khoảng ([\d.]+) giờ \(ước tính\), bạn có khoảng ([\d.]+) giờ\. Gợi ý: ưu tiên Chặng 1 đến Chặng 4, để Chặng 5 sau buổi phỏng vấn\.$/i.exec(raw);
    if (deferWeeks) {
      return `Remaining lessons need ~${deferWeeks[1]} hrs (estimated), while you have ~${deferWeeks[2]} hrs. Suggested: prioritize Stages 1–4 and defer Stage 5 until after your interview.`;
    }
    const infeasDeadline = /^Phần còn lại cần khoảng ([\d.]+) giờ \(ước tính\); với (\d+) giờ\/tuần, trước ([\d/]+) bạn có khoảng ([\d.]+) giờ \(thiếu khoảng (\d+) phút ước tính\)\. Gợi ý: tăng nhịp học lên khoảng (\d+) giờ\/tuần hoặc dời Chặng 5 sau buổi phỏng vấn\.$/i.exec(raw);
    if (infeasDeadline) {
      return `Remaining lessons need ~${infeasDeadline[1]} hrs (estimated); at ${infeasDeadline[2]} hrs/wk before ${infeasDeadline[3]}, you have ~${infeasDeadline[4]} hrs (~${infeasDeadline[5]} min short, estimated). Suggested: increase to ~${infeasDeadline[6]} hrs/wk or defer Stage 5 until after your interview.`;
    }
    const infeasWeeks = /^Phần còn lại cần khoảng ([\d.]+) giờ \(ước tính\), bạn có khoảng ([\d.]+) giờ \(thiếu khoảng (\d+) phút ước tính\)\. Gợi ý: tăng lên khoảng (\d+) giờ\/tuần hoặc kéo dài lên tối thiểu (\d+) tuần\.$/i.exec(raw);
    if (infeasWeeks) {
      return `Remaining lessons need ~${infeasWeeks[1]} hrs (estimated), while you have ~${infeasWeeks[2]} hrs (~${infeasWeeks[3]} min short, estimated). Suggested: increase to ~${infeasWeeks[4]} hrs/wk or extend to at least ${infeasWeeks[5]} weeks.`;
    }
    return localizePlanReason(raw);
  }

  function localizeSourceSummary(summaryText) {
    const raw = String(summaryText || "").trim();
    if (!raw || !isEn) return raw;
    if (raw === "Nguồn: Tài liệu công khai đã xác minh") return "Source: Verified public documentation";
    return raw
      .replace(/^Nguồn:\s*/i, "Source: ")
      .replace(/Chỉ lưu liên kết và metadata gốc/gi, "Link and original metadata only")
      .replace(/Chỉ lưu tên tài liệu và liên kết gốc/gi, "Title and original link only")
      .replace(/Tài liệu đọc miễn phí/gi, "Free public reading");
  }

  function renderPlan(rawPlan, { preserveRaw = false } = {}) {
    if (!preserveRaw) rawLastPlan = rawPlan;
    const sourcePlan = rawLastPlan || rawPlan;
    const baseLocalized = window.__I18N__?.localizeContent(sourcePlan) || sourcePlan;
    const plan = {
      ...baseLocalized,
      warnings: Array.isArray(baseLocalized.warnings)
        ? baseLocalized.warnings.map(localizePlanWarning)
        : baseLocalized.warnings,
      ordered_lessons: Array.isArray(baseLocalized.ordered_lessons)
        ? baseLocalized.ordered_lessons.map((item) => {
            const catLesson = lessons?.get(item.lesson_id);
            const localizedReasons = Array.isArray(item.reasons)
              ? item.reasons.map(localizePlanReason)
              : item.reasons;
            return {
              ...item,
              title: catLesson ? catLesson.title : item.title,
              phase: catLesson ? catLesson.phase : phaseLabel(item.phase),
              reasons: localizedReasons,
              why_this_lesson: localizePlanReason(item.why_this_lesson),
              source_summary: localizeSourceSummary(item.source_summary),
            };
          })
        : [],
    };
    lastPlan = plan;
    renderFeasibilityBanner(plan);
    updatePlanCardState(true);

    const host = $("plan-result");
    if (host) {
      host.replaceChildren();
      host.hidden = false;

      const facts = node("div", null, "v2-plan-metrics");
      for (const [value, label] of [
        [String(plan.ordered_lessons.length), isEn ? "lessons" : "bài học"],
        [
          isEn
            ? `~${Math.round(plan.total_estimated_minutes / 6) / 10}h`
            : `~${Math.round(plan.total_estimated_minutes / 6) / 10}g`,
          isEn ? "est. total" : "ước tính",
        ],
        [
          isEn ? `${plan.estimated_weeks}w` : `${plan.estimated_weeks} tuần`,
          isEn ? "pace" : "theo nhịp",
        ],
      ]) {
        const box = node("div", null, "v2-plan-metric");
        box.append(node("strong", value), node("span", label, "text-muted"));
        facts.append(box);
      }
      host.append(facts);
      for (const warning of plan.warnings || []) {
        host.append(node("p", warning, "form-hint"));
      }

      const detail = node("details", null, "ui-disclosure v2-plan-order-disclosure");
      const summary = node("summary");
      summary.append(
        node("span", isEn ? "View lesson order & weekly allocation" : "Xem thứ tự bài & phân bổ tuần")
      );
      const body = node("div", null, "ui-disclosure__body stack");
      const ordered = node("ol", null, "v2-plan-ordered-list");
      for (const item of plan.ordered_lessons) {
        const li = node("li");
        const btn = node("button", `${item.lesson_id} — ${item.title}`, "evidence-text-action");
        btn.type = "button";
        btn.addEventListener("click", () => openLesson(item.lesson_id));
        const stateLabel =
          item.status === "scheduled"
            ? isEn
              ? "Scheduled"
              : "Đã xếp đủ"
            : item.status === "deferred"
              ? isEn
                ? "Deferred (over budget)"
                : "Tạm hoãn (vượt quỹ giờ)"
              : isEn
                ? "Partial"
                : "Xếp một phần";
        li.append(
          btn,
          node(
            "span",
            isEn
              ? ` · ${item.allocated_minutes}/${item.estimated_minutes} min est. (${stateLabel})`
              : ` · ${item.allocated_minutes}/${item.estimated_minutes} phút ước tính (${stateLabel})`,
            "text-muted"
          )
        );
        if (item.why_this_lesson) {
          li.append(richNode(item.why_this_lesson, "form-hint"));
        }
        ordered.append(li);
      }
      body.append(ordered);
      detail.append(summary, body);
      host.append(detail);
    }

    if ($("plan-status")) {
      $("plan-status").textContent = plan.feasible
        ? isEn
          ? "Personalized weekly schedule fits within your confirmed estimated budget."
          : "Kế hoạch khớp quỹ thời gian ước tính bạn đã xác nhận."
        : isEn
          ? "Partial schedule created — current budget is below total estimated hours."
          : "Đã tạo kế hoạch một phần do quỹ giờ hiện tại nhỏ hơn tổng thời lượng ước tính.";
    }
    if ($("download-plan")) $("download-plan").hidden = false;

    if ($("budget-chip")) {
      if (!isEn && plan.feasibility?.goal_chip_label) {
        $("budget-chip").textContent = plan.feasibility.goal_chip_label;
      } else {
        const weeksNum = Math.max(1, Number(plan.estimated_weeks || $("learning-weeks")?.value || 12));
        const availHrs = plan.available_minutes ? Math.round((plan.available_minutes / 60) * 10) / 10 : null;
        if (availHrs != null && isEn) {
          $("budget-chip").textContent = `~${availHrs} hrs available (estimated)`;
        } else {
          const hoursNum = Math.max(1, Number($("learning-hours")?.value || 8));
          $("budget-chip").textContent = isEn
            ? `${hoursNum} hrs/wk · ${weeksNum} weeks (estimated)`
            : `${hoursNum} giờ/tuần · ${weeksNum} tuần (ước tính)`;
        }
      }
    }

    renderNodes();
    renderPhases();
    renderTodaySchedule();
    renderProgressCard();
  }

  function renderTodaySchedule() {
    const summaryEl = $("today-schedule-summary");
    const stageKicker = $("today-stage-kicker");
    const headingEl = $("today-checklist-heading");
    const doneCounter = $("today-done-counter");
    const startNextBtn = $("start-next-daily-btn");
    const startNextLabel = $("start-next-daily-label");
    const weeklyScheduleBtn = $("open-today-schedule");
    const tasksPanel = $("today-panel-tasks");
    const weekPanel = $("today-panel-week");
    if (!catalog || !lessons || !summaryEl) return;
    renderContext();

    const studySchedule = calendarSchedule();
    const dailyNonInterview = Array.isArray(lastPlan?.daily_tasks)
      ? lastPlan.daily_tasks.filter((t) => t.kind !== "practice_question")
      : [];
    const fallbackSlot = !dailyNonInterview.length && studySchedule.length
      ? studySchedule.find((t) => !t.completed) || studySchedule[0]
      : null;
    const explicitTasks = dailyNonInterview.length
      ? dailyNonInterview
      : fallbackSlot
        ? studySchedule.filter(
            (t) =>
              Number(t.week) === Number(fallbackSlot.week) &&
              Number(t.day || 1) === Number(fallbackSlot.day || 1)
          )
        : null;

    const phases = [...new Set(catalog.lessons.map((x) => x.phase))];
    const candidateLessons = lastPlan
      ? lastPlan.ordered_lessons.map((item) => ({ lesson: lessons.get(item.lesson_id), item })).filter((x) => x.lesson)
      : catalog.lessons.map((l) => ({ lesson: l, item: null }));
    const pending = candidateLessons.filter((x) => !completed.has(x.lesson.id));
    const nextLessonEntry = pending[0] || candidateLessons[0];
    const focusLesson = nextLessonEntry?.lesson || catalog.lessons[0];
    const focusStageIdx = focusLesson ? Math.max(1, phases.indexOf(focusLesson.phase) + 1) : 1;
    const allCompleted = pending.length === 0 && catalog.lessons.length > 0;

    let checklistRows = [];
    if (explicitTasks) {
      checklistRows = explicitTasks.map((t) => {
        const mins = Number(t.estimated_minutes) || 15;
        const tDone = Boolean(t.completed);
        const linkedLesson = t.lesson_id ? lessons.get(t.lesson_id) : null;
        const stageIdx = linkedLesson ? phases.indexOf(linkedLesson.phase) + 1 : 0;
        const contextLabel = tDone
          ? stageIdx
            ? isEn
              ? `Stage ${stageIdx} · Done`
              : `Chặng ${stageIdx} · Đã xong`
            : isEn
              ? "Done"
              : "Đã xong"
          : t.kind === "practice_question"
            ? isEn
              ? "Reviewed Question Bank"
              : "Kho câu hỏi đã duyệt"
            : stageIdx
              ? isEn
                ? `Stage ${stageIdx} · Priority`
                : `Chặng ${stageIdx} · Ưu tiên`
              : isEn
                ? "Priority task"
                : "Nhiệm vụ ưu tiên";
        return {
          title: studyTaskDisplayTitle(t) + (t.total_minutes > t.estimated_minutes ? (isEn ? " · part " : " · phần ") + t.segment : ""),
          context: contextLabel,
          minutes: mins,
          duration: isEn ? `~${mins} min (estimated)` : `~${mins} phút (ước tính)`,
          meta: isEn ? `${contextLabel}` : `${contextLabel}`,
          done: tDone,
          action: () => {
            if (t.kind === "practice_question" && t.completed) return openLesson(t.lesson_id);
            if (t.kind === "practice_question" || t.item_key?.startsWith("unit:") || t.item_key?.startsWith("practice:")) {
              return openStudyTask(t);
            }
            if (t.target_url) location.assign(t.target_url);
            else if (t.lesson_id && lessons.has(t.lesson_id)) openLesson(t.lesson_id);
            else if (
              t.action_url &&
              !String(t.action_url).startsWith("/exercises/") &&
              !String(t.action_url).endsWith("/practice")
            ) {
              location.assign(t.action_url);
            } else if (focusLesson) {
              openLesson(focusLesson.id);
            }
          },
        };
      });
    }
    const doneCount = checklistRows.filter((r) => r.done).length;
    const dailyTotalMins = checklistRows.length
      ? checklistRows.reduce((acc, r) => acc + (r.done ? 0 : (Number(r.minutes) || 15)), 0)
      : 0;
    const dailyScheduledMins = checklistRows.reduce((acc, r) => acc + (Number(r.minutes) || 15), 0);
    const displayDailyMins = dailyTotalMins > 0 ? dailyTotalMins : dailyScheduledMins;
    const nextTask = checklistRows.find((row) => !row.done);
    const deferred = pending[0]?.item?.status === "deferred";
    const hasNext = !deferred && (Boolean(nextTask) || (!allCompleted && Boolean(focusLesson)));
    const nextTitle = nextTask?.title || focusLesson?.title;
    const planned = Boolean(lastPlan);

    if (stageKicker) {
      stageKicker.hidden = !planned || !hasNext || Boolean(lastPlan?.plan_completed);
      stageKicker.textContent = isEn ? "Next task" : "Việc tiếp theo";
    }
    if (headingEl) {
      headingEl.textContent = !planned
        ? (isEn ? "Your study plan" : "Kế hoạch học của bạn")
        : lastPlan?.plan_completed
          ? (isEn ? "Study plan completed" : "Đã hoàn thành kế hoạch học")
        : hasNext
          ? nextTitle
          : deferred ? (isEn ? "Review your time budget" : "Điều chỉnh quỹ giờ cho phần còn lại")
          : (isEn ? "Study plan completed" : "Đã hoàn thành kế hoạch học");
    }
    if (doneCounter) {
      doneCounter.hidden = planned && !lastPlan?.plan_completed && (!hasNext || !checklistRows.length);
      doneCounter.textContent = !planned
        ? (isEn ? "Choose your weekly hours and duration." : "Chọn quỹ giờ mỗi tuần và thời gian học.")
        : lastPlan?.plan_completed
          ? (isEn ? `${lastPlan.completion_summary.completed_count}/${lastPlan.completion_summary.total_count} tasks completed · Available for review`
                  : `${lastPlan.completion_summary.completed_count}/${lastPlan.completion_summary.total_count} nhiệm vụ đã hoàn thành · Có thể xem lại`)
        : isEn
          ? `${doneCount}/${checklistRows.length} tasks done`
          : `${doneCount}/${checklistRows.length} việc đã xong`;
    }
    if (weeklyScheduleBtn) weeklyScheduleBtn.hidden = !planned;
    if (startNextLabel) {
      startNextLabel.textContent = !planned
        ? (isEn ? "Configure roadmap" : "Thiết lập lộ trình")
        : hasNext
          ? (isEn ? "Continue studying" : "Tiếp tục học")
          : (isEn ? "Edit study plan" : "Điều chỉnh lộ trình");
    }
    if (startNextBtn) {
      startNextBtn.onclick = () => {
        if (!planned || !hasNext) openSettings();
        else if (nextTask) nextTask.action();
        else if (focusLesson) openLesson(focusLesson.id);
      };
    }

    summaryEl.textContent = lastPlan?.plan_completed
      ? (isEn ? "Completed lessons remain available for review." : "Các bài đã hoàn thành vẫn được giữ để xem lại.")
      : planned && hasNext
      ? (isEn ? `Next task: ${nextTitle}` : `Việc tiếp theo: ${nextTitle}`)
      : "";

    if (planned && startNextBtn && startNextLabel) {
      startNextLabel.textContent = isEn ? "Today's learning path" : "Lộ trình hôm nay";
      startNextBtn.onclick = () => {
        renderTodaySchedule();
        switchTodayTab("tasks");
        calendarOpener = null;
        $("today-dialog-title").textContent = isEn ? "Today's learning path" : "Lộ trình hôm nay";
        todayDialog?.showModal();
        mountStudyCelebration();
      };
    }
    if (headingEl) window.InterviewMarkdown?.formatInline(headingEl, headingEl.textContent);
    if (tasksPanel) {
      tasksPanel.replaceChildren();
      if (!checklistRows.length && lastPlan?.plan_completed) tasksPanel.append(node("p", isEn ? "Study plan completed. Completed lessons remain available on the learning map." : "Đã hoàn thành kế hoạch. Các bài đã học vẫn được giữ trên bản đồ để xem lại.", "v2-today-empty"));
      for (const row of checklistRows) {
        const box = node("div", null, `v2-reader-resource v2-today-task-card${row.done ? " is-done" : ""}`);
        const left = node("div", null, "v2-today-task-card__main");
        const titleRow = node("div", null, "v2-today-task-card__title-row");
        const badge = node("span", row.done ? "✓" : "•", `v2-today-task-card__status${row.done ? " is-done" : ""}`);
        const title = inlineNode("strong", row.title, "v2-today-task-card__title");
        titleRow.append(badge, title);
        left.append(titleRow, node("span", row.meta, "v2-today-task-card__meta text-muted"));
        const actBtn = node("button", isEn ? "Open" : "Mở", "btn btn--secondary btn--sm v2-today-task-card__btn");
        actBtn.type = "button";
        actBtn.addEventListener("click", () => {
          todayDialog?.close();
          row.action();
        });
        box.append(left, actBtn);
        tasksPanel.append(box);
      }
    }

    if (todayDialog?.open) {
      $("today-dialog-title").removeAttribute("data-i18n-phrase");
      $("today-dialog-title").textContent = weekPanel && !weekPanel.hidden
        ? (isEn ? `Week ${selectedCalendarWeek} · Study tasks` : `Tuần ${selectedCalendarWeek} · Nội dung học`)
        : (isEn ? "Today's learning path" : "Lộ trình hôm nay");
    }
    renderWeekCalendar();
    if (weekPanel) renderWeeklySchedule(weekPanel);
    updateNextDayControls();
    if (lastPlan?.daily_completed) celebrateStudyDay();
    const subtitle = $("today-dialog-subtitle");
    if (subtitle && lastPlan?.daily_budget_minutes && weekPanel?.hidden) {
      subtitle.removeAttribute("data-i18n-phrase");
      subtitle.textContent = isEn ? `Study day ${(lastPlan.study_day_index || 0) + 1} · Completion is self-reported.` : `Ngày học ${(lastPlan.study_day_index || 0) + 1} · Tiến độ do bạn tự đánh dấu.`;
    }
  }

  let selectedCalendarWeek = 1;
  let calendarPage = 0;
  let calendarOpener = null;
  function calendarSchedule() {
    return (lastPlan?.weekly_tasks || lastPlan?.schedule || []).filter((t) => t.kind !== "practice_question");
  }
  function renderWeekCalendar() {
    const host = $("study-week-calendar");
    if (!host) return;
    host.replaceChildren();
    const rows = calendarSchedule();
    const configured = Number(lastPlan?.configured_weeks || journey.settings?.weeks || $("learning-weeks")?.value);
    const count = lastPlan ? Math.max(1, Math.min(52, configured || Math.max(1, ...rows.map(row => Number(row.week))))) : 0;
    const weeks = [...new Set(rows.map(r=>Number(r.week)))].sort((a,b)=>a-b);
    if (weeks.length && !rows.some(r=>Number(r.week)===selectedCalendarWeek)) selectedCalendarWeek = Number(rows[0]?.week || 1);
    const workSummary = $("calendar-work-summary");
    if (workSummary) {
      workSummary.hidden = !lastPlan;
      workSummary.textContent = lastPlan?.plan_completed
        ? (isEn ? "Study plan completed · Lessons remain available" : "Đã hoàn thành kế hoạch · Các bài vẫn được giữ để xem lại")
        : (isEn ? `${count}-week study plan` : `Kế hoạch ${count} tuần`);
      const lastWeek = Math.max(0, ...rows.map(r=>Number(r.week)));
      if (!lastPlan?.plan_completed && lastWeek > 0 && lastWeek < count) workSummary.textContent += isEn ? ` · Lessons scheduled through week ${lastWeek}.` : ` · Nội dung được xếp đến tuần ${lastWeek}.`;
      if (lastWeek > count) workSummary.textContent += isEn ? ` · Estimated work exceeds the target by ${lastWeek-count} weeks.` : ` · Khối lượng dự kiến vượt mục tiêu ${lastWeek-count} tuần.`;
      workSummary.classList.toggle("is-complete", Boolean(lastPlan?.plan_completed));

    }
    document.querySelector(".week-calendar-card")?.classList.toggle("has-calendar", weeks.length > 0);
    if (!weeks.length) {
      $("week-calendar-pager").hidden = true;
      return;
    }
    if (!weeks.includes(selectedCalendarWeek)) selectedCalendarWeek = weeks[0];
    calendarPage = Math.max(0, Math.min(calendarPage, Math.ceil(weeks.length / 12) - 1));
    const visible = weeks.slice(calendarPage * 12, calendarPage * 12 + 12);
    for (const week of visible) {
      const button = node("button", null, "study-week-button");
      button.type = "button";
      button.dataset.calendarWeek = String(week);
      button.setAttribute("aria-pressed", String(week === selectedCalendarWeek));
      button.setAttribute("aria-haspopup", "dialog");
      button.setAttribute("aria-controls", "today-schedule-dialog");
      const work = rows.filter(row => Number(row.week) === week);
      const status = !work.length ? "unassigned" : work.every(row => row.completed) ? "completed" : work.some(row => row.completed) ? "in_progress" : "not_started";
      button.dataset.studyStatus = status;
      const rangeText = status === "unassigned"
        ? (isEn ? "Unassigned" : "Chưa xếp")
        : status === "completed"
          ? `${weekDateRange(week)} ✓`
          : weekDateRange(week);
      button.append(
        node("span", isEn ? `Week ${week}` : `Tuần ${week}`, "study-week-row__name"),
        node("span", rangeText, "study-week-row__range")
      );
      if (status === "unassigned") button.disabled = true;
      button.setAttribute("aria-label", `${isEn ? "Week" : "Tuần"} ${week}, ${weekDateRange(week)}${status === "completed" ? (isEn ? ", completed" : ", đã hoàn thành") : ""}`);

      button.addEventListener("click", () => {
        selectedCalendarWeek = week;
        renderWeekCalendar();
        calendarOpener = host.querySelector(`[data-calendar-week="${week}"]`);
        renderWeeklySchedule($("today-panel-week"));
        switchTodayTab("week");

        todayDialog.showModal();
        mountStudyCelebration();
        $("close-today-dialog").focus();
      });
      host.append(button);
    }
    $("week-calendar-pager").hidden = weeks.length <= 12;
    $("calendar-range").textContent = `${visible[0]}–${visible[visible.length-1]} / ${weeks.length}`;
    $("calendar-prev").disabled = calendarPage === 0;
    $("calendar-next").disabled = (calendarPage + 1) * 12 >= weeks.length;
  }
  $("calendar-prev")?.addEventListener("click", () => { calendarPage--; renderWeekCalendar(); });
  $("calendar-next")?.addEventListener("click", () => { calendarPage++; renderWeekCalendar(); });
  todayDialog?.addEventListener("close", () => {
    if (calendarOpener) $("study-week-calendar")?.querySelector(`[data-calendar-week="${selectedCalendarWeek}"]`)?.focus({preventScroll:true});
    calendarOpener = null;
  });

  function configuredWeekCount() {
    return Math.max(1, Math.min(52, Number(lastPlan?.configured_weeks || journey.settings?.weeks || $("learning-weeks")?.value) || 1));
  }
  function weekDateRange(week) {
    const start = lastPlan?.schedule_start_date || journey.settings?.reference_date || new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Ho_Chi_Minh"}).format(new Date());
    const date = new Date(start + "T12:00:00Z");
    date.setUTCDate(date.getUTCDate() + (week - 1) * 7);
    const end = new Date(date);
    end.setUTCDate(end.getUTCDate() + 6);
    const format = new Intl.DateTimeFormat(isEn ? "en-GB" : "vi-VN", {day: "2-digit", month: "2-digit", timeZone: "UTC"});
    return `${format.format(date).replaceAll("-", "/")} – ${format.format(end).replaceAll("-", "/")}`;
  }
  function scheduledWeeks() {
    return [...new Set(calendarSchedule().map(r=>Number(r.week)))].sort((a,b)=>a-b);
  }
  function moveWeek(delta) {
    const weeks = scheduledWeeks();
    const index = Math.max(0, Math.min(weeks.length - 1, weeks.indexOf(selectedCalendarWeek) + delta));
    selectedCalendarWeek = weeks[index] || 1;
    calendarPage = Math.floor(index / 12);
    renderWeekCalendar();
    renderWeeklySchedule($("today-panel-week"));
  }
  $("week-view-prev")?.addEventListener("click", () => moveWeek(-1));
  $("week-view-next")?.addEventListener("click", () => moveWeek(1));

  function renderWeeklySchedule(weekPanel, selectedDay = null) {
    weekPanel.replaceChildren();
    const rows = calendarSchedule().filter(row => Number(row.week) === selectedCalendarWeek);
    if (!weekPanel.hidden || !todayDialog.open) {
      const weeks = scheduledWeeks();
      const totalWeeks = weeks.length ? weeks.at(-1) : configuredWeekCount();
      $("today-dialog-title").removeAttribute("data-i18n-phrase");
      $("today-dialog-title").textContent = isEn ? `Week ${selectedCalendarWeek}` : `Tuần ${selectedCalendarWeek}`;
      $("today-dialog-subtitle").removeAttribute("data-i18n-phrase");
      $("today-dialog-subtitle").textContent = isEn ? `${languageName} Backend · ${weekDateRange(selectedCalendarWeek)}` : `${languageName} Backend · ${weekDateRange(selectedCalendarWeek)}`;
      $("week-view-position").textContent = `${selectedCalendarWeek} / ${totalWeeks}`;
      $("week-view-prev").disabled = selectedCalendarWeek === weeks[0];
      $("week-view-next").disabled = selectedCalendarWeek === weeks.at(-1);
      const summary = $("week-view-summary");
      summary.replaceChildren();
      for (const label of [isEn ? `${new Set(rows.map(row => row.day)).size} sessions` : `${new Set(rows.map(row => row.day)).size} buổi`,
        isEn ? `${rows.length} tasks` : `${rows.length} việc`]) summary.append(node("span", label));
      if (rows.length && rows.every(row => row.completed)) summary.append(node("span", isEn ? "Completed" : "Đã hoàn thành", "is-complete"));
    }
    if (!rows.length) {
      weekPanel.append(node("p", lastPlan?.plan_completed
        ? (isEn ? "The assigned study plan is completed. This week has no assigned tasks; completed lessons remain available in earlier weeks." : "Đã hoàn thành các nhiệm vụ của kế hoạch. Tuần này không được giao nhiệm vụ; các bài đã học vẫn có thể xem lại ở những tuần trước.")
        : (isEn ? "No tasks assigned to this week." : "Tuần này không được xếp nhiệm vụ."), "v2-today-empty"));
      return;
    }
    const days = [...new Set(rows.map(row => Number(row.day || 1)))].sort((a,b) => a-b);
    const activeDay = days.includes(selectedDay) ? selectedDay : days[0];
    const activeSessionNum = Math.max(1, days.indexOf(activeDay) + 1);
    const navigation = node("nav", null, "study-session-nav");
    navigation.setAttribute("aria-label", isEn ? "Study sessions" : "Các buổi học");
    navigation.append(node("h3", isEn ? `${days.length} study sessions` : `${days.length} buổi học`));
    days.forEach((day, idx) => {
      const sessionNum = idx + 1;
      const tasks = rows.filter(row => Number(row.day || 1) === day);
      const button = node("button", null, "study-session-select");
      button.type = "button";
      button.dataset.sessionDay = day;
      button.classList.toggle("is-done", tasks.every(task => task.completed));
      button.setAttribute("aria-pressed", String(day === activeDay));
      button.setAttribute("aria-controls", "study-session-detail");
      button.append(node("strong", `${String(sessionNum).padStart(2,"0")} ${isEn ? "Session" : "Buổi học"} ${sessionNum}`),
        node("span", `${tasks.filter(task=>task.completed).length}/${tasks.length}`));
      button.addEventListener("click", () => {
        renderWeeklySchedule(weekPanel, day);
        weekPanel.querySelector(`[data-session-day="${day}"]`)?.focus({preventScroll: true});
      });
      navigation.append(button);
    });
    weekPanel.append(navigation);
    {
      const day = activeDay;
      const tasks = rows.filter(row => Number(row.day || 1) === day);
      const column = node("section", null, "study-session-column");
      column.id = "study-session-detail";
      column.setAttribute("role", "region");
      column.setAttribute("aria-labelledby", "study-session-detail-title");
      const header = node("header", null, "study-session-heading");
      const allSessionDone = tasks.every(task => task.completed);
      header.append(
        node("h3", isEn ? `Session ${activeSessionNum}` : `Buổi ${activeSessionNum}`),
        node(
          "span",
          allSessionDone ? (isEn ? "Completed" : "Đã hoàn thành") : (isEn ? `${tasks.length} tasks` : `${tasks.length} việc`),
          allSessionDone ? "is-complete" : ""
        )
      );
      header.querySelector("h3").id = "study-session-detail-title";
      column.append(header);
      const list = node("ul", null, "study-session-tasks");
      for (const task of tasks) {
        const lesson = lessons.get(task.lesson_id);
        const box = node("li", null, `v2-today-week-card study-session-task${task.completed ? " is-done" : ""}`);
        const title = task.kind === "practice_question"
          ? studyTaskDisplayTitle(task)
          : (task.title || lesson?.title || task.lesson_id);
        const label = inlineNode("strong", title, "v2-today-week-card__title");
        const meta = node("span", task.completed ? (isEn ? "Completed" : "Đã hoàn thành") : (isEn ? "Not completed" : "Chưa hoàn thành"), "study-task-state");
        const action = node(task.kind === "practice_question" ? "button" : "a", task.completed ? (isEn ? "Review" : "Xem lại") : (isEn ? "Open" : "Mở"), "btn btn--secondary btn--sm study-session-open");
        action.setAttribute("aria-label", `${action.textContent}: ${label.textContent}`);
        if (action.tagName === "A") action.href = `/learning-path?language=${roadmapLanguage}#lesson-${encodeURIComponent(task.lesson_id)}`;
        else action.type = "button";
        action.addEventListener("click", event => {
          if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          todayDialog.close();
          openStudyTask(task);
        });
        const kind = node("span", task.kind === "reading" ? (isEn ? "Read" : "Bài đọc") : task.kind === "practice_question" ? (isEn ? "Interview" : "Phỏng vấn") : (isEn ? "Practice" : "Bài luyện"), "study-task-kind");
        if (task.total_minutes > task.estimated_minutes) kind.append(node("span", (isEn ? " · Part " : " · Phần ") + task.segment));
        label.title = label.textContent;
        const footer = node("div", null, "study-task-footer");
        footer.append(meta, action);
        box.append(kind, label, footer);
        list.append(box);
      }
      column.append(list);
      weekPanel.append(column);
    }
  }

  function switchTodayTab(tabName) {
    todayDialog?.classList.toggle("is-week-view", tabName === "week");
    $("week-view-toolbar").hidden = tabName !== "week";
    $("week-view-method").hidden = tabName !== "week";
    updateNextDayControls();
    document.querySelectorAll("[data-today-tab]").forEach((btn) => {
      const active = btn.dataset.todayTab === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    if ($("today-panel-tasks")) $("today-panel-tasks").hidden = tabName !== "tasks";
    if ($("today-panel-week")) $("today-panel-week").hidden = tabName !== "week";
  }

  $("open-today-schedule")?.addEventListener("click", () => {
    renderTodaySchedule();
    switchTodayTab("week");
    todayDialog?.showModal();
        mountStudyCelebration();
  });
  $("close-today-dialog")?.addEventListener("click", () => todayDialog?.close());
  $("today-close-btn")?.addEventListener("click", () => todayDialog?.close());
  $("today-open-settings")?.addEventListener("click", () => {
    todayDialog?.close();
    openSettings();
  });
  document.querySelectorAll("[data-today-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTodayTab(btn.dataset.todayTab));
  });

  function formState() {
    return {
      track: $("learning-track").value,
      mode: $("learning-mode").value,
      hours: $("learning-hours").value,
      days: $("learning-days").value,
      weeks: $("learning-weeks").value,
      profile: $("learning-profile").checked,
      targets: [...($("target-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value),
    };
  }

  function restoreForm(state) {
    if (!state) return;
    for (const field of ["track", "mode", "hours", "weeks", "days"]) {
      if ($("learning-" + field) && state[field] !== undefined) $("learning-" + field).value = state[field];
    }
    if ($("learning-profile") && state.profile !== undefined) $("learning-profile").checked = state.profile;
    for (const input of $("target-lessons")?.querySelectorAll("input") || []) {
      input.checked = state.targets?.includes(input.value) || false;
    }
    syncSettingsUI();
  }

  function openSettings() {
    resetPreview();
    snapshot = formState();
    renderChecks();
    restoreForm(snapshot);
    syncSettingsUI();
    settings?.showModal();
    if ($("settings-error")) $("settings-error").hidden = true;
  }

  function cancelPlan() {
    planGeneration++;
    $("create-plan").disabled = false;
    $("create-plan").removeAttribute("aria-busy");
    planActivity?.stop();
    window.InterviewActivity?.buttonBusy($("create-plan"), false);
  }
  function cancelSettings() {
    cancelPlan();
    restoreForm(snapshot);
    settings?.close();
  }

  $("open-learning-settings")?.addEventListener("click", openSettings);
  $("s9-adjust-schedule-btn")?.addEventListener("click", openSettings);
  $("baseline-plan-btn")?.addEventListener("click", openSettings);
  $("close-learning-settings")?.addEventListener("click", cancelSettings);
  $("cancel-learning-settings")?.addEventListener("click", cancelSettings);
  settings?.addEventListener("cancel", () => {
    cancelPlan();
    restoreForm(snapshot);
  });

  function closeReader() {
    history.replaceState(null, "", location.pathname + location.search);
    reader?.close();
  }
  $("close-lesson")?.addEventListener("click", closeReader);
  reader?.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeReader();
  });
  reader?.addEventListener("close", () => {
    history.replaceState(null, "", location.pathname + location.search);
    const trigger = $(`lesson-${selectedLesson}`)?.querySelector(".lesson-trigger");
    if (trigger && !trigger.closest("[hidden]")) trigger.focus();
  });

  $("next-lesson")?.addEventListener("click", () => {
    const index = catalog.lessons.findIndex((x) => x.id === selectedLesson);
    if (index >= 0 && index < catalog.lessons.length - 1) openLesson(catalog.lessons[index + 1].id);
  });
  $("lesson-complete")?.addEventListener("change", () => {
    const next = $("lesson-complete").checked;
    setLessonCompleted(selectedLesson, next);
    refreshCompletion();
    if (next) celebrateCompletion(selectedLesson, $("lesson-complete"));
  });
  $("learning-weeks-range")?.addEventListener("input", () => {
    $("learning-weeks").value = $("learning-weeks-range").value;
    if ($("learning-confirm")) $("learning-confirm").checked = false;
    syncSettingsUI();
  });
  $("learning-days")?.addEventListener("change", () => { resetPreview(); syncSettingsUI(); });
  $("learning-hours-range")?.addEventListener("input", () => {
    $("learning-hours").value = $("learning-hours-range").value;
    if ($("learning-confirm")) $("learning-confirm").checked = false;
    syncSettingsUI();
  });
  $("learning-form")?.addEventListener("change", (event) => {
    if (event.target.id !== "learning-confirm") resetPreview();
    syncSettingsUI();
  });
  $("learning-form")?.addEventListener("input", () => syncSettingsUI());

  document.querySelectorAll("[data-track-chip]").forEach((button) =>
    button.addEventListener("click", () => {
      $("learning-track").value = button.dataset.trackChip;
      $("learning-confirm").checked = false;
      syncSettingsUI();
    })
  );
  document.querySelectorAll("[data-mode-tab]").forEach((button) =>
    button.addEventListener("click", () => {
      $("learning-mode").value = button.dataset.modeTab;
      $("learning-confirm").checked = false;
      syncSettingsUI();
    })
  );
  document.querySelectorAll("[data-weeks]").forEach((button) =>
    button.addEventListener("click", () => {
      $("learning-weeks").value = button.dataset.weeks;
      $("learning-confirm").checked = false;
      syncSettingsUI();
    })
  );
  document.querySelectorAll("[data-hours]").forEach((button) =>
    button.addEventListener("click", () => {
      $("learning-hours").value = button.dataset.hours;
      $("learning-confirm").checked = false;
      syncSettingsUI();
    })
  );
  document.querySelectorAll("[data-days]").forEach((button) =>
    button.addEventListener("click", () => {
      $("learning-days").value = button.dataset.days;
      $("learning-confirm").checked = false;
      syncSettingsUI();
    })
  );

  $("learning-form").addEventListener("input", event => {
    if (event.target.id !== "learning-confirm") resetPreview();
  });
  $("learning-form").addEventListener("click", event => {
    if (event.target.closest("[data-track-chip],[data-mode-tab],[data-weeks],[data-hours],[data-days]")) resetPreview();
  });
  $("learning-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if ($("create-plan").disabled || !$("learning-form").reportValidity()) return;
    const generation = ++planGeneration;
    planActivity?.start({
      kind: "loading",
      title: isEn ? "Generating study plan" : localeText("Đang sắp xếp kế hoạch học"),
      description: isEn
        ? "Preserving prerequisite order and allocating lessons within your estimated time budget."
        : "Giữ thứ tự tiên quyết và phân bổ bài học theo quỹ thời gian ước tính.",
    });
    const request = {
      track: $("learning-track").value,
      mode: $("learning-mode").value,
      daily_study_minutes: Math.round(Number($("learning-hours").value) * 60),
      study_days_per_week: Number($("learning-days").value),
      weeks: Number($("learning-weeks").value),
      completed_lesson_ids: [...($("completed-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value),
      target_lesson_ids: $("learning-mode").value === "full_track" ? [] : [...($("target-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value),
      use_profile: $("learning-profile").checked,
      ...(jdAnalysisId ? { jd_analysis_id: jdAnalysisId } : {}),
    };
    $("create-plan").disabled = true;
    $("create-plan").setAttribute("aria-busy", "true");
    $("settings-error").hidden = true;
    try {
      const signature = JSON.stringify(request);
      const apply = preview?.signature === signature && $("learning-confirm").checked;
      const plan = await api.createLearningPlan({...request, confirm_goal: apply}, roadmapLanguage,
        apply ? {preview_key: preview.key} : {preview: true});
      if (generation !== planGeneration) return;
      if (!apply) {
        if (!plan.preview_key) throw new Error(message("error"));
        preview = {signature, key:plan.preview_key};
        showPreview(plan);
        return;
      }
      settings.close();
      await load(false);
    } catch (error) {
      if (generation !== planGeneration) return;
      resetPreview();
      $("settings-error").textContent =
        error.message ||
        (isEn
          ? "Could not create plan. Your selections are preserved — please try again."
          : "Chưa tạo được kế hoạch. Hãy kiểm tra lại lựa chọn và thử lại.");
      $("settings-error").hidden = false;
    } finally {
      if (generation === planGeneration) {
        planActivity?.stop();
        $("create-plan").disabled = false;
        $("create-plan").removeAttribute("aria-busy");
      }
    }
  });

  $("lesson-search")?.addEventListener("input", () => {
    if (catalog) filterLessons();
  });
  $("lesson-search-scope")?.addEventListener("change", () => {
    if (catalog) filterLessons();
  });
  $("clear-lesson-search")?.addEventListener("click", () => {
    if ($("lesson-search")) {
      $("lesson-search").value = "";
      $("lesson-search").focus();
    }
    if (catalog) filterLessons();
  });
  $("download-plan")?.addEventListener("click", () => {
    if (!lastPlan) return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(lastPlan, null, 2)], { type: "application/json;charset=utf-8" })
    );
    const a = node("a");
    a.href = url;
    a.download = `${roadmapLanguage}-backend-learning-plan.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  function updateCatalogSummaryLabels() {
    if (!catalog) return;
    const phaseCount = new Set(catalog.lessons.map((lesson) => lesson.phase)).size;
    const lessonCount = catalog.lessons.length;
    if ($("roadmap-subtitle")) {
      $("roadmap-subtitle").textContent = isEn
        ? `${phaseCount} stages · ${lessonCount} lessons · ordered by prerequisites`
        : `${phaseCount} chặng · ${lessonCount} bài · sắp theo bài tiên quyết`;
    }
    if ($("roadmap-description")) {
      $("roadmap-description").textContent = isEn
        ? `${phaseCount} progressive stages from fundamentals to production operations, ordered by prerequisites and your weekly time budget (durations are estimates).`
        : `${phaseCount} chặng học từ nền tảng đến vận hành, sắp xếp theo quan hệ tiên quyết và quỹ giờ hàng tuần của bạn (thời lượng là ước tính).`;
    }
    if ($("phase-count-label")) {
      $("phase-count-label").textContent = isEn
        ? `${phaseCount} connected stages · Select a stage to inspect lessons.`
        : `${phaseCount} chặng liên thông · Chọn từng chặng để xem danh sách bài học.`;
    }
    if (!lastPlan && $("plan-status")) {
      $("plan-status").textContent = isEn
        ? `Set your target and weekly hours to schedule ${lessonCount} lessons by week.`
        : `Đặt mục tiêu và quỹ giờ để chia ${lessonCount} bài theo tuần.`;
    }
    if ($("catalog-count")) {
      $("catalog-count").textContent = isEn
        ? `${lessonCount} lessons · ${catalog.lessons.reduce((n, l) => n + l.units.length, 0)} readings · ${catalog.lessons.reduce((n, l) => n + l.practices.length, 0)} practices`
        : `${lessonCount} bài học · ${catalog.lessons.reduce((n, l) => n + l.units.length, 0)} bài đọc · ${catalog.lessons.reduce((n, l) => n + l.practices.length, 0)} thực hành`;
    }
  }

  async function load(initialVisit = true) {
    catalogActivity?.start({
      kind: "loading",
      title: isEn ? "Opening learning workspace" : "Đang mở lộ trình học tập",
      description: isEn
        ? "Preparing stages, official readings, and verified practice exercises."
        : "Chuẩn bị các chặng học, bài đọc chính thức và bài thực hành có nguồn.",
    });
    $("learning-loading").hidden = false;
    $("learning-reload").hidden = true;
    $("learning-error").hidden = true;
    try {
      const [loadedCatalog, profile, activeServerPlan] = await Promise.all([
        api.getLearningCatalog(roadmapLanguage),
        typeof api.getProfile === "function" ? api.getProfile().catch(() => null) : Promise.resolve(null),
        typeof api.getActiveLearningPath === "function"
          ? api.getActiveLearningPath(roadmapLanguage)
          : Promise.resolve(null),
      ]);
      journey = activeServerPlan || {};
      jdAnalysisId = params.get("jd_analysis_id")?.trim() || journey.jd_analysis_id || "";
      rawLastPlan = lastPlan = null;
      rawCatalog = loadedCatalog;
      catalog = window.__I18N__?.localizeContent(loadedCatalog) || loadedCatalog;
      lessons = new Map(catalog.lessons.map((x) => [x.id, x]));
      lessonOrdinalById = new Map(catalog.lessons.map((x, idx) => [x.id, idx + 1]));
      resources = new Map(catalog.resources.map((x) => [x.id, x]));
      courses = new Map(catalog.courses.map((x) => [x.id, x]));

      updateCatalogSummaryLabels();
      renderProfileBanner(profile);

      const hasAuthoritativeServerState = Boolean(
        activeServerPlan &&
        typeof activeServerPlan.catalog_version === "string" &&
        activeServerPlan.catalog_version === catalog.version
      );
      const unwrappedServerPlan =
        activeServerPlan?.active_plan || (Array.isArray(activeServerPlan?.ordered_lessons) ? activeServerPlan : null);

      if (hasAuthoritativeServerState) {
        completed = new Set();
        itemChecks = new Set();
      } else {
        const legacyLessons =
          roadmapLanguage === "java" ? readStorage(`interviewus.java-lessons.${catalog.version}`, []) : [];
        const saved = readStorage(key(), legacyLessons);
        completed = new Set(Array.isArray(saved) ? saved.filter((id) => lessons.has(id)) : []);
        const legacyChecks =
          roadmapLanguage === "java" ? readStorage(`interviewus.java-item-checks.${catalog.version}`, []) : [];
        const savedChecks = readStorage(itemChecksKey(), legacyChecks);
        itemChecks = new Set(Array.isArray(savedChecks) ? savedChecks.filter((x) => typeof x === "string") : []);
      }

      if (Array.isArray(activeServerPlan?.completed_lesson_ids)) {
        for (const cid of activeServerPlan.completed_lesson_ids) {
          if (lessons.has(cid)) completed.add(cid);
        }
      }
      if (Array.isArray(unwrappedServerPlan?.completed_lesson_ids)) {
        for (const cid of unwrappedServerPlan.completed_lesson_ids) {
          if (lessons.has(cid)) completed.add(cid);
        }
      }
      if (activeServerPlan && Array.isArray(activeServerPlan.completed_item_keys)) {
        for (const rawKey of activeServerPlan.completed_item_keys) {
          if (typeof rawKey !== "string") continue;
          if (rawKey.startsWith("lesson:")) {
            const lid = rawKey.slice("lesson:".length);
            if (lessons.has(lid)) completed.add(lid);
          } else if (lessons.has(rawKey)) {
            completed.add(rawKey);
          } else {
            itemChecks.add(rawKey);
          }
        }
      }
      for (const id of completed) {
        for (const checkId of lessonCheckIds(lessons.get(id))) itemChecks.add(checkId);
      }
      // Hydrate modal checkIds from server-persisted unit:* and practice:* keys across browsers/sessions.
      for (const lesson of catalog.lessons) {
        dedupLessonUnitsReadings(lesson).forEach(({ unit, unitIndex, readingIds }) => {
          if (itemChecks.has(`unit:${unit.id}`) || itemChecks.has(unit.id)) {
            for (const rid of readingIds) {
              itemChecks.add(`${lesson.id}:u:${unit.id || unitIndex}:${resources.get(rid)?.id || rid}`);
            }
          }
        });
        (lesson.practices || []).forEach((practice, pIdx) => {
          if (itemChecks.has(`practice:${practice.id}`) || itemChecks.has(practice.id)) {
            itemChecks.add(`${lesson.id}:p:${pIdx}`);
          }
        });
      }
      if (hasAuthoritativeServerState) {
        writeStorage(key(), [...completed]);
        writeStorage(itemChecksKey(), [...itemChecks]);
      }

      const firstPendingLesson = catalog.lessons.find((l) => !completed.has(l.id));
      if (initialVisit || !activePhase) activePhase = firstPendingLesson ? firstPendingLesson.phase : catalog.lessons[0].phase;
      renderChecks();

      const legacyPlan =
        roadmapLanguage === "java" ? readStorage(`interviewus.java-plan.${catalog.version}`, null) : null;
      const stored = readStorage(planKey(), legacyPlan);
      const candidatePlan =
        unwrappedServerPlan && Array.isArray(unwrappedServerPlan.ordered_lessons)
          ? unwrappedServerPlan
          : hasAuthoritativeServerState
            ? null
            : stored?.plan;

      if (
        candidatePlan &&
        Array.isArray(candidatePlan.ordered_lessons) &&
        candidatePlan.ordered_lessons.every((x) => lessons.has(x.lesson_id))
      ) {
        const req = journey.settings;
        if (req) restoreForm({track:req.track, mode:req.mode, hours:req.daily_study_minutes ? req.daily_study_minutes/60 : Math.max(0.5,Math.round(req.hours_per_week/(journey.goal?.weekly_days || 3)*2)/2),
          days:req.study_days_per_week || journey.goal?.weekly_days || 3, weeks:req.weeks, profile:req.use_profile, targets:req.target_lesson_ids});
        else if (!hasAuthoritativeServerState && stored?.form) restoreForm(stored.form);
        renderPlan(candidatePlan);
      } else {
        if (journey.goal) $("learning-mode").value = "confirmed_gaps";
        if (journey.goal?.weekly_days && $("learning-days")) $("learning-days").value = String(journey.goal.weekly_days);
        updatePlanCardState(false);
        renderPhases();
        renderNodes();
        renderTodaySchedule();
        renderProgressCard();
        syncSettingsUI();
      }

      renderSourcesCard();
      if ($("lesson-search")) $("lesson-search").setAttribute("aria-label", $("lesson-search").placeholder);
      $("learning-content").hidden = false;

      if (!initialVisit) return;
      if (params.get("configure") === "1" || params.has("focus")) {
        const nextUrl = new URL(location.href);
        nextUrl.searchParams.delete("configure");
        nextUrl.searchParams.delete("focus");
        nextUrl.searchParams.delete("results");
        history.replaceState(null, "", nextUrl);
      }
      if (params.get("configure") === "1") {
        if (params.has("results")) $("learning-mode").value = "confirmed_gaps";
        openSettings();
        try {
          const draft = JSON.parse(sessionStorage.getItem(draftKey()));
          sessionStorage.removeItem(draftKey());
          if (draft) {
            restoreForm(draft);
            for (const input of $("completed-lessons").querySelectorAll("input")) input.checked = draft.checked.includes(input.value);
            syncSettingsUI();
          }
        } catch (_) {}
        return;
      }
      const initial = location.hash.match(/^#lesson-((?:JB|PY)\d\d)$/);
      if (initial && lessons.has(initial[1])) {
        activePhase = lessons.get(initial[1]).phase;
        renderPhases();
        filterLessons();
        renderProgressCard();
        const task = lastPlan?.daily_tasks.find(t => !t.completed);
        if (params.get("focus") === "next" && task?.lesson_id === initial[1] && task.kind !== "practice_question") openStudyTask(task);
        else openLesson(initial[1]);
      }
    } catch (error) {
      $("learning-error").textContent =
        error.message ||
        (isEn ? "Could not load learning materials. Please try again." : "Chưa tải được học liệu. Hãy thử lại.");
      $("learning-error").hidden = false;
      $("learning-reload").hidden = false;
    } finally {
      catalogActivity?.stop();
      $("learning-loading").hidden = true;
    }
  }

  document.documentElement.dataset.learningLanguage = roadmapLanguage;
  function renderLanguageLabels() {
    syncBilingualNodes();
    if ($("roadmap-language-caption")) {
      $("roadmap-language-caption").textContent = isEn
        ? `${languageName} Backend · Stage-by-stage`
        : `${languageName} Backend · Học theo chặng`;
    }
    if ($("roadmap-main-title")) {
      $("roadmap-main-title").textContent = isEn ? "Learning Path" : "Lộ trình học";
    }
    if ($("phase-language-label")) {
      $("phase-language-label").textContent = isEn
        ? `${languageName} Backend Roadmap`
        : `Lộ trình ${languageName} Backend`;
    }
    if ($("phase-list")) {
      $("phase-list").setAttribute(
        "aria-label",
        isEn ? `${languageName} Backend stages` : `Các chặng ${languageName} Backend`
      );
    }
    if ($("roadmap-role-label")) $("roadmap-role-label").textContent = `${languageName} Backend Developer`;
    if ($("roadmap-card-role")) $("roadmap-card-role").textContent = `${languageName} Backend Developer`;
    if ($("roadmap-language-logo")) $("roadmap-language-logo").src = `/static/img/${roadmapLanguage}-mark.svg`;
    if ($("foundation-track-label")) {
      $("foundation-track-label").textContent = isEn
        ? `${languageName} & SQL Fundamentals`
        : `Nền tảng ${languageName} & SQL`;
    }
    if ($("backend-track-label")) $("backend-track-label").textContent = `${languageName} Backend Intern / Fresher`;
    if ($("learning-track")?.querySelector('[value="foundation"]')) {
      $("learning-track").querySelector('[value="foundation"]').textContent = isEn
        ? `${languageName}, web & SQL fundamentals`
        : `Nền tảng ${languageName}, web và SQL`;
    }
    if ($("learning-track")?.querySelector('[value="backend"]')) {
      $("learning-track").querySelector('[value="backend"]').textContent = `${languageName} Backend Intern / Fresher`;
    }
    if ($("lesson-search")) {
      const ph = isEn
        ? roadmapLanguage === "python"
          ? "Search lessons: FastAPI, asyncio…"
          : "Search lessons: Spring, SQL, JVM…"
        : roadmapLanguage === "python"
          ? "Tìm bài: FastAPI, asyncio…"
          : "Tìm bài: Spring, SQL, JVM…";
      $("lesson-search").placeholder = ph;
      $("lesson-search").setAttribute("aria-label", ph);
    }
  }
  renderLanguageLabels();
  try {
    localStorage.setItem("interviewus.learning-tech", roadmapLanguage);
  } catch (_) {}

  document.querySelectorAll("button[data-roadmap-language]").forEach((button) => {
    const active = button.dataset.roadmapLanguage === roadmapLanguage;
    button.setAttribute("aria-pressed", String(active));
    button.classList.toggle("is-active", active);
    button.addEventListener("click", () => {
      if (button.dataset.roadmapLanguage === roadmapLanguage) return;
      const target = new URL(location.href);
      target.searchParams.set("language", button.dataset.roadmapLanguage);
      target.hash = "";
      location.assign(target.href);
    });
  });

  document.addEventListener("ui:locale-changed", () => {
    isEn = document.documentElement.lang === "en";
    refreshAccess();
    renderLanguageLabels();
    if (catalog) {
      const previousPhases = [...new Set(catalog.lessons.map((lesson) => lesson.phase))];
      const phaseIndex = previousPhases.indexOf(activePhase);
      if (settings.open) resetPreview();
      const savedForm = formState();
      const checkedCompleted = new Set(
        [...($("completed-lessons")?.querySelectorAll("input:checked") || [])].map((input) => input.value)
      );
      catalog = window.__I18N__?.localizeContent(rawCatalog) || rawCatalog;
      lessons = new Map(catalog.lessons.map((item) => [item.id, item]));
      lessonOrdinalById = new Map(catalog.lessons.map((item, idx) => [item.id, idx + 1]));
      resources = new Map(catalog.resources.map((item) => [item.id, item]));
      courses = new Map(catalog.courses.map((item) => [item.id, item]));
      activePhase = [...new Set(catalog.lessons.map((lesson) => lesson.phase))][Math.max(0, phaseIndex)];

      updateCatalogSummaryLabels();
      renderProfileBanner(lastProfile);
      renderChecks();
      restoreForm(savedForm);
      for (const input of $("completed-lessons")?.querySelectorAll("input") || []) {
        input.checked = checkedCompleted.has(input.value);
      }
      renderPhases();
      renderNodes();
      renderTodaySchedule();
      renderProgressCard();
      renderSourcesCard();
      syncSettingsUI();
      if (reader?.open && selectedLesson) {
        const scroll = reader.scrollTop;
        openLesson(selectedLesson);
        reader.scrollTop = scroll;
      }
      if (rawLastPlan || lastPlan) renderPlan(rawLastPlan || lastPlan, { preserveRaw: true });
      else updatePlanCardState(false);
    }
  });

  window.__I18N__?.registerGuard(() => !$("create-plan")?.hasAttribute("aria-busy"));
  enhanceSettingsSelects();
  let refreshing = false;
  let refreshPending = false;
  for (const dialog of [reader, settings, todayDialog]) {
    dialog?.addEventListener("close", () => {
      if (refreshPending) refreshStudy();
    });
  }
  async function refreshStudy() {
    if (!catalog || refreshing || document.hidden) return;
    if (settings.open || reader.open || todayDialog?.open) {
      refreshPending = true;
      return;
    }
    refreshPending = false;
    refreshing = true;
    try {
      await saving;
      await load(false);
      filterLessons();
    } finally { refreshing = false; }
  }
  function scheduleDayChange() {
    const day = 86400000;
    const vietnamTime = Date.now() + 7 * 3600000;
    setTimeout(() => {
      refreshStudy();
      scheduleDayChange();
    }, day - vietnamTime % day + 1000);
  }
  scheduleDayChange();
  window.addEventListener("pageshow", event => { if (event.persisted) refreshStudy(); });
  document.addEventListener("visibilitychange", refreshStudy);
  $("learning-reload")?.addEventListener("click", () => load(false));
  load();
})();
