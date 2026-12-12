/* Optional, curated guidance; independent of answer saving and submission. */
(() => {
  'use strict';
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const api = window.InterviewApi;
  function currentWorkspaceDraft() {
    const prose = document.getElementById('answer-text')?.value || '';
    const code = document.getElementById('answer-code')?.value || '';
    if (!code.trim()) return prose.trim();
    const lang = document.querySelector('[data-coding-panel]')?.dataset?.codingLang || 'python';
    const block = `\`\`\`${lang}\n${code.replace(/\s+$/, '')}\n\`\`\``;
    return prose.trim() ? `${prose.replace(/\s+$/, '')}\n\n${block}` : block;
  }
  document.querySelectorAll('.js-load-hint').forEach(button => {
    let loadedDraft = null;
    button.addEventListener('click', async () => {
      const content = document.getElementById(button.getAttribute('aria-controls'));
      if (!content) return;
      const draft = currentWorkspaceDraft();
      if (button.dataset.loaded === 'true' && loadedDraft === draft) {
        content.hidden = !content.hidden;
        button.setAttribute('aria-expanded', String(!content.hidden));
        return;
      }
      button.disabled = true;
      button.setAttribute('aria-busy', 'true');
      try {
        const track = button.dataset.track || null;
        const rawVersion = Number(button.dataset.questionVersion);
        const questionVersion = Number.isInteger(rawVersion) && rawVersion >= 1 ? rawVersion : null;
        const hints = draft && typeof api.generateHint === 'function'
          ? [await api.generateHint(button.dataset.questionId, Number(button.dataset.level), draft, track, questionVersion)]
          : await api.getHints(button.dataset.questionId, Number(button.dataset.level), track, questionVersion);
        const hintText = hints.map(hint => hint.content).join('\n\n') || localeText('Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án của bạn.');
        if (window.InterviewMarkdown) {
          window.InterviewMarkdown.formatRichText(content, hintText);
        } else {
          content.textContent = hintText;
        }
        content.hidden = false;
        button.dataset.loaded = 'true';
        loadedDraft = draft;
        button.setAttribute('aria-expanded', 'true');
        window.InterviewSoundFX?.playNotify();
      } catch (error) {
        content.textContent = error.message || localeText('Chưa tải được gợi ý. Hãy bấm lại để thử.');
        content.hidden = false;
        button.setAttribute('aria-expanded', 'true');
        window.InterviewSoundFX?.playSoftError();
      } finally {
        button.disabled = false;
        button.removeAttribute('aria-busy');
      }
    });
  });
})();
