(() => {
  const link = document.querySelector("[data-notification-link]");
  const badge = document.querySelector("[data-notification-count]");
  if (link && badge) {
    fetch("/notifications/unread-count", {
      headers: { Accept: "application/json" },
      cache: "no-store",
    })
      .then(async (response) => {
        const payload = await response.json().catch(() => null);
        if (response.status === 401 && payload && payload.login_url) {
          window.location.assign(payload.login_url);
        }
        if (!response.ok) throw new Error("Notification count is unavailable.");
        return payload;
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
      if (data && !data.authenticated) {
        const currentPath = `${window.location.pathname}${window.location.search}`;
        window.location.assign(`/auth/login?next=${encodeURIComponent(currentPath)}`);
        return;
      }
      if (!data || !data.display_name) return;
      const name = String(data.display_name).trim();
      const initial = String(data.initial || name.slice(0, 1)).toUpperCase();
      ownerPill.setAttribute("href", "/auth/account");
      ownerPill.setAttribute("title", `Tài khoản: ${name}`);
      ownerPill.setAttribute("aria-label", `Tài khoản: ${name}`);
      ownerAvatar.textContent = initial;
      ownerAvatar.classList.add("is-user-initial");
      ownerTitle.textContent = name;
    })
    .catch(() => {
      // Keep the account label if auth status cannot be refreshed temporarily.
    });
})();
