/* Apply shared theme & shell preferences before paint; resilient when storage is disabled. */
(() => {
  'use strict';
  const root = document.documentElement;
  const THEME_KEY = 'interviewus.theme';
  const LEGACY_THEME_KEY = 'interviewus.home-theme';
  const valid = value => value === 'light' || value === 'dark';

  let theme = 'light';
  try {
    const saved = localStorage.getItem(THEME_KEY);
    const legacy = localStorage.getItem(LEGACY_THEME_KEY);
    if (valid(saved)) theme = saved;
    else if (valid(legacy)) theme = legacy;
  } catch { /* Storage may be unavailable; controls still work for this page. */ }

  const syncToggleLabels = (mode) => {
    const key = mode === 'dark' ? 'sidebar.theme_toggle_to_light' : 'sidebar.theme_toggle_to_dark';
    const fallback = mode === 'dark'
      ? (root.lang === 'en' ? 'Switch to light theme' : 'Chuyển sang giao diện sáng')
      : (root.lang === 'en' ? 'Switch to dark theme' : 'Chuyển sang giao diện tối');
    const translated = window.__I18N__?.t?.(key);
    const label = translated && translated !== key ? translated : fallback;
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.dataset.currentTheme = mode;
      button.setAttribute('data-i18n-aria-label', key);
      button.setAttribute('data-i18n-title', key);
      button.setAttribute('aria-label', label);
      button.setAttribute('title', label);
    });
  };

  const apply = (mode, persist = false) => {
    if (!valid(mode)) return;
    const changed = root.dataset?.theme !== mode;
    if (changed && typeof root.setAttribute === 'function') {
      root.setAttribute('data-theme-switching', '');
    }
    theme = mode;
    root.dataset.theme = mode;
    document.querySelectorAll('[data-theme-mode]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.themeMode === mode));
    });
    document.querySelectorAll('[data-theme-option]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.themeOption === mode));
    });
    syncToggleLabels(mode);
    if (changed && typeof root.removeAttribute === 'function') {
      void root.offsetHeight;
      if (typeof requestAnimationFrame === 'function') {
        requestAnimationFrame(() => root.removeAttribute('data-theme-switching'));
      } else {
        root.removeAttribute('data-theme-switching');
      }
    }
    if (persist) {
      try { localStorage.setItem(THEME_KEY, mode); } catch { /* Optional preference. */ }
    }
  };

  apply(theme);

  document.addEventListener('DOMContentLoaded', () => {
    apply(theme);
    document.querySelectorAll('[data-theme-mode]').forEach(button => {
      button.addEventListener('click', () => apply(button.dataset.themeMode, true));
    });
    document.querySelectorAll('[data-theme-option]').forEach(button => {
      button.addEventListener('click', () => apply(button.dataset.themeOption, true));
    });
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.addEventListener('click', () => {
        const nextMode = root.dataset.theme === 'dark' ? 'light' : 'dark';
        apply(nextMode, true);
      });
    });
    document.addEventListener('ui:locale-changed', () => syncToggleLabels(theme));
    const header = document.querySelector('.site-header');
    const nav = document.getElementById('app-navigation');
    const alignNavigation = () => {
      if (header) root.style.setProperty('--app-header-height', `${header.getBoundingClientRect().height}px`);
      const active = nav?.querySelector('[aria-current="page"]');
      if (nav && active) {
        const current = active.getBoundingClientRect();
        const viewport = nav.getBoundingClientRect();
        if (current.left < viewport.left) nav.scrollLeft -= viewport.left - current.left;
        else if (current.right > viewport.right) nav.scrollLeft += current.right - viewport.right;
      }
    };
    alignNavigation();
    document.fonts?.ready.then(alignNavigation);
    if (header && typeof ResizeObserver === 'function') new ResizeObserver(alignNavigation).observe(header);
    else window.addEventListener('resize', alignNavigation);

    const settingsBtn = document.getElementById('open-app-settings');
    const settingsDialog = document.getElementById('app-settings-dialog');
    const resetBtn = document.getElementById('app-reset-preferences');
    const resetStatus = document.getElementById('app-reset-status');
    const accountMenu = document.querySelector('.account-menu');
    const accountToggle = accountMenu?.querySelector('summary');
    document.addEventListener('pointerdown', event => {
      if (accountMenu?.open && !accountMenu.contains(event.target) && !settingsDialog?.open) accountMenu.open = false;
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && accountMenu?.open && !settingsDialog?.open) {
        accountMenu.open = false;
        accountToggle?.focus();
      }
    });
    settingsDialog?.addEventListener('close', () => {
      if (accountMenu) accountMenu.open = false;
      accountToggle?.focus();
    });

    if (settingsBtn && settingsDialog) {
      settingsBtn.addEventListener('click', () => {
        if (accountMenu) accountMenu.open = false;
        if (resetStatus) {
          resetStatus.hidden = true;
          resetStatus.textContent = '';
        }
        if (typeof settingsDialog.showModal === 'function') {
          settingsDialog.showModal();
        }
      });
      document.getElementById('close-app-settings')?.addEventListener('click', () => settingsDialog.close());
      document.getElementById('done-app-settings')?.addEventListener('click', () => settingsDialog.close());
      settingsDialog.addEventListener('click', (event) => {
        if (event.target === settingsDialog) settingsDialog.close();
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        try {
          localStorage.removeItem(THEME_KEY);
          localStorage.removeItem(LEGACY_THEME_KEY);
        } catch { /* Storage may be unavailable; still reset current view. */ }
        apply('light', false);
        if (resetStatus) {
          resetStatus.textContent = root.lang === 'en'
            ? 'Light theme restored. Your practice sessions remain intact.'
            : 'Đã đặt lại giao diện sáng. Các phiên luyện tập vẫn được giữ nguyên.';
          resetStatus.hidden = false;
        }
      });
    }
  }, { once: true });

  window.addEventListener('storage', event => {
    if (event.key === THEME_KEY) {
      apply(valid(event.newValue) ? event.newValue : 'light');
    }
  });
})();
