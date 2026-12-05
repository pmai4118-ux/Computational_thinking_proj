/* Native account forms: clear validation and visible submission state. */
(() => {
  'use strict';
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;
  function updatePasswordLabel(button) {
    const input = document.getElementById(button.dataset.passwordToggle);
    const key = input.type === 'text' ? 'auth.hide_password' : 'auth.show_password';
    button.setAttribute('aria-label', window.__I18N__?.t(key, { field: button.dataset.passwordLabel }) || button.dataset.passwordLabel);
  }
  document.querySelectorAll('[data-password-toggle]').forEach(button => {
    button.addEventListener('click', () => {
      const input = document.getElementById(button.dataset.passwordToggle);
      if (!input) return;
      const showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      button.querySelector('.material-symbols-outlined').textContent = showing ? 'visibility' : 'visibility_off';
      button.setAttribute('aria-pressed', String(!showing));
      updatePasswordLabel(button);
    });
  });
  document.addEventListener('ui:locale-changed', () => {
    document.querySelectorAll('[data-password-toggle]').forEach(updatePasswordLabel);
  });

  const form = document.querySelector('.auth-form');
  if (!form) return;
  const password = document.getElementById('auth-password');
  const confirmation = document.getElementById('auth-password-confirm');
  const confirmError = document.getElementById('auth-confirm-error');
  const submit = form.querySelector('[type="submit"]');
  const label = submit.querySelector('[data-auth-submit-label]');
  const defaultLabel = () => window.__I18N__?.t(form.dataset.authMode === 'register' ? 'header.register' : 'header.login') || label.textContent;
  let submitting = false;
  window.__I18N__?.registerGuard(() => !submitting);
  document.addEventListener('ui:locale-changed', () => {
    if (confirmation?.getAttribute('aria-invalid') === 'true') confirmation.setCustomValidity(ui("phrase.727beb48a53e", 'Hai mật khẩu chưa trùng khớp.'));
  });

  function showMismatch() {
    if (!confirmation) return;
    confirmation.setCustomValidity(ui("phrase.727beb48a53e", 'Hai mật khẩu chưa trùng khớp.'));
    confirmation.setAttribute('aria-invalid', 'true');
    if (confirmError) confirmError.hidden = false;
  }

  function clearMismatch() {
    if (!confirmation) return;
    confirmation.setCustomValidity('');
    confirmation.removeAttribute('aria-invalid');
    if (confirmError) confirmError.hidden = true;
  }

  function checkMismatchOnBlur() {
    if (!confirmation || !confirmation.value) return;
    if (password.value !== confirmation.value) showMismatch();
    else clearMismatch();
  }

  password?.addEventListener('input', clearMismatch);
  confirmation?.addEventListener('input', clearMismatch);
  password?.addEventListener('blur', checkMismatchOnBlur);
  confirmation?.addEventListener('blur', checkMismatchOnBlur);
  form.addEventListener('submit', event => {
    if (submitting) {
      event.preventDefault();
      return;
    }
    if (confirmation && password.value !== confirmation.value) {
      event.preventDefault();
      showMismatch();
      confirmation.focus();
      return;
    }
    submitting = true;
    form.setAttribute('aria-busy', 'true');
    submit.disabled = true;
    label.textContent = form.dataset.authMode === 'register' ? ui("phrase.1f6d46308721", 'Đang tạo tài khoản…') : ui("phrase.354f1c4951bc", 'Đang đăng nhập…');
  });
  window.addEventListener('pageshow', () => {
    submitting = false;
    submit.disabled = false;
    form.removeAttribute('aria-busy');
    label.textContent = defaultLabel();
  });
  document.getElementById('auth-error')?.focus();
})();
