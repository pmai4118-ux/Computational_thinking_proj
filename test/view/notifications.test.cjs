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
