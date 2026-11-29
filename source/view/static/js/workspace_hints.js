/* Optional, curated guidance; independent of answer saving and submission. */
(() => {
  'use strict';
  const api = window.InterviewApi;
  document.querySelectorAll('.js-load-hint').forEach(button => {
    button.addEventListener('click', async () => {
      const content = document.getElementById(button.getAttribute('aria-controls'));
      if (!content) return;
      if (button.dataset.loaded === 'true') {
        content.hidden = !content.hidden;
        button.setAttribute('aria-expanded', String(!content.hidden));
        return;
      }
      button.disabled = true;
      button.setAttribute('aria-busy', 'true');
      try {
        const hints = await api.getHints(button.dataset.questionId, Number(button.dataset.level));
        content.textContent = hints.map(hint => hint.content).join('\n\n') || 'Hãy nêu rõ giả định, ràng buộc và cách kiểm chứng phương án của bạn.';
        content.hidden = false;
        button.dataset.loaded = 'true';
        button.setAttribute('aria-expanded', 'true');
      } catch (error) {
        content.textContent = error.message || 'Chưa tải được gợi ý. Hãy bấm lại để thử.';
        content.hidden = false;
        button.setAttribute('aria-expanded', 'true');
      } finally {
        button.disabled = false;
        button.removeAttribute('aria-busy');
      }
    });
  });
})();
