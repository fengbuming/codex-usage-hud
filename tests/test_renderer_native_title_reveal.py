"""Focused behavior checks for the native-title hover interaction."""

from __future__ import annotations

import subprocess

import pytest

from codex_usage_hud.renderer_assets.kernel import TEXT as KERNEL
from codex_usage_hud.renderer_assets.layout_anchors import TEXT as ANCHORS
from codex_usage_hud.renderer_assets.layout_gestures import TEXT as GESTURES
from codex_usage_hud.renderer_assets.layout_observers import TEXT as OBSERVERS


HARNESS = r"""
const assert = require('node:assert/strict');
class EventProbe {
  constructor() { this.listeners = new Map(); }
  addEventListener(type, callback) {
    this.listeners.set(type, [...(this.listeners.get(type) || []), callback]);
  }
  removeEventListener(type, callback) {
    this.listeners.set(type, (this.listeners.get(type) || []).filter(x => x !== callback));
  }
  dispatch(type, event = {}) { for (const fn of this.listeners.get(type) || []) fn(event); }
}
global.window = new EventProbe();
global.document = new EventProbe();
let now = 0, nextId = 1;
const timers = new Map(), frames = new Map();
global.setTimeout = (fn, delay) => {
  const id = nextId++; timers.set(id, {fn, at: now + delay}); return id;
};
global.clearTimeout = id => timers.delete(id);
global.requestAnimationFrame = fn => { const id = nextId++; frames.set(id, fn); return id; };
global.cancelAnimationFrame = id => frames.delete(id);
function advance(ms) {
  now += ms;
  for (const [id, task] of [...timers]) {
    if (task.at <= now) { timers.delete(id); task.fn(); }
  }
}
function flushFrames() {
  const pending = [...frames.values()]; frames.clear(); pending.forEach(fn => fn());
}
global.ResizeObserver = class {
  constructor(fn) { this.callback = fn; this.nodes = []; }
  observe(node) { this.nodes.push(node); }
  disconnect() { this.nodes = []; }
};
const rect = (left, top, right, bottom) => ({left, top, right, bottom, width: right-left, height: bottom-top});
const rootId = 'hud', stateName = 'state';
global.innerWidth = 800; global.innerHeight = 600;
const normalize = text => String(text || '').trim();
const runtimeIsCurrent = () => true;
const visible = node => !!node && node.isConnected && node.shown;
const parent = {parentElement: null, getBoundingClientRect: () => rect(20, 10, 450, 35)};
let textRects = [rect(25, 14, 700, 31)];
const title = {
  isConnected: true, shown: true, textContent: 'A native title', parentElement: parent,
  getBoundingClientRect: () => rect(20, 10, 450, 35),
  closest: () => null, contains: () => false,
};
const textNode = {nodeValue: title.textContent, parentElement: title};
let panelRect = rect(120, 8, 430, 42);
const progress = {
  scrollWidth: 560,
  dataset: {},
  style: {removeProperty(name) { delete this[name]; }},
  querySelectorAll: () => [],
};
const panel = {
  isConnected: true, shown: true, dataset: {panel: 'top'},
  style: {left: '120px', width: '310px', right: 'auto'},
  getBoundingClientRect: () => panelRect,
  querySelector: selector => {
    if (selector === '.codex-usage-hud-settings-button') {
      return {getBoundingClientRect: () => rect(0, 0, 18, 18)};
    }
    if (selector === '.codex-usage-hud-collapsed') return {};
    if (selector === ".codex-usage-hud-left-controls") {
      return {getBoundingClientRect: () => rect(0, 0, 0, 18)};
    }
    if (selector === "[data-field='topCollapsedProgress']") return progress;
    return null;
  },
  removeAttribute: name => { if (name === 'data-native-title-reveal') delete panel.dataset.nativeTitleReveal; },
};
const header = {isConnected: true, shown: true, querySelectorAll: () => [title]};
function mountTitleMenu(right) {
  const menu = {
    isConnected: true, shown: true, textContent: title.textContent,
    parentElement: {...parent, getBoundingClientRect: () => rect(20, 10, 780, 35)},
    getBoundingClientRect: () => rect(20, 10, right, 35),
    matches: selector => selector.includes('aria-haspopup'),
    querySelectorAll: () => [title],
    contains: node => node === title,
  };
  title.parentElement = menu;
  title.closest = selector => selector.includes('aria-haspopup') ? menu : null;
  return menu;
}
let toolbarTitle = null;
const conversationHeaderElement = () => header;
global.getComputedStyle = () => ({display: 'block', visibility: 'visible', opacity: '1', overflowX: 'hidden', overflowY: 'hidden'});
let collapsedMeasureCount = 0, fitRequired = 0;
global.budgetDomain = {measureCollapsedProgressStrip: () => {
  if (panel.dataset.expanded !== 'true') collapsedMeasureCount++;
  return {required: 560, fitRequired: fitRequired || undefined};
}};
const contentFitRefreshes = [];
function refreshTopContentFit(options) { contentFitRefreshes.push(options); }
global.NodeFilter = {SHOW_TEXT: 4};
document.querySelector = selector => selector.includes('data-app-shell-focus-area') ? toolbarTitle : panel;
document.createTreeWalker = () => {
  let read = false; return {nextNode() { if (read) return null; read = true; return textNode; }};
};
document.createRange = () => ({selectNodeContents() {}, getClientRects: () => textRects});
let pointerX = 0, modal = false;
document.elementFromPoint = () => ({closest: () => (
  modal || (panel.dataset.nativeTitleReveal !== 'true' && pointerX >= 120 && pointerX < 430)
) ? {} : null});
function move(x, y = 20, extra = {}) {
  pointerX = x;
  document.dispatch('pointermove', {clientX: x, clientY: y, pointerType: 'mouse', buttons: 0, ...extra});
}
const revealed = () => panel.dataset.nativeTitleReveal === 'true';
const revealWidth = () => Number.parseFloat(panel.style.width);
const revealLeft = () => Number.parseFloat(panel.style.left);
"""


@pytest.mark.parametrize(
    "scenario",
    [
        """
        header.querySelectorAll = () => [];
        toolbarTitle = {isConnected: true, shown: true, querySelectorAll: () => [title]};
        move(40); advance(150); assert.equal(revealed(), true);
        move(600); advance(150); assert.equal(revealed(), false);
        assert.equal(panel.style.width, '310px');
        """,
        """
        toolbarTitle = {isConnected: true, shown: false, querySelectorAll: () => []};
        move(40); advance(150); assert.equal(revealed(), true);
        """,
        """
        toolbarTitle = {isConnected: true, shown: true, querySelectorAll: () => []};
        move(40); advance(150); assert.equal(revealed(), false);
        toolbarTitle.querySelectorAll = () => [title];
        invalidateNativeTitleReveal(); flushFrames(); advance(150);
        assert.equal(revealed(), true);
        """,
        """
        toolbarTitle = {isConnected: true, shown: true, querySelectorAll: () => [title, {...title}]};
        move(40); advance(150); assert.equal(revealed(), false);
        """,
        # A wide flex container is not evidence that a short title is covered.
        """
        textRects = [rect(25, 14, 90, 31)];
        move(40); advance(200);
        assert.equal(revealed(), false); assert.equal(timers.size, 0);
        """,
        """
        mountTitleMenu(363);
        textRects = [rect(25, 14, 344, 31)];
        assert.equal(collapsedTopCoversNativeTitle(panel), true);
        assert.equal(revealLeft(), 120);
        move(40); advance(150); assert.equal(revealed(), true);
        assert.equal(revealLeft(), 371);
        assert.equal(revealLeft() + revealWidth(), 430);
        move(356); advance(150); assert.equal(revealed(), true);
        move(600); advance(150); assert.equal(revealed(), false);
        assert.equal(revealLeft(), 120);
        assert.equal(revealWidth(), 310);
        """,
        """
        // Only the original chevron and its padding overlap the HUD.
        mountTitleMenu(153);
        textRects = [rect(25, 14, 115, 31)];
        assert.equal(collapsedTopCoversNativeTitle(panel), false);
        move(145); advance(200); assert.equal(revealed(), false);
        move(40); advance(150); assert.equal(revealed(), true);
        assert.ok(revealLeft() >= 161);
        move(145); advance(200); assert.equal(revealed(), true);
        document.dispatch('pointerdown', {target: title});
        assert.equal(revealed(), true);
        move(600); advance(150); assert.equal(revealed(), false);
        assert.equal(revealLeft(), 120);
        """,
        """
        // At the viewport limit, clear the HUD so the whole native button works.
        mountTitleMenu(435);
        panel.style.visibility = '';
        move(40); advance(150); assert.equal(revealed(), true);
        assert.equal(panel.style.visibility, 'hidden');
        move(425); advance(200); assert.equal(revealed(), true);
        move(600); advance(150); assert.equal(revealed(), false);
        assert.equal(panel.style.visibility, '');
        """,
        """
        mountTitleMenu(115);
        textRects = [rect(25, 14, 90, 31)];
        move(40); advance(200);
        assert.equal(revealed(), false); assert.equal(timers.size, 0);
        """,
        # Native clipping, rather than the intrinsic text width, is authoritative.
        """
        title.getBoundingClientRect = () => rect(20, 10, 110, 35);
        move(40); advance(200);
        assert.equal(revealed(), false);
        """,
        """
        assert.equal(collapsedTopCoversNativeTitle(panel), true);
        panel.dataset.expanded = 'true';
        assert.equal(collapsedTopCoversNativeTitle(panel), false);
        panel.dataset.expanded = 'false';
        panel.dataset.awaitingChrome = 'true';
        assert.equal(collapsedTopCoversNativeTitle(panel), false);
        delete panel.dataset.awaitingChrome;

        textRects = [rect(25, 14, 90, 31)];
        nativeTitleRevealObserver.callback();
        assert.equal(collapsedTopCoversNativeTitle(panel), false);
        flushFrames();
        assert.deepEqual(contentFitRefreshes, [{refreshProgress: false, fitGeometry: false}]);

        panelRect = rect(70, 8, 430, 42);
        document.dispatch('transitionend', {target: panel, propertyName: 'left'});
        assert.equal(collapsedTopCoversNativeTitle(panel), true);
        flushFrames();
        assert.equal(contentFitRefreshes.length, 2);
        """,
        """
        move(40); advance(149); assert.equal(revealed(), false);
        move(45); advance(1); assert.equal(revealed(), true);
        assert.ok(revealWidth() < 310); assert.ok(revealLeft() > 120);
        move(250); advance(500); assert.equal(revealed(), true);
        move(600); advance(100); move(250); advance(100);
        assert.equal(revealed(), true);
        move(600); advance(150); assert.equal(revealed(), false);
        assert.equal(panel.style.width, '310px'); assert.equal(panel.style.left, '120px');
        move(250); advance(200); assert.equal(revealed(), false);
        """,
        """
        panelRect = rect(120, 8, 941, 42);
        panel.style.width = '821px';
        textRects = [rect(25, 14, 200, 31)];
        move(40); advance(150); assert.equal(revealed(), true);
        assert.equal(panel.style.left, '363px');
        assert.equal(panel.style.width, '578px');
        assert.equal(363 + 578, 941);
        """,
        """
        panel.dataset.expanded = 'true';
        panelRect = rect(120, 8, 941, 42);
        panel.style.width = '821px';
        progress.dataset.overflow = 'true';
        progress.dataset.overflowAvailable = '180';
        progress.dataset.layoutSignature = '560,560,560|1000';
        textRects = [rect(25, 14, 200, 31)];
        move(40); advance(150); assert.equal(revealed(), true);
        assert.equal(panel.style.left, '363px');
        assert.equal(panel.style.width, '578px');
        assert.equal(panel.dataset.expanded, 'true');
        assert.ok(collapsedMeasureCount > 0);
        move(600); advance(150);
        assert.equal(revealed(), false);
        assert.equal(panel.style.left, '120px');
        assert.equal(panel.style.width, '821px');
        assert.equal(panel.dataset.expanded, 'true');
        assert.equal(progress.dataset.overflow, undefined);
        assert.equal(progress.dataset.overflowAvailable, undefined);
        assert.equal(progress.dataset.layoutSignature, undefined);
        assert.equal(contentFitRefreshes.length, 0, JSON.stringify(contentFitRefreshes));
        advance(259); assert.equal(contentFitRefreshes.length, 0, JSON.stringify(contentFitRefreshes));
        advance(1);
        assert.equal(contentFitRefreshes.at(-1).forceCollapsed, true);
        """,
        """
        move(40); advance(100); move(600); advance(100);
        assert.equal(revealed(), false); assert.equal(timers.size, 0);
        move(40, 20, {buttons: 1}); advance(200); assert.equal(revealed(), false);
        move(40, 20, {pointerType: 'touch'}); advance(200); assert.equal(revealed(), false);
        move(40); title.isConnected = false; advance(150); assert.equal(revealed(), false);
        """,
        """
        move(40); advance(150); assert.equal(revealed(), true);
        textRects = [rect(25, 14, 90, 31)]; invalidateNativeTitleReveal(); flushFrames();
        advance(100); assert.equal(contentFitRefreshes.length, 0);
        textRects = [rect(25, 14, 700, 31)]; invalidateNativeTitleReveal(); flushFrames();
        advance(160); assert.equal(contentFitRefreshes.length, 0);
        assert.equal(revealed(), true);
        """,
        """
        move(40); advance(150); assert.equal(revealed(), true);
        modal = true; move(40); advance(150); assert.equal(revealed(), false);
        modal = false; move(40); advance(150);
        window.dispatch('blur'); assert.equal(revealed(), false);
        move(40); advance(150); document.dispatch('pointerout', {relatedTarget: null});
        assert.equal(revealed(), false);
        move(40); advance(150); document.dispatch('pointerdown');
        assert.equal(revealed(), false);
        move(40); advance(150); document.hidden = true; document.dispatch('visibilitychange');
        assert.equal(revealed(), false);
        """,
        """
        move(40); advance(150); assert.equal(revealed(), true);
        textRects = [rect(25, 14, 90, 31)]; invalidateNativeTitleReveal(); flushFrames();
        advance(200); assert.equal(revealed(), false);
        textRects = [rect(25, 14, 700, 31)]; invalidateNativeTitleReveal(); flushFrames();
        advance(150); assert.equal(revealed(), true);
        resetNativeTitleReveal(); advance(200); assert.equal(revealed(), false);
        move(40); assert.equal(timers.size, 2);
        ctx.teardown.run(); advance(200); assert.equal(revealed(), false);
        assert.equal(timers.size, 0); assert.equal(frames.size, 0);
        assert.equal(document.listeners.get('pointermove').length, 0);
        assert.equal(nativeTitleRevealObserver.nodes.length, 0);
        """,
        """
        // Reveal should use the equal-tail-column fit width used by the
        // automatic collapsed layout, rather than the unequal intrinsic sum.
        fitRequired = 700;
        panelRect = rect(120, 8, 941, 42);
        panel.style.width = '821px';
        textRects = [rect(25, 14, 200, 31)];
        move(40); advance(150); assert.equal(revealed(), true);
        assert.equal(panel.style.left, '223px');
        assert.equal(panel.style.width, '718px');
        move(600); advance(150); assert.equal(revealed(), false);
        """,
    ],
    ids=["toolbar-title", "hidden-toolbar-fallback", "toolbar-title-replacement", "ambiguous-toolbar", "short-title", "long-title-and-chevron", "chevron-only-overlap", "no-room-beside-menu", "uncovered-menu", "native-clipping", "content-fit-overlap", "hover-and-restore", "content-fit-right-anchor", "expanded-content-fit-right-anchor", "cancel-and-drag", "restore-remeasure-cancel", "overlays-and-focus", "invalidation-and-teardown", "fit-width-matches-collapsed-layout"],
)
def test_native_title_reveal_behavior(scenario: str) -> None:
    controller = GESTURES[GESTURES.index("      let nativeTitleRevealGeometry;"):]
    title_helpers = ANCHORS[
        ANCHORS.index("      function headerNativeTitleElement"):
        ANCHORS.index("      function headerTitleTextBounds")
    ]
    script = HARNESS + KERNEL + title_helpers + controller + """
    installNativeTitleReveal();
    ctx.teardown.add('native-title-test', resetNativeTitleReveal);
    """ + scenario
    subprocess.run(
        ["node", "--input-type=commonjs", "-"],
        input=script,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
        timeout=10,
    )


def test_toolbar_mutations_invalidate_reveal_without_reflowing_anchor() -> None:
    functions = OBSERVERS[
        OBSERVERS.index("      function layoutMutationTouchesTextInput"):
        OBSERVERS.index("      let observedTitleToolbarNode")
    ]
    script = r"""
const assert = require('node:assert/strict');
const document = {hidden: false};
const rootId = 'hud';
const runtimeIsCurrent = () => true, ctx = {lifecycle: {active: () => true}};
const cachedHeaderNode = null, cachedComposerNode = null;
const elementFromMutationNode = node => node.nodeType === 1 ? node : node.parentElement;
let invalidations = 0;
const invalidateNativeTitleReveal = () => invalidations++;
const getPanelState = () => ({manual: false});
const headerScopeSelector = () => 'header.app-header-tint';
const invalidateHeaderAnchor = () => { throw Error('toolbar must not reflow anchor'); };
const normalize = value => String(value || '').trim();
const toolbar = {nodeType: 1, closest: selector => selector === '[data-app-shell-focus-area="main"][role="toolbar"]' ? toolbar : null};
const title = {
  nodeType: 1,
  closest: selector => selector.includes('role="toolbar"') || selector.includes('data-app-shell-titlebar-content') ? toolbar : null,
  matches: () => false,
};
const hud = {nodeType: 1, closest: selector => selector === '#hud' ? hud : null};
const unrelated = {nodeType: 1, closest: () => null};
""" + functions + r"""
handleLayoutMutations([{target: {nodeType: 3, parentElement: title}}]);
assert.equal(invalidations, 1);
handleLayoutMutations([{target: toolbar, removedNodes: [title]}]);
assert.equal(invalidations, 2);
handleLayoutMutations([{target: toolbar, addedNodes: [title]}]);
assert.equal(invalidations, 3);
handleLayoutMutations([{target: hud}, {target: unrelated}, {target: toolbar}]);
assert.equal(invalidations, 3);
"""
    result = subprocess.run(
        ["node", "--input-type=commonjs", "-"], input=script,
        text=True, encoding="utf-8", capture_output=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
