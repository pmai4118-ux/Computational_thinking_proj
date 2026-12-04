/* Question Bank presentation: safe DOM rendering, native dialog, i18n chrome, and optional guidance. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const grid = $('qb-grid');
  if (!grid) return;
  const isEn = document.documentElement.lang === 'en';
  const canViewGuidance = grid.dataset.accountAuthenticated === 'true';
  const cards = [...grid.querySelectorAll('.qb-card')];
  const chips = [...document.querySelectorAll('.qb-chip')];
  const rail = $('qb-filter-scroll');
  const input = $('qb-search-input');
  const languageSelect = $('qb-language');
  const clearSearchBtn = $('qb-search-clear');
  const difficulty = $('qb-difficulty');
  const modal = $('qb-modal');
  const content = $('qb-modal-details');
  const practiceButton = $('qb-modal-practice-btn');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  const MSG = isEn ? {
    labels: {
      programming_knowledge: 'Programming Knowledge',
      technical_case: 'Technical Case',
      algorithm_explanation: 'Algorithm Explanation',
      ai_code_review: 'Technical Reasoning',
    },
    difficultyLabels: {
      foundational: 'Foundational',
      applied: 'Applied',
      intermediate: 'Intermediate',
      advanced: 'Advanced',
    },
    allQuestions: 'All questions',
    showingCount: (count, total) => `Showing ${count}/${total} questions`,
    actionFailed: 'Could not complete the action. Please try again.',
    openingPractice: 'Opening practice…',
    practiceError: 'Could not open practice session.',
    practiceRetryHint: 'You can try again.',
    practiceLabel: 'Practice this',
    newTab: '(opens in new tab)',
    tabAria: 'Question details',
    tabContent: 'Question',
    tabInfo: 'Info & source',
    defaultCategory: 'Technical question',
    difficultyPrefix: 'Difficulty: ',
    sourceMissing: 'Not available',
    sourceBtn: label => `Source: ${label}`,
    idPrefix: 'ID:',
    versionLabel: v => `Version ${v}`,
    promptHeading: 'Prompt',
    skillsAria: 'Skills',
    infoHeading: 'Question metadata',
    infoCode: 'Question ID',
    infoVersion: 'Version',
    infoSkills: 'Skills',
    infoDifficulty: 'Difficulty',
    constraintsHeading: 'Key constraints',
    sourceHeading: 'Reference source',
    openOriginal: 'Open original source',
    viewLicense: 'View license',
    authorLabel: 'Author',
    sourceLabel: 'Source',
    licenseLabel: 'License',
    revisionLabel: 'Revision',
    noLink: 'No link available',
    noSourceInfo: 'No source metadata available for this question.',
    rubricTitle: 'Evaluation rubric',
    criteriaCount: n => `${n} criteria`,
    expectedEvidence: 'Expected evidence',
    scoringLevels: 'Scoring levels',
    scoreUnit: s => `${s} pts`,
    noCriteria: 'No rubric criteria published for this question yet.',
    hintsTitle: 'Reference hints',
    hintsCount: n => `${n} levels`,
    noHintsTag: 'No hints yet',
    noHintsBody: 'No specific hints for this question. State your assumptions, constraints, and verification plan.',
    loginNotice: 'Sign in to view the rubric, hints, and start practicing this question.',
    loginCta: 'Sign in to continue',
    loading: 'Loading question…',
    loadError: 'Could not load the question. Please retry; your filters are preserved.',
    retry: 'Retry loading',
  } : {
    labels: {
      programming_knowledge: 'Kiến thức lập trình',
      technical_case: 'Tình huống kỹ thuật',
      algorithm_explanation: 'Giải thích thuật toán',
      ai_code_review: 'Lập luận kỹ thuật',
    },
    difficultyLabels: {
      foundational: 'Nền tảng',
      applied: 'Vận dụng',
      intermediate: 'Trung bình',
      advanced: 'Nâng cao',
    },
    allQuestions: 'Tất cả câu hỏi',
    showingCount: (count, total) => `Hiển thị ${count}/${total} câu hỏi`,
    actionFailed: 'Chưa thực hiện được thao tác. Hãy thử lại.',
    openingPractice: 'Đang mở bài luyện…',
    practiceError: 'Chưa mở được bài luyện.',
    practiceRetryHint: 'Bạn có thể thử lại.',
    practiceLabel: 'Luyện câu này',
    newTab: '(mở tab mới)',
    tabAria: 'Chi tiết câu hỏi',
    tabContent: 'Nội dung',
    tabInfo: 'Thông tin & nguồn',
    defaultCategory: 'Câu hỏi kỹ thuật',
    difficultyPrefix: 'Độ khó: ',
    sourceMissing: 'Chưa có thông tin',
    sourceBtn: label => `Nguồn: ${label}`,
    idPrefix: 'ID:',
    versionLabel: v => `Phiên bản ${v}`,
    promptHeading: 'Đề bài',
    skillsAria: 'Kỹ năng',
    infoHeading: 'Thông tin câu hỏi',
    infoCode: 'Mã câu hỏi',
    infoVersion: 'Phiên bản',
    infoSkills: 'Kỹ năng',
    infoDifficulty: 'Độ khó',
    constraintsHeading: 'Ràng buộc cần lưu ý',
    sourceHeading: 'Nguồn tham khảo',
    openOriginal: 'Mở tài liệu gốc',
    viewLicense: 'Xem giấy phép',
    authorLabel: 'Tác giả',
    sourceLabel: 'Nguồn',
    licenseLabel: 'Giấy phép',
    revisionLabel: 'Revision',
    noLink: 'Chưa có liên kết',
    noSourceInfo: 'Chưa có thông tin nguồn cho câu hỏi này.',
    rubricTitle: 'Tiêu chí đánh giá · Rubric',
    criteriaCount: n => `${n} tiêu chí`,
    expectedEvidence: 'Bằng chứng cần thể hiện',
    scoringLevels: 'Các mức đánh giá',
    scoreUnit: s => `${s} điểm`,
    noCriteria: 'Chưa có tiêu chí được công bố cho câu này.',
    hintsTitle: 'Gợi ý tham khảo',
    hintsCount: n => `${n} cấp độ`,
    noHintsTag: 'Chưa có gợi ý riêng',
    noHintsBody: 'Chưa có gợi ý riêng cho câu này. Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án.',
    loginNotice: 'Đăng nhập để xem Rubric, gợi ý và bắt đầu luyện câu hỏi này.',
    loginCta: 'Đăng nhập để tiếp tục',
    loading: 'Đang mở câu hỏi…',
    loadError: 'Chưa tải được câu hỏi. Hãy thử lại; các bộ lọc vẫn được giữ.',
    retry: 'Thử tải lại',
  };

  const normalize = text => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };

  // Format only explicit Markdown spans; question text never becomes HTML.
  function formatPrompt(node, value) {
    if (window.InterviewMarkdown) {
      return window.InterviewMarkdown.formatInline(node, value);
    }
    const text = String(value ?? '');
    const parts = document.createDocumentFragment();
    let start = 0;
    for (const match of text.matchAll(/`([^`\n]+)`/g)) {
      parts.append(document.createTextNode(text.slice(start, match.index)));
      parts.append(element('code', 'qb-inline-code', match[1]));
      start = match.index + match[0].length;
    }
    parts.append(document.createTextNode(text.slice(start)));
    node.replaceChildren(parts);
  }

  cards.forEach(card => {
    card.querySelectorAll('.qb-card__title, .qb-card__excerpt').forEach(text => formatPrompt(text, text.textContent));
  });

  let category = 'all', selectedQuestion = null, returnFocus = null;
  let requestController = null, requestVersion = 0, practicePending = false;
  const searchable = new Map(cards.map(card => [card, normalize(`${card.querySelector('.qb-card__question').textContent} ${card.querySelector('.qb-card__skills').textContent} ${card.dataset.id} ${card.dataset.company || ''} ${MSG.labels[card.dataset.category] || ''}`)]));

  function updateClearSearch() {
    if (clearSearchBtn) clearSearchBtn.hidden = !input.value.trim();
  }

  function filter({ syncUrl = true, animate = false } = {}) {
    const term = normalize(input.value.trim());
    const langVal = document.documentElement.lang;
    updateClearSearch();
    let count = 0;
    cards.forEach(card => {
      const visible = (category === 'all' || card.dataset.category === category)
        && (langVal === 'all' || card.dataset.language === langVal)
        && (difficulty.value === 'all' || card.dataset.difficulty === difficulty.value)
        && (!term || searchable.get(card).includes(term));
      const wasHidden = card.hidden;
      card.hidden = !visible;
      if (visible) count++;
      if (visible && wasHidden && animate && !reducedMotion.matches) {
        card.animate([{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 160, easing: 'ease-out' });
      }
    });
    chips.forEach(chip => {
      const active = chip.dataset.category === category;
      chip.classList.toggle('is-active', active);
      chip.setAttribute('aria-pressed', String(active));
    });
    rail.dataset.category = category;
    $('qb-count-display').textContent = MSG.showingCount(count, cards.length);
    $('qb-results-heading').textContent = category === 'all' ? MSG.allQuestions : MSG.labels[category];
    $('qb-empty').hidden = count > 0;
    if (syncUrl) {
      const url = new URL(location.href);
      if (category === 'all') url.searchParams.delete('category'); else url.searchParams.set('category', category);
      url.searchParams.delete('question_language');
      if (input.value.trim()) url.searchParams.set('q', input.value.trim()); else url.searchParams.delete('q');
      if (difficulty.value === 'all') url.searchParams.delete('difficulty'); else url.searchParams.set('difficulty', difficulty.value);
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    }
  }

  function restoreFilters() {
    const params = new URLSearchParams(location.search);
    category = chips.some(chip => chip.dataset.category === params.get('category')) ? params.get('category') : 'all';
    if (languageSelect) languageSelect.value = ['vi', 'en'].includes(params.get('question_language')) ? params.get('question_language') : 'all';
    input.value = params.get('q') || '';
    difficulty.value = [...difficulty.options].some(option => option.value === params.get('difficulty')) ? params.get('difficulty') : 'all';
    filter({ syncUrl: false });
  }

  chips.forEach((chip, index) => {
    chip.addEventListener('click', () => { category = chip.dataset.category; filter({ animate: true }); });
    chip.addEventListener('keydown', event => {
      const next = ['ArrowRight', 'ArrowDown'].includes(event.key)
        ? (index + 1) % chips.length
        : ['ArrowLeft', 'ArrowUp'].includes(event.key)
          ? (index + chips.length - 1) % chips.length
          : event.key === 'Home' ? 0 : event.key === 'End' ? chips.length - 1 : null;
      if (next === null) return;
      event.preventDefault();
      chips[next].focus();
      chips[next].click();
      chips[next].scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: reducedMotion.matches ? 'instant' : 'smooth' });
    });
  });

  input.addEventListener('input', () => filter());
  if (clearSearchBtn) {
    clearSearchBtn.addEventListener('click', () => {
      input.value = '';
      filter({ animate: true });
      input.focus();
    });
  }
  if (languageSelect) languageSelect.addEventListener('change', () => filter({ animate: true }));
  difficulty.addEventListener('change', () => filter({ animate: true }));
  $('qb-reset-filters').addEventListener('click', () => { input.value = ''; category = 'all'; if (languageSelect) languageSelect.value = 'all'; difficulty.value = 'all'; filter({ animate: true }); input.focus(); });
  window.addEventListener('popstate', restoreFilters);

  async function json(url, options = {}) {
    const response = await fetch(url, { ...options, headers: { ...options.headers, 'X-Display-Locale': document.documentElement.lang } });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : MSG.actionFailed);
    return result;
  }

  async function practice(id, button) {
    if (!id || practicePending) return;
    practicePending = true;
    const original = button.textContent;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = MSG.openingPractice;
    $('qb-page-error').hidden = true;
    try {
      const data = await json(`/api/questions/${encodeURIComponent(id)}/practice`, { method: 'POST' });
      location.assign(data.redirect_url);
    } catch (error) {
      const message = `${error.message || MSG.practiceError} ${MSG.practiceRetryHint}`;
      if (modal.open) {
        let box = content.querySelector('.qb-action-error');
        if (!box) { box = element('p', 'qb-action-error alert alert--error'); box.setAttribute('role', 'alert'); content.append(box); }
        box.textContent = message;
        box.scrollIntoView({ block: 'nearest' });
      } else {
        $('qb-page-error').textContent = message;
        $('qb-page-error').hidden = false;
      }
      button.disabled = false;
      button.removeAttribute('aria-busy');
      button.textContent = original;
      practicePending = false;
    }
  }

  function disclosure(title, count, id) {
    const details = element('details', 'ui-disclosure');
    details.id = id;
    const summary = element('summary');
    summary.append(element('span', '', title), element('span', 'ui-disclosure__count', count));
    const body = element('div', 'ui-disclosure__body');
    details.append(summary, body);
    return { details, body };
  }

  function list(items) {
    const ul = element('ul');
    (items || []).forEach(text => {
      const li = element('li');
      formatPrompt(li, text);
      ul.append(li);
    });
    return ul;
  }

  function webLink(value, label, className = '') {
    try {
      const url = new URL(value);
      if (!['https:', 'http:'].includes(url.protocol)) return null;
      const link = element('a', className, label);
      link.href = url.href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.setAttribute('aria-label', `${label} ${MSG.newTab}`);
      return link;
    } catch { return null; }
  }

  function detailTabs() {
    const tabs = element('div', 'qb-detail-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', MSG.tabAria);
    const panels = [], buttons = [];
    [MSG.tabContent, MSG.tabInfo].forEach((label, index) => {
      const button = element('button', 'qb-detail-tab', label);
      button.type = 'button'; button.id = `qb-detail-tab-${index}`;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-controls', `qb-detail-panel-${index}`);
      const panel = element('div', 'qb-detail-panel');
      panel.id = `qb-detail-panel-${index}`; panel.tabIndex = 0;
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', button.id);
      buttons.push(button); panels.push(panel); tabs.append(button);
    });
    let activeIndex = -1;
    const select = (index, focus = false) => {
      const animate = activeIndex >= 0 && activeIndex !== index && !reducedMotion.matches;
      buttons.forEach((button, i) => {
        button.setAttribute('aria-selected', String(i === index));
        button.tabIndex = i === index ? 0 : -1;
        panels[i].hidden = i !== index;
      });
      if (activeIndex !== index) content.scrollTop = 0;
      activeIndex = index;
      if (animate) {
        panels[index].getAnimations().forEach(animation => animation.cancel());
        panels[index].animate([{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: 'cubic-bezier(.23, 1, .32, 1)' });
      }
      if (focus) buttons[index].focus();
    };
    buttons.forEach((button, i) => {
      button.addEventListener('click', () => select(i));
      button.addEventListener('keydown', event => {
        const next = event.key === 'ArrowRight'
          ? (i + 1) % buttons.length
          : event.key === 'ArrowLeft'
            ? (i + buttons.length - 1) % buttons.length
            : event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1 : null;
        if (next === null) return;
        event.preventDefault(); select(next, true);
      });
    });
    select(0);
    content.append(tabs, ...panels);
    return { main: panels[0], info: panels[1], showInfo: () => select(1, true) };
  }

  function renderQuestion(q) {
    content.replaceChildren();
    modal.dataset.category = q.category;
    const tabs = detailTabs();
    const sheet = element('section', 'qb-question-sheet');
    sheet.setAttribute('aria-labelledby', 'qb-question-sheet-title');
    const heading = element('div', 'qb-question-heading');
    heading.append(element('span', 'qb-tag', MSG.labels[q.category] || MSG.defaultCategory));
    if (q.difficulty) heading.append(element('span', 'qb-difficulty', `${MSG.difficultyPrefix}${MSG.difficultyLabels[q.difficulty] || q.difficulty}`));
    const references = element('div', 'qb-card__references qb-question-references');
    const sourceLabel = q.source?.author?.split(',')[0] || q.source?.id || MSG.sourceMissing;
    const sourceButton = element('button', 'qb-source-tag', MSG.sourceBtn(sourceLabel));
    sourceButton.type = 'button';
    sourceButton.addEventListener('click', tabs.showInfo);
    const idTag = element('span', 'qb-id-tag');
    const idValue = element('span', 'qb-id-tag__value');
    String(q.id || '').split(/([._])/).forEach(part => {
      if (!part) return;
      idValue.append(document.createTextNode(part));
      if (part === '.' || part === '_') idValue.append(document.createElement('wbr'));
    });
    idTag.append(element('span', '', MSG.idPrefix), document.createTextNode(' '), idValue);
    references.append(idTag, sourceButton, element('span', 'qb-version-tag', MSG.versionLabel(q.version)));
    const title = element('h3', 'qb-question-sheet__title', MSG.promptHeading);
    title.id = 'qb-question-sheet-title';
    const prompt = element('p', 'qb-question-prompt');
    formatPrompt(prompt, q.prompt);
    sheet.append(heading, references, title, prompt);
    if (q.language && q.language !== document.documentElement.lang) {
      sheet.append(element('p', 'qb-modal-note', window.__I18N__?.t('content.display_adaptation') || 'Display translation of the original question; scoring criteria remain unchanged.'));
    }
    if (q.code) { const pre = element('pre', 'qb-code'); pre.append(element('code', '', q.code)); sheet.append(pre); }
    if (q.skill_labels?.length) {
      const skills = element('ul', 'qb-skill-list qb-question-skills');
      skills.setAttribute('aria-label', MSG.skillsAria);
      q.skill_labels.forEach(skill => skills.append(element('li', '', skill)));
      sheet.append(skills);
    }
    tabs.main.append(sheet);
    const info = element('section', 'qb-facts-sheet');
    info.id = 'qb-information';
    info.append(element('h3', '', MSG.infoHeading));
    const facts = element('dl', 'qb-information');
    [
      [MSG.infoCode, q.id, true],
      [MSG.infoVersion, q.version, false],
      [MSG.infoSkills, (q.skill_labels || []).join(' · '), false],
      [MSG.infoDifficulty, MSG.difficultyLabels[q.difficulty] || q.difficulty, false],
    ].forEach(([label, value, breakOnTokens]) => {
      const row = element('div');
      const dd = element('dd');
      if (breakOnTokens && value) {
        String(value).split(/([._])/).forEach(part => {
          if (!part) return;
          dd.append(document.createTextNode(part));
          if (part === '.' || part === '_') dd.append(document.createElement('wbr'));
        });
      } else {
        dd.textContent = value || MSG.sourceMissing;
      }
      row.append(element('dt', '', label), dd);
      facts.append(row);
    });
    info.append(facts);
    if (q.constraints?.length) { info.append(element('h4', '', MSG.constraintsHeading), list(q.constraints)); }
    tabs.info.append(info);
    const sourceCard = element('section', 'qb-facts-sheet qb-source-sheet');
    sourceCard.append(element('h3', '', MSG.sourceHeading));
    if (q.source) {
      const sourceFacts = element('dl', 'qb-information');
      const sourceLink = webLink(q.source.url, MSG.openOriginal);
      const licenseLink = webLink(q.source.license_url, q.source.license_identifier || MSG.viewLicense);
      [
        [MSG.authorLabel, q.source.author],
        [MSG.sourceLabel, sourceLink || MSG.noLink],
        [MSG.licenseLabel, licenseLink || q.source.license_identifier],
        [MSG.revisionLabel, q.source.revision],
      ].forEach(([label, value]) => {
        const row = element('div'), description = element('dd');
        if (value instanceof Node) description.append(value); else description.textContent = value || MSG.sourceMissing;
        row.append(element('dt', '', label), description); sourceFacts.append(row);
      });
      sourceCard.append(sourceFacts);
      if (q.source.required_notice) sourceCard.append(element('p', 'qb-source-notice', q.source.required_notice));
    } else sourceCard.append(element('p', 'qb-modal-note', MSG.noSourceInfo));
    tabs.info.append(sourceCard);

    if (canViewGuidance) {
      const criteria = q.rubric?.criteria || [];
      const rubric = disclosure(MSG.rubricTitle, MSG.criteriaCount(criteria.length), 'qb-rubric');
      criteria.forEach(criterion => {
        const card = element('article', 'qb-criterion');
        card.append(element('h4', '', criterion.label), element('h5', '', MSG.expectedEvidence), list(criterion.expected_evidence));
        card.append(element('h5', '', MSG.scoringLevels));
        const levels = element('ol', 'qb-levels');
        (criterion.levels || []).forEach(level => { const li = element('li'); li.append(element('span', 'qb-score', MSG.scoreUnit(level.score)), element('span', '', level.description)); levels.append(li); });
        card.append(levels);
        rubric.body.append(card);
      });
      if (!criteria.length) rubric.body.append(element('p', 'qb-modal-note', MSG.noCriteria));
      tabs.main.append(rubric.details);

      const hints = q.hints || [];
      const guidance = disclosure(MSG.hintsTitle, hints.length ? MSG.hintsCount(hints.length) : MSG.noHintsTag, 'qb-hints');
      hints.forEach(hint => {
        const item = element('article', 'qb-hint');
        item.append(element('h4', '', hint.title), element('p', '', hint.content));
        guidance.body.append(item);
      });
      if (!hints.length) guidance.body.append(element('p', 'qb-modal-note', MSG.noHintsBody));
      tabs.main.append(guidance.details);
    } else {
      const callout = element('div', 'qb-modal-auth-callout');
      callout.append(element('p', '', MSG.loginNotice));
      const login = element('a', 'btn btn--primary', MSG.loginCta);
      login.href = '/auth/login?next=%2Fquestion-bank';
      callout.append(login);
      tabs.main.append(callout);
    }
    content.scrollTop = 0;
  }

  async function loadQuestion(id) {
    requestController?.abort();
    requestController = new AbortController();
    const version = ++requestVersion;
    selectedQuestion = null;
    practiceButton.disabled = true;
    practiceButton.textContent = MSG.practiceLabel;
    practiceButton.removeAttribute('aria-busy');
    content.setAttribute('aria-busy', 'true');
    const loading = element('p', 'qb-loading', MSG.loading); loading.setAttribute('role', 'status');
    content.replaceChildren(loading);
    try {
      const questionPath = canViewGuidance
        ? `/api/questions/${encodeURIComponent(id)}`
        : `/api/questions/${encodeURIComponent(id)}/preview`;
      const q = await json(questionPath, { signal: requestController.signal });
      if (version !== requestVersion || !modal.open) return;
      renderQuestion(q);
      selectedQuestion = q.id;
      practiceButton.disabled = false;
    } catch (error) {
      if (error.name === 'AbortError' || version !== requestVersion || !modal.open) return;
      const box = element('div', 'qb-detail-error');
      const message = element('p', '', MSG.loadError); message.setAttribute('role', 'alert');
      const retry = element('button', 'btn btn--secondary', MSG.retry); retry.type = 'button'; retry.addEventListener('click', () => loadQuestion(id));
      box.append(message, retry); content.replaceChildren(box);
    } finally { if (version === requestVersion) content.setAttribute('aria-busy', 'false'); }
  }

  document.querySelectorAll('.js-qb-detail').forEach(button => button.addEventListener('click', () => {
    returnFocus = button;
    modal.dataset.category = button.closest('.qb-card').dataset.category;
    if (!modal.open) modal.showModal();
    loadQuestion(button.dataset.questionId);
  }));
  document.querySelectorAll('.js-qb-practice').forEach(button => button.addEventListener('click', () => practice(button.dataset.questionId, button)));
  practiceButton.addEventListener('click', () => practice(selectedQuestion, practiceButton));
  $('qb-modal-close').addEventListener('click', () => modal.close());
  $('qb-modal-done').addEventListener('click', () => modal.close());
  modal.addEventListener('click', event => {
    if (event.target !== modal) return;
    const rect = modal.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) modal.close();
  });
  modal.addEventListener('close', () => {
    requestController?.abort(); requestVersion++; selectedQuestion = null;
    if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
  });
  restoreFilters();
})();
