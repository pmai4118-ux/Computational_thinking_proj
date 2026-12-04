(() => {
  let isEn = typeof document !== "undefined" && document.documentElement && document.documentElement.lang === "en";
  const link = document.querySelector("[data-notification-link]");
  const badge = document.querySelector("[data-notification-count]");
  let unreadCount = 0;
  function renderUnread() {
    if (!link || !badge) return;
    link.setAttribute('aria-label', unreadCount
      ? (isEn ? `Notifications, ${unreadCount} unread` : `Thông báo, ${unreadCount} chưa đọc`)
      : (isEn ? 'Notifications' : 'Thông báo'));
  }
  document.addEventListener?.('ui:locale-changed', () => {
    isEn = document.documentElement.lang === 'en';
    renderUnread();
  });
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
        unreadCount = unread;
        badge.hidden = unread === 0;
        badge.textContent = unread > 99 ? "99+" : String(unread);
        renderUnread();
      })
      .catch(() => {
        badge.hidden = true;
      });
  }

  const ownerPill = document.querySelector("[data-session-owner-pill]");
  const ownerAvatar = document.querySelector("[data-session-owner-avatar]");
  const ownerTitle = document.querySelector("[data-session-owner-title]");
  const loginBtn = document.querySelector("[data-header-login-btn]");
  const sidebarLogout = document.querySelector("[data-sidebar-logout]");
  const sidebarAccount = document.querySelector("[data-sidebar-account]");
  const sidebarAccountLabel = document.querySelector("[data-sidebar-account-label]");
  const sidebarAccountIcon = document.querySelector("[data-sidebar-account-icon]");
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
      const authenticated = Boolean(data && data.authenticated);
      if (loginBtn) loginBtn.hidden = authenticated;
      if (sidebarLogout) sidebarLogout.hidden = !authenticated;
      if (sidebarAccount) {
        const label = authenticated
          ? (isEn ? "Personal profile" : "Hồ sơ cá nhân")
          : (isEn ? "Sign in" : "Đăng nhập");
        sidebarAccount.setAttribute("href", authenticated ? "/auth/account" : "/auth/login");
        sidebarAccount.setAttribute("title", label);
        sidebarAccount.setAttribute("aria-label", label);
        if (sidebarAccountLabel) sidebarAccountLabel.textContent = label;
        if (sidebarAccountIcon) sidebarAccountIcon.textContent = authenticated ? "account_circle" : "login";
      }
      if (!authenticated && typeof window !== "undefined" && window.location) {
        const currentPath = `${window.location.pathname}${window.location.search}`;
        window.location.assign(`/auth/login?next=${encodeURIComponent(currentPath)}`);
        return;
      }
      if (!authenticated || !data.display_name) return;
      const name = String(data.display_name).trim();
      const initial = String(data.initial || name.slice(0, 1)).toUpperCase();
      ownerPill.setAttribute("title", isEn ? `Account: ${name}` : `Tài khoản: ${name}`);
      ownerPill.setAttribute("aria-label", isEn ? `Account: ${name}` : `Tài khoản: ${name}`);
      ownerAvatar.textContent = initial;
      ownerAvatar.classList.add("is-user-initial");
      ownerTitle.textContent = name;
      const avatar = document.querySelector("[data-dash-avatar]");
      const profileName = document.querySelector("[data-dash-name]");
      if (avatar) avatar.textContent = initial;
      if (profileName) profileName.textContent = name;
    })
    .catch(() => {
      // Keep the account label if auth status cannot be refreshed temporarily.
    });
})();
