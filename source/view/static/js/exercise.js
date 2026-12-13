(() => {
  "use strict";
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;
  const localeText = (text) => window.__I18N__?.tr?.(text) ?? text;

  const page = document.querySelector("[data-exercise-page]");
  if (!page) return;
  const api = window.InterviewApi;
  const sessionId = page.dataset.sessionId;
  const exerciseId = page.dataset.exerciseId;
  const skillId = page.dataset.skillId;
  const statusBox = document.querySelector("#exercise-status");
  const errorBox = document.querySelector("#exercise-error");
  const content = document.querySelector("#exercise-content");
  const message = document.querySelector("#exercise-message");
  const list = document.querySelector("#exercise-list");
  const footerCta = document.querySelector("#exercise-footer-cta");
  const empty = document.querySelector("#exercise-empty");
  const emptyReason = document.querySelector("#exercise-empty-reason");
  const activity = window.InterviewActivity?.mount("exercise-activity", statusBox);

  const skillLabels = {
    "skill.programming.code_semantics": "Ngữ nghĩa mã nguồn & ngôn ngữ lập trình",
    "skill.backend.data_consistency": "Nhất quán dữ liệu & giao dịch Backend",
    "skill.algorithms.correctness_and_complexity": "Tính đúng đắn & độ phức tạp thuật toán",
    "skill.engineering.code_review_and_verification": "Đánh giá mã nguồn & kiểm chứng",
  };
  const exerciseTitles = {
    "exercise.programming.mutable_defaults_and_binding": "Tách trạng thái mặc định & biến tự do trong closure",
    "exercise.backend.atomic_transaction_locking": "Khóa giao dịch nguyên tử cấp dòng trong CSDL",
    "exercise.backend.rollback_invariant_test": "Kiểm thử bảo toàn bất biến khi rollback đồng thời",
    "exercise.algorithms.loop_invariant_and_complexity": "Chứng minh bất biến vòng lặp & độ phức tạp",
    "exercise.engineering.security_and_boundary_review": "Phản biện tham số hóa SQL & kiểm thử biên",
  };

  function node(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function formatSkillLabel(id) {
    if (!id) return "Kỹ năng kỹ thuật";
    if (skillLabels[id]) return localeText(skillLabels[id]);
    if (String(id).startsWith("skill.")) return "Kỹ năng Backend liên quan";
    return id;
  }

  function formatPrereqLabel(id) {
    return exerciseTitles[id] || id;
  }

  function safeExternalUrl(value) {
    try {
      const parsed = new URL(value, window.location.href);
      return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
    } catch (_error) {
      return null;
    }
  }

  function buildPrereqSection(values, emptyText) {
    const section = node("section", "exercise-card__section");
    section.append(node("h3", "", `${localeText("Kiến thức cần xem trước")}:`));
    const listNode = node("ul", "exercise-prereq-list");
    if (values && values.length) {
      for (const value of values) {
        const entry = node("li", "exercise-prereq-chip", formatPrereqLabel(value));
        listNode.append(entry);
      }
    } else {
      listNode.append(node("li", "exercise-prereq-empty text-muted", emptyText));
    }
    section.append(listNode);
    return section;
  }

  function ensureFilterResetLink(container) {
    const existing = container.querySelector("[data-reset-exercise-filter]");
    if (existing) existing.remove();
    if (!exerciseId && !skillId) return;
    const resetLink = node("a", "btn btn--secondary", localeText("Xem toàn bộ bài tập của phiên"));
    resetLink.href = `/sessions/${encodeURIComponent(sessionId)}/exercises`;
    resetLink.setAttribute("data-reset-exercise-filter", "true");
    container.append(resetLink);
  }

  function renderNumberedInstructions(container, rawText) {
    const lines = String(rawText || "")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    const numberedLines = lines.filter((line) => /^\d+[.)]\s+/.test(line));
    if (numberedLines.length >= 2 && numberedLines.length === lines.length) {
      const ol = node("ol", "v2-exercise-steps");
      for (const line of numberedLines) {
        const cleaned = line.replace(/^\d+[.)]\s+/, "");
        const stepItem = node("li", "", cleaned);
        if (window.InterviewMarkdown) window.InterviewMarkdown.formatInline(stepItem, cleaned);
        ol.append(stepItem);
      }
      container.append(ol);
      return;
    }
    const instrPara = node("p", "", rawText);
    if (window.InterviewMarkdown) window.InterviewMarkdown.formatRichText(instrPara, rawText);
    container.append(instrPara);
  }

  async function loadExerciseDetail(item, button, detail) {
    button.disabled = true;
    window.InterviewActivity?.buttonBusy(button, true);
    button.textContent = localeText("Đang tải hướng dẫn…");
    errorBox.hidden = true;
    try {
      const data = await api.getExercise(item.exercise_id, item.version);
      if (data.exercise_id !== item.exercise_id || data.version !== item.version) {
        throw new Error("Nội dung bài tập không khớp phiên bản đã đề xuất.");
      }
      detail.replaceChildren();
      detail.append(node("h3", "v2-mini-heading", localeText("Hướng dẫn thực hiện từng bước")));
      renderNumberedInstructions(detail, data.instructions);
      if (data.observable_outcome) {
        detail.append(node("h3", "v2-mini-heading", localeText("Kết quả cần tự kiểm chứng")));
        const outPara = node("p", "", data.observable_outcome);
        if (window.InterviewMarkdown) window.InterviewMarkdown.formatRichText(outPara, data.observable_outcome);
        detail.append(outPara);
      }
      detail.hidden = false;
      button.hidden = true;
    } catch (error) {
      errorBox.textContent = [error.message || "Không tải được hướng dẫn bài tập.", error.recoveryAction].filter(Boolean).join(" ");
      errorBox.hidden = false;
      errorBox.focus();
      button.textContent = localeText("Thử tải lại hướng dẫn");
      button.disabled = false;
    } finally {
      window.InterviewActivity?.buttonBusy(button, false);
    }
  }

  function groupRecommendations(recommendations) {
    const groups = new Map();
    for (const item of recommendations || []) {
      const key = `${item.exercise_id}@${item.version}`;
      let group = groups.get(key);
      if (!group) {
        group = {
          primary: item,
          items: [],
          skillIds: [],
          reasons: [],
          reasonKeys: new Set(),
        };
        groups.set(key, group);
      }
      group.items.push(item);
      for (const skill of item.related_skill_ids || []) {
        if (!group.skillIds.includes(skill)) group.skillIds.push(skill);
      }
      const gap = item.matched_gap || {};
      const label = gap.criterion_label || gap.skill_label || "Điểm thiếu đã xác nhận";
      const detailText = gap.reason || item.recommendation_reason || "Liên quan tới tiêu chí chưa đạt trong phiên.";
      const reasonText = `${label}: ${detailText}`;
      const reasonKey = String(gap.answer_ref?.revision) + "|" + `${gap.criterion_id || ""}|${(gap.answer_ref && gap.answer_ref.id) || ""}|${reasonText}`;
      if (!group.reasonKeys.has(reasonKey)) {
        group.reasonKeys.add(reasonKey);
        group.reasons.push(reasonText);
      }
    }
    return Array.from(groups.values());
  }

  function renderExercise(group, groupIndex, summary) {
    const item = group.primary;
    const cardClass = groupIndex === 0
      ? "card exercise-card v2-exercise-card v2-exercise-card--featured"
      : "card exercise-card v2-exercise-card";
    const card = node("article", cardClass);

    // 1. Reason box AT THE TOP of each exercise card (Figma D07)
    const gapSection = node("section", "exercise-card__reason v2-reason-box");
    const reasonHeading = window.__I18N__?.getLocale?.() === "en"
      ? "Why this exercise fits your answer"
      : group.reasons.length > 1
      ? `Vì sao bài này phù hợp (gom ${group.reasons.length} tiêu chí còn thiếu trong phiên):`
      : "Vì sao bài này phù hợp với điểm thiếu đã quan sát:";
    gapSection.append(node("h3", "v2-reason-heading", reasonHeading));
    const reasonList = node("ul", "exercise-card__reasons");
    const reasonItems = group.reasons.length
      ? group.reasons
      : ["Liên quan tới tiêu chí chưa đạt trong phiên."];
    for (const reasonText of reasonItems) {
      reasonList.append(node("li", "", reasonText));
    }
    gapSection.append(reasonList);
    const choices = node("div","retry-actions");
    if (group.items.length === 1 && exerciseId) {
      const gap = item.matched_gap;
      summary().then(data=>{
        const detail=data.report?.details.find(d=>d.answer_ref?.id===gap.answer_ref.id &&
          d.answer_ref.revision===gap.answer_ref.revision);
        const finding=detail?.findings.find(f=>f.criterion_id===gap.criterion_id && f.evaluation_id===gap.evaluation_id);
        const excerpt=finding?.evidence.find(e=>e.quote && e.start_offset>=0 &&
          [...detail.answer_text].slice(e.start_offset,e.end_offset).join("")===e.quote);
        if (excerpt) reasonList.after(node("blockquote","retry-copy",excerpt.quote));
      }).catch(()=>{}); // The reviewed exercise remains usable without the optional excerpt.
    }
    if (group.items.length > 1) choices.append(node("strong","",ui("retry.select")));
    for (const option of group.items) {
      const gap = option.matched_gap;
      if (!gap?.answer_ref) continue;
      if (group.items.length === 1) {
        const original = window.Repractice.answer(sessionId, gap);
        choices.append(original,window.Repractice.retry(sessionId, gap, option));
      } else {
        const choose = node("a","btn btn--secondary",gap.criterion_label);
        choose.dataset.answer = gap.answer_ref.id;
        choose.dataset.revision = String(gap.answer_ref.revision);
        choose.href = window.Repractice.exerciseUrl(sessionId,gap,option.exercise_id,option.version);
        choices.append(choose);
      }
    }
    if (group.items.length > 1 && api.getSessionSummary) {
      summary().then(data => {
        for (const option of choices.querySelectorAll("a")) {
          const index = data.report?.details.findIndex(d => d.answer_ref?.id === option.dataset.answer &&
            String(d.answer_ref.revision) === option.dataset.revision);
          if (index >= 0) option.textContent = ui("retry.question") + " " + (index+1) + " · " + option.textContent;
        }
      }).catch(() => {}); // Exact answer references remain in the links.
    }
    gapSection.append(choices);
    card.append(gapSection);

    // 2. Top metadata row: Skill chips + Estimated duration on left, License source on right
    const source = item.source || {};
    const sourceTitle = source.title || source.source_id || "Tài liệu tham khảo đã kiểm duyệt";
    const isEnglish = window.__I18N__?.getLocale?.() === "en";
    const topMeta = node("div", "exercise-meta exercise-card__top");
    const skillBadges = node("div", "exercise-card__badges");
    for (const skill of group.skillIds) {
      skillBadges.append(node("span", "exercise-skill-badge", formatSkillLabel(skill)));
    }
    skillBadges.append(node(
      "span",
      "exercise-duration-chip",
      item.estimated_duration_minutes == null
        ? "Thời lượng ước tính: chưa ghi nhận"
        : isEnglish ? `~${item.estimated_duration_minutes} min (estimate)` : `~${item.estimated_duration_minutes} phút (ước tính)`
    ));
    topMeta.append(skillBadges);
    topMeta.append(node(
      "span",
      "v2-source-inline",
      `${isEnglish ? "Source" : "Nguồn"} · ${sourceTitle}${source.license_spdx ? ` · ${source.license_spdx}` : ""}`
    ));
    card.append(topMeta);

    // 3. Exercise Title & Summary / Steps
    card.append(node("h2", "exercise-card__title", item.title));
    const summaryBlock = node("p", "exercise-card__summary", item.summary);
    if (window.InterviewMarkdown) window.InterviewMarkdown.formatRichText(summaryBlock, item.summary);
    card.append(summaryBlock);

    const detail = node("div", "exercise-card__detail");
    detail.hidden = true;
    card.append(detail);

    // 4. Footer: Prerequisites on left, secondary actions on right
    const foot = node("div", "v2-exercise-foot");
    foot.append(buildPrereqSection(item.prerequisite_ids, localeText("Không yêu cầu bài tiên quyết.")));

    const actionsRow = node("div", "action-row v2-exercise-actions");
    const detailButton = node("button", "btn btn--secondary", localeText("Xem hướng dẫn thực hiện"));
    detailButton.type = "button";
    detailButton.addEventListener("click", () => loadExerciseDetail(item, detailButton, detail));
    actionsRow.append(detailButton);
    if (exerciseId && group.items.length === 1) loadExerciseDetail(item,detailButton,detail);

    const sourceUrl = source.url ? safeExternalUrl(source.url) : null;
    if (sourceUrl) {
      const link = node("a", "btn btn--secondary", localeText("Mở tài liệu nguồn"));
      link.href = sourceUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      actionsRow.append(link);
    }

    foot.append(actionsRow);
    card.append(foot);

    if (source.required_notice) {
      const sourceSection = node("footer", "exercise-card__source");
      sourceSection.append(node("p", "form-hint", source.required_notice));
      card.append(sourceSection);
    }

    return card;
  }

  function renderRecommendations(data) {
    message.textContent = data.message || "";
    list.replaceChildren();
    let recommendations = data.recommendations || [];
    if (exerciseId) recommendations = recommendations.filter((item) => item.exercise_id === exerciseId);
    if (skillId) recommendations = recommendations.filter((item) => (item.related_skill_ids || []).includes(skillId));

    const query = new URLSearchParams(location.search);
    if (query.has("version")) recommendations = recommendations.filter(i=>String(i.version)===query.get("version"));
    const keys = ["answer_id","revision","criterion_id","evaluation_id"];
    if (keys.some(k=>query.has(k))) {
      recommendations = recommendations.filter(i=>{
        const match=window.Repractice.params(i.matched_gap);
        return keys.every(k=>String(match[k])===query.get(k));
      });
      if (!recommendations.length && query.get("answer_id") && /^[1-9]\d*$/.test(query.get("revision"))) {
        const original = {answer_ref:{id:query.get("answer_id"), revision:query.get("revision")},
          criterion_id:query.get("criterion_id"), evaluation_id:query.get("evaluation_id")};
        empty.append(window.Repractice.answer(sessionId,original,true));
      }
    }
    const grouped = groupRecommendations(recommendations);
    let report;
    const summary = () => report ??= api.getSessionSummary(sessionId);
    grouped.forEach((group, idx) => list.append(renderExercise(group, idx,summary)));
    const noMatches = grouped.length === 0;
    empty.hidden = !noMatches;
    list.hidden = noMatches;
    if (footerCta) footerCta.hidden = noMatches;
    message.hidden = noMatches || !data.message;
    if (noMatches && data.unmatched_skill_ids && data.unmatched_skill_ids.length) {
      emptyReason.textContent = `Chưa tìm thấy bài đã duyệt cho kỹ năng: ${data.unmatched_skill_ids.map(formatSkillLabel).join(", ")}. Không tạo bài thay thế tự động.`;
    } else if (noMatches && skillId) {
      emptyReason.textContent = "Chưa có bài tập phù hợp với kỹ năng đã chọn trong phiên này. Bạn có thể mở toàn bộ bài tập của phiên.";
    } else if (noMatches && exerciseId) {
      emptyReason.textContent = "Chưa tìm thấy bài tập đã chọn trong danh sách đề xuất của phiên này. Bạn có thể mở toàn bộ bài tập của phiên.";
    } else if (noMatches) {
      emptyReason.textContent = data.message || "Chưa có bài tập phù hợp với điểm thiếu đã xác nhận trong phiên.";
    }
    ensureFilterResetLink(noMatches ? empty : content);
    activity?.stop();
    content.hidden = false;
    window.InterviewActivity?.reveal(content);
    statusBox.hidden = true;
  }

  async function loadRecommendations() {
    activity?.start({ kind: "loading", title: "Đang chuẩn bị hướng dẫn ôn tập", description: "Tìm học liệu có nguồn gắn với điểm thiếu đã được xác nhận trong phiên." });
    statusBox.hidden = false;
    statusBox.textContent = ui("phrase.134374f6e6a4", "Đang tải đề xuất từ phiên…");
    errorBox.hidden = true;
    content.hidden = true;
    try {
      const payload = await api.getExerciseRecommendations(sessionId);
      renderRecommendations(payload);
    } catch (error) {
      activity?.stop();
      statusBox.hidden = true;
      const canRetry = error.status !== 403 && error.code !== "SESSION_FORBIDDEN";
      const errMsg = `${error.message || "Không thể tải danh sách bài ôn lúc này."} ${error.recoveryAction || "Kết quả phiên phỏng vấn và căn cứ của bạn vẫn được lưu nguyên vẹn."}`;
      errorBox.replaceChildren();
      errorBox.append(node("h2", "", "Không thể tải danh sách bài ôn lúc này"));
      errorBox.append(node("p", "", errMsg));
      const errActions = node("div", "action-row");
      if (canRetry) {
        const retry = node("button", "btn btn--primary", localeText("Thử tải lại"));
        retry.type = "button";
        retry.addEventListener("click", loadRecommendations);
        errActions.append(retry);
      }
      const backSummary = node("a", "btn btn--secondary", localeText("Về tổng kết phiên"));
      backSummary.href = `/sessions/${encodeURIComponent(sessionId)}/summary`;
      errActions.append(backSummary);
      errorBox.append(errActions);
      errorBox.hidden = false;
      errorBox.focus();
    }
  }

  document.addEventListener("ui:locale-changed",loadRecommendations);
  loadRecommendations();
})();
