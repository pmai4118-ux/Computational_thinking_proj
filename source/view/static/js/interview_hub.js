(() => {
  "use strict";
  const form = document.querySelector("#setup-form");
  if (!form) return;
  const ui = window.__I18N__.t;
  const activity = window.InterviewActivity?.mount("setup-activity");
  const fields = form.elements;
  const submitBtn = document.querySelector("#start-session-btn");
  const label = submitBtn.querySelector("[data-cta-label]");
  const apiErrorBox = document.querySelector("#setup-api-error");
  const slots = Array.from(form.querySelectorAll(".ticket-preview button"));
  const jump = document.querySelector("#view-ticket");
  const diagnostic = fields.session_kind.value === "diagnostic";
  let selectedSlot = 1;
  let submitting = false;

  function preview(number) {
    selectedSlot = number;
    slots.forEach((slot, index) => slot.setAttribute("aria-pressed", String(index + 1 === number)));
    const slot = slots[number - 1];
    const key = slot.dataset.previewKey;
    document.querySelector("#preview-caption strong").textContent = slot.getAttribute("aria-label");
    document.querySelector("#preview-caption p").textContent = ui(key + "_help");
  }

  function refresh() {
    const isIntern = fields.level.value === "intern";
    const count = diagnostic || (isIntern && !fields.jd_analysis_id?.value) ? 6 : 7;
    const duration = ui(count === 7 ? "setup.seven_duration" : "setup.summary_duration_val");
    const guided = fields.evaluation_timing.value === "per_question";
    document.querySelector("#summary-track-text").textContent =
      fields.track.value === "java_backend" ? "Java Backend" : "Python Backend";
    const summaryLevel = document.querySelector("#summary-level-text");
    if (summaryLevel && !Object.hasOwn(summaryLevel.dataset, "jdLevelLabel")) {
      summaryLevel.textContent = isIntern ? "Intern" : "Fresher";
    }
    document.querySelector("#summary-language").textContent = ui("setup.summary_lang_" + fields.language.value);
    document.querySelector("#summary-mode-text").textContent = ui(guided ? "setup.guided" : "setup.real");
    document.querySelector("#summary-duration-text").textContent = duration;
    document.querySelector("#summary-count-text").textContent = String(count);
    document.querySelector("#setup-mobile-summary-meta").textContent =
      ui("setup.mobile_info", { count, minutes: count === 7 ? "30–35" : "25–35" });
    document.querySelector("#slot-preview-7").hidden = count < 7;
    slots.forEach((slot, index) => {
      slot.setAttribute("aria-label", (index + 1) + ". " + ui(slot.dataset.previewKey));
    });
    preview(Math.min(selectedSlot, count));
  }

  slots.forEach((slot, index) => slot.addEventListener("click", () => preview(index + 1)));
  form.addEventListener("change", refresh);
  const reasons = document.querySelector("#show-reasons");
  if (reasons) {
    reasons.hidden = false;
    reasons.addEventListener("click", () => document.querySelector("#setup-reasons").showModal());
  }
  const firstEditField = fields.track?.type === "hidden" ? fields.language : fields.track;
  const firstEditHref = fields.track?.type === "hidden" ? "#language-select" : "#track-select";
  jump.addEventListener("click", event => {
    event.preventDefault();
    const ticket = document.querySelector("#ticket");
    const editing = ticket.getBoundingClientRect().top < window.innerHeight * 0.45;
    (editing ? form : ticket).scrollIntoView({ block: "start" });
    (editing ? firstEditField : slots[selectedSlot - 1]).focus({ preventScroll: true });
  });
  function updateJump() {
    const editing = document.querySelector("#ticket").getBoundingClientRect().top < window.innerHeight * 0.45;
    const caption = jump.lastElementChild;
    const key = editing ? "setup.edit" : "setup.view";
    if (caption.dataset.i18n !== key) {
      caption.dataset.i18n = key;
      caption.textContent = ui(key);
      jump.href = editing ? firstEditHref : "#ticket";
    }
  }
  // At narrow widths the bottom navigation can wrap onto a second line.
  const navigation = document.querySelector(".v2-mobile-tabbar");
  if (navigation && window.ResizeObserver) {
    new ResizeObserver(() => {
      jump.parentElement.style.bottom = navigation.offsetHeight + "px";
    }).observe(navigation);
  }
  window.addEventListener("scroll", updateJump, { passive: true });
  window.addEventListener("resize", updateJump);
  window.__I18N__.registerGuard(() => !submitting);
  document.addEventListener("ui:locale-changed", () => {
    for (const node of document.querySelectorAll("[data-setup-bi-vi]")) {
      node.textContent = document.documentElement.lang === "en" ? node.dataset.setupBiEn : node.dataset.setupBiVi;
    }
    refresh();
  });
  function busy(value) {
    submitting = value;
    window.InterviewActivity?.buttonBusy(submitBtn, value);
    submitBtn.disabled = value;
    label.textContent = ui(value ? "phrase.928aab59bea2" : label.dataset.i18n);
  }
  window.addEventListener("pageshow", () => {
    activity?.stop();
    busy(false);
    refresh();
    updateJump();
  });
  refresh();
  updateJump();

  form.addEventListener("submit", async event => {
    const api = window.InterviewApi;
    if (!api?.createSession) return; // Normal POST /setup remains available.
    event.preventDefault();
    if (submitting) return;
    const payload = Object.fromEntries(new FormData(form));
    if (diagnostic) payload.target_question_count = 6;
    busy(true);
    apiErrorBox.hidden = true;
    activity?.start({
      kind: "loading",
      title: ui("phrase.6fd6308e8d0a"),
      description: ui("phrase.9762a6a46cc4"),
    });
    try {
      const created = await api.createSession(payload);
      window.location.assign("/sessions/" + encodeURIComponent(created.session_id));
    } catch (error) {
      activity?.stop();
      busy(false);
      apiErrorBox.textContent = [
        error?.message || ui("phrase.3b16d1e2b4e0"),
        error?.recoveryAction || ui("phrase.55df36fc7505"),
      ].join(" ");
      apiErrorBox.hidden = false;
      apiErrorBox.focus();
    }
  });
})();
