(() => {
  "use strict";
  const page = document.querySelector("[data-workspace]");
  const display = document.querySelector("#workspace-elapsed");
  if (!page || !display) return;
  const key = "interview-started:" + page.dataset.sessionId;
  let started = Date.parse(page.dataset.startedAt);
  try {
    if (!Number.isFinite(started)) started = Number(sessionStorage.getItem(key)) || Date.now();
    sessionStorage.setItem(key, String(started));
  } catch (_) {
    if (!Number.isFinite(started)) started = Date.now();
  }
  function tick() {
    const seconds = Math.max(0, Math.floor((Date.now() - started) / 1000));
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor(seconds / 60) % 60;
    const pad = value => String(value).padStart(2, "0");
    display.textContent = (hours ? pad(hours) + ":" : "") + pad(minutes) + ":" + pad(seconds % 60);
    display.dateTime = "PT" + seconds + "S";
  }
  let interval;
  function start() {
    window.clearInterval(interval);
    tick();
    interval = window.setInterval(tick, 1000);
  }
  start();
  window.addEventListener("pageshow", start);
  window.addEventListener("pagehide", () => window.clearInterval(interval));
})();
