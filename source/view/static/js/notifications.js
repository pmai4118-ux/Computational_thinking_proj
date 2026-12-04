(() => {
  const links = Array.from(document.querySelectorAll("[data-notification-link]"));
  const badges = Array.from(document.querySelectorAll("[data-notification-count]"));
  if (links.length && badges.length) {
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
        for (const badge of badges) {
          badge.hidden = unread === 0;
          badge.textContent = unread > 99 ? "99+" : String(unread);
        }
        for (const link of links) {
          link.setAttribute(
            "aria-label",
            unread ? `Thông báo, ${unread} chưa đọc` : "Thông báo",
          );
        }
      })
      .catch(() => {
        for (const badge of badges) badge.hidden = true;
      });
  }

  const ownerPills = Array.from(document.querySelectorAll("[data-session-owner-pill]"));
  if (!ownerPills.length) return;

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
      for (const pill of ownerPills) {
        pill.setAttribute("title", `Tài khoản: ${name}`);
        pill.setAttribute("aria-label", `Tài khoản: ${name}`);
        const avatar = pill.querySelector("[data-session-owner-avatar]");
        const title = pill.querySelector("[data-session-owner-title]");
        if (avatar) {
          avatar.textContent = initial;
          avatar.classList.add("is-user-initial");
        }
        if (title) title.textContent = name;
      }
    })
    .catch(() => {
      // Keep fallback account label if auth status cannot be refreshed temporarily.
    });
})();
