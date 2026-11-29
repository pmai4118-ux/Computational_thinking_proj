(() => {
  const link = document.querySelector("[data-notification-link]");
  const badge = document.querySelector("[data-notification-count]");
  if (!link || !badge) return;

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
})();
