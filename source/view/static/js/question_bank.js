/* Question Bank — Notebook V2 Non-Modal 560px Right Drawer & Mobile Sheet (D08 / M05a / M05b / S4) */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const grid = $('qb-grid');
  if (!grid) return;
  const api = window.InterviewApi;
  const canViewGuidance = grid.dataset.accountAuthenticated === 'true';
  const workspace = $('qb-workspace');
  const cards = [...grid.querySelectorAll('.qb-card')];
  const chips = [...document.querySelectorAll('.qb-chip')];
  const rail = $('qb-filter-scroll');
  const input = $('qb-search-input');
  const languageSelect = $('qb-language');
  const difficulty = $('qb-difficulty');
  const drawer = $('qb-modal');
  const backdrop = $('qb-drawer-backdrop');
  const content = $('qb-modal-details');
  const practiceButton = $('qb-modal-practice-btn');
  const prevBtn = $('qb-prev-btn');
  const nextBtn = $('qb-next-btn');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  const labels = {
    programming_knowledge: 'Kiến thức lập trình',
    technical_case: 'Tình huống kỹ thuật',
    algorithm_explanation: 'Giải thích thuật toán',
    ai_code_review: 'Phản biện code AI',
  };
  const difficultyLabels = {
    foundational: 'Nền tảng',
    applied: 'Vận dụng',
    intermediate: 'Trung bình',
    advanced: 'Nâng cao',
  };

  const normalize = text => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };

  function formatPrompt(node, value) {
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
    normalize(`${card.querySelector('.qb-card__question').textContent} ${card.querySelector('.qb-card__skills').textContent} ${card.dataset.id} ${card.dataset.company || ''} ${labels[card.dataset.category] || ''}`),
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

  function filter({ syncUrl = true } = {}) {
    const term = normalize(input.value.trim());
    const langVal = languageSelect ? languageSelect.value : 'all';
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
    $('qb-count-display').textContent = `Hiển thị ${count}/${cards.length} câu hỏi`;
    $('qb-results-heading').textContent = category === 'all' ? 'Tất cả câu hỏi' : labels[category];
    $('qb-empty').hidden = count > 0;
    updatePrevNextState();

    if (syncUrl) {
      const url = new URL(location.href);
      if (category === 'all') url.searchParams.delete('category'); else url.searchParams.set('category', category);
      if (languageSelect && languageSelect.value !== 'all') url.searchParams.set('lang', languageSelect.value); else url.searchParams.delete('lang');
      if (input.value.trim()) url.searchParams.set('q', input.value.trim()); else url.searchParams.delete('q');
      if (difficulty.value === 'all') url.searchParams.delete('difficulty'); else url.searchParams.set('difficulty', difficulty.value);
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    }
  }

  function restoreFilters() {
    const params = new URLSearchParams(location.search);
    category = chips.some(chip => chip.dataset.category === params.get('category')) ? params.get('category') : 'all';
    if (languageSelect) {
      languageSelect.value = [...languageSelect.options].some(option => option.value === params.get('lang')) ? params.get('lang') : 'all';
    }
    input.value = params.get('q') || '';
    difficulty.value = [...difficulty.options].some(option => option.value === params.get('difficulty')) ? params.get('difficulty') : 'all';
    filter({ syncUrl: false });
  }

  chips.forEach((chip, index) => {
    chip.addEventListener('click', () => { category = chip.dataset.category; filter(); });
    chip.addEventListener('keydown', event => {
      const next = ['ArrowRight', 'ArrowDown'].includes(event.key) ? (index + 1) % chips.length : ['ArrowLeft', 'ArrowUp'].includes(event.key) ? (index + chips.length - 1) % chips.length : event.key === 'Home' ? 0 : event.key === 'End' ? chips.length - 1 : null;
      if (next === null) return;
      event.preventDefault();
      chips[next].focus();
      chips[next].click();
    });
  });

  input.addEventListener('input', () => filter());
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
    button.textContent = 'Đang mở bài luyện…';
    $('qb-page-error').hidden = true;
    try {
      const data = await api.practiceQuestion(id);
      location.assign(data.redirect_url);
    } catch (error) {
      const message = `${error.message || 'Chưa mở được bài luyện.'} Bạn có thể thử lại.`;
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
    (items || []).forEach(text => ul.append(element('li', '', text)));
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
      link.setAttribute('aria-label', `${label} (mở tab mới)`);
      return link;
    } catch { return null; }
  }

  function detailTabs() {
    const tabs = element('div', 'v2-tabs qb-detail-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', 'Chi tiết câu hỏi');
    const panels = [], buttons = [];
    ['Nội dung', 'Thông tin & nguồn'].forEach((label, index) => {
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
        const next = event.key === 'ArrowRight' ? (i + 1) % 2 : event.key === 'ArrowLeft' ? (i + 1) % 2 : event.key === 'Home' ? 0 : event.key === 'End' ? 1 : null;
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
    const typeChip = element('span', 'v2-type-chip', labels[q.category] || 'Câu hỏi kỹ thuật');
    typeChip.setAttribute('data-category', q.category || '');
    heading.append(typeChip);
    if (q.difficulty) heading.append(element('span', 'badge badge--neutral', `Độ khó: ${difficultyLabels[q.difficulty] || q.difficulty}`));
    const sourceLabel = q.source?.author?.split(',')[0] || q.source?.id || 'Đã xác minh';
    const sourceButton = element('button', 'btn btn--ghost btn--sm', `Nguồn: ${sourceLabel}`);
    sourceButton.type = 'button';
    sourceButton.addEventListener('click', tabs.showInfo);
    heading.append(sourceButton);

    const title = element('h3', 'v2-mini-heading', 'Đề bài');
    title.id = 'qb-question-sheet-title';
    const prompt = element('p', 'qb-question-prompt');
    formatPrompt(prompt, q.prompt);
    sheet.append(heading, title, prompt);

    if (q.constraints?.length) {
      const cBox = element('div', 'v2-constraints-callout');
      cBox.append(element('h4', '', 'Ràng buộc cần lưu ý'), list(q.constraints));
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
      skills.setAttribute('aria-label', 'Kỹ năng');
      q.skill_labels.forEach(skill => skills.append(element('li', '', skill)));
      sheet.append(skills);
    }
    tabs.main.append(sheet);

    const info = element('section', 'qb-facts-sheet stack');
    info.id = 'qb-information';
    info.append(element('h3', 'v2-mini-heading', 'Thông tin câu hỏi'));
    const facts = element('dl', 'v2-summary-dl');
    [['Kỹ năng', (q.skill_labels || []).join(' · ')], ['Độ khó', difficultyLabels[q.difficulty] || q.difficulty], ['Phiên bản', `v${q.version}`], ['Mã tham chiếu', q.id]].forEach(([label, value]) => {
      const row = element('div'); row.append(element('dt', '', label), element('dd', '', value || 'Chưa có thông tin')); facts.append(row);
    });
    info.append(facts);
    tabs.info.append(info);

    const sourceCard = element('section', 'qb-facts-sheet qb-source-sheet stack');
    sourceCard.append(element('h3', 'v2-mini-heading', 'Nguồn tham khảo & giấy phép'));
    if (q.source) {
      const sourceFacts = element('dl', 'v2-summary-dl');
      const sourceLink = webLink(q.source.url, 'Mở tài liệu gốc');
      const licenseLink = webLink(q.source.license_url, q.source.license_identifier || 'Xem giấy phép');
      [['Tác giả / Nguồn', q.source.author || q.source.id], ['Liên kết gốc', sourceLink || 'Chưa có liên kết'], ['Giấy phép SPDX', licenseLink || q.source.license_identifier], ['Phiên bản nguồn', q.source.revision]].forEach(([label, value]) => {
        const row = element('div'), description = element('dd');
        if (value instanceof Node) description.append(value); else description.textContent = value || 'Chưa có thông tin';
        row.append(element('dt', '', label), description); sourceFacts.append(row);
      });
      sourceCard.append(sourceFacts);
      if (q.source.required_notice) sourceCard.append(element('p', 'form-hint', q.source.required_notice));
    } else sourceCard.append(element('p', 'text-muted', 'Chưa có thông tin nguồn cho câu hỏi này.'));
    tabs.info.append(sourceCard);

    if (canViewGuidance) {
      const criteria = q.rubric?.criteria || [];
      const rubric = disclosure('Tiêu chí đánh giá · Rubric', `${criteria.length} tiêu chí`, 'qb-rubric');
      criteria.forEach(criterion => {
        const card = element('article', 'qb-criterion stack');
        card.append(element('h4', '', criterion.label), element('h5', 'v2-mini-heading', 'Bằng chứng cần thể hiện'), list(criterion.expected_evidence));
        const levels = element('ol', 'qb-levels');
        (criterion.levels || []).forEach(level => {
          const li = element('li');
          li.append(element('strong', 'qb-score', `${level.score} điểm: `), element('span', '', level.description));
          levels.append(li);
        });
        card.append(levels);
        rubric.body.append(card);
      });
      if (!criteria.length) rubric.body.append(element('p', 'text-muted', 'Chưa có tiêu chí được công bố cho câu này.'));
      tabs.main.append(rubric.details);

      const hints = q.hints || [];
      const guidance = disclosure('Gợi ý tham khảo', hints.length ? `${hints.length} cấp độ` : 'Chưa có gợi ý riêng', 'qb-hints');
      hints.forEach(hint => {
        const item = element('article', 'qb-hint');
        item.append(element('h4', '', hint.title), element('p', '', hint.content));
        guidance.body.append(item);
      });
      if (!hints.length) guidance.body.append(element('p', 'text-muted', 'Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án.'));
      tabs.main.append(guidance.details);
    } else {
      const notice = element('p', 'form-hint', 'Đăng nhập để xem tiêu chí Rubric, gợi ý 3 cấp độ và bắt đầu luyện câu hỏi này.');
      tabs.main.append(notice);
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
      practiceButton.removeAttribute('aria-busy');
    }
    content.setAttribute('aria-busy', 'true');
    const loading = element('p', 'qb-loading text-muted', 'Đang tải chi tiết câu hỏi…');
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
      const message = element('p', 'alert alert--error', 'Chưa tải được câu hỏi. Hãy thử lại; các bộ lọc vẫn được giữ.');
      message.setAttribute('role', 'alert');
      const retry = element('button', 'btn btn--secondary btn--sm', 'Thử tải lại');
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

  restoreFilters();
})();
