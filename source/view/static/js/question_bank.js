/* Question Bank — Notebook V2 Non-Modal 560px Right Drawer & Mobile Sheet (D08 / M05a / M05b / S4) */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const grid = $('qb-grid');
  if (!grid) return;
  const api = window.InterviewApi;
  let isEn = document.documentElement.lang === 'en';
  const canViewGuidance = grid.dataset.accountAuthenticated === 'true';
  const workspace = $('qb-workspace');
  const cards = [...grid.querySelectorAll('.qb-card')];
  const chips = [...document.querySelectorAll('.qb-chip')];
  const rail = $('qb-filter-scroll');
  const input = $('qb-search-input');
  const languageSelect = $('qb-language');
  const clearSearchBtn = $('qb-search-clear');
  const difficulty = $('qb-difficulty');
  const drawer = $('qb-modal');
  const backdrop = $('qb-drawer-backdrop');
  const content = $('qb-modal-details');
  const practiceButton = $('qb-modal-practice-btn');
  const prevBtn = $('qb-prev-btn');
  const nextBtn = $('qb-next-btn');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  const MSG_EN = {
    labels: {
      programming_knowledge: 'Programming Knowledge',
      technical_case: 'Technical Case',
      algorithm_explanation: 'Algorithm Explanation',
      ai_code_review: 'AI Code Review',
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
    sourceMissing: 'Verified',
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
    sourceHeading: 'Reference source & license',
    openOriginal: 'Open original source',
    viewLicense: 'View license',
    authorLabel: 'Author / Source',
    sourceLabel: 'Original link',
    licenseLabel: 'SPDX License',
    revisionLabel: 'Source revision',
    noLink: 'No link available',
    noSourceInfo: 'No source metadata available for this question.',
    rubricTitle: 'Evaluation rubric',
    criteriaCount: n => `${n} criteria`,
    expectedEvidence: 'Expected evidence',
    scoringLevels: 'Scoring levels',
    scoreUnit: s => `${s} pts: `,
    noCriteria: 'No rubric criteria published for this question yet.',
    hintsTitle: 'Reference hints',
    hintsCount: n => `${n} levels`,
    noHintsTag: 'No hints yet',
    noHintsBody: 'State your assumptions, constraints, and verification plan.',
    loginNotice: 'Sign in to view the rubric, 3-level hints, and start practicing this question.',
    loginCta: 'Sign in to continue',
    loading: 'Loading question details…',
    loadError: 'Could not load the question. Please retry; your filters are preserved.',
    retry: 'Retry loading',
  };
  const MSG_VI = {
    labels: {
      programming_knowledge: 'Kiến thức lập trình',
      technical_case: 'Tình huống kỹ thuật',
      algorithm_explanation: 'Giải thích thuật toán',
      ai_code_review: 'Phản biện code AI',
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
    sourceMissing: 'Đã xác minh',
    sourceBtn: label => `Nguồn: ${label}`,
    idPrefix: 'ID:',
    versionLabel: v => `Phiên bản ${v}`,
    promptHeading: 'Đề bài',
    skillsAria: 'Kỹ năng',
    infoHeading: 'Thông tin câu hỏi',
    infoCode: 'Mã tham chiếu',
    infoVersion: 'Phiên bản',
    infoSkills: 'Kỹ năng',
    infoDifficulty: 'Độ khó',
    constraintsHeading: 'Ràng buộc cần lưu ý',
    sourceHeading: 'Nguồn tham khảo & giấy phép',
    openOriginal: 'Mở tài liệu gốc',
    viewLicense: 'Xem giấy phép',
    authorLabel: 'Tác giả / Nguồn',
    sourceLabel: 'Liên kết gốc',
    licenseLabel: 'Giấy phép SPDX',
    revisionLabel: 'Phiên bản nguồn',
    noLink: 'Chưa có liên kết',
    noSourceInfo: 'Chưa có thông tin nguồn cho câu hỏi này.',
    rubricTitle: 'Tiêu chí đánh giá · Rubric',
    criteriaCount: n => `${n} tiêu chí`,
    expectedEvidence: 'Bằng chứng cần thể hiện',
    scoringLevels: 'Các mức đánh giá',
    scoreUnit: s => `${s} điểm: `,
    noCriteria: 'Chưa có tiêu chí được công bố cho câu này.',
    hintsTitle: 'Gợi ý tham khảo',
    hintsCount: n => `${n} cấp độ`,
    noHintsTag: 'Chưa có gợi ý riêng',
    noHintsBody: 'Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án.',
    loginNotice: 'Đăng nhập để xem tiêu chí Rubric, gợi ý 3 cấp độ và bắt đầu luyện câu hỏi này.',
    loginCta: 'Đăng nhập để tiếp tục',
    loading: 'Đang tải chi tiết câu hỏi…',
    loadError: 'Chưa tải được câu hỏi. Hãy thử lại; các bộ lọc vẫn được giữ.',
    retry: 'Thử tải lại',
  };
  let MSG = isEn ? MSG_EN : MSG_VI;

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

  let category = 'all', selectedQuestion = null, returnFocus = null, drawerOpen = false;
  let requestController = null, requestVersion = 0, practicePending = false;

  const searchable = new Map(cards.map(card => [
    card,
    normalize(`${card.querySelector('.qb-card__question')?.textContent || ''} ${card.querySelector('.qb-card__skills')?.textContent || ''} ${card.dataset.id} ${card.dataset.company || ''} ${MSG_VI.labels[card.dataset.category] || ''} ${MSG_EN.labels[card.dataset.category] || ''}`),
  ]));

  function visibleCards() {
    return cards.filter(card => !card.hidden);
  }

  function updatePrevNextState() {
    if (!prevBtn || !nextBtn) return;
    const vis = visibleCards();
    const idx = vis.findIndex(c => c.dataset.id === selectedQuestion);
    prevBtn.disabled = idx <= 0;
    nextBtn.disabled = idx < 0 || idx >= vis.length - 1;
  }

  function syncSelectedCardHighlight() {
    cards.forEach(card => {
      card.classList.toggle('is-selected', drawerOpen && card.dataset.id === selectedQuestion);
    });
    updatePrevNextState();
  }

  function updateClearSearch() {
    if (clearSearchBtn) clearSearchBtn.hidden = !input.value.trim();
  }

  function filter({ syncUrl = true } = {}) {
    const term = normalize(input.value.trim());
    const langVal = document.documentElement.lang;
    updateClearSearch();
    let count = 0;
    cards.forEach(card => {
      const visible = (category === 'all' || card.dataset.category === category)
        && (langVal === 'all' || card.dataset.language === langVal)
        && (difficulty.value === 'all' || card.dataset.difficulty === difficulty.value)
        && (!term || searchable.get(card).includes(term));
      card.hidden = !visible;
      if (visible) count++;
    });
    chips.forEach(chip => {
      const active = chip.dataset.category === category;
      chip.classList.toggle('is-active', active);
      chip.setAttribute('aria-pressed', String(active));
    });
    if (rail) rail.dataset.category = category;
    $('qb-count-display').textContent = MSG.showingCount(count, cards.length);
    $('qb-results-heading').textContent = category === 'all' ? MSG.allQuestions : MSG.labels[category];
    $('qb-empty').hidden = count > 0;
    updatePrevNextState();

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
    chip.addEventListener('click', () => { category = chip.dataset.category; filter(); });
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
    });
  });

  input.addEventListener('input', () => filter());
  if (clearSearchBtn) {
    clearSearchBtn.addEventListener('click', () => {
      input.value = '';
      filter();
      input.focus();
    });
  }
  if (languageSelect) languageSelect.addEventListener('change', () => filter());
  difficulty.addEventListener('change', () => filter());
  $('qb-reset-filters').addEventListener('click', () => {
    input.value = '';
    category = 'all';
    if (languageSelect) languageSelect.value = 'all';
    difficulty.value = 'all';
    filter();
    input.focus();
  });
  window.addEventListener('popstate', restoreFilters);

  // Keyboard shortcuts: `/` to focus search, Escape to close drawer
  document.addEventListener('keydown', event => {
    const tag = document.activeElement?.tagName;
    const inEditable = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable;
    if (event.key === '/' && !inEditable && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault();
      input.focus();
      return;
    }
    if (event.key === 'Escape' && drawerOpen) {
      event.preventDefault();
      closeDrawer();
    }
  });

  function openDrawerShell() {
    drawerOpen = true;
    drawer.hidden = false;
    if (backdrop) backdrop.hidden = false;
    workspace?.classList.add('is-drawer-open');
  }

  function closeDrawer() {
    if (!drawerOpen) return;
    drawerOpen = false;
    drawer.hidden = true;
    if (backdrop) backdrop.hidden = true;
    workspace?.classList.remove('is-drawer-open');
    requestController?.abort();
    requestVersion++;
    selectedQuestion = null;
    syncSelectedCardHighlight();
    if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
  }
  async function practice(id, button) {
    if (!id || practicePending || !api || typeof api.practiceQuestion !== 'function') return;
    practicePending = true;
    const original = button.textContent;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = MSG.openingPractice;
    $('qb-page-error').hidden = true;
    try {
      const data = await api.practiceQuestion(id);
      location.assign(data.redirect_url);
    } catch (error) {
      const message = `${error.message || MSG.practiceError} ${MSG.practiceRetryHint}`;
      if (drawerOpen) {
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
    details.open = false; // Closed by default per Figma D08
    const summary = element('summary');
    summary.append(element('span', '', title), element('span', 'ui-disclosure__count', count));
    const body = element('div', 'ui-disclosure__body');
    details.append(summary, body);
    return { details, body };
  }

  function list(items) {
    const ul = element('ul', 'constraint-list');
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
    const tabs = element('div', 'v2-tabs qb-detail-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', MSG.tabAria);
    const panels = [], buttons = [];
    [MSG.tabContent, MSG.tabInfo].forEach((label, index) => {
      const button = element('button', 'v2-tab qb-detail-tab', label);
      button.type = 'button'; button.id = `qb-detail-tab-${index}`;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-controls', `qb-detail-panel-${index}`);
      const panel = element('div', 'qb-detail-panel stack');
      panel.id = `qb-detail-panel-${index}`; panel.tabIndex = 0;
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', button.id);
      buttons.push(button); panels.push(panel); tabs.append(button);
    });
    const select = (index, focus = false) => {
      buttons.forEach((button, i) => {
        button.setAttribute('aria-selected', String(i === index));
        button.classList.toggle('is-active', i === index);
        button.tabIndex = i === index ? 0 : -1;
        panels[i].hidden = i !== index;
      });
      content.scrollTop = 0;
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
    drawer.dataset.category = q.category;
    const tabs = detailTabs();
    const sheet = element('section', 'qb-question-sheet stack');
    sheet.setAttribute('aria-labelledby', 'qb-question-sheet-title');
    const heading = element('div', 'v2-chip-row');
    const typeChip = element('span', 'v2-type-chip', MSG.labels[q.category] || MSG.defaultCategory);
    typeChip.setAttribute('data-category', q.category || '');
    heading.append(typeChip);
    if (q.difficulty) heading.append(element('span', 'badge badge--neutral', `${MSG.difficultyPrefix}${MSG.difficultyLabels[q.difficulty] || q.difficulty}`));
    const sourceLabel = q.source?.author?.split(',')[0] || q.source?.id || MSG.sourceMissing;
    const sourceButton = element('button', 'btn btn--ghost btn--sm', MSG.sourceBtn(sourceLabel));
    sourceButton.type = 'button';
    sourceButton.addEventListener('click', tabs.showInfo);
    heading.append(sourceButton);

    const title = element('h3', 'v2-mini-heading', MSG.promptHeading);
    title.id = 'qb-question-sheet-title';
    const prompt = element('p', 'qb-question-prompt');
    formatPrompt(prompt, q.prompt);
    sheet.append(heading, title, prompt);
    if (q.language && q.language !== document.documentElement.lang) {
      sheet.append(element('p', 'form-hint', window.__I18N__?.t('content.display_adaptation') || 'Display translation of the original question; scoring criteria remain unchanged.'));
    }

    if (q.constraints?.length) {
      const cBox = element('div', 'v2-constraints-callout');
      cBox.append(element('h4', '', MSG.constraintsHeading), list(q.constraints));
      sheet.append(cBox);
    }
    if (q.code) {
      const pre = element('pre', 'code-block qb-code');
      pre.tabIndex = 0;
      pre.append(element('code', '', q.code));
      sheet.append(pre);
    }
    if (q.skill_labels?.length) {
      const skills = element('ul', 'qb-skill-list qb-question-skills');
      skills.setAttribute('aria-label', MSG.skillsAria);
      q.skill_labels.forEach(skill => skills.append(element('li', '', skill)));
      sheet.append(skills);
    }
    tabs.main.append(sheet);

    const info = element('section', 'qb-facts-sheet stack');
    info.id = 'qb-information';
    info.append(element('h3', 'v2-mini-heading', MSG.infoHeading));
    const facts = element('dl', 'v2-summary-dl');
    [
      [MSG.infoSkills, (q.skill_labels || []).join(' · '), false],
      [MSG.infoDifficulty, MSG.difficultyLabels[q.difficulty] || q.difficulty, false],
      [MSG.infoVersion, `v${q.version}`, false],
      [MSG.infoCode, q.id, true],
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
    tabs.info.append(info);

    const sourceCard = element('section', 'qb-facts-sheet qb-source-sheet stack');
    sourceCard.append(element('h3', 'v2-mini-heading', MSG.sourceHeading));
    if (q.source) {
      const sourceFacts = element('dl', 'v2-summary-dl');
      const sourceLink = webLink(q.source.url, MSG.openOriginal);
      const licenseLink = webLink(q.source.license_url, q.source.license_identifier || MSG.viewLicense);
      [
        [MSG.authorLabel, q.source.author || q.source.id],
        [MSG.sourceLabel, sourceLink || MSG.noLink],
        [MSG.licenseLabel, licenseLink || q.source.license_identifier],
        [MSG.revisionLabel, q.source.revision],
      ].forEach(([label, value]) => {
        const row = element('div'), description = element('dd');
        if (value instanceof Node) description.append(value); else description.textContent = value || MSG.sourceMissing;
        row.append(element('dt', '', label), description); sourceFacts.append(row);
      });
      sourceCard.append(sourceFacts);
      if (q.source.required_notice) sourceCard.append(element('p', 'form-hint', q.source.required_notice));
    } else sourceCard.append(element('p', 'text-muted', MSG.noSourceInfo));
    tabs.info.append(sourceCard);

    if (canViewGuidance) {
      const criteria = q.rubric?.criteria || [];
      const rubric = disclosure(MSG.rubricTitle, MSG.criteriaCount(criteria.length), 'qb-rubric');
      criteria.forEach(criterion => {
        const card = element('article', 'qb-criterion stack');
        card.append(element('h4', '', criterion.label), element('h5', 'v2-mini-heading', MSG.expectedEvidence), list(criterion.expected_evidence));
        const levels = element('ol', 'qb-levels');
        (criterion.levels || []).forEach(level => {
          const li = element('li');
          li.append(element('strong', 'qb-score', MSG.scoreUnit(level.score)), element('span', '', level.description));
          levels.append(li);
        });
        card.append(levels);
        rubric.body.append(card);
      });
      if (!criteria.length) rubric.body.append(element('p', 'text-muted', MSG.noCriteria));
      tabs.main.append(rubric.details);

      const hints = q.hints || [];
      const guidance = disclosure(MSG.hintsTitle, hints.length ? MSG.hintsCount(hints.length) : MSG.noHintsTag, 'qb-hints');
      hints.forEach(hint => {
        const item = element('article', 'qb-hint');
        item.append(element('h4', '', hint.title), element('p', '', hint.content));
        guidance.body.append(item);
      });
      if (!hints.length) guidance.body.append(element('p', 'text-muted', MSG.noHintsBody));
      tabs.main.append(guidance.details);
    } else {
      const callout = element('div', 'stack');
      callout.append(element('p', 'form-hint', MSG.loginNotice));
      const login = element('a', 'btn btn--primary btn--sm', MSG.loginCta);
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
    selectedQuestion = id;
    syncSelectedCardHighlight();
    if (canViewGuidance && practiceButton.tagName === 'BUTTON') {
      practiceButton.disabled = true;
      practiceButton.textContent = MSG.practiceLabel;
      practiceButton.removeAttribute('aria-busy');
    }
    content.setAttribute('aria-busy', 'true');
    const loading = element('p', 'qb-loading text-muted', MSG.loading);
    loading.setAttribute('role', 'status');
    content.replaceChildren(loading);
    try {
      const q = await api.getQuestion(id, {
        preview: !canViewGuidance,
        signal: requestController.signal,
      });
      if (version !== requestVersion || !drawerOpen) return;
      renderQuestion(q);
      selectedQuestion = q.id;
      if (canViewGuidance && practiceButton.tagName === 'BUTTON') {
        practiceButton.disabled = false;
      }
      syncSelectedCardHighlight();
    } catch (error) {
      if (error.name === 'AbortError' || version !== requestVersion || !drawerOpen) return;
      const box = element('div', 'qb-detail-error stack');
      const message = element('p', 'alert alert--error', MSG.loadError);
      message.setAttribute('role', 'alert');
      const retry = element('button', 'btn btn--secondary btn--sm', MSG.retry);
      retry.type = 'button';
      retry.addEventListener('click', () => loadQuestion(id));
      box.append(message, retry);
      content.replaceChildren(box);
    } finally {
      if (version === requestVersion) content.setAttribute('aria-busy', 'false');
    }
  }

  function stepDrawerQuestion(delta) {
    const vis = visibleCards();
    const idx = vis.findIndex(c => c.dataset.id === selectedQuestion);
    const nextCard = vis[idx + delta];
    if (!nextCard) return;
    loadQuestion(nextCard.dataset.id);
  }
  document.querySelectorAll('.js-qb-detail').forEach(button => button.addEventListener('click', () => {
    returnFocus = button;
    openDrawerShell();
    loadQuestion(button.dataset.questionId);
    $('qb-modal-close')?.focus({ preventScroll: true });
  }));
  document.querySelectorAll('.js-qb-practice').forEach(button => button.addEventListener('click', () => practice(button.dataset.questionId, button)));
  if (canViewGuidance && practiceButton.tagName === 'BUTTON') {
    practiceButton.addEventListener('click', () => practice(selectedQuestion, practiceButton));
  }
  prevBtn?.addEventListener('click', () => stepDrawerQuestion(-1));
  nextBtn?.addEventListener('click', () => stepDrawerQuestion(1));
  $('qb-modal-close')?.addEventListener('click', closeDrawer);
  $('qb-modal-done')?.addEventListener('click', closeDrawer);
  backdrop?.addEventListener('click', closeDrawer);

  document.addEventListener?.('ui:locale-changed', () => {
    isEn = document.documentElement.lang === 'en';
    MSG = isEn ? MSG_EN : MSG_VI;
    filter({ syncUrl: false });
    if (drawerOpen && selectedQuestion) loadQuestion(selectedQuestion);
  });

  restoreFilters();
})();
