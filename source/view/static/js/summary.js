(() => {
  "use strict";
  const fmt = (key, params, fallback) => window.__I18N__?.t(key, params) ?? fallback;
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const page = document.querySelector("[data-session-summary]");
  if (!page) return;
  const api = window.InterviewApi;
  const sessionId = page.dataset.sessionId;
  const statusBox = document.querySelector("#summary-status");
  const errorBox = document.querySelector("#summary-error");
  const content = document.querySelector("#summary-content");
  const activity = window.InterviewActivity?.mount("summary-activity", statusBox);
  const stateBadge = document.querySelector("#summary-state");
  const coverageCount = document.querySelector("#coverage-count");
  const coverageRatio = document.querySelector("#coverage-ratio");
  const unanswered = document.querySelector("#unanswered-categories");
  const unresolved = document.querySelector("#unresolved-categories");
  const unansweredCountEl = document.querySelector("#unanswered-count");
  const unresolvedCountEl = document.querySelector("#unresolved-count");
  const outcomesCountMeta = document.querySelector("#outcomes-count-meta");
  const toggleOutcomesBtn = document.querySelector("#toggle-outcomes-btn");
  const outcomesList = document.querySelector("#outcomes-list");
  const outcomesEmpty = document.querySelector("#outcomes-empty");
  const gapsList = document.querySelector("#gaps-list");
  const gapsEmpty = document.querySelector("#gaps-empty");
  let pollTimer = null;
  let loadingSummary = false;
  let refreshRequested = false;
  let previousCompletedCount = -1;
  let allDetailsExpanded = false;

  const categoryNames = {
    programming_knowledge: ui("phrase.5f8e689aee3e", "Kiến thức lập trình"),
    technical_case: ui("phrase.7aa50fe269f1", "Tình huống kỹ thuật"),
    algorithm_explanation: ui("phrase.84a90a07794f", "Giải thích thuật toán"),
    ai_code_review: ui("phrase.f3241951c7e7", "Đánh giá mã nguồn"),
  };
  const categoryIcons = {
    programming_knowledge: "code",
    technical_case: "database",
    algorithm_explanation: "memory",
    ai_code_review: "rate_review",
  };
  const stateNames = {
    completed: ui("phrase.14eefbabb79b", "Đã hoàn thành"),
    ended_early: localeText("Đã kết thúc sớm"),
    in_progress: ui("phrase.50e04c04042e", "Đang thực hiện"),
    expired: localeText("Đã hết hạn"),
  };
  const evaluationNames = {
    completed: localeText("Đã có kết quả"),
    pending: localeText("Đang chờ đánh giá"),
    processing: localeText("Đang đánh giá"),
    failed: localeText("Đánh giá thất bại"),
  };

  function node(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function iconSpan(symbolName, className = "material-symbols-outlined") {
    const span = node("span", className, symbolName);
    span.setAttribute("aria-hidden", "true");
    return span;
  }

  function appendValues(list, values) {
    list.replaceChildren();
    for (const value of values || []) {
      list.append(node("li", "", categoryNames[value] || value));
    }
    if (!values || values.length === 0) list.append(node("li", "", localeText("Không có")));
  }

  function buildCriterionLabelMap(observedGaps) {
    const labels = new Map();
    for (const gap of observedGaps || []) {
      if (gap.criterion_id && gap.criterion_label) {
        labels.set(gap.criterion_id, gap.criterion_label);
      }
    }
    return labels;
  }

  function updateToggleAllButton(hasDetails) {
    if (!toggleOutcomesBtn) return;
    toggleOutcomesBtn.hidden = !hasDetails;
    if (!hasDetails) return;
    const icon = iconSpan(allDetailsExpanded ? "unfold_less" : "unfold_more");
    const label = node("span", "", allDetailsExpanded ? localeText("Thu gọn tất cả") : ui("phrase.69bddcb49735", "Mở rộng tất cả"));
    toggleOutcomesBtn.replaceChildren(icon, label);
    toggleOutcomesBtn.setAttribute("aria-pressed", String(allDetailsExpanded));
  }

  function setCardDetailsExpanded(drawer, triggerBtn, expanded) {
    drawer.hidden = !expanded;
    triggerBtn.setAttribute("aria-expanded", String(expanded));
    const textEl = triggerBtn.querySelector("[data-toggle-label]");
    if (textEl) textEl.textContent = expanded ? "Thu gọn nhận xét" : "Xem nhận xét";
  }

  if (toggleOutcomesBtn && typeof toggleOutcomesBtn.addEventListener === "function") {
    toggleOutcomesBtn.addEventListener("click", () => {
      allDetailsExpanded = !allDetailsExpanded;
      if (outcomesList && typeof outcomesList.querySelectorAll === "function") {
        for (const card of outcomesList.querySelectorAll(".outcome-card")) {
          const drawer = card.querySelector(".outcome-details");
          const trigger = card.querySelector(".outcome-expand-btn");
          if (drawer && trigger) setCardDetailsExpanded(drawer, trigger, allDetailsExpanded);
        }
      }
      updateToggleAllButton(true);
    });
  }

  function renderOutcome(outcome, criterionLabels, detail, index, openAnswerIds) {
    const item = node("li", "outcome-card");
    item.dataset.evaluationState = outcome.evaluation_status;
    item.dataset.category = outcome.category || "";

    if (["pending", "processing"].includes(outcome.evaluation_status)) {
      const skeleton = node("div", "outcome-skeleton");
      skeleton.setAttribute("aria-hidden", "true");
      item.append(skeleton);
    }

    const mainRow = node("div", "outcome-card__main");
    const identity = node("div", "outcome-card__identity");
    const iconBox = node("div", "outcome-cat-icon");
    iconBox.setAttribute("aria-hidden", "true");
    iconBox.append(iconSpan(categoryIcons[outcome.category] || "quiz"));

    const summaryCol = node("div", "outcome-card__summary");
    const meta = node("div", "outcome-meta");

    meta.append(node("span", "outcome-chip outcome-chip--neutral", evaluationNames[outcome.evaluation_status] || localeText("Chưa có trạng thái đánh giá")));

    let scoreText;
    let scoreTone = "pending";
    if (outcome.total_score === null || outcome.total_score === undefined) {
      scoreText = outcome.evaluation_status === "completed" && outcome.unresolved_criteria_count > 0
        ? localeText("Chưa tính tổng điểm (còn tiêu chí chưa đủ bằng chứng).")
        : outcome.evaluation_status === "completed"
          ? localeText("Chưa có điểm tổng hợp trong dữ liệu phiên.")
          : localeText("Chưa có điểm vì câu trả lời chưa có kết quả đánh giá.");
    } else {
      scoreText = fmt("display.score", {score:outcome.total_score,max:outcome.maximum_score}, `${outcome.total_score} / ${outcome.maximum_score} điểm`);
      if (outcome.maximum_score && outcome.total_score === outcome.maximum_score) scoreTone = "full";
      else if (outcome.total_score === 0) scoreTone = "zero";
      else scoreTone = "partial";
    }
    const scorePill = node("span", `outcome-score-pill outcome-score-pill--${scoreTone}`);
    const scoreDot = node("span", "outcome-score-pill__dot");
    scoreDot.setAttribute("aria-hidden", "true");
    scorePill.append(scoreDot, node("span", "", scoreText));
    meta.append(scorePill);

    const questionTitle = categoryNames[outcome.category] || localeText("Câu trả lời kỹ thuật");
    const prefix = Number.isInteger(index) ? fmt("display.question", {n:index+1}, `Câu ${index + 1}: `) : "";
    const heading = node("h3", "", `${prefix}${questionTitle}`);
    summaryCol.append(heading, meta);
    let prompt = null;
    if (outcome.question_prompt) {
      prompt = node("details", "outcome-prompt");
      prompt.dataset.answerKey = `prompt:${outcome.question_ref.id}:${outcome.question_ref.version}`;
      prompt.open = Boolean(openAnswerIds?.has(prompt.dataset.answerKey));
      const promptBody = node("p", "", outcome.question_prompt);
      if (window.InterviewMarkdown) window.InterviewMarkdown.formatRichText(promptBody, outcome.question_prompt);
      prompt.append(node("summary", "", localeText("Đọc đề bài")), promptBody);

    }

    if (outcome.unresolved_criteria_count > 0) {
      summaryCol.append(node("p", "outcome-note-line", fmt("display.unresolved_count", {n:outcome.unresolved_criteria_count}, `${outcome.unresolved_criteria_count} tiêu chí chưa đủ bằng chứng.`)));
    }
    if (outcome.confirmed_gap_criterion_ids && outcome.confirmed_gap_criterion_ids.length) {
      const gapNames = outcome.confirmed_gap_criterion_ids.map(
        (criterionId) => criterionLabels.get(criterionId) || criterionId
      );
      summaryCol.append(node("p", "outcome-note-line", fmt("display.gaps", {names:gapNames.join(", ")}, `Điểm thiếu đã xác nhận: ${gapNames.join(", ")}`)));
    }
    if (outcome.evaluation_status === "failed") {
      summaryCol.append(node("p", "outcome-note-line", outcome.failure_message || localeText("Chưa thể hoàn tất đánh giá. Câu trả lời vẫn được lưu.")));
    }

    identity.append(iconBox, summaryCol);
    mainRow.append(identity);

    const hasFindings = Boolean(detail && detail.findings && detail.findings.length);
    let drawer = null;
    let controls = null;
    if (hasFindings) {
      controls = node("div", "outcome-card__controls");
      const expandBtn = node("button", "outcome-expand-btn");
      expandBtn.type = "button";
      const labelSpan = node("span", "", allDetailsExpanded ? "Thu gọn nhận xét" : "Xem nhận xét");
      labelSpan.dataset.toggleLabel = "";
      expandBtn.append(labelSpan, iconSpan("expand_more"));
      expandBtn.setAttribute("aria-expanded", String(allDetailsExpanded));

      drawer = node("div", "outcome-details");
      drawer.hidden = !allDetailsExpanded;
      const metCount = detail.findings.filter((f) => f.status === "met").length;
      const head = node("div", "outcome-details__head");
      head.append(
        node("span", "", fmt("display.met_count", {n:metCount,total:detail.findings.length}, `${metCount}/${detail.findings.length} tiêu chí đạt`))
      );
      drawer.append(head);

      const findingsList = node("ul", "outcome-findings-list");
      for (const finding of detail.findings) {
        const li = node("li", "outcome-finding-item");
        li.dataset.status = finding.status || "unresolved";
        const iconName = finding.status === "met"
          ? "check_circle"
          : finding.status === "unmet"
            ? "cancel"
            : "remove_circle";
        li.append(iconSpan(iconName, "material-symbols-outlined outcome-finding-icon"));

        const bodyWrap = node("div", "");
        const label = finding.status === "met" ? localeText("Đạt") : finding.status === "unmet" ? localeText("Cần cải thiện") : ui("phrase.c0dfaa1034f3", "Chưa đủ căn cứ");
        bodyWrap.append(node("strong", "", `${finding.criterion_label}: ${label}. `));
        if (window.InterviewMarkdown) {
          const expSpan = node("span", "");
          window.InterviewMarkdown.formatInline(expSpan, finding.explanation || "");
          bodyWrap.append(expSpan);
        } else {
          bodyWrap.append(document.createTextNode(finding.explanation || ""));
        }
        if (finding.translation_originals) {
          const original = node('details', 'feedback-original');
          original.append(node('summary', '', window.__I18N__?.t('content.original') || 'Xem nguyên bản'));
          for (const text of Object.values(finding.translation_originals)) original.append(node('p', '', text));
          bodyWrap.append(original);
        }
        const evidence = (finding.evidence || []).map((ev) => ev.quote || ev.observation).filter(Boolean);
        if (evidence.length) {
          bodyWrap.append(node("span", "outcome-finding-evidence", fmt("display.evidence", {text:evidence.join("; ")}, `Căn cứ: ${evidence.join("; ")}`)));
        }
        li.append(bodyWrap);
        findingsList.append(li);
      }
      drawer.append(findingsList);

      expandBtn.addEventListener("click", () => {
        const nextState = Boolean(drawer.hidden);
        setCardDetailsExpanded(drawer, expandBtn, nextState);
      });

      controls.append(expandBtn);

    }

    item.append(mainRow);
    if (prompt) item.append(prompt);
    if (controls) item.append(controls, drawer);
    if (outcome.question_code) {
      const reference = node("details", "outcome-prompt");
      reference.dataset.answerKey = `reference:${outcome.question_ref.id}:${outcome.question_ref.version}`;
      reference.open = Boolean(openAnswerIds?.has(reference.dataset.answerKey));
      reference.append(node("summary", "", localeText("Mã tham chiếu")), node("pre", "code-block", outcome.question_code));
      if (prompt) prompt.append(reference);
      else item.append(reference);
    }
    if (outcome.answer_text !== null && outcome.answer_text !== undefined) {
      const details = node("details", "outcome-saved-answer");
      const answerKey = outcome.answer_ref ? `${outcome.answer_ref.id}:${outcome.answer_ref.revision}` : "";
      if (answerKey) {
        details.dataset.answerKey = answerKey;
        if (openAnswerIds && openAnswerIds.has(answerKey)) details.open = true;
      }
      details.append(node("summary", "", ui("phrase.fee50c4328b7", "Bài đã nộp")));
      const answerDocument = node("div", "answer-source answer-document", outcome.answer_text);
      if (window.InterviewAnswerDocument) window.InterviewAnswerDocument.render(answerDocument, outcome.answer_text);
      details.append(answerDocument);
      item.append(details);
    }


    const actions = node("div", "outcome-card__actions action-row");
    if (outcome.evaluation_status === "failed" && outcome.retryable && outcome.answer_ref) {
      const retry = node("button", "btn btn--secondary", ui("phrase.5fe4dbf4b4ce", "Thử đánh giá lại"));
      retry.type = "button";
      retry.addEventListener("click", async () => {
        retry.disabled = true;
        window.InterviewActivity?.buttonBusy(retry, true);
        activity?.start({ kind: "assessment", title: localeText("AI đang chấm lại bài đã lưu"), description: localeText("Giữ nguyên câu trả lời gốc và đối chiếu lại theo rubric của câu hỏi.") });
        statusBox.hidden = false;
        statusBox.textContent = localeText("Đang thử chấm lại từ câu trả lời đã lưu…");
        try {
          await api.evaluateAnswer(sessionId, outcome.answer_ref.id, outcome.answer_ref.revision);
          await loadSummary(true);
        } catch (error) {
          errorBox.textContent = `${error.message || localeText("Chưa thể đánh giá lại.")} Bài trả lời vẫn được lưu.`;
          errorBox.hidden = false;
          retry.disabled = false;
        } finally {
          window.InterviewActivity?.buttonBusy(retry, false);
        }
      });
      actions.append(retry);
    }
    if (outcome.answer_ref && outcome.answer_ref.id) {
      const review = node("a", "outcome-review-link", localeText("Xem chi tiết và căn cứ →"));
      const reviewUrl = new URL(`/sessions/${encodeURIComponent(sessionId)}/review`, window.location.origin);
      reviewUrl.searchParams.set("answer_id", outcome.answer_ref.id);
      reviewUrl.searchParams.set("revision", String(outcome.answer_ref.revision));
      review.href = reviewUrl.toString();
      actions.append(review);
    }
    if (outcome.category === "technical_case" && outcome.evaluation_status === "completed" && outcome.answer_ref && outcome.answer_ref.id) {
      const replayForm = node("form", "");
      replayForm.method = "post";
      replayForm.action = `/sessions/${encodeURIComponent(sessionId)}/answers/${encodeURIComponent(outcome.answer_ref.id)}/replay/start?revision=${encodeURIComponent(String(outcome.answer_ref.revision))}`;
      const replayBtn = node("button", "btn btn--secondary", localeText("Tua lại Decision Replay"));
      replayBtn.type = "submit";
      replayForm.append(replayBtn);
      actions.append(replayForm);
    }
    if (outcome.confirmed_gap_criterion_ids && outcome.confirmed_gap_criterion_ids.length) {
      const exercise = node("a", "btn btn--secondary", localeText("Bài luyện liên quan"));
      exercise.href = `/sessions/${encodeURIComponent(sessionId)}/exercises?skill_id=${encodeURIComponent(outcome.skill_id || "")}`;
      actions.append(exercise);
    }
    if (actions.childElementCount) item.append(actions);
    return item;
  }

  function renderGap(gap) {
    const item = node("li", "gap-card");
    item.append(node("h3", "", gap.criterion_label || gap.skill_label || localeText("Điểm cần luyện")));
    if (gap.skill_label) item.append(node("p", "", fmt("display.skill", {text:gap.skill_label}, `Kỹ năng: ${gap.skill_label}`)));
    item.append(node("p", "", gap.reason || localeText("Chưa có mô tả chi tiết cho điểm thiếu này.")));
    const link = node("a", "btn btn--secondary", localeText("Tìm bài tập cho kỹ năng này"));
    link.href = `/sessions/${encodeURIComponent(sessionId)}/exercises?skill_id=${encodeURIComponent(gap.skill_id || "")}`;
    item.append(link);
    return item;
  }

  function renderReplayBanner(data) {
    const banner = document.querySelector("#summary-replay-banner");
    const textEl = document.querySelector("#summary-replay-text");
    const actionsEl = document.querySelector("#summary-replay-actions");
    if (!banner || !textEl || !actionsEl) return;
    const caseOutcome = (data.outcomes || []).find((item) => item.category === "technical_case");
    if (!caseOutcome) {
      banner.hidden = true;
      return;
    }
    banner.hidden = false;
    actionsEl.replaceChildren();
    const totalQ = Number(data.total_question_count || 0);
    const answeredQ = (data.outcomes || []).filter((item) => item.answer_ref && item.answer_ref.id).length;
    const sessionFullyAnswered = totalQ > 0 && answeredQ >= totalQ;

    if (!sessionFullyAnswered) {
      textEl.textContent = fmt('display.replay_incomplete', {total:totalQ,answered:answeredQ}, `Cần hoàn tất đủ ${totalQ}/${totalQ} câu của phiên (hiện mới nộp ${answeredQ}/${totalQ}) để mở Decision Replay cho câu Tình huống kỹ thuật.`);
      return;
    }
    if (!caseOutcome.answer_ref || !caseOutcome.answer_ref.id) {
      textEl.textContent = localeText("Chưa có bài trả lời đã lưu cho câu Tình huống kỹ thuật.");
      return;
    }
    if (caseOutcome.evaluation_status === "pending" || caseOutcome.evaluation_status === "processing") {
      textEl.textContent = localeText("Câu Tình huống kỹ thuật đang được AI đối chiếu rubric. Nút mở Decision Replay sẽ kích hoạt ngay sau khi chấm xong.");
      return;
    }
    if (caseOutcome.evaluation_status === "failed") {
      textEl.textContent = localeText("Câu Tình huống kỹ thuật chưa chấm xong do lỗi tạm thời. Hãy bấm 'Thử đánh giá lại' ở thẻ câu bên dưới trước khi mở Decision Replay.");
      return;
    }
    textEl.textContent = localeText("Xem mô phỏng từng bước từ chính bài làm gốc, tua lại rẽ nhánh thử giải pháp khác và đối chiếu bất biến (không làm thay đổi điểm phiên thi).");
    const form = node("form", "");
    form.method = "post";
    form.action = `/sessions/${encodeURIComponent(sessionId)}/answers/${encodeURIComponent(caseOutcome.answer_ref.id)}/replay/start?revision=${encodeURIComponent(String(caseOutcome.answer_ref.revision))}`;
    const btn = node("button", "btn btn--primary", localeText("Mở Decision Replay từ bài làm"));
    btn.type = "submit";
    form.append(btn);
    actionsEl.append(form);
  }

  function renderSessionFindings(data) {
    const section = document.querySelector("#summary-findings");
    if (!section) return;
    const report = data.report;
    section.hidden = !report;
    if (!report) return;
    const findings = (report.details || []).flatMap((item) => item.findings || []);
    const groups = [
      ["#summary-strengths", report.overview?.strengths || [], localeText("Chưa có điểm mạnh được xác nhận trong kết quả hiện có.")],
      ["#summary-improvements", report.overview?.gaps || [], localeText("Chưa có điểm cần cải thiện được xác nhận trong kết quả hiện có.")],
      ["#summary-unresolved", findings.filter((item) => item.status === "insufficient_evidence"), ""],
    ];
    for (const [selector, items, emptyText] of groups) {
      const host = document.querySelector(selector);
      if (!host) continue;
      const count = document.querySelector(`${selector}-count`);
      if (count) count.textContent = `${items.length} nhận xét`;
      const openFindings = new Set(Array.from(host.querySelectorAll('details[data-finding-key][open]'), item => item.dataset.findingKey));
      host.replaceChildren();
      if (!items.length && emptyText) host.append(node("p", "finding-empty", emptyText));
      const list = node("ul", "finding-list");
      items.forEach((finding, index) => {
        const row = node("li", "session-finding");
        const disclosure = node("details", "session-finding-disclosure");
        disclosure.dataset.findingKey = `${finding.answer_ref?.id || ""}:${finding.answer_ref?.revision || ""}:${finding.criterion_id || index}`;
        disclosure.open = openFindings.has(disclosure.dataset.findingKey);
        const title = node("summary", "");
        title.append(node("h3", "", finding.criterion_label));
        const body = node("div", "session-finding-body");
        body.append(node("p", "", finding.unresolved_reason || finding.explanation));
        disclosure.append(title, body);
        row.append(disclosure);
        if (finding.answer_ref?.id) {
          const questionIndex = (data.outcomes || []).findIndex((item) =>
            item.answer_ref?.id === finding.answer_ref.id && item.answer_ref?.revision === finding.answer_ref.revision);
          const link = node("a", "finding-source", questionIndex >= 0 ? fmt("display.view_question", {n:questionIndex+1}, `Xem căn cứ ở câu ${questionIndex + 1}`) : localeText("Xem căn cứ trong bài đã nộp"));
          const url = new URL(`/sessions/${encodeURIComponent(sessionId)}/review`, window.location.origin);
          url.searchParams.set("answer_id", finding.answer_ref.id);
          url.searchParams.set("revision", String(finding.answer_ref.revision));
          url.searchParams.set("criterion", finding.criterion_id);
          link.href = url.toString();
          body.append(link);
        }
        list.append(row);
      });
      if (items.length) host.append(list);

    }
    const unresolvedSection = document.querySelector("#summary-unresolved-section");
    if (unresolvedSection) unresolvedSection.hidden = !findings.some((item) => item.status === "insufficient_evidence");
  }

  function renderSummary(data) {
    const report = data.report;
    const headings = [
      ["#coverage-heading", "Tổng quan"],
      ["#outcomes-heading", localeText("Chi tiết từng câu")],
      ["#gaps-heading", ui("phrase.b121478ffa77", "Ôn tập tiếp theo")],
    ];
    for (const [selector, title] of headings) {
      const heading = document.querySelector(selector);
      if (heading) heading.textContent = title;
    }
    stateBadge.textContent = stateNames[data.state] || data.state;
    coverageCount.textContent = fmt("display.results_count", {n:data.completed_question_count,total:data.total_question_count}, `Có kết quả ${data.completed_question_count} / ${data.total_question_count} câu`);
    if (coverageRatio) {
      const ratio = data.total_question_count > 0
        ? Math.round((data.completed_question_count / data.total_question_count) * 100)
        : 0;
      coverageRatio.textContent = fmt("display.coverage", {n:ratio}, `(${ratio}% phản hồi đã có kết quả)`);
    }
    if (unansweredCountEl) {
      unansweredCountEl.textContent = fmt("display.questions", {n:(data.unanswered_categories || []).length}, `${(data.unanswered_categories || []).length} câu`);
    }
    if (unresolvedCountEl) {
      unresolvedCountEl.textContent = fmt("display.questions", {n:(data.unresolved_categories || []).length}, `${(data.unresolved_categories || []).length} câu`);
    }
    appendValues(unanswered, data.unanswered_categories);
    appendValues(unresolved, data.unresolved_categories);

    const overviewHost = document.querySelector(".coverage-card");
    if (overviewHost) {
      const previous = overviewHost.querySelector("[data-report-overview]");
      if (previous) previous.remove();
      if (report && report.overview) {
        const section = node("div", "");
        section.dataset.reportOverview = "";
        section.append(node("p", "overview-scope-note", report.overview.scope_note));
        overviewHost.append(section);
      }
    }

    renderSessionFindings(data);

    const openAnswerIds = new Set();
    const walkOpenDetails = (root) => {
      for (const child of (root && root.children) || []) {
        if ((child.tagName === "DETAILS" || child.tag === "details") && child.open && child.dataset && child.dataset.answerKey) {
          openAnswerIds.add(child.dataset.answerKey);
        }
        walkOpenDetails(child);
      }
    };
    walkOpenDetails(outcomesList);

    const criterionLabels = buildCriterionLabelMap(data.observed_gaps);
    renderReplayBanner(data);
    outcomesList.replaceChildren();
    let hasAnyDetails = false;
    const outcomes = data.outcomes || [];
    outcomes.forEach((outcome, index) => {
      const detail = (report && report.details || []).find((item) =>
        item.question_ref.id === outcome.question_ref.id && item.question_ref.version === outcome.question_ref.version);
      if (detail && detail.findings && detail.findings.length) hasAnyDetails = true;
      outcomesList.append(renderOutcome(outcome, criterionLabels, detail, index, openAnswerIds));
    });
    if (outcomesCountMeta) {
      outcomesCountMeta.textContent = outcomes.length ? fmt("display.session_questions", {n:outcomes.length}, `(${outcomes.length} câu trong phiên)`) : "";
    }
    updateToggleAllButton(hasAnyDetails);
    outcomesEmpty.hidden = Boolean(outcomes.length);

    gapsList.replaceChildren();
    if (report && report.proposals && report.proposals.length) {
      for (const proposal of report.proposals) {
        const item = node("li", "gap-card");
        item.append(node("h3", "", fmt("display.priority", {n:proposal.priority,text:proposal.finding.criterion_label}, `Ưu tiên ${proposal.priority}: ${proposal.finding.criterion_label}`)));
        item.append(node("p", "", fmt("display.evidence", {text:proposal.finding.explanation}, `Căn cứ: ${proposal.finding.explanation}`)));
        item.append(node("p", "", proposal.priority_reason));
        item.append(node("p", "", fmt("display.goal", {text:proposal.goal}, `Mục tiêu: ${proposal.goal}`)));
        item.append(node("p", "", proposal.exercise_titles.length
          ? fmt('display.exercise_order', {titles:proposal.exercise_titles.join(' → '), duration:proposal.estimated_minutes ? fmt('display.estimated_duration', {minutes:proposal.estimated_minutes}, '') : ''}, '')
          : proposal.note));
        if (proposal.exercise_titles.length) item.append(node("p", "", proposal.note));
        const link = node("a", "btn btn--secondary", localeText("Xem bài luyện phù hợp"));
        link.href = `/sessions/${encodeURIComponent(sessionId)}/exercises`;
        item.append(link);
        gapsList.append(item);
      }
    } else {
      for (const gap of data.observed_gaps || []) gapsList.append(renderGap(gap));
    }
    gapsEmpty.hidden = gapsList.childElementCount > 0;

    content.hidden = false;
    const pending = report && report.status === "assessing";
    statusBox.hidden = !pending;
    if (pending) {
      activity?.start({ kind: "assessment", title: localeText("AI đang đối chiếu phiên phỏng vấn"), description: localeText("Bài làm đã lưu. Kết quả từng câu sẽ xuất hiện ngay khi đối chiếu hoàn tất; bạn có thể quay lại trang này bất cứ lúc nào."), completed: report.overview.evaluated_count, total: report.overview.answered_count, skeleton: false });
      statusBox.replaceChildren(document.createTextNode(
        fmt('display.assessing_session', {completed:report.overview.evaluated_count,total:report.overview.answered_count}, '')
      ));
      const progress = node("progress", "");
      progress.max = report.overview.answered_count;
      progress.value = report.overview.evaluated_count;
      progress.setAttribute("aria-label", localeText("Số câu đã chấm trên số câu đã lưu"));
      statusBox.append(progress);
    }
    if (!pending) {
      activity?.stop();
      if (previousCompletedCount !== data.completed_question_count) window.InterviewActivity?.reveal(content);
    }
    previousCompletedCount = data.completed_question_count;
    if (report && report.status === "partial_failure") {
      errorBox.textContent = report.message || localeText("Một số câu chưa chấm được. Hãy thử lại từ bài đã lưu.");
      errorBox.hidden = false;
    }
  }

  async function loadSummary(background = false) {
    if (loadingSummary) { refreshRequested = true; return; }
    loadingSummary = true;
    window.clearTimeout(pollTimer);
    pollTimer = null;
    if (!background && content.hidden) {
      statusBox.hidden = false;
      statusBox.textContent = ui("phrase.1077a48e7ca4", "Đang tải kết quả và độ phủ phiên…");
      activity?.start({ kind: "loading", title: localeText("Đang mở tổng kết của bạn"), description: localeText("Đọc các câu trả lời đã lưu và kết quả hiện có của phiên.") });
    }
    errorBox.hidden = true;
    try {
      const payload = await api.getSessionSummary(sessionId);
      renderSummary(payload);
      if (payload.state !== "expired" && (payload.outcomes || []).some(
        (item) => item.evaluation_status === "pending" || item.evaluation_status === "processing"
      )) {
        pollTimer = window.setTimeout(() => loadSummary(true), 5000);
      }
    } catch (error) {
      activity?.stop();
      statusBox.hidden = true;
      const missingSummaryRoute = error.status === 404 && error.code === "HTTP_ERROR";
      const message = missingSummaryRoute
        ? localeText("Máy chủ hiện chưa cung cấp giao diện tổng kết phiên. Phiên vẫn được giữ nguyên. Bạn có thể mở bài tập hoặc thử tải lại sau.")
        : `${error.message || localeText("Chưa tải được tổng kết.")} ${error.recoveryAction || localeText("Phiên vẫn được giữ nguyên.")}`;
      errorBox.textContent = message;
      errorBox.hidden = false;
      const canRetry = error.status !== 403 && error.code !== "SESSION_FORBIDDEN";
      if (canRetry) {
        const retry = node("button", "btn btn--secondary", localeText("Tải lại tổng kết"));
        retry.type = "button";
        retry.addEventListener("click", () => loadSummary(false));
        errorBox.replaceChildren(document.createTextNode(`${message} `), retry);
      }
      if (background) pollTimer = window.setTimeout(() => loadSummary(true), 10000);
      else errorBox.focus();
    } finally {
      loadingSummary = false;
      if (refreshRequested) { refreshRequested = false; loadSummary(true); }
    }
  }

  if (typeof window.addEventListener === "function") window.addEventListener("pagehide", () => {
    window.clearTimeout(pollTimer);
    activity?.stop();
  });
  document.addEventListener?.('ui:locale-changed', () => {
    for (const labels of [categoryNames, stateNames, evaluationNames]) {
      for (const key of Object.keys(labels)) labels[key] = localeText(labels[key]);
    }
    loadSummary(true);
  });
  loadSummary(false);
})();
