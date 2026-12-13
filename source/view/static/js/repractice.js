(() => {
  "use strict";
  const t = key => window.__I18N__.t("retry." + key);
  const api = window.InterviewApi;
  const make = (tag, text, cls = "") => {
    const el = document.createElement(tag);
    el.textContent = text;
    el.className = cls;
    if (tag === "button") el.type = "button";
    return el;
  };
  function link(label, url, primary = false) {
    const el = make("a", t(label), "btn " + (primary ? "btn--primary" : "btn--secondary"));
    el.href = url;
    return el;
  }
  function params(f) {
    return {answer_id:f.answer_ref.id, revision:f.answer_ref.revision,
            criterion_id:f.criterion_id, evaluation_id:f.evaluation_id};
  }
  function exerciseUrl(sid, finding, id, version) {
    const query = new URLSearchParams({exercise_id:id,...params(finding)});
    if (version) query.set("version",version);
    return "/sessions/" + encodeURIComponent(sid) + "/exercises?" + query;
  }
  function answer(sid, finding, primary = false) {
    return link("answer", "/sessions/" + encodeURIComponent(sid) + "/review?" +
      new URLSearchParams(params(finding)), primary);
  }
  function retry(sid, finding, exercise) {
    const host = make("div","","retry-control");
    const button = make("button",t("open"),"btn btn--primary");
    const message = make("div","","retry-message");
    message.setAttribute("role","status");
    const query = new URLSearchParams({criterion_id:finding.criterion_id, evaluation_id:finding.evaluation_id});
    if (exercise) {
      query.set("exercise_id",exercise.exercise_id);
      query.set("exercise_version",exercise.version);
    }
    host.append(button,message);
    let pending;
    function failed(error) {
      button.disabled = false;
      button.hidden = false;
      const stale = error.status && error.status < 500;
      if (stale) pending = null;
      message.replaceChildren(make("span", t(stale ? "stale" : "error")));
      if (stale) message.append(link("choose","/question-bank"));
    }
    async function submit(options) {
      button.disabled = true;
      message.replaceChildren();
      pending ??= {
        request_id:crypto.randomUUID?.() ?? crypto.getRandomValues(new Uint32Array(4)).join("-"), criterion_id:finding.criterion_id,
        mode:options.comparison_eligible ? "same_version" : "updated_independent",
        source_evaluation_ref:options.source_evaluation_ref, exercise_ref:options.exercise_ref,
        expected_question_ref:options.expected_question_ref, expected_rubric_ref:options.expected_rubric_ref,
      };
      try {
        const result = await api.retryQuestion(sid, finding.answer_ref, pending);
        location.assign(result.redirect_url);
      } catch(error) { failed(error); }
    }
    button.onclick = async () => {
      if (pending) return submit();
      button.disabled = true;
      try {
        const opt = await api.retryOptions(sid,finding.answer_ref,query);
        if (opt.state === "resume") return location.assign(opt.resume_url);
        if (opt.state === "same_version") return submit(opt);
        if (opt.state !== "updated_available") {
          message.replaceChildren(make("span",t("none")),link("choose","/question-bank"));
          return;
        }
        button.hidden = true;
        const heading = make("h3",t("changed"));
        heading.tabIndex = -1;
        const confirm = make("button",t("confirm"),"btn btn--primary");
        const cancel = make("button",t("cancel"),"btn btn--secondary");
        message.replaceChildren(heading,confirm,cancel);
        heading.focus();
        heading.scrollIntoView({block:"nearest",behavior:"instant"});
        cancel.onclick = () => {
          message.replaceChildren();
          button.hidden = button.disabled = false;
          button.focus();
        };
        confirm.onclick = () => {button.hidden=false; submit(opt);};
      } catch(error) { failed(error); }
    };
    return host;
  }
  function focus(sid, report, host) {
    const f = report.focus;
    const metrics = document.getElementById("practice-totals");
    metrics.replaceChildren(make("b", t("criteria")));
    for (const key of ["met","unmet","unresolved","waiting","failed"]) {
      if (!f[key] && ["waiting","failed"].includes(key)) continue;
      const cell = make("span", t(key));
      cell.prepend(make("strong",String(f[key])));
      metrics.append(cell);
    }
    host.replaceChildren();
    host.hidden = f.kind === "none";
    if (document.querySelector("[data-session-summary][data-compare]") && !host.hidden && !f.waiting && !f.failed) {
      api.comparison(sid).then(pair => {
        if (pair.state !== "ready") return;
        const row = pair.criteria[0], tr = key => window.__I18N__.t("compare." + key);
        const open = make("a",tr("open"),"btn btn--primary");
        open.href = pair.url;
        const copy = make("div","","retry-copy");
        copy.append(make("small",tr(row.result)),make("h2",row.label));
        host.hidden = false;
        if (host.contains(document.activeElement)) host.append(open);
        else host.replaceChildren(copy,open);
      }).catch(() => { /* Keep the original summary actions available. */ });
    }
    if (host.hidden) return false;
    if (!f.finding) {
      host.append(link("choose","/question-bank",true));
      return true;
    }
    const finding = f.finding;
    const copy = make("div","","retry-copy");
    copy.append(make("small",t(finding.status === "insufficient_evidence" ? "unresolved" : "focus")
      + " · " + t("question") + " " + f.question_number),
      make("h2",finding.criterion_label));
    const raw = report.details.find(d=>d.answer_ref?.id===finding.answer_ref.id &&
        d.answer_ref.revision===finding.answer_ref.revision)?.answer_text;
    const evidence = finding.evidence.find(e => e.quote && raw &&
      e.start_offset >= 0 && [...raw].slice(e.start_offset,e.end_offset).join("") === e.quote);
    if (evidence) copy.append(make("blockquote",evidence.quote));
    copy.append(make("p",finding.unresolved_reason || finding.translation_originals?.explanation || finding.explanation));
    if (finding.target_description) copy.append(make("p",finding.target_description,"text-secondary"));
    const actions = make("div","","action-row");
    if (f.kind === "review") actions.append(link("review",exerciseUrl(sid,finding,f.exercise_id),true));
    if (f.kind === "retry") actions.append(retry(sid,finding));
    actions.append(answer(sid,finding,f.kind==="answer"));
    host.append(copy,actions);
    return true;
  }
  for (const host of document.querySelectorAll("[data-repeat]")) {
    const d = host.dataset;
    host.append(retry(d.repeat,{answer_ref:{id:d.answer,revision:Number(d.revision)},
      evaluation_id:d.evaluation,criterion_id:d.criterion}));
  }
  window.Repractice = {focus, link, answer, retry, exerciseUrl, params};
})();
