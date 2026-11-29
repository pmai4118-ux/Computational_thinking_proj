/* Question Bank presentation: safe DOM rendering, native dialog and optional guidance. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const grid = $('qb-grid');
  if (!grid) return;
  const canViewGuidance = grid.dataset.accountAuthenticated === 'true';
  const cards = [...grid.querySelectorAll('.qb-card')];
  const chips = [...document.querySelectorAll('.qb-chip')];
  const rail = $('qb-filter-scroll');
  const marker = document.querySelector('.qb-filter-marker');
  const input = $('qb-search-input');
  const modal = $('qb-modal');
  const content = $('qb-modal-details');
  const practiceButton = $('qb-modal-practice-btn');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const labels = { programming_knowledge: 'Kiến thức lập trình', technical_case: 'Tình huống kỹ thuật', algorithm_explanation: 'Giải thích thuật toán', ai_code_review: 'Lập luận kỹ thuật' };
  const difficultyLabels = { foundational: 'Nền tảng', applied: 'Vận dụng', intermediate: 'Trung bình', advanced: 'Nâng cao' };
  const normalize = text => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  // Format only explicit backtick spans; question text never becomes HTML.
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
    const title = card.querySelector('.qb-card__title');
    formatPrompt(title, title.textContent);
  });
  let category = 'all', selectedQuestion = null, returnFocus = null;
  let requestController = null, requestVersion = 0, practicePending = false;
  const searchable = new Map(cards.map(card => [card, normalize(`${card.querySelector('.qb-card__title').textContent} ${card.querySelector('.qb-card__skills').textContent} ${card.dataset.id} ${labels[card.dataset.category] || ''}`)]));

  function moveMarker() {
    requestAnimationFrame(() => {
      const active = chips.find(chip => chip.dataset.category === category) || chips[0];
      marker.style.transform = `translateX(${active.offsetLeft}px) scaleX(${active.offsetWidth / 100})`;
    });
  }
  function filter({ syncUrl = true, animate = false } = {}) {
    const term = normalize(input.value.trim());
    let count = 0;
    cards.forEach(card => {
      const visible = (category === 'all' || card.dataset.category === category) && (!term || searchable.get(card).includes(term));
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
    $('qb-count-display').textContent = `Hiển thị ${count}/${cards.length} câu hỏi`;
    $('qb-empty').hidden = count > 0;
    if (syncUrl) {
      const url = new URL(location.href);
      if (category === 'all') url.searchParams.delete('category'); else url.searchParams.set('category', category);
      if (input.value.trim()) url.searchParams.set('q', input.value.trim()); else url.searchParams.delete('q');
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    }
    moveMarker();
  }
  function restoreFilters() {
    const params = new URLSearchParams(location.search);
    category = chips.some(chip => chip.dataset.category === params.get('category')) ? params.get('category') : 'all';
    input.value = params.get('q') || '';
    filter({ syncUrl: false });
  }
  chips.forEach((chip, index) => {
    chip.addEventListener('click', () => { category = chip.dataset.category; filter({ animate: true }); });
    chip.addEventListener('keydown', event => {
      const next = event.key === 'ArrowRight' ? (index + 1) % chips.length : event.key === 'ArrowLeft' ? (index + chips.length - 1) % chips.length : event.key === 'Home' ? 0 : event.key === 'End' ? chips.length - 1 : null;
      if (next === null) return;
      event.preventDefault();
      chips[next].focus();
      chips[next].click();
      chips[next].scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: reducedMotion.matches ? 'instant' : 'smooth' });
    });
  });
  input.addEventListener('input', () => filter());
  $('qb-reset-filters').addEventListener('click', () => { input.value = ''; category = 'all'; filter({ animate: true }); input.focus(); });
  window.addEventListener('popstate', restoreFilters);
  window.addEventListener('resize', moveMarker);
  document.fonts?.ready.then(moveMarker);

  // Mouse drag supplements the native touch scrollbar and keyboard controls.
  let drag = null, suppressClick = false;
  rail.addEventListener('pointerdown', event => {
    if (event.pointerType !== 'mouse' || event.button !== 0 || rail.scrollWidth <= rail.clientWidth) return;
    suppressClick = false;
    drag = { id: event.pointerId, x: event.clientX, scroll: rail.scrollLeft, moved: false };
  });
  rail.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id) return;
    const distance = event.clientX - drag.x;
    if (!drag.moved && Math.abs(distance) < 6) return;
    drag.moved = true;
    rail.setPointerCapture(event.pointerId);
    rail.classList.add('is-dragging');
    rail.scrollLeft = drag.scroll - distance;
    event.preventDefault();
  });
  const endDrag = event => {
    if (!drag || event.pointerId !== drag.id) return;
    suppressClick = drag.moved;
    if (rail.hasPointerCapture(event.pointerId)) rail.releasePointerCapture(event.pointerId);
    rail.classList.remove('is-dragging');
    drag = null;
  };
  rail.addEventListener('pointerup', endDrag);
  rail.addEventListener('pointercancel', endDrag);
  rail.addEventListener('pointerleave', event => { if (drag && !drag.moved) endDrag(event); });
  rail.addEventListener('click', event => {
    if (!suppressClick) return;
    suppressClick = false;
    event.preventDefault();
    event.stopPropagation();
  }, true);

  async function json(url, options = {}) {
    const response = await fetch(url, options);
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Chưa thực hiện được thao tác. Hãy thử lại.');
    return result;
  }
  async function practice(id, button) {
    if (!id || practicePending) return;
    practicePending = true;
    const original = button.textContent;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = 'Đang mở bài luyện…';
    $('qb-page-error').hidden = true;
    try {
      const data = await json(`/api/questions/${encodeURIComponent(id)}/practice`, { method: 'POST' });
      location.assign(data.redirect_url);
    } catch (error) {
      const message = `${error.message || 'Chưa mở được bài luyện.'} Bạn có thể thử lại.`;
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
    const tabs = element('div', 'qb-detail-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', 'Chi tiết câu hỏi');
    const panels = [], buttons = [];
    ['Nội dung', 'Thông tin & nguồn'].forEach((label, index) => {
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
    modal.dataset.category = q.category;
    const tabs = detailTabs();
    const sheet = element('section', 'qb-question-sheet');
    sheet.setAttribute('aria-labelledby', 'qb-question-sheet-title');
    const heading = element('div', 'qb-question-heading');
    heading.append(element('span', 'qb-tag', labels[q.category] || 'Câu hỏi kỹ thuật'));
    if (q.difficulty) heading.append(element('span', 'qb-difficulty', `Độ khó: ${difficultyLabels[q.difficulty] || q.difficulty}`));
    const references = element('div', 'qb-card__references qb-question-references');
    const sourceLabel = q.source?.author?.split(',')[0] || q.source?.id || 'Chưa có thông tin';
    const sourceButton = element('button', 'qb-source-tag', `Nguồn: ${sourceLabel}`);
    sourceButton.type = 'button';
    sourceButton.addEventListener('click', tabs.showInfo);
    const idTag = element('span', 'qb-id-tag');
    idTag.append(element('span', '', 'ID:'), document.createTextNode(' '), element('span', 'qb-id-tag__value', q.id));
    references.append(idTag, sourceButton, element('span', 'qb-version-tag', `Phiên bản ${q.version}`));
    const title = element('h3', 'qb-question-sheet__title', 'Đề bài');
    title.id = 'qb-question-sheet-title';
    const prompt = element('p', 'qb-question-prompt');
    formatPrompt(prompt, q.prompt);
    sheet.append(heading, references, title, prompt);
    if (q.code) { const pre = element('pre', 'qb-code'); pre.append(element('code', '', q.code)); sheet.append(pre); }
    if (q.skill_labels?.length) {
      const skills = element('ul', 'qb-skill-list qb-question-skills');
      skills.setAttribute('aria-label', 'Kỹ năng');
      q.skill_labels.forEach(skill => skills.append(element('li', '', skill)));
      sheet.append(skills);
    }
    tabs.main.append(sheet);
    const info = element('section', 'qb-facts-sheet');
    info.id = 'qb-information';
    info.append(element('h3', '', 'Thông tin câu hỏi'));
    const facts = element('dl', 'qb-information');
    [['Mã câu hỏi', q.id], ['Phiên bản', q.version], ['Kỹ năng', (q.skill_labels || []).join(' · ')], ['Độ khó', difficultyLabels[q.difficulty] || q.difficulty]].forEach(([label, value]) => {
      const row = element('div'); row.append(element('dt', '', label), element('dd', '', value || 'Chưa có thông tin')); facts.append(row);
    });
    info.append(facts);
    if (q.constraints?.length) { info.append(element('h4', '', 'Ràng buộc cần lưu ý'), list(q.constraints)); }
    tabs.info.append(info);
    const sourceCard = element('section', 'qb-facts-sheet qb-source-sheet');
    sourceCard.append(element('h3', '', 'Nguồn tham khảo'));
    if (q.source) {
      const sourceFacts = element('dl', 'qb-information');
      const sourceLink = webLink(q.source.url, 'Mở tài liệu gốc');
      const licenseLink = webLink(q.source.license_url, q.source.license_identifier || 'Xem giấy phép');
      [['Tác giả', q.source.author], ['Nguồn', sourceLink || 'Chưa có liên kết'], ['Giấy phép', licenseLink || q.source.license_identifier], ['Revision', q.source.revision]].forEach(([label, value]) => {
        const row = element('div'), description = element('dd');
        if (value instanceof Node) description.append(value); else description.textContent = value || 'Chưa có thông tin';
        row.append(element('dt', '', label), description); sourceFacts.append(row);
      });
      sourceCard.append(sourceFacts);
      if (q.source.required_notice) sourceCard.append(element('p', 'qb-source-notice', q.source.required_notice));
    } else sourceCard.append(element('p', 'qb-modal-note', 'Chưa có thông tin nguồn cho câu hỏi này.'));
    tabs.info.append(sourceCard);

    if (canViewGuidance) {
      const criteria = q.rubric?.criteria || [];
      const rubric = disclosure('Tiêu chí đánh giá · Rubric', `${criteria.length} tiêu chí`, 'qb-rubric');
      criteria.forEach(criterion => {
        const card = element('article', 'qb-criterion');
        card.append(element('h4', '', criterion.label), element('h5', '', 'Bằng chứng cần thể hiện'), list(criterion.expected_evidence));
        card.append(element('h5', '', 'Các mức đánh giá'));
        const levels = element('ol', 'qb-levels');
        (criterion.levels || []).forEach(level => { const li = element('li'); li.append(element('span', 'qb-score', `${level.score} điểm`), element('span', '', level.description)); levels.append(li); });
        card.append(levels);
        rubric.body.append(card);
      });
      if (!criteria.length) rubric.body.append(element('p', 'qb-modal-note', 'Chưa có tiêu chí được công bố cho câu này.'));
      tabs.main.append(rubric.details);

      const hints = q.hints || [];
      const guidance = disclosure('Gợi ý tham khảo', hints.length ? `${hints.length} cấp độ` : 'Chưa có gợi ý riêng', 'qb-hints');
      hints.forEach(hint => {
        const item = element('article', 'qb-hint');
        item.append(element('h4', '', hint.title), element('p', '', hint.content));
        guidance.body.append(item);
      });
      if (!hints.length) guidance.body.append(element('p', 'qb-modal-note', 'Chưa có gợi ý riêng cho câu này. Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án.'));
      tabs.main.append(guidance.details);
    } else {
      const notice = element('p', 'qb-modal-note', 'Đăng nhập để xem Rubric, gợi ý và bắt đầu luyện câu hỏi này.');
      const login = element('a', 'btn btn--primary', 'Đăng nhập để tiếp tục');
      login.href = '/auth/login?next=%2Fsetup';
      notice.append(document.createTextNode(' '), login);
      tabs.main.append(notice);
    }
    content.scrollTop = 0;
  }
  async function loadQuestion(id) {
    requestController?.abort();
    requestController = new AbortController();
    const version = ++requestVersion;
    selectedQuestion = null;
    practiceButton.disabled = true;
    practiceButton.textContent = 'Luyện câu này';
    practiceButton.removeAttribute('aria-busy');
    content.setAttribute('aria-busy', 'true');
    const loading = element('p', 'qb-loading', 'Đang mở câu hỏi…'); loading.setAttribute('role', 'status');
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
      const message = element('p', '', 'Chưa tải được câu hỏi. Hãy thử lại; các bộ lọc vẫn được giữ.'); message.setAttribute('role', 'alert');
      const retry = element('button', 'btn btn--secondary', 'Thử tải lại'); retry.type = 'button'; retry.addEventListener('click', () => loadQuestion(id));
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
