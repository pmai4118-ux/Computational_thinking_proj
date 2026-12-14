/* Native account links and POST logout; the popup only controls presentation. */
(() => {
  'use strict';
  const menu = document.getElementById('user-menu');
  const triggers = [...document.querySelectorAll('[data-user-menu-toggle]')];
  if (!menu || !triggers.length) return;
  let active = null;
  const close = (restore = false) => {
    menu.hidden = true;
    triggers.forEach(button => button.setAttribute('aria-expanded', 'false'));
    if (restore) active?.focus();
  };
  const position = () => {
    if (!active || menu.hidden) return;
    const rect = active.getBoundingClientRect();
    const mobile = window.innerWidth < 900;
    const left = mobile ? window.innerWidth - menu.offsetWidth - 12 : rect.right + 12;
    const top = mobile ? rect.bottom + 8 : rect.bottom - menu.offsetHeight;
    menu.style.left = `${Math.max(12, Math.min(left, window.innerWidth - menu.offsetWidth - 12))}px`;
    menu.style.top = `${Math.max(12, Math.min(top, window.innerHeight - menu.offsetHeight - 12))}px`;
  };
  triggers.forEach(trigger => trigger.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button > 0) return;
    event.preventDefault();
    const opening = menu.hidden || active !== trigger;
    close();
    if (!opening) return;
    document.dispatchEvent(new Event('ui:close-quick-settings'));
    active = trigger;
    menu.hidden = false;
    active.setAttribute('aria-expanded', 'true');
    position();
    menu.querySelector('a, button')?.focus();
  }));
  triggers.forEach(trigger => trigger.addEventListener('keydown', event => {
    if (event.key === ' ' && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      trigger.click();
    }
  }));
  document.addEventListener('click', event => {
    if (!menu.contains(event.target) && !triggers.some(trigger => trigger.contains(event.target))) close();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !menu.hidden) { event.preventDefault(); close(true); }
  });
  document.addEventListener('focusin', event => {
    if (!menu.hidden && !menu.contains(event.target) && !triggers.includes(event.target)) close();
  });
  document.addEventListener('ui:close-user-menu', () => close());
  window.addEventListener('resize', () => close());
  window.addEventListener('scroll', () => close(), true);
  // Account profile drafts belong to the signed-in browser, not the next user.
  menu.querySelector('form')?.addEventListener('submit', () => {
    try { sessionStorage.removeItem('interviewus.account_profile_draft.v1'); } catch (_) { /* storage blocked */ }
  });
})();
