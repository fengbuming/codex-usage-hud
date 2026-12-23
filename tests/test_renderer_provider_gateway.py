"""Execute gateway menu/resume/exit code without a real Codex process."""

import json
import subprocess

import pytest

from codex_usage_hud.renderer_assets.settings_shell import TEXT


def run_js(script):
    result = subprocess.run(["node", "-"], input=script, text=True, capture_output=True, encoding="utf-8", timeout=10)
    assert result.returncode == 0, result.stdout + result.stderr


def test_gateway_commands_leave_read_only_rpc_stub_untouched_and_dispose():
    start = TEXT.index("      const gatewayCommandRequests = new Map();")
    end = TEXT.index("      function codexCliLaunchStateKey(", start)
    assert "manager.sendRequest =" not in TEXT
    run_js(r'''
const assert = require('node:assert/strict');
const timers = new Map(), commands=[];let serial=0;
const window={setTimeout(fn){const id=++serial;timers.set(id,fn);return id;},clearTimeout(id){timers.delete(id);}};
function typedSettingsRequestId(){return String(++serial);}
function submitSettingsCommand(command){commands.push(command);return true;}
const original=async()=>({thread:{modelProvider:'alpha'}});
const manager=new Proxy({sendRequest:original},{set(){throw new Error("Can't assign properties on RPC stubs");}});
''' + TEXT[start:end] + r'''
(async()=>{
  const pending=codexGatewayCommand({action:'providerCompatibilityHelp'});
  applyGatewayCommandStatus({requestId:commands[0].requestId,providerCompatibility:{version:'0.165.0'}});
  assert.equal((await pending).version,'0.165.0');
  assert.equal(manager.sendRequest,original);
  assert.equal((await manager.sendRequest()).thread.modelProvider,'alpha');
  const canceled=codexGatewayCommand({action:'providerBindSession'});
  const rejected=assert.rejects(canceled,/HUD 已关闭/);
  disposeGatewayCommands();await rejected;
  assert.equal(timers.size,0);
})().catch(error=>{console.error(error);process.exitCode=1;});
''')


def test_copy_binds_target_before_naming_and_opening_and_never_requests_cross_identity():
    start = TEXT.index("      function startCodexProviderMigrate()")
    end = TEXT.index("      function bindCodexProviderMigrateDialogClicks(", start)
    run_js(r'''
const assert=require('node:assert/strict');
const state={targetProvider:'beta',activeProvider:'alpha',activeSessionId:'source',layer:{}};
const codexProviderMigrateDialogState=state,sessionTransferState={};
const calls=[];let release, bindingFails=false, navigation=0;
const tick=()=>new Promise(setImmediate);
function hudSettingsFromPayload(){return {provider_gateway:{active:true},provider_registry:{
  legacy:{configured:true},beta:{hasApiKey:true,configured:true},
}};}
function renderCodexProviderMigrateDialog(){}
function renderSessionTransferDialog(){}
function closeCodexProviderMigrateDialog(){calls.push('closed');}
async function codexBridgeRequest(method,params){calls.push({method,params});if(method==='thread/read')return {result:{thread:{modelProvider:'legacy'}}};if(method==='thread/fork')return {result:{thread:{id:'copy',modelProvider:'legacy'}}};return {result:{}};}
function codexGatewayCommand(command){calls.push(command);if(command.action==='providerBindSession')return bindingFails?Promise.reject(new Error('bind failed')):new Promise(resolve=>release=resolve);return Promise.resolve({});}
function codexSourceSessionTitle(){return Promise.resolve('Original');}
function codexNavigateToThread(){navigation++;return Promise.resolve(true);}
function codexWaitForSidebarActive(){return Promise.resolve(true);}
''' + TEXT[start:end] + r'''
(async()=>{
  startCodexProviderMigrate();startCodexProviderMigrate();await tick();
  const fork=calls.find(x=>x.method==='thread/fork');
  assert.equal(fork.params.modelProvider,'legacy');assert.equal(fork.params.config.model_provider,'legacy');
  assert.equal(calls.filter(x=>x.method==='thread/fork').length,1);
  const bind=calls.find(x=>x.action==='providerBindSession');
  assert.deepEqual(bind,{action:'providerBindSession',provider:'beta',sessionId:'copy',copiedFrom:'source',sourceProvider:'alpha'});
  assert.equal(navigation,0);assert(!calls.some(x=>x.method==='thread/name/set'));
  release({});await tick();
  assert(calls.some(x=>x.action==='providerSetDefault'&&x.provider==='beta'));
  assert.equal(navigation,1);assert.equal(state.result.ok,true);assert.equal(state.busy,false);
  assert.equal(calls.find(x=>x.method==='thread/name/set').params.name,'(复制)Original');
  bindingFails=true;calls.length=0;startCodexProviderMigrate();await tick();
  assert.equal(navigation,1);assert.equal(state.result.ok,false);assert.match(state.result.error,/bind failed/);
  assert(!calls.some(x=>x.action==='providerSetDefault'));
})().catch(error=>{console.error(error);process.exitCode=1;});
''')


@pytest.mark.parametrize(
    ("reported_provider", "configured", "fork_error", "native_providers", "succeeds"),
    [
        ("codex_hud", False, "", ["codex_hud"], True),
        ("binzzz", False, "", ["codex_hud"], True),
        ("", False, "", ["codex_hud"], True),
        (
            "binzzz", True, "failed to load configuration: Model provider `binzzz` not found",
            ["binzzz", "codex_hud"], True,
        ),
        ("binzzz", True, "Model provider `other` not found", ["binzzz"], False),
        ("binzzz", True, "timeout", ["binzzz"], False),
    ],
    ids=[
        "gateway-thread-with-deleted-upstream",
        "legacy-thread-with-deleted-provider",
        "source-read-fails",
        "stale-configured-provider",
        "unrelated-provider-error",
        "ambiguous-fork-result",
    ],
)
def test_copy_uses_gateway_identity_for_deleted_provider(
    reported_provider, configured, fork_error, native_providers, succeeds,
):
    start = TEXT.index("      function startCodexProviderMigrate()")
    end = TEXT.index("      function bindCodexProviderMigrateDialogClicks(", start)
    scenario = json.dumps([reported_provider, configured, fork_error, native_providers, succeeds])
    setup = f"const [reportedProvider, configured, forkError, nativeProviders, succeeds] = {scenario};\n"
    run_js(setup + r'''
const assert=require('node:assert/strict');
const state={targetProvider:'beta',activeProvider:'binzzz',activeSessionId:'source',layer:{}};
const codexProviderMigrateDialogState=state,sessionTransferState={};
const calls=[];
function hudSettingsFromPayload(){
  return {
    provider_gateway:{active:true,provider_id:'codex_hud'},
    provider_registry:{binzzz:{configured},beta:{hasApiKey:true,configured:true}},
  };
}
function renderCodexProviderMigrateDialog(){}
function renderSessionTransferDialog(){}
function closeCodexProviderMigrateDialog(){}
async function codexBridgeRequest(method,params){
  calls.push({method,params});
  if(method==='thread/read') {
    return reportedProvider
      ? {result:{thread:{modelProvider:reportedProvider}}}
      : {error:{message:'Model provider `binzzz` not found'}};
  }
  if(method==='thread/fork') {
    if(params.modelProvider==='binzzz') return {error:{message:forkError}};
    return {result:{thread:{id:'copy',modelProvider:'codex_hud'}}};
  }
  return {result:{}};
}
function codexGatewayCommand(command){calls.push(command);return Promise.resolve({});}
function codexSourceSessionTitle(){return Promise.resolve('Original');}
function codexNavigateToThread(){calls.push('navigate');return Promise.resolve(true);}
function codexWaitForSidebarActive(){return Promise.resolve(true);}
''' + TEXT[start:end] + r'''
(async()=>{
  startCodexProviderMigrate();
  await new Promise(setImmediate);
  const forks=calls.filter(x=>x.method==='thread/fork');
  assert.deepEqual(forks.map(x=>x.params.modelProvider),nativeProviders);
  assert.deepEqual(forks.map(x=>x.params.config.model_provider),nativeProviders);
  assert(forks.every(x=>x.params.threadId==='source'));
  assert.equal(state.result.ok,succeeds);
  assert.equal(state.busy,false);
  if(succeeds) {
    assert.deepEqual(calls.find(x=>x.action==='providerBindSession'),{
      action:'providerBindSession',provider:'beta',sessionId:'copy',copiedFrom:'source',sourceProvider:'binzzz',
    });
    assert(calls.includes('navigate'));
  } else {
    assert.equal(state.result.error,forkError);
    assert(!calls.some(x=>x.action==='providerBindSession'));
    assert(!calls.includes('navigate'));
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
''')


def test_codex_bridge_uses_live_app_server_manager_before_legacy_preload_rpc():
    start = TEXT.index("      function codexBridgeRequestFallback(")
    end = TEXT.index("      function openCodexProviderMigrateDialog(", start)
    run_js(r'''
const assert=require('node:assert/strict');
let legacyCalls=0,managerCalls=[];
const window={electronBridge:{sendMessageFromView(){legacyCalls++;throw new Error('mcp-request not implemented');}},
  addEventListener(){},removeEventListener(){},setTimeout(){return 1;},clearTimeout(){}};
async function resolveCodexProviderRuntime(){return {manager:{async sendRequest(method,params){managerCalls.push({method,params});return {thread:{id:'source',modelProvider:'alpha'}};}}};}
''' + TEXT[start:end] + r'''
(async()=>{
 const response=await codexBridgeRequest('thread/read',{threadId:'source'});
 assert.equal(response.result.thread.modelProvider,'alpha');
 assert.equal(legacyCalls,0);
 assert.deepEqual(managerCalls,[{method:'thread/read',params:{threadId:'source'}}]);
})().catch(error=>{console.error(error);process.exitCode=1;});
''')


def test_history_menu_asks_before_changing_default_and_new_chat_switches_directly():
    start = TEXT.index("      function codexProviderSwitchSessionContext()")
    end = TEXT.index("      function codexCliQuickLaunchProviderLabelState()", start)
    run_js(r'''
const assert=require('node:assert/strict');
let submitted=[],dialogs=[],feedback=[],fresh=false,live=null,gateway=true,begun=[];
const item={dataset:{provider:'beta'}};
const codexCliQuickLaunchMenuState={};
const codexProviderSwitchMenuState={surface:{contains(){return true;}}};
const event={preventDefault(){},stopPropagation(){},target:{closest(selector){return selector.includes('provider-switch=')?item:null;}}};
function closeCodexProviderSwitchMenu(){}
function hudSettingsFromPayload(){return {provider_gateway:{active:gateway}};}
function currentPayload(){return {activeSessionProvider:'alpha',sessionId:'source',newSession:fresh};}
function readActiveSessionRef(){return live;}
function showDefaultProviderSwitchFeedback(message){feedback.push(message);}
function providerDisplayName(_s,p){return p;}
function typedSettingsRequestId(){return 'switch';}
function openCodexProviderMigrateDialog(value){dialogs.push(value);}
function beginDefaultProviderSwitch(options){begun.push(options);return true;}
function submitSettingsCommand(command){submitted.push(command);return true;}
''' + TEXT[start:end] + r'''
handleCodexCliQuickLaunchMenuClick(event);
assert.equal(dialogs.length,1);assert.equal(submitted.length,0,'canceling confirmation must not change defaults');
fresh=true;handleCodexCliQuickLaunchMenuClick(event);
assert.equal(dialogs.length,1);assert.equal(submitted[0].action,'providerSetDefault');
// A blank live page outranks the previous conversation, even without flags.
for (gateway of [true,false]) {
  for (live of [{sessionId:'',title:''},{sessionId:'',title:'启动CLI'},
    {newSession:true}]) {
    fresh=false;submitted=[];begun=[];
    handleCodexCliQuickLaunchMenuClick(event);
    assert.equal(dialogs.length,1);
    assert.equal(submitted.length,1,'new chat must switch directly');
    assert.equal(begun[0].migration,null,'must not reopen the old session dialog after saving');
    assert.equal(codexProviderSwitchSessionContext().provider,'');
  }
}
// A stale newSession payload cannot hide a real live conversation either.
gateway=true;fresh=true;live={sessionId:'source'};submitted=[];
handleCodexCliQuickLaunchMenuClick(event);
assert.equal(dialogs.length,2);assert.equal(submitted.length,0);
fresh=false;live={sessionId:'other'};
handleCodexCliQuickLaunchMenuClick(event);
assert.equal(dialogs.length,2);assert.equal(submitted.length,0);
assert.equal(feedback.length,1,'wait for matching provider data after navigation');
live={pendingSession:true,rendererSessionId:'local:client-new-thread:temporary'};
submitted=[];handleCodexCliQuickLaunchMenuClick(event);
assert.equal(submitted.length,0,'unresolved existing sessions must not change defaults as a new chat');
assert.equal(dialogs.length,2);
assert.equal(feedback.length,2);
''')


def test_exit_waits_for_successful_config_restore_and_does_not_hide_failures():
    start = TEXT.index("      async function exitHudFromModal()")
    end = TEXT.index("      function checkUpdateFromModal()", start)
    run_js(r'''
const assert=require('node:assert/strict');
const submitted=[],status=[];let release,reject;
const document={querySelector(){return {value:'beta'};}};
function hudSettingsFromPayload(){return {provider_gateway:{active:true}};}
function codexGatewayCommand(command){assert.equal(command.provider,'beta');return new Promise((a,b)=>{release=a;reject=b;});}
function setSettingsStatus(message){status.push(message);}
function hudManagementStatus(message){status.push(message);}
function hudManagementBusy(){}
function openSettingsLoading(){}
function submitSettingsCommand(command){submitted.push(command);return true;}
const ctx={lifecycle:{timeout(){throw new Error('cannot hide HUD before confirmed exit');}}};
''' + TEXT[start:end] + r'''
(async()=>{
  const pending=exitHudFromModal();assert.equal(submitted.length,0);
  release({exitToken:'confirmed-config'});await pending;
  assert.equal(submitted[0].action,'exit');assert.equal(submitted[0].exitToken,'confirmed-config');
  const failed=exitHudFromModal();reject(new Error('write denied'));await failed;
  assert.equal(submitted.length,1);assert.match(status.at(-1),/write denied/);
})().catch(error=>{console.error(error);process.exitCode=1;});
''')
