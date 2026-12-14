(() => {
  "use strict";
  const page = document.querySelector("[data-workspace]");
  const display = document.querySelector("#workspace-elapsed");
  if (!page || !display) return;

  const sessionId = page.dataset.sessionId || "";
  const hiddenInput = document.querySelector("#answer-elapsed-seconds");
  const baseElapsed = Math.max(0, Number.parseInt(page.dataset.elapsedSeconds || "0", 10) || 0);

  let accumulatedMs = baseElapsed * 1000;
  let segmentStartedAt = document.visibilityState === "hidden" ? null : Date.now();
  let lastSyncedSeconds = baseElapsed;
  let stopped = false;
  let interval = null;

  const pad = value => String(value).padStart(2, "0");

  function formatClock(seconds) {
    const safe = Math.max(0, Math.floor(seconds));
    const hours = Math.floor(safe / 3600);
    const minutes = Math.floor(safe / 60) % 60;
    return (hours ? pad(hours) + ":" : "") + pad(minutes) + ":" + pad(safe % 60);
  }

  function getElapsedSeconds() {
    const activeMs = segmentStartedAt !== null ? Math.max(0, Date.now() - segmentStartedAt) : 0;
    return Math.max(baseElapsed, Math.floor((accumulatedMs + activeMs) / 1000));
  }

  function foldSegment() {
    if (segmentStartedAt !== null) {
      accumulatedMs += Math.max(0, Date.now() - segmentStartedAt);
      segmentStartedAt = null;
    }
  }

  function render() {
    const seconds = getElapsedSeconds();
    display.textContent = formatClock(seconds);
    display.dateTime = "PT" + seconds + "S";
    if (hiddenInput) hiddenInput.value = String(seconds);
    return seconds;
  }

  function flush(useBeacon = false) {
    const seconds = getElapsedSeconds();
    if (!sessionId || seconds <= lastSyncedSeconds) {
      return Promise.resolve(seconds);
    }
    const previousSynced = lastSyncedSeconds;
    lastSyncedSeconds = seconds;
    const url = `/api/sessions/${encodeURIComponent(sessionId)}/elapsed`;
    const bodyText = JSON.stringify({ elapsed_seconds: seconds });

    if (useBeacon && typeof navigator !== "undefined" && typeof navigator.sendBeacon === "function") {
      try {
        const blob = new Blob([bodyText], { type: "application/json" });
        if (navigator.sendBeacon(url, blob)) {
          return Promise.resolve(seconds);
        }
      } catch (_) {
        /* Fall through to keepalive fetch below. */
      }
    }

    if (typeof window.fetch !== "function") {
      return Promise.resolve(seconds);
    }
    return window.fetch(url, {
      method: "POST",
      credentials: "same-origin",
      keepalive: Boolean(useBeacon),
      headers: { "Content-Type": "application/json" },
      body: bodyText,
    }).then((response) => {
      if (!response.ok) {
        lastSyncedSeconds = Math.min(lastSyncedSeconds, previousSynced);
      }
      return seconds;
    }).catch(() => {
      lastSyncedSeconds = Math.min(lastSyncedSeconds, previousSynced);
      return seconds;
    });
  }

  function tick() {
    const seconds = render();
    if (!stopped && seconds - lastSyncedSeconds >= 10) {
      void flush(false);
    }
  }

  function start() {
    if (stopped) return;
    window.clearInterval(interval);
    if (document.visibilityState !== "hidden" && segmentStartedAt === null) {
      segmentStartedAt = Date.now();
    }
    render();
    interval = window.setInterval(tick, 1000);
  }

  function stop() {
    stopped = true;
    foldSegment();
    window.clearInterval(interval);
    interval = null;
    render();
  }

  if (typeof document.addEventListener === "function") {
    document.addEventListener("visibilitychange", () => {
      if (stopped) return;
      if (document.visibilityState === "hidden") {
        foldSegment();
        render();
        void flush(true);
      } else if (segmentStartedAt === null) {
        segmentStartedAt = Date.now();
        render();
      }
    });
  }

  window.addEventListener("pageshow", () => {
    if (!stopped) start();
  });

  window.addEventListener("pagehide", () => {
    if (stopped) return;
    foldSegment();
    window.clearInterval(interval);
    interval = null;
    render();
    void flush(true);
  });

  window.InterviewWorkspaceTimer = Object.freeze({
    getElapsedSeconds,
    flush,
    stop,
    markSynced(seconds) {
      if (Number.isFinite(seconds) && seconds > lastSyncedSeconds) {
        lastSyncedSeconds = Math.floor(seconds);
      }
    },
  });

  start();
})();
