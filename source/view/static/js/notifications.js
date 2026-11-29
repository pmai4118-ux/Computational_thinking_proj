(() => {
  const link = document.querySelector("[data-notification-link]");
  const badge = document.querySelector("[data-notification-count]");
  if (link && badge) {
    fetch("/notifications/unread-count", {
      headers: { Accept: "application/json" },
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) throw new Error("Notification count is unavailable.");
        return response.json();
      })
      .then(({ count }) => {
        const unread = Number.isInteger(count) && count > 0 ? count : 0;
        badge.hidden = unread === 0;
        badge.textContent = unread > 99 ? "99+" : String(unread);
        link.setAttribute(
          "aria-label",
          unread ? `Thông báo, ${unread} chưa đọc` : "Thông báo",
        );
      })
      .catch(() => {
        badge.hidden = true;
      });
  }

  const ownerPill = document.querySelector("[data-session-owner-pill]");
  const ownerAvatar = document.querySelector("[data-session-owner-avatar]");
  const ownerTitle = document.querySelector("[data-session-owner-title]");
  const loginBtn = document.querySelector("[data-header-login-btn]");
  if (!ownerPill || !ownerAvatar || !ownerTitle) return;

  fetch("/auth/me", {
    headers: { Accept: "application/json" },
    cache: "no-store",
  })
    .then((response) => {
      if (!response.ok) throw new Error("Auth state is unavailable.");
      return response.json();
    })
    .then((data) => {
      if (!data || !data.authenticated || !data.display_name) return;
      const name = String(data.display_name).trim();
      const initial = String(data.initial || name.slice(0, 1)).toUpperCase();
      ownerPill.setAttribute("href", "/auth/account");
      ownerPill.setAttribute("title", `Tài khoản: ${name}`);
      ownerPill.setAttribute("aria-label", `Tài khoản: ${name}`);
      ownerAvatar.textContent = initial;
      ownerAvatar.classList.add("is-user-initial");
      ownerTitle.textContent = name;
      if (loginBtn) loginBtn.hidden = true;
    })
    .catch(() => {
      // Keep anonymous fallback state.
    });
})();
