/* Learning path · evidence, preview, applied lessons and optional catalog */
(() => {
  "use strict";
  const localeText = (text) => window.__I18N__?.tr?.(text) ?? text;
  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const $ = (id) => document.getElementById(id);
  const settings = $("learning-settings");
  const reader = $("lesson-dialog");
  const todayDialog = $("today-schedule-dialog");

  const params = new URLSearchParams(location.search);
  const requested = params.get("language");
  const explicit = ["java", "python"].includes(requested) ? requested
    : /^#lesson-JB\d\d$/.test(location.hash) ? "java"
    : /^#lesson-PY\d\d$/.test(location.hash) ? "python" : null;
  let roadmapLanguage, languageName, basis;
  let jdAnalysisId = "";
  let editing = false;
  let dirty = false;
  const draftKey = () => ["studyDraft", journey.scope, roadmapLanguage, catalog.version].join(".");
  let journey = {};
  let preview = null;
  let applying = false;
  let starting = false;
  const message = (key) => window.__I18N__.t("study." + key);

  function showStudyError(error) {
    $("learning-error").textContent = error?.status === 404 && params.has("jd_analysis_id")
      ? (isEn ? "This job description is unavailable. Choose another analysis."
        : "Không mở được JD này. Hãy chọn bản phân tích khác.")
      : error?.message || message("error");
    $("learning-error").hidden = false;
    $("learning-reload").hidden = false;
    $("learning-recovery").hidden = false;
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
        const status = progress.remaining_days === 0 ? window.__I18N__.t("goal.week_complete")
          : progress.practiced_today ? window.__I18N__.t("goal.progress_today")
          : progress.current_streak ? (isEn ? "Submit one answer to keep your streak" : "Nộp 1 câu để nối chuỗi")
          : (isEn ? "Submit one answer to count today" : "Nộp 1 câu để tính ngày luyện");
        const daysDone = progress.active_days > goal.weekly_days
          ? window.__I18N__.t("study.extra", {n:progress.active_days})
          : progress.active_days + "/" + goal.weekly_days + (isEn ? " days" : " ngày");
        addLink(host, week + " · " + daysDone, "/dashboard#dash-streak-heading");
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
    const question = lastPlan?.daily_tasks?.find(t => t.kind === "practice_question" && !t.completed);
    const quick = $("study-quick");
    quick.hidden = !question || !!progress?.practiced_today || !!journey.resume_session_id ||
      lastPlan?.daily_tasks?.find(t=>!t.completed) === question;
    quick.onclick = () => startPractice(question);
    const browse = document.querySelector(".v2-today-browse-link");
    if (browse) {
      const general = lastPlan && !question && !progress?.practiced_today && !journey.resume_session_id;
      browse.hidden = !quick.hidden;
      browse.href = general ? "/question-bank" : "#study-directory";
      browse.onclick = general ? null : () => { $("study-directory").open = true; };
      browse.textContent = general ? message("general") : isEn ? browse.dataset.bilingualEn : browse.dataset.bilingualVi;
    }
  }

  function resetPreview() {
    preview = null;
    $("cancel-learning-settings").hidden = !lastPlan;
    $("create-plan").hidden = false;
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
    const firstTask = data.daily_tasks?.[0];
    const pace = data.pace;
    box.replaceChildren(node("strong", isEn ? "Plan preview" : "Kế hoạch dự kiến"));
    const add = line => box.append(node("p", line));
    if (pace) add(isEn ? "About " + pace.minutes_per_day + " min per study day" :
      "Khoảng " + pace.minutes_per_day + " phút/buổi nếu chia đều theo ngày luyện.");
    if (pace?.short_minutes) add(isEn ? "Practice alone exceeds your weekly budget by about " + pace.short_minutes + " min."
      : "Riêng phần luyện câu hỏi đã vượt quỹ tuần khoảng " + pace.short_minutes + " phút.");
    if (!data.ordered_lessons.length) {
      add(isEn ? "No matching lessons left. Choose specific lessons or practice to gather evidence."
        : "Chưa có bài phù hợp còn lại. Bạn có thể tự chọn bài hoặc luyện thêm để có căn cứ.");
      $("create-plan").hidden = true;
    } else {
      if (firstTask) add((isEn ? "First task · " : "Việc đầu tiên · ") + localeText(firstTask.title));
      renderItinerary(box, data, false);
    }
    if (data.replaces_plan) add(isEn ? "Applying replaces your current " + languageName + " plan."
      : "Khi áp dụng, lịch này sẽ thay kế hoạch " + languageName + " hiện tại.");
    $("settings-preview").hidden = true;
    $("cancel-learning-settings").hidden = false;
    $("study-consent").hidden = !data.ordered_lessons.length;
    $("learning-confirm").required = !!data.ordered_lessons.length;
    $("create-plan").dataset.i18n = "study.apply";
    $("create-plan").textContent = message("apply");
    box.hidden = false;
    box.focus({preventScroll:true});
    box.scrollIntoView({block:"start"});
  }

  const catalogActivity = window.InterviewActivity?.mount("learning-activity", $("learning-loading"));
  const planActivity = window.InterviewActivity?.mount("plan-activity");

  let planGeneration = 0;
  let rawCatalog, catalog, lessons, resources, courses;
  let lessonOrdinalById = new Map();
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

  function sourceLink(resource) {
    const a = node("a", resource.title);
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
    const mode = $("learning-mode").value;
    const hours = Math.max(1, Math.min(40, Number($("learning-hours")?.value || 8)));
    const weeks = Math.max(1, Math.min(52, Number($("learning-weeks")?.value || 12)));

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

    if ($("settings-weeks-summary")) $("settings-weeks-summary").textContent = isEn ? `${weeks} weeks` : `${weeks} tuần`;
    if ($("settings-hours-pill")) $("settings-hours-pill").textContent = isEn ? `${hours} hrs / week` : `${hours} giờ / tuần`;
    if ($("settings-total-hours")) $("settings-total-hours").textContent = isEn
      ? `${hours * weeks} ${hours * weeks === 1 ? "hr" : "hrs"}` : `${hours * weeks} giờ`;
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
        ? `${hours} hrs/wk · ${weeks} weeks (estimated)`
        : `${hours} giờ/tuần · ${weeks} tuần (ước tính)`;
    }
    if ($("milestone-practice-link")) $("milestone-practice-link").href = setupPracticeHref();
    $("full-track-options").hidden = mode !== "full_track";
    $("study-focus").hidden = $("focus-lesson").options.length < 2 || targetCount > 0 ||
      mode !== "personalized" || !$("learning-profile").checked;
    updateFocusNote();
    $("settings-preview").textContent = targetCount
      ? (isEn ? "Only selected lessons and prerequisites will be included." : "Chỉ xếp các bài bạn chọn và bài tiên quyết.")
      : mode === "full_track"
        ? (isEn ? "Includes the entire selected track." : "Bạn đã chọn toàn bộ phạm vi học.")
        : (isEn ? "Previewing keeps your current plan and progress." : "Xem trước sẽ giữ nguyên kế hoạch và tiến độ hiện tại.");
  }

  function computeEffectiveLessonDuration(lesson, planItem = null) {
    const minutes = planItem?.estimated_minutes ?? lesson.estimated_minutes;
    return {
      minutes,
      note: isEn ? "Estimated duration · " + minutes + " min" : "Thời lượng ước tính · " + minutes + " phút",
    };
  }

  function requestedGap() {
    return basis?.criteria.find(row => row.state === "needs_practice" &&
      row.skill_id === params.get("skill_id") && row.criterion_type === params.get("criterion"));
  }

  function renderFocus() {
    if (!basis) return;
    const menu = $("focus-lesson");
    const choices = basis.focus_lesson_ids.filter(id => !completed.has(id) && lessons.has(id));
    menu.replaceChildren();
    for (const id of choices) menu.add(new Option(id + " · " + lessons.get(id).title, id));
    menu.add(new Option(isEn ? "All matched goals" : "Tất cả mục tiêu phù hợp", ""));
    const preferred = requestedGap()?.lesson_ids[0];
    menu.value = choices.includes(preferred) ? preferred : choices[0] || "";
    updateFocusNote();
  }

  function updateFocusNote() {
    if (!basis) return;
    const id = $("focus-lesson").value;
    const requirement = basis?.requirements.find(r => r.lesson_ids.includes(id) &&
      r.requirement_tier !== "unknown" && r.profile_state !== "observed_strength");
    const gap = [requestedGap(), ...basis.criteria].find(r => r?.state === "needs_practice" && r.lesson_ids[0] === id);
    const why = [];
    if (gap) why.push(isEn ? gap.criterion_type.replaceAll("_", " ") : gap.criterion);
    if (requirement) why.push("JD · “" + requirement.evidence_quote + "”");
    $("focus-note").textContent = id
      ? (isEn ? "Focus on this goal and its prerequisites · " : "Học mục tiêu này và các bài tiên quyết · ") + why.join(" · ")
      : (isEn ? "Includes all matched goals and prerequisites." : "Xếp các mục tiêu phù hợp cùng bài tiên quyết.");
    if (id && lessons?.has(id)) {
      // A native select truncates long Vietnamese titles on narrow screens.
      const fullTitle = node("strong", lessons.get(id).title, "study-focus-title");
      fullTitle.setAttribute("aria-hidden", "true");
      $("focus-note").prepend(fullTitle);
    }
  }

  function renderBasis() {
    if (!basis) return;
    const profile = $("basis-profile");
    const job = $("basis-jd");
    profile.replaceChildren();
    job.replaceChildren();
    const states = isEn
      ? {needs_practice:"Needs practice", insufficient_evidence:"Insufficient evidence", observed_strength:"Observed strength"}
      : {needs_practice:"Cần luyện thêm", insufficient_evidence:"Chưa đủ bằng chứng", observed_strength:"Điểm mạnh đã ghi nhận"};
    const tiers = isEn ? {must_have:"Required", nice_to_have:"Preferred", unknown:"Unclear"}
      : {must_have:"Bắt buộc", nice_to_have:"Ưu tiên", unknown:"Chưa rõ"};
    const missing = isEn ? "No matching lesson" : "Chưa có bài phù hợp";
    for (const [key, label] of Object.entries(states)) {
      const rows = basis.criteria.filter(row => row.state === key);
      if (!rows.length) continue;
      const group = node("details", null, "study-group");
      group.append(node("summary", label + " (" + rows.length + ")"));
      group.open = !profile.childElementCount && rows.length <= 3;
      if (key === "needs_practice" && !group.open) {
        const recent = requestedGap() || rows.find(r => r.lesson_ids[0] === basis.focus_lesson_ids[0]) || rows[0];
        profile.append(node("p", isEn ? recent.criterion_type.replaceAll("_", " ") : recent.criterion, "study-highlight"));
      }
      for (const row of rows) {
        const line = node("div", null, "study-row");
        const name = isEn ? row.criterion_type.replaceAll("_"," ") : row.criterion;
        const text = node(row.session_id ? "a" : "strong", name);
        if (row.session_id) text.href = "/sessions/" + encodeURIComponent(row.session_id) + "/summary";
        line.append(text, node("small", isEn ? row.skill_id.split(".").pop().replaceAll("_"," ") : row.label));
        if (!row.lesson_ids.length) line.append(node("small", missing, "study-warning"));
        else if (roadmapLanguage && key === "needs_practice") {
          line.append(node("small", (isEn ? "Matching lessons · " : "Bài liên quan · ") + row.lesson_ids.join(", ")));
        }
        group.append(line);
      }
      profile.append(group);
    }
    if (!basis.criteria.length) profile.append(node("p", isEn
      ? "No assessments yet. Practice a question or use a job description to choose what to study."
      : "Chưa có kết quả đánh giá. Bạn có thể luyện một câu hoặc dùng JD để chọn nội dung học."));
    if (basis.criteria.some(r => r.state === "insufficient_evidence")) {
      profile.append(node("p", isEn ? "Unresolved criteria need another example. They have no score."
        : "Tiêu chí chưa đủ bằng chứng cần thêm bài làm để đánh giá. Các tiêu chí này chưa có điểm."));
    }
    const focus = requestedGap();
    if (focus && !focus.lesson_ids.length) profile.append(node("p", isEn
      ? "No matching material for the selected criterion. Other goals are listed below."
      : "Tiêu chí bạn chọn chưa có học liệu phù hợp. Các mục tiêu khác được liệt kê bên dưới.", "study-warning"));
    const missingCount = basis.criteria.filter(r => !r.lesson_ids.length).length;
    if (missingCount) profile.append(node("p", missingCount + (isEn ? " criteria have no matching lesson." : " tiêu chí chưa có bài phù hợp."), "study-warning"));
    if (!jdAnalysisId) job.append(node("p", isEn
      ? "Add a job description to match your skills with the role and see which requirements have learning materials."
      : "Thêm JD để đối chiếu năng lực với vị trí ứng tuyển và xem yêu cầu nào đã có học liệu."));
    else {
      const source = node("a", isEn ? "View original job description" : "Xem JD gốc", "v2-inline-link");
      source.href = "/jd/" + encodeURIComponent(jdAnalysisId);
      job.append(source);
      if (!basis.requirements.length) job.append(node("p", missing, "study-warning"));
      const other = node("details", null, "study-group");
      const hiddenRows = basis.requirements.slice(2);
      const missingJobs = basis.requirements.filter(r => !r.lesson_ids.length);
      if (missingJobs.length) job.append(node("p", (isEn ? "No matching lesson for " : "Chưa có bài cho ") +
        missingJobs.map(r => "“" + r.evidence_quote + "”").join(", "), "study-warning"));
      other.append(node("summary", (isEn ? "More requirements" : "Các yêu cầu khác") + " (" + hiddenRows.length + ")"));
      for (const row of basis.requirements) {
        const line = node("div", null, "study-row");
        line.append(node("strong", (isEn ? row.label_en : row.label)),
          node("small", tiers[row.requirement_tier] + " · “" + row.evidence_quote + "”"));
        const note = !row.lesson_ids.length ? missing
          : row.requirement_tier === "unknown" ? (isEn ? "Not scheduled automatically" : "Chưa rõ mức yêu cầu, chưa tự xếp lịch")
          : row.profile_state === "observed_strength" ? states.observed_strength
          : [states[row.profile_state], ...row.lesson_ids].join(" · ");
        line.append(node("small", note, row.lesson_ids.length ? "" : "study-warning"));
        (hiddenRows.includes(row) ? other : job).append(line);
      }
      if (hiddenRows.length) job.append(other);
    }
    $("basis-language").textContent = !roadmapLanguage
      ? (isEn ? "Materials are available for two technologies. Choose one to preview a schedule."
        : "Hiện có học liệu cho hai công nghệ. Chọn một để xem trước lịch học.")
      : basis.required_technology === roadmapLanguage
        ? (isEn ? "Required by the selected job description." : "Công nghệ được yêu cầu trong JD đã chọn.")
        : (isEn ? "Switching materials keeps your saved plan." : "Đổi học liệu vẫn giữ kế hoạch đã lưu.");
    const notice = $("basis-update");
    const savedBasis = rawLastPlan?.basis;
    const changed = lastPlan && (jdAnalysisId !== (lastPlan.jd_analysis_id || "") ||
      (savedBasis && JSON.stringify(savedBasis.requirements) !== JSON.stringify(basis.requirements)) ||
      (journey.settings?.use_profile && JSON.stringify(savedBasis?.criteria) !== JSON.stringify(basis.criteria)));
    notice.hidden = !changed && journey.study?.state !== "outdated";
    notice.textContent = journey.study?.state === "outdated"
      ? (isEn ? "Catalog updated. Preview a new version to keep compatible lessons." : "Danh mục đã đổi. Xem trước phiên bản mới để giữ các bài tương thích.")
      : (isEn ? "New evidence is available. Your current plan is unchanged." : "Căn cứ đã thay đổi. Kế hoạch đang học vẫn được giữ nguyên. Bạn có thể xem trước bản mới.");
    $("study-directory").hidden = !roadmapLanguage;
    document.querySelectorAll("[data-roadmap-language]").forEach(button => {
      const active = button.dataset.roadmapLanguage === roadmapLanguage;
      button.setAttribute("aria-pressed", String(active));
      button.classList.toggle("is-active", active);
    });
  }

  function renderItinerary(host, plan, active) {
    const unit = isEn ? " min" : " phút";
    const summary = plan.ordered_lessons.length + (isEn ? " lessons · Estimated " : " bài · Ước tính ") +
      plan.total_estimated_minutes + unit + (isEn ? " of " : " trên ") + plan.available_minutes + unit;
    host.append(node("p", summary));
    if (plan.shortfall_minutes) host.append(node("p", isEn
      ? "Short by " + plan.shortfall_minutes + " min. Increase weekly hours or allow " + plan.estimated_weeks + " weeks."
      : "Thiếu " + plan.shortfall_minutes + " phút. Tăng số giờ mỗi tuần hoặc kéo dài lên " + plan.estimated_weeks + " tuần.", "study-warning"));
    const unscheduled = plan.ordered_lessons.filter(item => item.remaining_minutes > 0);
    if (unscheduled.length) {
      const deferred = node("details", null, "study-group");
      deferred.append(node("summary", (isEn ? "Not fully scheduled" : "Chưa xếp đủ thời gian") +
        " (" + unscheduled.length + ")"));
      deferred.open = unscheduled.length <= 2;
      for (const item of unscheduled) deferred.append(node("p", item.lesson_id + " · " +
        (lessons.get(item.lesson_id)?.title || item.title) + " (" + item.remaining_minutes + unit + ")"));
      host.append(deferred);
    }
    const planned = new Set(plan.ordered_lessons.map(item => item.lesson_id));
    const retained = (plan.completed_lesson_ids || []).filter(id => !planned.has(id) && lessons.has(id));
    if (retained.length) {
      const kept = node("details", null, "study-group");
      kept.append(node("summary", (isEn ? "Completed outside this plan" : "Bài đã học ngoài kế hoạch này") +
        " (" + retained.length + ")"));
      for (const id of retained) kept.append(node("p", id + " · " + lessons.get(id).title));
      host.append(kept);
    }
    const rest = plan.outside_selection || [];
    if (rest.length) {
      const others = node("details", null, "study-group");
      others.append(node("summary", (isEn ? "Outside the selected goal" : "Ngoài mục tiêu đã chọn") + " (" + rest.length + ")"));
      for (const id of rest) others.append(node("p", id + " · " + (lessons.get(id)?.title || "")));
      host.append(others);
    }
    const more = node("details", null, "study-group");
    const extra = plan.ordered_lessons.slice(2);
    more.append(node("summary", (isEn ? "Remaining lessons" : "Các bài còn lại") + " (" + extra.length + ")"));
    const list = node("ol", null, "study-list");
    const overflow = node("ol", null, "study-list");
    for (const item of plan.ordered_lessons) {
      const li = node("li");
      const title = lessons.get(item.lesson_id)?.title || item.title;
      const label = node(active ? "button" : "strong", item.lesson_id + " · " + title, "study-lesson");
      if (active) {
        label.type = "button";
        label.onclick = () => openLesson(item.lesson_id);
      }
      const slots = plan.schedule.filter(s => s.lesson_id === item.lesson_id);
      const weeks = slots.length ? (isEn ? "Week " : "Tuần ") + slots[0].week +
        (slots.length > 1 ? "–" + slots.at(-1).week : "") + " · " : "";
      li.append(label, node("small", active && completed.has(item.lesson_id)
        ? (isEn ? "Completed" : "Đã hoàn thành") : weeks + item.estimated_minutes + unit));
      if (item.remaining_minutes) li.append(node("small", (isEn ? "Unscheduled · " : "Chưa xếp · ") + item.remaining_minutes + unit, "study-warning"));
      const reasons = node("details");
      reasons.append(node("summary", isEn ? "Why this lesson?" : "Vì sao học bài này?"));
      for (const reason of item.reasons || [item.why_this_lesson]) reasons.append(node("p", localizePlanReason(reason)));
      const calibration = item.duration_breakdown?.calibration_mode;
      const durationNotes = isEn ? {
        prerequisite_focus: "Estimate covers the core prerequisite material.",
        deep_remediation: "Extra practice time is included for the assessed gap.",
        strength_refresher: "Review time reflects demonstrated strengths.",
      } : {
        prerequisite_focus: "Thời lượng ước tính tập trung vào phần tiên quyết cần cho bài sau.",
        deep_remediation: "Thời lượng gồm thêm phần luyện cho tiêu chí cần cải thiện.",
        strength_refresher: "Thời lượng ôn tập đã giảm theo điểm mạnh có bằng chứng.",
      };
      if (durationNotes[calibration]) reasons.append(node("p", durationNotes[calibration]));
      reasons.open = !list.childElementCount;
      li.append(reasons);
      (extra.includes(item) ? overflow : list).append(li);
    }
    host.append(list);
    if (extra.length) {
      more.append(overflow);
      host.append(more);
    }
    host.append(node("p", isEn ? "Self-reported completion does not certify a skill." : "Tự đánh dấu hoàn thành bài không xác nhận năng lực."));
  }

  function renderResume() {
    $("today-stage-kicker").hidden = true;
    $("today-checklist-heading").textContent = isEn ? "Your session is still open" : "Bạn có phiên đang làm dở";
    $("today-done-counter").hidden = true;
    $("today-schedule-summary").textContent = "";
    $("start-next-daily-label").textContent = isEn ? "Resume session" : "Tiếp tục phiên";
    $("start-next-daily-btn").onclick = () => location.assign("/sessions/" + encodeURIComponent(journey.resume_session_id));
    document.querySelector(".v2-today-browse-link").hidden = !roadmapLanguage;
  }

  function showPlanState() {
    document.querySelector(".v2-today-strip").hidden = !lastPlan && !journey.resume_session_id;
    document.querySelector(".v2-progress-card").hidden = !lastPlan;
    $("study-active").hidden = !lastPlan;
    settings.hidden = !basis || !roadmapLanguage || (!!lastPlan && !editing);
    $("cancel-learning-settings").hidden = !lastPlan && !preview;
    $("start-next-daily-btn").classList.toggle("btn--primary", !editing);
    $("start-next-daily-btn").classList.toggle("btn--secondary", editing);
    $("open-learning-settings").hidden = editing || !basis;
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
        input.disabled = completed.has(lesson.id);
        const codeBadge = node("span", lesson.id, "v2-checklist-item__id");
        const titleSpan = node("span", lesson.title, "v2-checklist-item__title");
        const metaText = `${lesson.estimated_minutes} ${isEn ? "min" : "phút"}`;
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
      const trigger=node('button',lesson.title,'lesson-trigger');trigger.type='button';trigger.addEventListener('click',()=>openLesson(lesson.id));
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
        card.append(node("p", item.why_this_lesson, "lesson-why-note v2-lesson-card__why"));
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
    const selected = new Set(lastPlan?.ordered_lessons.map(item => item.lesson_id) || []);
    const total = selected.size;
    const doneTotal = [...selected].filter(id => completed.has(id)).length;
    const pct = total > 0 ? Math.round((doneTotal / total) * 100) : 0;

    if ($("self-progress-total")) {
      $("self-progress-total").textContent = isEn
        ? `${doneTotal} / ${total} lessons`
        : `${doneTotal} / ${total} bài`;
    }
    if ($("self-progress-fill")) {
      $("self-progress-fill").style.width = `${pct}%`;
    }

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
      if (response.active_plan) renderPlan(response.active_plan);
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
    a.replaceChildren(node('span', titleText), glyph('open_in_new', 'stitch-external-icon', 15));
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
    $('lesson-dialog-title').textContent = lesson.title;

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
      unitMain.append(node('h4', unit.title, 'unit-card__title'));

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
      copyWrap.append(node('h4', practice.title), node('p', practice.instructions));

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
              node('span', r.title),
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
            node('strong', primaryRes.title),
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
        node('strong', course.title),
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
      note.append(glyph('verified', 'practice-note-icon', 15), node('span', lesson.completion_note));
      host.append(note);
    }

    $('lesson-complete').checked = completed.has(id);
    const inPlan = lastPlan?.ordered_lessons.some(item => item.lesson_id === id);
    const ids = inPlan ? lastPlan.ordered_lessons.filter(item => item.status !== "deferred").map(item => item.lesson_id)
      : catalog.lessons.map(item => item.id);
    const index = ids.indexOf(id);
    const nextId = index < 0 ? null : ids.slice(index + 1).find(lid => !inPlan || !completed.has(lid));
    $("next-lesson").hidden = !nextId;
    $("next-lesson").onclick = nextId ? () => openLesson(nextId) : null;
    if (!reader.open) reader.showModal();
    else reader.scrollTop = 0;
    history.replaceState(null, '', `#lesson-${id}`);
  }
  function localizePlanReason(reasonText) {
    const raw = String(reasonText || "").trim();
    if (!raw || !isEn) return raw;
    if (raw === "Bài bạn đã chọn.") return "Selected learning goal.";
    if (raw.startsWith("Bài nền tảng của công nghệ")) return "Foundation for your chosen technology. No assessment yet.";
    if (raw.startsWith("JD · ")) return raw.replace("Bắt buộc", "Required").replace("Ưu tiên", "Preferred");
    if (raw.startsWith("Cần luyện ·") || raw.startsWith("Kiến thức chuyển giao ·")) {
      const row = basis?.criteria.find(r => raw.includes(r.label) && raw.includes(r.criterion));
      return row ? "Practice " + row.criterion_type.replaceAll("_", " ") + " · " +
        row.skill_id.split(".").pop().replaceAll("_", " ") : "Practice an assessed criterion.";
    }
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
    const host = $("active-lessons");
    host.replaceChildren();
    renderItinerary(host, sourcePlan, true);
    showPlanState();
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
    if (!roadmapLanguage) {
      if (journey.resume_session_id) renderResume();
      return;
    }
    if (!catalog || !lessons || !summaryEl) return;
    renderContext();

    const explicitTasks =
      Array.isArray(lastPlan?.daily_tasks) && lastPlan.daily_tasks.length
        ? lastPlan.daily_tasks.slice(0, 3)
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
          title: t.title || t.label || (isEn ? "Study task" : "Nhiệm vụ học tập"),
          context: contextLabel,
          minutes: mins,
          duration: isEn ? `~${mins} min (estimated)` : `~${mins} phút (ước tính)`,
          meta: isEn ? `${contextLabel} · ~${mins} min (estimated)` : `${contextLabel} · ~${mins} phút (ước tính)`,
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
      stageKicker.hidden = !planned || !hasNext;
      stageKicker.textContent = isEn ? "Next task" : "Việc tiếp theo";
    }
    if (headingEl) {
      headingEl.textContent = !planned
        ? (isEn ? "Your study plan" : "Kế hoạch học của bạn")
        : hasNext
          ? nextTitle
          : deferred ? (isEn ? "Review your time budget" : "Điều chỉnh quỹ giờ cho phần còn lại")
          : (isEn ? "Study plan completed" : "Đã hoàn thành kế hoạch học");
    }
    if (doneCounter) {
      doneCounter.hidden = planned && (!hasNext || !checklistRows.length);
      doneCounter.textContent = !planned
        ? (isEn ? "Choose your weekly hours and duration." : "Chọn quỹ giờ mỗi tuần và thời gian học.")
        : isEn
          ? `${doneCount}/${checklistRows.length} tasks done · ~${displayDailyMins} min (estimated)`
          : `${doneCount}/${checklistRows.length} việc đã xong · khoảng ${displayDailyMins} phút (ước tính)`;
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

    summaryEl.textContent = planned && hasNext
      ? (isEn ? `Next task: ${nextTitle}` : `Việc tiếp theo: ${nextTitle}`)
      : "";

    if (journey.resume_session_id) {
      renderResume();
    } else if (nextTask && lastPlan.daily_tasks.find(t => !t.completed)?.kind === "practice_question") {
      startNextLabel.textContent = window.__I18N__.t("goal.practice_one");
    }
    if (tasksPanel) {
      tasksPanel.replaceChildren();
      for (const row of checklistRows) {
        const box = node("div", null, `v2-reader-resource v2-today-task-card${row.done ? " is-done" : ""}`);
        const left = node("div", null, "v2-today-task-card__main");
        const titleRow = node("div", null, "v2-today-task-card__title-row");
        const badge = node("span", row.done ? "✓" : "•", `v2-today-task-card__status${row.done ? " is-done" : ""}`);
        const title = node("strong", row.title, "v2-today-task-card__title");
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

    if (weekPanel) renderWeeklySchedule(weekPanel);
  }

  function renderWeeklySchedule(weekPanel) {
    weekPanel.replaceChildren();
    const schedule = lastPlan?.schedule;
    if (!Array.isArray(schedule) || !schedule.length) {
      weekPanel.append(node(
        "p",
        isEn ? "No lessons scheduled by week yet." : "Chưa có bài học nào được xếp theo tuần.",
        "v2-today-empty text-secondary"
      ));
      return;
    }

    const weekLists = new Map();
    for (const slot of schedule) {
      if (!weekLists.has(slot.week)) {
        const group = node("div", null, "v2-today-week");
        const title = node("h3", isEn ? `Week ${slot.week}` : `Tuần ${slot.week}`, "v2-today-week__heading");
        const list = node("ol", null, "v2-today-week__items");
        group.append(title, list);
        weekLists.set(slot.week, list);
        weekPanel.append(group);
      }

      const lesson = lessons.get(slot.lesson_id);
      const row = node("li", null, "v2-reader-resource v2-today-week-card");
      row.append(
        node("strong", lesson ? `${slot.lesson_id} — ${lesson.title}` : slot.lesson_id, "v2-today-week-card__title"),
        node("span", isEn ? `~${slot.minutes} min (estimated)` : `~${slot.minutes} phút (ước tính)`, "v2-today-week-card__time text-muted")
      );
      weekLists.get(slot.week).append(row);
    }
  }

  function switchTodayTab(tabName) {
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
      weeks: $("learning-weeks").value,
      profile: $("learning-profile").checked,
      focus: $("focus-lesson").value,
      targets: [...($("target-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value),
    };
  }

  function restoreForm(state) {
    if (!state) return;
    for (const field of ["track", "mode", "hours", "weeks"]) {
      if ($("learning-" + field) && state[field] !== undefined) $("learning-" + field).value = state[field];
    }
    if ([...$("focus-lesson").options].some(option => option.value === state.focus)) {
      $("focus-lesson").value = state.focus;
    }
    if ($("learning-profile") && state.profile !== undefined) $("learning-profile").checked = state.profile;
    for (const input of $("target-lessons")?.querySelectorAll("input") || []) {
      input.checked = !completed.has(input.value) && !!state.targets?.includes(input.value);
    }
    syncSettingsUI();
  }

  function openSettings() {
    if (!basis) return $("learning-reload").focus();
    resetPreview();
    snapshot = formState();
    renderFocus();
    renderChecks();
    restoreForm(snapshot);
    syncSettingsUI();
    editing = true;
    showPlanState();
    $("settings-error").hidden = true;
    $("plan-heading").focus();
  }

  function cancelPlan() {
    planGeneration++;
    $("create-plan").disabled = false;
    $("create-plan").removeAttribute("aria-busy");
    planActivity?.stop();
    window.InterviewActivity?.buttonBusy($("create-plan"), false);
  }
  function cancelSettings() {
    if (applying) return;
    cancelPlan();
    $("settings-error").hidden = true;
    editing = dirty = false;
    resetPreview();
    renderChecks();
    restoreForm(snapshot);
    showPlanState();
    if (lastPlan) {
      $("active-heading").focus();
      if (jdAnalysisId !== (lastPlan.jd_analysis_id || "") || requestedGap()) {
        const current = new URL(location.href);
        for (const key of ["jd_analysis_id", "skill_id", "criterion", "configure", "results"]) {
          current.searchParams.delete(key);
        }
        location.replace(current.href);
        return;
      }
    } else $("plan-heading").focus();
    if (refreshPending) refreshStudy();
  }

  $("open-learning-settings").addEventListener("click", openSettings);
  $("cancel-learning-settings").addEventListener("click", cancelSettings);
  settings.addEventListener("keydown", e => {
    if (e.key === "Escape" && (editing || preview)) cancelSettings();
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
    if (trigger && $("study-directory").open && !trigger.closest("[hidden]")) trigger.focus();
    else if (document.activeElement === document.body) $("start-next-daily-btn").focus();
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
  $("learning-hours-range")?.addEventListener("input", () => {
    $("learning-hours").value = $("learning-hours-range").value;
    if ($("learning-confirm")) $("learning-confirm").checked = false;
    syncSettingsUI();
  });
  $("learning-form")?.addEventListener("change", (event) => {
    dirty = true;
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

  $("learning-form").addEventListener("input", event => {
    if (event.target.id !== "learning-confirm") {
      if (!applying && $("create-plan").disabled) cancelPlan();
      resetPreview();
    }
  });
  $("learning-form").addEventListener("click", event => {
    if (event.target.closest("[data-track-chip],[data-mode-tab],[data-weeks],[data-hours]")) {
      dirty = true;
      if (!applying && $("create-plan").disabled) cancelPlan();
      resetPreview();
    }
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
      hours_per_week: Number($("learning-hours").value),
      weeks: Number($("learning-weeks").value),
      completed_lesson_ids: [...($("completed-lessons")?.querySelectorAll("input:checked") || [])].map((x) => x.value),
      target_lesson_ids: !$("study-focus").hidden && $("focus-lesson").value
        ? [$("focus-lesson").value] : formState().targets,
      use_profile: $("learning-profile").checked,
      ...(jdAnalysisId ? { jd_analysis_id: jdAnalysisId } : {}),
    };
    $("create-plan").disabled = true;
    $("create-plan").setAttribute("aria-busy", "true");
    $("settings-error").hidden = true;
    try {
      const signature = JSON.stringify(request);
      const apply = preview?.signature === signature && $("learning-confirm").checked;
      // Once Apply has been submitted, Cancel cannot undo the transaction.
      applying = !!apply;
      if (applying) settings.inert = true;
      const plan = await api.createLearningPlan({...request, confirm_goal: apply}, roadmapLanguage,
        apply ? {preview_key: preview.key} : {preview: true});
      if (generation !== planGeneration) return;
      if (!apply) {
        if (!plan.preview_key) throw new Error(message("error"));
        preview = {signature, key:plan.preview_key};
        showPreview(plan);
        return;
      }
      editing = dirty = false;
      resetPreview();
      params.delete("configure");
      params.delete("results");
      params.delete("skill_id");
      params.delete("criterion");
      const appliedUrl = new URL(location.href);
      appliedUrl.searchParams.delete("skill_id");
      appliedUrl.searchParams.delete("criterion");
      history.replaceState(null, "", appliedUrl);
      await load(false);
      $("active-heading").focus();
    } catch (error) {
      if (generation !== planGeneration) return;
      resetPreview();
      const notice = $("settings-error");
      notice.textContent = error.message || (isEn
        ? "Could not create plan. Your selections are preserved. Please try again."
        : "Chưa tạo được kế hoạch. Hãy kiểm tra lại lựa chọn và thử lại.");
      if (error.status === 409) {
        notice.textContent = isEn
          ? "Your study data changed. This preview was not applied. Review the latest plan before previewing again. "
          : "Dữ liệu học đã thay đổi. Bản xem trước này chưa được áp dụng. Hãy kiểm tra kế hoạch mới nhất rồi xem trước lại. ";
        const reload = node("a", isEn ? "View latest plan" : "Xem kế hoạch mới nhất", "v2-inline-link");
        reload.href = "/learning-path?language=" + roadmapLanguage;
        notice.append(reload);
      }
      notice.hidden = false;
      notice.scrollIntoView({block:"center"});
    } finally {
      if (generation === planGeneration) {
        applying = false;
        settings.inert = false;
        if (!$("settings-error").hidden) $("settings-error").focus({preventScroll:true});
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
    $("learning-recovery").hidden = true;
    $("learning-reload").hidden = true;
    $("learning-error").hidden = true;
    try {
      const fromJob = params.get("jd_analysis_id")?.trim();
      let jobBasis;
      try {
        jobBasis = fromJob ? await api.getLearningBasis(explicit, fromJob) : null;
      } catch (error) {
        showStudyError(error);
      }
      journey = await api.getActiveLearningPath(explicit || jobBasis?.language);
      roadmapLanguage = explicit || jobBasis?.language || journey.language;
      jdAnalysisId = fromJob || journey.jd_analysis_id || "";
      try {
        if (fromJob && !jobBasis) {
          if (!journey.active_plan) return;
          basis = null;
        } else basis = jobBasis && jobBasis.language === roadmapLanguage ? jobBasis
          : await api.getLearningBasis(roadmapLanguage, jdAnalysisId);
      } catch (error) {
        if (!journey.active_plan) throw error;
        // A missing source must not hide a previously applied plan or silently re-plan.
        basis = null;
        showStudyError(error);
      }
      $("study-basis").hidden = !basis;
      rawLastPlan = lastPlan = null;
      if (!roadmapLanguage) {
        renderTodaySchedule();
        renderBasis();
        showPlanState();
        $("learning-content").hidden = false;
        return;
      }
      languageName = roadmapLanguage === "java" ? "Java" : "Python";
      document.documentElement.dataset.learningLanguage = roadmapLanguage;
      renderLanguageLabels();
      const loadedCatalog = await api.getLearningCatalog(roadmapLanguage);
      const activeServerPlan = journey;
      rawCatalog = loadedCatalog;
      catalog = window.__I18N__?.localizeContent(loadedCatalog) || loadedCatalog;
      lessons = new Map(catalog.lessons.map((x) => [x.id, x]));
      lessonOrdinalById = new Map(catalog.lessons.map((x, idx) => [x.id, idx + 1]));
      resources = new Map(catalog.resources.map((x) => [x.id, x]));
      courses = new Map(catalog.courses.map((x) => [x.id, x]));

      updateCatalogSummaryLabels();


      const unwrappedServerPlan = activeServerPlan.active_plan;
      completed = new Set();
      itemChecks = new Set();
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
      const firstPendingLesson = catalog.lessons.find((l) => !completed.has(l.id));
      if (initialVisit || !activePhase) activePhase = firstPendingLesson ? firstPendingLesson.phase : catalog.lessons[0].phase;
      renderChecks();
      renderFocus();

      const req = journey.settings;
      if (req) {
        // Restore compatible choices even when catalog changes invalidate the saved schedule.
        const newGoal = params.has("results") || !!requestedGap() || jdAnalysisId !== (req.jd_analysis_id || "");
        const targets = (req.target_lesson_ids || []).filter(id => lessons.has(id) && !completed.has(id));
        const match = targets.length === 1 && [...$("focus-lesson").options].some(o => o.value === targets[0]);
        const useSuggestion = newGoal || (req.target_lesson_ids?.length && !targets.length);
        restoreForm({
          track:req.track, mode:!newGoal && req.mode === "full_track" ? "full_track" : "personalized",
          hours:req.hours_per_week, weeks:req.weeks, profile:newGoal || req.use_profile,
          targets:newGoal || match ? [] : targets,
          focus:useSuggestion ? undefined : match ? targets[0] : "",
        });
      } else $("learning-mode").value = "personalized";
      if (Array.isArray(unwrappedServerPlan?.ordered_lessons) &&
          unwrappedServerPlan.ordered_lessons.every(item => lessons.has(item.lesson_id))) {
        renderPlan(unwrappedServerPlan);
      } else {
        renderPhases();
        renderNodes();
        renderTodaySchedule();
        renderProgressCard();
        syncSettingsUI();
      }

      renderSourcesCard();
      renderBasis();
      snapshot = formState();
      showPlanState();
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
      if (basis && (params.get("configure") === "1" || (fromJob && fromJob !== journey.jd_analysis_id))) {
        if (lastPlan) openSettings();
        if (lastPlan) $("basis-title").focus();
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
      $("learning-recovery").hidden = false;
    } finally {
      catalogActivity?.stop();
      $("learning-loading").hidden = true;
    }
  }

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
  document.querySelectorAll("button[data-roadmap-language]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.roadmapLanguage === roadmapLanguage) return;
      const target = new URL(location.href);
      if (jdAnalysisId) target.searchParams.set("jd_analysis_id", jdAnalysisId);
      if (editing || requestedGap()) {
        target.searchParams.set("configure", "1");
        target.searchParams.set("results", "1");
      }
      target.searchParams.set("language", button.dataset.roadmapLanguage);
      target.hash = "";
      location.assign(target.href);
    });
  });

  document.addEventListener("ui:locale-changed", () => {
    isEn = document.documentElement.lang === "en";
    refreshAccess();
    if (basis) renderBasis();
    if (roadmapLanguage) renderLanguageLabels();
    else renderTodaySchedule();
    if (catalog) {
      const previousPhases = [...new Set(catalog.lessons.map((lesson) => lesson.phase))];
      const phaseIndex = previousPhases.indexOf(activePhase);
      if (!settings.hidden) resetPreview();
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

      renderChecks();
      renderFocus();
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

    }
  });

  window.__I18N__?.registerGuard(() => !$("create-plan")?.hasAttribute("aria-busy"));
  enhanceSettingsSelects();
  let refreshing = false;
  let refreshPending = false;
  for (const dialog of [reader, todayDialog]) {
    dialog?.addEventListener("close", () => {
      if (refreshPending) refreshStudy();
    });
  }
  async function refreshStudy() {
    if ((!basis && !journey.active_plan) || refreshing || document.hidden) return;
    if (dirty || preview || editing || reader.open || todayDialog?.open) {
      refreshPending = true;
      return;
    }
    refreshPending = false;
    refreshing = true;
    try {
      await saving;
      await load(false);
      if (catalog) filterLessons();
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
