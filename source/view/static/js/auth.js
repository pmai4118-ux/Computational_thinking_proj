/* Native account forms: accessible password visibility, inline recovery hint, and submission state. */
(() => {
  'use strict';
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  function syncPasswordButton(button) {
    const input = document.getElementById(button.dataset.passwordToggle);
    if (!input) return;
    const showing = input.type === 'text';
    const key = showing ? 'auth.hide_password' : 'auth.show_password';
    const rawField = (button.dataset.passwordLabel || '').trim();
    const field = /^[\p{Lu}]/u.test(rawField)
      ? `${rawField.charAt(0).toLowerCase()}${rawField.slice(1)}`
      : (rawField || (document.documentElement?.lang === 'en' ? 'password' : 'mật khẩu'));
    button.setAttribute(
      'aria-label',
      window.__I18N__?.t(key, { field }) || (showing ? `Ẩn ${field}` : `Hiện ${field}`).trim()
    );
    button.setAttribute('aria-pressed', String(showing));

    const showIcon = button.querySelector('[data-eye-icon="show"]');
    const hideIcon = button.querySelector('[data-eye-icon="hide"]');
    if (showIcon && hideIcon) {
      showIcon.hidden = showing;
      hideIcon.hidden = !showing;
    }

    const eyeLabel = button.querySelector('[data-eye-label]');
    if (eyeLabel) {
      eyeLabel.textContent = showing ? ui('auth.eye_hide', 'Ẩn') : ui('auth.eye_show', 'Hiện');
    }
  }

  document.querySelectorAll('[data-password-toggle]').forEach(button => {
    syncPasswordButton(button);
    button.addEventListener('click', () => {
      const input = document.getElementById(button.dataset.passwordToggle);
      if (!input) return;
      input.type = input.type === 'text' ? 'password' : 'text';
      syncPasswordButton(button);
    });
  });

  document.querySelectorAll('[data-forgot-toggle]').forEach(trigger => {
    const targetId = trigger.getAttribute('aria-controls');
    const note = targetId ? document.getElementById(targetId) : null;
    if (!note) return;
    trigger.addEventListener('click', () => {
      const nextExpanded = trigger.getAttribute('aria-expanded') !== 'true';
      trigger.setAttribute('aria-expanded', String(nextExpanded));
      note.hidden = !nextExpanded;
    });
  });

  document.addEventListener('ui:locale-changed', () => {
    document.querySelectorAll('[data-password-toggle]').forEach(syncPasswordButton);
  });

  const form = document.querySelector('.auth-form');
  if (!form) return;
  const password = document.getElementById('auth-password');
  const confirmation = document.getElementById('auth-password-confirm');
  const confirmError = document.getElementById('auth-confirm-error');
  const submit = form.querySelector('[type="submit"]');
  const label = submit?.querySelector('[data-auth-submit-label]');
  const defaultLabel = () =>
    window.__I18N__?.t(form.dataset.authMode === 'register' ? 'header.register' : 'header.login') ||
    (label ? label.textContent : '');
  let submitting = false;
  window.__I18N__?.registerGuard(() => !submitting);

  document.addEventListener('ui:locale-changed', () => {
    if (confirmation?.getAttribute('aria-invalid') === 'true') {
      confirmation.setCustomValidity(ui('phrase.727beb48a53e', 'Hai mật khẩu chưa trùng khớp.'));
    }
  });

  function clearMismatch() {
    if (!confirmation) return;
    confirmation.setCustomValidity('');
    confirmation.removeAttribute('aria-invalid');
    if (confirmError) confirmError.hidden = true;
  }

  password?.addEventListener('input', clearMismatch);
  confirmation?.addEventListener('input', clearMismatch);

  form.addEventListener('submit', event => {
    if (submitting) {
      event.preventDefault();
      return;
    }
    if (confirmation && password && password.value !== confirmation.value) {
      event.preventDefault();
      confirmation.setCustomValidity(ui('phrase.727beb48a53e', 'Hai mật khẩu chưa trùng khớp.'));
      confirmation.setAttribute('aria-invalid', 'true');
      if (confirmError) confirmError.hidden = false;
      confirmation.focus();
      return;
    }
    submitting = true;
    form.setAttribute('aria-busy', 'true');
    if (submit) submit.disabled = true;
    if (label) {
      label.textContent =
        form.dataset.authMode === 'register'
          ? ui('phrase.1f6d46308721', 'Đang tạo tài khoản…')
          : ui('phrase.354f1c4951bc', 'Đang đăng nhập…');
    }
  });

  window.addEventListener('pageshow', () => {
    submitting = false;
    if (submit) submit.disabled = false;
    form.removeAttribute('aria-busy');
    if (label) label.textContent = defaultLabel();
  });

  document.getElementById('auth-error')?.focus();
})();
