(() => {
  "use strict";
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const API_PREFIX = "/api";
  const encode = (value) => encodeURIComponent(String(value));
  const authHooks = new Set();

  function encodeSegment(seg) {
    return encodeURIComponent(String(seg)).replace(/%2E/gi, ".").replace(/%5F/gi, "_").replace(/%2D/gi, "-");
  }

  function normalizeUiNextPath(path, query = "") {
    if (typeof path !== "string" || !path) {
      return "/dashboard";
    }
    let rawPath = path;
    let rawQuery = typeof query === "string" ? query.replace(/^\?/, "") : "";
    const qIdx = rawPath.indexOf("?");
    if (qIdx !== -1 && !rawQuery) {
      rawQuery = rawPath.slice(qIdx + 1);
      rawPath = rawPath.slice(0, qIdx);
    }
    if (
      !rawPath.startsWith("/")
      || rawPath.startsWith("//")
      || rawPath.includes("\\")
      || /[\r\n]/.test(rawPath)
      || /[\r\n]/.test(rawQuery)
    ) {
      return "/dashboard";
    }

    const norm = rawPath.length > 1 ? rawPath.replace(/\/+$/, "") || "/" : rawPath;

    if (norm === "/learning-path") return "/dashboard";
    if (norm === "/api" || norm.startsWith("/api/")) {
      if (norm.startsWith("/api/sessions/")) {
        const parts = norm.slice("/api/sessions/".length).split("/").filter(Boolean);
        if (parts.length > 0) {
          const sid = encodeSegment(parts[0]);
          const sub = parts[1] || "";
          if (sub === "summary") return `/sessions/${sid}/summary`;
          if (sub === "exercises") return `/sessions/${sid}/exercises`;
          if (
            sub === "answers"
            && parts.length >= 4
            && ["evaluate", "evaluations", "follow-up", "replay"].includes(parts[3])
          ) {
            return `/sessions/${sid}/review?answer_id=${encodeURIComponent(parts[2])}`;
          }
          return `/sessions/${sid}`;
        }
        return "/setup";
      }
      if (norm === "/api/sessions") return "/setup";
      if (norm === "/api/questions" || norm.startsWith("/api/questions/")) return "/question-bank";
      if (norm === "/api/jd-analyses" || norm.startsWith("/api/jd-analyses/")) return "/jd";
      if (norm.startsWith("/api/replays/runs/")) {
        const rest = norm.slice("/api/replays/runs/".length).replace(/^\/+|\/+$/g, "");
        const runId = rest ? rest.split("/", 1)[0] : "";
        return runId ? `/replays/runs/${encodeSegment(runId)}` : "/replays";
      }
      if (norm === "/api/replays" || norm.startsWith("/api/replays/")) return "/replays";
      if (norm === "/api/profile" || norm.startsWith("/api/profile/")) return "/profile";
      return "/dashboard";
    }

    if (norm === "/auth" || norm.startsWith("/auth/")) {
      if (norm === "/auth/account") {
        return rawQuery ? `/auth/account?${rawQuery}` : "/auth/account";
      }
      if (norm.startsWith("/auth/account/")) {
        return "/auth/account";
      }
      return "/dashboard";
    }

    if (norm.startsWith("/notifications/")) {
      return "/notifications";
    }

    if (norm === "/jd/analyze") return "/jd";
    if (norm === "/setup/start") return "/setup";

    if (norm.startsWith("/sessions/")) {
      const parts = norm.slice("/sessions/".length).split("/").filter(Boolean);
      if (parts.length >= 4 && parts[1] === "answers") {
        const sid = encodeSegment(parts[0]);
        const tail = parts[3];
        if (tail === "evaluate" || (parts.length >= 5 && tail === "replay" && parts[4] === "start")) {
          return `/sessions/${sid}/review?answer_id=${encodeURIComponent(parts[2])}`;
        }
      }
      if (parts.length === 2 && ["answers", "end", "next", "draft"].includes(parts[1])) {
        return `/sessions/${encodeSegment(parts[0])}`;
      }
    }

    if (norm.startsWith("/replays/")) {
      const parts = norm.slice("/replays/".length).split("/").filter(Boolean);
      if (
        (parts.length === 2 && parts[1] === "start")
        || (parts.length === 3 && parts[0] === "cases" && parts[2] === "start")
      ) {
        return "/replays";
      }
      if (parts.length >= 3 && parts[0] === "runs") {
        return `/replays/runs/${encodeSegment(parts[1])}`;
      }
    }

    return rawQuery ? `${rawPath}?${rawQuery}` : rawPath;
  }

  function sanitizeNextPath(candidate) {
    if (
      typeof candidate !== "string"
      || !candidate.startsWith("/")
      || candidate.startsWith("//")
      || candidate.includes("\\")
      || /[\r\n]/.test(candidate)
    ) {
      return null;
    }
    const qIdx = candidate.indexOf("?");
    const rawPath = qIdx === -1 ? candidate : candidate.slice(0, qIdx);
    const norm = rawPath.length > 1 ? rawPath.replace(/\/+$/, "") || "/" : rawPath;
    if (
      norm === "/api"
      || norm.startsWith("/api/")
      || norm === "/auth"
      || norm === "/auth/login"
      || norm.startsWith("/auth/login/")
      || norm === "/auth/register"
      || norm.startsWith("/auth/register/")
      || norm === "/auth/logout"
      || norm.startsWith("/auth/logout/")
      || norm === "/auth/me"
      || norm.startsWith("/auth/me/")
      || norm === "/notifications/unread-count"
    ) {
      return null;
    }
    return normalizeUiNextPath(candidate);
  }

  function resolveClientLoginUrl(serverLoginUrl) {
    if (typeof window !== "undefined" && window && window.location && typeof window.location.pathname === "string") {
      const search = typeof window.location.search === "string" ? window.location.search : "";
      const uiNext = sanitizeNextPath(`${window.location.pathname}${search}`);
      if (uiNext) {
        return `/auth/login?next=${encodeURIComponent(uiNext)}`;
      }
    }
    if (typeof serverLoginUrl === "string" && serverLoginUrl) {
      const qIndex = serverLoginUrl.indexOf("?");
      if (qIndex !== -1) {
        const prefix = serverLoginUrl.slice(0, qIndex);
        const rawQuery = serverLoginUrl.slice(qIndex + 1);
        const match = /(?:^|&)next=([^&]*)/.exec(rawQuery);
        if (match) {
          let decoded = "";
          try {
            decoded = decodeURIComponent(match[1].replace(/\+/g, " "));
          } catch (_err) {
            decoded = "";
          }
          const sanitized = sanitizeNextPath(decoded);
          const safeTarget = sanitized || normalizeUiNextPath(decoded);
          return `${prefix}?next=${encodeURIComponent(safeTarget)}`;
        }
      }
      return serverLoginUrl;
    }
    return "/auth/login";
  }

  function createApiError(response, payload) {
    let message = payload && typeof payload.message === "string" ? payload.message : null;
    const fieldErrors = payload && typeof payload.field_errors === "object" && payload.field_errors !== null
      ? { ...payload.field_errors }
      : {};

    if (!message) {
      if (payload && typeof payload.detail === "string") {
        message = payload.detail;
      } else if (payload && Array.isArray(payload.detail)) {
        const details = [];
        for (const item of payload.detail) {
          const key = Array.isArray(item.loc) ? item.loc.filter((p) => p !== "body").join(".") : "";
          const msg = item.msg || ui("phrase.ea8c8566f76e", "Giá trị không hợp lệ.");
          if (key) {
            fieldErrors[key] = msg;
            details.push(`${key}: ${msg}`);
          } else {
            details.push(msg);
          }
        }
        message = details.length ? `Dữ liệu không hợp lệ: ${details.join("; ")}` : `Dữ liệu không hợp lệ (${response.status}).`;
      } else if (response.status === 410) {
        message = ui("phrase.101f743e1a18", "Phiên luyện tập đã hết hạn khả dụng.");
      } else if (response.status === 403) {
        message = ui("phrase.cdcbbd44eaac", "Bạn không có quyền truy cập phiên này.");
      } else if (response.status === 404) {
        message = ui("phrase.d765c831b05e", "Không tìm thấy tài nguyên yêu cầu.");
      } else {
        message = `Yêu cầu thất bại (${response.status}).`;
      }
    }

    let code = typeof payload?.error_code === 'string' ? payload.error_code : "HTTP_ERROR";
    if (code === "HTTP_ERROR") {
      if (response.status === 410) code = "SESSION_EXPIRED";
      else if (response.status === 403) code = "SESSION_FORBIDDEN";
      else if (response.status === 404) code = "NOT_FOUND";
      else if (response.status === 409) code = "CONFLICT";
      else if (response.status === 422) code = "INVALID_INPUT";
      else if (response.status === 504) code = "PROVIDER_TIMEOUT";
    }

    const retryable = payload && typeof payload.retryable === "boolean"
      ? payload.retryable
      : (response.status === 502 || response.status === 503 || response.status === 504 || response.status === 429);

    let recoveryAction = payload && typeof payload.recovery_action === "string"
      ? payload.recovery_action
      : null;
    if (!recoveryAction) {
      if (code === "SESSION_EXPIRED") {
        recoveryAction = ui("phrase.bd0e583c70c4", "Bắt đầu phiên luyện tập mới.");
      } else if (code === "SESSION_FORBIDDEN") {
        recoveryAction = ui("phrase.ad0320f20491", "Mở phiên của bạn hoặc bắt đầu phiên mới.");
      } else if (code === "PROVIDER_TIMEOUT" || retryable) {
        recoveryAction = ui("phrase.c6bf2817d322", "Bài trả lời đã lưu trên máy chủ; bạn có thể thử đánh giá lại.");
      }
    }

    // Present known machine codes in the current UI language. Never translate
    // provider text or alter retry/ownership/submission semantics.
    if (window.__I18N__) {
      const key = response.status === 401 ? 'errors.login'
        : code === 'INVALID_INPUT' ? 'errors.invalid_input'
        : code === 'SESSION_FORBIDDEN' || response.status === 403 ? 'errors.forbidden'
        : code === 'SESSION_EXPIRED' ? 'errors.expired'
        : response.status === 404 ? 'errors.not_found'
        : code === 'EVALUATION_IN_PROGRESS' ? 'errors.in_progress'
        : code === 'PROVIDER_TIMEOUT' ? 'errors.provider_timeout'
        : code.startsWith('PROVIDER_') || code.startsWith('EVALUATION_') ? 'errors.provider_unavailable'
        : response.status === 409 ? 'errors.conflict' : 'errors.generic';
      message = window.__I18N__.t(key);
      for (const field of Object.keys(fieldErrors)) fieldErrors[field] = window.__I18N__.t('errors.invalid_input');
      const saved = payload?.answer_ref || payload?.answer_id;
      recoveryAction = window.__I18N__.t(code === 'SESSION_EXPIRED' ? 'errors.start_new' : retryable && saved ? 'errors.saved_retry' : 'errors.retry');
    }
    const error = new Error(message);
    error.status = response.status;
    error.code = code;
    error.retryable = retryable;
    error.recoveryAction = recoveryAction;
    error.fieldErrors = fieldErrors;
    error.clientSubmissionId = payload && typeof payload.client_submission_id === "string" ? payload.client_submission_id : null;
    error.sessionId = payload && typeof payload.session_id === "string" ? payload.session_id : null;
    error.answerRef = payload && typeof payload.answer_ref === "object" ? payload.answer_ref : null;
    error.payload = payload;
    return error;
  }

  async function request(path, { method = "GET", body, signal, localeRetries = 0 } = {}) {
    const headers = { accept: "application/json" };
    const displayLocale = window.__I18N__?.getLocale?.();
    if (displayLocale === 'vi' || displayLocale === 'en') headers['X-Display-Locale'] = displayLocale;
    const options = {
      method,
      credentials: "same-origin",
      headers,
    };
    if (signal) options.signal = signal;
    if (body !== undefined) {
      headers["content-type"] = "application/json";
      options.body = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetch(`${API_PREFIX}${path}`, options);
    } catch (cause) {
      if (cause && cause.name === "AbortError") throw cause;
      const error = new Error(ui('errors.network', "Không thể kết nối tới máy chủ. Hãy kiểm tra mạng rồi thử lại."));
      error.status = null;
      error.code = "NETWORK_ERROR";
      error.retryable = true;
      error.recoveryAction = ui('errors.retry', "Nội dung đã lưu trên máy chủ vẫn được giữ nguyên.");
      throw error;
    }

    if (response.status === 204) return null;
    const payload = await response.json().catch(() => null);
    // Read-only requests may finish after an in-place locale switch. Fetch the
    // current presentation rather than painting the stale language over it.
    if (method === 'GET' && displayLocale && displayLocale !== window.__I18N__?.getLocale?.() && localeRetries < 3) {
      return request(path, { method, body, signal, localeRetries: localeRetries + 1 });
    }
    if (response.status === 401) {
      const loginUrl = resolveClientLoginUrl(payload && typeof payload.login_url === "string" ? payload.login_url : null);
      for (const hook of authHooks) {
        try {
          hook({ path, method, loginUrl, payload });
        } catch (_err) {
          /* Auth recovery hooks must not block navigation or error handling. */
        }
      }
      if (
        ((payload && typeof payload.login_url === "string") || authHooks.size > 0)
        && window.location
        && typeof window.location.assign === "function"
      ) {
        window.location.assign(loginUrl);
      }
    }
    if (!response.ok) throw createApiError(response, payload);
    if (payload === null) {
      const error = new Error(ui('errors.invalid_response', "Máy chủ trả về dữ liệu không đọc được."));
      error.status = response.status;
      error.code = "INVALID_RESPONSE";
      error.retryable = false;
      error.recoveryAction = null;
      throw error;
    }
    return payload;
  }

  const api = {
    sanitizeNextPath,
    normalizeUiNextPath,
    onAuthRequired(callback) {
      if (typeof callback !== "function") return () => {};
      authHooks.add(callback);
      return () => { authHooks.delete(callback); };
    },
    getLearningCatalog(track) {
      const query = track ? `?track=${encodeURIComponent(track)}` : "";
      return request(`/learning-paths/catalog${query}`);
    },
    getLearningBasis(language, analysisId) {
      const query = new URLSearchParams();
      if (language) query.set("language", language);
      if (analysisId) query.set("jd_analysis_id", analysisId);
      return request(`/learning-paths/basis?${query}`);
    },
    getActiveLearningPath(language) {
      const query = language ? `?language=${encode(language)}` : "";
      return request(`/learning-paths/active${query}`);
    },
    updateLearningProgress(payload) {
      return request("/learning-paths/progress", { method: "PUT", body: payload });
    },
    getProfile() {
      return request("/profile");
    },
    getQuestion(questionId, { preview = false, signal } = {}) {
      const suffix = preview ? "/preview" : "";
      return request(`/questions/${encode(questionId)}${suffix}`, { signal });
    },
    getQuestionAttempts(questionId, { signal, offset = 0 } = {}) {
      return request(`/questions/${encode(questionId)}/attempts?offset=${encode(offset)}`, { signal });
    },
    repracticeQuestion(questionId, source) {
      return request('/questions/' + encode(questionId) + '/repractice', { method: "POST", body: source });
    },
    practiceQuestion(questionId) {
      const path = ["/questions", encode(questionId), "practice"].join("/");
      return request(path, { method: "POST" });
    },
    getHints(questionId, level, track = null, questionVersion = null) {
      const params = [];
      if (level) params.push(`level=${encode(level)}`);
      if (track) params.push(`track=${encode(track)}`);
      if (questionVersion) params.push(`question_version=${encode(questionVersion)}`);
      const query = params.length ? `?${params.join("&")}` : "";
      return request(`/questions/${encode(questionId)}/hints${query}`);
    },
    getDashboard(year) {
      const query = year !== null && year !== undefined && String(year).trim() !== ""
        ? `&year=${encode(year)}`
        : "";
      return request(`/dashboard?include_study=false${query}`);
    },
    generateHint(questionId, level, currentAnswer, track = null, questionVersion = null) {
      const body = {
        level: Number(level) || 1,
        current_answer: currentAnswer ? String(currentAnswer).slice(0, 20000) : null,
        track: track || null,
      };
      if (questionVersion) body.question_version = Number(questionVersion);
      return request(`/questions/${encode(questionId)}/hints`, {
        method: "POST",
        body,
      });
    },
    createLearningPlan(payload, language, options = {}) {
      const query = new URLSearchParams(options);
      if (language) query.set("language", language);
      return request(`/learning-paths/plan?${query}`, { method: "POST", body: payload });
    },
    practiceStudyTask(language, planId, task) {
      const query = new URLSearchParams({language, plan_id: planId, lesson_id: task.lesson_id,
        question_id: task.question_id, version: task.question_version});
      return request(`/learning-paths/practice?${query}`, { method: "POST" });
    },
    linkStudyPlan(language, planId) {
      const query = new URLSearchParams({language, plan_id: planId});
      return request(`/learning-paths/link?${query}`, { method: "POST" });
    },
    retryJdAiPrep(analysisId) {
      return request(`/jd-analyses/${encode(analysisId)}/retry-ai-prep`, { method: "POST" });
    },
    createSession(payload) {
      return request("/sessions", {
        method: "POST", body: { evaluation_timing: "after_session", ...payload },
      });
    },
    getSession(sessionId) {
      return request(`/sessions/${encode(sessionId)}`);
    },
    submitAnswer(sessionId, payload) {
      return request(`/sessions/${encode(sessionId)}/answers`, { method: "POST", body: payload });
    },
    saveDraft(sessionId, payload) {
      return request(`/sessions/${encode(sessionId)}/draft`, { method: "PUT", body: payload });
    },
    discardDraft(sessionId, payload) {
      return request(`/sessions/${encode(sessionId)}/draft/discard`, { method: "POST", body: payload });
    },
    discardSession(sessionId, payload) {
      return request(`/sessions/${encode(sessionId)}/discard`, { method: "POST", body: payload });
    },
    recordSessionElapsed(sessionId, elapsedSeconds) {
      return request(`/sessions/${encode(sessionId)}/elapsed`, {
        method: "POST",
        body: { elapsed_seconds: Math.max(0, Math.floor(Number(elapsedSeconds) || 0)) },
      });
    },
    evaluateAnswer(sessionId, answerId, answerRevision) {
      return request(`/sessions/${encode(sessionId)}/answers/${encode(answerId)}/evaluate`, {
        method: "POST",
        body: { answer_revision: answerRevision },
      });
    },
    getEvaluation(sessionId, answerId, answerRevision) {
      return request(`/sessions/${encode(sessionId)}/answers/${encode(answerId)}/evaluations/${encode(answerRevision)}`);
    },
    nextQuestion(sessionId, fromQuestionIndex, elapsedSeconds = null) {
      const body = { from_question_index: fromQuestionIndex };
      if (Number.isFinite(elapsedSeconds) && elapsedSeconds >= 0) {
        body.elapsed_seconds = Math.floor(elapsedSeconds);
      }
      return request(`/sessions/${encode(sessionId)}/next`, {
        method: "POST",
        body,
      });
    },
    endSession(sessionId, reason = "student_requested", elapsedSeconds = null) {
      const body = { reason };
      if (Number.isFinite(elapsedSeconds) && elapsedSeconds >= 0) {
        body.elapsed_seconds = Math.floor(elapsedSeconds);
      }
      return request(`/sessions/${encode(sessionId)}/end`, {
        method: "POST",
        body,
      });
    },
    getSessionSummary(sessionId) {
      return request(`/sessions/${encode(sessionId)}/summary`);
    },
    getExerciseRecommendations(sessionId) {
      return request(`/sessions/${encode(sessionId)}/exercises`);
    },
    getExercise(exerciseId, version) {
      const query = version == null ? "" : `?version=${encode(version)}`;
      return request(`/exercises/${encode(exerciseId)}${query}`);
    },
    getFollowUpPlan(sessionId, answerId, answerRevision) {
      const query = answerRevision == null ? "" : `?revision=${encode(answerRevision)}`;
      return request(`/sessions/${encode(sessionId)}/answers/${encode(answerId)}/follow-up${query}`);
    },
    submitFollowUp(sessionId, answerId, payload) {
      return request(`/sessions/${encode(sessionId)}/answers/${encode(answerId)}/follow-up`, {
        method: "POST",
        body: payload,
      });
    },
    getAnswerReplay(sessionId, answerId, answerRevision) {
      const query = answerRevision == null ? "" : `?revision=${encode(answerRevision)}`;
      return request(`/sessions/${encode(sessionId)}/answers/${encode(answerId)}/replay${query}`);
    },
    getReplayHub() {
      return request("/replays");
    },
    getReplayRun(runId) {
      return request(`/replays/runs/${encode(runId)}`);
    },
    selectReplayNode(runId, nodeId) {
      return request(`/replays/runs/${encode(runId)}/select`, {
        method: "POST",
        body: { node_id: nodeId },
      });
    },
    chooseReplayOption(runId, nodeId, optionId) {
      return request(`/replays/runs/${encode(runId)}/choose`, {
        method: "POST",
        body: { node_id: nodeId, option_id: optionId },
      });
    },
    rewindReplayNode(runId, nodeId) {
      return request(`/replays/runs/${encode(runId)}/rewind`, {
        method: "POST",
        body: { node_id: nodeId },
      });
    },
    addCustomReplayBranch(runId, parentNodeId, proposalText) {
      return request(`/replays/runs/${encode(runId)}/custom-branch`, {
        method: "POST",
        body: { parent_node_id: parentNodeId, proposal_text: proposalText },
      });
    },
    retryReplayGeneration(runId) {
      return request(`/replays/runs/${encode(runId)}/retry-generation`, {
        method: "POST",
      });
    },
  };

  window.InterviewApi = Object.freeze(api);
})();
