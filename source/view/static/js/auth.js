/* Native account forms: accessible password visibility, localized inline validation, error clearing, and profile draft recovery. */
(() => {
  'use strict';
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;
  const isEnLocale = () => (window.__I18N__?.getLocale?.() || document.documentElement?.lang) === 'en';
  const PROFILE_DRAFT_STORAGE_KEY = 'interviewus.account_profile_draft.v1';
  const PROFILE_DRAFT_MAX_AGE_MS = 30 * 60 * 1000;
  const PROFILE_FIELD_NAMES = [
    'display_name',
    'target_position',
    'university',
    'major',
    'graduation_year',
    'semester',
    'phone',
    'github_url',
    'linkedin_url',
  ];

  const VALIDATION_MESSAGES = {
    name_empty: {
      vi: 'Vui lòng nhập họ và tên hiển thị.',
      en: 'Please enter your display name.',
    },
    email_empty: {
      vi: 'Vui lòng nhập địa chỉ email.',
      en: 'Please enter your email address.',
    },
    email_invalid: {
      vi: 'Vui lòng nhập địa chỉ email hợp lệ (ví dụ: minhanh@example.test).',
      en: 'Please enter a valid email address (for example, minhanh@example.test).',
    },
    password_empty: {
      vi: 'Vui lòng nhập mật khẩu.',
      en: 'Please enter your password.',
    },
    password_short: {
      vi: 'Mật khẩu cần có ít nhất 8 ký tự.',
      en: 'Password must be at least 8 characters.',
    },
  };

  function validationText(code) {
    const entry = VALIDATION_MESSAGES[code];
    if (!entry) return '';
    return isEnLocale() ? entry.en : entry.vi;
  }

  function syncPasswordButton(button) {
    const input = document.getElementById(button.dataset.passwordToggle);
    if (!input) return;
    const showing = input.type === 'text';
    const key = showing ? 'auth.hide_password' : 'auth.show_password';
    const rawField = (button.dataset.passwordLabel || '').trim();
    const field = /^[\p{Lu}]/u.test(rawField)
      ? `${rawField.charAt(0).toLowerCase()}${rawField.slice(1)}`
      : (rawField || (isEnLocale() ? 'password' : 'mật khẩu'));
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

  /* Persist /auth/account profile draft before submit & restore after login redirect */
  const profileForm = document.getElementById('candidate-profile');
  if (profileForm && typeof window !== 'undefined') {
    const readStorage = () => {
      try {
        return window.sessionStorage?.getItem(PROFILE_DRAFT_STORAGE_KEY) || null;
      } catch (_err) {
        return null;
      }
    };
    const writeStorage = (payload) => {
      try {
        window.sessionStorage?.setItem(PROFILE_DRAFT_STORAGE_KEY, JSON.stringify(payload));
      } catch (_err) {
        /* Ignore private-browsing storage quota errors. */
      }
    };
    const clearStorage = () => {
      try {
        window.sessionStorage?.removeItem(PROFILE_DRAFT_STORAGE_KEY);
      } catch (_err) {
        /* Ignore storage errors. */
      }
    };

    const syncStageCardSelection = () => {
      profileForm.querySelectorAll('input[name="career_stage"]').forEach(radio => {
        const card = radio.closest('.v2-stage-radio');
        if (card) card.classList.toggle('is-selected', Boolean(radio.checked));
      });
    };

    const saveProfileDraft = () => {
      const values = {};
      for (const fieldName of PROFILE_FIELD_NAMES) {
        const field = profileForm.elements?.namedItem?.(fieldName) || profileForm.querySelector(`[name="${fieldName}"]`);
        if (field && typeof field.value === 'string') {
          values[fieldName] = field.value;
        }
      }
      const checkedStage = profileForm.querySelector('input[name="career_stage"]:checked');
      values.career_stage = checkedStage ? checkedStage.value : '';
      writeStorage({ saved_at: Date.now(), values });
    };

    const searchParams = new URLSearchParams(window.location?.search || '');
    const hasServerError = Boolean(document.querySelector('.candidate-page .alert--error'));
    if (searchParams.get('profile_saved') === '1') {
      clearStorage();
    } else if (!hasServerError) {
      const rawDraft = readStorage();
      if (rawDraft) {
        try {
          const parsed = JSON.parse(rawDraft);
          const age = Date.now() - Number(parsed?.saved_at || 0);
          if (parsed && parsed.values && typeof parsed.values === 'object' && age >= 0 && age <= PROFILE_DRAFT_MAX_AGE_MS) {
            let changedAny = false;
            for (const fieldName of PROFILE_FIELD_NAMES) {
              if (Object.prototype.hasOwnProperty.call(parsed.values, fieldName)) {
                const field = profileForm.elements?.namedItem?.(fieldName) || profileForm.querySelector(`[name="${fieldName}"]`);
                if (field && field.value !== String(parsed.values[fieldName] ?? '')) {
                  field.value = String(parsed.values[fieldName] ?? '');
                  changedAny = true;
                }
              }
            }
            if (typeof parsed.values.career_stage === 'string') {
              profileForm.querySelectorAll('input[name="career_stage"]').forEach(radio => {
                const shouldCheck = radio.value === parsed.values.career_stage;
                if (radio.checked !== shouldCheck) {
                  radio.checked = shouldCheck;
                  changedAny = true;
                }
              });
              syncStageCardSelection();
            }
            clearStorage();
            if (changedAny && typeof document.createElement === 'function') {
              const banner = document.createElement('div');
              banner.className = 'alert alert--status';
              banner.setAttribute('role', 'status');
              banner.dataset.restoredDraftBanner = 'true';
              const syncBannerText = () => {
                banner.textContent = isEnLocale()
                  ? 'Restored your unsaved profile edits after signing in — click Save to apply.'
                  : 'Đã khôi phục nội dung hồ sơ chưa lưu sau khi đăng nhập — hãy bấm Lưu để cập nhật.';
              };
              syncBannerText();
              document.addEventListener('ui:locale-changed', syncBannerText);
              profileForm.prepend(banner);
            }
          } else {
            clearStorage();
          }
        } catch (_err) {
          clearStorage();
        }
      }
    }

    const syncEducationFields = () => {
      const stage = profileForm.querySelector('input[name="career_stage"]:checked')?.value;
      const semester = document.getElementById('profile-semester-field');
      if (semester) semester.hidden = stage === 'fresher' || stage === 'junior';
    };
    syncEducationFields();
    profileForm.addEventListener('change', () => { syncStageCardSelection(); syncEducationFields(); });
    profileForm.addEventListener('submit', saveProfileDraft);
    document.querySelectorAll('form[action="/auth/logout"]').forEach(logoutForm => {
      logoutForm.addEventListener('submit', clearStorage);
    });
  }

  document.addEventListener('ui:locale-changed', () => {
    document.querySelectorAll('[data-password-toggle]').forEach(syncPasswordButton);
  });

  const form = document.querySelector('.auth-form');
  if (!form) return;
  const serverAlert = document.getElementById('auth-error');
  const nameInput = document.getElementById('auth-name');
  const nameError = document.getElementById('auth-name-error');
  const emailInput = document.getElementById('auth-email');
  const emailError = document.getElementById('auth-email-error');
  const password = document.getElementById('auth-password');
  const passwordError = document.getElementById('auth-password-error');
  const confirmation = document.getElementById('auth-password-confirm');
  const confirmError = document.getElementById('auth-confirm-error');
  const submit = form.querySelector?.('[type="submit"]') || null;
  const label = submit?.querySelector?.('[data-auth-submit-label]') || null;
  const defaultLabel = () =>
    window.__I18N__?.t(form.dataset.authMode === 'register' ? 'header.register' : 'header.login') ||
    (label ? label.textContent : '');
  let submitting = false;
  window.__I18N__?.registerGuard(() => !submitting);

  function clearServerAlert() {
    if (!serverAlert || serverAlert.hidden) return;
    serverAlert.hidden = true;
    form.removeAttribute('aria-describedby');
  }

  function showFieldError(input, errorNode, codeOrText, isCode = true) {
    if (!input) return;
    input.setAttribute('aria-invalid', 'true');
    if (errorNode) {
      if (isCode) {
        errorNode.dataset.validationCode = codeOrText;
        errorNode.textContent = validationText(codeOrText);
      } else {
        delete errorNode.dataset.validationCode;
        errorNode.textContent = codeOrText;
      }
      errorNode.hidden = false;
    }
  }

  function clearFieldError(input, errorNode) {
    if (!input) return;
    input.setCustomValidity?.('');
    input.removeAttribute('aria-invalid');
    if (errorNode) {
      delete errorNode.dataset.validationCode;
      errorNode.hidden = true;
    }
  }

  function clearMismatch() {
    clearFieldError(confirmation, confirmError);
  }

  function isValidEmailFormat(rawValue) {
    const trimmed = String(rawValue || '').trim();
    return Boolean(trimmed) && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed);
  }

  document.addEventListener('ui:locale-changed', () => {
    for (const errNode of [nameError, emailError, passwordError]) {
      if (errNode && !errNode.hidden && errNode.dataset.validationCode) {
        errNode.textContent = validationText(errNode.dataset.validationCode);
      }
    }
    if (confirmError && !confirmError.hidden) {
      confirmError.textContent = ui(
        'phrase.727beb48a53e',
        isEnLocale() ? 'The passwords do not match.' : 'Hai mật khẩu chưa trùng khớp.'
      );
    }
  });

  nameInput?.addEventListener('input', () => {
    clearServerAlert();
    clearFieldError(nameInput, nameError);
  });
  emailInput?.addEventListener('input', () => {
    clearServerAlert();
    clearFieldError(emailInput, emailError);
  });
  password?.addEventListener('input', () => {
    clearServerAlert();
    clearFieldError(password, passwordError);
    clearMismatch();
  });
  confirmation?.addEventListener('input', () => {
    clearServerAlert();
    clearMismatch();
  });

  form.addEventListener('submit', event => {
    if (submitting) {
      event.preventDefault();
      return;
    }

    let firstInvalid = null;
    const isRegister = form.dataset.authMode === 'register';

    if (isRegister && nameInput) {
      if (!nameInput.value.trim()) {
        showFieldError(nameInput, nameError, 'name_empty');
        firstInvalid = firstInvalid || nameInput;
      } else {
        clearFieldError(nameInput, nameError);
      }
    }

    if (emailInput) {
      const trimmedEmail = emailInput.value.trim();
      if (!trimmedEmail) {
        showFieldError(emailInput, emailError, 'email_empty');
        firstInvalid = firstInvalid || emailInput;
      } else if (!isValidEmailFormat(trimmedEmail)) {
        showFieldError(emailInput, emailError, 'email_invalid');
        firstInvalid = firstInvalid || emailInput;
      } else {
        emailInput.value = trimmedEmail;
        clearFieldError(emailInput, emailError);
      }
    }

    if (password) {
      if (!password.value) {
        showFieldError(password, passwordError, 'password_empty');
        firstInvalid = firstInvalid || password;
      } else if (isRegister && password.value.length < 8) {
        showFieldError(password, passwordError, 'password_short');
        firstInvalid = firstInvalid || password;
      } else {
        clearFieldError(password, passwordError);
      }
    }

    if (confirmation && password) {
      if (!confirmation.value || password.value !== confirmation.value) {
        const msg = ui(
          'phrase.727beb48a53e',
          isEnLocale() ? 'The passwords do not match.' : 'Hai mật khẩu chưa trùng khớp.'
        );
        showFieldError(confirmation, confirmError, msg, false);
        firstInvalid = firstInvalid || confirmation;
      } else {
        clearMismatch();
      }
    }

    if (firstInvalid) {
      event.preventDefault();
      clearServerAlert();
      firstInvalid.focus();
      return;
    }

    submitting = true;
    form.setAttribute('aria-busy', 'true');
    if (submit) submit.disabled = true;
    if (label) {
      label.textContent =
        isRegister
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

  serverAlert?.focus();
})();
