(() => {
  const page = document.querySelector(".badges-page");
  if (!page) return;
  const t = window.__I18N__.t;
  const status = page.querySelector("[data-badges-status]");
  const empty = page.querySelector("[data-badges-empty]");
  const filters = page.querySelectorAll("[data-badge-filter]");

  for (const button of page.querySelectorAll("[data-show-tiers]")) {
    const dialog = document.getElementById(button.getAttribute("aria-controls"));
    button.addEventListener("click", () => dialog.showModal());
    dialog.addEventListener("close", () => button.focus({ preventScroll: true }));
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog || (!event.clientX && !event.clientY)) return;
      const { left, right, top, bottom } = dialog.getBoundingClientRect();
      if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) {
        dialog.close();
      }
    });
  }

  function filterCards(mode) {
    let count = 0;
    for (const button of filters) {
      button.setAttribute("aria-pressed", String(button.dataset.badgeFilter === mode));
    }
    for (const card of page.querySelectorAll("[data-badge-card]")) {
      const earned = Number(card.dataset.level) > 0;
      card.hidden = mode !== "all" && (mode === "earned") !== earned;
      if (!card.hidden) count++;
    }
    for (const group of page.querySelectorAll(".badge-group")) {
      group.hidden = !group.querySelector("[data-badge-card]:not([hidden])");
    }
    empty.hidden = count > 0;
    empty.textContent = count ? "" : t("badges.empty_" + mode);
    status.textContent = count ? t("badges.showing", { n: count }) : empty.textContent;
  }
  page.querySelector(".badges-filter-bar").hidden = false;
  for (const button of filters) {
    button.addEventListener("click", () => filterCards(button.dataset.badgeFilter));
  }
  page.querySelector(".badges-jump")?.addEventListener("click", (event) => {
    const target = document.getElementById(event.currentTarget.hash.slice(1));
    if (target?.closest("[hidden]")) filterCards("all");
    target?.focus({ preventScroll: true });
  });

  if (!window.fetch) return;
  const forms = page.querySelectorAll("[data-pin-form]");
  let saving = false;

  function updatePins(pinned) {
    for (const form of forms) {
      const active = pinned?.id === form.dataset.pinForm;
      const button = form.querySelector("button");
      form.elements.badge_id.value = active ? "" : form.dataset.pinForm;
      button.setAttribute("aria-pressed", String(active));
      const label = t(active ? "badges.pinned" : "badges.pin");
      button.title = t(active ? "badges.unpin" : "badges.pin");
      button.setAttribute("aria-label", label + " · " + form.dataset.title);
      button.querySelector("span").textContent = label;
    }
    document.dispatchEvent(new CustomEvent("ui:pinned-badge-changed", { detail: pinned }));
  }

  for (const form of forms) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (saving) return;
      saving = true;
      form.setAttribute("aria-busy", "true");
      page.querySelectorAll("[data-pin-error]").forEach((error) => error.remove());
      const live = form.closest("dialog")?.querySelector("[data-dialog-status]") || status;
      live.textContent = "";
      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: { Accept: "application/json" },
          body: new URLSearchParams(new FormData(form)),
        });
        if (!response.ok) throw new Error("Pin update failed");
        const { pinned_badge: pinned } = await response.json();
        updatePins(pinned);
        live.textContent = pinned ? t("badges.changed", { name: form.dataset.title }) : t("badges.removed");
      } catch {
        const error = document.createElement("p");
        error.dataset.pinError = "";
        error.setAttribute("role", "alert");
        error.textContent = t("badges.pin_error");
        form.after(error);
      } finally {
        saving = false;
        form.removeAttribute("aria-busy");
      }
    });
  }
})();
