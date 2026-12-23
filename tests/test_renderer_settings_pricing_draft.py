"""Behavioural test: settings payload must repaint the provider price table.

Regression: 在「价格检查 / 官方模型价格」里点「确认更新」后，后台确实写入了新单价，
但设置界面的模型单价列表仍显示旧值，必须重开设置界面才刷新。根因是缓存的供应商
草稿（settingsProviderDraft）不会随 settings 域 payload 失效。

这里用 node 直接跑真实的 settings shell 资产代码（带最小 DOM 桩），断言：
1. 打开设置界面时按 payload 渲染旧单价；
2. settings 域 payload 带来新单价时（即使没有任何 settingsCommandStatus），单价表
   必须立刻重绘成新值 —— 这正是原 bug 缺失的行为；
3. payload 未变化时不产生额外重绘（事件驱动，无事件不做工作）；
4. 只有其它供应商的单价变化时，不打断当前供应商的表单；
5. 其它供应商的草稿同样被对账更新，切换 tab 即可看到新值。
"""

from __future__ import annotations

import subprocess

from codex_usage_hud.renderer_assets.settings_shell import TEXT as SETTINGS_SHELL


_HOST_STUBS = r"""
const assert = require("node:assert/strict");

const settingsModalId = "codex-usage-hud-settings-modal-test";
const settingsProviderName = "__codexUsageHudSettingsProvider";
const rootId = "codex-usage-hud-root";

const renders = { editor: 0, modal: 0 };
const editorHtml = { value: "" };
const modalHtml = { value: "" };

function makeNode(extra = {}) {
  return Object.assign({
    dataset: {},
    hidden: false,
    innerHTML: "",
    type: "",
    title: "",
    textContent: "",
    className: "",
    scrollLeft: 0,
    scrollWidth: 0,
    clientWidth: 0,
    querySelector: () => null,
    querySelectorAll: () => [],
    setAttribute() {},
    removeAttribute() {},
    getAttribute: () => null,
    appendChild() {},
    remove() {},
    closest: () => null,
    matches: () => false,
    addEventListener() {},
    removeEventListener() {},
    getBoundingClientRect: () => ({ left: 0, right: 0, top: 0, bottom: 0, width: 0, height: 0 }),
    focus() {},
  }, extra);
}

const root = makeNode();
const editor = makeNode();
Object.defineProperty(editor, "innerHTML", {
  get: () => editorHtml.value,
  set: (value) => { editorHtml.value = value; renders.editor += 1; },
});
const modal = makeNode();
Object.defineProperty(modal, "innerHTML", {
  get: () => modalHtml.value,
  set: (value) => { modalHtml.value = value; renders.modal += 1; },
});

global.window = {};
global.document = {
  body: makeNode(),
  documentElement: makeNode(),
  getElementById: (id) => (id === settingsModalId ? modal : root),
  querySelector: (selector) => (
    String(selector).includes('[data-provider-editor="true"]') ? editor : null
  ),
  querySelectorAll: () => [],
  createElement: () => makeNode(),
  addEventListener() {},
  removeEventListener() {},
};
global.HTMLButtonElement = class {};
global.HTMLSelectElement = class {};
global.HTMLElement = class {};
global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
global.requestAnimationFrame = () => 1;
global.cancelAnimationFrame = () => {};
global.setTimeout = () => 1;
global.clearTimeout = () => {};
global.MutationObserver = class { observe() {} disconnect() {} };
global.getComputedStyle = () => ({ getPropertyValue: () => "" });

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
}

function providerRegistryDisplayName(_settings, provider) {
  return String(provider || "");
}

const themeDomain = { apply() {} };
const restReminderDomain = { apply() {} };
const sessionViewDomain = { applySearchJump() {} };
function refreshComposerBadgeState() {}
function ensureSessionCleanupElapsedTicker() {}

// settings shell 只把 shared 当透传参数（内部未使用），这里给空对象即可。
const shared = {};

// 这些跨域状态在真实 bundle 里由 fragment_01 顶层声明，settings shell 直接读写。
let settingsActiveTab = "settings";
let settingsProviderDraft = null;
const settingsDirtyProviders = new Set();
let restReminderSavedRequestId = "";
let pendingProviderRestartAfterSave = null;
let settingsRestartPending = false;
let settingsRestartCodex = false;
let settingsStatusErrorSticky = false;

function readSettingsUiState() { return null; }
function writeSettingsUiState() {}

// fragment_01 顶层声明的其余状态/定时器（settings shell 的打开与状态同步路径会读到）。
const sessionTransferState = { open: false, data: null, requestId: "", scanRequestId: "" };
const backgroundUsageState = { data: null, detail: null, selectedEventId: "", loadedRevision: -1 };
const backgroundUsageBodyScrollTops = new Map();
const backgroundUsageHistoryScrollTops = new Map();
const backgroundUsageDetailScrollTops = new Map();
let restReminderCountdownTimer = 0;
let sessionCleanupElapsedTimer = 0;
let sessionCleanupScanWatchdogTimer = 0;
let sessionCleanupSearchTimer = 0;
let storageRefreshRaf = 0;
let storageRefreshTimer = 0;
let storageRefreshLastAt = 0;
let backgroundUsageFetchSeq = 0;
let backgroundUsageDetailSeq = 0;
let backgroundUsageQueryTimeoutId = 0;
let backgroundUsageDetailTimeoutId = 0;

let payload = null;
const ctx = {
  domains: { register: (_name, domain) => domain },
  state: { payload: () => payload },
  storage: { read: () => null, write: () => {} },
  lifecycle: { listen: () => () => {}, active: () => true },
  observers: {},
  bindings: { available: () => false, send: () => true },
};

function currentPayload() {
  return ctx.state.payload();
}
"""


_TEST_BODY = r"""
function providerTable(provider, input) {
  return {
    "gpt-5.6-sol": {
      model: "gpt-5.6-sol",
      provider,
      input,
      cached_input: input / 10,
      cache_write: input,
      output: input * 5,
      reasoning: input * 5,
    },
  };
}

function makePayload({ customInput = 5, otherInput = 5 } = {}) {
  return {
    settings: {
      app_provider: "custom",
      provider_order: ["custom", "other"],
      provider_registry: { custom: {}, other: {} },
      model_prices: {},
      provider_settings: {
        custom: {
          model_prices: providerTable("custom", customInput),
          pricing_url: "",
          weekly_adjustment_usd: 0,
        },
        other: {
          model_prices: providerTable("other", otherInput),
          pricing_url: "",
          weekly_adjustment_usd: 0,
        },
      },
      pricing_sync: { unread_change_count: 0 },
    },
    settingsCommandStatus: {},
  };
}

// 取出某个模型行的「输入」单价输入框值，用于断言单价表是否真的被重绘。
function priceRowInputValue(html, model) {
  const start = html.indexOf(`data-price-key="${model}"`);
  if (start < 0) return null;
  const next = html.indexOf('data-price-row="true"', start + 1);
  const row = html.slice(start, next < 0 ? undefined : next);
  const match = /data-price-field="input"[^>]*value="([^"]*)"/.exec(row);
  return match ? match[1] : null;
}

payload = makePayload();
settingsShellDomain.renderSettingsModal("settings");
assert.ok(renders.modal > 0, "settings modal should render");
assert.equal(priceRowInputValue(modalHtml.value, "gpt-5.6-sol"), "5",
  "opening the settings panel must render the payload price table");

// 1) 后台写入新单价：settings 域 payload 到达，且没有任何 settingsCommandStatus。
renders.editor = 0;
payload = makePayload({ customInput: 4 });
settingsShellDomain.applySettingsPayload(root, payload);
assert.equal(renders.editor, 1,
  "a changed price table in the settings payload must repaint the price table");
assert.equal(priceRowInputValue(editorHtml.value, "gpt-5.6-sol"), "4",
  "the repainted price table must show the committed price");

// 2) 同一 payload 再推一次：指纹没变，不应重绘。
renders.editor = 0;
settingsShellDomain.applySettingsPayload(root, payload);
assert.equal(renders.editor, 0, "an unchanged payload must not repaint the price table");

// 3) 只有其它供应商的单价变化：不能打断当前供应商的表单。
renders.editor = 0;
payload = makePayload({ customInput: 4, otherInput: 9 });
settingsShellDomain.applySettingsPayload(root, payload);
assert.equal(renders.editor, 0,
  "another provider's price change must not rewrite the active provider editor");

// 4) 其它供应商的草稿同样已对账：切到它的 tab 就能看到新单价。
settingsShellDomain.switchSettingsProvider("other");
assert.equal(priceRowInputValue(editorHtml.value, "gpt-5.6-sol"), "9",
  "the reconciled draft of the other provider must carry the new price");

console.log("settings pricing draft reconciliation ok");
"""


def test_settings_payload_price_change_repaints_provider_price_table(tmp_path) -> None:
    # settings shell 资产接近 400KB，命令行参数会超长，落盘后再交给 node 执行。
    script = "\n".join([_HOST_STUBS, SETTINGS_SHELL, _TEST_BODY])
    script_path = tmp_path / "settings_pricing_draft.js"
    script_path.write_text(script, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(script_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, f"{completed.stdout}\n{completed.stderr}"
    assert "settings pricing draft reconciliation ok" in completed.stdout


def test_pricing_unread_indicators_follow_settings_payload(tmp_path) -> None:
    body = r"""
const topDot = makeNode({ hidden: true });
const checkDot = makeNode({ hidden: true });
function pricingButton(dot) {
  const attributes = new Map();
  return makeNode({
    querySelector: () => dot,
    getAttribute: (name) => attributes.get(name) ?? null,
    setAttribute: (name, value) => attributes.set(name, value),
  });
}
const topButton = pricingButton(topDot);
const checkButton = pricingButton(checkDot);
root.querySelectorAll = (selector) => {
  if (selector === '[data-action="settings-open"]') return [topButton];
  if (selector === '[data-action="settings-fetch-prices"]') return [checkButton];
  return [];
};
payload = { settings: { pricing_sync: { unread_change_count: 2 } } };
settingsShellDomain.syncPricingUnreadIndicators(root);
assert.equal(topDot.hidden, false, "top HUD settings dot must appear for unread prices");
assert.equal(checkDot.hidden, false, "settings check button dot must appear");
assert.match(topButton.getAttribute("aria-label"), /2 项官方价格差异/);
assert.match(checkButton.getAttribute("aria-label"), /2 项未读差异/);

payload = { settings: { pricing_sync: { unread_change_count: 0 } } };
settingsShellDomain.syncPricingUnreadIndicators(root);
assert.equal(topDot.hidden, true, "top HUD settings dot must clear after acknowledgment");
assert.equal(checkDot.hidden, true, "settings check button dot must clear");
console.log("pricing unread indicators ok");
"""
    script_path = tmp_path / "pricing_unread_indicators.js"
    script_path.write_text("\n".join([_HOST_STUBS, SETTINGS_SHELL, body]), encoding="utf-8")
    completed = subprocess.run(
        ["node", str(script_path)], capture_output=True, text=True,
        encoding="utf-8", check=False,
    )
    assert completed.returncode == 0, f"{completed.stdout}\n{completed.stderr}"
    assert "pricing unread indicators ok" in completed.stdout


def test_new_provider_uses_latest_official_preview_before_settings_refresh(tmp_path) -> None:
    body = r"""
const version = "test";
const settingsCommandBindingName = "settingsCommand";
const commands = [];
ctx.bindings.available = () => true;
ctx.bindings.send = (_name, command) => { commands.push(command); return true; };

const fields = {
  base_url: makeNode({ value: "https://example.com/v1" }),
  api_key: makeNode({ value: "test-key" }),
  env_key: makeNode({ value: "TEST_PROVIDER_KEY" }),
  provider_id: makeNode({ value: "" }),
  source_provider: makeNode({ value: "" }),
};
let layer = null;
const dialog = makeNode({ appendChild: (node) => { layer = node; } });
document.createElement = () => makeNode({
  remove: () => { layer = null; },
  querySelector: (selector) => fields[selector.match(/data-provider-config-field="([^"]+)"/)?.[1]] || null,
});
document.querySelector = (selector) => {
  if (selector.endsWith(".codex-usage-hud-settings-dialog")) return dialog;
  if (selector.endsWith('[data-settings-confirm="true"]')) return layer;
  if (selector.endsWith('[data-provider-config-dialog="true"]')) return layer?.dataset.providerConfigDialog ? layer : null;
  return null;
};

const firstPrice = { model: "official-new", input: 1, output: 5 };
const latestPrices = [
  { model: "official-new", input: 2, cached_input: 0.2, cache_write: 2.5, output: 10, reasoning: 10 },
  { model: "official-old", input: 4, output: 20, catalog_status: "historical" },
];
const demoPrice = { model: "demo-model", input: 99, output: 100 };
payload = { settings: {
  app_provider: "demo",
  provider_order: ["demo"],
  provider_settings: { demo: { model_prices: { "demo-model": demoPrice } } },
  default_model_prices: { builtin: { model: "builtin", input: 1, output: 1 } },
  pricing_sync: {
    scope_provider: "demo",
    last_checked_at: "2026-01-01T00:00:00.000Z",
    official_prices: [firstPrice],
    pending_prices: [firstPrice],
  },
} };
settingsShellDomain.fetchPricesFromModal();
const request = commands.at(-1);
assert.equal(request.action, "fetchPricesPreview");
const warnings = ["ignored top-level fields: extra", "prices[0] ignored fields: currency", "A separate warning"];
settingsShellDomain.applySettingsCommandStatus({
  settingsCommandStatus: {
    action: request.action,
    requestId: request.requestId,
    message: "Fetched",
    pricingSync: {
      scope_provider: "demo",
      last_checked_at: "2026-01-02T00:00:00.000Z",
      official_prices: latestPrices,
    },
    pricingPreview: { changeCount: 0, prices: latestPrices, warnings },
  },
});
assert.match(layer.innerHTML, /官方模型价格/);
assert.doesNotMatch(layer.innerHTML, /ignored.*fields/);
assert.match(layer.innerHTML, /A separate warning/);
settingsShellDomain.applySettingsCommandStatus({
  settingsCommandStatus: {
    action: "pricingImportPreview", message: "Imported",
    pricingPreview: { prices: [demoPrice], warnings },
  },
});
assert.match(layer.innerHTML, /prices\[0\] ignored fields: currency/);

function openNewProvider(id, source, label) {
  fields.provider_id.value = id;
  fields.source_provider.value = source;
  settingsShellDomain.openProviderConfigDialog(id, { isNew: true });
  assert.match(layer.innerHTML, label);
  assert.doesNotMatch(layer.innerHTML, /<option value="demo" selected/);
  assert.equal(settingsShellDomain.applyProviderConfigDialog(), true);
  assert.equal(commands.at(-1).action, "savePricing");
  assert.equal(commands.at(-1).settings.pricing_sync, undefined);
  return commands.at(-1).settings.provider_settings[id].model_prices;
}

assert.deepEqual(openNewProvider("new-official", "", /最新官方模型价格（默认）/), {
  "official-new": { ...latestPrices[0], provider: "new-official" },
  "official-old": {
    model: "official-old", input: 4, cached_input: 0, cache_write: 0,
    output: 20, reasoning: 20, provider: "new-official",
  },
});
const copied = openNewProvider("new-copy", "demo", /最新官方模型价格（默认）/);
assert.deepEqual(Object.keys(copied), ["demo-model"]);
assert.equal(copied["demo-model"].input, 99);
assert.equal(copied["demo-model"].provider, "new-copy");
"""
    script_path = tmp_path / "new_provider_official_prices.js"
    script_path.write_text("\n".join([_HOST_STUBS, SETTINGS_SHELL, body]), encoding="utf-8")
    completed = subprocess.run(
        ["node", str(script_path)], capture_output=True, text=True,
        encoding="utf-8", check=False,
    )
    assert completed.returncode == 0, f"{completed.stdout}\n{completed.stderr}"


def test_weekly_missing_price_models_follow_provider_and_refresh_in_open_settings(tmp_path) -> None:
    body = r"""
payload = {
  model: "priced-model",
  activeSessionProvider: "new-provider",
  observedModels: ["priced-model"],
  observedModelsByProvider: {
    "old-provider": ["missing-1", "missing-2", "missing-3", "missing-4", "missing-5"],
    "new-provider": ["priced-model"],
  },
  settings: {
    app_provider: "new-provider",
    provider_order: ["new-provider", "old-provider"],
    provider_registry: { "new-provider": {}, "old-provider": {} },
    model_prices: {},
    provider_settings: {
      "new-provider": { model_prices: { "priced-model": { model: "priced-model", input: 1 } } },
      "old-provider": { model_prices: {} },
    },
  },
};
settingsShellDomain.renderSettingsModal("settings");
assert.match(modalHtml.value, /缺价 5/);
assert.equal(settingsShellDomain.detectedPriceModelsHtml(settingsProviderDraft.providers["new-provider"].settings), "");
settingsShellDomain.switchSettingsProvider("old-provider");
assert.match(editorHtml.value, /missing-1/);
assert.match(editorHtml.value, /missing-5/);
assert.match(editorHtml.value, /已跳过金额计算/);
assert.doesNotMatch(settingsShellDomain.detectedPriceModelsHtml(settingsProviderDraft.providers["old-provider"].settings), /data-model="priced-model"/);

// New sessions/pricing discoveries must update the notice without repainting edited price inputs.
const notice = makeNode();
const oldBadge = makeNode({ dataset: { missingPriceProvider: "old-provider" }, textContent: "缺价 5" });
root.querySelectorAll = (selector) => selector === '[data-missing-price-provider]' ? [oldBadge] : [];
const originalQuery = document.querySelector;
document.querySelector = (selector) => String(selector).includes('[data-detected-price-models="true"]')
  ? notice : originalQuery(selector);
payload.observedModelsByProvider["old-provider"].push("newly-discovered");
renders.editor = 0;
settingsShellDomain.applySettingsPayload(root, payload);
assert.match(notice.innerHTML, /newly-discovered/);
assert.equal(oldBadge.textContent, "缺价 6");
assert.equal(oldBadge.hidden, false);
assert.equal(renders.editor, 0);

// Provider-specific prices and wildcard model profiles suppress resolved notices.
payload.settings.provider_settings["old-provider"].model_prices = {
  wildcard: { model: "family", model_pattern: "missing-*", input: 1 },
  "newly-discovered": { model: "newly-discovered", input: 1 },
};
settingsShellDomain.applySettingsPayload(root, payload);
assert.equal(notice.innerHTML, "");
assert.equal(oldBadge.hidden, true);

// Current-session discovery still works before the weekly cache is warm.
settingsShellDomain.switchSettingsProvider("new-provider");
payload.model = "live-unpriced";
assert.match(settingsShellDomain.detectedPriceModelsHtml(settingsProviderDraft.providers["new-provider"].settings), /live-unpriced/);
console.log("weekly missing price models ok");
"""
    script_path = tmp_path / "weekly_missing_price_models.js"
    script_path.write_text("\n".join([_HOST_STUBS, SETTINGS_SHELL, body]), encoding="utf-8")
    completed = subprocess.run(
        ["node", str(script_path)], capture_output=True, text=True, encoding="utf-8", check=False
    )
    assert completed.returncode == 0, f"{completed.stdout}\n{completed.stderr}"
    assert "weekly missing price models ok" in completed.stdout
