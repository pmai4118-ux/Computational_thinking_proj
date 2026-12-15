"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const replayScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/replay.js"),
  "utf8"
);

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.id = "";
    this.className = "";
    this.textContent = "";
    this.value = "";
    this.title = "";
    this.hidden = false;
    this.disabled = false;
    this.open = false;
    this.scrollLeft = 0;
    this.scrollTop = 0;
    this.clientWidth = 0;
    this.clientHeight = 0;
    this.scrollWidth = 0;
    this.scrollHeight = 0;
    this.style = {
      setProperty(k, v) {
        this[k] = v;
      },
    };
    this.dataset = {};
    this.attributes = new Map();
    this.children = [];
    this.listeners = new Map();
    this.focused = false;
  }
  append(...items) {
    for (const item of items) this.children.push(item);
  }
  replaceChildren(...items) {
    this.children = [...items];
  }
  setAttribute(name, value) {
    this.attributes.set(name, String(value));
  }
  getAttribute(name) {
    return this.attributes.has(name) ? this.attributes.get(name) : null;
  }
  addEventListener(name, cb) {
    const arr = this.listeners.get(name) || [];
    arr.push(cb);
    this.listeners.set(name, arr);
  }
  async trigger(name, event = { preventDefault() {}, target: this }) {
    for (const cb of this.listeners.get(name) || []) {
      await cb(event);
    }
  }
  focus() {
    this.focused = true;
    if (this._doc) this._doc.activeElement = this;
  }
  remove() {}
}

function collectText(node) {
  if (!node) return "";
  if (typeof node === "string") return node;
  let out = node.textContent || "";
  for (const child of node.children || []) out += collectText(child);
  return out;
}

function findByTag(node, tag, out = []) {
  if (!node || typeof node === "string") return out;
  if (node.tagName === tag.toUpperCase()) out.push(node);
  for (const child of node.children || []) findByTag(child, tag, out);
  return out;
}

function mountReplayStudio({
  initialRun,
  api,
  viewportSize = { w: 1000, h: 460 },
  treeSize = { w: 540, h: 240 },
  splitView = false,
}) {
  const elements = new Map();
  const docListeners = new Map();
  const scheduledTimers = [];
  const doc = {
    documentElement: { lang: "vi" },
    activeElement: null,
    body: { style: {}, append() {} },
    querySelector(selector) {
      if (!elements.has(selector)) {
        const node = new FakeNode(selector === "#replay-sim-details" ? "details" : "div");
        node._doc = doc;
        if (selector === "[data-replay-studio]") node.dataset = { runId: initialRun.run_id };
        if (selector === "#replay-initial-data") node.textContent = JSON.stringify(initialRun);
        if (selector === "#replay-answer-dialog") node.hidden = true;
        if (selector === "#replay-full-prompt-panel") node.hidden = true;
        if (selector === "#replay-detail-layer") node.hidden = true;
        if (selector === "#replay-custom-panel") node.hidden = true;
        if (selector === "#replay-gen-status") node.hidden = true;
        if (selector === "#replay-gen-error") node.hidden = true;
        if (selector === "#replay-tree-viewport") {
          node.clientWidth = viewportSize.w;
          node.clientHeight = viewportSize.h;
        }
        if (selector === "#replay-tree-nav") {
          node.scrollWidth = treeSize.w;
          node.scrollHeight = treeSize.h;
        }
        elements.set(selector, node);
      }
      return elements.get(selector);
    },
    createElement(tag) {
      const node = new FakeNode(tag);
      node._doc = doc;
      return node;
    },
    createTextNode(text) {
      return { textContent: String(text) };
    },
    addEventListener(name, cb) {
      const arr = docListeners.get(name) || [];
      arr.push(cb);
      docListeners.set(name, arr);
    },
    async triggerKeydown(event) {
      for (const cb of docListeners.get("keydown") || []) {
        await cb({ preventDefault() {}, ...event });
      }
    },
    async triggerEvent(name, event = {}) {
      for (const cb of docListeners.get(name) || []) {
        await cb(event);
      }
    },
  };

  let timerId = 0;
  const fakeSetTimeout = (cb, ms) => {
    const id = ++timerId;
    scheduledTimers.push({ id, cb, ms, cleared: false });
    return id;
  };
  const fakeClearTimeout = (id) => {
    const entry = scheduledTimers.find((t) => t.id === id);
    if (entry) entry.cleared = true;
  };

  vm.runInNewContext(replayScript, {
    window: {
      InterviewApi: api,
      matchMedia: (query = "") => ({
        matches:
          String(query).includes("reduced-motion") ||
          (splitView && String(query).includes("min-width")),
      }),
    },
    document: doc,
    JSON,
    Number,
    String,
    Boolean,
    Array,
    Set,
    Map,
    Math,
    Error,
    Promise,
    setTimeout: fakeSetTimeout,
    clearTimeout: fakeClearTimeout,
  });

  async function runPendingTimers() {
    const pending = scheduledTimers.filter((t) => !t.cleared);
    scheduledTimers.length = 0;
    for (const t of pending) {
      await t.cb();
    }
  }

  return { querySelector: (sel) => doc.querySelector(sel), doc, runPendingTimers };
}

function makeTransferRun() {
  return {
    run_id: "replayrun.wallet",
    root_node_id: "root",
    active_node_id: "n_ordered",
    active_path_ids: ["root", "n_ordered"],
    visited_node_ids: ["root", "n_ordered"],
    linked_answer_text:
      "Em khóa theo thứ tự ID để tránh deadlock.\n\n```sql\nBEGIN;\nSELECT * FROM wallets WHERE wallet_id IN (11111, 22222) ORDER BY wallet_id FOR UPDATE;\nCOMMIT;\n```",
    custom_branches_used: 0,
    custom_branch_limit: 2,
    question_assumptions: ["Ví 11111 = 200, Ví 22222 = 200 (tổng = 400)."],
    nodes: [
      {
        id: "root",
        parent_id: null,
        branch_label: "Điểm xuất phát",
        depth: 0,
        origin: "answer_start",
        answer_alignment: "matched_from_answer",
        answer_quote: "khóa theo thứ tự ID",
        answer_quote_start: 3,
        answer_quote_end: 22,
        title: "Điểm xuất phát từ bài làm",
        situation: "Hai giao dịch chuyển chéo A→B và B→A chạy song song trên hai kết nối DB.",
        consequence_summary: "Thứ tự xin khóa quyết định có phát sinh deadlock hay không.",
        system_impact: "Tác động gốc.",
        tradeoff_note: "Đánh đổi gốc.",
        assumptions_used: ["Ví 11111 = 200, Ví 22222 = 200."],
        state_delta: "Ban đầu: tổng số dư = 400",
        trace_steps: [{ actor: "Hệ thống", event: "Bắt đầu T1 và T2", state_after: "tổng = 400" }],
        is_terminal: false,
        invariants: [],
        options: [
          { option_id: "o_ord", label: "Khóa theo thứ tự ID", action_summary: "Sắp xếp ID tăng dần", target_node_id: "n_ordered" },
          { option_id: "o_dead", label: "Giữ thứ tự cũ + retry", action_summary: "Không đổi thứ tự", target_node_id: "n_deadlock" },
        ],
      },
      {
        id: "n_ordered",
        parent_id: "root",
        branch_label: "Khóa theo thứ tự ID",
        depth: 1,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Khóa theo thứ tự ID",
        situation: "Cả hai giao dịch xin khóa cùng ví 11111 trước rồi mới tới 22222. Không còn vòng chờ khóa.",
        consequence_summary: "Vòng chờ khóa bị triệt tiêu hoàn toàn. Cần quyết định kiểm tra số dư.",
        system_impact: "Tuần tự hóa trên cùng cặp ví.",
        tradeoff_note: "Đảm bảo không deadlock.",
        assumptions_used: ["Ví 11111 = 200, Ví 22222 = 200."],
        state_delta: "T1 khóa (11111 → 22222), T2 chờ ở 11111",
        trace_steps: [{ actor: "T1", event: "SELECT ... ORDER BY wallet_id FOR UPDATE", state_after: "Lock(11111)=T1", time_label: "t = 0ms" }],
        is_terminal: false,
        invariants: [],
        options: [
          { option_id: "o_safe", label: "Giao dịch ngắn", action_summary: "Kiểm tra số dư trong khóa", target_node_id: "n_safe_leaf" },
          { option_id: "o_slow", label: "Giữ khóa lâu", action_summary: "Chèn tác vụ chậm", target_node_id: "n_slow_leaf" },
        ],
      },
      {
        id: "n_deadlock",
        parent_id: "root",
        branch_label: "Giữ thứ tự cũ + retry",
        depth: 1,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Giữ thứ tự cũ + retry",
        situation: "T1 giữ 11111 chờ 22222 trong khi T2 giữ 22222 chờ 11111. PostgreSQL phải hủy một bên.",
        consequence_summary: "Tổng số dư vẫn giữ nguyên nhưng phát sinh deadlock.",
        system_impact: "Tăng độ trễ đuôi.",
        tradeoff_note: "Retry chỉ là lớp dự phòng.",
        assumptions_used: ["Ví 11111 = 200, Ví 22222 = 200."],
        state_delta: "Deadlock 40P01",
        trace_steps: [{ actor: "T1 & T2", event: "Chờ chéo deadlock", state_after: "CIRCULAR WAIT", time_label: "t = 5ms (song song)" }],
        is_terminal: true,
        invariants: [
          { category: "safety", name: "Không phát sinh deadlock", status: "broken", detail: "Vẫn xảy ra vòng chờ chéo." },
          { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Rollback giữ tổng = 400." },
          { category: "operational", name: "Độ trễ đuôi", status: "warning", detail: "Chờ deadlock_timeout làm tăng tail latency." },
        ],
        comparison_note: "Retry không loại bỏ nguyên nhân vòng chờ khóa.",
        options: [],
      },
      {
        id: "n_safe_leaf",
        parent_id: "n_ordered",
        branch_label: "Giao dịch ngắn",
        depth: 2,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Giao dịch ngắn",
        situation: "T1 hoàn tất nhanh và nhả khóa; T2 tiếp tục đọc số dư mới nhất.",
        consequence_summary: "Cả hai giao dịch thành công sạch sẽ.",
        system_impact: "Ổn định.",
        tradeoff_note: "Giữ transaction ngắn.",
        assumptions_used: ["Ví 11111 = 200, Ví 22222 = 200."],
        state_delta: "Tổng = 400, Deadlocks = 0",
        trace_steps: [{ actor: "T1", event: "COMMIT & nhả khóa", state_after: "tổng = 400", time_label: "t = 5ms" }],
        is_terminal: true,
        invariants: [
          { category: "safety", name: "Không phát sinh deadlock.", status: "preserved", detail: "Không có vòng chờ." },
          { category: "safety", name: "Tổng số dư vẫn giữ nguyên.", status: "preserved", detail: "Tổng luôn = 400." },
          { category: "operational", name: "Vận hành ổn định", status: "preserved", detail: "Cửa sổ khóa hẹp, không nghẽn kết nối." },
        ],
        comparison_note: "An toàn cả dữ liệu và vận hành.",
        options: [],
      },
      {
        id: "n_slow_leaf",
        parent_id: "n_ordered",
        branch_label: "Giữ khóa lâu",
        depth: 2,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Giữ khóa lâu",
        situation: "Giao dịch chờ tác vụ chậm trước khi nhả khóa.",
        consequence_summary: "Dữ liệu đúng nhưng giữ kết nối lâu.",
        system_impact: "Nghẽn connection pool.",
        tradeoff_note: "Đưa tác vụ chậm ra ngoài transaction.",
        assumptions_used: ["Ví 11111 = 200, Ví 22222 = 200."],
        state_delta: "lock held 2000ms",
        trace_steps: [{ actor: "T2", event: "Chờ khóa dòng 11111", state_after: "lock = chờ", time_label: "t = 4ms (song song)" }],
        is_terminal: true,
        invariants: [
          { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Tổng số dư vẫn là 400." },
          { category: "operational", name: "Nguy cơ nghẽn kết nối", status: "warning", detail: "Giữ khóa lâu, có nguy cơ nghẽn kết nối." },
        ],
        comparison_note: "Tránh giữ khóa qua I/O ngoài.",
        options: [],
      },
    ],
  };
}

test("entry starts in overview showing node names and Đã xem (no eval badges), expands into 2-level detail, navigates children/parent/overview, and restores focus & scroll", async () => {
  const baseRun = makeTransferRun();
  let selectCalls = [];
  let chooseCalls = [];

  const studio = mountReplayStudio({
    initialRun: baseRun,
    api: {
      selectReplayNode: async (runId, nodeId) => {
        selectCalls.push({ runId, nodeId });
        return {
          ...baseRun,
          active_node_id: nodeId,
          visited_node_ids: Array.from(new Set([...baseRun.visited_node_ids, nodeId])),
        };
      },
      chooseReplayOption: async (runId, nodeId, optionId) => {
        chooseCalls.push({ runId, nodeId, optionId });
        const parent = baseRun.nodes.find((n) => n.id === nodeId);
        const opt = parent.options.find((o) => o.option_id === optionId);
        return {
          ...baseRun,
          active_node_id: opt.target_node_id,
          visited_node_ids: Array.from(new Set([...baseRun.visited_node_ids, opt.target_node_id])),
        };
      },
    },
  });

  // 1. Entry opens in overview mode even when reopening a run whose saved active_node_id != root.
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "overview");
  assert.equal(studio.querySelector("#replay-overview-layer").hidden, false);
  assert.equal(studio.querySelector("#replay-detail-layer").hidden, true);

  // Overview nodes show names + "Đã xem" text, and NEVER show Safety/Operational badges.
  const overviewText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(overviewText, /Khóa theo thứ tự ID/);
  assert.match(overviewText, /Đã xem/);
  assert.doesNotMatch(overviewText, /Vận hành:/);
  assert.doesNotMatch(overviewText, /Dữ liệu:/);

  // Overview auto-fits tree to viewport cleanly and supports manual zoom preservation across detail -> overview.
  assert.match(studio.querySelector("#replay-zoom-level").textContent, /118%/);
  await studio.querySelector("#replay-zoom-out").trigger("click");
  assert.equal(studio.querySelector("#replay-zoom-level").textContent, "103%");

  // 2. Click intermediate node "Khóa theo thứ tự ID" -> opens detail view with direct children & "+ Đề xuất nhánh" (composer closed).
  const orderedBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  assert.ok(orderedBtn);
  await orderedBtn.trigger("click");

  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "detail");
  assert.equal(studio.querySelector("#replay-overview-layer").hidden, true);
  assert.equal(studio.querySelector("#replay-detail-layer").hidden, false);
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Khóa theo thứ tự ID");
  assert.equal(studio.querySelector("#replay-node-title").focused, true);
  assert.equal(studio.querySelector("#replay-terminal-actions").hidden, false);
  assert.equal(studio.querySelector("#replay-terminal-parent-btn").hidden, false);
  assert.equal(studio.querySelector("#replay-terminal-overview-btn").hidden, true);
  assert.equal(studio.querySelector("#replay-sim-details").open, false);
  assert.equal(studio.querySelector("#replay-custom-panel").hidden, true);

  // Direct children + "+ Đề xuất nhánh" appear right below summary.
  const childButtons = findByTag(studio.querySelector("#replay-children-list"), "button");
  const childTexts = childButtons.map((b) => collectText(b));
  assert.ok(childTexts.some((t) => t.includes("Giao dịch ngắn")));
  assert.ok(childTexts.some((t) => t.includes("Giữ khóa lâu")));
  assert.ok(childTexts.some((t) => t.includes("+ Đề xuất nhánh")));

  // 3. Click direct child "Giữ khóa lâu" -> opens terminal detail view with Dữ liệu / Vận hành lines & 2 badges.
  const slowChildBtn = childButtons.find((b) => b.dataset.nodeId === "n_slow_leaf");
  assert.ok(slowChildBtn);
  await slowChildBtn.trigger("click");
  assert.equal(chooseCalls.length, 1);
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Giữ khóa lâu");
  assert.equal(studio.querySelector("#replay-terminal-verdict").hidden, false);
  assert.equal(studio.querySelector("#replay-verdict-safety").textContent, "Tổng số dư vẫn là 400.");
  assert.equal(studio.querySelector("#replay-verdict-operational").textContent, "Giữ khóa lâu, có nguy cơ nghẽn kết nối.");
  const badgesText = collectText(studio.querySelector("#replay-verdict-badges"));
  assert.match(badgesText, /Dữ liệu: Bảo toàn/);
  assert.match(badgesText, /Vận hành: Có rủi ro/);

  // Level 2 simulation details remain collapsed by default and contain trace/criteria when inspected.
  assert.equal(studio.querySelector("#replay-sim-details").open, false);
  const detailsText = collectText(studio.querySelector("#replay-sim-details-body"));
  assert.match(detailsText, /Chờ khóa/);
  assert.match(detailsText, /Nguy cơ nghẽn kết nối/);

  // 4. "Về nhánh trước" navigates cleanly back to parent node from a terminal node.
  await studio.querySelector("#replay-terminal-parent-btn").trigger("click");
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Khóa theo thứ tự ID");

  // 5. "Toàn cây" restores overview, preserves manual zoom level, and returns focus to closed node card.
  await studio.querySelector("#replay-overview-btn").trigger("click");
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "overview");
  assert.equal(studio.querySelector("#replay-zoom-level").textContent, "103%");
  const refocusedTreeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  assert.equal(refocusedTreeBtn.focused, true);

  // Clicking "Vừa khung" re-fits smoothly back to auto-fit scale.
  await studio.querySelector("#replay-zoom-fit").trigger("click");
  assert.equal(studio.querySelector("#replay-zoom-level").textContent, "118%");
});

test("single violated safety invariant names that exact condition, and missing operational data shows Chưa có kết luận", async () => {
  const baseRun = makeTransferRun();
  // Remove operational invariants from n_slow_leaf to simulate missing/legacy operational data.
  const legacyRun = {
    ...baseRun,
    nodes: baseRun.nodes.map((n) =>
      n.id === "n_slow_leaf"
        ? { ...n, invariants: n.invariants.filter((i) => i.category !== "operational") }
        : n
    ),
  };

  const studio = mountReplayStudio({
    initialRun: legacyRun,
    api: {
      selectReplayNode: async (_runId, nodeId) => ({ ...legacyRun, active_node_id: nodeId }),
    },
  });

  // Open single-violation node n_deadlock
  const deadlockBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_deadlock"
  );
  await deadlockBtn.trigger("click");
  const safetyLine = studio.querySelector("#replay-verdict-safety").textContent;
  assert.match(safetyLine, /Không phát sinh deadlock/);
  assert.match(safetyLine, /Tổng số dư vẫn giữ nguyên/);
  assert.doesNotMatch(safetyLine, /\.,|\.\./);

  // Open multi-preserved node whose names end in periods -> no ".," or ".." punctuation artifacts
  await studio.querySelector("#replay-overview-btn").trigger("click");
  const safeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_safe_leaf"
  );
  await safeBtn.trigger("click");
  const safeLine = studio.querySelector("#replay-verdict-safety").textContent;
  assert.doesNotMatch(safeLine, /\.,|\.\./);

  // Return to overview and open legacy node missing operational criteria
  await studio.querySelector("#replay-overview-btn").trigger("click");
  const slowBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_slow_leaf"
  );
  await slowBtn.trigger("click");
  assert.equal(studio.querySelector("#replay-verdict-operational").textContent, "Chưa có kết luận");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-verdict-badges")), /Ổn định/);
});

test("slow node fetch displays Đang mở nhánh… inside expanded node, and failed fetch offers Thử lại + recovery", async () => {
  const baseRun = makeTransferRun();
  let resolveFetch;
  let shouldFail = true;

  const studio = mountReplayStudio({
    initialRun: baseRun,
    api: {
      selectReplayNode: (_runId, nodeId) =>
        new Promise((resolve, reject) => {
          resolveFetch = () => {
            if (shouldFail) {
              reject(new Error("Mất kết nối tạm thời."));
            } else {
              resolve({ ...baseRun, active_node_id: nodeId });
            }
          };
        }),
    },
  });

  const deadlockBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_deadlock"
  );
  const openPromise = deadlockBtn.trigger("click");

  // Flush microtasks after morphPromise (instant in reduced motion) to inspect loading state
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(studio.querySelector("#replay-detail-layer").hidden, false);
  assert.equal(studio.querySelector("#replay-detail-loading").hidden, false);
  assert.equal(studio.querySelector("#replay-detail-content").hidden, true);

  // Reject fetch -> error panel with Thử lại appears
  resolveFetch();
  await openPromise;
  assert.equal(studio.querySelector("#replay-detail-loading").hidden, true);
  assert.equal(studio.querySelector("#replay-detail-error").hidden, false);
  assert.match(studio.querySelector("#replay-detail-error-msg").textContent, /Mất kết nối tạm thời/);

  // Retry succeeds -> content reveals
  shouldFail = false;
  const retryPromise = studio.querySelector("#replay-detail-retry-btn").trigger("click");
  await new Promise((r) => setTimeout(r, 0));
  resolveFetch();
  await retryPromise;
  assert.equal(studio.querySelector("#replay-detail-error").hidden, true);
  assert.equal(studio.querySelector("#replay-detail-content").hidden, false);
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Giữ thứ tự cũ + retry");
});

test("custom branch opens on demand, shows pending status, preserves input & quota on failure with Thử lại, attaches under parent on success, and reports exhausted quota", async () => {
  let currentRun = { ...makeTransferRun(), custom_branches_used: 1, custom_branch_limit: 2 };
  let shouldFail = true;
  let pendingResolve = null;

  const studio = mountReplayStudio({
    initialRun: currentRun,
    api: {
      selectReplayNode: async (_runId, nodeId) => {
        currentRun = {
          ...currentRun,
          active_node_id: nodeId,
        };
        return currentRun;
      },
      addCustomReplayBranch: (_runId, parentId, text) =>
        new Promise((resolve, reject) => {
          pendingResolve = () => {
            if (shouldFail) {
              reject(new Error("Quá thời gian mô phỏng."));
            } else {
              const customNode = {
                id: "custom_1",
                parent_id: parentId,
                branch_label: `Tự thử: ${text}`,
                depth: 2,
                origin: "custom_user_branch",
                answer_alignment: "what_if_branch",
                title: "Nhánh tự đề xuất",
                situation: "Áp dụng SET LOCAL lock_timeout 500ms trong giao dịch.",
                consequence_summary: "Fail-fast khi nghẽn.",
                system_impact: "Giảm treo pool.",
                tradeoff_note: "Cần retry khi timeout.",
                assumptions_used: ["PostgreSQL"],
                state_delta: "lock_timeout = 500ms",
                trace_steps: [{ actor: "T2", event: "Timeout nhanh", state_after: "fail-fast", time_label: "t = 500ms" }],
                is_terminal: true,
                invariants: [
                  { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Tổng = 400." },
                  { category: "operational", name: "Chống treo kết nối", status: "preserved", detail: "Fail-fast an toàn." },
                ],
                comparison_note: "An toàn vận hành hơn.",
                options: [],
                user_proposal: text,
              };
              const updatedNodes = currentRun.nodes.map((n) =>
                n.id === parentId
                  ? {
                      ...n,
                      options: [
                        ...n.options,
                        { option_id: "opt_c1", label: customNode.branch_label, action_summary: text, target_node_id: "custom_1" },
                      ],
                    }
                  : n
              );
              currentRun = {
                ...currentRun,
                active_node_id: "custom_1",
                visited_node_ids: [...currentRun.visited_node_ids, "custom_1"],
                custom_branches_used: 2,
                custom_branch_limit: 2,
                nodes: [...updatedNodes, customNode],
              };
              resolve(currentRun);
            }
          };
        }),
    },
  });

  // Open intermediate node n_ordered
  const orderedBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  await orderedBtn.trigger("click");
  assert.equal(studio.querySelector("#replay-custom-panel").hidden, true);

  // Click "+ Đề xuất nhánh" to open composer on demand
  const proposeBtn = findByTag(studio.querySelector("#replay-children-list"), "button").find(
    (b) => b.id === "replay-propose-btn"
  );
  assert.ok(proposeBtn);
  await proposeBtn.trigger("click");
  assert.equal(studio.querySelector("#replay-custom-panel").hidden, false);

  // Submit and check pending indicator ("Đang mô phỏng phương án…") + duplicate lock
  studio.querySelector("#replay-custom-input").value = "Thêm SET LOCAL lock_timeout = 500ms";
  const failSubmitPromise = studio.querySelector("#replay-custom-form").trigger("submit");
  assert.equal(studio.querySelector("#replay-custom-pending").hidden, false);
  assert.equal(studio.querySelector("#replay-custom-submit").disabled, true);

  // Fail -> input preserved, quota still 1/2, Thử lại button visible
  pendingResolve();
  await failSubmitPromise;
  assert.equal(studio.querySelector("#replay-custom-pending").hidden, true);
  assert.equal(studio.querySelector("#replay-custom-input").value, "Thêm SET LOCAL lock_timeout = 500ms");
  assert.match(studio.querySelector("#replay-custom-quota").textContent, /1\/2/);
  assert.equal(studio.querySelector("#replay-custom-retry-btn").hidden, false);

  // Retry succeeds -> opens AI terminal node with identification line and submitted proposal in details
  shouldFail = false;
  const okRetryPromise = studio.querySelector("#replay-custom-retry-btn").trigger("click");
  pendingResolve();
  await okRetryPromise;
  assert.equal(studio.querySelector("#replay-node-ai-tag").hidden, false);
  assert.match(collectText(studio.querySelector("#replay-sim-details-body")), /Thêm SET LOCAL lock_timeout = 500ms/);

  // Navigate back to parent -> quota is exhausted (2/2) at action, created branch still selectable!
  await studio.querySelector("#replay-terminal-parent-btn").trigger("click");
  const updatedProposeBtn = findByTag(studio.querySelector("#replay-children-list"), "button").find(
    (b) => b.id === "replay-propose-btn"
  );
  assert.equal(updatedProposeBtn.disabled, true);
  assert.equal(studio.querySelector("#replay-custom-exhausted-note").hidden, false);
  assert.ok(
    findByTag(studio.querySelector("#replay-children-list"), "button").some(
      (b) => b.dataset.nodeId === "custom_1"
    )
  );
});

test("submitted answer modal renders exact original verbatim answer, highlights quote, closes on Escape, and returns focus", async () => {
  const baseRun = makeTransferRun();
  const studio = mountReplayStudio({ initialRun: baseRun, api: {} });

  const openBtn = studio.querySelector("#replay-open-answer-btn");
  const dialog = studio.querySelector("#replay-answer-dialog");
  const closeBtn = studio.querySelector("#replay-close-answer-btn");

  assert.equal(dialog.hidden, true);
  openBtn.focus();
  await openBtn.trigger("click");

  assert.equal(dialog.hidden, false);
  assert.equal(closeBtn.focused, true);

  const answerBody = studio.querySelector("#replay-answer-source");
  const paragraphs = findByTag(answerBody, "p");
  const preBlocks = findByTag(answerBody, "pre");
  const marks = findByTag(answerBody, "mark");
  assert.equal(paragraphs.length, 0);
  assert.equal(preBlocks.length, 0);
  assert.equal(marks.length, 1);
  assert.equal(collectText(answerBody), baseRun.linked_answer_text);
  assert.equal(collectText(marks[0]), "khóa theo thứ tự ID");
  assert.match(collectText(answerBody), /ORDER BY wallet_id FOR UPDATE/);

  // Escape closes dialog and restores focus to trigger button
  openBtn.focused = false;
  await studio.doc.triggerKeydown({ key: "Escape" });
  assert.equal(dialog.hidden, true);
  assert.equal(openBtn.focused, true);
});

test("brand-new run hides deeper Depth-2 branches behind +N nhánh until learner explores or unfolds them", async () => {
  const brandNewRun = {
    ...makeTransferRun(),
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "ready",
  };

  const studio = mountReplayStudio({
    initialRun: brandNewRun,
    api: {
      selectReplayNode: async (_runId, nodeId) => ({
        ...brandNewRun,
        active_node_id: nodeId,
        visited_node_ids: ["root", nodeId],
      }),
    },
  });

  // Initially ONLY Root + Depth-1 are rendered; Depth-2 leaves stay hidden behind "+2 nhánh".
  const initialTreeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(initialTreeText, /Khóa theo thứ tự ID/);
  assert.match(initialTreeText, /\+2 nhánh/);
  assert.doesNotMatch(initialTreeText, /Giao dịch ngắn/);
  assert.doesNotMatch(initialTreeText, /Giữ khóa lâu/);

  // Clicking "+2 nhánh" directly unfolds Depth-2 branches onto the tree!
  const expandBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.expandParent === "n_ordered"
  );
  assert.ok(expandBtn);
  await expandBtn.trigger("click");
  const unfoldedText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(unfoldedText, /Giao dịch ngắn/);
  assert.match(unfoldedText, /Giữ khóa lâu/);

  // Clicking the fold "−" pill collapses them back cleanly.
  const foldBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.foldParent === "n_ordered"
  );
  assert.ok(foldBtn);
  await foldBtn.trigger("click");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);

  // Opening "Khóa theo thứ tự ID" and returning to Toàn cây automatically unfolds its discovered children.
  const orderedBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  await orderedBtn.trigger("click");
  await studio.querySelector("#replay-overview-btn").trigger("click");
  assert.match(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);
});

test("async generating run renders skeleton branches immediately, polls until ready, and supports retry after failure", async () => {
  const readyRun = {
    ...makeTransferRun(),
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "ready",
  };
  const pendingRun = {
    run_id: readyRun.run_id,
    root_node_id: "root",
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "generating",
    generation_error: null,
    nodes: [
      {
        id: "root",
        parent_id: null,
        branch_label: "Điểm xuất phát",
        depth: 0,
        origin: "answer_start",
        answer_alignment: "unspecified",
        title: "Điểm xuất phát",
        situation: "Đang khởi tạo…",
        consequence_summary: "",
        system_impact: "",
        tradeoff_note: "",
        options: [],
      },
    ],
  };

  let pollPhase = 0;
  let retried = false;
  const studio = mountReplayStudio({
    initialRun: pendingRun,
    api: {
      getReplayRun: async () => {
        pollPhase += 1;
        if (pollPhase === 1) {
          return { ...pendingRun, generation_status: "failed", generation_error: "AI quá thời gian." };
        }
        return readyRun;
      },
      retryReplayGeneration: async () => {
        retried = true;
        return pendingRun;
      },
    },
  });

  // Immediately shows generating banner and 3 skeleton branch placeholders without blocking entry.
  assert.equal(studio.querySelector("#replay-gen-status").hidden, false);
  const skeletons = findByTag(studio.querySelector("#replay-tree-nav"), "div").filter((n) =>
    (n.className || "").includes("dtree__skeleton")
  );
  assert.equal(skeletons.length, 3);

  // First poll fails -> shows error & Thử tạo lại button.
  await studio.runPendingTimers();
  assert.equal(studio.querySelector("#replay-gen-status").hidden, true);
  assert.equal(studio.querySelector("#replay-gen-error").hidden, false);
  assert.match(studio.querySelector("#replay-gen-error-msg").textContent, /AI quá thời gian/);

  // Clicking Thử tạo lại re-enters generating skeleton state and polls until ready!
  await studio.querySelector("#replay-gen-retry-btn").trigger("click");
  assert.equal(retried, true);
  assert.equal(studio.querySelector("#replay-gen-status").hidden, false);

  await studio.runPendingTimers();
  assert.equal(studio.querySelector("#replay-gen-status").hidden, true);
  assert.equal(studio.querySelector("#replay-gen-error").hidden, true);
  const treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(treeText, /Khóa theo thứ tự ID/);
  assert.match(treeText, /\+2 nhánh/);
  assert.doesNotMatch(treeText, /Giao dịch ngắn/);
});

test("auto-fit scales wide trees down to fit the canvas and supports zoom in / out / reset controls", async () => {
  const studio = mountReplayStudio({
    initialRun: makeTransferRun(),
    api: {},
    viewportSize: { w: 720, h: 420 },
    treeSize: { w: 1100, h: 360 },
  });

  // Auto-fit shrinks a 1100px wide tree into a 720px viewport cleanly (approx 60%).
  const initialPct = Number.parseInt(studio.querySelector("#replay-zoom-level").textContent, 10);
  assert.ok(initialPct >= 52 && initialPct <= 68, `Expected auto-fit scale ~60%, got ${initialPct}%`);

  await studio.querySelector("#replay-zoom-in").trigger("click");
  const zoomedInPct = Number.parseInt(studio.querySelector("#replay-zoom-level").textContent, 10);
  assert.equal(zoomedInPct, initialPct + 15);

  await studio.querySelector("#replay-zoom-out").trigger("click");
  assert.equal(Number.parseInt(studio.querySelector("#replay-zoom-level").textContent, 10), initialPct);

  await studio.querySelector("#replay-zoom-in").trigger("click");
  await studio.querySelector("#replay-zoom-fit").trigger("click");
  assert.equal(Number.parseInt(studio.querySelector("#replay-zoom-level").textContent, 10), initialPct);
});

test("desktop split-view keeps tree interactive on left, highlights active path, switches detail in 1 click, and closes cleanly", async () => {
  const baseRun = makeTransferRun();
  const studio = mountReplayStudio({
    initialRun: baseRun,
    splitView: true,
    api: {
      selectReplayNode: async (_runId, nodeId) => ({
        ...baseRun,
        active_node_id: nodeId,
        visited_node_ids: Array.from(new Set([...baseRun.visited_node_ids, nodeId])),
      }),
    },
  });

  // Clicking a node on desktop opens Split-View while keeping #replay-overview-layer visible!
  const deadlockBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_deadlock"
  );
  await deadlockBtn.trigger("click");

  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "detail");
  assert.equal(studio.querySelector("#replay-overview-layer").hidden, false);
  assert.equal(studio.querySelector("#replay-detail-layer").hidden, false);
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Giữ thứ tự cũ + retry");
  assert.match(studio.querySelector("#replay-detail-card").className, /replay-detail-card--danger/);

  // Active path classes are marked from root -> active node on the visible tree.
  const listItems = findByTag(studio.querySelector("#replay-tree-nav"), "li");
  const rootLi = listItems.find((li) => li.dataset.nodeId === "root");
  const deadlockLi = listItems.find((li) => li.dataset.nodeId === "n_deadlock");
  assert.match(rootLi.className, /has-active-child/);
  assert.match(deadlockLi.className, /is-in-path/);

  // Clicking another node directly on the left tree switches the right detail panel in 1 click.
  const safeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_safe_leaf"
  );
  await safeBtn.trigger("click");
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Giao dịch ngắn");
  assert.match(studio.querySelector("#replay-detail-card").className, /replay-detail-card--safe/);

  const updatedItems = findByTag(studio.querySelector("#replay-tree-nav"), "li");
  assert.match(updatedItems.find((li) => li.dataset.nodeId === "n_ordered").className, /has-active-child/);
  assert.match(updatedItems.find((li) => li.dataset.nodeId === "n_safe_leaf").className, /is-in-path/);

  // Clicking × Đóng returns to full-width overview and restores focus to the closed node card.
  await studio.querySelector("#replay-detail-close-btn").trigger("click");
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "overview");
  assert.equal(studio.querySelector("#replay-detail-layer").hidden, true);
  const closedBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_safe_leaf"
  );
  assert.equal(closedBtn.focused, true);

  // Escape also closes detail drawer cleanly when no modal/composer is open.
  await closedBtn.trigger("click");
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "detail");
  await studio.doc.triggerKeydown({ key: "Escape" });
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "overview");
});

test("unvisited nodes stay neutral without outcome spoilers until selected, then reveal safe/warning/danger/neutral badges", async () => {
  const baseRun = makeTransferRun();
  const visitedState = new Set(baseRun.visited_node_ids);
  const fullStudio = mountReplayStudio({
    initialRun: baseRun,
    splitView: true,
    api: {
      selectReplayNode: async (_runId, nodeId) => {
        visitedState.add(nodeId);
        return {
          ...baseRun,
          active_node_id: nodeId,
          visited_node_ids: Array.from(visitedState),
        };
      },
      chooseReplayOption: async (_runId, _parentId, optionId) => {
        const targetId = optionId === "o_safe" ? "n_safe_leaf" : "n_slow_leaf";
        visitedState.add(targetId);
        return {
          ...baseRun,
          active_node_id: targetId,
          visited_node_ids: Array.from(visitedState),
        };
      },
    },
  });

  // 1. Before selection: unvisited leaves render neutral dtree__node--unvisited + "Chưa khám phá", zero severity spoilers!
  let fullButtons = findByTag(fullStudio.querySelector("#replay-tree-nav"), "button");
  let safeCard = fullButtons.find((b) => b.dataset.nodeId === "n_safe_leaf");
  let warnCard = fullButtons.find((b) => b.dataset.nodeId === "n_slow_leaf");
  let dangerCard = fullButtons.find((b) => b.dataset.nodeId === "n_deadlock");

  for (const unvisitedCard of [safeCard, warnCard, dangerCard]) {
    assert.match(unvisitedCard.className, /dtree__node--unvisited/);
    assert.doesNotMatch(unvisitedCard.className, /dtree__node--(safe|warning|danger|neutral)/);
    assert.match(collectText(unvisitedCard), /Chưa khám phá/);
    assert.doesNotMatch(collectText(unvisitedCard), /An toàn|Cảnh báo|Vi phạm|Chưa rõ/);
    assert.doesNotMatch(unvisitedCard.getAttribute("aria-label") || "", /An toàn|Cảnh báo|Vi phạm|Chưa rõ/);
  }

  // Open visited split node n_ordered and verify its unvisited direct children are also spoiler-free
  const orderedBtn = fullButtons.find((b) => b.dataset.nodeId === "n_ordered");
  await orderedBtn.trigger("click");
  const childCardsBefore = findByTag(fullStudio.querySelector("#replay-children-list"), "button").filter(
    (b) => b.dataset && b.dataset.nodeId
  );
  assert.equal(childCardsBefore.length, 2);
  for (const childBtn of childCardsBefore) {
    assert.match(childBtn.className, /replay-child-card--unvisited/);
    assert.doesNotMatch(collectText(childBtn), /An toàn|Cảnh báo|Vi phạm|Chưa rõ/);
    assert.match(collectText(childBtn), /Chưa khám phá/);
  }

  // 2. Select each leaf -> reveals semantic safe / warning / danger badges on tree!
  await safeCard.trigger("click");
  await warnCard.trigger("click");
  await dangerCard.trigger("click");

  fullButtons = findByTag(fullStudio.querySelector("#replay-tree-nav"), "button");
  safeCard = fullButtons.find((b) => b.dataset.nodeId === "n_safe_leaf");
  warnCard = fullButtons.find((b) => b.dataset.nodeId === "n_slow_leaf");
  dangerCard = fullButtons.find((b) => b.dataset.nodeId === "n_deadlock");

  assert.match(safeCard.className, /dtree__node--safe/);
  assert.match(collectText(safeCard), /An toàn/);
  assert.match(warnCard.className, /dtree__node--warning/);
  assert.match(collectText(warnCard), /Cảnh báo/);
  assert.match(dangerCard.className, /dtree__node--danger/);
  assert.match(collectText(dangerCard), /Vi phạm/);

  // 3. Legacy visited run missing operational invariants must NOT show green "An toàn"
  const runWithLegacy = {
    ...baseRun,
    visited_node_ids: ["root", "n_ordered", "n_slow_leaf"],
    nodes: baseRun.nodes.map((n) =>
      n.id === "n_slow_leaf"
        ? { ...n, invariants: n.invariants.filter((i) => i.category !== "operational") }
        : n
    ),
  };
  const legacyStudio = mountReplayStudio({ initialRun: runWithLegacy, api: {} });
  const legacyCard = findByTag(legacyStudio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_slow_leaf"
  );
  assert.match(legacyCard.className, /dtree__node--neutral/);
  assert.match(collectText(legacyCard), /Chưa rõ/);
  assert.doesNotMatch(collectText(legacyCard), /An toàn/);
});

test("t = 9ms safe outcome renders green Commit · Hoàn tất + safe chip, deduplicates Dữ liệu:, renders leaf debrief card, and re-fetches on locale switch", async () => {
  const baseRun = makeTransferRun();
  const richSafeRun = {
    ...baseRun,
    title: "Decision Replay: case.c03.transfer_deadlock — Phòng tránh Deadlock khi chuyển ví hai chiều",
    nodes: baseRun.nodes.map((n) =>
      n.id === "n_safe_leaf"
        ? {
            ...n,
            trace_steps: [
              {
                time_label: "t = 9ms",
                actor: "Kết quả kỳ vọng (mô phỏng)",
                event: "150 + 250 = 400, không ví nào âm, 0 vòng chờ deadlock phát sinh theo cơ chế khóa tăng dần.",
                state_after: "tổng = 400, deadlocks = 0",
              },
            ],
            invariants: [
              { category: "safety", name: "Dữ liệu: Không phát sinh vòng chờ khóa", status: "preserved", detail: "Thứ tự khóa tăng dần." },
              { category: "safety", name: "Dữ liệu: Bảo toàn tổng số dư hai ví", status: "preserved", detail: "Tổng giữ nguyên 400." },
              { category: "operational", name: "Vận hành: Tuần tự hóa gọn", status: "preserved", detail: "Giữ khóa vài ms." },
            ],
            comparison_note: "Khóa tăng dần kèm kiểm tra số dư trong khóa giúp triệt tiêu deadlock trọn vẹn.",
          }
        : n
    ),
  };

  let refetchedCount = 0;
  const studio = mountReplayStudio({
    initialRun: richSafeRun,
    api: {
      selectReplayNode: async (_runId, nodeId) => ({
        ...richSafeRun,
        active_node_id: nodeId,
        visited_node_ids: ["root", "n_ordered", nodeId],
      }),
      getReplayRun: async () => {
        refetchedCount += 1;
        return {
          ...richSafeRun,
          title: "Decision Replay: Preventing deadlocks in two-way wallet transfers",
          active_node_id: "n_safe_leaf",
          visited_node_ids: ["root", "n_ordered", "n_safe_leaf"],
        };
      },
    },
  });

  // Raw case.c03... ID stripped from user heading
  assert.doesNotMatch(studio.querySelector("#replay-run-heading").textContent, /case\.c03/i);

  const safeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_safe_leaf"
  );
  await safeBtn.trigger("click");

  // t = 9ms renders green trace-phase--commit ("Commit · Hoàn tất") and safe state chip ("deadlocks = 0")
  const simBody = studio.querySelector("#replay-sim-details-body");
  const phases = findByTag(simBody, "span").filter((s) => (s.className || "").includes("trace-phase--"));
  const stepPhase = phases.find((s) => collectText(s).includes("Commit · Hoàn tất"));
  assert.ok(stepPhase, "Expected t = 9ms safe step to classify as Commit · Hoàn tất");
  assert.doesNotMatch(collectText(simBody), /Deadlock \/ Chặn chéo/);

  const deadlocksChip = findByTag(simBody, "span").find((s) => collectText(s) === "deadlocks = 0");
  assert.ok(deadlocksChip);
  assert.match(deadlocksChip.className, /trace-state-chip--safe/);
  assert.doesNotMatch(deadlocksChip.className, /trace-state-chip--alert/);

  // Deduplicated "Dữ liệu:" prefix in safety verdict line & invariant cards
  assert.doesNotMatch(studio.querySelector("#replay-verdict-safety").textContent, /Dữ liệu:/i);

  // End-of-branch Debrief Card rendered with path, invariants summary, takeaway, and explore button
  const debrief = studio.querySelector("#replay-detail-content").children.find(
    (c) => c.id === "replay-debrief-card"
  );
  assert.ok(debrief && !debrief.hidden, "Expected #replay-debrief-card to be visible on leaf node");
  const debriefText = collectText(debrief);
  assert.match(debriefText, /Tổng kết cuối nhánh/);
  assert.match(debriefText, /Khóa theo thứ tự ID → Giao dịch ngắn/);
  assert.match(debriefText, /3 bảo toàn · 0 vi phạm/);
  assert.match(debriefText, /triệt tiêu deadlock trọn vẹn/);

  // Switch locale VI -> EN triggers api.getReplayRun(runId) and updates UI in-place
  studio.doc.documentElement.lang = "en";
  await studio.doc.triggerEvent("ui:locale-changed", { detail: { locale: "en" } });
  assert.equal(refetchedCount, 1);
  assert.equal(
    studio.querySelector("#replay-run-heading").textContent,
    "Preventing deadlocks in two-way wallet transfers"
  );
  assert.match(collectText(debrief), /End-of-branch debrief/);

  // Exploring opens the next unseen outcome in the inspector, including on narrow screens.
  const exploreBtn = findByTag(debrief, "button").find((b) => b.getAttribute("data-debrief-explore") === "1");
  await exploreBtn.trigger("click");
  assert.equal(studio.querySelector("[data-replay-studio]").dataset.viewMode, "detail");
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Giữ khóa lâu");
});

test("explore cycles through fully visited outcomes and the inspector can step back to the root", async () => {
  const run = makeTransferRun();
  run.visited_node_ids = run.nodes.map(n => n.id);
  const studio = mountReplayStudio({
    initialRun: run,
    splitView: true,
    api: { selectReplayNode: async (_, id) => ({ ...run, active_node_id: id }) },
  });
  const get = studio.querySelector;
  const last = findByTag(get("#replay-tree-nav"), "button").find(b => b.dataset.nodeId === "n_deadlock");
  await last.trigger("click");
  await get("#replay-mode-compact").trigger("click");
  const explore = findByTag(get("#replay-detail-content"), "button").find(b => b.getAttribute("data-debrief-explore"));
  await explore.trigger("click");
  assert.equal(get("#replay-node-title").textContent, "Giao dịch ngắn");
  assert.equal(get("#replay-detail-layer").hidden, false);
  const target = findByTag(get("#replay-tree-nav"), "button").find(b => b.dataset.nodeId === "n_safe_leaf");
  assert.match(target.className, /is-camera-focused/);
  await get("#replay-terminal-parent-btn").trigger("click");
  assert.equal(get("#replay-node-title").textContent, "Khóa theo thứ tự ID");
  assert.equal(get("#replay-terminal-actions").hidden, false);
  await get("#replay-terminal-parent-btn").trigger("click");
  assert.equal(get("#replay-terminal-actions").hidden, true);
});

test("repetitive prefixes are extracted into micro-labels while card labels and detail titles stay crisp", async () => {
  const prefixedRun = {
    ...makeTransferRun(),
    nodes: makeTransferRun().nodes.map((n) => {
      if (n.id === "n_ordered") {
        return { ...n, branch_label: "Nhánh 1: SELECT FOR UPDATE ngắn gọn" };
      }
      if (n.id === "n_deadlock") {
        return { ...n, branch_label: "Kết quả mô phỏng: Bán lố và âm kho (-1)" };
      }
      return n;
    }),
  };

  const studio = mountReplayStudio({
    initialRun: prefixedRun,
    splitView: true,
    api: {
      selectReplayNode: async (_runId, nodeId) => ({ ...prefixedRun, active_node_id: nodeId }),
    },
  });

  const treeBtns = findByTag(studio.querySelector("#replay-tree-nav"), "button");
  const branchBtn = treeBtns.find((b) => b.dataset.nodeId === "n_ordered");
  const leafBtn = treeBtns.find((b) => b.dataset.nodeId === "n_deadlock");

  const branchKicker = findByTag(branchBtn, "span").find((s) => s.className === "dtree__kicker");
  const branchLabel = findByTag(branchBtn, "span").find((s) => s.className === "dtree__label");
  assert.equal(branchKicker.textContent, "Nhánh 1");
  assert.equal(branchLabel.textContent, "SELECT FOR UPDATE ngắn gọn");

  const leafKicker = findByTag(leafBtn, "span").find((s) => s.className === "dtree__kicker");
  const leafLabel = findByTag(leafBtn, "span").find((s) => s.className === "dtree__label");
  assert.equal(leafKicker.textContent, "Hệ quả");
  assert.equal(leafLabel.textContent, "Bán lố và âm kho (-1)");

  await leafBtn.trigger("click");
  assert.equal(studio.querySelector("#replay-node-kicker").textContent, "Hệ quả");
  assert.equal(studio.querySelector("#replay-node-title").textContent, "Bán lố và âm kho (-1)");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-breadcrumbs")), /Kết quả mô phỏng:/);
});

test("segmented control toggles Thu gọn and Toàn cây with synchronized aria-pressed states", async () => {
  const brandNewRun = {
    ...makeTransferRun(),
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "ready",
  };
  const studio = mountReplayStudio({ initialRun: brandNewRun, splitView: true, api: {} });

  const compactBtn = studio.querySelector("#replay-mode-compact");
  const fullBtn = studio.querySelector("#replay-overview-btn");

  assert.equal(compactBtn.getAttribute("aria-pressed"), "true");
  assert.equal(fullBtn.getAttribute("aria-pressed"), "false");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);

  // Switch to Toàn cây -> expands all deeper branches
  await fullBtn.trigger("click");
  assert.equal(compactBtn.getAttribute("aria-pressed"), "false");
  assert.equal(fullBtn.getAttribute("aria-pressed"), "true");
  assert.match(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);

  // Switch back to Thu gọn -> folds deeper branches cleanly
  await compactBtn.trigger("click");
  assert.equal(compactBtn.getAttribute("aria-pressed"), "true");
  assert.equal(fullBtn.getAttribute("aria-pressed"), "false");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);
});

test("split-view inspector child clicks, breadcrumbs, parent button, and custom branch auto-expand path and center camera on the active node even when manually zoomed", async () => {
  let currentRun = {
    ...makeTransferRun(),
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "ready",
  };
  let resolveChoose = null;

  const studio = mountReplayStudio({
    initialRun: currentRun,
    splitView: true,
    viewportSize: { w: 920, h: 640 },
    treeSize: { w: 720, h: 360 },
    api: {
      selectReplayNode: async (_runId, nodeId) => {
        currentRun = {
          ...currentRun,
          active_node_id: nodeId,
          visited_node_ids: Array.from(new Set([...currentRun.visited_node_ids, nodeId])),
        };
        return currentRun;
      },
      chooseReplayOption: (_runId, parentId, optionId) =>
        new Promise((resolve) => {
          resolveChoose = () => {
            const parent = currentRun.nodes.find((n) => n.id === parentId);
            const opt = parent.options.find((o) => o.option_id === optionId);
            currentRun = {
              ...currentRun,
              active_node_id: opt.target_node_id,
              visited_node_ids: Array.from(
                new Set([...currentRun.visited_node_ids, opt.target_node_id])
              ),
            };
            resolve(currentRun);
          };
        }),
      addCustomReplayBranch: async (_runId, parentId, text) => {
        const customNode = {
          id: "n_custom_jitter",
          parent_id: parentId,
          branch_label: `Tự thử: ${text}`,
          depth: 2,
          origin: "custom_user_branch",
          answer_alignment: "what_if_branch",
          title: "TTL jitter + singleflight lock",
          situation: "Dùng singleflight tránh bùng phát truy vấn xuống DB.",
          consequence_summary: "An toàn dữ liệu và tải ổn định.",
          system_impact: "Giảm tải đột biến.",
          tradeoff_note: "Cần timeout trên lock.",
          assumptions_used: ["PostgreSQL"],
          state_delta: "stampede = 0",
          trace_steps: [{ actor: "Worker", event: "Acquire singleflight", state_after: "an toàn", time_label: "t = 2ms" }],
          is_terminal: true,
          invariants: [
            { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Tổng = 400." },
            { category: "operational", name: "Ổn định tải", status: "preserved", detail: "Không nghẽn pool." },
          ],
          comparison_note: "Khắc phục triệt để.",
          options: [],
          user_proposal: text,
        };
        currentRun = {
          ...currentRun,
          active_node_id: customNode.id,
          visited_node_ids: Array.from(new Set([...currentRun.visited_node_ids, customNode.id])),
          custom_branches_used: 1,
          nodes: [
            ...currentRun.nodes.map((n) =>
              n.id === parentId
                ? {
                    ...n,
                    options: [
                      ...n.options,
                      {
                        option_id: "o_custom_jitter",
                        label: customNode.branch_label,
                        action_summary: text,
                        target_node_id: customNode.id,
                      },
                    ],
                  }
                : n
            ),
            customNode,
          ],
        };
        return currentRun;
      },
    },
  });

  const surface = studio.querySelector("#replay-tree-surface");
  const detailLayer = studio.querySelector("#replay-detail-layer");

  // Zoom in manually (sets camera.userAdjusted = true, e.g. ~133%)
  await studio.querySelector("#replay-zoom-in").trigger("click");
  const zoomedScale = Number(surface.dataset.cameraScale);
  assert.ok(zoomedScale > 1.2, `Expected zoomed scale > 1.2, got ${zoomedScale}`);

  // 1. Open intermediate branch n_ordered -> unfolds its 2 children onto the tree & frames n_ordered + children
  const orderedTreeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  assert.ok(orderedTreeBtn);
  await orderedTreeBtn.trigger("click");

  assert.match(collectText(studio.querySelector("#replay-tree-nav")), /Giao dịch ngắn/);
  assert.match(collectText(studio.querySelector("#replay-tree-nav")), /Giữ khóa lâu/);
  const camAfterOrdered = {
    x: Number(surface.dataset.cameraX),
    y: Number(surface.dataset.cameraY),
    scale: Number(surface.dataset.cameraScale),
  };
  assert.equal(camAfterOrdered.scale, zoomedScale, "Preserves user zoom scale when context fits");

  // Collapse deeper branches manually via "Thu gọn" while keeping n_ordered open in right inspector,
  // and simulate scrolling down the right-hand inspector panel before clicking a child option!
  await studio.querySelector("#replay-mode-compact").trigger("click");
  assert.doesNotMatch(collectText(studio.querySelector("#replay-tree-nav")), /Giữ khóa lâu/);
  detailLayer.scrollTop = 420;

  // 2. Click child option "Giữ khóa lâu" in right inspector -> optimistically expands path, highlights & pans camera!
  const slowChildCard = findByTag(studio.querySelector("#replay-children-list"), "button").find(
    (b) => b.dataset.nodeId === "n_slow_leaf"
  );
  assert.ok(slowChildCard);
  const clickChildPromise = slowChildCard.trigger("click");

  // Optimistic phase (before chooseReplayOption resolves): path is already unfolded, active & camera-focused!
  let slowTreeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_slow_leaf"
  );
  assert.ok(slowTreeBtn, "Expected collapsed child branch to auto-expand onto tree immediately");
  assert.match(slowTreeBtn.className, /\bis-active\b/);
  assert.match(slowTreeBtn.className, /\bis-camera-focused\b/);
  assert.equal(detailLayer.scrollTop, 0, "Expected detail inspector scrollTop to reset to 0");

  const camOnSlowOptimistic = {
    x: Number(surface.dataset.cameraX),
    y: Number(surface.dataset.cameraY),
    scale: Number(surface.dataset.cameraScale),
  };
  assert.notEqual(camOnSlowOptimistic.x, camAfterOrdered.x, "Expected camera X to pan onto child leaf");

  // Verify n_slow_leaf (depth 2: x=552, w=196 -> centerX=650; row 1: y=136, h=96 -> centerY=184) is centered in 920x640 viewport!
  const expectedSlowCenterX = 650 * camOnSlowOptimistic.scale + camOnSlowOptimistic.x;
  const expectedSlowCenterY = 184 * camOnSlowOptimistic.scale + camOnSlowOptimistic.y;
  assert.ok(
    Math.abs(expectedSlowCenterX - 460) <= 1,
    `Expected leaf horizontal center at 460px (vpW/2), got ${expectedSlowCenterX}`
  );
  assert.ok(
    Math.abs(expectedSlowCenterY - 320) <= 1,
    `Expected leaf vertical center at 320px (vpH/2), got ${expectedSlowCenterY}`
  );

  // Resolve API -> newly revealed warning severity renders immediately on the tree & retains active focus
  resolveChoose();
  await clickChildPromise;
  slowTreeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_slow_leaf"
  );
  assert.match(slowTreeBtn.className, /\bis-active\b/);
  assert.match(slowTreeBtn.className, /\bdtree__node--warning\b/);
  assert.match(collectText(slowTreeBtn), /Cảnh báo/);

  // Focus ring clears cleanly after timer expires
  await studio.runPendingTimers();
  assert.doesNotMatch(slowTreeBtn.className, /\bis-camera-focused\b/);

  // 3. Clicking breadcrumb back to "Khóa theo thứ tự ID" pans camera back to parent + children
  const parentCrumb = findByTag(studio.querySelector("#replay-breadcrumbs"), "button").find((b) =>
    collectText(b).includes("Khóa theo thứ tự ID")
  );
  assert.ok(parentCrumb);
  await parentCrumb.trigger("click");
  assert.ok(
    Number(surface.dataset.cameraX) > camOnSlowOptimistic.x,
    "Expected camera to pan right-to-left back toward parent strategy node"
  );

  // 4. Creating a custom branch from right panel expands, activates, and pans camera onto the new custom node
  const proposeBtn = findByTag(studio.querySelector("#replay-children-list"), "button").find(
    (b) => b.id === "replay-propose-btn"
  );
  await proposeBtn.trigger("click");
  studio.querySelector("#replay-custom-input").value = "Thêm TTL jitter và singleflight lock";
  await studio.querySelector("#replay-custom-form").trigger("submit");

  const customTreeBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_custom_jitter"
  );
  assert.ok(customTreeBtn, "Expected newly created custom branch to appear expanded on tree");
  assert.match(customTreeBtn.className, /\bis-active\b/);
  assert.match(customTreeBtn.className, /\bis-camera-focused\b/);
  const customCamY = Number(surface.dataset.cameraY);
  assert.ok(
    customCamY < camOnSlowOptimistic.y,
    "Expected camera Y to pan downward to center the newly appended custom branch row"
  );
});

test("single-path accordion auto-collapses off-path sibling branches until Toàn cây is explicitly pinned", async () => {
  const base = makeTransferRun();
  // Upgrade n_deadlock into a second expandable Depth-1 branch with its own Depth-2 children.
  let multiBranchRun = {
    ...base,
    active_node_id: "root",
    active_path_ids: ["root"],
    visited_node_ids: ["root"],
    generation_status: "ready",
    nodes: [
      ...base.nodes.map((n) =>
        n.id === "n_deadlock"
          ? {
              ...n,
              is_terminal: false,
              invariants: [],
              options: [
                { option_id: "o_retry_1", label: "Retry không jitter", action_summary: "Retry ngay lập tức", target_node_id: "n_retry_storm" },
                { option_id: "o_retry_2", label: "Retry backoff + jitter", action_summary: "Giãn cách retry", target_node_id: "n_retry_backoff" },
              ],
            }
          : n
      ),
      {
        id: "n_retry_storm",
        parent_id: "n_deadlock",
        branch_label: "Retry không jitter",
        depth: 2,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Retry không jitter",
        situation: "Hai request retry đồng thời gây vòng lặp nghẽn.",
        consequence_summary: "Tăng độ trễ đuôi.",
        system_impact: "Tải DB tăng cao.",
        tradeoff_note: "Thiếu backoff.",
        assumptions_used: ["PostgreSQL"],
        state_delta: "retry storm",
        trace_steps: [{ actor: "T1 & T2", event: "Retry đồng thời", state_after: "tải tăng", time_label: "t = 12ms" }],
        is_terminal: true,
        invariants: [
          { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Tổng = 400." },
          { category: "operational", name: "Nghẽn retry", status: "warning", detail: "Tăng độ trễ." },
        ],
        comparison_note: "Nên phòng tránh thay vì chỉ retry.",
        options: [],
      },
      {
        id: "n_retry_backoff",
        parent_id: "n_deadlock",
        branch_label: "Retry backoff + jitter",
        depth: 2,
        origin: "prebuilt_branch",
        answer_alignment: "what_if_branch",
        title: "Retry backoff + jitter",
        situation: "Giãn cách retry giúp giảm xung đột lặp.",
        consequence_summary: "Vẫn phát sinh deadlock ban đầu nhưng hồi phục êm hơn.",
        system_impact: "Độ trễ trung bình tăng nhẹ.",
        tradeoff_note: "Chưa triệt tiêu nguyên nhân gốc.",
        assumptions_used: ["PostgreSQL"],
        state_delta: "backoff 50ms",
        trace_steps: [{ actor: "T2", event: "Retry sau 50ms", state_after: "thành công", time_label: "t = 55ms" }],
        is_terminal: true,
        invariants: [
          { category: "safety", name: "Tổng số dư vẫn giữ nguyên", status: "preserved", detail: "Tổng = 400." },
          { category: "operational", name: "Độ trễ tăng nhẹ", status: "warning", detail: "Chờ deadlock + backoff." },
        ],
        comparison_note: "Tốt hơn retry mù nhưng thua khóa theo thứ tự ID.",
        options: [],
      },
    ],
  };

  const studio = mountReplayStudio({
    initialRun: multiBranchRun,
    splitView: true,
    api: {
      selectReplayNode: async (_runId, nodeId) => {
        multiBranchRun = {
          ...multiBranchRun,
          active_node_id: nodeId,
          visited_node_ids: Array.from(new Set([...multiBranchRun.visited_node_ids, nodeId])),
        };
        return multiBranchRun;
      },
    },
  });

  // 1. Fresh run: both Depth-1 branches start collapsed behind "+2 nhánh".
  let treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.doesNotMatch(treeText, /Giao dịch ngắn/);
  assert.doesNotMatch(treeText, /Retry không jitter/);

  // 2. Open Branch A (n_ordered) -> unfolds A's children while keeping Branch B collapsed.
  const branchABtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  await branchABtn.trigger("click");
  treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(treeText, /Giao dịch ngắn/);
  assert.doesNotMatch(treeText, /Retry không jitter/);

  // 3. Switch to sibling Branch B (n_deadlock) -> auto-collapses Branch A's children and unfolds Branch B!
  const branchBBtn = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_deadlock"
  );
  await branchBBtn.trigger("click");
  treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.doesNotMatch(treeText, /Giao dịch ngắn/);
  assert.match(treeText, /Retry không jitter/);

  // 4. Pin "Toàn cây" -> both branches stay open even when clicking back to Branch A.
  await studio.querySelector("#replay-overview-btn").trigger("click");
  treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(treeText, /Giao dịch ngắn/);
  assert.match(treeText, /Retry không jitter/);

  const branchAAgain = findByTag(studio.querySelector("#replay-tree-nav"), "button").find(
    (b) => b.dataset.nodeId === "n_ordered"
  );
  await branchAAgain.trigger("click");
  treeText = collectText(studio.querySelector("#replay-tree-nav"));
  assert.match(treeText, /Giao dịch ngắn/);
  assert.match(treeText, /Retry không jitter/);
});
