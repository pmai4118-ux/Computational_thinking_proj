"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "../../source/view/static/js/notifications.js"), "utf8");

async function renderAccountState(response) {
  const element = () => ({
    hidden: false,
    textContent: "",
    attributes: {},
    classList: { add() {} },
    setAttribute(name, value) { this.attributes[name] = value; },
  });
  const nodes = Object.fromEntries([
    "data-session-owner-pill", "data-session-owner-avatar", "data-session-owner-title",
    "data-header-login-btn", "data-sidebar-logout", "data-sidebar-account",
    "data-sidebar-account-label", "data-sidebar-account-icon",
  ].map(key => [key, element()]));
  nodes["data-sidebar-logout"].hidden = true;
  vm.runInNewContext(script, {
    document: { querySelector: selector => nodes[selector.slice(1, -1)] || null },
    fetch: async () => {
      if (response instanceof Error) throw response;
      return {ok: true, json: async () => response};
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  return nodes;
}

test("signed-in users get profile navigation and a logout action", async () => {
  const nodes = await renderAccountState({authenticated: true, display_name: "Demo Learner", initial: "D"});
  assert.equal(nodes["data-sidebar-logout"].hidden, false);
  assert.equal(nodes["data-sidebar-account"].attributes.href, "/auth/account");
  assert.equal(nodes["data-sidebar-account-label"].textContent, "Hồ sơ cá nhân");
  assert.equal(nodes["data-header-login-btn"].hidden, true);
  assert.equal(nodes["data-session-owner-title"].textContent, "Demo Learner");
});

test("anonymous users get sign-in navigation without logout", async () => {
  const nodes = await renderAccountState({authenticated: false});
  assert.equal(nodes["data-sidebar-logout"].hidden, true);
  assert.equal(nodes["data-sidebar-account"].attributes.href, "/auth/login");
  assert.equal(nodes["data-sidebar-account-label"].textContent, "Đăng nhập");
  assert.equal(nodes["data-header-login-btn"].hidden, false);
});

test("an unavailable auth lookup does not expose logout", async () => {
  const nodes = await renderAccountState(new Error("Offline"));
  assert.equal(nodes["data-sidebar-logout"].hidden, true);
  assert.equal(nodes["data-header-login-btn"].hidden, false);
});

test("public pages and active unsaved editors do not force-redirect on passive 401 or unauthenticated /auth/me", async () => {
  function runPassiveChecks({ pathname, activeElement = null, editors = {} }) {
    const navigations = [];
    const badge = { hidden: false, textContent: "3" };
    const link = { setAttribute() {} };
    const avatar = { textContent: "M", classList: { add() {}, remove(cls) { this.removed = cls; } } };
    const title = { textContent: "Minh Anh" };
    const pillAttrs = {};
    const pill = {
      tagName: "A",
      setAttribute(k, v) { pillAttrs[k] = v; },
      querySelector(sel) {
        if (sel === "[data-session-owner-avatar]") return avatar;
        if (sel === "[data-session-owner-title]") return title;
        return null;
      },
    };

    vm.runInNewContext(script, {
      window: {
        location: {
          pathname,
          search: "",
          assign(url) { navigations.push(url); },
        },
      },
      document: {
        documentElement: { lang: "vi" },
        activeElement,
        getElementById: (id) => editors[id] || null,
        querySelector: (sel) => {
          if (sel === "[data-session-owner-avatar]") return avatar;
          if (sel === "[data-session-owner-title]") return title;
          return null;
        },
        querySelectorAll: (sel) => {
          if (sel === "[data-notification-link]") return [link];
          if (sel === "[data-notification-count]") return [badge];
          if (sel === "[data-session-owner-pill]") return [pill];
          if (sel === "[data-session-owner-title]") return [title];
          return [];
        },
        addEventListener() {},
      },
      fetch: async (url) => {
        if (url === "/notifications/unread-count") {
          return {
            status: 401,
            ok: false,
            json: async () => ({ login_url: `/auth/login?next=${encodeURIComponent(pathname)}` }),
          };
        }
        return {
          status: 200,
          ok: true,
          json: async () => ({ authenticated: false }),
        };
      },
      encodeURIComponent,
    });
    return new Promise((resolve) =>
      setImmediate(() => resolve({ navigations, badge, avatar, title, pillAttrs }))
    );
  }

  // 1. Public /question-bank never redirects on passive checks
  const publicRes = await runPassiveChecks({ pathname: "/question-bank" });
  assert.deepEqual(publicRes.navigations, []);
  assert.equal(publicRes.badge.hidden, true);
  assert.equal(publicRes.title.textContent, "Đăng nhập");
  assert.equal(publicRes.pillAttrs.href, "/auth/login?next=%2Fquestion-bank");

  // 2. Unsaved JD editor text prevents destructive whole-page redirect
  const editorRes = await runPassiveChecks({
    pathname: "/jd",
    editors: { "jd-raw-text": { value: "Tuyển Backend Python FastAPI..." } },
  });
  assert.deepEqual(editorRes.navigations, []);
  assert.equal(editorRes.badge.hidden, true);
  assert.equal(editorRes.title.textContent, "Đăng nhập");
  assert.equal(editorRes.pillAttrs.href, "/auth/login?next=%2Fjd");
  assert.equal(editorRes.avatar.classList.removed, "is-user-initial");

  // 3. Focused non-readonly textarea prevents destructive whole-page redirect
  const focusedRes = await runPassiveChecks({
    pathname: "/sessions/session.1",
    activeElement: { tagName: "TEXTAREA", readOnly: false, disabled: false },
  });
  assert.deepEqual(focusedRes.navigations, []);

  // 4. Idle protected page with no unsaved editor still redirects cleanly
  const idleRes = await runPassiveChecks({ pathname: "/dashboard" });
  assert.ok(idleRes.navigations.length >= 1);
  assert.ok(idleRes.navigations.every((u) => u === "/auth/login?next=%2Fdashboard"));
});
