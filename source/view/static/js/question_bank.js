/* Question Bank — Figma V2 D08 Fixed Right 560px Drawer & M05b Full-Screen Mobile Sheet */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const grid = $('qb-grid');
  if (!grid) return;
  const api = window.InterviewApi;
  let isEn = document.documentElement.lang === 'en';
  const canViewGuidance = grid.dataset.accountAuthenticated === 'true';
  const page = $('qb-page');
  const workspace = $('qb-workspace');
  const cards = [...grid.querySelectorAll('.qb-card')];
  const availableLevels = new Set(cards.map(card => card.dataset.difficulty));
  const chips = [...document.querySelectorAll('.qb-chip')];
  const difficultyCheckboxes = [...document.querySelectorAll('.qb-difficulty-checkbox')];
  const completionButtons = [...document.querySelectorAll('[data-completion]')];
  let completion = 'all';
  const rail = $('qb-filter-scroll');
  const input = $('qb-search-input');
  const languageSelect = $('qb-language');
  const clearSearchBtn = $('qb-search-clear');
  const difficulty = $('qb-difficulty');
  const difficultyTrigger = $('qb-difficulty-trigger');
  const difficultyValue = $('qb-difficulty-value');
  const filterToggle = $('qb-filter-toggle');
  const filterPanel = $('qb-filter-panel');
  const filterCount = $('qb-filter-count');
  const clearActiveFilters = $('qb-clear-active-filters');
  const drawer = $('qb-modal') || $('qb-drawer');
  const drawerMeta = $('qb-drawer-meta');
  const drawerTabsSlot = $('qb-drawer-tabs-slot');
  const backdrop = $('qb-drawer-backdrop');
  const content = $('qb-modal-details');
  const practiceButton = $('qb-modal-practice-btn');
  const prevBtn = $('qb-prev-btn');
  const nextBtn = $('qb-next-btn');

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
    openingPractice: 'Opening practice…',
    practiceError: 'Could not open practice session.',
    practiceRetryHint: 'You can try again.',
    practiceLabel: 'Practice this',
    newTab: '(opens in new tab)',
    tabAria: 'Question details',
    tabContent: 'Content',
    tabInfo: 'Info & source',
    defaultCategory: 'Technical question',
    sourceMissing: 'Approved bank',
    provenanceLine: (src, lic) => `Source: ${src}${lic ? ` · License ${lic}` : ''}`,
    skillsAria: 'Skills',
    infoSkills: 'Skills',
    infoCriteria: 'Scoring criteria',
    constraintsHeading: 'Key constraints',
    sourceHeading: 'Reference source & license',
    openOriginal: 'Open original source',
    viewLicense: 'View license',
    authorLabel: 'Author / Source',
    sourceLabel: 'Original link',
    licenseLabel: 'License',
    noLink: 'No link available',
    noSourceInfo: 'No source metadata available for this question.',
    rubricTitle: n => `Scoring criteria (${n})`,
    rubricSub: 'Expand to review the rubric before practicing',
    expectedEvidence: 'Expected evidence',
    scoreUnit: s => `${s} pts: `,
    noCriteria: 'No rubric criteria published for this question yet.',
    hintsTitle: 'Thinking hints',
    hintsSub: n => n ? `Includes ${n} open-ended prompts without revealing sample answers` : 'Guidance prompts without sample answers',
    noHintsBody: 'State your assumptions, constraints, and verification plan.',
    loginNotice: 'Sign in to view the rubric, thinking hints, and start practicing this question.',
    loginCta: 'Sign in to continue',
    loading: 'Loading question details…',
    loadError: 'Could not load the question. Please retry; your filters are preserved.',
    retry: 'Retry loading',
    modalFallbackTitle: 'Question details',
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
    openingPractice: 'Đang mở bài luyện…',
    practiceError: 'Chưa mở được bài luyện.',
    practiceRetryHint: 'Bạn có thể thử lại.',
    practiceLabel: 'Luyện câu này',
    newTab: '(mở tab mới)',
    tabAria: 'Chi tiết câu hỏi',
    tabContent: 'Nội dung',
    tabInfo: 'Thông tin & nguồn',
    defaultCategory: 'Câu hỏi kỹ thuật',
    sourceMissing: 'Ngân hàng đã duyệt',
    provenanceLine: (src, lic) => `Nguồn: ${src}${lic ? ` · Giấy phép ${lic}` : ''}`,
    skillsAria: 'Kỹ năng',
    infoSkills: 'Kỹ năng',
    infoCriteria: 'Số tiêu chí chấm',
    constraintsHeading: 'Ràng buộc cần lưu ý',
    sourceHeading: 'Nguồn tham khảo & giấy phép',
    openOriginal: 'Mở tài liệu gốc',
    viewLicense: 'Xem giấy phép',
    authorLabel: 'Tác giả / Nguồn',
    sourceLabel: 'Liên kết gốc',
    licenseLabel: 'Giấy phép',
    noLink: 'Chưa có liên kết',
    noSourceInfo: 'Chưa có thông tin nguồn cho câu hỏi này.',
    rubricTitle: n => `Tiêu chí chấm (${n})`,
    rubricSub: 'Mở để xem khung chấm điểm trước khi luyện',
    expectedEvidence: 'Bằng chứng cần thể hiện',
    scoreUnit: s => `${s} điểm: `,
    noCriteria: 'Chưa có tiêu chí được công bố cho câu này.',
    hintsTitle: 'Gợi ý tư duy',
    hintsSub: n => n ? `Gồm ${n} câu hỏi gợi mở, không lộ đáp án mẫu` : 'Câu hỏi gợi mở tư duy, không lộ đáp án mẫu',
    noHintsBody: 'Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án.',
    loginNotice: 'Đăng nhập để xem tiêu chí Rubric, gợi ý tư duy và bắt đầu luyện câu hỏi này.',
    loginCta: 'Đăng nhập để tiếp tục',
    loading: 'Đang tải chi tiết câu hỏi…',
    loadError: 'Chưa tải được câu hỏi. Hãy thử lại; các bộ lọc vẫn được giữ.',
    retry: 'Thử tải lại',
    modalFallbackTitle: 'Chi tiết câu hỏi',
  };
  let MSG = isEn ? MSG_EN : MSG_VI;

  const normalize = text => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };

  function createChevronSvg() {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('width', '16');
    svg.setAttribute('height', '16');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.75');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'qb-disclosure__caret');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', 'm9 18 6-6-6-6');
    svg.append(path);
    return svg;
  }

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
    card.querySelectorAll('.js-qb-detail, .qb-card__excerpt').forEach(text => formatPrompt(text, text.textContent));
  });

  let category = 'all', selectedQuestion = null, returnFocus = null, drawerOpen = false;
  let requestController = null, requestVersion = 0, practicePending = false;

  const cardById = new Map(cards.map(c => [c.dataset.id, c]));
  const searchable = new Map(cards.map(card => {
    const { id, category, searchText } = card.dataset;
    const copy = card.querySelector('.qb-card__question')?.textContent || '';
    return [card, normalize([copy, searchText?.replaceAll('`', ''), id, MSG_VI.labels[category], MSG_EN.labels[category]].join(' '))];
  }));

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
      const selected = drawerOpen && card.dataset.id === selectedQuestion;
      card.classList.toggle('is-selected', selected);
      card.querySelector('.js-qb-detail').setAttribute('aria-expanded', String(selected));
    });
    updatePrevNextState();
  }

  function selectedDifficulties() {
    return difficultyCheckboxes.filter(cb => cb.checked).map(cb => cb.value);
  }

  function updateClearSearch() {
    if (clearSearchBtn) clearSearchBtn.hidden = !input.value.trim();
  }

  function setFiltersOpen(open) {
    workspace.dataset.filtersOpen = String(open);
    filterToggle.setAttribute('aria-expanded', String(open));
  }

  function updateActiveFilters(chosenLevels) {
    difficultyValue.textContent = chosenLevels.map(level => MSG.difficultyLabels[level]).join(', ');
    const count = Number(category !== 'all') + Number(chosenLevels.length > 0) + Number(completion !== 'all');
    completionButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.completion === completion)));
    if (filterCount) {
      filterCount.textContent = count ? `(${count})` : '';
      filterCount.hidden = count === 0;
    }
    if (clearActiveFilters) clearActiveFilters.hidden = count === 0;
  }

  function filter({ syncUrl = true } = {}) {
    const term = normalize(input.value.trim());
    const langVal = document.documentElement.lang;
    const chosenLevels = selectedDifficulties();
    updateClearSearch();
    updateActiveFilters(chosenLevels);
    let count = 0;
    cards.forEach(card => {
      const matchesDifficulty = chosenLevels.length === 0 || chosenLevels.includes(card.dataset.difficulty);
      const visible = (category === 'all' || card.dataset.category === category)
        && (langVal === 'all' || card.dataset.language === langVal)
        && matchesDifficulty
        && (completion === 'all' || (card.dataset.practiced === 'true') === (completion === 'done'))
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
    const emptyLevel = chosenLevels.length > 0 && chosenLevels.every(level => !availableLevels.has(level));
    $('qb-empty-level').hidden = !emptyLevel;
    $('qb-empty').hidden = count > 0 || emptyLevel;
    if (drawerOpen && cardById.get(selectedQuestion)?.hidden) {
      returnFocus = document.activeElement;
      closeDrawer();
    }
    updatePrevNextState();

    if (syncUrl) {
      const url = new URL(location.href);
      if (category === 'all') url.searchParams.delete('category'); else url.searchParams.set('category', category);
      url.searchParams.delete('question_language');
      if (completion === 'all') url.searchParams.delete('completion'); else url.searchParams.set('completion', completion);
      if (input.value.trim()) url.searchParams.set('q', input.value.trim()); else url.searchParams.delete('q');
      if (chosenLevels.length === 0) url.searchParams.delete('difficulty'); else url.searchParams.set('difficulty', chosenLevels.join(','));
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    }
  }

  function restoreFilters() {
    const params = new URLSearchParams(location.search);
    completion = ['done', 'not_done'].includes(params.get('completion')) ? params.get('completion') : 'all';
    category = chips.some(chip => chip.dataset.category === params.get('category')) ? params.get('category') : 'all';
    if (languageSelect) languageSelect.value = ['vi', 'en'].includes(params.get('question_language')) ? params.get('question_language') : 'all';
    input.value = params.get('q') || '';
    const requestedLevels = new Set(
      (params.get('difficulty') || '')
        .split(',')
        .map(v => v.trim())
        .filter(Boolean)
    );
    difficultyCheckboxes.forEach(cb => {
      cb.checked = requestedLevels.has(cb.value);
    });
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

  let slashShortcutAt = 0;
  let slashPreValue = '';

  input.addEventListener('beforeinput', event => {
    if (slashShortcutAt > 0 && (Date.now() - slashShortcutAt) <= 60 && event.data === '/') {
      event.preventDefault();
      slashShortcutAt = 0;
    }
  });

  input.addEventListener('input', event => {
    if (slashShortcutAt > 0 && (Date.now() - slashShortcutAt) <= 60) {
      if (event?.data === '/' || input.value === `${slashPreValue}/`) {
        input.value = slashPreValue;
      }
      slashShortcutAt = 0;
    }
    filter();
  });
  if (clearSearchBtn) {
    clearSearchBtn.addEventListener('click', () => {
      input.value = '';
      filter();
      input.focus();
    });
  }
  if (languageSelect) languageSelect.addEventListener('change', () => filter());
  difficultyCheckboxes.forEach(cb => cb.addEventListener('change', () => filter()));
  completionButtons.forEach(button => button.addEventListener('click', () => {
    completion = button.dataset.completion;
    filter();
  }));
  function dismissDifficulty(event) {
    if (difficulty.open && (event.target === difficulty || !difficulty.contains(event.target))) {
      difficulty.open = false;
    }
  }
  document.addEventListener('click', dismissDifficulty);
  document.addEventListener('focusin', dismissDifficulty);

  $('qb-reset-level').addEventListener('click', () => {
    difficultyCheckboxes.forEach(cb => { cb.checked = false; });
    filter();
    if (difficultyTrigger.getClientRects().length) difficultyTrigger.focus();
    else filterToggle.focus();
  });
  function clearFilters({ clearSearch = false } = {}) {
    if (clearSearch) input.value = '';
    category = 'all';
    completion = 'all';
    if (languageSelect) languageSelect.value = 'all';
    difficultyCheckboxes.forEach(cb => { cb.checked = false; });
    filter();
    input.focus();
  }
  $('qb-reset-filters').addEventListener('click', () => clearFilters({ clearSearch: true }));
  clearActiveFilters?.addEventListener('click', () => clearFilters());
  if (workspace && filterToggle && filterPanel) {
    setFiltersOpen(false);
    filterToggle.addEventListener('click', () => {
      setFiltersOpen(workspace.dataset.filtersOpen !== 'true');
    });
    filterPanel.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || !filterToggle.getClientRects().length) return;
      event.preventDefault();
      setFiltersOpen(false);
      filterToggle.focus();
    });
  }
  window.addEventListener('popstate', restoreFilters);

  const isDrawerShown = () => drawerOpen || Boolean(
    drawer && (typeof drawer.showModal === 'function' ? drawer.open : !drawer.hidden)
  );

  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && difficulty.open) {
      event.preventDefault();
      event.stopPropagation();
      difficulty.open = false;
      difficultyTrigger.focus();
      return;
    }
    if (event.key === 'Escape' && isDrawerShown()) {
      event.preventDefault();
      event.stopPropagation();
      closeDrawer();
      return;
    }
    const active = document.activeElement;
    const tag = active?.tagName;
    const inEditable = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || active?.isContentEditable;
    if (event.key === '/' && (!drawerOpen || wideScreen.matches) && !inEditable && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault();
      slashPreValue = input.value;
      slashShortcutAt = Date.now();
      input.focus();
    }
  }, true);

  const wideScreen = window.matchMedia('(min-width: 1100px)');
  wideScreen.addEventListener('change', () => {
    if (drawerOpen) closeDrawer();
  });

  function openDrawerShell() {
    drawerOpen = true;
    if (drawer) drawer.hidden = false;
    if (!drawer.open) {
      if (wideScreen.matches) drawer.show();
      else drawer.showModal();
    }
    if (backdrop) backdrop.hidden = false;
    workspace?.classList.add('is-drawer-open');
    page?.classList.add('is-drawer-open');
  }

  function closeDrawer() {
    if (!isDrawerShown()) return;
    drawerOpen = false;
    if (typeof drawer?.close === 'function' && drawer.open) drawer.close();
    if (drawer) drawer.hidden = true;
    if (backdrop) backdrop.hidden = true;
    workspace?.classList.remove('is-drawer-open');
    page?.classList.remove('is-drawer-open');
    requestController?.abort();
    requestVersion++;
    const prevSelected = selectedQuestion;
    selectedQuestion = null;
    syncSelectedCardHighlight();
    const opener = (returnFocus && returnFocus.isConnected)
      ? returnFocus
      : (prevSelected ? cardById.get(prevSelected)?.querySelector('.js-qb-detail') : null);
    if (opener && typeof opener.focus === 'function') {
      opener.focus();
    }
  }

  async function practice(id, button) {
    if (!id || practicePending || !api || typeof api.practiceQuestion !== 'function') return;
    practicePending = true;
    const labelNode = button.querySelector('span') || button;
    const original = labelNode.textContent;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    labelNode.textContent = MSG.openingPractice;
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
      labelNode.textContent = original;
      practicePending = false;
    }
  }

  function disclosure(title, subtext, id) {
    const details = element('details', 'qb-disclosure');
    details.id = id;
    details.open = false; // Closed by default per Figma D08
    const summary = element('summary');
    const copy = element('div', 'qb-disclosure__copy');
    copy.append(
      element('span', 'qb-disclosure__title', title),
      element('span', 'qb-disclosure__sub', subtext)
    );
    summary.append(copy, createChevronSvg());
    const body = element('div', 'qb-disclosure__body');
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

  function webLink(value, label, className = 'v2-inline-link') {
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

  const historyText = (vi, en) => isEn ? en : vi;

  async function loadAttempts(id, panel, offset = 0) {
    const version = requestVersion;
    const status = element('p', 'text-muted', historyText('Đang tải bài đã nộp…', 'Loading submitted answers…'));
    status.setAttribute('role', 'status');
    if (offset === 0) panel.replaceChildren();
    panel.append(status);
    panel.setAttribute('aria-busy', 'true');
    try {
      const data = await api.getQuestionAttempts(id, { signal: requestController.signal, offset });
      if (version !== requestVersion || !drawerOpen) return;
      status.remove();
      if (!data.total) {
        panel.append(element('p', 'qb-attempt-empty', historyText('Bạn chưa nộp câu trả lời cho câu hỏi này.', 'You have not submitted an answer to this question yet.')));
        return;
      }
      if (offset === 0) panel.append(element('p', 'form-hint', historyText(`${data.total} bài đã nộp · Mới nhất trước`, `${data.total} submitted answers · Newest first`)));
      data.attempts.forEach((attempt, index) => {
        const card = element('article', 'qb-attempt stack');
        const header = element('div', 'qb-attempt__header');
        const date = element('time', 'qb-attempt__date', new Intl.DateTimeFormat(isEn ? 'en-GB' : 'vi-VN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(attempt.submitted_at)));
        date.dateTime = attempt.submitted_at;
        header.append(date, element('span', 'qb-completion-tag is-done', historyText('Đã nộp', 'Submitted')));
        card.append(header);
        if (attempt.session_title) card.append(element('strong', '', attempt.session_title));
        const details = element('details', 'qb-attempt__answer');
        details.open = offset === 0 && index === 0;
        const body = element('div', 'answer-document qb-attempt__text');
        if (window.InterviewAnswerDocument?.renderPreview) window.InterviewAnswerDocument.renderPreview(body, attempt.text);
        else body.textContent = attempt.text;
        details.append(element('summary', '', historyText('Câu trả lời đã nộp', 'Submitted answer')), body);
        const link = element('a', 'v2-inline-link', attempt.can_open_results ? historyText('Xem bài và kết quả →', 'View answer & result →') : attempt.session_state === 'expired' ? historyText('Xem phiên đã hết hạn →', 'View expired session →') : historyText('Tiếp tục phiên →', 'Continue session →'));
        const base = `/sessions/${encodeURIComponent(attempt.session_id)}`;
        link.href = attempt.can_open_results ? `${base}/answers/${encodeURIComponent(attempt.answer_id)}/result?revision=${attempt.answer_revision}` : base;
        card.append(details, link);
        panel.append(card);
      });
      const nextOffset = offset + data.attempts.length;
      if (nextOffset < data.total) {
        const more = element('button', 'btn btn--secondary btn--sm', historyText('Xem thêm bài làm', 'Load more answers'));
        more.type = 'button';
        more.addEventListener('click', () => { more.remove(); void loadAttempts(id, panel, nextOffset); });
        panel.append(more);
      }
    } catch (error) {
      if (error.name === 'AbortError' || version !== requestVersion || !drawerOpen) return;
      status.textContent = historyText('Chưa tải được lịch sử trả lời.', 'Could not load answer history.');
      status.setAttribute('role', 'alert');
      const retry = element('button', 'btn btn--secondary btn--sm', MSG.retry);
      retry.type = 'button';
      retry.addEventListener('click', () => { retry.remove(); status.remove(); void loadAttempts(id, panel, offset); });
      panel.append(retry);
    } finally {
      if (version === requestVersion) panel.setAttribute('aria-busy', 'false');
    }
  }

  function detailTabs(questionId) {
    const tabs = element('div', 'v2-tabs qb-detail-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', MSG.tabAria);
    const panels = [], buttons = [];
    let historyLoaded = false;
    const labels = [MSG.tabContent, MSG.tabInfo];
    if (canViewGuidance) labels.push(historyText('Lịch sử trả lời', 'Answer history'));
    labels.forEach((label, index) => {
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
      if (index === 2 && !historyLoaded) {
        historyLoaded = true;
        void loadAttempts(questionId, panels[2]);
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
    if (drawerTabsSlot) {
      drawerTabsSlot.replaceChildren(tabs);
    } else {
      content.append(tabs);
    }
    content.append(...panels);
    return { main: panels[0], info: panels[1], showInfo: () => select(1, true) };
  }

  function renderDrawerHeaderMeta(q, displayTitle) {
    if (!drawerMeta) return;
    drawerMeta.replaceChildren();
    const srTitle = element('h2', 'sr-only', displayTitle || MSG.modalFallbackTitle);
    srTitle.id = 'qb-modal-title';
    const typeChip = element('span', 'qb-tag v2-type-chip', MSG.labels[q.category] || MSG.defaultCategory);
    typeChip.setAttribute('data-category', q.category || '');
    drawerMeta.append(srTitle, typeChip);
    if (q.difficulty) {
      drawerMeta.append(element('span', 'qb-drawer-diff-chip', MSG.difficultyLabels[q.difficulty] || q.difficulty));
    }
  }

  function factList(entries) {
    const facts = element('dl', 'v2-summary-dl');
    for (const [label, value] of entries) {
      if (value == null || value === '') continue;
      const row = element('div');
      const description = element('dd');
      description.append(value);
      row.append(element('dt', '', label), description);
      facts.append(row);
    }
    return facts;
  }

  function renderQuestion(q) {
    content.replaceChildren();
    drawer.dataset.category = q.category;

    const matchedCard = cardById.get(q.id);
    const cardHeadingText = matchedCard?.querySelector('.qb-card__title')?.textContent?.trim() || '';
    const displayTitle = q.title || cardHeadingText || (q.prompt ? String(q.prompt).slice(0, 90) : MSG.modalFallbackTitle);
    if (!drawerMeta && $('qb-modal-title')) $('qb-modal-title').textContent = displayTitle;

    renderDrawerHeaderMeta(q, displayTitle);
    const tabs = detailTabs(q.id);

    const sheet = element('section', 'qb-question-sheet stack');
    const h2 = element('h3', 'qb-drawer-h2');
    formatPrompt(h2, displayTitle);

    const sourceLabel = q.source?.author?.split(',')[0] || MSG.sourceMissing;
    const licLabel = q.source?.license_identifier || '';
    const provenance = element('p', 'qb-drawer-provenance', MSG.provenanceLine(sourceLabel, licLabel));

    const prompt = element('p', 'qb-question-prompt');
    formatPrompt(prompt, q.prompt);
    sheet.append(h2, provenance, prompt);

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
    const infoTitle = element('h3', 'v2-mini-heading');
    formatPrompt(infoTitle, displayTitle);
    const criteriaCount = Number(matchedCard?.dataset.criteriaCount || q.rubric?.criteria?.length || 0);
    info.append(infoTitle, factList([
      [MSG.infoSkills, q.skill_labels?.join(' · ')],
      [MSG.infoCriteria, criteriaCount || null],
    ]));
    tabs.info.append(info);

    const sourceCard = element('section', 'qb-facts-sheet qb-source-sheet stack');
    sourceCard.append(element('h3', 'v2-mini-heading', MSG.sourceHeading));
    if (q.source) {
      const sourceLink = webLink(q.source.url, MSG.openOriginal);
      const licenseLink = webLink(q.source.license_url, q.source.license_identifier || MSG.viewLicense);
      sourceCard.append(factList([
        [MSG.authorLabel, q.source.author],
        [MSG.sourceLabel, sourceLink || MSG.noLink],
        [MSG.licenseLabel, licenseLink || q.source.license_identifier],
      ]));
      if (q.source.required_notice) sourceCard.append(element('p', 'form-hint', q.source.required_notice));
    } else sourceCard.append(element('p', 'text-muted', MSG.noSourceInfo));
    tabs.info.append(sourceCard);

    if (canViewGuidance) {
      const criteria = q.rubric?.criteria || [];
      const rubric = disclosure(MSG.rubricTitle(criteria.length), MSG.rubricSub, 'qb-rubric');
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
      const guidance = disclosure(MSG.hintsTitle, MSG.hintsSub(hints.length), 'qb-hints');
      hints.forEach(hint => {
        const item = element('article', 'qb-hint');
        item.append(element('h4', '', hint.title), element('p', '', hint.content));
        guidance.body.append(item);
      });
      if (!hints.length) guidance.body.append(element('p', 'text-muted', MSG.noHintsBody));
      tabs.main.append(guidance.details);
    } else {
      const callout = element('div', 'v2-constraints-callout stack');
      callout.append(element('p', 'form-hint', MSG.loginNotice));
      tabs.main.append(callout);
    }
    content.scrollTop = 0;
  }

  async function loadQuestion(id) {
    requestController?.abort();
    requestController = new AbortController();
    const version = ++requestVersion;
    selectedQuestion = id;
    if (wideScreen.matches) cardById.get(id)?.scrollIntoView({ block: 'nearest' });
    syncSelectedCardHighlight();
    if (canViewGuidance && practiceButton.tagName === 'BUTTON') {
      practiceButton.disabled = true;
      const labelNode = practiceButton.querySelector('span') || practiceButton;
      labelNode.textContent = MSG.practiceLabel;
      practiceButton.removeAttribute('aria-busy');
    }
    if (drawerTabsSlot) drawerTabsSlot.replaceChildren();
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

  document.querySelectorAll('.js-qb-detail').forEach(button => button.addEventListener('click', event => {
    event.stopPropagation();
    returnFocus = button;
    openDrawerShell();
    loadQuestion(button.dataset.questionId);
    $('qb-modal-close')?.focus({ preventScroll: true });
  }));
  if (canViewGuidance && practiceButton.tagName === 'BUTTON') {
    practiceButton.addEventListener('click', () => practice(selectedQuestion, practiceButton));
  }
  prevBtn?.addEventListener('click', () => stepDrawerQuestion(-1));
  nextBtn?.addEventListener('click', () => stepDrawerQuestion(1));
  $('qb-modal-close')?.addEventListener('click', closeDrawer);
  drawer?.addEventListener('cancel', event => { event.preventDefault(); closeDrawer(); });
  drawer?.addEventListener('click', event => { if (event.target === drawer) closeDrawer(); });
  backdrop?.addEventListener('click', closeDrawer);

  document.addEventListener?.('ui:locale-changed', () => {
    isEn = document.documentElement.lang === 'en';
    MSG = isEn ? MSG_EN : MSG_VI;
    cards.forEach(card => {
      const tag = card.querySelector('.qb-tag');
      if (tag && MSG.labels[card.dataset.category]) {
        tag.textContent = MSG.labels[card.dataset.category];
      }
    });
    filter({ syncUrl: false });
    if (drawerOpen && selectedQuestion) loadQuestion(selectedQuestion);
  });

  restoreFilters();
})();
