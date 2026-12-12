(() => {
  "use strict";

  // The dashboard can refresh the editor after practice in a different tab.
  document.addEventListener("click", (event) => {
    const dialog = document.getElementById("goal-editor");
    if (!dialog || typeof dialog.showModal !== "function") return;
    if (event.target.closest("[data-goal-open]")) {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      dialog.querySelector("form").reset();
      dialog.querySelector(".goal-editor-body").scrollTop = 0;
      dialog.showModal();
    } else if (event.target.closest("[data-goal-close]")
        || (event.target === dialog && event.clientX < dialog.getBoundingClientRect().left)) {
      dialog.close();
    }
  });
  const count = document.querySelector("[data-goal-count]");
  const unit = document.querySelector("[data-goal-unit]");
  function showCount() {
    const selected = document.querySelector('input[name="days"]:checked');
    if (!selected || !count || !unit) return;
    count.value = selected.value;
    unit.textContent = selected.value === "1" ? unit.dataset.singular : unit.dataset.plural;
    const back = document.querySelector("[data-goal-back]");
    if (back) {
      const url = new URL(back.href);
      url.searchParams.set("days", selected.value);
      back.href = url.href;
    }
  }
  if (count) document.querySelector(".goal-days").addEventListener("change", showCount);

  const sections = document.querySelector("[data-account-sections]");
  if (sections) {
    const toggles = sections.querySelectorAll("[data-account-toggle]");
    const panels = sections.querySelectorAll("[data-account-panel]");
    const show = (id) => {
      for (const panel of panels) panel.hidden = panel.id !== id;
      for (const link of toggles) {
        link.setAttribute("aria-expanded", String(link.getAttribute("aria-controls") === id));
      }
    };
    const panelFromHash = () => document.getElementById(location.hash.slice(1))
      ?.closest("[data-account-panel]")?.id;
    show(sections.dataset.selectedPanel || panelFromHash());
    window.addEventListener("hashchange", () => show(panelFromHash()));
    for (const link of toggles) {
      link.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        const id = link.getAttribute("aria-expanded") === "true" ? "" : link.getAttribute("aria-controls");
        show(id);
        history.replaceState(history.state, "", location.pathname + location.search + (id ? "#" + id : ""));
        if (id) sections.scrollIntoView({ block: "nearest" });
      });
    }
  }

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!form.matches("[data-goal-form]")) return;
    if (form.getAttribute("aria-busy") === "true") {
      event.preventDefault();
      return;
    }
    const action = form.querySelector("[data-busy-text]");
    if (!action || event.defaultPrevented) return;
    form.setAttribute("aria-busy", "true");
    action.disabled = true;
    const text = action.querySelector("span") || action;
    action.dataset.originalText = text.textContent;
    text.textContent = action.dataset.busyText;
  });
  window.addEventListener("pageshow", (event) => {
    showCount();
    if (!event.persisted) return;
    // Restore controls on back/forward cache returns.
    document.querySelectorAll("[data-goal-form]").forEach((form) => {
      const action = form.querySelector("[data-original-text]");
      if (!action) return;
      form.removeAttribute("aria-busy");
      action.disabled = false;
      (action.querySelector("span") || action).textContent = action.dataset.originalText;
    });
  });
})();
