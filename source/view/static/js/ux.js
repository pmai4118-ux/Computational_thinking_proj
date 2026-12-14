/* Presentation only: no requests, answer storage or grading changes. */
(() => {
  'use strict';
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const content = document.querySelector('#main-content');
  if (content && !motion.matches) {
    content.classList.add('ux-enter');
    content.addEventListener('animationend', event => {
      if (event.target === content) content.classList.remove('ux-enter');
    });
  }
  // Let native browser validation explain the error; mark only visited fields.
  document.addEventListener('invalid', event => {
    if (event.target.matches('input, textarea, select')) event.target.classList.add('ux-invalid');
  }, true);
  const refreshValidity = event => {
    if (event.target.matches('.ux-invalid') && event.target.validity.valid) event.target.classList.remove('ux-invalid');
  };
  document.addEventListener('input', refreshValidity);
  document.addEventListener('change', refreshValidity);
  window.addEventListener('pageshow', event => {
    if (event.persisted && content) content.classList.remove('ux-enter');
  });

  const SIDEBAR_KEY = 'interviewus.sidebar-collapsed';
  const root = document.documentElement;
  const syncSidebarCollapse = () => {
    const collapsed = root.dataset.sidebarCollapsed === 'true';
    const key = collapsed ? 'settings.sidebar_expand' : 'settings.sidebar_collapse';
    const isEn = root.lang === 'en';
    const fallback = collapsed
      ? (isEn ? 'Expand sidebar' : 'Mở rộng thanh bên')
      : (isEn ? 'Collapse sidebar' : 'Thu gọn thanh bên');
    const translated = window.__I18N__?.t?.(key);
    const label = translated && translated !== key ? translated : fallback;

    document.querySelectorAll('[data-sidebar-collapse]').forEach(btn => {
      btn.setAttribute('aria-expanded', String(!collapsed));
      btn.setAttribute('data-i18n-aria-label', key);
      btn.setAttribute('data-i18n-title', key);
      btn.setAttribute('aria-label', label);
      btn.setAttribute('title', label);
    });

    document.querySelectorAll('#app-sidebar .v2-nav-link, #app-sidebar .v2-account-chip').forEach(link => {
      if (collapsed) {
        const text = link.querySelector('span:not(.notification-count-badge), .session-owner-pill__title')?.textContent?.trim();
        if (text) link.setAttribute('title', text);
      } else if (!link.hasAttribute('data-i18n-title')) {
        link.removeAttribute('title');
      }
    });
  };

  syncSidebarCollapse();
  document.querySelectorAll('[data-sidebar-collapse]').forEach(btn => {
    btn.addEventListener('click', () => {
      const next = root.dataset.sidebarCollapsed !== 'true';
      if (next) root.dataset.sidebarCollapsed = 'true';
      else delete root.dataset.sidebarCollapsed;
      try {
        localStorage.setItem(SIDEBAR_KEY, String(next));
      } catch {
        /* Optional preference. */
      }
      syncSidebarCollapse();
    });
  });
  document.addEventListener('ui:locale-changed', syncSidebarCollapse);

  const quickToggles = Array.from(document.querySelectorAll('[data-quick-settings-toggle]'));
  const quickPopover = document.querySelector('#quick-settings-popover');
  const quickClose = quickPopover?.querySelector('[data-quick-settings-close]');
  if (quickToggles.length && quickPopover) {
    let activeQuickTrigger = quickToggles[0];
    const setQuickOpen = (open, trigger = activeQuickTrigger) => {
      if (trigger) activeQuickTrigger = trigger;
      quickPopover.hidden = !open;
      quickToggles.forEach(btn => btn.setAttribute('aria-expanded', String(open)));
      if (open) {
        document.dispatchEvent(new Event('ui:close-user-menu'));
        if (window.innerWidth >= 900 && activeQuickTrigger) {
          const rect = activeQuickTrigger.getBoundingClientRect();
          const bottomOffset = Math.max(16, window.innerHeight - rect.bottom + 8);
          quickPopover.style.top = '';
          quickPopover.style.bottom = `${bottomOffset}px`;
        } else {
          quickPopover.style.bottom = '';
          quickPopover.style.top = '';
        }
        quickClose?.focus();
      }
    };
    quickToggles.forEach(toggle => {
      toggle.addEventListener('click', event => {
        event.stopPropagation();
        setQuickOpen(quickPopover.hidden, toggle);
      });
    });
    document.addEventListener('ui:close-quick-settings', () => setQuickOpen(false));
    window.addEventListener('resize', () => setQuickOpen(false));
    document.addEventListener('focusin', event => {
      if (!quickPopover.hidden && !quickPopover.contains(event.target) && !quickToggles.some(toggle => toggle.contains(event.target))) setQuickOpen(false);
    });
    if (quickClose) {
      quickClose.addEventListener('click', () => {
        setQuickOpen(false);
        activeQuickTrigger?.focus();
      });
    }
    document.addEventListener('click', event => {
      if (
        !quickPopover.hidden &&
        !quickPopover.contains(event.target) &&
        !quickToggles.some(toggle => toggle.contains(event.target))
      ) {
        setQuickOpen(false);
      }
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !quickPopover.hidden) {
        setQuickOpen(false);
        activeQuickTrigger?.focus();
      }
    });
  }

  if (!motion.matches) {
    document.querySelectorAll('.v2-criterion-static-card').forEach((card, index) => {
      card.style.setProperty('--stagger-index', String(Math.min(index, 10)));
      card.classList.add('ux-stagger-item');
    });

    const scoreEl = document.querySelector('.v2-evidence-score-total:not([data-score-state="unresolved"])');
    const scoreMatch = scoreEl?.textContent?.trim().match(/^(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)$/);
    if (scoreEl && scoreMatch && typeof requestAnimationFrame === 'function') {
      const target = Number(scoreMatch[1]);
      const max = scoreMatch[2];
      const decimals = scoreMatch[1].includes('.') ? (scoreMatch[1].split('.')[1] || '').length : 0;
      if (Number.isFinite(target) && target > 0) {
        const duration = 450;
        const start = performance.now();
        const step = now => {
          const progress = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - progress, 3);
          const value = (target * eased).toFixed(decimals);
          scoreEl.textContent = `${value} / ${max}`;
          if (progress < 1) requestAnimationFrame(step);
          else scoreEl.textContent = `${scoreMatch[1]} / ${max}`;
        };
        requestAnimationFrame(step);
      }
    }
  }
})();
