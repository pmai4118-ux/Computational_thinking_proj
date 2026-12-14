(() => {
  "use strict";
  const t = (key, params) => window.__I18N__.t("repractice." + key, params);

  function addAction(host, sessionId, result, check) {
    if (!host || !result.answer_ref || !check.evidence?.length ||
        !["partial", "unmet"].includes(check.display_status)) return;
    const row = document.createElement("div");
    row.className = "action-row";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn--secondary btn--sm";
    button.textContent = t("start");
    button.setAttribute("aria-label", t("focus", { label: check.criterion_label }));
    const error = document.createElement("span");
    error.setAttribute("role", "alert");
    error.hidden = true;
    row.append(button, error);
    host.append(row);
    button.addEventListener("click", async () => {
      button.disabled = true;
      button.textContent = t("opening");
      error.hidden = true;
      try {
        const attempt = await window.InterviewApi.repracticeQuestion(result.question_ref.id, {
          session_id: sessionId,
          answer_id: result.answer_ref.id,
          revision: result.answer_ref.revision,
          evaluation_id: result.evaluation_id,
          evaluation_version: result.evaluation_version ?? result.version,
          criterion_id: check.criterion_id,
        });
        window.location.assign("/sessions/" + encodeURIComponent(attempt.session_id));
      } catch (cause) {
        error.textContent = t([403, 404, 409].includes(cause.status) ? "unavailable" : "error");
        error.hidden = false;
        button.disabled = false;
        button.textContent = t("start");
      }
    });
  }

  function showComparison(data) {
    const panel = document.querySelector("#repractice-comparison");
    if (!panel) return;
    const item = data.repractice;
    panel.hidden = !item;
    if (!item) return;
    const heading = document.createElement("h2");
    heading.className = "v2-mini-heading";
    heading.textContent = t("title", { label: item.label });
    const line = document.createElement("p");
    if (item.status === "ready") {
      line.textContent = t(item.improved ? "improved" : "compared", item);
    } else {
      line.textContent = t(item.status);
    }
    const link = document.createElement("a");
    link.className = "v2-inline-link";
    const params = new URLSearchParams({
      answer_id: item.source.answer_id, revision: item.source.revision, criterion: item.source.criterion_id,
    });
    link.href = "/sessions/" + encodeURIComponent(item.source.session_id) + "/review?" + params;
    link.textContent = t("source");
    panel.replaceChildren(heading, line, link);
  }
  window.InterviewRepractice = { addAction, showComparison };
})();
