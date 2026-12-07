'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const base = path.join(__dirname, '../../source/view');
const catalogs = Object.fromEntries(['vi', 'en'].map(locale => [locale, JSON.parse(fs.readFileSync(path.join(base, `locales/${locale}.json`), 'utf8'))]));
const source = fs.readFileSync(path.join(base, 'static/js/i18n.js'), 'utf8');

function node(attrs = {}, textContent = '') {
  return {
    attrs: { ...attrs }, dataset: {}, textContent, value: 'Private form input 🧪', disabled: false,
    getAttribute(name) { return this.attrs[name] ?? null; },
    setAttribute(name, value) { this.attrs[name] = String(value); },
    hasAttribute(name) { return Object.hasOwn(this.attrs, name); },
    classList: { toggle() {} }, addEventListener() {},
  };
}
function browser({ form = false, workspace = false, forceReload = false, cookieBlocked = false, pending = false } = {}) {
  const label = node({ 'data-i18n': 'language.interface' }, 'Ngôn ngữ giao diện');
  const password = node({ 'data-i18n-placeholder': 'header.login' });
  const userContent = node({}, 'Ngôn ngữ giao diện');
  const status = node();
  const buttons = ['vi', 'en'].map(locale => Object.assign(node(), { dataset: { langMode: locale } }));
  const root = { lang: 'vi' };
  const events = [];
  const location = { href: 'https://example.test/question-bank?q=hello&question_language=en&language=java#anchor', protocol: 'https:' };
  let navigation = null, cookie = '';
  const document = {
    documentElement: root,
    getElementById(id) {
      if (id === 'locale-status') return status;
      if (id === 'ui-i18n') return { textContent: JSON.stringify({ catalogs, phrases: {} }) };
      return null;
    },
    querySelector(selector) {
      if (selector === '[data-workspace]') return workspace ? {} : null;
      if (selector === '[data-locale-reload]') return forceReload ? {} : null;
      if (selector.startsWith('form[aria-busy')) return pending ? {} : null;
      if (selector.startsWith('form:not(')) return form ? {} : null;
      return null;
    },
    querySelectorAll(selector) {
      if (selector === '[data-lang-mode]') return buttons;
      if (selector === '[data-i18n]') return [label];
      if (selector.startsWith('[data-i18n-placeholder]')) return [password];
      return [];
    },
    addEventListener() {},
    dispatchEvent(event) { events.push(event); },
    set cookie(value) { if (cookieBlocked) throw new Error('blocked'); cookie = value; },
  };
  const history = { state: { preserved: true }, replaceState(state, _, url) { location.href = new URL(url, location.href).href; assert.equal(state, this.state); } };
  const window = { location: { assign(url) { navigation = url; } }, addEventListener() {} };
  vm.runInNewContext(source, { document, window, location, history, URL, CustomEvent: class { constructor(name, options) { this.type = name; this.detail = options.detail; } }, queueMicrotask });
  return { api: window.__I18N__, label, password, userContent, status, root, buttons, events, location, get cookie() { return cookie; }, get navigation() { return navigation; } };
}

test('in-place VI/EN updates only explicit UI nodes and preserves inputs and unrelated URL fields', async () => {
  const page = browser({ form: true });
  const original = page.password.value;
  assert.equal(await page.api.requestLocaleChange('en'), true);
  assert.equal(page.root.lang, 'en');
  assert.equal(page.label.textContent, 'Interface language');
  assert.equal(page.password.getAttribute('placeholder'), 'Sign in');
  assert.equal(page.password.value, original);
  assert.equal(page.userContent.textContent, 'Ngôn ngữ giao diện');
  const url = new URL(page.location.href);
  assert.equal(url.searchParams.get('question_language'), 'en');
  assert.equal(url.searchParams.get('language'), 'java');
  assert.equal(url.searchParams.get('q'), 'hello');
  assert.equal(url.hash, '#anchor');
  assert.match(page.cookie, /Secure/);
  assert.equal(page.navigation, null);
  assert.equal(page.buttons[1].getAttribute('aria-pressed'), 'true');
  assert.equal(page.events.length, 1);
  assert.equal(await page.api.requestLocaleChange('vi'), true);
  assert.equal(page.label.textContent, 'Ngôn ngữ giao diện');
  assert.equal(page.password.value, original);
});

test('same or unsupported locale is a no-op', async () => {
  const page = browser();
  assert.equal(await page.api.requestLocaleChange('vi'), false);
  assert.equal(await page.api.requestLocaleChange('fr'), false);
  assert.equal(page.navigation, null);
  assert.equal(page.cookie, '');
});

test('read pages navigate with independent query parameters and server saves preference', async () => {
  const page = browser();
  await page.api.requestLocaleChange('en');
  const url = new URL(page.navigation);
  assert.equal(url.searchParams.get('lang'), 'en');
  assert.equal(url.searchParams.get('question_language'), 'en');
  assert.equal(url.hash, '#anchor');
  assert.equal(page.cookie, '');
});

test('pages marked with data-locale-reload navigate with lang param even when non-editor forms exist', async () => {
  const page = browser({ form: true, forceReload: true });
  assert.equal(await page.api.requestLocaleChange('en'), true);
  assert.equal(page.root.lang, 'vi');
  const url = new URL(page.navigation);
  assert.equal(url.searchParams.get('lang'), 'en');
  assert.equal(url.searchParams.get('q'), 'hello');
  assert.equal(url.hash, '#anchor');
  assert.equal(page.events.length, 0);
});

test('guard completes before navigation; repeated clicks cannot bypass pending save', async () => {
  const page = browser({ workspace: true });
  let finish, committed = false;
  page.api.registerGuard(() => new Promise(resolve => { finish = () => resolve({ commit() { committed = true; } }); }));
  const pending = page.api.requestLocaleChange('en');
  assert.equal(page.navigation, null);
  assert.equal(await page.api.requestLocaleChange('en'), false);
  finish();
  assert.equal(await pending, true);
  assert.equal(committed, true);
  assert.ok(page.navigation);
});

test('failed save leaves locale, cookie, URL, input and navigation unchanged', async () => {
  const page = browser({ workspace: true });
  page.api.registerGuard(async () => { throw new Error('Draft save failed'); });
  assert.equal(await page.api.requestLocaleChange('en'), false);
  assert.equal(page.root.lang, 'vi');
  assert.equal(page.cookie, '');
  assert.equal(page.navigation, null);
  assert.equal(page.status.getAttribute('role'), 'alert');
  assert.ok(page.buttons.every(button => !button.disabled));
});

test('pending native submit blocks switching and cookie denial does not lose form input', async () => {
  const pending = browser({ form: true, pending: true });
  assert.equal(await pending.api.requestLocaleChange('en'), false);
  assert.equal(pending.root.lang, 'vi');
  const blocked = browser({ form: true, cookieBlocked: true });
  assert.equal(await blocked.api.requestLocaleChange('en'), true);
  assert.equal(blocked.root.lang, 'en');
  assert.equal(blocked.password.value, 'Private form input 🧪');
});

test('interpolation remains plain text and unknown keys fall back predictably', () => {
  const page = browser();
  assert.equal(page.api.t('auth.show_password', { field: '<script>alert(1)</script>' }), 'Hiện <script>alert(1)</script>');
  assert.equal(page.api.t('missing.key'), 'missing.key');
});

test('API errors localize machine codes without claiming a failed request was saved', async () => {
  const page = browser({ form: true });
  await page.api.requestLocaleChange('en');
  const window = { __I18N__: page.api };
  const apiSource = fs.readFileSync(path.join(base, 'static/js/api_client.js'), 'utf8');
  const payload = { error_code: 'PROVIDER_TIMEOUT', message: 'provider internal details', retryable: true };
  vm.runInNewContext(apiSource, {
    window, URL, fetch: async () => ({ ok: false, status: 504, json: async () => payload }),
  });
  await assert.rejects(window.InterviewApi.createSession({}), error => {
    assert.equal(error.code, 'PROVIDER_TIMEOUT');
    assert.match(error.message, /timed out/);
    assert.ok(!error.message.includes('internal details'));
    assert.ok(!error.recoveryAction.includes('saved'));
    assert.equal(error.retryable, true);
    return true;
  });
});
