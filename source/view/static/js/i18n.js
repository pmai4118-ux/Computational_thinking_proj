/* Public UI labels only. Domain content and input values are never traversed. */
(() => {
  'use strict';
  const root = document.documentElement;
  const bootstrap = document.getElementById('ui-i18n');
  let data = { catalogs: { vi: {}, en: {} }, phrases: {} };
  try { if (bootstrap) data = JSON.parse(bootstrap.textContent); } catch { /* Server validates catalogs. */ }
  const own = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
  const valid = value => value === 'vi' || value === 'en';
  const guards = [];
  let changing = false;
  const getLocale = () => valid(root.lang) ? root.lang : 'vi';
  function t(key, params = {}, locale = getLocale()) {
    const table = data.catalogs[locale] || data.catalogs.vi;
    const value = (own(table, key) ? table[key] : data.catalogs.vi[key]) ?? key;
    return value.replace(/\{([a-zA-Z_]\w*)\}/g, (match, name) => own(params, name) ? String(params[name]) : match);
  }
  const content = (text, locale = getLocale()) => typeof text === 'string' && own(data.content?.[locale] || {}, text) ? data.content[locale][text] : text;
  const tr = text => own(data.phrases, text) ? t(data.phrases[text]) : content(text);
  const contentFields = new Set(['title', 'phase', 'instructions', 'cost_note', 'completion_note', 'note', 'notes', 'verification_note', 'rights_note', 'date_policy', 'scope_note', 'review_note', 'compatibility_note', 'description', 'label', 'prompt', 'constraints', 'message']);
  function localizeContent(value, field = '') {
    if (Array.isArray(value)) return value.map(item => localizeContent(item, field));
    if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, localizeContent(item, key)]));
    return typeof value === 'string' && contentFields.has(field) ? content(value) : value;
  }
  function status(message, failed = false) {
    const node = document.getElementById('locale-status');
    if (!node) return;
    node.textContent = message;
    node.hidden = !message;
    node.setAttribute('role', failed ? 'alert' : 'status');
  }
  function paramsFor(node) {
    try { return JSON.parse(node.getAttribute('data-i18n-params') || '{}'); } catch { return {}; }
  }
  function renderUi() {
    for (const node of document.querySelectorAll('[data-i18n]')) node.textContent = t(node.getAttribute('data-i18n'), paramsFor(node)) + (node.getAttribute('data-i18n-suffix') || '');
    for (const node of document.querySelectorAll('[data-i18n-phrase]')) node.textContent = tr(node.getAttribute('data-i18n-phrase'));
    for (const node of document.querySelectorAll('[data-i18n-error-phrase]')) {
      const source = node.getAttribute('data-i18n-error-phrase');
      node.textContent = own(data.phrases, source) || getLocale() === 'vi' ? tr(source) : t('errors.invalid_input');
    }
    for (const attr of ['placeholder', 'title', 'aria-label', 'data-password-label', 'content']) {
      for (const node of document.querySelectorAll(`[data-i18n-${attr}], [data-i18n-${attr}-phrase]`)) {
        const key = node.getAttribute(`data-i18n-${attr}`);
        node.setAttribute(attr, key ? t(key) : tr(node.getAttribute(`data-i18n-${attr}-phrase`)));
      }
    }
    for (const node of document.querySelectorAll('[data-lang-mode]')) {
      const selected = node.dataset.langMode === getLocale();
      node.setAttribute('aria-pressed', String(selected));
      node.classList.toggle('is-active', selected);
    }
  }
  function persist(locale) {
    try {
      document.cookie = `interviewus.lang=${locale}; Path=/; Max-Age=31536000; SameSite=Lax${location.protocol === 'https:' ? '; Secure' : ''}`;
    } catch { /* URL still selects the locale for this request. */ }
  }
  async function requestLocaleChange(nextLocale) {
    if (!valid(nextLocale) || changing || nextLocale === getLocale()) return false;
    const previous = getLocale();
    const prepared = [];
    changing = true;
    for (const button of document.querySelectorAll('[data-lang-mode]')) button.disabled = true;
    try {
      if (document.querySelector('form[aria-busy="true"], form[data-locale-submitting="true"]')) throw new Error(t('language.busy'));
      status(t('language.switching'));
      for (const guard of guards) {
        const result = await guard(nextLocale);
        if (result === false) throw new Error(t('language.busy'));
        if (result) prepared.push(result);
      }
      const target = new URL(location.href);
      target.searchParams.set('lang', nextLocale);
      const forceReload = Boolean(document.querySelector('[data-workspace]') || document.querySelector('[data-locale-reload]'));
      const inPlace = !forceReload && Boolean(document.querySelector('form:not([action="/auth/logout"]), [data-locale-in-place]'));
      if (inPlace) {
        root.lang = nextLocale;
        try {
          renderUi();
          history.replaceState(history.state, '', target.pathname + target.search + target.hash);
        } catch (error) {
          root.lang = previous;
          renderUi();
          throw error;
        }
        persist(nextLocale);
        document.dispatchEvent(new CustomEvent('ui:locale-changed', { detail: { locale: nextLocale } }));
        status('');
      } else {
        for (const hook of prepared) hook.commit?.();
        window.location.assign(target.toString());
      }
      return true;
    } catch (error) {
      for (const hook of prepared.reverse()) hook.cancel?.();
      status(error?.message || t('language.failed'), true);
      return false;
    } finally {
      changing = false;
      for (const button of document.querySelectorAll('[data-lang-mode]')) button.disabled = false;
    }
  }
  window.__I18N__ = {
    t, tr, content, localizeContent, getLocale, isEn: () => getLocale() === 'en', requestLocaleChange,
    registerGuard: guard => guards.push(guard), status,
  };
  document.addEventListener('DOMContentLoaded', () => {
    const title = document.querySelector('title');
    if (title && !title.hasAttribute('data-i18n')) {
      const text = title.textContent.trim();
      const suffix = text.endsWith(' — interviewUS') ? ' — interviewUS' : '';
      const key = Object.keys(data.catalogs[getLocale()]).find(key => data.catalogs[getLocale()][key] === text)
        || Object.keys(data.catalogs[getLocale()]).find(key => suffix && data.catalogs[getLocale()][key] === text.slice(0, -suffix.length));
      if (key) {
        title.setAttribute('data-i18n', key);
        if (data.catalogs[getLocale()][key] !== text) title.setAttribute('data-i18n-suffix', suffix);
      }
    }
    for (const button of document.querySelectorAll('[data-lang-mode]')) button.addEventListener('click', () => requestLocaleChange(button.dataset.langMode));
    document.addEventListener('submit', event => {
      queueMicrotask(() => { if (!event.defaultPrevented) event.target.dataset.localeSubmitting = 'true'; });
    });
    window.addEventListener('pageshow', () => {
      for (const form of document.querySelectorAll('form[data-locale-submitting]')) delete form.dataset.localeSubmitting;
    });
  }, { once: true });
})();
