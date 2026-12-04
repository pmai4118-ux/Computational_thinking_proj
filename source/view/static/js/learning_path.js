(() => {
  "use strict";
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  let isEn = typeof document !== "undefined" && document.documentElement?.lang === "en";
  const api = window.InterviewApi;
  const $ = (id) => document.getElementById(id);
  const settings = $('learning-settings');
  const reader = $('lesson-dialog');
  const roadmapLanguage = (() => {
    const requested = new URLSearchParams(location.search).get('language');
    if (requested === 'python' || requested === 'java') return requested;
    if (/^#lesson-JB\d\d$/.test(location.hash)) return 'java';
    if (/^#lesson-PY\d\d$/.test(location.hash)) return 'python';
    try {
      const saved = localStorage.getItem('interviewus.learning-tech');
      if (saved === 'java' || saved === 'python') return saved;
    } catch (_) { /* Language selection also works without storage. */ }
    return 'python';
  })();
  const languageName = roadmapLanguage === 'python' ? 'Python' : 'Java';
  const catalogActivity = window.InterviewActivity?.mount('learning-activity', $('learning-loading'));
  const planActivity = window.InterviewActivity?.mount('plan-activity');
  let planGeneration = 0;
  let rawCatalog, catalog, lessons, resources, courses;
  let completed = new Set(), itemChecks = new Set(), activePhase = null, lastPlan = null, selectedLesson = null, snapshot = null;
  const normalize = (value) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = String(text);
    if (cls) el.className = cls;
    return el;
  };
  const key = () => `interviewus.${roadmapLanguage}-lessons.${catalog.version}`;
  const itemChecksKey = () => `interviewus.${roadmapLanguage}-item-checks.${catalog.version}`;
  const planKey = () => `interviewus.${roadmapLanguage}-plan.${catalog.version}`;
  function readStorage(name, fallback) { try { return JSON.parse(localStorage.getItem(name)) ?? fallback; } catch (_) { return fallback; } }
  function writeStorage(name, value) { try { localStorage.setItem(name, JSON.stringify(value)); } catch (_) { $('plan-status').textContent = localeText('Trình duyệt chưa lưu được tiến độ; lựa chọn vẫn được giữ trong trang này.'); } }
  function sourceLink(resource) {
    const a = node('a', resource.title);
    const url = new URL(resource.url);
    if (url.protocol !== 'https:') throw new Error(localeText('Nguồn học liệu không hợp lệ.'));
    a.href = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer';
    return a;
  }
  let access;
  function refreshAccess() {
    access = isEn
    ? {free_reading:'Free reading',free_public:'Free & public',free_reading_cloud_may_cost:'Free reading · cloud lab may cost',free_registration_announced_2024:'Free announced 2024 · registration required',paid_or_limited_preview:'Paid / limited preview',legacy_optional:'Legacy · optional supplement'}
    : {free_reading:localeText('Đọc miễn phí'),free_public:localeText('Miễn phí công khai'),free_reading_cloud_may_cost:localeText('Bài đọc miễn phí · cloud lab có thể mất phí'),free_registration_announced_2024:localeText('Thông báo miễn phí 2024 · cần đăng ký, chưa thử lab hiện tại'),paid_or_limited_preview:localeText('Trả phí / preview giới hạn'),legacy_optional:localeText('Tài liệu cũ · bổ trợ tùy chọn')};
  }
  refreshAccess();
  const PHASE_EN = {
    'Python nền tảng': 'Python Fundamentals',
    'Web & Dữ liệu Backend': 'Web & Backend Data',
    'Bất đồng bộ & Hiệu năng': 'Async & Performance',
    'Kiểm thử & Triển khai': 'Testing & Deployment',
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
      btn.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('[data-hours]').forEach((btn) => {
      const selected = Number(btn.dataset.hours) === hours;
      btn.classList.toggle('is-selected', selected);
      btn.setAttribute('aria-pressed', String(selected));
    });

    if ($('settings-weeks-summary')) $('settings-weeks-summary').textContent = isEn ? `${weeks} weeks prep` : `${weeks} tuần chuẩn bị`;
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
      const ids = new Set();
      const collect = (id) => {
        if (ids.has(id) || !lessons.has(id)) return;
        ids.add(id);
        for (const dep of lessons.get(id).prerequisite_ids) collect(dep);
      };
      const roots = selectedTargets.length ? selectedTargets : (catalog.tracks[track] || []);
      for (const id of roots) collect(id);
      let unitCount = 0;
      let practiceCount = 0;
      for (const id of ids) {
        const l = lessons.get(id);
        unitCount += l.units.length;
        practiceCount += l.practices.length;
      }
      $('settings-preview').textContent = isEn
        ? `${ids.size} lessons · ${unitCount} sub-lessons · ${practiceCount} practices`
        : `${ids.size} lesson · ${unitCount} bài học nhỏ · ${practiceCount} bài thực hành`;
    }
  }

  function renderProfileBanner(profile) {
    const pill = $('baseline-status-pill');
    const copy = $('baseline-summary-copy');
    const ctaLabel = $('baseline-start-label');
    const profileHint = $('settings-profile-hint');
    if (!pill || !copy || !ctaLabel) return;

    const entries = profile && Array.isArray(profile.entries) ? profile.entries : [];
    if (!entries.length) {
      pill.textContent = isEn ? 'Not taken yet' : localeText('Chưa làm kiểm tra đầu vào');
      copy.textContent = isEn
        ? 'Complete a 4-question mock interview to score against the rubric and identify skill gaps. Self-study progress is tracked separately.'
        : localeText('Thực hiện phiên phỏng vấn ảo 4 câu để đối chiếu rubric và ghi nhận điểm cần củng cố. Tiến độ tự học được theo dõi riêng với kết quả đánh giá.');
      ctaLabel.textContent = isEn ? 'Baseline assessment' : localeText('Kiểm tra đầu vào');
      if (profileHint) profileHint.textContent = isEn ? 'No completed evaluations on this browser yet.' : localeText('Chưa có phiên đánh giá hoàn tất trên trình duyệt này.');
      return;
    }

    const met = entries.filter((e) => e.state === 'observed_strength').length;
    const needs = entries.filter((e) => e.state === 'needs_practice').length;
    const unresolved = entries.filter((e) => e.state === 'insufficient_evidence').length;
    pill.textContent = isEn ? `Observed ${entries.length} skills · ${met} met` : `Đã quan sát ${entries.length} kỹ năng · ${met} đạt`;
    copy.textContent = isEn
      ? `From your profile: ${met} strengths, ${needs} need practice, ${unresolved} unresolved. You can retake the assessment anytime.`
      : `Kết quả từ hồ sơ trình duyệt: ${met} kỹ năng đạt, ${needs} cần củng cố, ${unresolved} chưa đủ căn cứ. Có thể làm kiểm tra lại để cập nhật hồ sơ.`;
    ctaLabel.textContent = isEn ? 'Retake assessment' : localeText('Kiểm tra lại');
    if (profileHint) {
      profileHint.textContent = needs > 0
        ? (isEn ? `${needs} skills need practice and can be prioritized in your roadmap.` : `Đang có ${needs} kỹ năng cần củng cố phù hợp để ưu tiên vào lộ trình.`)
        : (isEn ? 'No priority skill gaps detected in your current profile.' : localeText('Chưa phát hiện điểm thiếu cần ưu tiên từ hồ sơ hiện tại.'));
    }
  }

  function invalidate() {
    $('learning-confirm').checked = false;
    if (lastPlan) { $('plan-status').textContent = localeText('Lựa chọn đã đổi. Kế hoạch bên dưới thuộc lần xác nhận trước; hãy tạo lại để cập nhật.'); $('download-plan').hidden = true; }
  }
  function progress() {
    if (!$('self-progress') && !$('self-progress-ring') && !$('self-progress-count')) return;
    const ids = new Set();
    function include(id) { if(ids.has(id)||!lessons.has(id))return; ids.add(id); for(const dep of lessons.get(id).prerequisite_ids)include(dep); }
    for(const id of (lastPlan ? lastPlan.target_lesson_ids : catalog.tracks[$('learning-track').value]))include(id);
    const done = [...ids].filter(id => completed.has(id)).length;
    const pct = ids.size ? Math.round(done / ids.size * 100) : 0;
    if ($('self-progress')) $('self-progress').textContent = `${pct}%`;
    if ($('self-progress-ring')) $('self-progress-ring').style.setProperty('--progress', `${pct}%`);
    if ($('self-progress-count')) $('self-progress-count').textContent = window.__I18N__?.t('display.self_progress', {done,total:ids.size}) ?? `${done}/${ids.size}`;
  }
  function renderChecks() {
    $('completed-lessons').replaceChildren(); $('target-lessons').replaceChildren();
    for (const lesson of catalog.lessons) {
      for (const host of ['completed-lessons','target-lessons']) {
        const label = node('label', null, 'learning-check');
        const input = document.createElement('input'); input.type = 'checkbox'; input.value = lesson.id;
        input.checked = host === 'completed-lessons' && completed.has(lesson.id);
        label.append(input, node('span', `${lesson.id} — ${lesson.title}`)); $(host).append(label);
      }
    }
  }
  const PHASE_ICONS = roadmapLanguage === 'python'
    ? ['terminal', 'database', 'bolt', 'verified']
    : ['terminal', 'database', 'layers', 'cloud_sync', 'workspace_premium'];
  function renderPhases() {
    const phases = [...new Set(catalog.lessons.map(x => x.phase))];
    $('phase-list').replaceChildren();
    phases.forEach((phase,index) => {
      const group = catalog.lessons.filter(x => x.phase === phase);
      const done = group.filter(x=>completed.has(x.id)).length;
      const pct = group.length ? Math.round((done / group.length) * 100) : 0;
      const button = node('button', null, `phase-button${activePhase === phase ? ' is-active' : ''}${done === group.length ? ' is-complete' : ''}`);
      button.type = 'button'; button.setAttribute('aria-pressed', String(activePhase === phase));

      const iconWrap = node('span', null, 'phase-icon-badge');
      iconWrap.append(glyph(PHASE_ICONS[index] || 'folder_open'));

      const body = node('span', null, 'phase-body');
      const meter = node('span', null, 'phase-meter');
      const fill = node('span', null, 'phase-meter__fill');
      fill.style.width = `${pct}%`;
      meter.append(fill);
      body.append(
        node('strong', phaseLabel(phase)),
        node('small', isEn ? `${done}/${group.length} lessons · ${pct}%${index === 4 ? ' · optional' : ''}` : `${done}/${group.length} bài · ${pct}%${index === 4 ? ' · tùy chọn' : ''}`),
        meter
      );

      const badge = node('span', null, 'phase-num-pill');
      if (done === group.length) {
        badge.append(glyph('check'));
      } else {
        badge.textContent = String(index + 1).padStart(2, '0');
      }

      button.append(iconWrap, body, badge);
      button.addEventListener('click', () => { activePhase=phase; $('lesson-search').value=''; renderPhases(); filterLessons(); });
      $('phase-list').append(button);
    });
  }
  function renderNodes() {
    const planItems = new Map((lastPlan?.ordered_lessons || []).map(x=>[x.lesson_id,x]));
    const current = lastPlan ? lessons.get(lastPlan.ordered_lessons.find(x=>!completed.has(x.lesson_id))?.lesson_id) : catalog.lessons.find(x=>!completed.has(x.id));
    const order = lastPlan ? [...lastPlan.ordered_lessons.map(x=>lessons.get(x.lesson_id)), ...catalog.lessons.filter(x=>!planItems.has(x.id))] : catalog.lessons;
    $('lesson-list').replaceChildren();
    for (const lesson of order) {
      const done=completed.has(lesson.id), item=planItems.get(lesson.id), needs=lesson.prerequisite_ids.filter(id=>!completed.has(id));
      const checkIds = lessonCheckIds(lesson);
      const checkedCount = checkIds.filter(checkId => itemChecks.has(checkId)).length;
      const inProgress = !done && checkedCount > 0;
      const row=node('article',null,`learning-lesson${done?' is-complete':''}${inProgress?' is-in-progress':''}${current?.id===lesson.id?' is-current':''}${needs.length?' has-prerequisites':''}`);
      row.id=`lesson-${lesson.id}`; row.dataset.phase=lesson.phase;
      row.dataset.search=normalize(`${lesson.id} ${lesson.title} ${lesson.phase} ${lesson.skill_ids.join(' ')} ${lesson.units.map(x=>x.title).join(' ')}`);
      const bubble=node('button',null,'lesson-node');bubble.type='button';bubble.setAttribute('aria-label',`${isEn ? 'Open' : 'Mở'} ${lesson.id}: ${lesson.title}`);bubble.append(node('small', isEn ? 'Lesson' : localeText('Bài')),node('strong',lesson.id.slice(2)));bubble.addEventListener('click',()=>openLesson(lesson.id));
      const card=node('div',null,'lesson-card');
      const meta=node('div',null,'lesson-card-meta');meta.append(node('span',phaseLabel(lesson.phase),'stitch-eyebrow'));
      const state = done
        ? (isEn ? 'Completed' : localeText('Đã tự đánh dấu'))
        : inProgress
          ? (isEn ? 'In progress' : localeText('Đang học dở'))
          : item?.status === 'deferred'
            ? (isEn ? 'Over budget' : localeText('Chưa đủ quỹ thời gian'))
            : item?.status === 'partially_scheduled'
              ? (isEn ? 'Partially scheduled' : localeText('Xếp lịch một phần'))
              : current?.id === lesson.id
                ? (isEn ? 'Start here' : localeText('Bắt đầu từ đây'))
                : lastPlan && !item
                  ? (isEn ? 'Outside plan' : localeText('Ngoài kế hoạch'))
                  : lesson.optional
                    ? (isEn ? 'Optional' : 'Tùy chọn')
                    : (isEn ? 'Lesson' : localeText('Bài học'));
      meta.append(node('span',state,`lesson-state${done?' is-done':inProgress?' is-in-progress':''}`));
      const trigger=node('button',lesson.title,'lesson-trigger');trigger.type='button';trigger.addEventListener('click',()=>openLesson(lesson.id));
      const descText = isEn
        ? `${lesson.units.length} sub-lessons · ${lesson.practices.length} sourced practices`
        : `${lesson.units.length} bài học nhỏ · ${lesson.practices.length} bài thực hành có nguồn`;
      card.append(meta,node('h3',null),node('p',descText,'lesson-description'));card.querySelector('h3').append(trigger);
      if(needs.length)card.append(node('p',`${isEn ? 'Prerequisites: ' : localeText('Nên học trước: ')}${needs.join(', ')}`,'lesson-prerequisite'));
      const percent = done ? 100 : checkIds.length ? Math.round(checkedCount / checkIds.length * 100) : 0;
      const progressBlock = node('div', null, 'lesson-progress');
      const progressCopy = node('div', null, 'lesson-progress__copy');
      progressCopy.append(node('span', isEn ? 'Completed' : localeText('Đã hoàn thành')), node('strong', `${percent}%`, 'lesson-progress__value'));
      const meter = node('progress', null, 'lesson-progress__meter');
      meter.max = 100;
      meter.value = percent;
      meter.setAttribute('aria-label', `${lesson.id}: ${percent}%`);
      progressBlock.title = isEn ? 'Based on your self-marked readings and practices.' : localeText('Theo bài đọc và thực hành bạn tự đánh dấu; không phải đánh giá năng lực.');
      progressBlock.append(progressCopy, meter);
      card.append(progressBlock);

      const footer = node('div', null, 'lesson-card-footer');
      const duration = node('span', null, 'lesson-duration-tag');
      duration.append(glyph('schedule'), node('span', isEn ? `${lesson.estimated_minutes} min est.` : `${lesson.estimated_minutes} phút ước tính`));
      const actions = node('div', null, 'lesson-card-actions');
      const action=node('button',done?(isEn?'Review lesson →':localeText('Xem lại bài học →')):(isEn?'Open lesson →':localeText('Mở bài học →')),current?.id===lesson.id?'btn btn--primary':'lesson-open');action.type='button';action.addEventListener('click',()=>openLesson(lesson.id));
      const completeButton = node('button', null, `btn btn--secondary lesson-complete-toggle${done ? ' is-checked' : ''}`);
      completeButton.type = 'button';
      completeButton.setAttribute('aria-pressed', String(done));
      completeButton.setAttribute('aria-label', `${isEn ? 'Mark completed' : localeText('Đánh dấu đã học')}: ${lesson.title}`);
      completeButton.title = done ? (isEn ? 'Unmark lesson' : localeText('Bỏ đánh dấu toàn bộ lesson')) : (isEn ? 'Mark all readings and practices completed' : localeText('Đánh dấu toàn bộ bài đọc và thực hành đã học'));
      completeButton.append(glyph(done ? 'check_circle' : 'radio_button_unchecked'), node('span', done ? (isEn ? 'Completed' : localeText('Đã học')) : (isEn ? 'Mark completed' : localeText('Đánh dấu đã học'))));
      completeButton.addEventListener('click', () => {
        const next = !completed.has(lesson.id);
        setLessonCompleted(lesson.id, next);
        refreshCompletion();
        const anchor = $(`lesson-${lesson.id}`)?.querySelector('.lesson-complete-toggle');
        anchor?.focus();
        if (next) celebrateCompletion(lesson.id, anchor);
        else window.LearningCelebration?.hide();
      });
      actions.append(action, completeButton);
      footer.append(duration, actions);
      card.append(footer);
      row.append(bubble,card);$('lesson-list').append(row);
    }
    filterLessons(); progress();
  }
  function filterLessons() {
    const term=normalize($('lesson-search').value.trim());let count=0;
    document.querySelectorAll('.learning-lesson').forEach(row=>{row.hidden=term?!row.dataset.search.includes(term):row.dataset.phase!==activePhase;if(!row.hidden){row.dataset.side=String(count%2);count++;}});
    const group=catalog.lessons.filter(x=>x.phase===activePhase);
    $('active-phase-title').textContent = term ? (isEn ? 'Search results' : localeText('Kết quả tìm kiếm')) : phaseLabel(activePhase);
    $('phase-progress-label').textContent = term
      ? (isEn ? `${count} lessons` : `${count} bài học`)
      : (isEn ? `${group.filter(x=>completed.has(x.id)).length}/${group.length} completed` : `${group.filter(x=>completed.has(x.id)).length}/${group.length} đã tự đánh dấu`);
    $('lesson-filter-status').textContent = isEn ? `Showing ${count}/${catalog.lessons.length} lessons` : `Hiển thị ${count}/${catalog.lessons.length} lesson`;
    let empty=$('no-lessons');if(!empty){empty=node('p',isEn?'No lessons found. Try another keyword.':localeText('Không tìm thấy bài học. Hãy thử một từ khóa khác.'),'empty-state');empty.id='no-lessons';$('lesson-list').append(empty);}empty.hidden=count>0;
  }
  function glyph(name, cls = 'material-symbols-outlined') {
    const span = node('span', name, cls);
    span.setAttribute('aria-hidden', 'true');
    return span;
  }

  function lessonCheckIds(lesson) {
    const readings = lesson.units.flatMap((unit, unitIndex) => unit.reading_ids.map(rid =>
      `${lesson.id}:u:${unit.id || unitIndex}:${resources.get(rid).id || rid}`
    ));
    return [...readings, ...lesson.practices.map((_, index) => `${lesson.id}:p:${index}`)];
  }

  function celebrateCompletion(id, anchor) {
    const lesson = lessons.get(id);
    const checkIds = lessonCheckIds(lesson);
    const count = checkIds.filter(checkId => itemChecks.has(checkId)).length;
    $('learning-completion-announcement').textContent = completed.has(id)
      ? (isEn ? `Marked ${lesson.title} as completed.` : `Đã tự đánh dấu hoàn thành ${lesson.title}.`)
      : (isEn ? `${lesson.title}: ${count}/${checkIds.length} items marked.` : `${lesson.title}: ${count}/${checkIds.length} mục đã tự đánh dấu.`);
    window.LearningCelebration?.show({
      whole: completed.has(id),
      anchor,
    });
  }

  function setLessonCompleted(id, done) {
    if (done) completed.add(id);
    else completed.delete(id);
    for (const checkId of lessonCheckIds(lessons.get(id))) {
      if (done) itemChecks.add(checkId);
      else itemChecks.delete(checkId);
    }
    writeStorage(key(), [...completed]);
    writeStorage(itemChecksKey(), [...itemChecks]);
  }

  function refreshCompletion() {
    invalidate();
    renderNodes();
    renderPhases();
    renderTodaySchedule();
    if (selectedLesson) $('lesson-complete').checked = completed.has(selectedLesson);
    reader.querySelectorAll('[data-check-id]').forEach(button => {
      const checked = itemChecks.has(button.dataset.checkId);
      button.classList.toggle('is-checked', checked);
      button.setAttribute('aria-pressed', String(checked));
      button.title = checked
        ? (isEn ? 'Marked as completed' : localeText('Đã tự đánh dấu hoàn thành mục này'))
        : (isEn ? 'Mark this item as viewed' : localeText('Đánh dấu đã xem mục này'));
    });
  }

  function createCheckButton(checkId, label) {
    const checked = itemChecks.has(checkId);
    const btn = node('button', null, `stitch-check-btn${checked ? ' is-checked' : ''}`);
    btn.type = 'button';
    btn.dataset.checkId = checkId;
    btn.setAttribute('aria-pressed', String(checked));
    btn.setAttribute('aria-label', label);
    btn.title = checked ? localeText('Đã tự đánh dấu hoàn thành mục này') : localeText('Đánh dấu đã xem mục này');
    btn.append(glyph('check'));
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

  function makeExternalButton(url, titleText, cls = 'stitch-source-cta') {
    const a = sourceLink({ url, title: '' });
    a.className = cls;
    a.replaceChildren(node('span', titleText), glyph('open_in_new', 'material-symbols-outlined stitch-external-icon'));
    return a;
  }

  function buildSectionHeader(titleText, rightNode) {
    const head = node('div', null, 'lesson-section-head');
    const left = node('div', null, 'lesson-section-head__left');
    const accent = node('span', null, 'lesson-section-accent');
    accent.setAttribute('aria-hidden', 'true');
    left.append(accent, node('h3', titleText, 'reader-heading'));
    head.append(left);
    if (rightNode) head.append(rightNode);
    return head;
  }

  function openLesson(id) {
    const lesson = lessons.get(id);
    if (!lesson) return;
    selectedLesson = id;
    $('lesson-dialog-meta').textContent = `${id} · ${phaseLabel(lesson.phase)}`;
    $('lesson-dialog-title').textContent = lesson.title;

    const descHost = $('lesson-dialog-description');
    descHost.replaceChildren();
    const specs = [
      ['auto_stories', isEn ? `${lesson.units.length} sub-lessons` : `${lesson.units.length} bài học nhỏ`],
      ['terminal', isEn ? `${lesson.practices.length} practices` : `${lesson.practices.length} bài thực hành`],
      ['schedule', isEn ? `${lesson.estimated_minutes} min est.` : `${lesson.estimated_minutes} phút ước tính`],
    ];
    specs.forEach(([iconName, text], idx) => {
      const span = node('span', null, 'lesson-spec-item');
      span.append(glyph(iconName, 'material-symbols-outlined lesson-spec-icon'), node('span', text));
      descHost.append(span);
      if (idx < specs.length - 1) descHost.append(node('span', '•', 'lesson-spec-sep'));
    });

    const prereqHost = $('lesson-dialog-prereq');
    if (prereqHost) {
      prereqHost.replaceChildren();
      prereqHost.hidden = lesson.prerequisite_ids.length === 0;
      if (lesson.prerequisite_ids.length) {
        const iconTile = node('span', null, 'lesson-prereq-icon');
        iconTile.setAttribute('aria-hidden', 'true');
        iconTile.append(glyph('school'));
        const content = node('div', null, 'lesson-prereq-links');
        content.append(node('span', isEn ? 'Prerequisites:' : localeText('Nên học trước:'), 'lesson-prereq-label'));
        for (const dep of lesson.prerequisite_ids) {
          const depLesson = lessons.get(dep);
          const a = node('button', null, 'lesson-prereq-chip');
          a.type = 'button';
          a.append(
            node('span', `${dep} – ${depLesson ? depLesson.title : dep}`),
            glyph('arrow_outward', 'material-symbols-outlined lesson-prereq-arrow')
          );
          a.addEventListener('click', () => openLesson(dep));
          content.append(a);
        }
        prereqHost.append(iconTile, content);
      }
    }

    const host = $('lesson-body');
    host.replaceChildren();

    const readingSection = node('section', null, 'lesson-reader-section');
    readingSection.append(buildSectionHeader(
      isEn ? 'Source readings & guides' : localeText('Bài đọc & blog tại nguồn'),
      node('span', isEn ? 'OFFICIAL DOCS' : 'TÀI LIỆU CHÍNH THỨC', 'lesson-section-kicker')
    ));
    const list = node('ol', null, 'learning-units-list');
    lesson.units.forEach((unit, unitIndex) => {
      const li = node('li', null, 'unit-card');
      const idxBadge = node('span', String(unitIndex + 1).padStart(2, '0'), 'unit-index-badge');
      const unitMain = node('div', null, 'unit-card__main');
      unitMain.append(node('h4', unit.title, 'unit-card__title'));

      for (const rid of unit.reading_ids) {
        const r = resources.get(rid);
        const block = node('div', null, 'learning-reading');
        const info = node('div', null, 'learning-reading__info');
        const metaRow = node('div', null, 'learning-reading__meta');
        const metaItems = [
          node('strong', r.provider, 'reading-provider'),
          node('span', access[r.access] || r.access),
          node('span', r.language, 'reading-lang-pill'),
        ];
        if (r.edition) {
          const editionLabel = r.edition === 'rolling_checked_2026'
            ? (isEn ? 'Updated 2026' : 'Cập nhật 2026')
            : r.edition;
          metaItems.push(node('span', editionLabel, 'reading-edition'));
        }
        metaItems.forEach((item, idx) => {
          metaRow.append(item);
          if (idx < metaItems.length - 1) metaRow.append(node('span', '•', 'reading-dot'));
        });
        info.append(metaRow);

        const dateParts = [];
        if (r.publication_date) dateParts.push(isEn ? `Published: ${r.publication_date}` : `Công bố: ${r.publication_date}`);
        if (r.updated_date) dateParts.push(isEn ? `Updated: ${r.updated_date}` : `Cập nhật: ${r.updated_date}`);
        const verifiedLine = node('div', null, 'learning-reading__verified');
        verifiedLine.append(
          glyph('verified_user', 'material-symbols-outlined reading-verified-icon'),
          node('span', isEn
            ? `Source verified: ${r.verified_at}${dateParts.length ? ` · ${dateParts.join(' · ')}` : ''}`
            : `Kiểm tra nguồn: ${r.verified_at}${dateParts.length ? ` · ${dateParts.join(' · ')}` : ''}`)
        );
        info.append(verifiedLine);

        if (r.alternative_url) {
          const alt = makeExternalButton(r.alternative_url, isEn ? 'Official backup source' : localeText('Nguồn dự phòng chính thức'), 'reading-alt-link');
          info.append(alt);
        }

        const actions = node('div', null, 'learning-reading__actions');
        actions.append(
          makeExternalButton(r.url, r.title, 'stitch-source-cta'),
          createCheckButton(`${id}:u:${unit.id || unitIndex}:${r.id || rid}`, isEn ? `Mark ${r.title} as completed` : `Đánh dấu hoàn thành ${r.title}`)
        );
        block.append(info, actions);
        unitMain.append(block);
      }

      li.append(idxBadge, unitMain);
      list.append(li);
    });
    readingSection.append(list);
    host.append(readingSection);

    const practiceShell = node('section', null, 'practice-section-shell');
    practiceShell.append(buildSectionHeader(
      isEn ? 'Applied practice exercises' : localeText('Bài thực hành áp dụng'),
      node('span', isEn ? `${lesson.practices.length} practices` : `${lesson.practices.length} bài thực hành`, 'accent-pill practice-count-pill')
    ));
    const practiceList = node('div', null, 'practice-card-stack');
    lesson.practices.forEach((practice, pIdx) => {
      const block = node('article', null, 'learning-practice');
      const cardHead = node('div', null, 'practice-card-head');
      const kindText = practice.kind === 'project_original'
        ? (isEn ? 'Project-authored exercise' : localeText('Bài vận dụng do nhóm biên soạn'))
        : practice.kind === 'official_assignment'
          ? (isEn ? 'Official source exercise' : localeText('Bài tập gốc tại nguồn'))
          : (isEn ? 'Source example / lab' : 'Ví dụ / lab trong nguồn');
      const kindIcon = practice.kind === 'project_original' ? 'assignment' : 'code_blocks';
      const kindPill = node('span', null, `practice-kind-pill${practice.kind === 'project_original' ? ' is-original' : ''}`);
      kindPill.append(glyph(kindIcon, 'material-symbols-outlined practice-kind-icon'), node('span', kindText));
      cardHead.append(
        kindPill,
        createCheckButton(`${id}:p:${pIdx}`, isEn ? `Mark ${practice.title} as completed` : `Đánh dấu hoàn thành ${practice.title}`)
      );

      const copyWrap = node('div', null, 'practice-card-copy');
      copyWrap.append(node('h4', practice.title), node('p', practice.instructions));

      block.append(cardHead, copyWrap);

      if (practice.resource_ids && practice.resource_ids.length) {
        if (practice.kind === 'project_original') {
          const refGroup = node('div', null, 'practice-refs-group');
          refGroup.append(node('span', isEn ? 'RELATED REFERENCES:' : 'TÀI LIỆU THAM KHẢO LIÊN QUAN:', 'practice-refs-label'));
          const refRow = node('div', null, 'practice-refs-row');
          practice.resource_ids.forEach((rid) => {
            const r = resources.get(rid);
            const pill = sourceLink({ url: r.url, title: '' });
            pill.className = 'practice-ref-pill';
            pill.replaceChildren(
              glyph('menu_book', 'material-symbols-outlined practice-ref-icon'),
              node('span', r.title),
              glyph('open_in_new', 'material-symbols-outlined stitch-external-icon')
            );
            refRow.append(pill);
          });
          refGroup.append(refRow);
          block.append(refGroup);
        } else {
          const primaryRes = resources.get(practice.resource_ids[0]);
          const actionBox = node('div', null, 'practice-action-box');
          const boxLeft = node('div', null, 'practice-action-box__info');
          const iconTile = node('span', null, 'practice-action-icon');
          iconTile.setAttribute('aria-hidden', 'true');
          iconTile.append(glyph('terminal'));
          const boxText = node('div', null, 'practice-action-text');
          boxText.append(
            node('strong', primaryRes.title),
            node('small', `${primaryRes.provider} · ${access[primaryRes.access] || primaryRes.access}`)
          );
          boxLeft.append(iconTile, boxText);
          const primaryCta = makeExternalButton(primaryRes.url, isEn ? 'Open practice source' : localeText('Mở nguồn thực hành'), 'btn btn--primary stitch-practice-cta');
          actionBox.append(boxLeft, primaryCta);
          block.append(actionBox);

          if (practice.resource_ids.length > 1) {
            const extraRow = node('div', null, 'practice-refs-row');
            practice.resource_ids.slice(1).forEach((rid) => {
              const r = resources.get(rid);
              const pill = makeExternalButton(r.url, r.title, 'practice-ref-pill');
              extraRow.append(pill);
            });
            block.append(extraRow);
          }
        }
      }

      const costLine = node('p', null, 'practice-cost-note');
      costLine.append(
        glyph(practice.kind === 'project_original' ? 'verified' : 'info', 'material-symbols-outlined practice-note-icon'),
        node('span', practice.cost_note)
      );
      block.append(costLine);
      practiceList.append(block);
    });
    practiceShell.append(practiceList);
    host.append(practiceShell);

    const courseBox = node('details', null, 'lesson-course-details');
    const courseSummary = node('summary', null, 'lesson-course-summary');
    const summaryLeft = node('span', null, 'lesson-course-summary__left');
    summaryLeft.append(glyph('arrow_right', 'material-symbols-outlined lesson-course-arrow'), node('span', isEn ? 'Reference courses for this lesson' : localeText('Khóa học tham khảo cho lesson này')));
    courseSummary.append(summaryLeft, node('span', isEn ? `${lesson.course_ids.length} courses` : `${lesson.course_ids.length} khóa học`, 'lesson-course-count'));
    courseBox.append(courseSummary);

    const courseRows = node('div', null, 'lesson-course-list');
    for (const cid of lesson.course_ids) {
      const course = courses.get(cid);
      const row = node('div', null, 'lesson-course-item');
      const left = node('div', null, 'lesson-course-item__info');
      left.append(glyph('smart_display', 'material-symbols-outlined lesson-course-video-icon'));
      const textWrap = node('div');
      textWrap.append(
        node('strong', course.title),
        node('small', `${access[course.access] || course.access} · ${course.edition}`)
      );
      left.append(textWrap);
      row.append(left, makeExternalButton(course.url, isEn ? 'View course' : 'Xem khóa học', 'stitch-source-cta stitch-source-cta--compact'));
      courseRows.append(row);
    }
    courseBox.append(courseRows);
    host.append(courseBox);

    if (lesson.completion_note) {
      const note = node('p', null, 'lesson-completion-note learning-note');
      note.append(glyph('verified', 'material-symbols-outlined practice-note-icon'), node('span', lesson.completion_note));
      host.append(note);
    }

    $('lesson-complete').checked = completed.has(id);
    const index = catalog.lessons.findIndex((x) => x.id === id);
    $('next-lesson').hidden = index === catalog.lessons.length - 1;
    if (!reader.open) reader.showModal();
    else reader.scrollTop = 0;
    history.replaceState(null, '', `#lesson-${id}`);
  }
  function renderPlan(plan) {
    plan = window.__I18N__?.localizeContent(plan) || plan;
    lastPlan=plan;const host=$('plan-result');host.replaceChildren();
    const facts=node('div',null,'learning-facts');for(const [value,label] of [[plan.ordered_lessons.length,isEn?'lessons to study':'lesson cần học'],[Math.round(plan.total_estimated_minutes/6)/10,isEn?'est. hours':localeText('giờ ước tính')],[plan.estimated_weeks,isEn?'weeks in budget':'tuần theo quỹ giờ']]){const fact=node('div');fact.append(node('strong',value),node('small',label));facts.append(fact);}host.append(facts);
    if(!plan.feasible)host.append(node('p',isEn?`Short by ${plan.shortfall_minutes} minutes. Deferred lessons remain in the roadmap.`:`Còn thiếu ${plan.shortfall_minutes} phút. Các bài chưa đủ thời gian vẫn nằm trong lộ trình.`,'learning-warning'));
    const detail=node('details',null,'plan-details');detail.append(node('summary',isEn?'View study order and weekly schedule':localeText('Xem thứ tự học và phân bổ theo tuần')));
    const ordered=node('ol');for(const item of plan.ordered_lessons){const li=node('li'),a=node('button',`${item.lesson_id} — ${item.title}`,'plan-lesson-link');a.type='button';a.addEventListener('click',()=>openLesson(item.lesson_id));const statusLabel=item.status==='scheduled'?(isEn?'Scheduled':localeText('Đã xếp đủ')):item.status==='deferred'?(isEn?'Deferred':localeText('Đang hoãn')):(isEn?'Partial':localeText('Xếp một phần'));li.append(a,node('small',isEn?`${item.allocated_minutes}/${item.estimated_minutes} min · ${statusLabel}`:`${item.allocated_minutes}/${item.estimated_minutes} phút · ${statusLabel}`));ordered.append(li);}detail.append(ordered);
    const weeks=node('div',null,'schedule-list');for(const slot of plan.schedule)weeks.append(node('span',isEn?`Week ${slot.week}: ${slot.lesson_id} · ${slot.minutes} min`:`Tuần ${slot.week}: ${slot.lesson_id} · ${slot.minutes} phút`));detail.append(weeks);for(const warning of plan.warnings)detail.append(node('p',warning,'learning-note'));host.append(detail);
    $('plan-status').textContent=plan.feasible?(isEn?'Study plan created within your confirmed budget.':localeText('Đã tạo kế hoạch phù hợp quỹ thời gian đã xác nhận.')):(isEn?'Partial plan created; adjust your time budget or targets.':localeText('Đã tạo kế hoạch một phần; hãy điều chỉnh quỹ thời gian hoặc mục tiêu.'));$('download-plan').hidden=false;
    $('budget-chip').textContent=isEn?`${$('learning-hours').value} hrs/week · ${$('learning-weeks').value} wks`:`${$('learning-hours').value} giờ/tuần · ${$('learning-weeks').value} tuần`;
    if($('plan-config-tag')){$('plan-config-tag').textContent=isEn?'Configured':localeText('Đã thiết lập');$('plan-config-tag').className='plan-status-tag is-configured';}
    renderNodes();renderPhases();renderTodaySchedule();
  }
  const todayDialog = $('today-schedule-dialog');
  function renderTodaySchedule() {
    const summaryEl = $('today-schedule-summary');
    const tasksPanel = $('today-panel-tasks');
    const weekPanel = $('today-panel-week');
    if (!catalog || !lessons || !summaryEl || !tasksPanel || !weekPanel) return;

    const candidateLessons = lastPlan
      ? lastPlan.ordered_lessons.map((item) => ({ lesson: lessons.get(item.lesson_id), item })).filter((x) => x.lesson)
      : catalog.lessons.filter((l) => l.phase === activePhase).map((l) => ({ lesson: l, item: null }));

    const pending = candidateLessons.filter((x) => !completed.has(x.lesson.id));
    const todayItems = (pending.length ? pending : candidateLessons).slice(0, 3);
    const totalMinutes = todayItems.reduce((sum, x) => sum + (x.item?.allocated_minutes || x.lesson.estimated_minutes || 0), 0);
    const doneToday = todayItems.filter((x) => completed.has(x.lesson.id)).length;

    summaryEl.textContent = pending.length
      ? (isEn
          ? `${todayItems.length} tasks for today · ~${totalMinutes} min (${doneToday}/${todayItems.length} done)`
          : `${todayItems.length} việc cần làm hôm nay · ~${totalMinutes} phút (${doneToday}/${todayItems.length} đã xong)`)
      : (isEn ? 'You have completed every lesson in this stage!' : localeText('Bạn đã hoàn thành hết các bài trong chặng này!'));

    tasksPanel.replaceChildren();
    const stats = node('div', null, 'today-stats-row');
    stats.append(
      node('span', isEn ? `${todayItems.length} priority items` : `${todayItems.length} mục ưu tiên`, 'pill'),
      node('span', isEn ? `~${totalMinutes} min est.` : `~${totalMinutes} phút ước tính`, 'pill'),
      node('span', lastPlan ? (isEn ? 'Personalized plan' : localeText('Theo lộ trình cá nhân hóa')) : (isEn ? `Stage: ${phaseLabel(activePhase)}` : `Theo chặng ${activePhase}`), 'accent-pill')
    );
    tasksPanel.append(stats);

    const list = node('div', null, 'today-task-list');
    for (const { lesson, item } of todayItems) {
      const done = completed.has(lesson.id);
      const row = node('div', null, `today-task-item${done ? ' is-done' : ''}`);
      const info = node('div', null, 'today-task-item__info');
      info.append(
        node('span', `${lesson.id} · ${phaseLabel(lesson.phase)}`, 'stitch-eyebrow'),
        node('strong', lesson.title),
        node('small', isEn
          ? `${lesson.units.length} sub-lessons · ${item?.allocated_minutes || lesson.estimated_minutes} min`
          : `${lesson.units.length} bài học nhỏ · ${item?.allocated_minutes || lesson.estimated_minutes} phút`)
      );
      const action = node('button', done ? (isEn ? 'Review' : localeText('Xem lại')) : (isEn ? 'Study now →' : 'Học ngay →'), done ? 'btn btn--secondary' : 'btn btn--primary');
      action.type = 'button';
      action.addEventListener('click', () => {
        todayDialog?.close();
        openLesson(lesson.id);
      });
      row.append(info, action);
      list.append(row);
    }
    tasksPanel.append(list);

    weekPanel.replaceChildren();
    if (lastPlan && Array.isArray(lastPlan.schedule) && lastPlan.schedule.length) {
      const weekList = node('div', null, 'today-week-list');
      for (const slot of lastPlan.schedule.slice(0, 8)) {
        const l = lessons.get(slot.lesson_id);
        const row = node('div', null, 'today-week-row');
        row.append(
          node('span', isEn ? `Week ${slot.week}` : `Tuần ${slot.week}`, 'accent-pill'),
          node('strong', l ? `${slot.lesson_id} — ${l.title}` : slot.lesson_id),
          node('small', isEn ? `${slot.minutes} min` : `${slot.minutes} phút`)
        );
        weekList.append(row);
      }
      weekPanel.append(weekList);
    } else {
      weekPanel.append(node('p', isEn
        ? 'No personalized plan configured yet. Click "Configure roadmap" to allocate lessons by week.'
        : localeText('Chưa thiết lập lộ trình cá nhân hóa. Bấm "Thiết lập lộ trình" để phân bổ bài học theo tuần.'), 'learning-note'));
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
    switchTodayTab('tasks');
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
  function formState(){return {track:$('learning-track').value,mode:$('learning-mode').value,hours:$('learning-hours').value,weeks:$('learning-weeks').value,profile:$('learning-profile').checked,targets:[...$('target-lessons').querySelectorAll('input:checked')].map(x=>x.value)};}
  function restoreForm(state){if(!state)return;for(const field of ['track','mode','hours','weeks'])$('learning-'+field).value=state[field];$('learning-profile').checked=state.profile;for(const input of $('target-lessons').querySelectorAll('input'))input.checked=state.targets?.includes(input.value)||false;syncSettingsUI();}
  function openSettings(){snapshot=formState();renderChecks();restoreForm(snapshot);syncSettingsUI();settings.showModal();$('settings-error').hidden=true;}
  function cancelPlan(){planGeneration++;planActivity?.stop();window.InterviewActivity?.buttonBusy($('create-plan'),false);}
  function cancelSettings(){cancelPlan();restoreForm(snapshot);settings.close();}
  $('open-learning-settings').addEventListener('click',openSettings);
  $('close-learning-settings').addEventListener('click',cancelSettings);$('cancel-learning-settings').addEventListener('click',cancelSettings);
  settings.addEventListener('cancel',()=>{cancelPlan();restoreForm(snapshot);});
  function closeReader(){history.replaceState(null,'',location.pathname+location.search);reader.close();}
  $('close-lesson').addEventListener('click',closeReader);
  reader.addEventListener('cancel',event=>{event.preventDefault();closeReader();});
  reader.addEventListener('close',()=>{history.replaceState(null,'',location.pathname+location.search);const trigger=$(`lesson-${selectedLesson}`)?.querySelector('.lesson-trigger');if(trigger&&!trigger.closest('[hidden]'))trigger.focus();});
  $('next-lesson').addEventListener('click',()=>{const index=catalog.lessons.findIndex(x=>x.id===selectedLesson);if(index>=0&&index<catalog.lessons.length-1)openLesson(catalog.lessons[index+1].id);});
  $('lesson-complete').addEventListener('change', () => {
    const next = $('lesson-complete').checked;
    setLessonCompleted(selectedLesson, next);
    refreshCompletion();
    if (next) celebrateCompletion(selectedLesson, $('lesson-complete'));
    else window.LearningCelebration?.hide();
  });
  $('learning-form').addEventListener('change',event=>{if(event.target.id!=='learning-confirm')$('learning-confirm').checked=false;syncSettingsUI();});
  $('learning-form').addEventListener('input',()=>syncSettingsUI());
  document.querySelectorAll('[data-track-chip]').forEach(button=>button.addEventListener('click',()=>{$('learning-track').value=button.dataset.trackChip;$('learning-confirm').checked=false;syncSettingsUI();}));
  document.querySelectorAll('[data-mode-tab]').forEach(button=>button.addEventListener('click',()=>{$('learning-mode').value=button.dataset.modeTab;$('learning-confirm').checked=false;syncSettingsUI();}));
  document.querySelectorAll('[data-weeks]').forEach(button=>button.addEventListener('click',()=>{$('learning-weeks').value=button.dataset.weeks;$('learning-confirm').checked=false;syncSettingsUI();}));
  document.querySelectorAll('[data-hours]').forEach(button=>button.addEventListener('click',()=>{$('learning-hours').value=button.dataset.hours;$('learning-confirm').checked=false;syncSettingsUI();}));
  $('learning-form').addEventListener('submit',async event=>{
    event.preventDefault();if($('create-plan').disabled||!$('learning-form').reportValidity())return;
    const generation=++planGeneration;
    planActivity?.start({
      kind:'loading',
      title:isEn?'Generating study plan':localeText('Đang sắp xếp kế hoạch học'),
      description:isEn?'Preserving prerequisite order and allocating lessons within your time budget.':localeText('Giữ thứ tự tiên quyết và phân bổ các bài theo quỹ thời gian bạn vừa xác nhận.'),
    });
    const request={track:$('learning-track').value,mode:$('learning-mode').value,hours_per_week:Number($('learning-hours').value),weeks:Number($('learning-weeks').value),completed_lesson_ids:[...$('completed-lessons').querySelectorAll('input:checked')].map(x=>x.value),target_lesson_ids:[...$('target-lessons').querySelectorAll('input:checked')].map(x=>x.value),use_profile:$('learning-profile').checked,confirm_goal:$('learning-confirm').checked};
    $('create-plan').disabled=true;$('create-plan').setAttribute('aria-busy','true');$('settings-error').hidden=true;
    try{const plan=await api.createLearningPlan(request,roadmapLanguage);if(generation!==planGeneration)return;const nextCompleted=new Set(request.completed_lesson_ids);for(const lesson of catalog.lessons){if(completed.has(lesson.id)!==nextCompleted.has(lesson.id))setLessonCompleted(lesson.id,nextCompleted.has(lesson.id));}writeStorage(planKey(),{request,form:formState(),plan});renderPlan(plan);settings.close();}
    catch(error){if(generation!==planGeneration)return;$('settings-error').textContent=error.message||(isEn?'Could not create plan. Your selections are preserved — please try again.':localeText('Chưa tạo được kế hoạch. Các lựa chọn vẫn được giữ, hãy thử lại.'));$('settings-error').hidden=false;}
    finally{if(generation===planGeneration){planActivity?.stop();$('create-plan').disabled=false;$('create-plan').removeAttribute('aria-busy');}}
  });
  $('lesson-search').addEventListener('input',()=>{if(catalog)filterLessons();});
  $('download-plan').addEventListener('click',()=>{if(!lastPlan)return;const url=URL.createObjectURL(new Blob([JSON.stringify(lastPlan,null,2)],{type:'application/json;charset=utf-8'}));const a=node('a');a.href=url;a.download=`${roadmapLanguage}-backend-learning-plan.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});

  async function load(){
    catalogActivity?.start({
      kind:'loading',
      title:isEn?'Opening learning workspace':localeText('Đang mở không gian học tập'),
      description:isEn?'Preparing stages, readings, and verified practice exercises.':localeText('Chuẩn bị các chặng, bài đọc và bài thực hành có nguồn cho bạn.'),
    });
    $('learning-loading').hidden=false;$('learning-reload').hidden=true;$('learning-error').hidden=true;
    try{
      const [loadedCatalog, profile] = await Promise.all([
        api.getLearningCatalog(roadmapLanguage),
        typeof api.getProfile === 'function' ? api.getProfile().catch(() => null) : Promise.resolve(null),
      ]);
      rawCatalog=loadedCatalog;catalog=window.__I18N__?.localizeContent(loadedCatalog) || loadedCatalog;lessons=new Map(catalog.lessons.map(x=>[x.id,x]));resources=new Map(catalog.resources.map(x=>[x.id,x]));courses=new Map(catalog.courses.map(x=>[x.id,x]));
      const phaseCount = new Set(catalog.lessons.map(lesson => lesson.phase)).size;
      $('roadmap-description').textContent = isEn ? `${phaseCount} stages · ${catalog.lessons.length} lessons` : `${phaseCount} chặng · ${catalog.lessons.length} bài học`;
      $('phase-count-label').textContent = isEn ? `${phaseCount} stages` : `${phaseCount} chặng học`;
      renderProfileBanner(profile);
      const saved=readStorage(key(),readStorage(`interviewus.java-lessons.${catalog.version}`,[]));completed=new Set(Array.isArray(saved)?saved.filter(id=>lessons.has(id)):[]);
      const savedChecks=readStorage(itemChecksKey(),readStorage(`interviewus.java-item-checks.${catalog.version}`,[]));itemChecks=new Set(Array.isArray(savedChecks)?savedChecks.filter(x=>typeof x==='string'):[]);
      // Older saved lessons only recorded completion at the lesson level.
      for (const id of completed) for (const checkId of lessonCheckIds(lessons.get(id))) itemChecks.add(checkId);
      activePhase=catalog.lessons[0].phase;
      $('catalog-count').textContent = isEn
        ? `${catalog.lessons.length} lessons · ${catalog.lessons.reduce((n,l)=>n+l.units.length,0)} sub-lessons · ${catalog.lessons.reduce((n,l)=>n+l.practices.length,0)} practices`
        : `${catalog.lessons.length} lessons · ${catalog.lessons.reduce((n,l)=>n+l.units.length,0)} bài học nhỏ · ${catalog.lessons.reduce((n,l)=>n+l.practices.length,0)} thực hành`;
      renderChecks();const stored=readStorage(planKey(),readStorage(`interviewus.java-plan.${catalog.version}`,null));
      if(stored?.plan?.catalog_version===catalog.version&&Array.isArray(stored.plan.ordered_lessons)&&stored.plan.ordered_lessons.every(x=>lessons.has(x.lesson_id))){restoreForm(stored.form);renderPlan(stored.plan);if(JSON.stringify([...completed].sort())!==JSON.stringify([...stored.plan.completed_lesson_ids].sort()))invalidate();}else{renderPhases();renderNodes();renderTodaySchedule();syncSettingsUI();}
      $('course-list').replaceChildren();for(const course of catalog.courses){const block=node('details',null,'learning-course');const title=node('summary',course.title);block.append(title,node('span',access[course.access]||course.access,'learning-state'),node('p',`${course.provider} · ${course.edition}`),node('p',course.notes),sourceLink(course));$('course-list').append(block);}
      $('lesson-search').setAttribute('aria-label', $('lesson-search').placeholder);
      const enCatalogTitle = roadmapLanguage === 'python'
        ? 'Python Backend roadmap curated from open-source and official documentation'
        : 'Java Backend roadmap curated from open-source and official documentation';
      $('catalog-provenance').textContent = isEn
        ? `Sources verified ${catalog.researched_at}. ${enCatalogTitle}. Self-marked progress does not certify mastery.`
        : `Kiểm tra nguồn ${catalog.researched_at}. ${catalog.title}. Tiến độ tự khai không xác nhận thành thạo.`;
      $('learning-content').hidden=false;
      const initial=location.hash.match(/^#lesson-((?:JB|PY)\d\d)$/);if(initial)openLesson(initial[1]);
    }catch(error){$('learning-error').textContent=error.message||(isEn?'Could not load learning materials. Please try again.':localeText('Chưa tải được học liệu. Hãy thử lại.'));$('learning-error').hidden=false;$('learning-reload').hidden=false;}
    finally{catalogActivity?.stop();$('learning-loading').hidden=true;}
  }
  document.documentElement.dataset.learningLanguage = roadmapLanguage;
  function renderLanguageLabels() {
  $('roadmap-language-caption').textContent = isEn ? `${languageName} Backend · Staged learning` : `${languageName} Backend · Học theo chặng`;
  $('phase-language-label').textContent = isEn ? `${languageName} Backend Roadmap` : `Lộ trình Backend ${languageName}`;
  $('phase-list').setAttribute('aria-label', isEn ? `${languageName} Backend stages` : `Các chặng ${languageName} Backend`);
  $('roadmap-role-label').textContent = `${languageName} Backend Developer`;
  $('roadmap-language-logo').src = `/static/img/${roadmapLanguage}-mark.svg`;
  $('foundation-track-label').textContent = isEn ? `${languageName} & SQL Fundamentals` : `Nền tảng ${languageName} & SQL`;
  $('backend-track-label').textContent = `${languageName} Backend Intern / Fresher`;
  $('learning-track').querySelector('[value="foundation"]').textContent = isEn ? `${languageName}, web & SQL fundamentals` : `Nền tảng ${languageName}, web và SQL`;
  $('learning-track').querySelector('[value="backend"]').textContent = `${languageName} Backend Intern / Fresher`;
  $('lesson-search').placeholder = isEn
    ? (roadmapLanguage === 'python' ? 'Search Python, FastAPI, asyncio…' : 'Search Java, Spring, transaction…')
    : (roadmapLanguage === 'python' ? 'Tìm Python, FastAPI, asyncio…' : 'Tìm Java, Spring, transaction…');
  }
  renderLanguageLabels();
  try { localStorage.setItem('interviewus.learning-tech', roadmapLanguage); } catch (_) { /* Optional preference. */ }
  document.querySelectorAll('button[data-roadmap-language]').forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.roadmapLanguage === roadmapLanguage));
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
      const checkedCompleted = new Set([...$('completed-lessons').querySelectorAll('input:checked')].map(input => input.value));
      catalog = window.__I18N__?.localizeContent(rawCatalog) || rawCatalog;
      lessons = new Map(catalog.lessons.map(item => [item.id, item]));
      resources = new Map(catalog.resources.map(item => [item.id, item]));
      courses = new Map(catalog.courses.map(item => [item.id, item]));
      activePhase = [...new Set(catalog.lessons.map(lesson => lesson.phase))][Math.max(0, phaseIndex)];
      renderChecks(); restoreForm(savedForm);
      for (const input of $('completed-lessons').querySelectorAll('input')) input.checked = checkedCompleted.has(input.value);
      renderPhases(); renderNodes(); renderTodaySchedule(); syncSettingsUI();
      if (reader.open && selectedLesson) { const scroll = reader.scrollTop; openLesson(selectedLesson); reader.scrollTop = scroll; }
      $('course-list').replaceChildren();
      for (const course of catalog.courses) {
        const block=node('details',null,'learning-course');
        block.append(node('summary',course.title),node('span',access[course.access]||course.access,'learning-state'),node('p',`${course.provider} · ${course.edition}`),node('p',course.notes),sourceLink(course));
        $('course-list').append(block);
      }
      if (lastPlan) renderPlan(lastPlan);
      const phaseCount = new Set(catalog.lessons.map(lesson => lesson.phase)).size;
      $('roadmap-description').textContent = isEn ? `${phaseCount} stages · ${catalog.lessons.length} lessons` : `${phaseCount} chặng · ${catalog.lessons.length} bài học`;
      $('phase-count-label').textContent = isEn ? `${phaseCount} stages` : `${phaseCount} chặng học`;
    }
  });
  window.__I18N__?.registerGuard(() => !$('create-plan').hasAttribute('aria-busy'));
  enhanceSettingsSelects();
  $('learning-reload').addEventListener('click',load);load();
})();
