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
    const label = window.__I18N__?.t?.(key) || fallback;
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.setAttribute('aria-label', label);
      button.setAttribute('title', label);
      button.setAttribute('aria-pressed', String(mode === 'dark'));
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
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.addEventListener('click', () => apply(theme === 'dark' ? 'light' : 'dark', true));
    });
    document.addEventListener('ui:locale-changed', () => syncToggleLabels(theme));

    // Mobile slide-over sidebar drawer (< 900px); desktop sidebar remains pinned.
    const sidebar = document.getElementById('app-sidebar');
    const menuToggle = document.querySelector('[data-sidebar-toggle]');
    const closeBtn = document.querySelector('[data-sidebar-close]');
    const backdrop = document.querySelector('[data-sidebar-backdrop]');
    if (sidebar && menuToggle && backdrop) {
      const setDrawer = (open, restoreFocus = false) => {
        sidebar.classList.toggle('is-drawer-open', open);
        backdrop.hidden = !open;
        menuToggle.setAttribute('aria-expanded', String(open));
        document.body.classList.toggle('v2-drawer-open', open);
        if (open) {
          closeBtn?.focus();
        } else if (restoreFocus) {
          menuToggle.focus();
        }
      };
      menuToggle.addEventListener('click', () => {
        const isOpen = sidebar.classList.contains('is-drawer-open');
        setDrawer(!isOpen, isOpen);
      });
      closeBtn?.addEventListener('click', () => setDrawer(false, true));
      backdrop.addEventListener('click', () => setDrawer(false, true));
      sidebar.querySelectorAll('a').forEach(link => {
        link.addEventListener('click', () => {
          if (sidebar.classList.contains('is-drawer-open')) setDrawer(false, false);
        });
      });
      document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && sidebar.classList.contains('is-drawer-open')) {
          setDrawer(false, true);
        }
      });
      const desktopMq = window.matchMedia?.('(min-width: 900px)');
      const handleMqChange = (event) => {
        if (event.matches && sidebar.classList.contains('is-drawer-open')) {
          setDrawer(false, false);
        }
      };
      desktopMq?.addEventListener?.('change', handleMqChange);
    }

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
