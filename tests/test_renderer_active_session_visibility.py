"""Exercise provider identity from the conversation, route, and visible sidebar."""

import subprocess

from codex_usage_hud.renderer_assets.active_session import TEXT as ACTIVE
from codex_usage_hud.renderer_assets.fragment_01 import SHARED_HEAD
from codex_usage_hud.renderer_assets.settings_shell import TEXT as SETTINGS


def test_hidden_selected_sidebar_cannot_override_current_session_provider():
    visible = SHARED_HEAD[SHARED_HEAD.index("  const visible ="):
                          SHARED_HEAD.index("  const cssEscape =")]
    rows = ACTIVE[ACTIVE.index("      function activeSessionRows()"):
                  ACTIVE.index("      function activeSessionHomeLooksNewSession()")]
    read = ACTIVE[ACTIVE.index("      function readActiveSessionRef()"):
                  ACTIVE.index("      function activeSessionContainer()")]
    container = ACTIVE[ACTIVE.index("      function activeSessionContainer()"):
                       ACTIVE.index("      function postActiveSession(")]
    program = r'''
const assert = require('node:assert/strict');
class Element {
  constructor(id, list, options = {}) {
    Object.assign(this, {id, list, isConnected:true, width:212, height:30,
                         display:'block', visibility:'visible', selected:true}, options);
  }
  getBoundingClientRect() { return {width:this.width, height:this.height}; }
  closest(selector) { return selector === "[role='list']" ? this.list : null; }
}
const getComputedStyle = node => ({display:node.display, visibility:node.visibility, opacity:'1'});
const hiddenList = {querySelectorAll:()=>[stale]};
const currentList = {querySelectorAll:()=>[stale, current]};
const stale = new Element('weekly', hiddenList, {width:0, height:0});
const current = new Element('image', currentList);
const all = [stale, current];
const document = {querySelectorAll:()=>all, querySelector:()=>null};
const activeSessionIdentitySelector = 'identity';
const activeSessionRowSelector = 'row';
const activeSessionTitleSelector = 'title';
const activeSessionFirstOutsideHud = ()=>null;
const activeSessionNodeOwnedByHud = ()=>false;
const activeSessionRowSelected = node=>node.selected;
const activeSessionRowLooksThread = ()=>true;
const activeSessionRefFromRow = row=>({sessionId:row.id, title:row.id});
const activeSessionRowMatchesLocation = ()=>false;
const activeSessionHomeLooksNewSession = ()=>false;
const activeSessionHeaderTitleText = ()=>'image';
const activeSessionHeaderLooksNewSession = ()=>false;
const activeSessionTitleIsNewSession = ()=>false;
const activeSessionLocationId = ()=>'';
const activeSessionRouteId = ()=>'';
const activeSessionComposerIds = ()=>new Set();
const activeSessionComposerDraftText = ()=>'';
const cleanActiveSessionTitle = value=>value;
const location = {href:'app://-/index.html'};
''' + visible + rows + read + container + r'''
const providers = {weekly:'company', image:'aiapi'};
// The stale selected row precedes the visible selected row, exactly as in
// retained desktop sidebars. Exercise both list selection and row discovery.
for (const hidden of [
  {width:0, height:0},
  {display:'none'},
  {visibility:'hidden'},
  {isConnected:false},
]) {
  Object.assign(stale, {width:212,height:30,display:'block',visibility:'visible',isConnected:true}, hidden);
  assert.equal(activeSessionContainer(), currentList);
  assert.deepEqual(activeSessionRows(), [current]);
  assert.equal(providers[readActiveSessionRef().sessionId], 'aiapi');
}
// Scrolled rows still have geometry and may own a selected pinned/recent list.
stale.isConnected = true;
stale.selected = false;
current.getBoundingClientRect = ()=>({width:212,height:30,top:-500,bottom:-470});
assert.equal(activeSessionContainer(), currentList);
assert.equal(readActiveSessionRef().sessionId, 'image');
// With all sidebar trees hidden, use the visible header instead of claiming
// the stale session and therefore its supplier.
stale.width = current.width = 0;
stale.height = current.height = 0;
current.getBoundingClientRect = ()=>({width:0,height:0});
assert.deepEqual(activeSessionRows(), []);
const ref = readActiveSessionRef();
assert.equal(ref.sessionId, '');
assert.equal(ref.title, 'image');
assert.equal(ref.matchedBy, 'header-title');
'''
    result = subprocess.run(
        ["node", "-"], input=program, text=True, encoding="utf-8",
        capture_output=True, timeout=10,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_current_provider_uses_native_conversation_without_sidebar_click():
    factory = ACTIVE.split("  const activeSessionDomain = ctx.domains.register(", 1)[0]
    context = SETTINGS[SETTINGS.index("      function codexProviderSwitchSessionContext()"):
                       SETTINGS.index("      function handleCodexCliQuickLaunchMenuClick(")]
    label = SETTINGS[SETTINGS.index("      function codexCliQuickLaunchProviderLabelState()"):
                     SETTINGS.index("      function syncCodexCliQuickLaunchProviderLabel(")]
    program = r'''
const assert = require('node:assert/strict');
const id = '01a13d77-c017-70d0-be2f-3eb52994aef6';
const other = '01a13e15-8efa-7940-9e44-6f76144de771';
const window = {};
const location = {href:'app://-/index.html', pathname:'/index.html', search:'', hash:''};
const rootId = 'hud';
const normalize = value => String(value || '').trim();
const visible = node => !!node?.rendered;
const getComputedStyle = node => ({display:node.display || 'block'});
const composerScope = {};
const composerElement = () => ({parentElement:composerScope});
let markers = [], hero = null, payload = {sessionId:id, activeSessionProvider:'alpha'};
const headTitle = {rendered:true, textContent:'Existing conversation'};
const header = {rendered:true, querySelectorAll:()=>[headTitle]};
const conversationHeaderElement = () => header;
const document = {
  getElementById() {return null;},
  querySelector() {return null;},
  querySelectorAll(selector) {
    if (selector === '[data-above-composer-conversation-id]') return markers;
    if (selector === 'div.heading-xl[data-feature="game-source"]') return hero ? [hero] : [];
    if (selector.startsWith('textarea,')) return hero ? [hero] : [];
    return [];
  },
};
const activeSessionObserverName = 'observer';
const observed = new Map();
class MutationObserver {
  constructor(callback) {this.callback = callback;}
  observe(node, options) {observed.set(node, options);}
}
const currentPayload = () => payload;
const hudSettingsFromPayload = () => ({default_provider:'default'});
const providerDisplayName = (_, provider) => provider;
const codexProviderSwitchMenuState = {};
function marker(value, {hidden=false, rendered=true, hud=false, contents=false, emptyPortal=false} = {}) {
  const composerRoot = {checkVisibility:()=>rendered};
  return {
    display:emptyPortal ? 'none' : contents ? 'contents' : 'block',
    parentElement:{checkVisibility:()=>rendered},
    closest(selector) {
      if (selector === '[data-codex-composer-root]') return emptyPortal ? composerRoot : null;
      return (selector === '#hud' ? hud : hidden) ? this : null;
    },
    checkVisibility:()=>rendered && !emptyPortal, getAttribute:()=>value,
  };
}
''' + factory + context + label + r'''
const {readActiveSessionRef, refreshActiveSessionObserver} = createActiveSessionDomain({
  observers:{clear(){}, set:(_, observer)=>observer},
}, {});

// Desktop can keep the URL at index.html and omit the conversation sidebar.
markers = [marker(other, {hidden:true}), marker(other, {rendered:false}),
  marker(other, {hud:true}), marker('client-new-thread:temporary'),
  marker(id.toUpperCase(), {contents:true}), marker(id)];
assert.equal(readActiveSessionRef().matchedBy, 'composer');
assert.equal(readActiveSessionRef().sessionId, id);
assert.equal(codexCliQuickLaunchProviderLabelState().provider, 'alpha');
assert.equal(refreshActiveSessionObserver(), true);
assert.equal(observed.get(composerScope).childList, true);
assert(observed.get(composerScope).attributeFilter.includes('data-above-composer-conversation-id'));

markers = [marker(other, {emptyPortal:true, rendered:false}), marker(id, {emptyPortal:true})];
assert.equal(readActiveSessionRef().matchedBy, 'composer');
assert.equal(codexCliQuickLaunchProviderLabelState().provider, 'alpha');

// A route change can precede the composer commit. Keep the old provider out
// of the menu until both agree and the snapshot has caught up.
location.hash = `#/local/${other}?hostId=local`;
assert.equal(readActiveSessionRef().pendingSession, true);
assert.equal(readActiveSessionRef().sessionId, '');
assert.equal(codexCliQuickLaunchProviderLabelState().provider, '');
markers = [marker(other)];
assert.equal(readActiveSessionRef().sessionId, other);
assert.equal(codexCliQuickLaunchProviderLabelState().provider, '');
payload = {sessionId:other, activeSessionProvider:'beta'};
assert.equal(codexCliQuickLaunchProviderLabelState().provider, 'beta');

// Route-only views still have a precise identity without a composer.
markers = [];
assert.equal(readActiveSessionRef().matchedBy, 'route');
assert.equal(codexCliQuickLaunchProviderLabelState().provider, 'beta');
location.hash = '';
location.pathname = `/local/${other}`;
assert.equal(readActiveSessionRef().sessionId, other);

location.pathname = '/index.html';
markers = [marker(id), marker(other)];
assert.equal(readActiveSessionRef().pendingSession, true);
assert.equal(codexCliQuickLaunchProviderLabelState().provider, '');
hero = {rendered:true, closest:()=>null,
  getBoundingClientRect:()=>({width:200,height:28,left:260,top:180,bottom:208})};
globalThis.innerHeight = 600;
assert.equal(readActiveSessionRef().newSession, true);
assert.equal(codexCliQuickLaunchProviderLabelState().suffix, '默认');
'''
    result = subprocess.run(
        ["node", "-"], input=program, text=True, encoding="utf-8",
        capture_output=True, timeout=10,
    )
    assert result.returncode == 0, result.stdout + result.stderr
