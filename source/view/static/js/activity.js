/* Shared presentation of actual asynchronous work. Never simulates scores or progress. */
(() => {
  "use strict";
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const fmt = (key, params, fallback) => window.__I18N__?.t?.(key, params) ?? fallback;
  const controllers = new Set();
  const element = (tag, className, text) => {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined) item.textContent = text;
    return item;
  };

  function mount(id, statusElement) {
    const host = document.getElementById(id);
    if (!host) return null;
    let timer = null;
    let revealTimer = null;
    let startedAt = 0;
    let currentKind = null;
    const art = element("div", "activity-art");
    art.setAttribute("aria-hidden", "true");
    const core = element("span", "activity-core");
    const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [name, value] of Object.entries({
      class: "activity-core__icon", viewBox: "0 0 24 24", width: "24", height: "24",
      fill: "none", stroke: "currentColor", "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true", focusable: "false",
    })) icon.setAttribute(name, value);
    const sparkles = document.createElementNS("http://www.w3.org/2000/svg", "path");
    sparkles.setAttribute("d", "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3zM20 2v4m-2-2h4M4 17v4m-2-2h4");
    icon.append(sparkles);
    core.append(icon);
    art.append(
      element("span", "activity-orbit activity-orbit--outer"),
      element("span", "activity-orbit activity-orbit--inner"),
      core
    );
    const copy = element("div", "activity-copy");
    const eyebrow = element("span", "activity-eyebrow");
    const title = element("h2", "activity-title", localeText("Đang tải nội dung"));
    const description = element("p", "activity-description");
    const steps = element("div", "activity-steps");
    steps.append(
      element("span", "activity-step is-done", localeText("✓ Bài đã lưu")),
      element("span", "activity-step is-current", localeText("Đối chiếu rubric")),
      element("span", "activity-step", localeText("Kết quả"))
    );
    const meter = element("progress", "activity-meter");
    meter.setAttribute("aria-label", localeText("Tiến độ xử lý"));
    const footer = element("div", "activity-footer");
    const count = element("span", "activity-count");
    const elapsed = element("span", "activity-elapsed");
    const longWait = element("p", "activity-description activity-long-wait");
    longWait.hidden = true;
    elapsed.setAttribute("aria-hidden", "true");
    footer.append(count, elapsed);
    const skeleton = element("div", "activity-skeleton");
    skeleton.setAttribute("aria-hidden", "true");
    for (let index = 0; index < 3; index++) skeleton.append(element("span", "skeleton-line"));
    copy.append(eyebrow, title, description, steps, meter, footer, longWait, skeleton);
    host.replaceChildren(art, copy);
    host.classList.add("activity-card");
    host.setAttribute("role", "status");
    host.setAttribute("aria-live", "polite");
    host.hidden = true;

    function tick() {
      const seconds = Math.max(0, Math.floor((Date.now() - startedAt) / 1000));
      elapsed.textContent = seconds > 0 ? fmt('activity.waited', {seconds}, `Đã chờ ${seconds}s`) : "";
      host.classList.toggle("is-long-wait", seconds >= 20);
      longWait.hidden = seconds < 20 || currentKind !== "assessment";
      longWait.textContent = fmt('activity.long_wait', {}, 'Hệ thống vẫn đang xử lý. Bài đã lưu; bạn có thể quay lại trang này sau.');
    }

    function update(options = {}) {
      const kind = options.kind || currentKind || "loading";
      currentKind = kind;
      host.dataset.state = kind;
      const assessment = kind === "assessment";
      ['✓ Bài đã lưu', 'Đối chiếu rubric', 'Kết quả'].forEach((label, index) => {
        steps.children[index].textContent = localeText(label);
      });
      eyebrow.textContent = assessment ? localeText("Đang xử lý bài làm") : kind === "saving" ? localeText("Gửi câu trả lời") : localeText("Chuẩn bị nội dung");
      title.textContent = options.title || (assessment ? localeText("AI đang đối chiếu bài làm") : localeText("Đang tải nội dung"));
      description.textContent = options.description || (assessment ? localeText("Bài đã lưu. Bạn có thể quay lại trang này để xem kết quả.") : localeText("Chỉ một chút nữa, nội dung của bạn đang được chuẩn bị."));
      steps.hidden = !assessment;
      skeleton.hidden = options.skeleton === false;
      const total = Number(options.total);
      const completed = Number(options.completed);
      const measured = Number.isInteger(total) && total > 0 && Number.isInteger(completed) && completed >= 0 && completed <= total;
      if (measured) {
        meter.max = total;
        meter.value = completed;
        count.textContent = fmt('activity.progress', {completed, total}, `${completed}/${total} câu đã có kết quả`);
        meter.setAttribute("aria-label", fmt('activity.progress_aria', {completed, total}, `${completed} trên ${total} câu đã có kết quả`));
      } else {
        meter.removeAttribute("value");
        count.textContent = assessment ? localeText("Kết quả xuất hiện khi đối chiếu hoàn tất") : kind === "saving" ? localeText("Đang chờ xác nhận từ máy chủ") : localeText("Đang kết nối với máy chủ");
        meter.setAttribute("aria-label", localeText("Đang xử lý, chưa có số liệu tiến độ"));
      }
    }

    function start(options) {
      update(options);
      if (timer !== null || revealTimer !== null) return;
      startedAt = Date.now();
      tick();
      // Fast responses do not flash a loading card. No response is artificially delayed.
      revealTimer = window.setTimeout(() => {
        revealTimer = null;
        host.hidden = false;
        if (statusElement) statusElement.classList.add("activity-status-sr");
      }, 120);
      timer = window.setInterval(tick, 1000);
    }

    function stop() {
      if (timer !== null) window.clearInterval(timer);
      if (revealTimer !== null) window.clearTimeout(revealTimer);
      timer = null;
      revealTimer = null;
      host.hidden = true;
      host.classList.remove("is-long-wait");
      longWait.hidden = true;
      host.setAttribute("aria-busy", "false");
      if (statusElement) statusElement.classList.remove("activity-status-sr");
    }

    const controller = { start, update, stop };
    controllers.add(controller);
    return controller;
  }

  function buttonBusy(button, busy) {
    if (!button) return;
    button.disabled = busy;
    if (busy) button.setAttribute("aria-busy", "true");
    else button.removeAttribute("aria-busy");
  }

  function reveal(target) {
    if (!target || !target.classList) return;
    target.classList.remove("result-reveal");
    // Restart only on a genuine new result, never on progress polling.
    void target.offsetWidth;
    target.classList.add("result-reveal");
  }

  window.addEventListener("pagehide", () => controllers.forEach(controller => controller.stop()));
  window.InterviewActivity = Object.freeze({ mount, buttonBusy, reveal });
})();
