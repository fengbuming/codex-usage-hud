"""Execute the menubar request-proxy toggle without a real Codex process."""

import subprocess

from codex_usage_hud.renderer_assets.settings_shell import TEXT


def run_js(script):
    result = subprocess.run(
        ["node", "-"], input=script, text=True, capture_output=True,
        encoding="utf-8", timeout=10,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_provider_label_drops_prefix_and_marks_proxy_state():
    start = TEXT.index("      function codexCliQuickLaunchProviderLabelState()")
    end = TEXT.index("      function syncCodexCliQuickLaunchMenu()", start)
    run_js(r"""
const assert = require('node:assert/strict');
let active = '', gateway = false, writes = 0;
const settings = () => ({default_provider: 'alpha', provider_gateway: {active: gateway}});
const codexProviderSwitchMenuState = {pendingProvider: '', toggle: null};
function codexProviderSwitchSessionContext() { return {provider: active}; }
function hudSettingsFromPayload() { return settings(); }
function providerDisplayName(_s, p) { return p.toUpperCase(); }
function escapeHtml(x) { return String(x); }
function closeCodexProviderSwitchMenu() {}
const label = {dataset: {}, parentElement: null, previousElementSibling: null,
  setAttribute(name, value) { this[name] = value; }, set innerHTML(v) { writes++; this.html = v; }};
const menubar = {querySelector(selector) { return selector.includes('cli-provider-label') ? label : null; }};
const toggle = {insertAdjacentElement() {}};
label.parentElement = menubar; label.previousElementSibling = toggle;
""" + TEXT[start:end] + r"""
let state = codexCliQuickLaunchProviderLabelState();
assert.equal(state.text, 'ALPHA');
assert.equal(state.suffix, '默认');
assert.equal(state.gateway, false);
syncCodexCliQuickLaunchProviderLabel(menubar, toggle);
assert.equal(label.dataset.gateway, 'false');
assert(!label.html.includes('供应商'));
assert(label.html.includes('默认'));
const before = writes;
syncCodexCliQuickLaunchProviderLabel(menubar, toggle);
assert.equal(writes, before, 'steady state must not write the DOM');
gateway = true; active = 'beta';
state = codexCliQuickLaunchProviderLabelState();
assert.equal(state.text, 'BETA');
assert.equal(state.suffix, '');
assert.equal(state.mismatch, true);
assert.match(state.title, /HUD 请求代理已开启/);
syncCodexCliQuickLaunchProviderLabel(menubar, toggle);
assert.equal(label.dataset.gateway, 'true');
assert.equal(label.dataset.mismatch, 'true');
""")


def test_provider_menu_renders_proxy_switch_row_first():
    start = TEXT.index("      function renderCodexProviderSwitchMenu()")
    end = TEXT.index("      function closeCodexProviderSwitchMenu()", start)
    run_js(r"""
const assert = require('node:assert/strict');
let gateway = false, masking = false;
const surface = {dataset: {}, style: {}, isConnected: true, scrollWidth: 200, setAttribute() {}};
const label = {isConnected: true, dataset: {}, setAttribute() {},
  getBoundingClientRect() { return {left: 10, bottom: 30}; }};
const codexProviderSwitchMenuState = {toggle: label, surface};
const innerWidth = 1200, innerHeight = 800;
function hudSettingsFromPayload() {
  return {default_provider: 'alpha', provider_gateway: {active: gateway, privacy_masking: {enabled: masking}}};
}
function settingsProviderNames() { return ['alpha', 'beta']; }
function codexProviderSwitchSessionContext() { return {provider: ''}; }
function providerDisplayName(_s, p) { return p; }
function escapeHtml(x) { return String(x); }
function closeCodexProviderSwitchMenu() { throw new Error('must stay open'); }
""" + TEXT[start:end] + r"""
renderCodexProviderSwitchMenu();
const off = surface.innerHTML;
assert(off.indexOf('data-codex-usage-hud-provider-gateway-toggle') < off.indexOf('data-provider="alpha"'));
assert(off.includes('role="menuitemcheckbox"'));
assert(off.includes('aria-checked="false"'));
assert(off.includes('已关闭 · 直连供应商'));
assert(off.includes('data-codex-provider-privacy="true"'));
assert(off.includes('需启用代理'));
gateway = true;
masking = true;
renderCodexProviderSwitchMenu();
assert(surface.innerHTML.includes('aria-checked="true"'));
assert(surface.innerHTML.includes('已开启 · HUD 统一转发'));
assert.match(surface.innerHTML, /data-codex-provider-privacy="true"\s+data-enabled="true"/);
""")


def test_proxy_dialog_confirms_waits_for_ack_and_keeps_failures_visible():
    start = TEXT.index("      function closeCodexProviderGatewayDialog(")
    end = TEXT.index("      function closeCodexProviderMigrateDialog()", start)
    run_js(r"""
const assert = require('node:assert/strict');
const commands = [], feedback = [], appended = [];
let release, reject, synced = 0, refreshed = 0, dirty = false;
const payloadSettings = {default_provider: 'codex_hud', provider_gateway: {active: true}, provider_gateway_enabled: true};
const codexProviderGatewayDialogState = {layer: null, busy: false};
const codexProviderSwitchMenuState = {pendingRequestId: '', open: false};
const controls = [{disabled: false}, {disabled: false}];
const status = {dataset: {}, hidden: true, textContent: ''};
const exitProvider = {value: 'beta'};
function makeLayer() {
  return {dataset: {}, listeners: [], innerHTML: '', removed: false,
    setAttribute() {}, addEventListener(type, fn) { this.listeners.push(fn); },
    remove() { this.removed = true; },
    querySelector(selector) {
      if (selector.includes('gateway-status')) return status;
      if (selector.includes('provider-exit-selection')) return exitProvider;
      if (selector.includes('gateway-confirm')) return {focus() {}};
      return null;
    },
    querySelectorAll() { return controls; }};
}
const document = {createElement: makeLayer, body: {appendChild(node) { appended.push(node); }}};
function ensureCodexCliQuickLaunchMenuStyle() {}
function hudManagementDraftsPending() { return dirty; }
function hudSettingsFromPayload() { return payloadSettings; }
function currentPayload() { return {settings: payloadSettings}; }
function hudDirectProviderSelection() { return '<select data-provider-exit-selection="true"></select>'; }
function providerDisplayName(_s, p) { return p; }
function showDefaultProviderSwitchFeedback(message, failed, completed) { feedback.push({message, failed, completed}); }
function codexGatewayCommand(command) { commands.push(command); return new Promise((a, b) => { release = a; reject = b; }); }
function syncCodexCliQuickLaunchMenu() { synced++; }
function renderCodexProviderSwitchMenu() {}
function refreshCodexProviderRuntime() { refreshed++; return Promise.resolve(); }
""" + TEXT[start:end] + r"""
(async () => {
  dirty = true;
  assert.equal(openCodexProviderGatewayDialog(), false);
  assert.match(feedback.at(-1).message, /未保存/);
  dirty = false;
  codexProviderSwitchMenuState.pendingRequestId = 'busy';
  assert.equal(openCodexProviderGatewayDialog(), false);
  codexProviderSwitchMenuState.pendingRequestId = '';

  assert(openCodexProviderGatewayDialog());
  const layer = codexProviderGatewayDialogState.layer;
  assert(layer.innerHTML.includes('data-enabled="false"'));
  assert(layer.innerHTML.includes('data-provider-exit-selection'));
  assert.equal(commands.length, 0, 'opening must not change the proxy');

  let pending = toggleCodexProviderGateway(false);
  assert.deepEqual(commands[0], {action: 'providerGatewayToggle', enabled: false, provider: 'beta'});
  assert(controls.every(node => node.disabled));
  closeCodexProviderGatewayDialog();
  assert.equal(layer.removed, false, 'busy dialog cannot be dismissed');
  await toggleCodexProviderGateway(false);
  assert.equal(commands.length, 1, 'no duplicate submission');
  reject(new Error('write denied')); await pending;
  assert.equal(codexProviderGatewayDialogState.layer, layer);
  assert.match(status.textContent, /write denied/);
  assert.equal(status.dataset.kind, 'error');
  assert(controls.every(node => !node.disabled));
  assert.equal(payloadSettings.provider_gateway.active, true);

  pending = toggleCodexProviderGateway(false);
  release({enabled: false, gateway: false, providerId: 'beta'}); await pending;
  assert.equal(layer.removed, true);
  assert.equal(codexProviderGatewayDialogState.layer, null);
  assert.equal(payloadSettings.provider_gateway.active, false);
  assert.equal(payloadSettings.provider_gateway_enabled, false);
  assert.equal(payloadSettings.default_provider, 'beta');
  assert.equal(synced, 1); assert.equal(refreshed, 1);
  assert.equal(feedback.at(-1).completed, true);
  assert.match(feedback.at(-1).message, /直连「beta」/);

  assert(openCodexProviderGatewayDialog());
  const enableLayer = codexProviderGatewayDialogState.layer;
  assert(enableLayer.innerHTML.includes('data-enabled="true"'));
  assert(!enableLayer.innerHTML.includes('data-provider-exit-selection'));
  pending = toggleCodexProviderGateway(true);
  assert.equal(commands.at(-1).enabled, true);
  release({enabled: true, gateway: true}); await pending;
  assert.equal(payloadSettings.provider_gateway.active, true);
  assert.match(feedback.at(-1).message, /已开启/);
})().catch(error => { console.error(error); process.exitCode = 1; });
""")


def test_menu_click_routes_proxy_row_to_dialog():
    start = TEXT.index("      function handleCodexCliQuickLaunchMenuClick(event)")
    end = TEXT.index("      function codexCliQuickLaunchProviderLabelState()", start)
    run_js(r"""
const assert = require('node:assert/strict');
let opened = 0, privacy = 0, closed = 0, selectorKey = 'provider-gateway-toggle';
const row = {dataset: {}};
const codexCliQuickLaunchMenuState = {};
const codexProviderSwitchMenuState = {surface: {contains(node) { return node === row; }}};
const event = {preventDefault() {}, stopPropagation() {},
  target: {closest(selector) { return selector.includes(selectorKey) ? row : null; }}};
function codexCliQuickLaunchLayer() { return null; }
function closeCodexProviderSwitchMenu() { closed++; }
function openCodexProviderGatewayDialog() { opened++; }
function openCodexProviderPrivacyDialog() { privacy++; }
""" + TEXT[start:end] + r"""
handleCodexCliQuickLaunchMenuClick(event);
assert.equal(opened, 1);
assert.equal(closed, 1);
selectorKey = 'data-codex-provider-privacy';
handleCodexCliQuickLaunchMenuClick(event);
assert.equal(privacy, 1);
assert.equal(opened, 1);
assert.equal(closed, 2);
""")


def test_privacy_master_saves_immediately_and_keeps_preview_and_rules_separate():
    start = TEXT.index("      function closeCodexProviderGatewayDialog(")
    end = TEXT.index("      function openCodexProviderGatewayDialog(", start)
    run_js(r"""
const assert = require('node:assert/strict');
const commands = [];
const codexProviderGatewayDialogState = {layer: null, busy: false};
const settings = {provider_gateway: {active: true}};
let resolveWrite, rejectWrite, returnToPrivacy;
function makeNode() {
  return {dataset: {}, handlers: {}, attributes: {}, value: '', hidden: false,
    addEventListener(name, fn) { this.handlers[name] = fn; }, focus() {},
    setAttribute(name, value) { this.attributes[name] = value; },
    getAttribute(name) { return this.attributes[name]; }};
}
const switches = ['secrets_enabled', 'personal', 'ignore_case', 'block_attachments'].map(name => {
  const node = makeNode();
  node.dataset.privacyRule = name;
  return node;
});
const controls = Object.fromEntries(
  ['[data-privacy-master]', '[data-privacy-main]', '[data-privacy-state]', '[data-privacy-save]',
   '[data-privacy-preview]', '[data-privacy-result]', '[data-privacy-example]', '[data-privacy-dismiss]',
   '[data-privacy-preview-status]', '[data-privacy-rules-status]', '[data-privacy-sample]',
   '[data-privacy-activate-gateway]', '#codex-hud-privacy-terms',
   '[data-codex-provider-gateway-status="true"]'].map(name => [name, makeNode()]));
const layer = Object.assign(makeNode(), {
  remove() { this.isConnected = false; },
  querySelector(name) { return controls[name]; },
  querySelectorAll() { return switches; }
});
const document = {createElement() { return layer; }, body: {appendChild(node) { node.isConnected = true; }}};
function ensureCodexCliQuickLaunchMenuStyle() {}
function hudSettingsFromPayload() { return settings; }
function currentPayload() { return {settings}; }
function openCodexProviderGatewayDialog(options) { returnToPrivacy = options.returnToPrivacy; }
async function codexGatewayCommand(command) {
  commands.push(command);
  if (command.action === 'privacyMaskingRead') return {terms: '', enabled: false, secrets_enabled: false, personal: false, ignore_case: false, block_attachments: false};
  if (command.action === 'privacyMaskingPreview') return {text: '【已脱敏 1】', hitCount: 1};
  return new Promise((resolve, reject) => { resolveWrite = resolve; rejectWrite = reject; });
}
""" + TEXT[start:end] + r"""
(async () => {
  const master = controls['[data-privacy-master]'];
  const status = controls['[data-privacy-state]'];
  const terms = controls['#codex-hud-privacy-terms'];
  const save = controls['[data-privacy-save]'];
  await openCodexProviderPrivacyDialog();
  assert.match(layer.innerHTML, /data-privacy-master role="switch"/);
  assert.match(layer.innerHTML, /每行一个，也可以用逗号分隔/);
  assert.match(layer.innerHTML, /拦截未经检查的附件/);
  assert.equal(master.disabled, false);
  assert.equal(master.getAttribute('aria-checked'), 'false');
  assert.match(status.textContent, /已关闭 · 开启后保护密码与密钥/);
  let write = master.handlers.click();
  assert.equal(commands[1].enabled, true);
  assert.equal(commands[1].secrets_enabled, true);
  assert.equal(commands[1].personal, false);
  assert.equal(master.disabled, true);
  assert.equal(master.getAttribute('aria-checked'), 'false');
  rejectWrite(new Error('代理需要升级'));
  await write;
  assert.equal(master.disabled, false);
  assert.match(controls['[data-codex-provider-gateway-status="true"]'].textContent, /代理需要升级/);
  write = master.handlers.click();
  resolveWrite({enabled: true});
  await write;
  assert.equal(master.getAttribute('aria-checked'), 'true');
  assert.match(status.textContent, /已开启 · 保护密码与密钥/);
  assert.equal(layer.isConnected, true);

  controls['[data-privacy-example]'].handlers.click();
  terms.value = 'NIGHTJAR';
  terms.handlers.input();
  switches[2].handlers.click();
  await controls['[data-privacy-preview]'].handlers.click();
  assert.equal(commands.at(-1).action, 'privacyMaskingPreview');
  assert.equal(commands.at(-1).terms, 'NIGHTJAR');
  assert.equal(commands.at(-1).ignore_case, true);
  assert.match(commands.at(-1).text, /Nightjar/);
  assert.equal(controls['[data-privacy-result]'].textContent, '【已脱敏 1】');
  write = master.handlers.click();
  assert.equal(commands.at(-1).enabled, false);
  assert(!('terms' in commands.at(-1)), 'switching off must not commit the draft');
  resolveWrite({enabled: false});
  await write;
  assert.equal(terms.value, 'NIGHTJAR');
  assert.equal(master.getAttribute('aria-checked'), 'false');
  switches[3].handlers.click();
  write = save.handlers.click();
  assert.equal(commands.at(-1).terms, 'NIGHTJAR');
  assert.equal(commands.at(-1).block_attachments, true);
  assert(!('text' in commands.at(-1)));
  resolveWrite({enabled: false, termCount: 1});
  await write;
  assert.equal(save.disabled, true);
  assert.equal(settings.provider_gateway.privacy_masking.termCount, 1);

  settings.provider_gateway.active = false;
  await openCodexProviderPrivacyDialog();
  assert.equal(master.disabled, true);
  assert.match(status.textContent, /需要先开启 HUD 请求代理/);
  assert.match(layer.innerHTML, /开启 HUD 请求代理…/);
  controls['[data-privacy-activate-gateway]'].handlers.click();
  assert.equal(returnToPrivacy, true);
})().catch(error => { console.error(error); process.exitCode = 1; });
""")
