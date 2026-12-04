/* Notebook V2 Learning Path — 5-Stage Horizontal Tablist, Today Checklist & S9 Feasibility (D10) */
(() => {
  "use strict";
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const $ = (id) => document.getElementById(id);
  const settings = $('learning-settings');
  const reader = $('lesson-dialog');
  const todayDialog = $('today-schedule-dialog');

  const roadmapLanguage = (() => {
    const requested = new URLSearchParams(location.search).get('language');
    if (requested === 'python' || requested === 'java') return requested;
    if (/^#lesson-JB\d\d$/.test(location.hash)) return 'java';
    if (/^#lesson-PY\d\d$/.test(location.hash)) return 'python';
    try {
      const saved = localStorage.getItem('interviewus.learning-tech');
      if (saved === 'java' || saved === 'python') return saved;
    } catch (_) {}
    return 'python';
  })();
  const jdAnalysisId = (new URLSearchParams(location.search).get('jd_analysis_id') || '').trim();
  const languageName = roadmapLanguage === 'python' ? 'Python' : 'Java';
  const catalogActivity = window.InterviewActivity?.mount('learning-activity', $('learning-loading'));
  const planActivity = window.InterviewActivity?.mount('plan-activity');

  let planGeneration = 0;
  let rawCatalog, catalog, lessons, resources, courses;
  let completed = new Set(), itemChecks = new Set(), activePhase = null, lastPlan = null, selectedLesson = null, snapshot = null;

  const normalize = (value) => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = String(text);
    if (cls) el.className = cls;
    return el;
  };
  const key = () => `interviewus.${roadmapLanguage}-lessons.${catalog.version}`;
  const itemChecksKey = () => `interviewus.${roadmapLanguage}-item-checks.${catalog.version}`;
  const planKey = () => `interviewus.${roadmapLanguage}-plan.${catalog.version}`;
  function readStorage(name, fallback) {
    try { return JSON.parse(localStorage.getItem(name)) ?? fallback; } catch (_) { return fallback; }
  }
  function writeStorage(name, value) {
    try { localStorage.setItem(name, JSON.stringify(value)); } catch (_) {
      if ($('plan-status')) $('plan-status').textContent = localeText('Trình duyệt chưa lưu được tiến độ; lựa chọn vẫn được giữ trong trang này.');
    }
  }
  function sourceLink(resource) {
    const a = node('a', resource.title);
    const url = new URL(resource.url);
    if (url.protocol !== 'https:' && url.protocol !== 'http:') throw new Error(localeText('Nguồn học liệu không hợp lệ.'));
    a.href = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer';
    return a;
  }

  let access;
  function refreshAccess() {
    access = isEn
      ? {
          free_reading: 'Free reading',
          free_public: 'Free & public',
          free_reading_cloud_may_cost: 'Free reading · cloud lab may cost',
          free_registration_announced_2024: 'Free registration required at source',
          paid_or_limited_preview: 'Paid / limited preview',
          legacy_optional: 'Optional supplementary material',
        }
      : {
          free_reading: 'Đọc miễn phí',
          free_public: 'Miễn phí công khai',
          free_reading_cloud_may_cost: 'Bài đọc miễn phí · cloud lab có thể tính phí',
          free_registration_announced_2024: 'Cần đăng ký miễn phí tại nguồn',
          paid_or_limited_preview: 'Trả phí / xem thử giới hạn',
          legacy_optional: 'Tài liệu bổ trợ tùy chọn',
        };
  }
  refreshAccess();
  const PHASE_EN = {
    'Python nền tảng': 'Python Fundamentals',
    'Web & Dữ liệu Backend': 'Web & Backend Data',
    'Bất đồng bộ & Hiệu năng': 'Async & Performance',
    'Kiểm thử và Chất lượng mã': 'Testing and Code Quality',
    'Kiểm thử & Triển khai': 'Testing & Deployment',
    'Đóng gói, Bảo mật và Vận hành': 'Packaging, Security, and Operations',
    'Java nền tảng': 'Java Fundamentals',
    'SQL & Dữ liệu': 'SQL & Data',
    'Spring Boot & Web': 'Spring Boot & Web',
    'Kiến trúc & Vận hành': 'Architecture & Ops',
  };
  const phaseLabel = (phase) => (isEn && PHASE_EN[phase]) ? PHASE_EN[phase] : phase;

  function enhanceSettingsSelects() {
    const selectGrid = $('settings-native-selects');
    if (!selectGrid) return;
    selectGrid.classList.add('sr-only');
    selectGrid.setAttribute('aria-hidden', 'true');
    $('learning-track')?.setAttribute('tabindex', '-1');
    $('learning-mode')?.setAttribute('tabindex', '-1');
  }

  function formatDateVi(date) {
    const day = String(date.getDate()).padStart(2, '0');
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const year = date.getFullYear();
    return `${day}/${month}/${year}`;
  }

  function syncSettingsUI() {
    const track = $('learning-track')?.value || 'backend';
    const mode = $('learning-mode')?.value || 'full_track';
    const hours = Math.max(1, Math.min(40, Number($('learning-hours')?.value || 8)));
    const weeks = Math.max(1, Math.min(52, Number($('learning-weeks')?.value || 12)));

    document.querySelectorAll('[data-track-chip]').forEach((btn) => {
      const selected = btn.dataset.trackChip === track;
      btn.classList.toggle('is-selected', selected);
      btn.classList.toggle('is-active', selected);
      btn.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('[data-mode-tab]').forEach((btn) => {
      const selected = btn.dataset.modeTab === mode;
      btn.classList.toggle('is-active', selected);
      btn.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('[data-weeks]').forEach((btn) => {
      const selected = Number(btn.dataset.weeks) === weeks;
      btn.classList.toggle('is-selected', selected);
      btn.classList.toggle('is-active', selected);
      btn.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('[data-hours]').forEach((btn) => {
      const selected = Number(btn.dataset.hours) === hours;
      btn.classList.toggle('is-selected', selected);
      btn.classList.toggle('is-active', selected);
      btn.setAttribute('aria-pressed', String(selected));
    });

    if ($('settings-weeks-summary')) $('settings-weeks-summary').textContent = isEn ? `${weeks} weeks` : `${weeks} tuần`;
    if ($('settings-hours-pill')) $('settings-hours-pill').textContent = isEn ? `${hours} hrs / week` : `${hours} giờ / tuần`;
    if ($('settings-total-hours')) $('settings-total-hours').textContent = isEn ? `${hours * weeks} hrs` : `${hours * weeks} giờ`;

    const start = new Date();
    const end = new Date(start.getTime() + weeks * 7 * 86400000);
    const fmtDate = (d) => isEn
      ? d.toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' })
      : formatDateVi(d);
    if ($('settings-date-start')) $('settings-date-start').textContent = fmtDate(start);
    if ($('settings-date-end')) $('settings-date-end').textContent = isEn ? `${fmtDate(end)} (est.)` : `${formatDateVi(end)} (ước tính)`;

    if (catalog && lessons && $('settings-preview')) {
      const selectedTargets = [...($('target-lessons')?.querySelectorAll('input:checked') || [])].map((x) => x.value);
      if (!selectedTargets.length && mode === 'confirmed_gaps') {
        $('settings-preview').textContent = $('learning-profile').checked
          ? 'Số bài sẽ được tính sau khi đối chiếu Hồ sơ năng lực và bài tiên quyết.'
          : 'Bật dùng Hồ sơ năng lực để lọc theo điểm cần củng cố.';
        return;
      }
      const ids = new Set();
      const collect = (id) => {
        if (ids.has(id) || !lessons.has(id)) return;
        ids.add(id);
        for (const dep of lessons.get(id).prerequisite_ids) collect(dep);
      };
      const roots = selectedTargets.length ? selectedTargets : (catalog.tracks[track] || []);
      for (const id of roots) collect(id);
      let unitCount = 0, practiceCount = 0;
      for (const id of ids) {
        const l = lessons.get(id);
        unitCount += l.units.length;
        practiceCount += l.practices.length;
      }
      $('settings-preview').textContent = isEn
        ? `${ids.size} lessons · ${unitCount} readings · ${practiceCount} practices`
        : `${ids.size} bài học · ${unitCount} bài đọc · ${practiceCount} bài thực hành`;
    }
  }

  function renderProfileBanner(profile) {
    const pill = $('baseline-status-pill');
    const copy = $('baseline-summary-copy');
    const ctaLabel = $('baseline-start-label');
    const profileHint = $('settings-profile-hint');
    const planLabel = $('baseline-plan-label');
    if (!pill || !copy || !ctaLabel) return;

    const entries = profile && Array.isArray(profile.entries) ? profile.entries : [];
    if (!entries.length) {
      pill.textContent = isEn ? 'No session data yet' : 'Chưa có dữ liệu phiên';
      copy.textContent = isEn
        ? 'Complete a mock interview session to identify skill gaps and prioritize your learning stages automatically.'
        : 'Làm một phiên phỏng vấn thử để hệ thống xác định kỹ năng cần củng cố và tự động ưu tiên chặng học.';
      ctaLabel.textContent = isEn ? 'Diagnostic session' : 'Kiểm tra đầu vào';
      if (profileHint) profileHint.textContent = isEn ? 'No completed evaluations on this account yet.' : 'Chưa có kết quả đánh giá trong tài khoản này.';
      return;
    }

    const met = entries.filter((e) => e.state === 'observed_strength').length;
    const needs = entries.filter((e) => e.state === 'needs_practice').length;
    const unresolved = entries.filter((e) => e.state === 'insufficient_evidence').length;
    pill.textContent = isEn ? `Observed ${entries.length} criteria` : `Đã quan sát ${entries.length} tiêu chí`;
    copy.textContent = isEn
      ? `Profile summary: ${met} strengths, ${needs} need practice, ${unresolved} insufficient evidence.`
      : `Hồ sơ hiện có ${met} tiêu chí vững, ${needs} cần củng cố, ${unresolved} chưa đủ bằng chứng.`;
    ctaLabel.textContent = isEn ? 'Practice again' : 'Phỏng vấn lại';
    if (planLabel) planLabel.textContent = isEn ? 'Schedule from profile' : 'Xếp lịch theo hồ sơ';
    if (profileHint) {
      profileHint.textContent = needs > 0
        ? (isEn ? `Prioritizing ${needs} skill gap(s) from your Competency Profile.` : `Đang ưu tiên ${needs} nhóm tiêu chí cần củng cố từ Hồ sơ năng lực.`)
        : (isEn ? 'No priority skill gaps detected in your current profile.' : 'Chưa phát hiện lỗ hổng ưu tiên trong hồ sơ hiện tại.');
    }
  }

  function invalidate() {
    if ($('learning-confirm')) $('learning-confirm').checked = false;
    if (lastPlan && $('plan-status')) {
      $('plan-status').textContent = localeText('Lựa chọn đã đổi. Kế hoạch bên dưới thuộc lần xác nhận trước; hãy tạo lại để cập nhật.');
      if ($('download-plan')) $('download-plan').hidden = true;
    }
  }

  function lessonCheckIds(lesson) {
    const readings = lesson.units.flatMap((unit, unitIndex) => unit.reading_ids.map(rid =>
      `${lesson.id}:u:${unit.id || unitIndex}:${resources.get(rid)?.id || rid}`
    ));
    return [...readings, ...lesson.practices.map((_, index) => `${lesson.id}:p:${index}`)];
  }

  function renderChecks() {
    if (!$('completed-lessons') || !$('target-lessons')) return;
    $('completed-lessons').replaceChildren();
    $('target-lessons').replaceChildren();
    for (const lesson of catalog.lessons) {
      for (const host of ['completed-lessons', 'target-lessons']) {
        const label = node('label', null, 'v2-check-row');
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.value = lesson.id;
        input.checked = host === 'completed-lessons' && completed.has(lesson.id);
        label.append(input, node('span', `${lesson.id} — ${lesson.title}`));
        $(host).append(label);
      }
    }
  }

  // 5-Stage Horizontal Prerequisite Rail (role="tablist")
  function renderPhases() {
    const phases = [...new Set(catalog.lessons.map(x => x.phase))];
    const rail = $('phase-list');
    if (!rail) return;
    rail.replaceChildren();

    const buttons = [];
    phases.forEach((phase, index) => {
      const group = catalog.lessons.filter(x => x.phase === phase);
      const done = group.filter(x => completed.has(x.id)).length;
      const isSelected = activePhase === phase;
      const isAllDone = group.length > 0 && done === group.length;

      const button = node('button', null, `v2-stage-tab${isSelected ? ' is-active' : ''}${isAllDone ? ' is-complete' : ''}`);
      button.type = 'button';
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-selected', String(isSelected));
      button.tabIndex = isSelected ? 0 : -1;

      const stepKicker = node('span', isEn ? `Stage ${index + 1}` : `Chặng ${index + 1}`, 'v2-stage-tab__kicker');
      const title = node('strong', phaseLabel(phase), 'v2-stage-tab__title');
      const count = node('small', isEn ? `${done}/${group.length} completed` : `${done}/${group.length} bài hoàn thành`, 'v2-stage-tab__meta');
      button.append(stepKicker, title, count);

      button.addEventListener('click', () => {
        activePhase = phase;
        $('lesson-search').value = '';
        renderPhases();
        filterLessons();
      });
      button.addEventListener('keydown', (event) => {
        let nextIdx = null;
        if (event.key === 'ArrowRight') nextIdx = (index + 1) % phases.length;
        else if (event.key === 'ArrowLeft') nextIdx = (index + phases.length - 1) % phases.length;
        else if (event.key === 'Home') nextIdx = 0;
        else if (event.key === 'End') nextIdx = phases.length - 1;
        if (nextIdx === null) return;
        event.preventDefault();
        activePhase = phases[nextIdx];
        $('lesson-search').value = '';
        renderPhases();
        filterLessons();
        $('phase-list')?.querySelectorAll('[role="tab"]')[nextIdx]?.focus();
      });

      buttons.push(button);
      rail.append(button);
    });
  }

  function renderNodes() {
    const planItems = new Map((lastPlan?.ordered_lessons || []).map(x => [x.lesson_id, x]));
    const current = lastPlan
      ? lessons.get(lastPlan.ordered_lessons.find(x => !completed.has(x.lesson_id))?.lesson_id)
      : catalog.lessons.find(x => !completed.has(x.id));
    const order = lastPlan
      ? [...lastPlan.ordered_lessons.map(x => lessons.get(x.lesson_id)).filter(Boolean), ...catalog.lessons.filter(x => !planItems.has(x.id))]
      : catalog.lessons;

    const listEl = $('lesson-list');
    listEl.replaceChildren();

    for (const lesson of order) {
      const done = completed.has(lesson.id);
      const item = planItems.get(lesson.id);
      const checkIds = lessonCheckIds(lesson);
      const checkedCount = checkIds.filter(checkId => itemChecks.has(checkId)).length;
      const inProgress = !done && (checkedCount > 0 || current?.id === lesson.id);
      const needs = lesson.prerequisite_ids.filter(id => !completed.has(id));

      const row = node('article', null, `learning-lesson v2-lesson-row${done ? ' is-complete' : ''}${inProgress ? ' is-current' : ''}`);
      row.id = `lesson-${lesson.id}`;
      row.dataset.phase = lesson.phase;
      row.dataset.search = normalize(`${lesson.id} ${lesson.title} ${lesson.phase} ${lesson.skill_ids.join(' ')} ${lesson.units.map(x => x.title).join(' ')}`);

      const main = node('div', null, 'v2-lesson-row__main');
      const topBadges = node('div', null, 'v2-chip-row');
      topBadges.append(node('span', `${lesson.id} · ${phaseLabel(lesson.phase)}`, 'badge badge--neutral'));

      if (done) {
        topBadges.append(node('span', isEn ? '✓ Completed' : '✓ Hoàn thành', 'badge badge--met'));
      } else if (inProgress) {
        topBadges.append(node('span', isEn ? '◐ In progress' : '◐ Đang học', 'badge badge--partial'));
      } else {
        topBadges.append(node('span', isEn ? '○ Not started' : '○ Chưa học', 'badge badge--neutral'));
      }

      topBadges.append(node('span', isEn ? `~${lesson.estimated_minutes} min (est.)` : `~${lesson.estimated_minutes} phút (ước tính)`, 'text-muted'));
      main.append(topBadges);

      const h3 = node('h3', null, 'v2-lesson-row__title');
      const trigger = node('button', lesson.title, 'lesson-trigger v2-lesson-title-btn');
      trigger.type = 'button';
      trigger.addEventListener('click', () => openLesson(lesson.id));
      h3.append(trigger);
      main.append(h3);

      main.append(node('p', isEn
        ? `${lesson.units.length} official readings · ${lesson.practices.length} applied practices`
        : `${lesson.units.length} bài đọc chính thức · ${lesson.practices.length} bài thực hành áp dụng`, 'text-secondary v2-lesson-row__sub'));

      const whyReason = item?.why_this_lesson || lesson.why_this_lesson || (
        needs.length
          ? (isEn ? `Recommended prerequisites first: ${needs.join(', ')}.` : `Cần hoàn thành trước: ${needs.join(', ')} để nắm vững kiến thức nền.`)
          : (isEn ? 'Directly linked to core Backend technical interview skills.' : 'Gắn trực tiếp với nhóm kỹ năng cốt lõi trong phỏng vấn Backend.')
      );
      const whyDetails = node('details', null, 'v2-why-disclosure');
      whyDetails.append(node('summary', isEn ? 'Why this lesson?' : 'Vì sao bài này?'), node('p', whyReason, 'form-hint'));
      main.append(whyDetails);

      const actions = node('div', null, 'v2-lesson-row__actions action-row');
      const ctaLabel = done ? (isEn ? 'Review' : 'Xem lại') : inProgress ? (isEn ? 'Continue' : 'Tiếp tục học') : (isEn ? 'Start' : 'Bắt đầu');
      const openBtn = node('button', ctaLabel, current?.id === lesson.id && !done ? 'btn btn--primary btn--sm' : 'btn btn--secondary btn--sm');
      openBtn.type = 'button';
      openBtn.addEventListener('click', () => openLesson(lesson.id));

      const completeButton = node('button', done ? (isEn ? 'Completed' : 'Đã học') : (isEn ? 'Mark done' : 'Đánh dấu xong'), `btn btn--ghost btn--sm lesson-complete-toggle${done ? ' is-checked' : ''}`);
      completeButton.type = 'button';
      completeButton.setAttribute('aria-pressed', String(done));
      completeButton.setAttribute('aria-label', `${isEn ? 'Mark completed' : 'Đánh dấu đã học'}: ${lesson.title}`);
      completeButton.addEventListener('click', () => {
        const next = !completed.has(lesson.id);
        setLessonCompleted(lesson.id, next);
        refreshCompletion();
        if (next) celebrateCompletion(lesson.id, completeButton);
        else window.LearningCelebration?.hide();
      });

      actions.append(openBtn, completeButton);
      row.append(main, actions);
      listEl.append(row);
    }
    filterLessons();
  }

  function filterLessons() {
    const term = normalize($('lesson-search').value.trim());
    let count = 0;
    document.querySelectorAll('.learning-lesson').forEach(row => {
      row.hidden = term ? !row.dataset.search.includes(term) : row.dataset.phase !== activePhase;
      if (!row.hidden) count++;
    });
    const group = catalog.lessons.filter(x => x.phase === activePhase);
    if ($('active-phase-title')) $('active-phase-title').textContent = term ? (isEn ? 'Search results' : 'Kết quả tìm kiếm') : phaseLabel(activePhase);
    if ($('phase-progress-label')) {
      $('phase-progress-label').textContent = term
        ? (isEn ? `${count} matching lessons` : `${count} bài khớp`)
        : (isEn ? `${group.filter(x => completed.has(x.id)).length}/${group.length} completed` : `${group.filter(x => completed.has(x.id)).length}/${group.length} bài hoàn thành`);
    }
    if ($('lesson-filter-status')) $('lesson-filter-status').textContent = isEn ? `Showing ${count}/${catalog.lessons.length} lessons` : `Hiển thị ${count}/${catalog.lessons.length} bài học`;
    let empty = $('no-lessons');
    if (!empty) {
      empty = node('p', isEn ? 'No matching lessons found. Try another keyword.' : 'Không tìm thấy bài học phù hợp. Hãy thử từ khóa khác.', 'text-secondary');
      empty.id = 'no-lessons';
      $('lesson-list').append(empty);
    }
    empty.hidden = count > 0;
  }

  function celebrateCompletion(id, anchor) {
    const lesson = lessons.get(id);
    const checkIds = lessonCheckIds(lesson);
    const count = checkIds.filter(checkId => itemChecks.has(checkId)).length;
    if ($('learning-completion-announcement')) {
      $('learning-completion-announcement').textContent = completed.has(id)
        ? (isEn ? `Marked ${lesson.title} as completed.` : `Đã đánh dấu hoàn thành ${lesson.title}.`)
        : (isEn ? `${lesson.title}: ${count}/${checkIds.length} items marked.` : `${lesson.title}: ${count}/${checkIds.length} mục đã đánh dấu.`);
    }
    window.LearningCelebration?.show({ whole: completed.has(id), anchor });
  }

  function setLessonCompleted(id, done) {
    if (done) completed.add(id);
    else completed.delete(id);
    const lesson = lessons.get(id);
    if (lesson) {
      for (const checkId of lessonCheckIds(lesson)) {
        if (done) itemChecks.add(checkId);
        else itemChecks.delete(checkId);
      }
    }
    writeStorage(key(), [...completed]);
    writeStorage(itemChecksKey(), [...itemChecks]);
    if (api && typeof api.updateLearningProgress === 'function') {
      api.updateLearningProgress({
        language: roadmapLanguage,
        item_key: `lesson:${id}`,
        completed: done,
      }).catch(() => {});
    }
  }

  function refreshCompletion() {
    invalidate();
    renderNodes();
    renderPhases();
    renderTodaySchedule();
    if (selectedLesson && $('lesson-complete')) $('lesson-complete').checked = completed.has(selectedLesson);
    reader?.querySelectorAll('[data-check-id]').forEach(button => {
      const checked = itemChecks.has(button.dataset.checkId);
      button.classList.toggle('is-checked', checked);
      button.setAttribute('aria-pressed', String(checked));
      button.textContent = checked ? (isEn ? '✓ Viewed' : '✓ Đã xem') : (isEn ? 'Mark viewed' : 'Đánh dấu đã xem');
      button.title = checked
        ? (isEn ? 'Marked as completed' : localeText('Đã tự đánh dấu hoàn thành mục này'))
        : (isEn ? 'Mark this item as viewed' : localeText('Đánh dấu đã xem mục này'));
    });
  }

  function createCheckButton(checkId, label) {
    const checked = itemChecks.has(checkId);
    const btn = node('button', checked ? (isEn ? '✓ Viewed' : '✓ Đã xem') : (isEn ? 'Mark viewed' : 'Đánh dấu đã xem'), `btn btn--ghost btn--sm${checked ? ' is-checked' : ''}`);
    btn.type = 'button';
    btn.dataset.checkId = checkId;
    btn.setAttribute('aria-pressed', String(checked));
    btn.setAttribute('aria-label', label);
    btn.title = checked
      ? (isEn ? 'Marked as completed' : localeText('Đã tự đánh dấu hoàn thành mục này'))
      : (isEn ? 'Mark this item as viewed' : localeText('Đánh dấu đã xem mục này'));
    btn.addEventListener('click', () => {
      const next = !itemChecks.has(checkId);
      if (next) itemChecks.add(checkId);
      else itemChecks.delete(checkId);
      const lesson = lessons.get(selectedLesson);
      const checkIds = lessonCheckIds(lesson);
      if (checkIds.length && checkIds.every(id => itemChecks.has(id))) completed.add(lesson.id);
      else completed.delete(lesson.id);
      writeStorage(key(), [...completed]);
      writeStorage(itemChecksKey(), [...itemChecks]);
      refreshCompletion();
      if (next) celebrateCompletion(lesson.id, btn);
      else window.LearningCelebration?.hide();
    });
    return btn;
  }

  function openLesson(id) {
    const lesson = lessons.get(id);
    if (!lesson) return;
    selectedLesson = id;
    $('lesson-dialog-meta').textContent = `${id} · ${phaseLabel(lesson.phase)}`;
    $('lesson-dialog-title').textContent = lesson.title;
    $('lesson-dialog-description').textContent = isEn
      ? `${lesson.units.length} readings · ${lesson.practices.length} practices · ~${lesson.estimated_minutes} min (est.)`
      : `${lesson.units.length} bài đọc · ${lesson.practices.length} thực hành · ~${lesson.estimated_minutes} phút (ước tính)`;

    const prereqHost = $('lesson-dialog-prereq');
    if (prereqHost) {
      prereqHost.replaceChildren();
      prereqHost.hidden = lesson.prerequisite_ids.length === 0;
      if (lesson.prerequisite_ids.length) {
        prereqHost.append(node('strong', isEn ? 'Recommended prerequisites: ' : 'Bài tiên quyết nên xem trước: '));
        lesson.prerequisite_ids.forEach((dep) => {
          const depLesson = lessons.get(dep);
          const btn = node('button', `${dep} — ${depLesson ? depLesson.title : dep}`, 'btn btn--secondary btn--sm');
          btn.type = 'button';
          btn.addEventListener('click', () => openLesson(dep));
          prereqHost.append(btn);
        });
      }
    }

    const host = $('lesson-body');
    host.replaceChildren();

    const readingSection = node('section', null, 'stack');
    readingSection.append(node('h3', isEn ? 'Official readings' : 'Tài liệu đọc chính thức', 'v2-mini-heading'));
    lesson.units.forEach((unit, unitIndex) => {
      const card = node('div', null, 'v2-reader-block stack');
      card.append(node('h4', `${unitIndex + 1}. ${unit.title}`));
      for (const rid of unit.reading_ids) {
        const r = resources.get(rid);
        if (!r) continue;
        const row = node('div', null, 'v2-reader-resource');
        const info = node('div', null, 'stack');
        info.append(
          node('strong', r.title),
          node('span', isEn
            ? `${r.provider} · ${access[r.access] || r.access} · Source verified: ${r.verified_at}`
            : `${r.provider} · ${access[r.access] || r.access} · Kiểm tra nguồn: ${r.verified_at}`, 'form-hint')
        );
        const actions = node('div', null, 'action-row');
        const ext = sourceLink(r);
        ext.className = 'btn btn--secondary btn--sm';
        ext.textContent = isEn ? 'Open document' : 'Mở tài liệu';
        actions.append(ext, createCheckButton(`${id}:u:${unit.id || unitIndex}:${r.id || rid}`, isEn ? `Mark ${r.title} as completed` : `Đánh dấu hoàn thành ${r.title}`));
        row.append(info, actions);
        card.append(row);
      }
      readingSection.append(card);
    });
    host.append(readingSection);

    const practiceSection = node('section', null, 'stack');
    practiceSection.append(node('h3', isEn ? 'Applied practice exercises' : 'Bài thực hành áp dụng', 'v2-mini-heading'));
    lesson.practices.forEach((practice, pIdx) => {
      const block = node('article', null, 'v2-reader-block stack');
      const head = node('div', null, 'v2-section-head');
      head.append(node('h4', practice.title), createCheckButton(`${id}:p:${pIdx}`, isEn ? `Mark ${practice.title} as completed` : `Đánh dấu hoàn thành ${practice.title}`));
      block.append(head, node('p', practice.instructions));
      if (practice.resource_ids && practice.resource_ids.length) {
        const links = node('div', null, 'action-row');
        for (const rid of practice.resource_ids) {
          const r = resources.get(rid);
          if (!r) continue;
          const a = sourceLink(r);
          a.className = 'btn btn--secondary btn--sm';
          a.textContent = isEn ? `Source: ${r.title}` : `Nguồn: ${r.title}`;
          links.append(a);
        }
        block.append(links);
      }
      if (practice.cost_note) block.append(node('p', practice.cost_note, 'form-hint'));
      practiceSection.append(block);
    });
    host.append(practiceSection);
    if (lesson.completion_note) {
      host.append(node('p', lesson.completion_note, 'form-hint'));
    }

    $('lesson-complete').checked = completed.has(id);
    const idx = catalog.lessons.findIndex((x) => x.id === id);
    $('next-lesson').hidden = idx === catalog.lessons.length - 1;
    if (!reader.open) reader.showModal();
    else reader.scrollTop = 0;
    history.replaceState(null, '', `#lesson-${id}`);
  }
  function renderFeasibilityBanner(plan) {
    const banner = $('s9-feasibility-banner');
    const msgEl = $('s9-feasibility-message');
    if (!banner || !msgEl) return;
    if (!plan) {
      banner.hidden = true;
      return;
    }
    const feas = plan.feasibility || null;
    const isShort = plan.feasible === false || (feas && (feas.status === 'infeasible' || feas.status === 'tight_defer_optional'));
    if (!isShort) {
      banner.hidden = true;
      return;
    }
    const shortfall = feas?.shortfall_minutes ?? plan.shortfall_minutes ?? 0;
    msgEl.textContent = isEn
      ? `Short by ~${shortfall} minutes (estimated) for all selected lessons. Deferred lessons remain in the roadmap; adjust weeks, hours/week, or filter by skill gaps.`
      : (feas?.s9_message || `Còn thiếu khoảng ${shortfall} phút (ước tính) so với toàn bộ bài học đã chọn. Các bài vượt quỹ giờ được đánh dấu hoãn tạm thời; hãy điều chỉnh số tuần, giờ/tuần hoặc lọc theo Điểm cần củng cố.`);
    banner.hidden = false;
  }

  function renderPlan(rawPlan) {
    const plan = window.__I18N__?.localizeContent(rawPlan) || rawPlan;
    lastPlan = plan;
    renderFeasibilityBanner(plan);
    const host = $('plan-result');
    host.replaceChildren();

    const facts = node('div', null, 'v2-plan-metrics');
    for (const [value, label] of [
      [plan.ordered_lessons.length, isEn ? 'lessons in plan' : 'bài học trong kế hoạch'],
      [isEn ? `~${Math.round(plan.total_estimated_minutes / 6) / 10} hrs` : `~${Math.round(plan.total_estimated_minutes / 6) / 10} giờ`, isEn ? 'total est. duration' : 'tổng thời lượng ước tính'],
      [isEn ? `${plan.estimated_weeks} weeks` : `${plan.estimated_weeks} tuần`, isEn ? 'within budget' : 'theo quỹ giờ đã chọn'],
    ]) {
      const box = node('div', null, 'v2-plan-metric');
      box.append(node('strong', value), node('span', label, 'text-muted'));
      facts.append(box);
    }
    host.append(facts);

    const detail = node('details', null, 'ui-disclosure');
    const summary = node('summary');
    summary.append(node('span', isEn ? 'View lesson order & weekly schedule' : 'Xem thứ tự bài học & phân bổ từng tuần'));
    const body = node('div', null, 'ui-disclosure__body stack');
    const ordered = node('ol', null, 'v2-plan-ordered-list');
    for (const item of plan.ordered_lessons) {
      const li = node('li');
      const btn = node('button', `${item.lesson_id} — ${item.title}`, 'evidence-text-action');
      btn.type = 'button';
      btn.addEventListener('click', () => openLesson(item.lesson_id));
      const stateLabel = item.status === 'scheduled'
        ? (isEn ? 'Scheduled' : 'Đã xếp đủ')
        : item.status === 'deferred'
          ? (isEn ? 'Deferred (over budget)' : 'Tạm hoãn (vượt quỹ giờ)')
          : (isEn ? 'Partial' : 'Xếp một phần');
      li.append(btn, node('span', isEn
        ? ` · ${item.allocated_minutes}/${item.estimated_minutes} min (${stateLabel})`
        : ` · ${item.allocated_minutes}/${item.estimated_minutes} phút (${stateLabel})`, 'text-muted'));
      ordered.append(li);
    }
    body.append(ordered);
    detail.append(summary, body);
    host.append(detail);

    $('plan-status').textContent = plan.feasible
      ? (isEn ? 'Study plan created within your confirmed estimated budget.' : 'Kế hoạch khớp quỹ thời gian ước tính bạn đã xác nhận.')
      : (isEn ? 'Partial plan created because your current time budget is below the total estimated duration.' : 'Đã tạo kế hoạch một phần do quỹ thời gian hiện tại nhỏ hơn tổng thời lượng ước tính.');
    $('download-plan').hidden = false;
    $('budget-chip').textContent = isEn
      ? `${$('learning-hours').value} hrs/wk · ${$('learning-weeks').value} wks (est.)`
      : `${$('learning-hours').value} giờ/tuần · ${$('learning-weeks').value} tuần (ước tính)`;
    if ($('plan-config-tag')) $('plan-config-tag').textContent = isEn ? 'Personalized' : 'Đã cá nhân hóa';

    renderNodes();
    renderPhases();
    renderTodaySchedule();
  }

  function renderTodaySchedule() {
    const summaryEl = $('today-schedule-summary');
    const inlineList = $('today-inline-list');
    const doneCounter = $('today-done-counter');
    const startNextBtn = $('start-next-daily-btn');
    const tasksPanel = $('today-panel-tasks');
    const weekPanel = $('today-panel-week');
    if (!catalog || !lessons || !summaryEl) return;

    const explicitTasks = Array.isArray(lastPlan?.daily_tasks) && lastPlan.daily_tasks.length
      ? lastPlan.daily_tasks.slice(0, 3)
      : null;

    const candidateLessons = lastPlan
      ? lastPlan.ordered_lessons.map((item) => ({ lesson: lessons.get(item.lesson_id), item })).filter((x) => x.lesson)
      : catalog.lessons.filter((l) => l.phase === activePhase).map((l) => ({ lesson: l, item: null }));
    const pending = candidateLessons.filter((x) => !completed.has(x.lesson.id));
    const nextLessonEntry = pending[0] || candidateLessons[0];

    let checklistRows = [];
    if (explicitTasks) {
      checklistRows = explicitTasks.map((t) => ({
        title: t.title || t.label || (isEn ? 'Study task' : 'Nhiệm vụ học tập'),
        meta: t.estimated_minutes
          ? (isEn ? `~${t.estimated_minutes} min (est.)` : `~${t.estimated_minutes} phút (ước tính)`)
          : (t.kind || ''),
        done: Boolean(t.completed),
        action: () => {
          if (t.kind === 'practice_question' && t.question_id && api && typeof api.practiceQuestion === 'function') {
            api.practiceQuestion(t.question_id)
              .then((res) => location.assign(res.redirect_url || `/sessions/${res.session_id}`))
              .catch(() => location.assign('/question-bank'));
            return;
          }
          if (t.target_url) location.assign(t.target_url);
          else if (t.lesson_id && lessons.has(t.lesson_id)) openLesson(t.lesson_id);
          else if (t.action_url && !String(t.action_url).startsWith('/exercises/') && !String(t.action_url).endsWith('/practice')) location.assign(t.action_url);
          else if (nextLessonEntry) openLesson(nextLessonEntry.lesson.id);
        },
      }));
    } else if (nextLessonEntry) {
      const l = nextLessonEntry.lesson;
      const firstReading = l.units[0];
      const firstPractice = l.practices[0];
      const rDone = firstReading ? firstReading.reading_ids.every(rid => itemChecks.has(`${l.id}:u:${firstReading.id || 0}:${resources.get(rid)?.id || rid}`)) : completed.has(l.id);
      const pDone = firstPractice ? itemChecks.has(`${l.id}:p:0`) : completed.has(l.id);
      checklistRows = [
        {
          title: isEn ? `Read: ${firstReading ? firstReading.title : l.title}` : `Đọc tài liệu: ${firstReading ? firstReading.title : l.title}`,
          meta: isEn ? `${l.id} · ~20 min (est.)` : `${l.id} · ~20 phút (ước tính)`,
          done: rDone || completed.has(l.id),
          action: () => openLesson(l.id),
        },
        {
          title: isEn ? `Practice: ${firstPractice ? firstPractice.title : l.title}` : `Thực hành: ${firstPractice ? firstPractice.title : l.title}`,
          meta: isEn ? `${l.id} · ~25 min (est.)` : `${l.id} · ~25 phút (ước tính)`,
          done: pDone || completed.has(l.id),
          action: () => openLesson(l.id),
        },
        {
          title: isEn ? 'Practice 1 question in the Question Bank' : 'Luyện 1 câu tự luận trong Kho câu hỏi',
          meta: isEn ? '~15 min (est.)' : '~15 phút (ước tính)',
          done: false,
          action: () => location.assign('/question-bank'),
        },
      ];
    }

    const doneCount = checklistRows.filter(r => r.done).length;
    if (doneCounter) doneCounter.textContent = isEn ? `(${doneCount} / ${checklistRows.length || 3} done)` : `(${doneCount} / ${checklistRows.length || 3} hoàn thành)`;
    summaryEl.textContent = nextLessonEntry
      ? (isEn ? `Current focus: ${nextLessonEntry.lesson.id} — ${nextLessonEntry.lesson.title}` : `Trọng tâm hiện tại: ${nextLessonEntry.lesson.id} — ${nextLessonEntry.lesson.title}`)
      : (isEn ? 'You have completed every lesson in the roadmap!' : 'Bạn đã hoàn thành toàn bộ bài học trong lộ trình!');

    if (inlineList) {
      inlineList.replaceChildren();
      for (const row of checklistRows) {
        const li = node('li', null, `v2-today-row${row.done ? ' is-done' : ''}`);
        const statusMark = node('span', row.done ? '✓' : '○', 'v2-today-row__mark');
        const textWrap = node('div', null, 'v2-today-row__copy');
        textWrap.append(node('strong', row.title), node('span', row.meta, 'text-muted'));
        li.append(statusMark, textWrap);
        inlineList.append(li);
      }
    }

    if (startNextBtn) {
      startNextBtn.onclick = () => {
        const firstIncomplete = checklistRows.find(r => !r.done) || checklistRows[0];
        if (firstIncomplete) firstIncomplete.action();
      };
    }

    if (tasksPanel) {
      tasksPanel.replaceChildren();
      for (const row of checklistRows) {
        const box = node('div', null, 'v2-reader-resource');
        box.append(node('strong', `${row.done ? '✓ ' : ''}${row.title}`), node('span', row.meta, 'text-muted'));
        tasksPanel.append(box);
      }
    }

    if (weekPanel) {
      weekPanel.replaceChildren();
      if (lastPlan && Array.isArray(lastPlan.schedule) && lastPlan.schedule.length) {
        for (const slot of lastPlan.schedule.slice(0, 12)) {
          const l = lessons.get(slot.lesson_id);
          const row = node('div', null, 'v2-reader-resource');
          row.append(
            node('strong', isEn
              ? `Week ${slot.week}: ${l ? `${slot.lesson_id} — ${l.title}` : slot.lesson_id}`
              : `Tuần ${slot.week}: ${l ? `${slot.lesson_id} — ${l.title}` : slot.lesson_id}`),
            node('span', isEn ? `~${slot.minutes} min (est.)` : `~${slot.minutes} phút (ước tính)`, 'text-muted')
          );
          weekPanel.append(row);
        }
      } else {
        weekPanel.append(node('p', isEn
          ? 'No weekly schedule generated yet. Click "Configure roadmap" to allocate lessons by week.'
          : 'Chưa tạo lịch phân bổ tuần. Bấm “Thiết lập lộ trình” để tạo.', 'text-secondary'));
      }
    }
  }

  function switchTodayTab(tabName) {
    document.querySelectorAll('[data-today-tab]').forEach((btn) => {
      const active = btn.dataset.todayTab === tabName;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    if ($('today-panel-tasks')) $('today-panel-tasks').hidden = tabName !== 'tasks';
    if ($('today-panel-week')) $('today-panel-week').hidden = tabName !== 'week';
  }

  $('open-today-schedule')?.addEventListener('click', () => {
    renderTodaySchedule();
    switchTodayTab('week');
    todayDialog?.showModal();
  });
  $('close-today-dialog')?.addEventListener('click', () => todayDialog?.close());
  $('today-close-btn')?.addEventListener('click', () => todayDialog?.close());
  $('today-open-settings')?.addEventListener('click', () => {
    todayDialog?.close();
    openSettings();
  });
  document.querySelectorAll('[data-today-tab]').forEach((btn) => {
    btn.addEventListener('click', () => switchTodayTab(btn.dataset.todayTab));
  });

  function formState() {
    return {
      track: $('learning-track').value,
      mode: $('learning-mode').value,
      hours: $('learning-hours').value,
      weeks: $('learning-weeks').value,
      profile: $('learning-profile').checked,
      targets: [...($('target-lessons')?.querySelectorAll('input:checked') || [])].map(x => x.value),
    };
  }

  function restoreForm(state) {
    if (!state) return;
    for (const field of ['track', 'mode', 'hours', 'weeks']) {
      if ($('learning-' + field) && state[field] !== undefined) $('learning-' + field).value = state[field];
    }
    if ($('learning-profile') && state.profile !== undefined) $('learning-profile').checked = state.profile;
    for (const input of $('target-lessons')?.querySelectorAll('input') || []) {
      input.checked = state.targets?.includes(input.value) || false;
    }
    syncSettingsUI();
  }

  function openSettings() {
    snapshot = formState();
    renderChecks();
    restoreForm(snapshot);
    syncSettingsUI();
    settings?.showModal();
    if ($('settings-error')) $('settings-error').hidden = true;
  }

  function cancelPlan() {
    planGeneration++;
    planActivity?.stop();
    window.InterviewActivity?.buttonBusy($('create-plan'), false);
  }
  function cancelSettings() {
    cancelPlan();
    restoreForm(snapshot);
    settings?.close();
  }

  $('open-learning-settings')?.addEventListener('click', openSettings);
  $('s9-adjust-schedule-btn')?.addEventListener('click', openSettings);
  $('baseline-plan-btn')?.addEventListener('click', openSettings);
  $('close-learning-settings')?.addEventListener('click', cancelSettings);
  $('cancel-learning-settings')?.addEventListener('click', cancelSettings);
  settings?.addEventListener('cancel', () => { cancelPlan(); restoreForm(snapshot); });

  function closeReader() {
    history.replaceState(null, '', location.pathname + location.search);
    reader?.close();
  }
  $('close-lesson')?.addEventListener('click', closeReader);
  reader?.addEventListener('cancel', event => { event.preventDefault(); closeReader(); });
  reader?.addEventListener('close', () => {
    history.replaceState(null, '', location.pathname + location.search);
    const trigger = $(`lesson-${selectedLesson}`)?.querySelector('.lesson-trigger');
    if (trigger && !trigger.closest('[hidden]')) trigger.focus();
  });

  $('next-lesson')?.addEventListener('click', () => {
    const index = catalog.lessons.findIndex(x => x.id === selectedLesson);
    if (index >= 0 && index < catalog.lessons.length - 1) openLesson(catalog.lessons[index + 1].id);
  });
  $('lesson-complete')?.addEventListener('change', () => {
    const next = $('lesson-complete').checked;
    setLessonCompleted(selectedLesson, next);
    refreshCompletion();
    if (next) celebrateCompletion(selectedLesson, $('lesson-complete'));
    else window.LearningCelebration?.hide();
  });
  $('learning-form')?.addEventListener('change', event => {
    if (event.target.id !== 'learning-confirm') $('learning-confirm').checked = false;
    syncSettingsUI();
  });
  $('learning-form')?.addEventListener('input', () => syncSettingsUI());

  document.querySelectorAll('[data-track-chip]').forEach(button => button.addEventListener('click', () => {
    $('learning-track').value = button.dataset.trackChip;
    $('learning-confirm').checked = false;
    syncSettingsUI();
  }));
  document.querySelectorAll('[data-mode-tab]').forEach(button => button.addEventListener('click', () => {
    $('learning-mode').value = button.dataset.modeTab;
    $('learning-confirm').checked = false;
    syncSettingsUI();
  }));
  document.querySelectorAll('[data-weeks]').forEach(button => button.addEventListener('click', () => {
    $('learning-weeks').value = button.dataset.weeks;
    $('learning-confirm').checked = false;
    syncSettingsUI();
  }));
  document.querySelectorAll('[data-hours]').forEach(button => button.addEventListener('click', () => {
    $('learning-hours').value = button.dataset.hours;
    $('learning-confirm').checked = false;
    syncSettingsUI();
  }));

  $('learning-form')?.addEventListener('submit', async event => {
    event.preventDefault();
    if ($('create-plan').disabled || !$('learning-form').reportValidity()) return;
    const generation = ++planGeneration;
    planActivity?.start({
      kind: 'loading',
      title: isEn ? 'Generating study plan' : localeText('Đang sắp xếp kế hoạch học'),
      description: isEn ? 'Preserving prerequisite order and allocating lessons within your estimated time budget.' : 'Giữ thứ tự tiên quyết và phân bổ bài học theo quỹ thời gian ước tính.',
    });
    const request = {
      track: $('learning-track').value,
      mode: $('learning-mode').value,
      hours_per_week: Number($('learning-hours').value),
      weeks: Number($('learning-weeks').value),
      completed_lesson_ids: [...($('completed-lessons')?.querySelectorAll('input:checked') || [])].map(x => x.value),
      target_lesson_ids: [...($('target-lessons')?.querySelectorAll('input:checked') || [])].map(x => x.value),
      use_profile: $('learning-profile').checked,
      confirm_goal: $('learning-confirm').checked,
      ...(jdAnalysisId ? { jd_analysis_id: jdAnalysisId } : {}),
    };
    $('create-plan').disabled = true;
    $('create-plan').setAttribute('aria-busy', 'true');
    $('settings-error').hidden = true;
    try {
      const plan = await api.createLearningPlan(request, roadmapLanguage);
      if (generation !== planGeneration) return;
      const nextCompleted = new Set(request.completed_lesson_ids);
      for (const lesson of catalog.lessons) {
        if (completed.has(lesson.id) !== nextCompleted.has(lesson.id)) {
          setLessonCompleted(lesson.id, nextCompleted.has(lesson.id));
        }
      }
      writeStorage(planKey(), { request, form: formState(), plan });
      renderPlan(plan);
      settings?.close();
    } catch (error) {
      if (generation !== planGeneration) return;
      $('settings-error').textContent = error.message || (isEn ? 'Could not create plan. Your selections are preserved — please try again.' : 'Chưa tạo được kế hoạch. Hãy kiểm tra lại lựa chọn và thử lại.');
      $('settings-error').hidden = false;
    } finally {
      if (generation === planGeneration) {
        planActivity?.stop();
        $('create-plan').disabled = false;
        $('create-plan').removeAttribute('aria-busy');
      }
    }
  });

  $('lesson-search')?.addEventListener('input', () => { if (catalog) filterLessons(); });
  $('download-plan')?.addEventListener('click', () => {
    if (!lastPlan) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(lastPlan, null, 2)], { type: 'application/json;charset=utf-8' }));
    const a = node('a');
    a.href = url;
    a.download = `${roadmapLanguage}-backend-learning-plan.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  async function load() {
    catalogActivity?.start({
      kind: 'loading',
      title: isEn ? 'Opening learning workspace' : 'Đang mở lộ trình học tập',
      description: isEn ? 'Preparing stages, official readings, and verified practice exercises.' : 'Chuẩn bị 5 chặng học, bài đọc chính thức và bài thực hành có nguồn.',
    });
    $('learning-loading').hidden = false;
    $('learning-reload').hidden = true;
    $('learning-error').hidden = true;
    try {
      const [loadedCatalog, profile, activeServerPlan] = await Promise.all([
        api.getLearningCatalog(roadmapLanguage),
        typeof api.getProfile === 'function' ? api.getProfile().catch(() => null) : Promise.resolve(null),
        typeof api.getActiveLearningPath === 'function' ? api.getActiveLearningPath(roadmapLanguage).catch(() => null) : Promise.resolve(null),
      ]);
      rawCatalog = loadedCatalog;
      catalog = window.__I18N__?.localizeContent(loadedCatalog) || loadedCatalog;
      lessons = new Map(catalog.lessons.map(x => [x.id, x]));
      resources = new Map(catalog.resources.map(x => [x.id, x]));
      courses = new Map(catalog.courses.map(x => [x.id, x]));

      const phaseCount = new Set(catalog.lessons.map(lesson => lesson.phase)).size;
      if ($('roadmap-description')) {
        $('roadmap-description').textContent = isEn
          ? `${phaseCount} progressive stages from fundamentals to production operations, ordered by prerequisites and your weekly time budget (durations are estimates).`
          : `${phaseCount} chặng học từ nền tảng đến vận hành, sắp xếp theo quan hệ tiên quyết và quỹ giờ hàng tuần của bạn (thời lượng là ước tính).`;
      }
      if ($('phase-count-label')) {
        $('phase-count-label').textContent = isEn
          ? `${phaseCount} connected stages · Select a stage to inspect lessons.`
          : `${phaseCount} chặng liên thông · Chọn từng chặng để xem danh sách bài học.`;
      }
      renderProfileBanner(profile);

      const saved = readStorage(key(), readStorage(`interviewus.java-lessons.${catalog.version}`, []));
      completed = new Set(Array.isArray(saved) ? saved.filter(id => lessons.has(id)) : []);
      if (activeServerPlan && Array.isArray(activeServerPlan.completed_lesson_ids)) {
        for (const cid of activeServerPlan.completed_lesson_ids) {
          if (lessons.has(cid)) completed.add(cid);
        }
      }
      const savedChecks = readStorage(itemChecksKey(), readStorage(`interviewus.java-item-checks.${catalog.version}`, []));
      itemChecks = new Set(Array.isArray(savedChecks) ? savedChecks.filter(x => typeof x === 'string') : []);
      if (activeServerPlan && Array.isArray(activeServerPlan.completed_item_keys)) {
        for (const rawKey of activeServerPlan.completed_item_keys) {
          if (typeof rawKey !== 'string') continue;
          if (rawKey.startsWith('lesson:')) {
            const lid = rawKey.slice('lesson:'.length);
            if (lessons.has(lid)) completed.add(lid);
          } else if (lessons.has(rawKey)) {
            completed.add(rawKey);
          } else {
            itemChecks.add(rawKey);
          }
        }
      }
      for (const id of completed) for (const checkId of lessonCheckIds(lessons.get(id))) itemChecks.add(checkId);
      activePhase = catalog.lessons[0].phase;
      if ($('catalog-count')) {
        $('catalog-count').textContent = isEn
          ? `${catalog.lessons.length} lessons · ${catalog.lessons.reduce((n, l) => n + l.units.length, 0)} readings · ${catalog.lessons.reduce((n, l) => n + l.practices.length, 0)} practices`
          : `${catalog.lessons.length} bài học · ${catalog.lessons.reduce((n, l) => n + l.units.length, 0)} bài đọc · ${catalog.lessons.reduce((n, l) => n + l.practices.length, 0)} thực hành`;
      }
      renderChecks();

      const stored = readStorage(planKey(), readStorage(`interviewus.java-plan.${catalog.version}`, null));
      const unwrappedServerPlan = activeServerPlan?.active_plan || (Array.isArray(activeServerPlan?.ordered_lessons) ? activeServerPlan : null);
      const candidatePlan = (unwrappedServerPlan && Array.isArray(unwrappedServerPlan.ordered_lessons)) ? unwrappedServerPlan : stored?.plan;
      if (candidatePlan && Array.isArray(candidatePlan.ordered_lessons) && candidatePlan.ordered_lessons.every(x => lessons.has(x.lesson_id))) {
        if (stored?.form) restoreForm(stored.form);
        renderPlan(candidatePlan);
      } else {
        renderPhases();
        renderNodes();
        renderTodaySchedule();
        syncSettingsUI();
      }

      if ($('course-list')) {
        $('course-list').replaceChildren();
        for (const course of catalog.courses) {
          const block = node('details', null, 'v2-course-row');
          const title = node('summary', course.title);
          const body = node('div', null, 'stack');
          body.append(
            node('span', `${course.provider} · ${course.edition} · ${access[course.access] || course.access}`, 'text-muted'),
            node('p', course.notes, 'text-secondary'),
            sourceLink(course)
          );
          block.append(title, body);
          $('course-list').append(block);
        }
      }
      if ($('lesson-search')) $('lesson-search').setAttribute('aria-label', $('lesson-search').placeholder);
      if ($('catalog-provenance')) {
        $('catalog-provenance').textContent = isEn
          ? `Sources verified: ${catalog.researched_at} · ${catalog.title}. Self-marked progress is stored separately from interview scores.`
          : `Kiểm tra nguồn: ${catalog.researched_at} · ${catalog.title}. Tiến độ tự đánh dấu được lưu tách biệt với điểm phỏng vấn.`;
      }
      $('learning-content').hidden = false;

      const initial = location.hash.match(/^#lesson-((?:JB|PY)\d\d)$/);
      if (initial) openLesson(initial[1]);
    } catch (error) {
      $('learning-error').textContent = error.message || (isEn ? 'Could not load learning materials. Please try again.' : 'Chưa tải được học liệu. Hãy thử lại.');
      $('learning-error').hidden = false;
      $('learning-reload').hidden = false;
    } finally {
      catalogActivity?.stop();
      $('learning-loading').hidden = true;
    }
  }

  document.documentElement.dataset.learningLanguage = roadmapLanguage;
  function renderLanguageLabels() {
    if ($('roadmap-language-caption')) $('roadmap-language-caption').textContent = isEn ? `${languageName} Backend · Staged learning` : `${languageName} Backend · Học theo chặng`;
    if ($('phase-language-label')) $('phase-language-label').textContent = isEn ? `${languageName} Backend Roadmap` : `Lộ trình ${languageName} Backend`;
    if ($('phase-list')) $('phase-list').setAttribute('aria-label', isEn ? `${languageName} Backend stages` : `Các chặng ${languageName} Backend`);
    if ($('roadmap-role-label')) $('roadmap-role-label').textContent = `${languageName} Backend Developer`;
    if ($('roadmap-language-logo')) $('roadmap-language-logo').src = `/static/img/${roadmapLanguage}-mark.svg`;
    if ($('foundation-track-label')) $('foundation-track-label').textContent = isEn ? `${languageName} & SQL Fundamentals` : `Nền tảng ${languageName} & SQL`;
    if ($('backend-track-label')) $('backend-track-label').textContent = `${languageName} Backend Intern / Fresher`;
    if ($('learning-track')?.querySelector('[value="foundation"]')) $('learning-track').querySelector('[value="foundation"]').textContent = isEn ? `${languageName}, web & SQL fundamentals` : `Nền tảng ${languageName}, web và SQL`;
    if ($('learning-track')?.querySelector('[value="backend"]')) $('learning-track').querySelector('[value="backend"]').textContent = `${languageName} Backend Intern / Fresher`;
    if ($('lesson-search')) {
      $('lesson-search').placeholder = isEn
        ? (roadmapLanguage === 'python' ? 'Search Python, FastAPI, transaction…' : 'Search Java, Spring, transaction…')
        : (roadmapLanguage === 'python' ? 'Tìm Python, FastAPI, transaction…' : 'Tìm Java, Spring, transaction…');
    }
  }
  renderLanguageLabels();
  try { localStorage.setItem('interviewus.learning-tech', roadmapLanguage); } catch (_) {}
  document.querySelectorAll('button[data-roadmap-language]').forEach(button => {
    const active = button.dataset.roadmapLanguage === roadmapLanguage;
    button.setAttribute('aria-pressed', String(active));
    button.classList.toggle('is-active', active);
    button.addEventListener('click', () => {
      if (button.dataset.roadmapLanguage === roadmapLanguage) return;
      const target = new URL(location.href);
      target.searchParams.set('language', button.dataset.roadmapLanguage);
      target.hash = '';
      location.assign(target.href);
    });
  });
  document.addEventListener('ui:locale-changed', () => {
    isEn = document.documentElement.lang === 'en';
    refreshAccess();
    renderLanguageLabels();
    if (catalog) {
      const previousPhases = [...new Set(catalog.lessons.map(lesson => lesson.phase))];
      const phaseIndex = previousPhases.indexOf(activePhase);
      const savedForm = formState();
      const checkedCompleted = new Set([...($('completed-lessons')?.querySelectorAll('input:checked') || [])].map(input => input.value));
      catalog = window.__I18N__?.localizeContent(rawCatalog) || rawCatalog;
      lessons = new Map(catalog.lessons.map(item => [item.id, item]));
      resources = new Map(catalog.resources.map(item => [item.id, item]));
      courses = new Map(catalog.courses.map(item => [item.id, item]));
      activePhase = [...new Set(catalog.lessons.map(lesson => lesson.phase))][Math.max(0, phaseIndex)];
      renderChecks(); restoreForm(savedForm);
      for (const input of $('completed-lessons')?.querySelectorAll('input') || []) input.checked = checkedCompleted.has(input.value);
      renderPhases(); renderNodes(); renderTodaySchedule(); syncSettingsUI();
      if (reader?.open && selectedLesson) { const scroll = reader.scrollTop; openLesson(selectedLesson); reader.scrollTop = scroll; }
      if ($('course-list')) {
        $('course-list').replaceChildren();
        for (const course of catalog.courses) {
          const block = node('details', null, 'v2-course-row');
          const title = node('summary', course.title);
          const body = node('div', null, 'stack');
          body.append(
            node('span', `${course.provider} · ${course.edition} · ${access[course.access] || course.access}`, 'text-muted'),
            node('p', course.notes, 'text-secondary'),
            sourceLink(course)
          );
          block.append(title, body);
          $('course-list').append(block);
        }
      }
      if (lastPlan) renderPlan(lastPlan);
      const phaseCount = new Set(catalog.lessons.map(lesson => lesson.phase)).size;
      if ($('roadmap-description')) {
        $('roadmap-description').textContent = isEn
          ? `${phaseCount} progressive stages from fundamentals to production operations, ordered by prerequisites and your weekly time budget (durations are estimates).`
          : `${phaseCount} chặng học từ nền tảng đến vận hành, sắp xếp theo quan hệ tiên quyết và quỹ giờ hàng tuần của bạn (thời lượng là ước tính).`;
      }
      if ($('phase-count-label')) {
        $('phase-count-label').textContent = isEn
          ? `${phaseCount} connected stages · Select a stage to inspect lessons.`
          : `${phaseCount} chặng liên thông · Chọn từng chặng để xem danh sách bài học.`;
      }
    }
  });
  window.__I18N__?.registerGuard(() => !$('create-plan')?.hasAttribute('aria-busy'));
  enhanceSettingsSelects();
  $('learning-reload')?.addEventListener('click', load);
  load();
})();
