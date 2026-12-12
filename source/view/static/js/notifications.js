(() => {
  let isEn =
    typeof document !== "undefined" &&
    Boolean(document.documentElement) &&
    document.documentElement.lang === "en";
  const queryAll = (sel) =>
    typeof document.querySelectorAll === "function"
      ? Array.from(document.querySelectorAll(sel))
      : [document.querySelector?.(sel)].filter(Boolean);

  const links = queryAll("[data-notification-link]");
  const badges = queryAll("[data-notification-count]");
  const fallbackAvatar = document.querySelector?.("[data-session-owner-avatar]");
  const fallbackTitle = document.querySelector?.("[data-session-owner-title]");
  let unreadCount = 0;
  let currentAccountName = "";
  let isAuthenticated = null;

  function safeClientNextPath(pathname, search) {
    if (
      typeof pathname !== "string" ||
      !pathname.startsWith("/") ||
      pathname.startsWith("//") ||
      pathname.includes("\\")
    ) {
      return null;
    }
    const norm = pathname.length > 1 ? pathname.replace(/\/+$/, "") || "/" : pathname;
    if (
      norm === "/api" ||
      norm.startsWith("/api/") ||
      norm === "/auth" ||
      norm === "/auth/login" ||
      norm.startsWith("/auth/login/") ||
      norm === "/auth/register" ||
      norm.startsWith("/auth/register/") ||
      norm === "/auth/logout" ||
      norm.startsWith("/auth/logout/") ||
      norm === "/auth/me" ||
      norm.startsWith("/auth/me/") ||
      norm === "/notifications/unread-count"
    ) {
      return null;
    }
    if (norm === "/auth/account" || norm.startsWith("/auth/account/")) {
      return "/auth/account";
    }
    if (typeof window !== "undefined" && window.InterviewApi && typeof window.InterviewApi.normalizeUiNextPath === "function") {
      return window.InterviewApi.normalizeUiNextPath(pathname, search || "");
    }
    return `${pathname}${search || ""}`;
  }

  function isPublicUiPath(pathname) {
    if (typeof pathname !== "string" || !pathname.startsWith("/")) return false;
    const norm = pathname.length > 1 ? pathname.replace(/\/+$/, "") || "/" : pathname;
    return (
      norm === "/" ||
      norm === "/question-bank" ||
      norm === "/auth/login" ||
      norm.startsWith("/auth/login/") ||
      norm === "/auth/register" ||
      norm.startsWith("/auth/register/") ||
      norm === "/auth/logout" ||
      norm.startsWith("/auth/logout/")
    );
  }

  const TEXT_INPUT_TYPES = new Set([
    "",
    "text",
    "search",
    "email",
    "url",
    "tel",
    "password",
    "number",
  ]);

  function findEditorById(id) {
    if (typeof document === "undefined" || !document) return null;
    if (typeof document.getElementById === "function") {
      const found = document.getElementById(id);
      if (found) return found;
    }
    if (typeof document.querySelector === "function") {
      return document.querySelector(`#${id}`);
    }
    return null;
  }

  function hasActiveUnsavedEditor() {
    if (typeof document === "undefined" || !document) return false;
    const active = document.activeElement;
    if (active && !active.readOnly && !active.disabled && typeof active.tagName === "string") {
      const tag = active.tagName.toUpperCase();
      if (tag === "TEXTAREA" || active.isContentEditable) return true;
      if (tag === "INPUT") {
        const inputType = typeof active.type === "string" ? active.type.toLowerCase() : "text";
        if (TEXT_INPUT_TYPES.has(inputType)) return true;
      }
    }
    for (const id of ["jd-raw-text", "answer-text", "answer-code"]) {
      const el = findEditorById(id);
      if (el && typeof el.value === "string" && el.value.trim().length > 0) {
        return true;
      }
    }
    return false;
  }

  function renderDemoTooltips() {
    for (const chip of queryAll("[data-demo-tooltip-vi]")) {
      const tip = isEn
        ? chip.getAttribute?.("data-demo-tooltip-en")
        : chip.getAttribute?.("data-demo-tooltip-vi");
      if (tip) chip.setAttribute("title", tip);
    }
  }

  function renderUnread() {
    for (const link of links) {
      link.setAttribute(
        "aria-label",
        unreadCount
          ? isEn
            ? `Notifications, ${unreadCount} unread`
            : `Thông báo, ${unreadCount} chưa đọc`
          : isEn
            ? "Notifications"
            : "Thông báo",
      );
    }
  }

  function renderAccountLabels() {
    const sidebarAccount = document.querySelector?.("[data-sidebar-account]");
    const sidebarAccountLabel = document.querySelector?.("[data-sidebar-account-label]");
    if (sidebarAccount && isAuthenticated !== null) {
      const label = isAuthenticated
        ? isEn
          ? "Personal profile"
          : "Hồ sơ cá nhân"
        : isEn
          ? "Sign in"
          : "Đăng nhập";
      sidebarAccount.setAttribute("title", label);
      sidebarAccount.setAttribute("aria-label", label);
      if (sidebarAccountLabel) sidebarAccountLabel.textContent = label;
    }
    if (currentAccountName) {
      const accountLabel = isEn
        ? `Account: ${currentAccountName}`
        : `Tài khoản: ${currentAccountName}`;
      for (const pill of queryAll("[data-session-owner-pill]")) {
        pill.setAttribute("title", accountLabel);
        pill.setAttribute("aria-label", accountLabel);
        const titleNode =
          (typeof pill.querySelector === "function" &&
            pill.querySelector("[data-session-owner-title]")) ||
          fallbackTitle;
        if (titleNode) titleNode.textContent = currentAccountName;
      }
      for (const titleNode of queryAll("[data-session-owner-title]")) {
        titleNode.textContent = currentAccountName;
      }
      const dashName = document.querySelector?.("[data-dash-name]");
      if (dashName) dashName.textContent = currentAccountName;
    } else if (isAuthenticated === false) {
      const signInLabel = isEn ? "Sign in" : "Đăng nhập";
      for (const pill of queryAll("[data-session-owner-pill]")) {
        pill.setAttribute("title", signInLabel);
        pill.setAttribute("aria-label", signInLabel);
        const titleNode =
          (typeof pill.querySelector === "function" &&
            pill.querySelector("[data-session-owner-title]")) ||
          fallbackTitle;
        if (titleNode) titleNode.textContent = signInLabel;
      }
      for (const titleNode of queryAll("[data-session-owner-title]")) {
        titleNode.textContent = signInLabel;
      }
    } else {
      const defaultLabel = isEn ? "Account" : "Tài khoản";
      for (const pill of queryAll("[data-session-owner-pill]")) {
        pill.setAttribute("aria-label", defaultLabel);
      }
      if (
        fallbackTitle &&
        (fallbackTitle.textContent === "Tài khoản" || fallbackTitle.textContent === "Account")
      ) {
        fallbackTitle.textContent = defaultLabel;
      }
    }
  }

  document.addEventListener?.("ui:locale-changed", () => {
    isEn = Boolean(document.documentElement) && document.documentElement.lang === "en";
    renderUnread();
    renderAccountLabels();
    renderDemoTooltips();
  });

  if (links.length && badges.length && typeof fetch === "function") {
    fetch("/notifications/unread-count", {
      headers: { Accept: "application/json" },
      cache: "no-store",
    })
      .then(async (response) => {
        const payload = await response.json().catch(() => null);
        if (response.status === 401) {
          for (const badge of badges) badge.hidden = true;
          if (
            payload &&
            payload.login_url &&
            typeof window !== "undefined" &&
            window.location &&
            typeof window.location.assign === "function"
          ) {
            const pathname = typeof window.location.pathname === "string" ? window.location.pathname : "";
            const search = typeof window.location.search === "string" ? window.location.search : "";
            if (!isPublicUiPath(pathname) && !hasActiveUnsavedEditor()) {
              const uiPath = safeClientNextPath(pathname, search);
              window.location.assign(
                uiPath ? `/auth/login?next=${encodeURIComponent(uiPath)}` : payload.login_url
              );
            }
          }
        }
        if (!response.ok) throw new Error("Notification count is unavailable.");
        return payload;
      })
      .then(({ count }) => {
        const unread = Number.isInteger(count) && count > 0 ? count : 0;
        unreadCount = unread;
        for (const badge of badges) {
          badge.hidden = unread === 0;
          badge.textContent = unread > 99 ? "99+" : String(unread);
        }
        renderUnread();
      })
      .catch(() => {
        for (const badge of badges) badge.hidden = true;
      });
  }

  const ownerPills = queryAll("[data-session-owner-pill]");
  const loginBtn = document.querySelector?.("[data-header-login-btn]");
  const sidebarLogout = document.querySelector?.("[data-sidebar-logout]");
  const sidebarAccount = document.querySelector?.("[data-sidebar-account]");
  const sidebarAccountLabel = document.querySelector?.("[data-sidebar-account-label]");
  const sidebarAccountIcon = document.querySelector?.("[data-sidebar-account-icon]");
  if (!ownerPills.length || typeof fetch !== "function") return;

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
      isAuthenticated = authenticated;
      if (loginBtn) loginBtn.hidden = authenticated;
      if (sidebarLogout) sidebarLogout.hidden = !authenticated;
      if (sidebarAccount) {
        const label = authenticated
          ? isEn
            ? "Personal profile"
            : "Hồ sơ cá nhân"
          : isEn
            ? "Sign in"
            : "Đăng nhập";
        sidebarAccount.setAttribute("href", authenticated ? "/auth/account" : "/auth/login");
        sidebarAccount.setAttribute("title", label);
        sidebarAccount.setAttribute("aria-label", label);
        if (sidebarAccountLabel) sidebarAccountLabel.textContent = label;
        if (sidebarAccountIcon) {
          sidebarAccountIcon.textContent = authenticated ? "account_circle" : "login";
        }
      }
      if (!authenticated) {
        currentAccountName = "";
        const signInLabel = isEn ? "Sign in" : "Đăng nhập";
        const pathname =
          typeof window !== "undefined" && window.location && typeof window.location.pathname === "string"
            ? window.location.pathname
            : "";
        const search =
          typeof window !== "undefined" && window.location && typeof window.location.search === "string"
            ? window.location.search
            : "";
        const uiPath = pathname ? safeClientNextPath(pathname, search) : null;
        const loginHref = uiPath ? `/auth/login?next=${encodeURIComponent(uiPath)}` : "/auth/login";
        for (const pill of ownerPills) {
          pill.setAttribute("title", signInLabel);
          pill.setAttribute("aria-label", signInLabel);
          if (typeof pill.tagName === "string" && pill.tagName.toUpperCase() === "A") {
            pill.setAttribute("href", loginHref);
          }
          const avatar =
            (typeof pill.querySelector === "function" &&
              pill.querySelector("[data-session-owner-avatar]")) ||
            fallbackAvatar;
          const title =
            (typeof pill.querySelector === "function" &&
              pill.querySelector("[data-session-owner-title]")) ||
            fallbackTitle;
          if (avatar) {
            avatar.classList?.remove?.("is-user-initial");
            if (typeof avatar.textContent === "string" && avatar.textContent.trim()) {
              avatar.textContent = "?";
            }
          }
          if (title) title.textContent = signInLabel;
        }
        if (
          typeof window !== "undefined" &&
          window.location &&
          typeof window.location.assign === "function" &&
          !isPublicUiPath(pathname) &&
          !hasActiveUnsavedEditor()
        ) {
          window.location.assign(loginHref);
        }
        return;
      }
      if (!authenticated || !data.display_name) return;
      const name = String(data.display_name).trim();
      const initial = String(data.initial || name.slice(0, 1)).toUpperCase();
      currentAccountName = name;
      const accountLabel = isEn ? `Account: ${name}` : `Tài khoản: ${name}`;
      for (const pill of ownerPills) {
        pill.setAttribute("title", accountLabel);
        pill.setAttribute("aria-label", accountLabel);
        const avatar =
          (typeof pill.querySelector === "function" &&
            pill.querySelector("[data-session-owner-avatar]")) ||
          fallbackAvatar;
        const title =
          (typeof pill.querySelector === "function" &&
            pill.querySelector("[data-session-owner-title]")) ||
          fallbackTitle;
        if (avatar) {
          avatar.textContent = initial;
          avatar.classList?.add?.("is-user-initial");
        }
        if (title) title.textContent = name;
      }
      const dashAvatar = document.querySelector?.("[data-dash-avatar]");
      const dashName = document.querySelector?.("[data-dash-name]");
      if (dashAvatar) dashAvatar.textContent = initial;
      if (dashName) dashName.textContent = name;
    })
    .catch(() => {
      // Keep fallback account label if auth status cannot be refreshed temporarily.
    });
})();
