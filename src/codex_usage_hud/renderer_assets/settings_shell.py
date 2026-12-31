"""Renderer settings shell domain asset."""

from .desktop_rpc import TEXT as DESKTOP_RPC
from .settings_support_panels import TEXT as SETTINGS_SUPPORT_PANELS

_TEXT_PREFIX = r"""
  function createSettingsShellDomain(ctx, shared) {
      let settingsModelListExpanded = false;
      const pricingWorkflowState = {
        pendingSettings: null,
        pendingSettingsBase: null,
        pendingApplyAll: false,
        importPayload: null,
        importSourcePayload: null,
        importPreview: null,
        handledArtifacts: new Map(),
        providerDeleteRequestId: "",
        providerDeleteProvider: "",
        providerDeleteHasSessionHistory: false,
        providerModelsFetching: false,
        pricingPreviewRequestId: "",
        latestOfficialSync: null,
      };
      const codexProviderDrafts = new Map();
      const codexProviderDirty = new Set();
      const providerDeleteUiState = new Map();
      let autoSavedSettingsSignature = "";
      const codexCliState = {
        open: false,
        provider: "",
        requestId: "",
        models: [],
        modelsFetching: false,
        modelsFetched: false,
        modelsRequestId: "",
        reopenModelPickerAfterFetch: false,
        modelsError: "",
        chatTestOk: false,
        options: null,
        terminalId: "",
        useProxy: false,
        proxyPort: "7897",
        permission: "full",
        resume: false,
        workdir: "",
        workdirCustom: false,
        noProject: false,
        migratedWorkdirs: false,
        model: "",
        commandEdited: false,
        commandText: "",
        origin: "",
        quickLaunchPhase: "",
        quickLaunchMessage: "",
        quickLaunchDismissed: false,
        launchRequestId: "",
        launchCancelRequestId: "",
        quickLaunchFrameId: 0,
        launchSubmitFrameId: 0,
        launchTimeoutTimerId: 0,
        launchMinVisibleTimerId: 0,
        launchStartedAt: 0,
        pendingLaunchState: null,
        requestedWorkdir: null,
      };
      const codexCliLaunchMinVisibleMs = 240;
      const codexCliLaunchTimeoutMs = 15000;
      const codexCliQuickLaunchMenuState = {
        open: false,
        toggle: null,
        surface: null,
        providers: [],
        workdirProvider: "",
        workdirToggle: null,
        workdirSurface: null,
        workdirExpanded: false,
      };
      const codexProviderSwitchMenuState = {
        open: false,
        toggle: null,
        surface: null,
        providers: [],
        pendingProvider: "",
        pendingRequestId: "",
        pendingGatewayDefault: null,
        migration: null,
        refreshPendingRequestId: "",
        loadingTimer: 0,
        timeoutTimer: 0,
        feedbackLayer: null,
      };
      const codexProviderMismatchState = {
        layer: null,
        context: null,
        attempt: null,
        checking: false,
        dismissedKey: "",
        requestId: "",
        seen: new WeakMap(),
      };
      // 点击供应商切换菜单项且存在活跃会话（其供应商与目标不同）时弹出的
      // 迁移提示对话框。复制、命名和切换均在此流程内完成。
      const codexProviderMigrateDialogState = {
        layer: null,
        surface: null,
        targetProvider: "",
        targetName: "",
        activeProvider: "",
        activeSessionId: "",
        busy: false,
        result: null,
        startedAt: 0,
      };
      const gatewayCommandRequests = new Map();
      const codexProviderGatewayDialogState = { layer: null, busy: false };

      function codexGatewayCommand(command) {
        const requestId = typedSettingsRequestId("provider-gateway");
        const timeout = ["developmentReload", "privacyMaskingSet"].includes(command.action) ? 30000 : 15000;
        return new Promise((resolve, reject) => {
          const timer = window.setTimeout(() => {
            gatewayCommandRequests.delete(requestId);
            reject(new Error("代理操作尚未确认，请重试。"));
          }, timeout);
          gatewayCommandRequests.set(requestId, { resolve, reject, timer });
          if (!submitSettingsCommand({ ...command, requestId }, "", { preserveOverlay: true, quiet: true })) {
            window.clearTimeout(timer);
            gatewayCommandRequests.delete(requestId);
            reject(new Error("代理操作提交失败。"));
          }
        });
      }

      function applyGatewayCommandStatus(status) {
        const requestId = String(status?.requestId || "");
        const request = gatewayCommandRequests.get(requestId);
        if (!request) return;
        gatewayCommandRequests.delete(requestId);
        window.clearTimeout(request.timer);
        if (status.kind === "error") request.reject(new Error(status.message || "代理操作失败。"));
        else request.resolve(status.developmentReload || status.providerGateway || status.providerCompatibility || {});
      }

      function disposeGatewayCommands() {
        gatewayCommandRequests.forEach(({ reject, timer }) => {
          window.clearTimeout(timer);
          reject(new Error("HUD 已关闭，代理操作未确认。"));
        });
        gatewayCommandRequests.clear();
      }

      function codexCliLaunchStateKey(optionsValue = codexCliState.options || {}, providerValue = codexCliState.provider) {
        const options = optionsValue || {};
        const profile = String(options.profile || "").trim();
        const provider = String(options.provider || providerValue || "").trim().toLowerCase();
        return "profile:" + (profile || "default") + "|provider:" + (provider || "default");
      }

      function codexCliStoredLaunchStates() {
        try {
          const states = JSON.parse(ctx.storage.read(localStorage, codexCliLaunchStorageKey, "{}"));
          return states && typeof states === "object" && !Array.isArray(states) ? states : {};
        } catch (_) {
          return {};
        }
      }

      function codexCliPersistedLaunchState() {
        const saved = codexCliStoredLaunchStates()[codexCliLaunchStateKey()];
        return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
      }

      function codexCliLaunchState(command) {
        const options = codexCliState.options || {};
        return {
          version: 2,
          provider: String(options.provider || codexCliState.provider || "").trim().toLowerCase(),
          profile: String(options.profile || "").trim(),
          savedAt: Date.now(),
          terminalId: codexCliState.terminalId,
          useProxy: codexCliState.useProxy === true,
          proxyPort: codexCliState.proxyPort,
          permission: codexCliState.permission,
          resume: codexCliState.resume === true,
          workdir: codexCliState.workdir,
          workdirCustom: codexCliState.workdirCustom === true,
          noProject: codexCliState.noProject === true,
          migratedWorkdirs: codexCliState.migratedWorkdirs === true,
          model: String(codexCliState.model || "").trim(),
          command: String(command || ""),
          commandEdited: codexCliState.commandEdited === true
            || String(command || "") !== codexCliCommandText(),
        };
      }

      function codexCliPersistLaunchState(savedState = codexCliState.pendingLaunchState) {
        if (!savedState || typeof savedState !== "object" || Array.isArray(savedState)) return false;
        try {
          const states = codexCliStoredLaunchStates();
          states[codexCliLaunchStateKey(savedState, savedState.provider)] = { ...savedState, savedAt: Date.now() };
          ctx.storage.write(localStorage, codexCliLaunchStorageKey, JSON.stringify(states));
          codexCliPersistActiveProfile(savedState.provider, savedState.profile);
          return true;
        } catch (_) {
          return false;
        }
      }

      function codexCliWorkdirRecentsStorageKey() {
        return `${codexCliLaunchStorageKey}:workdirs`;
      }

      function codexCliStoredWorkdirRecents() {
        try {
          const values = JSON.parse(ctx.storage.read(localStorage, codexCliWorkdirRecentsStorageKey(), "{}"));
          return values && typeof values === "object" && !Array.isArray(values) ? values : {};
        } catch (_) {
          return {};
        }
      }

      function codexCliWorkdirScopeKey(provider, profile) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const normalizedProfile = String(profile || "").trim();
        return `profile:${normalizedProfile || "default"}|provider:${normalizedProvider || "default"}`;
      }

      function codexCliActiveProfileStorageKey() {
        return `${codexCliLaunchStorageKey}:profiles`;
      }

      function codexCliActiveProfile(provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return "";
        try {
          const values = JSON.parse(ctx.storage.read(localStorage, codexCliActiveProfileStorageKey(), "{}"));
          const stored = values && typeof values === "object" && !Array.isArray(values)
            ? String(values[normalizedProvider] || "").trim()
            : "";
          if (stored) return stored;
        } catch (_) {
          // Fall through to the latest structured launch state.
        }
        const saved = Object.values(codexCliStoredLaunchStates())
          .filter((item) => String(item?.provider || "").trim().toLowerCase() === normalizedProvider)
          .sort((left, right) => Number(right?.savedAt || 0) - Number(left?.savedAt || 0))[0];
        return String(saved?.profile || "").trim();
      }

      function codexCliPersistActiveProfile(provider, profile) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return false;
        try {
          const values = JSON.parse(ctx.storage.read(localStorage, codexCliActiveProfileStorageKey(), "{}"));
          const stored = values && typeof values === "object" && !Array.isArray(values) ? values : {};
          stored[normalizedProvider] = String(profile || "").trim();
          ctx.storage.write(localStorage, codexCliActiveProfileStorageKey(), JSON.stringify(stored));
          return true;
        } catch (_) {
          return false;
        }
      }

      function codexCliWorkdirRecentLabel(path) {
        const normalized = codexCliNormaliseWorkdirPath(path).replace(/[\\/]+$/, "");
        const parts = normalized.split(/[\\/]/).filter(Boolean);
        return parts[parts.length - 1] || normalized;
      }

      function codexCliRecentWorkdirs(provider, profile = codexCliActiveProfile(provider)) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return [];
        const stored = codexCliStoredWorkdirRecents();
        const scopeKey = codexCliWorkdirScopeKey(normalizedProvider, profile);
        const current = Array.isArray(stored[scopeKey]?.workdirs)
          ? stored[scopeKey].workdirs
          : [];
        const legacy = Object.values(codexCliStoredLaunchStates())
          .filter((item) => String(item?.provider || "").trim().toLowerCase() === normalizedProvider)
          .filter((item) => String(item?.profile || "").trim() === String(profile || "").trim())
          .filter((item) => item?.noProject !== true)
          .map((item) => ({ path: item?.workdir, label: "", usedAt: item?.savedAt }));
        const seen = new Set();
        return [...current, ...legacy]
          .map((item) => ({
            path: codexCliNormaliseWorkdirPath(item?.path),
            label: String(item?.label || "").trim(),
            usedAt: Number(item?.usedAt || 0),
          }))
          .sort((left, right) => right.usedAt - left.usedAt)
          .filter((item) => {
            const identity = codexCliTransferWorkdirIdentity(item.path);
            if (!item.path || !identity || seen.has(identity)) return false;
            seen.add(identity);
            return true;
          })
          .slice(0, 10)
          .map((item) => ({ ...item, label: item.label || codexCliWorkdirRecentLabel(item.path) }));
      }

      function codexCliDefaultWorkdir(provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return { path: "", noProject: false };
        const profile = codexCliActiveProfile(normalizedProvider);
        const saved = Object.values(codexCliStoredLaunchStates())
          .filter((item) => String(item?.provider || "").trim().toLowerCase() === normalizedProvider)
          .filter((item) => String(item?.profile || "").trim() === String(profile || "").trim())
          .filter((item) => item?.commandEdited !== true)
          .sort((left, right) => Number(right?.savedAt || 0) - Number(left?.savedAt || 0))[0];
        return {
          path: saved?.noProject === true ? "" : codexCliNormaliseWorkdirPath(saved?.workdir),
          noProject: saved?.noProject === true,
        };
      }

      function codexCliPersistRecentWorkdir(savedState = codexCliState.pendingLaunchState) {
        if (!savedState || typeof savedState !== "object" || savedState.noProject === true) return false;
        const provider = String(savedState.provider || "").trim().toLowerCase();
        const profile = String(savedState.profile || "").trim();
        const path = codexCliNormaliseWorkdirPath(savedState.workdir);
        const identity = codexCliTransferWorkdirIdentity(path);
        if (!provider || !path || !identity) return false;
        try {
          const stored = codexCliStoredWorkdirRecents();
          const scopeKey = codexCliWorkdirScopeKey(provider, profile);
          const current = Array.isArray(stored[scopeKey]?.workdirs) ? stored[scopeKey].workdirs : [];
          const now = Date.now();
          const workdirs = [{ path, label: codexCliWorkdirRecentLabel(path), usedAt: now }, ...current]
            .map((item) => ({
              path: codexCliNormaliseWorkdirPath(item?.path),
              label: String(item?.label || "").trim(),
              usedAt: Number(item?.usedAt || 0),
            }))
            .filter((item, index, values) => {
              const itemIdentity = codexCliTransferWorkdirIdentity(item.path);
              return !!itemIdentity && values.findIndex((candidate) => (
                codexCliTransferWorkdirIdentity(candidate.path) === itemIdentity
              )) === index;
            })
            .slice(0, 10);
          stored[scopeKey] = { workdirs, savedAt: now };
          ctx.storage.write(localStorage, codexCliWorkdirRecentsStorageKey(), JSON.stringify(stored));
          codexCliPersistActiveProfile(provider, profile);
          return true;
        } catch (_) {
          return false;
        }
      }

      function codexCliTransferWorkdirIdentity(path) {
        const value = codexCliNormaliseWorkdirPath(path).replace(/\\/g, "/");
        return /^[a-z]:\//i.test(value) ? value.toLowerCase() : value;
      }

      function codexCliNormaliseWorkdirPath(path) {
        const value = String(path || "").trim();
        const longPathPrefix = "\\\\?\\";
        if (!value.startsWith(longPathPrefix)) return value;
        const remainder = value.slice(longPathPrefix.length);
        return remainder.toUpperCase().startsWith("UNC\\")
          ? `\\\\${remainder.slice(4)}`
          : remainder;
      }

      function codexCliStoredTransferWorkdirs() {
        try {
          const values = JSON.parse(ctx.storage.read(localStorage, codexCliTransferWorkdirStorageKey, "{}"));
          return values && typeof values === "object" && !Array.isArray(values) ? values : {};
        } catch (_) {
          return {};
        }
      }

      function codexCliTransferWorkdirStorageKey(providerValue = codexCliState.options?.provider || codexCliState.provider) {
        const provider = String(providerValue || "").trim().toLowerCase();
        return provider ? `provider:${provider}` : "";
      }

      function codexCliTransferWorkdirs() {
        const key = codexCliTransferWorkdirStorageKey();
        const stored = key ? codexCliStoredTransferWorkdirs()[key] : null;
        const values = Array.isArray(stored?.workdirs) ? stored.workdirs : [];
        const seen = new Set();
        return values.reduce((result, item) => {
          const path = codexCliNormaliseWorkdirPath(item?.path);
          const identity = codexCliTransferWorkdirIdentity(path);
          if (!path || !identity || seen.has(identity)) return result;
          seen.add(identity);
          result.push({ path, label: codexCliNormaliseWorkdirPath(item?.label) || path });
          return result;
        }, []);
      }

      function codexCliPersistTransferWorkdirs(operation) {
        if (String(operation?.action || "").toLowerCase() !== "sessiontransfer") return false;
        const targetProvider = String(operation?.targetProvider || "").trim().toLowerCase();
        if (!targetProvider) return false;
        const ready = (Array.isArray(operation?.results) ? operation.results : [])
          .filter((item) => item?.targetVisible === true && item?.targetResumable === true)
          .map((item) => ({
            path: codexCliNormaliseWorkdirPath(item?.workdir),
            label: codexCliNormaliseWorkdirPath(item?.workdirName),
          }));
        if (!ready.length) return false;
        try {
          const stored = codexCliStoredTransferWorkdirs();
          const key = codexCliTransferWorkdirStorageKey(targetProvider);
          const current = Array.isArray(stored[key]?.workdirs) ? stored[key].workdirs : [];
          const seen = new Set();
          const workdirs = [...current, ...ready].reduce((result, item) => {
            const path = codexCliNormaliseWorkdirPath(item?.path);
            const identity = codexCliTransferWorkdirIdentity(path);
            if (!path || !identity || seen.has(identity)) return result;
            seen.add(identity);
            result.push({ path, label: codexCliNormaliseWorkdirPath(item?.label) || path });
            return result;
          }, []);
          if (!workdirs.length) return false;
          stored[key] = { workdirs, savedAt: Date.now() };
          ctx.storage.write(localStorage, codexCliTransferWorkdirStorageKey, JSON.stringify(stored));
          return true;
        } catch (_) {
          return false;
        }
      }

      function codexCliVisibleWorkdirs() {
        const discovered = Array.isArray(codexCliState.options?.workdirs)
          ? codexCliState.options.workdirs
          : [];
        const values = codexCliState.migratedWorkdirs
          ? codexCliTransferWorkdirs()
          : discovered;
        return values.reduce((result, item) => {
          const path = codexCliNormaliseWorkdirPath(item?.path);
          if (!path) return result;
          result.push({
            ...item,
            path,
            label: codexCliNormaliseWorkdirPath(item?.label) || path,
          });
          return result;
        }, []);
      }

      function codexCliNoProjectWorkdir() {
        return codexCliNormaliseWorkdirPath(codexCliState.options?.noProjectWorkdir);
      }

      function codexCliApplyRequestedWorkdir() {
        const requested = codexCliState.requestedWorkdir;
        if (!requested || typeof requested !== "object") return false;
        const noProject = requested.noProject === true;
        const workdir = noProject
          ? codexCliNoProjectWorkdir()
          : codexCliNormaliseWorkdirPath(requested.workdir);
        if (!workdir) return false;
        codexCliState.noProject = noProject;
        codexCliState.workdir = workdir;
        codexCliState.migratedWorkdirs = false;
        codexCliState.workdirCustom = !noProject && !codexCliVisibleWorkdirs()
          .some((item) => String(item?.path || "") === workdir);
        return true;
      }

      function codexCliWorkdirOptionsHtml() {
        return codexCliVisibleWorkdirs().map((item) => `
          <option value="${escapeHtml(item.path)}" ${!codexCliState.workdirCustom && item.path === codexCliState.workdir ? "selected" : ""}>
            ${escapeHtml(item.label)} · ${escapeHtml(item.path)}
          </option>
        `).join("");
      }

      function codexCliSyncWorkdirOptions(layer) {
        const select = layer?.querySelector('[data-codex-cli-field="workdirSelect"]');
        if (!select) return;
        const paths = codexCliVisibleWorkdirs().map((item) => String(item?.path || ""));
        const noProjectWorkdir = codexCliNoProjectWorkdir();
        if (codexCliState.noProject && codexCliState.workdir !== noProjectWorkdir) {
          codexCliState.noProject = false;
        }
        if (!codexCliState.noProject && !paths.includes(codexCliState.workdir)) {
          codexCliState.workdir = "";
          codexCliState.workdirCustom = false;
        }
        const custom = codexCliState.migratedWorkdirs ? "" : '<option value="__custom__">自定义路径…</option>';
        const noProject = noProjectWorkdir
          ? `<option value="__no_project__">不在项目中工作</option>`
          : "";
        select.innerHTML = `<option value="" disabled ${!codexCliState.workdir ? "selected" : ""}>请选择工作目录</option>${noProject}${custom}${codexCliWorkdirOptionsHtml()}`;
        select.value = codexCliState.noProject ? "__no_project__" : (codexCliState.workdir || "");
      }

      function codexCliValidatedQuickLaunchState(saved, options = codexCliState.options || {}) {
        if (!saved || typeof saved !== "object" || Array.isArray(saved)) return null;
        const provider = String(options.provider || codexCliState.provider || "").trim().toLowerCase();
        const profile = String(options.profile || "").trim();
        const hasSavedProvider = Object.prototype.hasOwnProperty.call(saved, "provider");
        const hasSavedProfile = Object.prototype.hasOwnProperty.call(saved, "profile");
        if (!hasSavedProvider || !hasSavedProfile) return null;
        const savedProvider = String(saved.provider ?? "").trim().toLowerCase();
        const savedProfile = String(saved.profile ?? "").trim();
        if (!provider || savedProvider !== provider || savedProfile !== profile) return null;
        // A manually edited raw command must be reviewed in the full dialog. The
        // quick path only replays structured fields and regenerates the command.
        if (saved.commandEdited === true) return null;
        const terminalId = String(saved.terminalId || "").trim();
        const permission = String(saved.permission || "").trim();
        const workdir = codexCliNormaliseWorkdirPath(saved.workdir);
        const noProject = saved.noProject === true;
        const terminals = Array.isArray(options.terminals) ? options.terminals : [];
        const permissions = Array.isArray(options.permissions) ? options.permissions : [];
        if (!terminalId || !terminals.some((item) => String(item?.id || "") === terminalId)) return null;
        if (!permission || !permissions.some((item) => String(item?.id || "") === permission)) return null;
        if (!workdir) return null;
        if (
          noProject
          && codexCliTransferWorkdirIdentity(workdir)
            !== codexCliTransferWorkdirIdentity(options.noProjectWorkdir)
        ) return null;
        const proxyPort = Number.parseInt(String(options.proxy?.port || "7897"), 10);
        if (!Number.isInteger(proxyPort) || proxyPort < 1 || proxyPort > 65535) return null;
        return {
          ...saved,
          version: 2,
          provider,
          profile,
          terminalId,
          permission,
          workdir,
          noProject,
          proxyPort: String(Number.isInteger(proxyPort) ? proxyPort : 7897),
          useProxy: options.proxy?.enabled === true,
          commandEdited: false,
        };
      }

      function codexCliQuickLaunchConfigurationInvalid(status) {
        if (status?.codexCliLaunchConfigurationInvalid === true) return true;
        const message = String(status?.message || "");
        return [
          "Codex CLI 命令不能为空",
          "工作目录不存在或不可访问",
          "所选终端当前不可用",
          "所选终端没有可执行文件",
        ].some((fragment) => message.includes(fragment));
      }

      function applyCodexCliPersistedLaunchState(saved) {
        if (!saved || typeof saved !== "object") return;
        const terminals = Array.isArray(codexCliState.options?.terminals)
          ? codexCliState.options.terminals
          : [];
        const terminalId = String(saved.terminalId || "").trim();
        if (terminals.some((item) => String(item?.id || "") === terminalId)) {
          codexCliState.terminalId = terminalId;
        }
        const permissions = Array.isArray(codexCliState.options?.permissions)
          ? codexCliState.options.permissions
          : [];
        const permission = String(saved.permission || "").trim();
        if (permissions.some((item) => String(item?.id || "") === permission)) {
          codexCliState.permission = permission;
        }
        const proxyPort = Number.parseInt(String(codexCliState.options?.proxy?.port || "7897"), 10);
        if (Number.isInteger(proxyPort) && proxyPort >= 1 && proxyPort <= 65535) {
          codexCliState.proxyPort = String(proxyPort);
        }
        codexCliState.useProxy = codexCliState.options?.proxy?.enabled === true;
        codexCliState.resume = saved.resume === true;
        const workdir = String(saved.workdir || "").trim();
        codexCliState.noProject = saved.noProject === true;
        codexCliState.migratedWorkdirs = saved.migratedWorkdirs === true;
        if (workdir) {
          codexCliState.workdir = workdir;
          const knownWorkdir = codexCliVisibleWorkdirs()
            .some((item) => String(item?.path || "") === workdir);
          codexCliState.workdirCustom = !codexCliState.noProject && (
            saved.workdirCustom === true || !knownWorkdir
          );
        }
        codexCliState.model = String(saved.model || "").trim();
        const command = String(saved.command || "");
        codexCliState.commandText = command;
        codexCliState.commandEdited = saved.commandEdited === true && command.trim() !== "";
      }

      function codexCliDialogLayer() {
        return document.querySelector(`#${settingsModalId} [data-codex-cli-dialog="true"]`);
      }

      function codexCliQuickLaunchLayer() {
        return document.querySelector('[data-codex-cli-quick-launch="true"]');
      }

      function codexCliIsQuickLaunch() {
        return codexCliState.origin === "application-menu";
      }

      function codexCliQuickLaunchCopy(phase = codexCliState.quickLaunchPhase) {
        const provider = codexCliState.provider
          ? providerDisplayName(hudSettingsFromPayload(), codexCliState.provider)
          : "Provider";
        if (phase === "validating") {
          return {
            title: `正在校验 ${provider} 的上次配置`,
            body: "正在确认终端、工作目录和 Provider/Profile 是否仍然可用。",
          };
        }
        if (phase === "launching") {
          return {
            title: `正在启动 ${provider}`,
            body: "正在打开终端并交接 Codex CLI。停止仅在终端创建前有效。",
          };
        }
        if (phase === "stopping") {
          return {
            title: "正在停止启动",
            body: "正在等待后端确认；确认前不会重复提交启动请求。",
          };
        }
        if (phase === "committed") {
          return {
            title: "终端创建已经开始",
            body: "现在无法安全撤销；可以关闭此窗口，启动结果仍会在后台完成。",
          };
        }
        if (phase === "slow") {
          return {
            title: "启动时间比预期更长",
            body: "请求仍由后台处理，当前不会允许重复启动。可以停止或关闭此窗口。",
          };
        }
        if (phase === "error") {
          return {
            title: "无法使用上次配置启动",
            body: codexCliState.quickLaunchMessage || "请打开配置界面检查终端、工作目录和启动选项。",
          };
        }
        return {
          title: `正在读取 ${provider} 的启动配置`,
          body: "找到完整且匹配的上次配置后会直接启动；否则打开配置界面供你确认。",
        };
      }

      function renderCodexCliQuickLaunch(phase = codexCliState.quickLaunchPhase || "discovering", message = "") {
        if (!codexCliIsQuickLaunch() || !codexCliState.open || codexCliState.quickLaunchDismissed) return;
        codexCliState.quickLaunchPhase = phase;
        if (message) codexCliState.quickLaunchMessage = String(message);
        const copy = codexCliQuickLaunchCopy(phase);
        let layer = codexCliQuickLaunchLayer();
        if (!layer) {
          layer = document.createElement("div");
          layer.dataset.codexCliQuickLaunch = "true";
          document.body?.appendChild(layer);
        }
        if (!layer) return;
        const canStop = !new Set(["committed", "error"]).has(phase);
        const showConfigure = phase === "error";
        layer.innerHTML = `
          <div class="codex-usage-hud-cli-quick-surface" role="dialog" aria-modal="true" aria-label="${escapeHtml(copy.title)}">
            <div class="codex-usage-hud-cli-quick-head">
              <div><span>CODEX CLI</span><strong>${escapeHtml(codexCliState.provider ? providerDisplayName(hudSettingsFromPayload(), codexCliState.provider) : "Provider")}</strong></div>
              <button type="button" data-codex-cli-quick-action="close" aria-label="关闭 Loading" title="关闭 Loading">×</button>
            </div>
            <div class="codex-usage-hud-cli-quick-title">${escapeHtml(copy.title)}</div>
            <div class="codex-usage-hud-cli-quick-body">${escapeHtml(copy.body)}</div>
            ${phase === "error" ? "" : '<div class="codex-usage-hud-cli-quick-track" aria-hidden="true"><span></span></div>'}
            <div class="codex-usage-hud-cli-quick-actions">
              ${showConfigure ? '<button type="button" data-codex-cli-quick-action="configure" data-primary="true">调整配置</button>' : ""}
              ${canStop ? '<button type="button" data-codex-cli-quick-action="stop" data-primary="true">停止</button>' : ""}
              <button type="button" data-codex-cli-quick-action="close">关闭</button>
            </div>
          </div>
        `;
      }

      function codexCliTerminal() {
        const terminals = Array.isArray(codexCliState.options?.terminals)
          ? codexCliState.options.terminals
          : [];
        return terminals.find((item) => String(item?.id || "") === codexCliState.terminalId)
          || terminals[0]
          || {};
      }

      function codexCliShell() {
        const shell = String(codexCliTerminal()?.shell || "powershell").toLowerCase();
        return ["powershell", "cmd", "bash", "zsh"].includes(shell) ? shell : "powershell";
      }

      function codexCliLaunchTitle(options = codexCliState.options || {}) {
        const provider = String(options.provider || codexCliState.provider || "").trim().toLowerCase();
        const profile = String(options.profile || "").trim();
        const defaultProvider = String(options.defaultProvider || "").trim().toLowerCase();
        const args = [];
        if (profile) {
          args.push("--profile", profile);
        } else if (provider && provider !== defaultProvider && /^[A-Za-z0-9_-]+$/.test(provider)) {
          args.push("--config", `model_provider=${provider}`);
        }
        return ["启动 Codex", ...args].join(" ");
      }

      function codexCliQuote(value, shell) {
        const text = String(value ?? "");
        if (!text.includes("://") && /^[A-Za-z0-9_./:@%+=,-]+$/.test(text)) return text;
        if (shell === "powershell") return `'${text.replace(/'/g, "''")}'`;
        if (shell === "cmd") return `"${text.replace(/"/g, '\\"')}"`;
        return `'${text.replace(/'/g, "'\\''")}'`;
      }

      function codexCliPermissionArgs(permission) {
        if (String(permission || "") === "read-only") {
          return ["--sandbox", "read-only", "--ask-for-approval", "on-request"];
        }
        if (String(permission || "") === "workspace-write") {
          return ["--sandbox", "workspace-write", "--ask-for-approval", "on-request"];
        }
        return ["--dangerously-bypass-approvals-and-sandbox"];
      }

      function codexCliCommandText() {
        const options = codexCliState.options || {};
        const shell = codexCliShell();
        const provider = String(options.provider || codexCliState.provider || "").trim().toLowerCase();
        const profile = String(options.profile || "").trim();
        const defaultProvider = String(options.defaultProvider || "").trim().toLowerCase();
        const args = [];
        const model = String(codexCliState.model || "").trim();
        if (options.codex?.privateBackend && ["powershell", "cmd"].includes(shell)) args.push("--no-daemon");
        if (profile) {
          args.push("--profile", profile);
        } else if (provider && provider !== defaultProvider && /^[A-Za-z0-9_-]+$/.test(provider)) {
          args.push("--config", `model_provider=${provider}`);
        }
        if (model) {
          // 用 -c model= 覆盖 profile/顶层 model，不改任何文件，仅本次启动生效。
          args.push("--config", `model=${model}`);
        }
        if (options.proxy?.baseUrl) {
          args.push("--config", `model_providers.${provider}.base_url=${JSON.stringify(options.proxy.baseUrl)}`);
        }
        args.push(...codexCliPermissionArgs(codexCliState.permission));
        if (codexCliState.resume) args.push("resume");
        const executable = String(options?.codex?.command || "codex");
        const command = [executable, ...args]
          .map((value, index) => index === 0 ? value : codexCliQuote(value, shell))
          .join(" ");
        const lines = [];
        const proxyKeys = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy", "NO_PROXY", "no_proxy"];
        if (shell === "powershell") {
          lines.push(`Remove-Item ${proxyKeys.map((key) => `Env:${key}`).join(",")} -ErrorAction SilentlyContinue`);
        } else if (shell === "cmd") {
          lines.push(...proxyKeys.map((key) => `set "${key}="`));
        } else {
          lines.push(`unset ${proxyKeys.join(" ")}`);
        }
        const port = Math.max(1, Math.min(65535, Number.parseInt(codexCliState.proxyPort, 10) || 7897));
        if (codexCliState.useProxy) {
          const proxy = `http://127.0.0.1:${port}`;
          if (shell === "powershell") {
            lines.push(`$env:HTTP_PROXY = ${codexCliQuote(proxy, shell)}`);
            lines.push(`$env:HTTPS_PROXY = ${codexCliQuote(proxy, shell)}`);
          } else if (shell === "cmd") {
            lines.push(`set "HTTP_PROXY=${proxy}"`);
            lines.push(`set "HTTPS_PROXY=${proxy}"`);
          } else {
            const quoted = codexCliQuote(proxy, shell);
            lines.push(`export HTTP_PROXY=${quoted} HTTPS_PROXY=${quoted}`);
          }
        }
        const workdir = String(codexCliState.workdir || "").trim();
        if (workdir && codexCliState.noProject !== true) {
          const quoted = codexCliQuote(workdir, shell);
          lines.push(
            shell === "powershell"
              ? `Set-Location -LiteralPath ${quoted}`
              : shell === "cmd"
                ? `cd /d ${quoted}`
                : `cd -- ${quoted}`,
          );
        }
        lines.push(command);
        return lines.join("\n");
      }

      function codexCliDisplayedCommandText() {
        return codexCliState.commandEdited === true && codexCliState.commandText
          ? codexCliState.commandText
          : codexCliCommandText();
      }

      function codexCliSyncControls({ syncCommand = codexCliState.commandEdited !== true } = {}) {
        const layer = codexCliDialogLayer();
        if (!layer) return;
        const setValue = (selector, value) => {
          const node = layer.querySelector(selector);
          if (node) node.value = String(value ?? "");
        };
        const proxy = layer.querySelector('[data-codex-cli-field="useProxy"]');
        if (proxy) proxy.checked = codexCliState.useProxy === true;
        setValue('[data-codex-cli-field="proxyPort"]', codexCliState.proxyPort);
        const proxyPort = layer.querySelector('[data-codex-cli-proxy-port="true"]');
        if (proxyPort) proxyPort.hidden = codexCliState.useProxy !== true;
        setValue('[data-codex-cli-field="terminal"]', codexCliState.terminalId);
        setValue('[data-codex-cli-field="permission"]', codexCliState.permission);
        setValue('[data-codex-cli-field="model"]', codexCliState.model);
        const resume = layer.querySelector('[data-codex-cli-field="resume"]');
        if (resume) resume.checked = codexCliState.resume === true;
        const migratedWorkdirs = layer.querySelector('[data-codex-cli-field="migratedWorkdirs"]');
        if (migratedWorkdirs) migratedWorkdirs.checked = codexCliState.migratedWorkdirs === true;
        const workdirSelect = layer.querySelector('[data-codex-cli-field="workdirSelect"]');
        const workdirInput = layer.querySelector('[data-codex-cli-field="workdirInput"]');
        if (workdirSelect) {
          const known = !codexCliState.workdirCustom && Array.from(workdirSelect.options).some(
            (option) => option.value === codexCliState.workdir,
          );
          workdirSelect.value = codexCliState.noProject
            ? "__no_project__"
            : (codexCliState.workdirCustom
              ? "__custom__"
              : (known ? codexCliState.workdir : "__custom__"));
        }
        if (workdirInput) {
          workdirInput.value = codexCliState.workdir;
          workdirInput.hidden = codexCliState.migratedWorkdirs || codexCliState.workdirCustom !== true;
        }
        const command = layer.querySelector('[data-codex-cli-field="command"]');
        if (syncCommand && command && command.value !== codexCliDisplayedCommandText()) {
          command.value = codexCliDisplayedCommandText();
        }
        const launch = layer.querySelector('[data-action="codex-cli-launch"]');
        if (launch) launch.disabled = !codexCliTerminal().id;
      }

      function codexCliReadControls() {
        const layer = codexCliDialogLayer();
        if (!layer) return;
        const value = (selector) => String(layer.querySelector(selector)?.value || "").trim();
        codexCliState.useProxy = codexCliState.options?.proxy?.enabled === true;
        codexCliState.proxyPort = String(codexCliState.options?.proxy?.port || "7897");
        codexCliState.terminalId = value('[data-codex-cli-field="terminal"]');
        codexCliState.permission = value('[data-codex-cli-field="permission"]') || "full";
        codexCliState.model = value('[data-codex-cli-field="model"]');
        codexCliState.resume = layer.querySelector('[data-codex-cli-field="resume"]')?.checked === true;
        codexCliState.migratedWorkdirs = layer.querySelector('[data-codex-cli-field="migratedWorkdirs"]')?.checked === true;
        const workdirSelect = value('[data-codex-cli-field="workdirSelect"]');
        codexCliState.noProject = workdirSelect === "__no_project__";
        codexCliState.workdirCustom = workdirSelect === "__custom__";
        codexCliState.workdir = codexCliNormaliseWorkdirPath(
          codexCliState.noProject
            ? codexCliNoProjectWorkdir()
            : (codexCliState.workdirCustom
              ? value('[data-codex-cli-field="workdirInput"]')
              : workdirSelect),
        );
      }

      function codexCliSyncOptionsFromCommand(text) {
        const command = String(text || "");
        codexCliState.useProxy = codexCliState.options?.proxy?.enabled === true;
        codexCliState.proxyPort = String(codexCliState.options?.proxy?.port || "7897");
        codexCliState.permission = command.includes("--dangerously-bypass-approvals-and-sandbox")
          ? "full"
          : command.includes("--sandbox read-only")
            ? "read-only"
            : command.includes("--sandbox workspace-write")
              ? "workspace-write"
              : codexCliState.permission;
        codexCliState.resume = /(^|\s)resume(\s|$)/.test(command);
        const location = command.match(/Set-Location\s+-LiteralPath\s+'((?:''|[^'])*)'/i)
          || command.match(/cd\s+\/d\s+"([^"]+)"/i)
          || command.match(/cd\s+--\s+'((?:'\\''|[^'])*)'/i);
        if (location) {
          codexCliState.workdir = codexCliNormaliseWorkdirPath(
            String(location[1] || "").replace(/''/g, "'"),
          );
          codexCliState.noProject = false;
        }
        const workdirKnown = (Array.isArray(codexCliState.options?.workdirs) ? codexCliState.options.workdirs : [])
          .some((item) => String(item?.path || "") === codexCliState.workdir);
        codexCliState.workdirCustom = !!codexCliState.workdir && !workdirKnown;
        codexCliState.commandText = command;
        codexCliState.commandEdited = true;
        codexCliSyncControls({ syncCommand: false });
      }

      function codexCliRenderCommand() {
        const command = codexCliDialogLayer()?.querySelector('[data-codex-cli-field="command"]');
        if (command) {
          command.value = codexCliCommandText();
          codexCliState.commandText = "";
          codexCliState.commandEdited = false;
        }
        codexCliSyncControls();
      }

      function codexCliModelOptions() {
        const models = Array.isArray(codexCliState.models) ? codexCliState.models : [];
        const current = String(codexCliState.model || "").trim();
        const unique = [...new Set(models)];
        const hasCurrent = !!current && unique.some((model) => String(model) === current);
        const options = ['<option value="">留空用默认</option>'];
        if (unique.length) {
          unique.forEach((model) => {
            const value = String(model);
            options.push(`<option value="${escapeHtml(value)}" ${value === current ? "selected" : ""}>${escapeHtml(value)}</option>`);
          });
        } else if (codexCliState.modelsFetching) {
          options.push('<option value="" disabled data-codex-cli-model-placeholder="true">正在获取模型列表…</option>');
        } else {
          options.push('<option value="" disabled data-codex-cli-model-placeholder="true">点击获取模型列表…</option>');
        }
        if (current && !hasCurrent) {
          options.push(`<option value="${escapeHtml(current)}" selected>${escapeHtml(current)}（自定义）</option>`);
        }
        return options.join("");
      }

      function codexCliModelNote() {
        if (codexCliState.modelsFetching) return "正在获取当前 Provider 的模型列表…";
        if (codexCliState.modelsError) return "模型列表获取失败，点击下拉框或刷新按钮重试。";
        const count = Array.isArray(codexCliState.models) ? codexCliState.models.length : 0;
        if (count) return `已从当前 Provider 获取 ${count} 个模型。`;
        if (codexCliState.modelsFetched) return "当前 Provider 未返回可用模型，可再次点击下拉框重试。";
        return "点击模型下拉框获取当前 Provider 的模型列表。";
      }

      function codexCliChatTestSummarySuffix() {
        if (!codexCliState.modelsError) return "";
        const error = String(codexCliState.modelsError).trim();
        return `（${escapeHtml(error)}）`;
      }

      function codexCliChatTestState() {
        if (codexCliState.chatTestOk) return "hidden";
        if (codexCliState.modelsError) return "open";
        return "";
      }

      function reopenCodexCliModelPicker(select) {
        if (!select || document.activeElement !== select) return false;
        try {
          if (select.matches(":open")) return true;
        } catch (_) {}
        try {
          if (typeof select.showPicker !== "function") return false;
          select.showPicker();
          return true;
        } catch (_) {
          return false;
        }
      }

      function syncCodexCliModelDiscoveryState({ syncOptions = false, reopenPicker = false } = {}) {
        const layer = codexCliDialogLayer();
        if (!layer) return;
        const select = layer.querySelector('[data-codex-cli-field="model"]');
        if (select && syncOptions) {
          select.innerHTML = codexCliModelOptions();
          const current = String(codexCliState.model || "").trim();
          if ([...select.options].some((option) => option.value === current)) {
            select.value = current;
          }
        }
        const note = layer.querySelector('[data-codex-cli-model-note="true"]');
        if (note) note.textContent = codexCliModelNote();
        const error = layer.querySelector('[data-codex-cli-model-error="true"]');
        if (error) {
          const message = String(codexCliState.modelsError || "").trim();
          error.textContent = message ? `（${message}）` : "";
        }
        const placeholder = layer.querySelector('[data-codex-cli-model-placeholder="true"]');
        if (placeholder) {
          placeholder.textContent = codexCliState.modelsFetching
            ? "正在获取模型列表…"
            : "点击获取模型列表…";
        }
        const refresh = layer.querySelector('[data-action="codex-cli-model-refresh"]');
        if (refresh) {
          refresh.disabled = codexCliState.modelsFetching;
          refresh.dataset.loading = String(codexCliState.modelsFetching);
        }
        const chatTest = layer.querySelector('[data-codex-cli-chat-test="true"]');
        if (chatTest) {
          chatTest.hidden = codexCliState.chatTestOk;
          if (codexCliState.modelsError) chatTest.open = true;
        }
        if (select && reopenPicker) reopenCodexCliModelPicker(select);
      }

      function codexCliFormHtml() {
        const options = codexCliState.options || {};
        const terminals = Array.isArray(options.terminals) ? options.terminals : [];
        const permissions = Array.isArray(options.permissions) ? options.permissions : [];
        const terminalOptions = terminals.map((item) => `
          <option value="${escapeHtml(item.id)}" ${item.id === codexCliState.terminalId ? "selected" : ""}>
            ${escapeHtml(item.label)}${item.recommended ? " · 推荐" : ""}
          </option>
        `).join("");
        const permissionOptions = permissions.map((item) => `
          <option value="${escapeHtml(item.id)}" ${item.id === codexCliState.permission ? "selected" : ""}>
            ${escapeHtml(item.label)}
          </option>
        `).join("");
        const workdirOptions = codexCliWorkdirOptionsHtml();
        const noProjectWorkdirOption = codexCliNoProjectWorkdir()
          ? `<option value="__no_project__" ${codexCliState.noProject ? "selected" : ""}>不在项目中工作</option>`
          : "";
        const chatTestState = codexCliChatTestState();
        const powershell7 = options.powershell7 || {};
        const powershellNotice = options.platform === "windows" && powershell7.available !== true
          ? `<div class="codex-usage-hud-codex-cli-notice" data-tone="warning">
              未检测到 PowerShell 7。Windows PowerShell 仍可使用；建议从
              <a href="${escapeHtml(powershell7.installUrl || "https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-windows")}" target="_blank" rel="noreferrer">微软官方安装说明</a>
              安装后重新打开此列表。
            </div>`
          : "";
        return `
          <div class="codex-usage-hud-codex-cli-grid">
            <div class="codex-usage-hud-codex-cli-context">
              <label class="codex-usage-hud-codex-cli-check">
                <input type="checkbox" data-codex-cli-field="resume" ${codexCliState.resume ? "checked" : ""}>
                <span>启动时打开历史会话选择器（resume）</span>
              </label>
            </div>
            <div class="codex-usage-hud-codex-cli-proxy">
              <span>供应商代理：${codexCliState.useProxy ? `本机端口 ${escapeHtml(codexCliState.proxyPort)}` : "不使用"} · 在供应商配置中修改</span>
            </div>
            <label class="codex-usage-hud-codex-cli-field">
              <span>启动终端</span>
              <select data-codex-cli-field="terminal">${terminalOptions || '<option value="">未发现可用终端</option>'}</select>
            </label>
            <label class="codex-usage-hud-codex-cli-field">
              <span>Agent 访问权限</span>
              <select data-codex-cli-field="permission">${permissionOptions}</select>
            </label>
            <div class="codex-usage-hud-codex-cli-field" title="启动参数覆盖为 -c model=；留空则用 profile 或默认模型">
              <span id="codex-usage-hud-codex-cli-model-label">模型（可选）</span>
              <div class="codex-usage-hud-codex-cli-model-control">
                <select data-codex-cli-field="model" aria-labelledby="codex-usage-hud-codex-cli-model-label" aria-describedby="codex-usage-hud-codex-cli-model-help">${codexCliModelOptions()}</select>
                <button type="button" class="codex-usage-hud-settings-icon-action codex-usage-hud-codex-cli-model-refresh" data-action="codex-cli-model-refresh" aria-label="重新获取当前 Provider 的模型列表" title="重新获取模型列表" ${codexCliState.modelsFetching ? "disabled" : ""}><span aria-hidden="true">↻</span></button>
              </div>
            </div>
            <div class="codex-usage-hud-codex-cli-field codex-usage-hud-codex-cli-workdir-field">
              <div class="codex-usage-hud-codex-cli-field-head"><span>工作目录</span><label class="codex-usage-hud-codex-cli-check codex-usage-hud-codex-cli-check-compact"><input type="checkbox" data-codex-cli-field="migratedWorkdirs" ${codexCliState.migratedWorkdirs ? "checked" : ""}><span>来自迁移</span></label></div>
              <select data-codex-cli-field="workdirSelect">
                <option value="" disabled ${!codexCliState.workdir && codexCliState.workdirCustom !== true ? "selected" : ""}>请选择工作目录</option>
                ${noProjectWorkdirOption}
                ${codexCliState.migratedWorkdirs ? "" : '<option value="__custom__">自定义路径…</option>'}
                ${workdirOptions}
              </select>
              <input data-codex-cli-field="workdirInput" value="${escapeHtml(codexCliState.workdir)}" placeholder="输入目录绝对路径" aria-label="工作目录路径">
            </div>
            <details class="codex-usage-hud-codex-cli-chat-test codex-usage-hud-codex-cli-wide" data-codex-cli-chat-test="true" ${chatTestState === "open" ? "open" : ""} ${chatTestState === "hidden" ? "hidden" : ""}>
              <summary id="codex-usage-hud-codex-cli-model-help"><span data-codex-cli-model-note="true">${codexCliModelNote()}</span> · 没有模型列表？改用自定义模型名发送简短聊天测试<span data-codex-cli-model-error="true">${codexCliChatTestSummarySuffix()}</span></summary>
              <div class="codex-usage-hud-codex-cli-chat-test-body">
                <label>
                  <span>自定义模型名称</span>
                  <input data-codex-cli-field="chatModel" value="${escapeHtml(codexCliState.model || "")}" placeholder="例如 Deepseek-v4-flash" autocomplete="off">
                </label>
                <button type="button" class="codex-usage-hud-settings-action" data-action="codex-cli-chat-test">发送聊天测试 (hi)</button>
                <div class="codex-usage-hud-codex-cli-chat-result" data-codex-cli-chat-result="true" aria-live="polite"></div>
              </div>
            </details>
          </div>
          ${powershellNotice}
          ${options.codex?.available === false ? '<div class="codex-usage-hud-codex-cli-notice" data-tone="warning">当前 PATH 中未检测到 codex 命令，但仍可先编辑并启动命令。</div>' : ""}
          <div class="codex-usage-hud-codex-cli-command-head">
            <span>最终命令</span>
            <button type="button" class="codex-usage-hud-settings-icon-action" data-action="codex-cli-copy" aria-label="复制最终命令" title="复制最终命令">⧉</button>
          </div>
          <textarea class="codex-usage-hud-codex-cli-command" data-codex-cli-field="command" spellcheck="false" rows="6" aria-label="最终 Codex CLI 命令">${escapeHtml(codexCliDisplayedCommandText())}</textarea>
          ${codexCliState.permission === "full" ? '<div class="codex-usage-hud-codex-cli-danger">完全访问会跳过 Codex CLI 的审批与沙箱限制，请确认命令和工作目录后再启动。</div>' : ""}
          <div class="codex-usage-hud-codex-cli-actions">
            <button type="button" class="codex-usage-hud-settings-action" data-action="codex-cli-refresh">刷新终端和工作目录</button>
            <span class="codex-usage-hud-codex-cli-status" data-codex-cli-status="true"></span>
            <button type="button" class="codex-usage-hud-settings-action" data-action="codex-cli-close">取消</button>
            <button type="button" class="codex-usage-hud-settings-action" data-action="codex-cli-launch" data-primary="true">启动 Codex CLI</button>
          </div>
        `;
      }

      function renderCodexCliDialog() {
        const layer = codexCliDialogLayer();
        if (!layer) return;
        if (!codexCliState.options) {
          layer.innerHTML = `
            <div class="codex-usage-hud-codex-cli-dialog" role="dialog" aria-modal="true" aria-label="启动 Codex CLI">
              <div class="codex-usage-hud-codex-cli-head"><div><span class="codex-usage-hud-codex-cli-kicker">CODEX CLI</span><strong>正在读取本机终端</strong></div><button type="button" class="codex-usage-hud-settings-close" data-action="codex-cli-close" aria-label="关闭">×</button></div>
              <div class="codex-usage-hud-codex-cli-loading">正在检测终端、PowerShell 7 和 Codex Desktop 工作目录…</div>
            </div>
          `;
          return;
        }
        layer.innerHTML = `
          <div class="codex-usage-hud-codex-cli-dialog" role="dialog" aria-modal="true" aria-label="启动 Codex CLI">
            <div class="codex-usage-hud-codex-cli-head"><div><span class="codex-usage-hud-codex-cli-kicker">CODEX CLI</span><strong>${escapeHtml(codexCliLaunchTitle())}</strong></div><button type="button" class="codex-usage-hud-settings-close" data-action="codex-cli-close" aria-label="关闭">×</button></div>
            ${codexCliFormHtml()}
          </div>
        `;
        codexCliSyncControls();
      }

      function requestCodexCliDiscovery() {
        const requestId = typedSettingsRequestId("codex-cli");
        codexCliState.requestId = requestId;
        return submitSettingsCommand(
          { action: "codexCliDiscover", provider: codexCliState.provider, requestId },
          "正在读取本机终端和 Codex Desktop 工作目录...",
          { preserveOverlay: true },
        );
      }

      function requestCodexCliModels({ force = false, reopenPicker = false } = {}) {
        const count = Array.isArray(codexCliState.models) ? codexCliState.models.length : 0;
        if (!codexCliState.open || !codexCliState.provider || codexCliState.modelsFetching || (!force && count)) return false;
        const requestId = typedSettingsRequestId("codex-cli-models");
        codexCliState.modelsFetching = true;
        codexCliState.modelsFetched = false;
        codexCliState.modelsRequestId = requestId;
        codexCliState.reopenModelPickerAfterFetch = reopenPicker;
        codexCliState.modelsError = "";
        syncCodexCliModelDiscoveryState();
        const submitted = submitSettingsCommand(
          {
            action: "codexCliFetchModels",
            provider: codexCliState.provider,
            requestId,
          },
          "正在获取模型列表...",
          { preserveOverlay: true },
        );
        if (!submitted) {
          codexCliState.modelsFetching = false;
          codexCliState.modelsRequestId = "";
          codexCliState.reopenModelPickerAfterFetch = false;
          codexCliState.modelsError = "模型列表获取请求未能提交。";
          syncCodexCliModelDiscoveryState();
        }
        return submitted;
      }

      function openCodexCliDialog(provider = "") {
        const dialog = settingsDialogRoot();
        if (!dialog || codexCliState.launchRequestId) return false;
        const requestedWorkdir = codexCliState.requestedWorkdir;
        closeCodexCliDialog();
        codexCliState.open = true;
        codexCliState.origin = "dialog";
        codexCliState.provider = String(provider || settingsProviderDraft?.appProvider || "").trim().toLowerCase();
        codexCliState.options = null;
        codexCliState.models = [];
        codexCliState.modelsFetching = false;
        codexCliState.modelsFetched = false;
        codexCliState.modelsRequestId = "";
        codexCliState.reopenModelPickerAfterFetch = false;
        codexCliState.modelsError = "";
        codexCliState.chatTestOk = false;
        codexCliState.commandEdited = false;
        codexCliState.commandText = "";
        codexCliState.quickLaunchPhase = "";
        codexCliState.quickLaunchMessage = "";
        codexCliState.quickLaunchDismissed = false;
        codexCliState.launchRequestId = "";
        codexCliState.launchCancelRequestId = "";
        codexCliState.pendingLaunchState = null;
        codexCliState.requestedWorkdir = requestedWorkdir && typeof requestedWorkdir === "object"
          ? { ...requestedWorkdir }
          : null;
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-codex-cli-layer";
        layer.dataset.codexCliDialog = "true";
        dialog.appendChild(layer);
        renderCodexCliDialog();
        requestCodexCliDiscovery();
        return true;
      }

      function openCodexCliQuickLaunch(provider = "", requestedWorkdir = null) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return false;
        if (codexCliState.launchRequestId) {
          codexCliState.quickLaunchDismissed = false;
          if (codexCliIsQuickLaunch()) {
            renderCodexCliQuickLaunch(codexCliState.quickLaunchPhase || "launching");
          }
          return false;
        }
        closeCodexCliDialog();
        codexCliQuickLaunchLayer()?.remove();
        codexCliState.open = true;
        codexCliState.origin = "application-menu";
        codexCliState.provider = normalizedProvider;
        codexCliState.requestId = "";
        codexCliState.models = [];
        codexCliState.modelsFetching = false;
        codexCliState.modelsFetched = false;
        codexCliState.modelsRequestId = "";
        codexCliState.reopenModelPickerAfterFetch = false;
        codexCliState.modelsError = "";
        codexCliState.chatTestOk = false;
        codexCliState.options = null;
        codexCliState.commandEdited = false;
        codexCliState.commandText = "";
        codexCliState.quickLaunchPhase = "discovering";
        codexCliState.quickLaunchMessage = "";
        codexCliState.quickLaunchDismissed = false;
        codexCliState.launchRequestId = "";
        codexCliState.launchCancelRequestId = "";
        codexCliState.pendingLaunchState = null;
        codexCliState.requestedWorkdir = requestedWorkdir && typeof requestedWorkdir === "object"
          ? { ...requestedWorkdir }
          : null;
        renderCodexCliQuickLaunch("discovering");
        if (!requestCodexCliDiscovery()) {
          renderCodexCliQuickLaunch("error", "无法连接 HUD 启动服务，请稍后重试或打开配置界面。");
          return false;
        }
        return true;
      }

      function closeCodexCliDialog() {
        if (codexCliState.launchRequestId) {
          closeSettingsConfirm();
          return false;
        }
        clearCodexCliLaunchLifecycle();
        codexCliDialogLayer()?.remove();
        codexCliQuickLaunchLayer()?.remove();
        codexCliState.open = false;
        codexCliState.origin = "";
        codexCliState.requestId = "";
        codexCliState.options = null;
        codexCliState.models = [];
        codexCliState.modelsFetching = false;
        codexCliState.modelsFetched = false;
        codexCliState.modelsRequestId = "";
        codexCliState.reopenModelPickerAfterFetch = false;
        codexCliState.modelsError = "";
        codexCliState.chatTestOk = false;
        codexCliState.commandEdited = false;
        codexCliState.commandText = "";
        codexCliState.quickLaunchPhase = "";
        codexCliState.quickLaunchMessage = "";
        codexCliState.quickLaunchDismissed = false;
        codexCliState.launchRequestId = "";
        codexCliState.launchCancelRequestId = "";
        codexCliState.launchStartedAt = 0;
        codexCliState.pendingLaunchState = null;
        codexCliState.requestedWorkdir = null;
        codexCliState.noProject = false;
        return true;
      }

      function clearCodexCliLaunchLifecycle() {
        if (codexCliState.quickLaunchFrameId) {
          ctx.lifecycle.clearFrame(codexCliState.quickLaunchFrameId);
          codexCliState.quickLaunchFrameId = 0;
        }
        if (codexCliState.launchSubmitFrameId) {
          ctx.lifecycle.clearFrame(codexCliState.launchSubmitFrameId);
          codexCliState.launchSubmitFrameId = 0;
        }
        if (codexCliState.launchTimeoutTimerId) {
          ctx.lifecycle.clearTimeout(codexCliState.launchTimeoutTimerId);
          codexCliState.launchTimeoutTimerId = 0;
        }
        if (codexCliState.launchMinVisibleTimerId) {
          ctx.lifecycle.clearTimeout(codexCliState.launchMinVisibleTimerId);
          codexCliState.launchMinVisibleTimerId = 0;
        }
      }

      function dismissCodexCliQuickLaunch() {
        if (!codexCliIsQuickLaunch()) return false;
        if (!codexCliState.launchRequestId) {
          closeCodexCliDialog();
          return true;
        }
        codexCliState.quickLaunchDismissed = true;
        codexCliQuickLaunchLayer()?.remove();
        return true;
      }

      function openCodexCliQuickLaunchConfiguration(requestedWorkdir = codexCliState.requestedWorkdir) {
        if (!codexCliIsQuickLaunch() || codexCliState.launchRequestId) return false;
        const provider = String(codexCliState.provider || "").trim().toLowerCase();
        closeCodexCliDialog();
        const modal = document.getElementById(settingsModalId);
        const resetProviderDraft = !modal || modal.hidden;
        if (!modal || modal.hidden || settingsActiveTab !== "settings") {
          renderSettingsModal("settings", "", { resetProviderDraft });
        }
        codexCliState.requestedWorkdir = requestedWorkdir && typeof requestedWorkdir === "object"
          ? { ...requestedWorkdir }
          : null;
        openCodexCliDialog(provider);
        return true;
      }

      function stopCodexCliQuickLaunch() {
        if (!codexCliIsQuickLaunch() || !codexCliState.open) return false;
        if (!codexCliState.launchRequestId) {
          closeCodexCliDialog();
          return true;
        }
        if (codexCliState.launchCancelRequestId) return false;
        const cancelRequestId = typedSettingsRequestId("codex-cli-launch-cancel");
        codexCliState.launchCancelRequestId = cancelRequestId;
        renderCodexCliQuickLaunch("stopping");
        const submitted = submitSettingsCommand(
          {
            action: "codexCliLaunchCancel",
            requestId: cancelRequestId,
            launchRequestId: codexCliState.launchRequestId,
          },
          "正在停止 Codex CLI 启动...",
          { preserveOverlay: true },
        );
        if (!submitted) {
          codexCliState.launchCancelRequestId = "";
          renderCodexCliQuickLaunch("error", "停止请求未能提交；启动状态仍由后台处理。可以关闭窗口后稍候。");
        }
        return submitted;
      }

      function refreshCodexCliDialog() {
        if (!codexCliState.open) return;
        codexCliState.options = null;
        codexCliState.models = [];
        codexCliState.modelsFetching = false;
        codexCliState.modelsFetched = false;
        codexCliState.modelsRequestId = "";
        codexCliState.reopenModelPickerAfterFetch = false;
        codexCliState.modelsError = "";
        codexCliState.chatTestOk = false;
        renderCodexCliDialog();
        requestCodexCliDiscovery();
      }

      function codexCliCopyCommand() {
        const command = String(codexCliDialogLayer()?.querySelector('[data-codex-cli-field="command"]')?.value || "");
        void copyHudText(command).then((ok) => {
          const node = codexCliDialogLayer()?.querySelector('[data-codex-cli-status="true"]');
          if (node) node.textContent = ok ? "已复制命令" : "复制失败";
        });
      }

      function codexCliFieldInput(field) {
        if (!codexCliDialogLayer()) return;
        if (field === "command") {
          const command = codexCliDialogLayer().querySelector('[data-codex-cli-field="command"]');
          codexCliSyncOptionsFromCommand(command?.value || "");
          return;
        }
        if (field === "migratedWorkdirs") {
          codexCliReadControls();
          codexCliSyncWorkdirOptions(codexCliDialogLayer());
          codexCliSyncControls({ syncCommand: false });
          codexCliRenderCommand();
          return;
        }
        codexCliReadControls();
        codexCliRenderCommand();
      }

      function codexCliFieldChange(field) {
        codexCliFieldInput(field);
      }

      function launchCodexCliWithState(command) {
        if (codexCliState.launchRequestId) return false;
        const layer = codexCliDialogLayer();
        const status = layer?.querySelector('[data-codex-cli-status="true"]');
        if (!command.trim()) {
          if (codexCliIsQuickLaunch()) renderCodexCliQuickLaunch("error", "上次配置无法生成有效命令，请重新确认启动选项。");
          else if (status) status.textContent = "请先填写命令";
          return false;
        }
        if (!String(codexCliState.workdir || "").trim() && codexCliState.noProject !== true) {
          if (codexCliIsQuickLaunch()) renderCodexCliQuickLaunch("error", "上次配置没有工作目录，请重新选择后启动。");
          else if (status) status.textContent = "请先选择工作目录后再启动 Codex CLI";
          return false;
        }
        if (!codexCliState.terminalId) {
          if (codexCliIsQuickLaunch()) renderCodexCliQuickLaunch("error", "上次选择的终端当前不可用，请重新选择。");
          else if (status) status.textContent = "未发现可用终端，请先刷新终端列表";
          return false;
        }
        codexCliState.pendingLaunchState = codexCliLaunchState(command);
        const launch = layer?.querySelector('[data-action="codex-cli-launch"]');
        if (launch) launch.disabled = true;
        const requestId = typedSettingsRequestId("codex-cli-launch");
        codexCliState.launchRequestId = requestId;
        codexCliState.launchCancelRequestId = "";
        codexCliState.launchStartedAt = Date.now();
        if (codexCliIsQuickLaunch()) {
          renderCodexCliQuickLaunch("launching");
        } else {
          openSettingsLoading({
            kicker: "正在启动",
            title: "正在打开终端",
            body: "正在检查终端并启动 Codex CLI，请稍候。",
            mode: "codex-cli-launch",
          });
        }
        const launchCommand = {
          action: "codexCliLaunch",
          requestId,
          provider: codexCliState.provider,
          profile: String(codexCliState.options?.profile || ""),
          terminalId: codexCliState.terminalId,
          useProxy: codexCliState.useProxy === true,
          proxyPort: codexCliState.proxyPort,
          permission: codexCliState.permission,
          resume: codexCliState.resume === true,
          command,
          workdir: codexCliState.workdir,
          workdirCustom: codexCliState.workdirCustom === true,
          noProject: codexCliState.noProject === true,
          migratedWorkdirs: codexCliState.migratedWorkdirs === true,
        };
        codexCliState.launchTimeoutTimerId = ctx.lifecycle.timeout(
          "codex_cli_launch_timeout",
          () => {
            if (codexCliState.launchRequestId !== requestId) return;
            codexCliState.launchTimeoutTimerId = 0;
            if (codexCliIsQuickLaunch()) {
              renderCodexCliQuickLaunch("slow");
            } else {
              setSettingsLoadingText({
                kicker: "仍在启动",
                title: "启动时间比预期更长",
                body: "请求仍在后台处理，为避免重复打开终端，收到最终结果前不会允许再次启动。",
              });
            }
          },
          codexCliLaunchTimeoutMs,
        );
        codexCliState.launchSubmitFrameId = ctx.lifecycle.frame("codex_cli_launch_submit", () => {
          codexCliState.launchSubmitFrameId = 0;
          if (!codexCliState.open || codexCliState.launchRequestId !== requestId) return;
          const submitted = submitSettingsCommand(
            launchCommand,
            "正在打开终端并启动 Codex CLI...",
            { preserveOverlay: true },
          );
          if (!submitted) {
            clearCodexCliLaunchLifecycle();
            codexCliState.launchRequestId = "";
            codexCliState.launchCancelRequestId = "";
            codexCliState.launchStartedAt = 0;
            codexCliState.pendingLaunchState = null;
            if (codexCliIsQuickLaunch()) {
              renderCodexCliQuickLaunch("error", "启动请求未能提交，请检查 HUD 连接后重试。");
            } else {
              closeSettingsConfirm();
            }
            if (launch) launch.disabled = false;
          }
        });
        return true;
      }

      function launchCodexCliFromDialog() {
        const layer = codexCliDialogLayer();
        if (!layer) return false;
        codexCliReadControls();
        const command = String(layer.querySelector('[data-codex-cli-field="command"]')?.value || "");
        return launchCodexCliWithState(command);
      }

      function launchCodexCliFromQuickState() {
        if (!codexCliIsQuickLaunch() || !codexCliState.options) return false;
        codexCliState.commandEdited = false;
        codexCliState.commandText = "";
        return launchCodexCliWithState(codexCliCommandText());
      }

      function chatTestCodexCliFromDialog() {
        const layer = codexCliDialogLayer();
        if (!layer) return false;
        const model = String(
          layer.querySelector('[data-codex-cli-field="chatModel"]')?.value || "",
        ).trim();
        const resultNode = layer.querySelector('[data-codex-cli-chat-result="true"]');
        const chatButton = layer.querySelector('[data-action="codex-cli-chat-test"]');
        if (!model) {
          if (resultNode) resultNode.textContent = "请输入自定义模型名称。";
          return false;
        }
        if (!codexCliState.provider) {
          if (resultNode) resultNode.textContent = "当前 Provider 不可用。";
          return false;
        }
        if (resultNode) resultNode.textContent = "正在发送聊天测试...";
        if (chatButton) chatButton.disabled = true;
        submitSettingsCommand(
          {
            action: "codexCliChatTest",
            provider: codexCliState.provider,
            model,
            message: "hi",
            requestId: typedSettingsRequestId("codex-cli-chat-test"),
          },
          "正在发送聊天测试...",
          { preserveOverlay: true },
        );
        return true;
      }

      function applyCodexCliCommandStatus(status) {
        if (!status || typeof status !== "object") return;
        const action = String(status.action || "");
        if (action === "codexCliLaunchPending" && codexCliState.open) {
          const expected = String(codexCliState.launchRequestId || "");
          const received = String(status.requestId || "");
          if (!expected || !received || expected !== received) return;
          if (codexCliIsQuickLaunch()) {
            renderCodexCliQuickLaunch("launching");
          } else {
            setSettingsLoadingText({
              kicker: "正在启动",
              title: "正在打开终端",
              body: "启动命令已提交，正在等待终端响应。",
            });
          }
          return;
        }
        if (action === "codexCliLaunchCancel" && codexCliState.open) {
          const expectedCancel = String(codexCliState.launchCancelRequestId || "");
          const receivedCancel = String(status.requestId || "");
          const expectedLaunch = String(codexCliState.launchRequestId || "");
          const receivedLaunch = String(status.launchRequestId || "");
          if (!expectedCancel || !receivedCancel || expectedCancel !== receivedCancel) return;
          if (!expectedLaunch || !receivedLaunch || expectedLaunch !== receivedLaunch) return;
          if (status.cancelAccepted === true) {
            renderCodexCliQuickLaunch("stopping");
          } else if (status.spawnCommitted === true) {
            codexCliState.launchCancelRequestId = "";
            renderCodexCliQuickLaunch("committed");
          } else {
            codexCliState.launchCancelRequestId = "";
            renderCodexCliQuickLaunch("error", String(status.message || "停止请求未能匹配当前启动。"));
          }
          return;
        }
        if (action === "codexCliFetchModels" && codexCliState.open && !codexCliIsQuickLaunch()) {
          const expected = String(codexCliState.modelsRequestId || "");
          const received = String(status.requestId || "");
          if (!expected || !received || expected !== received) return;
          const reopenPicker = codexCliState.reopenModelPickerAfterFetch;
          codexCliState.modelsFetching = false;
          codexCliState.modelsRequestId = "";
          codexCliState.reopenModelPickerAfterFetch = false;
          const payload = status.codexCliModels;
          if (String(status.kind || "") === "error" || !payload) {
            codexCliState.modelsFetched = false;
            codexCliState.modelsError = status?.message || "模型列表获取失败。";
          } else {
            codexCliState.modelsFetched = true;
            codexCliState.modelsError = "";
            codexCliState.models = Array.isArray(payload.models)
              ? payload.models.filter(Boolean).map(String)
              : [];
          }
          syncCodexCliModelDiscoveryState({ syncOptions: true, reopenPicker });
          return;
        }
        if (action === "codexCliChatTest" && codexCliState.open && !codexCliIsQuickLaunch()) {
          const result = status?.codexCliChatTest;
          const resultNode = codexCliDialogLayer()?.querySelector('[data-codex-cli-chat-result="true"]');
          const chatButton = codexCliDialogLayer()?.querySelector('[data-action="codex-cli-chat-test"]');
          if (chatButton) chatButton.disabled = false;
          const ok = result?.ok === true;
          const reply = String(result?.reply || "").trim();
          const error = String(result?.error || "").trim();
          if (resultNode) {
            if (ok) {
              resultNode.textContent = `模型 ${result?.model || "?"} 可用：${reply}`;
              resultNode.classList.remove("codex-usage-hud-codex-cli-chat-result-error");
            } else {
              resultNode.textContent = error || "聊天测试失败。";
              resultNode.classList.add("codex-usage-hud-codex-cli-chat-result-error");
            }
          }
          if (ok && result?.model) {
            // 测试成功的模型直接作为启动模型选择，便于直接用该模型启动。
            codexCliState.model = String(result.model).trim();
            codexCliState.chatTestOk = true;
            renderCodexCliDialog();
          }
          return;
        }
        if (action === "codexCliDiscover" && codexCliState.open) {
          const expected = String(codexCliState.requestId || "");
          const received = String(status.requestId || "");
          if (!expected || !received || expected !== received) return;
          codexCliState.requestId = "";
          if (String(status.kind || "") === "error" || !status.codexCli) {
            if (codexCliIsQuickLaunch()) {
              renderCodexCliQuickLaunch("error", String(status.message || "无法读取本机终端和工作目录。"));
            }
            return;
          }
          codexCliState.options = status.codexCli;
          codexCliPersistActiveProfile(
            status.codexCli.provider || codexCliState.provider,
            status.codexCli.profile,
          );
          const proxy = status.codexCli.proxy || {};
          codexCliState.terminalId = String(status.codexCli.defaultTerminal || "");
          codexCliState.useProxy = proxy.enabled === true;
          codexCliState.proxyPort = String(proxy.port || "7897");
          codexCliState.permission = String(status.codexCli.defaultPermission || "full");
          codexCliState.resume = false;
          codexCliState.workdir = "";
          codexCliState.workdirCustom = false;
          codexCliState.noProject = false;
          codexCliState.migratedWorkdirs = false;
          codexCliState.commandText = "";
          codexCliState.commandEdited = false;
          const persistedLaunchState = codexCliPersistedLaunchState();
          if (codexCliIsQuickLaunch()) {
            const validatedLaunchState = codexCliValidatedQuickLaunchState(
              persistedLaunchState,
              status.codexCli,
            );
            if (!validatedLaunchState) {
              openCodexCliQuickLaunchConfiguration();
              return;
            }
            applyCodexCliPersistedLaunchState(validatedLaunchState);
            if (codexCliState.requestedWorkdir && !codexCliApplyRequestedWorkdir()) {
              openCodexCliQuickLaunchConfiguration();
              return;
            }
            renderCodexCliQuickLaunch("validating");
            codexCliState.quickLaunchFrameId = ctx.lifecycle.frame("codex_cli_quick_launch", () => {
              codexCliState.quickLaunchFrameId = 0;
              if (codexCliState.open && codexCliIsQuickLaunch()) launchCodexCliFromQuickState();
            });
          } else {
            applyCodexCliPersistedLaunchState(persistedLaunchState);
            codexCliApplyRequestedWorkdir();
            renderCodexCliDialog();
          }
          return;
        }
        if (action === "codexCliLaunch" && codexCliState.open) {
          const expected = String(codexCliState.launchRequestId || "");
          const received = String(status.requestId || "");
          if (!expected || !received || expected !== received) return;
          const finish = () => {
            if (codexCliState.launchRequestId !== received) return;
            const quickLaunch = codexCliIsQuickLaunch();
            const quickDismissed = codexCliState.quickLaunchDismissed;
            const pendingLaunchState = codexCliState.pendingLaunchState;
            clearCodexCliLaunchLifecycle();
            codexCliState.launchRequestId = "";
            codexCliState.launchCancelRequestId = "";
            codexCliState.launchStartedAt = 0;
            codexCliState.pendingLaunchState = null;
            const launch = codexCliDialogLayer()?.querySelector('[data-action="codex-cli-launch"]');
            closeSettingsConfirm();
            if (status.codexCliLaunchCancelled === true) {
              closeCodexCliDialog();
            } else if (String(status.kind || "") !== "error" && status.codexCliLaunch) {
              codexCliPersistLaunchState(pendingLaunchState);
              codexCliPersistRecentWorkdir(pendingLaunchState);
              closeCodexCliDialog();
            } else if (quickLaunch && !quickDismissed && codexCliQuickLaunchConfigurationInvalid(status)) {
              openCodexCliQuickLaunchConfiguration();
            } else if (quickLaunch && !quickDismissed) {
              renderCodexCliQuickLaunch(
                "error",
                String(status.message || "Codex CLI 启动失败，请检查命令、终端和工作目录。"),
              );
            } else if (quickLaunch) {
              closeCodexCliDialog();
            } else if (launch) {
              launch.disabled = false;
              const statusNode = codexCliDialogLayer()?.querySelector('[data-codex-cli-status="true"]');
              if (statusNode) statusNode.textContent = String(status.message || "Codex CLI 启动失败，请检查命令和终端设置。");
            }
          };
          const elapsed = Math.max(0, Date.now() - Number(codexCliState.launchStartedAt || Date.now()));
          if (codexCliState.launchTimeoutTimerId) {
            ctx.lifecycle.clearTimeout(codexCliState.launchTimeoutTimerId);
            codexCliState.launchTimeoutTimerId = 0;
          }
          const remaining = codexCliLaunchMinVisibleMs - elapsed;
          if (remaining > 0) {
            if (codexCliState.launchMinVisibleTimerId) return;
            codexCliState.launchMinVisibleTimerId = ctx.lifecycle.timeout(
              "codex_cli_launch_min_visible",
              finish,
              remaining,
            );
            return;
          }
          finish();
        }
      }

      function settingsChromeMarkup() {
        return `
          <div id="${settingsModalId}" class="codex-usage-hud-settings-modal" hidden></div>
          ${composerBadgeEnabled
            ? `<div class="codex-usage-hud-token-breakdown" data-field="requestComposerBreakdown" role="tooltip" hidden></div>`
            : ""}
          <div class="codex-usage-hud-runtime-errors" data-field="runtimeErrorsPanel" hidden></div>
          ${restReminderToastMarkup()}
        `;
      }

      function loadPersistedSupportImages() {
        try {
          const raw = JSON.parse(ctx.storage.read(localStorage, supportImagesStorageKey, "[]"));
          if (!Array.isArray(raw)) return [];
          return raw.filter((item) => (
            item
            && typeof item === "object"
            && typeof item.src === "string"
            && item.src.startsWith("data:image/")
          ));
        } catch (_) {
          return [];
        }
      }

      function persistSupportImages(images) {
        try {
          const items = Array.isArray(images) ? images.filter(Boolean) : [];
          if (!items.length) return;
          ctx.storage.write(localStorage, supportImagesStorageKey, JSON.stringify(items));
        } catch (_) {}
      }

      function defaultHudSettings() {
        return {
          daily_budget_usd: 100,
          weekly_budget_usd: 400,
          daily_reset_time: "10:00",
          weekly_reset_weekday: 3,
          weekly_reset_time: "10:00",
          display_mode: "renderer",
          work_overlay_max_items: 6,
          work_overlay_side: "right",
          work_overlay_backend: desktopOverlayDependency().selectedBackend || "pyside6",
          pricing_url: "",
          budget_thresholds: [0.5, 0.8, 0.9, 1.0],
          weekly_adjustment_usd: 0,
          provider_settings: {},
          provider_order: [],
          provider_scope_mode: "all",
          selected_providers: [],
          notification_only_providers: [],
          quick_launch_providers: [],
          provider_registry: {},
          app_provider: "",
          support_url: "https://github.com/fengbuming/codex-usage-hud",
          stop_hud_on_lock_screen: false,
          provider_gateway_enabled: false,
          force_fast_requests: false,
          rest_reminder_enabled: false,
          rest_reminder_interval_minutes: 45,
          rest_reminder_break_minutes: 2,
          rest_reminder_postpone_minutes: 10,
          rest_reminder_idle_reset_minutes: 0,
          rest_reminder_work_start_time: "09:00",
          rest_reminder_work_end_time: "18:00",
          rest_reminder_lunch_enabled: true,
          rest_reminder_lunch_start_time: "12:00",
          rest_reminder_lunch_end_time: "13:30",
          model_prices: {},
          default_model_prices: {},
          pricing_versions: [],
          pricing_audit: [],
        };
      }

      function hudSettingsFromPayload() {
        const raw = currentPayload()?.settings || {};
        return { ...defaultHudSettings(), ...(raw && typeof raw === "object" ? raw : {}) };
      }

      function normalizePriceModel(value) {
        const raw = String(value || "").trim().toLowerCase().replace(/-\\d{4}-\\d{2}-\\d{2}$/, "");
        // Model ids may carry a "<provider>/" scope (e.g. "custom/gpt-5.4"); the
        // same model must not look like a different one per provider.
        return raw.includes("/") ? raw.slice(raw.lastIndexOf("/") + 1) : raw;
      }

      function pricingBareModelId(value) {
        // Display counterpart of normalizePriceModel: keep the original casing
        // but drop the provider scope so a model renders once.
        const raw = String(value || "").trim();
        if (!raw.includes("/")) return raw;
        return raw.slice(raw.lastIndexOf("/") + 1).trim() || raw;
      }

      function pricingCachedRows(rows, keyOf) {
        // pending_* caches written before the provider scope was collapsed still
        // carry one row per provider; fold them back to one row per model.
        const seen = new Set();
        const result = [];
        for (const row of rows) {
          if (!row || typeof row !== "object") continue;
          const normalized = { ...row, model: pricingBareModelId(row.model || row.model_pattern || "") };
          const key = keyOf(normalized);
          if (!key || seen.has(key)) continue;
          seen.add(key);
          result.push(normalized);
        }
        return result;
      }

      function priceModelPatternMatches(pattern, model) {
        const normalizedPattern = normalizePriceModel(pattern);
        const normalizedModel = normalizePriceModel(model);
        if (!normalizedPattern || !normalizedModel) return false;
        if (normalizedPattern.includes("*") || normalizedPattern.includes("?")) {
          const regexText = Array.from(normalizedPattern).map((char) => {
            if (char === "*") return ".*";
            if (char === "?") return ".";
            return char.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&");
          }).join("");
          const regex = new RegExp(`^${regexText}$`);
          return regex.test(normalizedModel);
        }
        return normalizedModel === normalizedPattern || normalizedModel.startsWith(`${normalizedPattern}-`);
      }

      function configuredPriceModels(settings) {
        const prices = settings?.model_prices && typeof settings.model_prices === "object" ? settings.model_prices : {};
        return Object.entries(prices).map(([key, price]) => String(price?.model_pattern || price?.model || key || "").trim()).filter(Boolean);
      }

      function observedPriceModels(provider = "") {
        const payload = currentPayload() || {};
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const weeklyModels = payload.observedModelsByProvider?.[normalizedProvider];
        const values = Array.isArray(weeklyModels) ? [...weeklyModels] : [];
        const activeProvider = String(payload.activeSessionProvider || payload.settings?.app_provider || "").trim().toLowerCase();
        if (!normalizedProvider || normalizedProvider === activeProvider) {
          if (payload.model) values.push(payload.model);
          if (Array.isArray(payload.observedModels)) values.push(...payload.observedModels);
        }
        const seen = new Set();
        return values.map((item) => String(item || "").trim()).filter((item) => {
          if (!item || item === "n/a") return false;
          const key = normalizePriceModel(item);
          if (seen.has(key)) return false;
          seen.add(key);
          return true;
        });
      }

      function unknownPriceModels(settings, provider = settingsProviderDraft?.activeProvider || "") {
        const configured = configuredPriceModels(settings);
        return observedPriceModels(provider).filter(
          (model) => !configured.some((pattern) => priceModelPatternMatches(pattern, model))
        );
      }

      function settingsBridgeUrl() {
        return String(currentPayload()?.settingsBridgeUrl || "").replace(/\/+$/, "");
      }

      function settingsPathLabel() {
        return String(currentPayload()?.settingsPath || "");
      }

      function appVersion() {
        return String(currentPayload()?.appVersion || "unknown");
      }

      function currentUpdateState() {
        const raw = currentPayload()?.updateState || {};
        return raw && typeof raw === "object" ? raw : {};
      }

      function workOverlaySelectableMax() {
        const value = Number(currentPayload()?.workOverlaySelectableMax ?? 6);
        return Number.isFinite(value) && value >= 1 ? Math.round(value) : 6;
      }

      function desktopOverlayDependency() {
        const raw = currentPayload()?.desktopOverlayDependency || {};
        return raw && typeof raw === "object" ? raw : {};
      }

      function selectedWorkOverlayBackend(settings = currentPayload()?.settings) {
        const dependency = desktopOverlayDependency();
        const backend = String(settings?.work_overlay_backend || dependency.selectedBackend || "pyside6").toLowerCase();
        if (backend === "pyside6" && dependency.pyside6Selectable === false && dependency.rustAvailable) {
          return "rust";
        }
        return backend;
      }

      function desktopOverlayDependencyHtml(backendOverride = "") {
        const dependency = desktopOverlayDependency();
        const selectedBackend = backendOverride || selectedWorkOverlayBackend();
        const installed = !!dependency.installed;
        const rustAvailable = !!dependency.rustAvailable;
        const installing = !!dependency.installing;
        const requiresRestart = !!dependency.requiresRestart;
        const canInstall = !!dependency.canInstall;
        const version = String(dependency.version || "").trim();
        if (selectedBackend === "rust") {
          return `
            <div class="codex-usage-hud-overlay-dependency" data-installed="${rustAvailable}" title="Rust 原生会话气泡">
              <span class="codex-usage-hud-overlay-dependency-state">${rustAvailable ? "已就绪" : "未构建"}</span>
              <span class="codex-usage-hud-overlay-dependency-version">Rust 原生</span>
            </div>
          `;
        }
        if (installed) {
          return `
            <div class="codex-usage-hud-overlay-dependency" data-installed="true" title="保存后显示方形进度气泡；会话完成后收起为圆形总结。">
              <span class="codex-usage-hud-overlay-dependency-state">已安装</span>
              <span class="codex-usage-hud-overlay-dependency-version">${escapeHtml(version ? `PySide6 ${version}` : "PySide6 可用")}</span>
            </div>
          `;
        }
        const actions = [];
        if (canInstall && !installing) {
          actions.push('<button type="button" class="codex-usage-hud-settings-link" data-action="settings-install-desktop-overlay">立即安装</button>');
        }
        if (!requiresRestart) {
          actions.push('<button type="button" class="codex-usage-hud-settings-link" data-action="settings-enable-desktop-overlay">启用气泡</button>');
        } else {
          actions.push('<button type="button" class="codex-usage-hud-settings-link" data-action="settings-restart">立即重启</button>');
        }
        const stateText = installing ? "正在安装" : (requiresRestart ? "需要重启" : "未安装");
        const noteText = installing
          ? "后台安装中"
          : (requiresRestart ? "重启后生效" : "需 PySide6");
        return `
          <div class="codex-usage-hud-overlay-dependency" data-installed="false" title="${escapeHtml(
            installing
              ? "气泡组件正在后台安装；完成后可启用。"
              : (requiresRestart
                ? "安装完成后重启 HUD，才能显示会话进度气泡。"
                : "会话进度气泡需要 PySide6 桌面组件。")
          )}">
            <span class="codex-usage-hud-overlay-dependency-state">${stateText}</span>
            <span class="codex-usage-hud-overlay-dependency-note">${escapeHtml(noteText)}</span>
            <div class="codex-usage-hud-overlay-dependency-actions">${actions.join("")}</div>
          </div>
        `;
      }

      function syncDesktopOverlayDependency() {
        const modal = document.getElementById(settingsModalId);
        const node = modal?.querySelector('[data-desktop-overlay-dependency="true"]');
        const backend = modal?.querySelector('[data-setting-key="work_overlay_backend"]')?.value || "";
        if (node) node.innerHTML = desktopOverlayDependencyHtml(backend);
      }

      function updateStateFromPayload(payload) {
        const raw = payload?.updateState || {};
        return raw && typeof raw === "object" ? raw : {};
      }

      function updateActionGlyph(state) {
        return String(state?.icon || "download") === "install" ? "⇪" : "↓";
      }

      function renderUpdateButtons(root, payload) {
        const state = updateStateFromPayload(payload);
        const visible = !!state?.visible;
        root.querySelectorAll('[data-action="update-action"]').forEach((node) => {
          if (!(node instanceof HTMLButtonElement)) return;
          node.hidden = !visible;
          if (!visible) {
            node.removeAttribute("title");
            node.removeAttribute("aria-label");
            node.dataset.state = "";
            node.dataset.icon = "";
            return;
          }
          const title = String(state?.title || state?.message || "发现新版本");
          node.textContent = updateActionGlyph(state);
          node.title = title;
          node.setAttribute("aria-label", title);
          node.dataset.state = String(state?.phase || "");
          node.dataset.icon = String(state?.icon || "download");
        });
      }

      function thresholdText(settings) {
        const items = Array.isArray(settings.budget_thresholds) ? settings.budget_thresholds : [];
        return items.map((value) => Number(value || 0)).filter((value) => value > 0).join(",");
      }

      const priceModelCollator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

      function comparePriceModels(left, right) {
        return priceModelCollator.compare(pricingBareModelId(right), pricingBareModelId(left));
      }

      function priceRowsHtml(settings) {
        const prices = settings.model_prices && typeof settings.model_prices === "object" ? settings.model_prices : {};
        const entries = Object.entries(prices);
        if (!entries.length) entries.push(["gpt-5.6-sol", { input: 5, output: 30, cached_input: 0.5, cache_write: 6.25 }]);
        entries.sort(([leftKey, left], [rightKey, right]) =>
          comparePriceModels(left?.model || leftKey, right?.model || rightKey),
        );
        return entries.map(([key, price]) => {
          const model = String(price?.model || key || "");
          const provider = String(price?.provider || "");
          const baseUrl = String(price?.base_url || price?.baseUrl || "");
          return `
          <div class="codex-usage-hud-price-row" data-price-row="true" data-price-key="${escapeHtml(key)}" data-price-model="${escapeHtml(model)}" data-price-provider="${escapeHtml(provider)}" data-price-base-url="${escapeHtml(baseUrl)}">
            <input data-price-field="model" value="${escapeHtml(model)}" aria-label="模型">
            <input data-price-field="input" type="number" min="0" step="0.000001" value="${escapeHtml(price?.input ?? 0)}" aria-label="输入单价">
            <input data-price-field="cached_input" type="number" min="0" step="0.000001" value="${escapeHtml(price?.cached_input ?? 0)}" aria-label="缓存读取单价">
            <input data-price-field="cache_write" type="number" min="0" step="0.000001" value="${escapeHtml(price?.cache_write ?? 0)}" aria-label="缓存写入单价">
            <input data-price-field="output" type="number" min="0" step="0.000001" value="${escapeHtml(price?.output ?? 0)}" aria-label="输出单价">
            <input class="codex-usage-hud-price-advanced" data-price-field="provider" value="${escapeHtml(provider)}" aria-label="渠道">
            <input class="codex-usage-hud-price-advanced" data-price-field="base_url" value="${escapeHtml(baseUrl)}" aria-label="Base URL">
          </div>
        `;
        }).join("");
      }

      function detectedPriceModelsHtml(settings, provider = settingsProviderDraft?.activeProvider || "") {
        const models = unknownPriceModels(settings, provider).sort(comparePriceModels);
        if (!models.length) return "";
        return `
          <div class="codex-usage-hud-price-detected">
            <span>以下模型未添加单价，已跳过金额计算（点击添加）</span>
            ${models.map((model) => `<button type="button" class="codex-usage-hud-settings-action" data-action="settings-add-detected-model" data-model="${escapeHtml(model)}">${escapeHtml(model)}</button>`).join("")}
          </div>
        `;
      }

      function settingsProviderNames(settings) {
        const rawRegistry = settings.provider_registry && typeof settings.provider_registry === "object" ? settings.provider_registry : {};
        // Recent-session discovery is useful for accounting, but a provider
        // that has no persisted config must not return to the switch menu after
        // the user deleted it.
        const registry = Object.fromEntries(Object.entries(rawRegistry).filter(([, entry]) => entry?.historicalOnly !== true));
        const providerSettings = settings.provider_settings && typeof settings.provider_settings === "object" ? settings.provider_settings : {};
        // config.toml 顶层 model_provider（稳定默认）优先；app_provider 会被
        // 活跃会话供应商观察覆盖，不用于「默认」语义。
        const appProvider = String(
          settings.default_provider || settings.app_provider || ""
        ).trim().toLowerCase();
        const providerOrder = Array.isArray(settings.provider_order) ? settings.provider_order : [];
        const available = new Set(
          [...Object.keys(providerSettings), ...Object.keys(registry), appProvider]
            .map((provider) => String(provider || "").trim().toLowerCase())
            .filter(Boolean),
        );
        const names = [];
        const seen = new Set();
        const append = (values) => values.forEach((value) => {
          const provider = String(value || "").trim().toLowerCase();
          if (!provider || seen.has(provider) || providerDeleteUiState.has(provider)) return;
          seen.add(provider);
          names.push(provider);
        });
        // provider_order is the persisted append-only order. Older settings
        // may not have it, so provider_settings remains the first fallback;
        // registry-only providers are appended after both sources.
        append(providerOrder.filter((provider) => available.has(String(provider || "").trim().toLowerCase())));
        append(Object.keys(providerSettings));
        append(Object.keys(registry));
        append(appProvider ? [appProvider] : []);
        return appProvider
          ? [appProvider, ...names.filter((provider) => provider !== appProvider)]
          : names;
      }

      function cloneSettingsPriceTable(value) {
        const prices = value && typeof value === "object" ? value : {};
        return Object.fromEntries(Object.entries(prices).map(([key, price]) => [
          key,
          price && typeof price === "object" ? { ...price } : {},
        ]));
      }

      // 供应商显示名称：优先取未保存草稿中的名称，其次 config.toml 的 name 键，
      // 缺省时回退 Provider ID（默认名称与 Provider ID 一致）。
      function providerDisplayName(settings, provider) {
        const normalized = String(provider || "").trim().toLowerCase();
        if (!normalized) return "";
        const draftName = String(codexProviderDrafts.get(normalized)?.name || "").trim();
        if (draftName) return draftName;
        return providerRegistryDisplayName(settings, normalized);
      }

      function suggestedProviderEnvironmentKey(provider) {
        const normalized = String(provider || "")
          .trim()
          .replace(/[^A-Za-z0-9]+/g, "_")
          .replace(/^_+|_+$/g, "")
          .toUpperCase();
        // 环境变量名必须以字母或下划线开头；数字开头的 Provider ID（如 123abc）
        // 自动生成的键名如果保持数字开头，会同时被前端和 codex_provider_config 的
        // ENVIRONMENT_KEY_PATTERN 拒绝且提示不可见，表现为「添加」无反应。
        const prefix = /^[0-9]/.test(normalized) ? "_" : "";
        return `${prefix}${normalized || "PROVIDER"}_API_KEY`;
      }

      function suggestedProviderIdFromBaseUrl(baseUrl) {
        const raw = String(baseUrl || "").trim();
        if (!raw) return "";
        let hostname = "";
        try {
          const candidate = /^[A-Za-z][A-Za-z\d+.-]*:\/\//.test(raw)
            ? raw
            : `https://${raw}`;
          hostname = new URL(candidate).hostname;
        } catch {
          hostname = raw
            .replace(/^[A-Za-z][A-Za-z\d+.-]*:\/\//, "")
            .split(/[/?#]/, 1)[0]
            .replace(/:\d+$/, "");
        }
        const parts = hostname
          .replace(/^\[|\]$/g, "")
          .split(".")
          .map((part) => part.trim().toLowerCase())
          .filter(Boolean);
        if (parts.length < 2) return "";
        const provider = parts[parts.length - 2];
        return /^[a-z0-9_-]+$/.test(provider) ? provider : "";
      }

      // Base URL 输入规范化（纯 UI 动作）：去掉首尾空白与尾部斜杠，
      // 未以 /v1 结尾（忽略大小写）时自动补上 /v1。
      function normalizeProviderBaseUrlInput(value) {
        const trimmed = String(value || "").trim().replace(/\/+$/, "");
        if (!trimmed) return "";
        return /\/v1$/i.test(trimmed) ? trimmed : `${trimmed}/v1`;
      }

      function tomlBasicStringEscape(value) {
        return String(value || "").replace(/\\/g, "\\\\").replace(/"/g, '\\"');
      }

      function defaultProviderSectionText(provider, baseUrl, envKey, { isDefault = false } = {}) {
        const normalizedProvider = String(provider || "").trim().toLowerCase() || "provider-id";
        const lines = [
          "[model_providers." + normalizedProvider + "]",
          "name = \"" + tomlBasicStringEscape(normalizedProvider) + "\"",
          "base_url = \"" + tomlBasicStringEscape(baseUrl) + "\"",
          "wire_api = \"responses\"",
        ];
        if (!isDefault) lines.splice(3, 0, "env_key = \"" + tomlBasicStringEscape(envKey) + "\"");
        return lines.join("\n");
      }

      function providerSectionBasicString(text, key) {
        const escapedKey = String(key || "").replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&");
        const match = String(text || "").match(new RegExp("^[\t ]*" + escapedKey + "[\t ]*=[\t ]*\"((?:\\.|[^\"\\\r\n])*)\"", "m"));
        if (!match && key === "env_key") {
          return String(text || "").match(/^# codex-hud-env-key: ([A-Za-z_][A-Za-z0-9_]*)\r?$/m)?.[1] || "";
        }
        if (!match) return "";
        return match[1].replace(/\\(["\\])/g, "$1");
      }

      function setProviderSectionBasicString(text, key, value) {
        if (key === "env_key" && /^# codex-hud-env-key:/m.test(String(text || ""))) {
          return String(text || "").replace(/^# codex-hud-env-key:[^\r\n]*/m, `# codex-hud-env-key: ${String(value || "").trim()}`);
        }
        const escapedKey = String(key || "").replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&");
        const escapedValue = tomlBasicStringEscape(value);
        const pattern = new RegExp("^([\t ]*" + escapedKey + "[\t ]*=[\t ]*)\"(?:\\.|[^\"\\\r\n])*\"([\t ]*(?:#.*)?)$", "m");
        if (pattern.test(String(text || ""))) {
          return String(text || "").replace(pattern, "$1\"" + escapedValue + "\"$2");
        }
        const newline = String(text || "").includes("\r\n") ? "\r\n" : "\n";
        const suffix = String(text || "").endsWith("\n") || String(text || "").endsWith("\r") ? "" : newline;
        return String(text || "") + suffix + key + " = \"" + escapedValue + "\"";
      }

      function setProviderSectionHeader(text, provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const header = "[model_providers." + normalizedProvider + "]";
        const pattern = /^[\t ]*\[model_providers\.[A-Za-z0-9_-]+\][\t ]*(?:#.*)?/;
        if (pattern.test(String(text || ""))) return String(text || "").replace(pattern, header);
        return defaultProviderSectionText(normalizedProvider, "", suggestedProviderEnvironmentKey(normalizedProvider));
      }

      function providerSectionHeaderId(text) {
        const match = String(text || "").match(/^[\t ]*\[model_providers\.([A-Za-z0-9_-]+)\][\t ]*(?:#.*)?/m) || "";
        return (match && match[1]) ? match[1].toLowerCase() : "";
      }

      function syncProviderSectionFromFields(layer) {
        const idNode = layer?.querySelector('[data-provider-config-field="provider_id"]');
        const nameNode = layer?.querySelector('[data-provider-config-field="name"]');
        const baseUrlNode = layer?.querySelector('[data-provider-config-field="base_url"]');
        const envNode = layer?.querySelector('[data-provider-config-field="env_key"]');
        const sectionNode = layer?.querySelector('[data-provider-config-field="section_text"]');
        if (!sectionNode) return;
        const id = String(idNode?.value || "provider-id").trim().toLowerCase();
        const previous = String(sectionNode.value);
        const previousHeaderId = providerSectionHeaderId(previous);
        const previousName = providerSectionBasicString(previous, "name");
        let text = setProviderSectionHeader(previous, id);
        if (nameNode) {
          // 名称字段为唯一事实来源；留空时回退为 Provider ID（默认名称与 ID 一致）。
          text = setProviderSectionBasicString(text, "name", String(nameNode.value || "").trim() || id);
        } else if (previousName === previousHeaderId && previousName !== id) {
          // name 仅在仍等于原 Provider ID（即未手动自定义过）时跟随联动同步，
          // 避免覆盖用户自行填写的供应商显示名称。
          text = setProviderSectionBasicString(text, "name", id);
        }
        text = setProviderSectionBasicString(text, "base_url", baseUrlNode?.value || "");
        text = setProviderSectionBasicString(text, "env_key", envNode?.value || "");
        sectionNode.value = text;
      }

      function syncProviderFieldsFromSection(layer) {
        const nameNode = layer?.querySelector('[data-provider-config-field="name"]');
        const baseUrlNode = layer?.querySelector('[data-provider-config-field="base_url"]');
        const envNode = layer?.querySelector('[data-provider-config-field="env_key"]');
        const sectionNode = layer?.querySelector('[data-provider-config-field="section_text"]');
        if (!sectionNode) return;
        const name = providerSectionBasicString(sectionNode.value, "name");
        const baseUrl = providerSectionBasicString(sectionNode.value, "base_url");
        const envKey = providerSectionBasicString(sectionNode.value, "env_key");
        if (nameNode && name) nameNode.value = name;
        if (baseUrlNode && baseUrl) baseUrlNode.value = baseUrl;
        if (envNode && envKey) envNode.value = envKey;
      }

      function codexProviderDraftFromSettings(settings, provider) {
        const detail = settings.provider_registry?.[provider] || {};
        const defined = detail.defined === true;
        return {
          providerId: provider,
          name: String(detail.name || "").trim(),
          baseUrl: String(detail.baseUrl || ""),
          envKey: String(
            detail.envKey
            || ((detail.usesExperimentalBearer === true || !defined)
              ? suggestedProviderEnvironmentKey(provider)
              : ""),
          ),
          configText: String(detail.configText || ""),
          useProxy: detail.useProxy === true,
          proxyPort: String(detail.proxyPort || "7897"),
          desktopModel: String(detail.desktopModel || ""),
          desktopModels: Array.isArray(detail.desktopModels)
            ? detail.desktopModels.map((model) => String(model || "").trim()).filter(Boolean)
            : [String(detail.desktopModel || "").trim()].filter(Boolean),
          backgroundModelMappings: detail.backgroundModelMappings || {},
          apiKey: "",
          currentApiKey: String(detail.apiKey || ""),
          isNew: !defined,
          hasApiKey: detail.hasApiKey === true,
          originalEnvKey: String(detail.envKey || ""),
        };
      }

      function providerApiKeyForEditor(target, registryEntry = {}) {
        const draftApiKey = String(target?.apiKey || "");
        const registryApiKey = String(registryEntry.apiKey || "");
        if (target?.isNew && draftApiKey) {
          if (registryApiKey === draftApiKey && registryEntry.hasApiKey === true) {
            target.isNew = false;
          } else {
            return draftApiKey;
          }
        }
        if (Object.prototype.hasOwnProperty.call(registryEntry, "apiKey")) {
          return registryApiKey;
        }
        if (registryEntry.hasApiKey === false) return "";
        return String(draftApiKey || target?.currentApiKey || "");
      }

      function ensureCodexProviderDraft(settings, provider) {
        const normalized = String(provider || "").trim().toLowerCase();
        if (!normalized) return null;
        if (!codexProviderDrafts.has(normalized)) {
          codexProviderDrafts.set(
            normalized,
            codexProviderDraftFromSettings(settings, normalized),
          );
        }
        return codexProviderDrafts.get(normalized);
      }

      function canonicalSettingsPriceTable(value, provider = "") {
        const prices = value && typeof value === "object" ? value : {};
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const result = {};
        const identities = new Map();
        const priorities = new Map();
        Object.entries(prices).forEach(([key, rawPrice]) => {
          const price = rawPrice && typeof rawPrice === "object" ? { ...rawPrice } : {};
          const model = String(price.model || key || "").trim();
          if (!model) return;
          const explicitProvider = String(price.provider || "").trim().toLowerCase();
          const baseUrl = String(price.base_url || price.baseUrl || "").trim().replace(/\/+$/, "");
          const scopedKey = `${normalizedProvider}/${model}`;
          const isCurrentProviderRow = !!normalizedProvider && (
            explicitProvider === normalizedProvider
            || (!explicitProvider && String(key || "").toLowerCase() === scopedKey.toLowerCase())
          );
          const identity = `${normalizePriceModel(model)}\u0000${baseUrl.toLowerCase()}`;
          // Preserve the key for Base URL-specific rows; only unscoped rows
          // collapse to their model identity.
          let canonicalKey = baseUrl ? key : model;
          const existingIdentity = identities.get(canonicalKey);
          if (existingIdentity && existingIdentity !== identity) {
            canonicalKey = `${baseUrl ? `${baseUrl}/` : ""}${model}`;
          }
          const priority = explicitProvider === normalizedProvider
            ? 3
            : isCurrentProviderRow
              ? 2
              : !explicitProvider
                ? 1
                : 0;
          const previousKey = identities.get(identity);
          const previousPriority = priorities.get(identity) ?? -1;
          if (previousKey && priority < previousPriority) return;
          if (previousKey && previousKey !== canonicalKey) delete result[previousKey];
          result[canonicalKey] = price;
          identities.set(identity, canonicalKey);
          priorities.set(identity, priority);
        });
        return result;
      }

      function providerDraftFromSettings(settings, provider, enabled, notificationOnly) {
        const source = settings.provider_settings?.[provider] || {};
        return {
          enabled: !!enabled,
          notificationOnly: !!notificationOnly && !enabled,
          // 记录这条草稿的单价表来源，供 syncSettingsProviderDraftFromPayload 对账。
          priceSourceSignature: settingsProviderPriceSourceSignature(settings, provider),
          settings: {
            ...source,
            model_prices: settingsProviderPriceSourceTable(settings, provider),
            pricing_url: String(source.pricing_url ?? settings.pricing_url ?? ""),
            weekly_adjustment_usd: Number(source.weekly_adjustment_usd ?? settings.weekly_adjustment_usd ?? 0),
          },
        };
      }

      function ensureSettingsProviderDraft(settings, reset = false) {
        if (reset) {
          codexProviderDrafts.clear();
          codexProviderDirty.clear();
        }
        if (settingsProviderDraft && !reset) {
          const currentAppProvider = String(
            settings.default_provider || settings.app_provider || ""
          ).trim().toLowerCase();
          if (currentAppProvider) settingsProviderDraft.appProvider = currentAppProvider;
          return settingsProviderDraft;
        }
        const order = settingsProviderNames(settings);
        const appProvider = String(
          settings.default_provider || settings.app_provider || ""
        ).trim().toLowerCase();
        const providerSettings = settings.provider_settings && typeof settings.provider_settings === "object"
          ? settings.provider_settings
          : {};
        const selected = settings.provider_scope_mode === "custom"
          ? new Set((settings.selected_providers || []).map((provider) => String(provider || "").trim().toLowerCase()).filter(Boolean))
          : new Set(order);
        const notificationOnly = new Set(
          (settings.notification_only_providers || []).map((provider) => String(provider || "").trim().toLowerCase()).filter(Boolean)
        );
        const quickLaunchProviders = new Set(
          (settings.quick_launch_providers || []).map((provider) => String(provider || "").trim().toLowerCase()).filter(Boolean)
        );
        if (appProvider) selected.add(appProvider);
        const requestedProvider = String(window[settingsProviderName] || "").trim().toLowerCase();
        const activeProvider = order.includes(requestedProvider)
          ? requestedProvider
          : (order.includes(appProvider) ? appProvider : (order[0] || ""));
        settingsProviderDraft = {
          activeProvider,
          appProvider,
          order,
          quickLaunchProviders,
          providers: Object.fromEntries(order.map((provider) => {
            ensureCodexProviderDraft(settings, provider);
            // A payload received before runtime migration can still expose a
            // registry-only provider. Give it the same safe notification-only
            // default while its clean default price table is materialized.
            const isNewProvider = !Object.prototype.hasOwnProperty.call(providerSettings, provider);
            return [provider, providerDraftFromSettings(
              settings,
              provider,
              selected.has(provider) || provider === appProvider,
              (notificationOnly.has(provider) || (
                isNewProvider
                && settings.provider_scope_mode === "custom"
                && !selected.has(provider)
              )) && !selected.has(provider) && provider !== appProvider,
            )];
          })),
        };
        settingsDirtyProviders.clear();
        window[settingsProviderName] = activeProvider;
        return settingsProviderDraft;
      }

      // 草稿单价表的唯一来源：payload 里该供应商的 model_prices，缺省时回退顶层
      // legacy 表（与 providerDraftFromSettings 的取值规则完全一致）。
      function settingsProviderPriceSourceTable(settings, provider) {
        const normalized = String(provider || "").trim().toLowerCase();
        const source = settings?.provider_settings?.[normalized] || {};
        const modelPrices = source.model_prices && typeof source.model_prices === "object"
          ? source.model_prices
          : settings?.model_prices;
        return canonicalSettingsPriceTable(modelPrices, normalized);
      }

      // 供应商草稿的单价表来源指纹：记录这条草稿是从 payload 的哪一版单价表构建的。
      // 后台写入（价格导入 / 手动保存 / 外部改配置）之后 payload 会变、指纹随之变化，
      // 用它判断缓存草稿是否过期。只看单价本身，不受 pricing_url 等无关字段影响。
      function settingsProviderPriceSourceSignature(settings, provider) {
        const table = settingsProviderPriceSourceTable(settings, provider);
        return JSON.stringify(
          Object.entries(table)
            .map(([key, price]) => [key, pricingRowFingerprint(price, key)])
            .sort((left, right) => (left[0] < right[0] ? -1 : left[0] > right[0] ? 1 : 0)),
        );
      }

      // 设置域 payload 每次刷新都带着权威单价表，但已缓存的供应商草稿是创建时抓取的
      // 快照，不会自己失效：「检查价格更新 → 确认更新」在后台写入新单价后，设置界面
      // 的单价表会一直显示旧值，直到重开设置界面（或重启 HUD）才刷新。这里在每次
      // payload 到达时对账，只重建「单价表来源指纹确实变了」的供应商草稿。
      //
      // 代价是有界的：只在 settings 域推送时跑一次，每个供应商一次小表指纹比较；
      // 指纹没变就直接返回，不产生任何周期性工作。
      function syncSettingsProviderDraftFromPayload(settings = hudSettingsFromPayload()) {
        if (!settingsProviderDraft) return false;
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden) return false;
        const activeProvider = String(settingsProviderDraft.activeProvider || "").trim().toLowerCase();
        let activeChanged = false;
        let dirtyCleared = false;
        settingsProviderDraft.order.forEach((provider) => {
          const entry = settingsProviderDraft.providers[provider];
          if (!entry) return;
          const signature = settingsProviderPriceSourceSignature(settings, provider);
          if (signature === entry.priceSourceSignature) return;
          // 指纹变了说明配置里的单价已被后台改写，payload 现在才是权威值。此时草稿
          // 上残留的「未保存修改」已经过期，继续保留会让单价表永远停在旧值上，所以
          // 只在这条真实变更上清掉脏标记（而不是无条件清空用户的编辑状态）。
          if (settingsDirtyProviders.delete(provider)) dirtyCleared = true;
          settingsProviderDraft.providers[provider] = {
            ...providerDraftFromSettings(settings, provider, entry.enabled, entry.notificationOnly),
            // 保留草稿里的非单价字段（例如正在编辑的计费地址），只替换单价表。
            settings: {
              ...entry.settings,
              model_prices: settingsProviderPriceSourceTable(settings, provider),
            },
          };
          if (provider === activeProvider) activeChanged = true;
        });
        if (dirtyCleared) {
          renderSettingsProviderTabs();
          syncPricingApplyDirtyState();
          updateSettingsProviderDraftStatus();
        }
        if (!activeChanged) return dirtyCleared;
        // 只重绘当前供应商：其它供应商的草稿更新会在切换 tab 时自然生效，避免打断
        // 用户正在编辑的表单。
        if (settingsActiveTab === "settings") renderSettingsProviderEditor();
        return true;
      }

      function settingsProviderTabBadge(settings, provider) {
        const detail = settings.provider_registry?.[provider] || {};
        if (provider === settingsProviderDraft?.appProvider) return "App";
        if (detail.historicalOnly) return "历史";
        if (provider === "unknown") return "未知";
        return "";
      }

      function settingsProviderMeta(settings, provider) {
        const detail = settings.provider_registry?.[provider] || {};
        const profiles = Array.isArray(detail.profiles) ? detail.profiles.map((profile) => String(profile || "").trim()).filter(Boolean) : [];
        const parts = [];
        let tone = "";
        if (provider === settingsProviderDraft?.appProvider) {
          tone = "required";
        } else if (detail.historicalOnly) {
          parts.push("历史通道");
          tone = "historical";
        } else if (provider === "unknown") {
          parts.push("未知通道");
        }
        if (profiles.length) {
          parts.push(`${profiles.length > 1 ? "Profiles" : "Profile"}: ${profiles.join(", ")}`);
        }
        return { text: parts.join(" · "), tone };
      }

      function settingsProviderTabHtml(settings, provider) {
        const draft = ensureSettingsProviderDraft(settings);
        const badge = settingsProviderTabBadge(settings, provider);
        const dirty = settingsDirtyProviders.has(provider);
        const displayName = providerDisplayName(settings, provider);
        const missingPrices = unknownPriceModels(draft.providers[provider]?.settings, provider).length;
        return `
          <button type="button" class="codex-usage-hud-provider-tab" role="tab"
            data-action="settings-provider-tab" data-provider-tab="true" data-provider="${escapeHtml(provider)}"
            aria-selected="${provider === draft.activeProvider}"
            aria-label="切换到 Provider ${escapeHtml(displayName)}">
            <span>${escapeHtml(displayName)}</span>
            ${badge ? `<span class="codex-usage-hud-provider-tab-badge">${escapeHtml(badge)}</span>` : ""}
            <span class="codex-usage-hud-provider-tab-badge" data-missing-price-provider="${escapeHtml(provider)}" title="本周有模型未添加单价，已跳过金额计算" ${missingPrices ? "" : "hidden"}>缺价 ${missingPrices}</span>
            ${dirty ? '<span class="codex-usage-hud-provider-dirty-dot" aria-hidden="true"></span><span class="codex-usage-hud-settings-visually-hidden">有未保存修改</span>' : ""}
          </button>
        `;
      }

      function settingsProviderTabsHtml(settings) {
        const draft = ensureSettingsProviderDraft(settings);
        const appProvider = draft.appProvider && draft.order.includes(draft.appProvider)
          ? draft.appProvider
          : "";
        const railProviders = draft.order.filter((provider) => provider !== appProvider);
        const appTab = appProvider
          ? `<div class="codex-usage-hud-provider-tab-fixed" data-provider-tab-fixed="true">${settingsProviderTabHtml(settings, appProvider)}</div>`
          : "";
        const railTabs = railProviders.map((provider) => settingsProviderTabHtml(settings, provider)).join("");
        return `
          <div class="codex-usage-hud-provider-navigation" data-provider-navigation="true" role="tablist" aria-label="Provider">
            ${appTab}
            <div class="codex-usage-hud-provider-tab-viewport" data-provider-tab-viewport="true">
              <button type="button" class="codex-usage-hud-provider-nav-button" data-action="settings-provider-nav" data-direction="prev" aria-label="显示前一个 Provider" title="显示前一个 Provider" hidden>‹</button>
              <div class="codex-usage-hud-provider-tabs" data-provider-tabs="true">${railTabs}</div>
              <button type="button" class="codex-usage-hud-provider-nav-button" data-action="settings-provider-nav" data-direction="next" aria-label="显示后一个 Provider" title="显示后一个 Provider" hidden>›</button>
            </div>
          </div>
        `;
      }

      function settingsProviderEditorHtml(settings) {
        const draft = ensureSettingsProviderDraft(settings);
        const activeProvider = draft.activeProvider;
        const head = `
          <div class="codex-usage-hud-provider-editor-head">
            <div class="codex-usage-hud-price-title">模型单价</div>
            ${settingsProviderTabsHtml(settings)}
            <div class="codex-usage-hud-price-unit-wrap">
              <div class="codex-usage-hud-price-unit">USD / 1M tokens</div>
              <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-provider-add-action" data-action="settings-add-provider">新增供应商</button>
            </div>
          </div>
        `;
        const entry = draft.providers[activeProvider];
        if (!activeProvider || !entry) {
          return `${head}<div class="codex-usage-hud-provider-empty">尚未发现 Provider</div>`;
        }
        const providerSettings = entry.settings;
        const required = activeProvider === draft.appProvider;
        const providerRegistryEntry = settings.provider_registry?.[activeProvider] || {};
        const officialAccount = providerRegistryEntry.officialAccount === true;
        const quickLaunchEnabled = draft.quickLaunchProviders?.has(activeProvider) === true;
        const pricingDraftPending = settingsDirtyProviders.has(activeProvider);
        const meta = settingsProviderMeta(settings, activeProvider);
        const activeDisplayName = providerDisplayName(settings, activeProvider);
        const weeklyAdjustment = Number(providerSettings.weekly_adjustment_usd);
        const weeklyAdjustmentValue = Number.isFinite(weeklyAdjustment) && weeklyAdjustment > 0
          ? String(weeklyAdjustment)
          : "";
        const pricingUrlPlaceholder = "计费单价获取地址 · https://example.com/model-prices.json";
        const pricingUnreadCount = Number(settings?.pricing_sync?.unread_change_count || 0);
        const pricingUrlValue = String(
          providerSettings.pricing_url
          || (required ? settings?.pricing_sync?.source_url : "")
          || "",
        ).trim();
        return `
          ${head}
          <div class="codex-usage-hud-provider-context">
            <div class="codex-usage-hud-provider-scope-options">
              <label class="codex-usage-hud-provider-scope" ${required ? 'title="Codex App Provider 必须纳入统计"' : ""}>
                <input type="checkbox" data-provider-enabled="true" ${entry.enabled || required ? "checked" : ""} ${required ? "disabled" : ""}>
                <span>纳入统计</span>
              </label>
              <label class="codex-usage-hud-provider-scope" ${required ? 'title="Codex App Provider 必须纳入统计"' : ""}>
                <input type="checkbox" data-provider-notification-only="true" ${entry.notificationOnly && !required ? "checked" : ""} ${required ? "disabled" : ""}>
                <span>仅气泡通知不统计</span>
              </label>
              <div class="codex-usage-hud-provider-context-adjustment">
                <input data-setting-key="weekly_adjustment_usd" type="number" min="0" step="0.01" value="${escapeHtml(weeklyAdjustmentValue)}" placeholder="本周补充额度 USD" aria-label="本周补充额度 USD" title="本周补充额度 USD">
              </div>
            </div>
            <div class="codex-usage-hud-provider-meta-row">
              <div class="codex-usage-hud-provider-meta" data-tone="${escapeHtml(meta.tone)}">${escapeHtml(meta.text)}</div>
              <label class="codex-usage-hud-provider-quick-launch" title="将当前 Provider 加入 Codex Desktop 的启动CLI菜单">
                <input type="checkbox" data-provider-quick-launch="true" ${quickLaunchEnabled ? "checked" : ""}>
                <span>快捷启动</span>
              </label>
              <button type="button" class="codex-usage-hud-settings-icon-action codex-usage-hud-codex-cli-launch-action" data-action="settings-codex-cli-open" data-provider="${escapeHtml(activeProvider)}" aria-label="以当前 Provider 启动 Codex CLI" title="以当前 Provider 启动 Codex CLI"><span aria-hidden="true">&gt;_</span></button>
              <button type="button" class="codex-usage-hud-settings-icon-action" data-action="settings-transfer-provider" data-provider="${escapeHtml(activeProvider)}" aria-label="复制或迁移 ${escapeHtml(activeDisplayName)} 的会话" title="复制或迁移会话"><span aria-hidden="true">⇆</span></button>
              ${officialAccount
                ? '<span class="codex-usage-hud-provider-config-locked" role="img" aria-label="官方账号登录，默认 Provider 不可编辑" title="官方账号登录时由 Codex Desktop 管理，默认 Provider 不可编辑">🔒</span>'
                : '<button type="button" class="codex-usage-hud-settings-icon-action" data-action="settings-edit-provider" data-provider="' + escapeHtml(activeProvider) + '" aria-label="编辑 ' + escapeHtml(activeDisplayName) + ' 供应商配置" title="编辑供应商配置">✎</button>'}
              ${required ? "" : '<button type="button" class="codex-usage-hud-settings-icon-action codex-usage-hud-provider-delete-action" data-action="settings-delete-provider" data-provider="' + escapeHtml(activeProvider) + '" aria-label="删除 ' + escapeHtml(activeDisplayName) + ' 供应商" title="删除供应商"><span aria-hidden="true">⌫</span></button>'}
              <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-pricing-apply-action" data-action="settings-pricing-apply" data-primary="true" data-price-draft-pending="${pricingDraftPending}" aria-label="${pricingDraftPending ? "应用模型单价修改，有待应用修改" : "应用模型单价修改"}" title="${pricingDraftPending ? "应用待提交的模型单价修改" : "应用模型单价修改"}">应用<span class="codex-usage-hud-provider-dirty-dot codex-usage-hud-pricing-apply-dirty-dot" data-pricing-apply-dirty-dot="true" aria-hidden="true" ${pricingDraftPending ? "" : "hidden"}></span></button>
            </div>
          </div>
          <div class="codex-usage-hud-price-actions">
            <button type="button" class="codex-usage-hud-settings-action" data-action="settings-add-model">添加模型</button>
            <input data-setting-key="pricing_url" value="${escapeHtml(pricingUrlValue)}" placeholder="${escapeHtml(pricingUrlPlaceholder)}" aria-label="计费单价获取地址" title="${escapeHtml(pricingUrlPlaceholder)}">
            <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-pricing-check-action" data-action="settings-fetch-prices" aria-label="${pricingUnreadCount ? `检查价格更新，有 ${pricingUnreadCount} 项未读差异` : "检查价格更新"}">检查价格更新<span class="codex-usage-hud-pricing-check-dot" data-pricing-sync-dot="true" aria-hidden="true" ${pricingUnreadCount ? "" : "hidden"}></span></button>
            <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-pricing-icon-action" data-action="settings-sync-provider-prices" aria-label="同步当前 Provider 单价到其它 Provider" title="同步当前 Provider 的模型单价到其它 Provider"><span aria-hidden="true">⇄</span></button>
            <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-pricing-icon-action" data-action="pricing-export" aria-label="导出价格 JSON" title="导出价格 JSON"><span aria-hidden="true">⇩</span></button>
            <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-pricing-icon-action" data-action="pricing-import-open" aria-label="导入价格 JSON" title="导入价格 JSON"><span aria-hidden="true">⇧</span></button>
          </div>
          <div id="${settingsModalId}-model-list" class="codex-usage-hud-price-table" data-expanded="${settingsModelListExpanded}">
            <div class="codex-usage-hud-price-header">
              <div>模型</div><div>输入</div><div>缓存读取</div><div>缓存写入</div><div>输出</div><div class="codex-usage-hud-price-advanced">渠道</div><div class="codex-usage-hud-price-advanced">Base URL</div>
            </div>
            <div data-price-rows="true">${priceRowsHtml(providerSettings)}</div>
            <div data-detected-price-models="true">${detectedPriceModelsHtml(providerSettings, activeProvider)}</div>
          </div>
          <div class="codex-usage-hud-price-disclosure">
            <button type="button" class="codex-usage-hud-price-toggle" data-action="settings-toggle-model-list"
              aria-controls="${settingsModalId}-model-list" aria-expanded="${settingsModelListExpanded}"
              aria-label="完整模型列表" title="${settingsModelListExpanded ? "收起模型列表" : "展开完整模型列表"}"><span aria-hidden="true">▽</span></button>
          </div>
        `;
      }

      function toggleSettingsModelList(button, expanded = !settingsModelListExpanded) {
        const list = document.getElementById(`${settingsModalId}-model-list`);
        if (!list || !button) return;
        settingsModelListExpanded = expanded;
        list.dataset.expanded = String(expanded);
        if (!expanded) list.scrollTop = 0;
        button.setAttribute("aria-expanded", String(expanded));
        button.title = expanded ? "收起模型列表" : "展开完整模型列表";
      }

      function revealSettingsProviderTab(tab) {
        const tabs = tab?.closest?.('[data-provider-tabs="true"]');
        if (!tab || !tabs) return;
        const tabRect = tab.getBoundingClientRect();
        const railRect = tabs.getBoundingClientRect();
        const tabCenter = tabs.scrollLeft + (tabRect.left - railRect.left) + (tabRect.width / 2);
        const nextLeft = tabCenter - (tabs.clientWidth / 2);
        tabs.scrollLeft = Math.max(0, Math.min(nextLeft, tabs.scrollWidth - tabs.clientWidth));
      }

      function settingsProviderNavigationRoot(node = null) {
        if (node?.matches?.('[data-provider-navigation="true"]')) return node;
        return node?.closest?.('[data-provider-navigation="true"]')
          || document.querySelector(`#${settingsModalId} [data-provider-navigation="true"]`);
      }

      function syncSettingsProviderTabNavigation(node = null) {
        const navigation = settingsProviderNavigationRoot(node);
        const viewport = navigation?.querySelector?.('[data-provider-tab-viewport="true"]');
        const tabs = viewport?.querySelector?.('[data-provider-tabs="true"]');
        if (!navigation || !viewport || !tabs) return;
        const hasTabs = !!tabs.querySelector('[data-provider-tab="true"]');
        viewport.hidden = !hasTabs;
        if (!hasTabs) return;
        const hasOverflow = tabs.scrollWidth > tabs.clientWidth + 1;
        const canPrev = tabs.scrollLeft > 1;
        const canNext = tabs.scrollLeft + tabs.clientWidth < tabs.scrollWidth - 1;
        navigation.dataset.providerOverflow = String(hasOverflow);
        const previous = viewport.querySelector('[data-direction="prev"]');
        const next = viewport.querySelector('[data-direction="next"]');
        if (previous) {
          previous.hidden = !hasOverflow;
          previous.disabled = !canPrev;
        }
        if (next) {
          next.hidden = !hasOverflow;
          next.disabled = !canNext;
        }
      }

      function settingsProviderRailDirectionForTab(tab) {
        const tabs = tab?.closest?.('[data-provider-tabs="true"]');
        if (!tabs || tabs.clientWidth <= 0 || tabs.scrollWidth <= tabs.clientWidth + 1) return 0;
        const tabRect = tab.getBoundingClientRect();
        const railRect = tabs.getBoundingClientRect();
        if (tabs.scrollLeft > 1 && tabRect.left <= railRect.left + 1) return -1;
        if (tabs.scrollLeft + tabs.clientWidth < tabs.scrollWidth - 1 && tabRect.right >= railRect.right - 1) return 1;
        return 0;
      }

      function scrollSettingsProviderRail(direction = 0, node = null) {
        const navigation = settingsProviderNavigationRoot(node);
        const tabs = navigation?.querySelector?.('[data-provider-tabs="true"]');
        if (!tabs || !direction) return false;
        const items = Array.from(tabs.querySelectorAll('[data-provider-tab="true"]'));
        if (!items.length) return false;
        const railRect = tabs.getBoundingClientRect();
        let target = null;
        if (direction < 0) {
          target = items.filter((item) => item.getBoundingClientRect().right <= railRect.left + 1).pop() || items[0];
        } else {
          target = items.find((item) => item.getBoundingClientRect().left >= railRect.right - 1) || items[items.length - 1];
        }
        // offsetLeft may be relative to the outer navigation wrapper rather
        // than this scroll container. Convert the target's visible position
        // back into the rail's content coordinate so the edge button can
        // actually move away from the current scroll boundary.
        const targetLeft = tabs.scrollLeft + (target.getBoundingClientRect().left - railRect.left);
        const nextLeft = Math.max(0, Math.min(targetLeft, tabs.scrollWidth - tabs.clientWidth));
        tabs.scrollTo({ left: nextLeft, behavior: "smooth" });
        return true;
      }

      function renderSettingsProviderTabs() {
        const navigation = document.querySelector(`#${settingsModalId} [data-provider-navigation="true"]`);
        if (!navigation || !settingsProviderDraft) return;
        navigation.outerHTML = settingsProviderTabsHtml(hudSettingsFromPayload());
        const nextNavigation = document.querySelector(`#${settingsModalId} [data-provider-navigation="true"]`);
        syncSettingsProviderTabNavigation(nextNavigation);
        revealSettingsProviderTab(nextNavigation?.querySelector('[aria-selected="true"]'));
        syncSettingsProviderTabNavigation(nextNavigation);
      }

      function captureSettingsProviderForm() {
        const modal = document.getElementById(settingsModalId);
        const editor = modal?.querySelector('[data-provider-editor="true"]');
        const activeProvider = String(editor?.dataset.activeProvider || "").trim().toLowerCase();
        const entry = settingsProviderDraft?.providers?.[activeProvider];
        if (!editor || !activeProvider || !entry) return "";
        const modelPrices = {};
        editor.querySelectorAll("[data-price-row='true']").forEach((row) => {
          const model = String(row.querySelector("[data-price-field='model']")?.value || "").trim();
          if (!model) return;
          const provider = String(row.querySelector("[data-price-field='provider']")?.value || "").trim().toLowerCase();
          const baseUrl = String(row.querySelector("[data-price-field='base_url']")?.value || "").trim().replace(/\/+$/, "");
          const originalKey = String(row.dataset.priceKey || "").trim();
          const originalModel = String(row.dataset.priceModel || "").trim();
          const originalProvider = String(row.dataset.priceProvider || "").trim().toLowerCase();
          const originalBaseUrl = String(row.dataset.priceBaseUrl || "").trim().replace(/\/+$/, "");
          const field = (name) => {
            const value = Number(row.querySelector(`[data-price-field="${name}"]`)?.value);
            return Number.isFinite(value) && value >= 0 ? value : 0;
          };
          // Keep the persisted row key stable while editing numeric fields. The
          // provider/model form fields are optional scope overrides, so only
          // rebuild the key when one of those identity fields actually changes.
          const sameScope = originalKey
            && originalModel === model
            && originalProvider === provider
            && originalBaseUrl === baseUrl;
          const key = sameScope
            ? originalKey
            : (provider ? `${provider}/${model}` : (baseUrl ? `${baseUrl}/${model}` : model));
          const output = field("output");
          modelPrices[key] = {
            model,
            input: field("input"),
            cached_input: field("cached_input"),
            cache_write: field("cache_write"),
            output,
            reasoning: output,
          };
          if (provider) modelPrices[key].provider = provider;
          if (baseUrl) modelPrices[key].base_url = baseUrl;
        });
        const enabledNode = editor.querySelector('[data-provider-enabled="true"]');
        const notificationOnlyNode = editor.querySelector('[data-provider-notification-only="true"]');
        const quickLaunchNode = editor.querySelector('[data-provider-quick-launch="true"]');
        const pricingNode = editor.querySelector('[data-setting-key="pricing_url"]');
        const adjustmentNode = editor.querySelector('[data-setting-key="weekly_adjustment_usd"]');
        const adjustment = Number(adjustmentNode?.value);
        entry.enabled = activeProvider === settingsProviderDraft.appProvider || !!enabledNode?.checked;
        entry.notificationOnly = !entry.enabled && !!notificationOnlyNode?.checked;
        entry.settings = {
          ...entry.settings,
          model_prices: modelPrices,
          pricing_url: String(pricingNode?.value || "").trim(),
          weekly_adjustment_usd: Number.isFinite(adjustment) && adjustment >= 0 ? adjustment : 0,
        };
        if (quickLaunchNode?.checked) settingsProviderDraft.quickLaunchProviders.add(activeProvider);
        else settingsProviderDraft.quickLaunchProviders.delete(activeProvider);
        return activeProvider;
      }

      function updateSettingsProviderDraftStatus() {
        const count = settingsDirtyProviders.size;
        if (count) setSettingsStatus(`${count} 个 Provider 有未保存修改`);
      }

      function syncPricingApplyDirtyState() {
        const button = document.querySelector(`#${settingsModalId} [data-action="settings-pricing-apply"]`);
        if (!button) return;
        const activeProvider = String(settingsProviderDraft?.activeProvider || "").trim().toLowerCase();
        const pending = !!activeProvider && settingsDirtyProviders.has(activeProvider);
        button.dataset.priceDraftPending = String(pending);
        button.setAttribute(
          "aria-label",
          pending ? "应用模型单价修改，有待应用修改" : "应用模型单价修改",
        );
        button.title = pending ? "应用待提交的模型单价修改" : "应用模型单价修改";
        const dot = button.querySelector('[data-pricing-apply-dirty-dot="true"]');
        if (dot) dot.hidden = !pending;
      }

      function markSettingsProviderDirty() {
        const activeProvider = captureSettingsProviderForm();
        if (!activeProvider) return;
        settingsDirtyProviders.add(activeProvider);
        syncCodexCliQuickLaunchMenu();
        renderSettingsProviderTabs();
        syncPricingApplyDirtyState();
        updateSettingsProviderDraftStatus();
      }

      function renderSettingsProviderEditor({ focusTab = false } = {}) {
        const editor = document.querySelector(`#${settingsModalId} [data-provider-editor="true"]`);
        if (!editor || !settingsProviderDraft) return;
        editor.dataset.activeProvider = settingsProviderDraft.activeProvider;
        editor.innerHTML = settingsProviderEditorHtml(hudSettingsFromPayload());
        const activeTab = editor.querySelector('[data-provider-tab="true"][aria-selected="true"]');
        syncSettingsProviderTabNavigation(editor);
        revealSettingsProviderTab(activeTab);
        syncSettingsProviderTabNavigation(editor);
        if (focusTab) activeTab?.focus?.();
        updateSettingsProviderDraftStatus();
      }

      function switchSettingsProvider(provider, { focusTab = false, railDirection = 0 } = {}) {
        const nextProvider = String(provider || "").trim().toLowerCase();
        if (!settingsProviderDraft?.order.includes(nextProvider) || nextProvider === settingsProviderDraft.activeProvider) return;
        captureSettingsProviderForm();
        settingsProviderDraft.activeProvider = nextProvider;
        window[settingsProviderName] = nextProvider;
        renderSettingsProviderEditor({ focusTab });
        if (railDirection) {
          const activeTab = document.querySelector(
            `#${settingsModalId} [data-provider-tab="true"][aria-selected="true"]`,
          );
          revealSettingsProviderTab(activeTab);
          syncSettingsProviderTabNavigation(activeTab);
        }
      }

      function activateSettingsProviderTab(tab) {
        const provider = String(tab?.dataset?.provider || "").trim().toLowerCase();
        if (!provider) return;
        const railDirection = settingsProviderRailDirectionForTab(tab);
        if (provider === settingsProviderDraft?.activeProvider) {
          if (railDirection) {
            revealSettingsProviderTab(tab);
            syncSettingsProviderTabNavigation(tab);
          }
          return;
        }
        switchSettingsProvider(provider, { railDirection });
      }

      function cloneProviderModelPrices(value, provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const prices = cloneSettingsPriceTable(value);
        return Object.fromEntries(Object.entries(prices).map(([key, price]) => [
          key,
          {
            ...price,
            model: String(price?.model || key || ""),
            provider: normalizedProvider,
          },
        ]));
      }

      function latestOfficialModelPrices(settings) {
        const saved = settings.pricing_sync;
        const refreshed = pricingWorkflowState.latestOfficialSync;
        // The preview can arrive before the corresponding settings payload.
        const sync = refreshed && refreshed.last_checked_at > (saved?.last_checked_at || "")
          ? refreshed
          : saved;
        const rows = Array.isArray(sync?.official_prices) ? sync.official_prices : [];
        const prices = Object.fromEntries(rows.flatMap((row) => {
          const model = pricingBareModelId(row?.model);
          return model ? [[model, { ...pricingPriceFields(row), model }]] : [];
        }));
        return Object.keys(prices).length ? prices : null;
      }

      function providerConfigDialogLayer() {
        return document.querySelector(`#${settingsModalId} [data-provider-config-dialog="true"]`);
      }

      function toggleProviderApiKeyVisibility() {
        const layer = providerConfigDialogLayer();
        const input = layer?.querySelector('[data-provider-config-field="api_key"]');
        const button = layer?.querySelector('[data-action="settings-provider-toggle-api-key"]');
        if (!input || !button) return;
        const reveal = input.type === "password";
        input.type = reveal ? "text" : "password";
        button.setAttribute("aria-label", reveal ? "隐藏明文" : "显示明文");
        button.setAttribute("title", reveal ? "隐藏明文" : "显示明文");
        if (button.firstElementChild) {
          button.firstElementChild.textContent = reveal ? "🙈" : "👁";
        }
      }

      function testProviderConnectivityFromDialog() {
        const layer = providerConfigDialogLayer();
        if (!layer) return false;
        if (pricingWorkflowState.providerModelsFetching && pricingWorkflowState.providerModelsDialog === layer) return false;
        const baseUrl = String(
          layer.querySelector('[data-provider-config-field="base_url"]')?.value || "",
        ).trim();
        const apiKey = String(
          layer.querySelector('[data-provider-config-field="api_key"]')?.value || "",
        ).trim();
        const statusNode = layer.querySelector('[data-provider-config-connectivity-status=""]');
        if (statusNode) {
          statusNode.textContent = "";
          statusNode.classList.remove("codex-usage-hud-provider-config-fetch-status-error");
        }
        if (!baseUrl) {
          const message = "请先填写 Base URL。";
          setSettingsStatus(message, "error");
          if (statusNode) {
            statusNode.textContent = message;
            statusNode.classList.add("codex-usage-hud-provider-config-fetch-status-error");
          }
          return false;
        }
        const activeApiKey = apiKey || "";
        if (!activeApiKey) {
          const message = "请先填写 API key（或输入已保存的密钥）。";
          setSettingsStatus(message, "error");
          if (statusNode) {
            statusNode.textContent = message;
            statusNode.classList.add("codex-usage-hud-provider-config-fetch-status-error");
          }
          return false;
        }
        pricingWorkflowState.providerModelsFetching = true;
        const requestId = typedSettingsRequestId("provider-models");
        pricingWorkflowState.providerModelsRequestId = requestId;
        pricingWorkflowState.providerModelsDialog = layer;
        const picker = layer.querySelector('[data-provider-config-models=""]');
        if (picker) picker.dataset.modelsLoading = "true";
        if (statusNode) {
          statusNode.textContent = "正在获取模型列表...";
        }
        const testButton = layer.querySelector('[data-provider-config-models-refresh=""]');
        if (testButton) testButton.disabled = true;
        syncProviderDesktopModelPicker(layer);
        return submitSettingsCommand(
          {
            action: "fetchProviderModels",
            requestId,
            baseUrl,
            apiKey: activeApiKey,
            useProxy: layer.querySelector('[data-provider-config-field="use_proxy"]')?.checked === true,
            proxyPort: Number(layer.querySelector('[data-provider-config-field="proxy_port"]')?.value || "7897"),
          },
          "正在获取模型列表...",
          { preserveOverlay: true },
        );
      }

      function applyProviderConnectivityStatus(status) {
        const isError = String(status.kind || "") === "error";
        if (!pricingWorkflowState.providerModelsFetching) return;
        if (pricingWorkflowState.providerModelsRequestId
          && String(status?.requestId || "") !== pricingWorkflowState.providerModelsRequestId) return;
        const connected = status?.providerConnected;
        if (connected !== true && !isError) return;
        const layer = providerConfigDialogLayer();
        if (pricingWorkflowState.providerModelsDialog && pricingWorkflowState.providerModelsDialog !== layer) return;
        const statusNode = layer?.querySelector('[data-provider-config-connectivity-status=""]');
        pricingWorkflowState.providerModelsFetching = false;
        const picker = layer?.querySelector('[data-provider-config-models=""]');
        if (picker) picker.dataset.modelsLoading = "false";
        const testButton = layer?.querySelector('[data-provider-config-models-refresh=""]');
        if (testButton) testButton.disabled = false;
        if (isError || connected !== true) {
          if (statusNode) {
            statusNode.textContent = status?.message && isError ? status.message : "连通性测试失败。";
            statusNode.classList.add("codex-usage-hud-provider-config-fetch-status-error");
          }
          syncProviderDesktopModelPicker(layer);
          showProviderChatTest(layer, { force: true });
          return;
        }
        if (statusNode) {
          statusNode.textContent = status?.message || "连通性测试成功。";
          statusNode.classList.remove("codex-usage-hud-provider-config-fetch-status-error");
        }
        showProviderChatTest(layer, { force: false });
        const modelList = Array.isArray(status?.models) ? status.models.filter(Boolean).map(String) : [];
        renderProviderDesktopModelOptions(layer, modelList);
      }

      function providerDesktopModelSelection(target) {
        const list = Array.isArray(target?.desktopModels)
          ? target.desktopModels
          : [target?.desktopModel];
        return list.map((model) => String(model || "").trim()).filter(Boolean);
      }

      const providerBackgroundModelLabels = {
        "gpt-6-luna": "标题、描述、进度摘要、记忆提取、首页建议等",
        "gpt-6.1-terra": "记忆整合",
      };
      const providerBackgroundPickers = new WeakMap();
      const backgroundModelFailureKeys = new Set();
      let backgroundModelFailureNotice = null;

      function providerBackgroundOptions(models, prices) {
        const normalizedPrices = new Map(Object.entries(prices).map(([key, price]) => [normalizePriceModel(key), price]));
        const patterns = [...normalizedPrices].filter(([key]) => /[*?]/.test(key));
        return models.map((model) => {
          const name = normalizePriceModel(model);
          const price = Object.hasOwn(prices, model) ? prices[model] : normalizedPrices.get(name)
            || patterns.find(([key]) => priceModelPatternMatches(key, name))?.[1];
          const input = price?.input == null ? NaN : Number(price.input);
          const output = price?.output == null ? NaN : Number(price.output);
          return { model, price: Number.isFinite(input) && Number.isFinite(output) ? { input, output } : null };
        }).sort((a, b) => {
          if (a.price && b.price) return a.price.input - b.price.input || a.price.output - b.price.output || a.model.localeCompare(b.model);
          if (a.price || b.price) return a.price ? -1 : 1;
          return a.model.localeCompare(b.model);
        });
      }

      const backgroundModelTaskLabels = {
        thread_title: "生成标题", thread_description: "生成描述", thread_summary: "生成进度摘要",
        memory_extraction: "提取记忆", memory_consolidation: "整合记忆", ambient_suggestions: "生成首页建议",
        commit_message: "生成提交信息", pull_request_message: "生成 PR 描述",
        commit_pull_request_message: "生成提交信息和 PR 描述",
        ambient_suggestion_safety: "检查首页建议",
        internal_memory_consolidation: "整合记忆",
        guardian: "自动审批", internal_guardian: "自动审批", guardian_review: "自动审批",
        "codex-auto-review": "自动审批", guardian_classifier: "审批辅助评分",
        review: "代码审阅", collab_spawn: "子代理", composer_predictions: "输入框预测",
        compact: "上下文压缩",
      };

      function syncBackgroundModelFailureNotice(failures) {
        if (backgroundModelFailureNotice?.isConnected || !Array.isArray(failures)) return;
        if (document.getElementById(settingsModalId)?.hidden === false
          || document.querySelector('[data-codex-provider-migrate-layer], [data-codex-provider-gateway-layer]')) return;
        const settings = hudSettingsFromPayload();
        const failure = failures.find((entry) => {
          if (!entry || !Object.hasOwn(backgroundModelTaskLabels, entry.task) || !entry.model || !entry.attemptedModel) return false;
          const provider = settings.provider_registry?.[entry.provider];
          return provider && !provider.officialAccount && !backgroundModelFailureKeys.has(backgroundModelFailureKey(entry));
        });
        if (!failure) return;
        backgroundModelFailureKeys.add(backgroundModelFailureKey(failure));
        const notice = document.createElement("aside");
        notice.dataset.codexBackgroundModelFailure = "true";
        notice.className = "codex-usage-hud-provider-migrate-surface";
        notice.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-head">
            <strong role="status">后台模型不可用</strong>
            <button type="button" data-background-failure-close aria-label="关闭" title="关闭">×</button>
          </div>
          <div class="codex-usage-hud-provider-migrate-body">
            ${escapeHtml(providerDisplayName(settings, failure.provider))}在${backgroundModelTaskLabels[failure.task]}时报告
            <b>${escapeHtml(failure.attemptedModel)}</b> 不可用。
            ${failure.model === failure.attemptedModel ? "" : `<div>原始模型 ${escapeHtml(failure.model)}</div>`}
          </div>
          <div class="codex-usage-hud-provider-migrate-actions">
            <button type="button" data-background-failure-configure data-primary="true">配置替代模型</button>
          </div>`;
        const close = () => {
          notice.remove();
          backgroundModelFailureNotice = null;
        };
        notice.querySelector("[data-background-failure-close]").addEventListener("click", () => {
          close();
          syncBackgroundModelFailureNotice(failures);
        });
        notice.querySelector("[data-background-failure-configure]").addEventListener("click", () => {
          close();
          renderSettingsModal("settings");
          openProviderConfigDialog(failure.provider, { backgroundFailure: failure });
        });
        backgroundModelFailureNotice = notice;
        document.body.appendChild(notice);
      }

      function backgroundModelFailureKey({ provider, task, model, attemptedModel }) {
        return JSON.stringify([provider, task, model, attemptedModel]);
      }

      function providerBackgroundMappings(layer) {
        const state = providerBackgroundPickers.get(layer);
        return Object.fromEntries(state?.mappings || []);
      }

      function syncProviderBackgroundPicker(layer) {
        const state = providerBackgroundPickers.get(layer);
        if (!state) return;
        const { catalog, mappings, entry, list, failure } = state;
        const provider = layer.querySelector('[data-provider-config-field="provider_id"]')?.value || layer.dataset?.providerConfigProvider || "";
        const settings = hudSettingsFromPayload();
        const officialPrices = layer.dataset?.providerConfigMode === "new" ? latestOfficialModelPrices(settings) : null;
        const candidates = catalog || Object.keys(officialPrices || {});
        const prices = officialPrices || settingsProviderPriceSourceTable(settings, provider);
        entry.hidden = !failure && !candidates.length && !mappings.size;
        const sources = candidates.length
          ? [...new Set([...Object.keys(providerBackgroundModelLabels), ...mappings.keys()])]
          : Array.from(mappings.keys());
        const sourceModels = failure ? [failure.model, ...sources.filter((source) => source !== failure.model)] : sources;
        list.innerHTML = sourceModels.map((source) => {
          const target = mappings.get(source) || "";
          const listed = catalog?.includes(source) === true;
          const failed = failure?.model === source;
          if (listed && !target && !failed) return "";
          const models = [...new Set([target, ...(listed && !failed ? [] : candidates)])].filter((model) => model && model !== source);
          const options = providerBackgroundOptions(models, prices);
          const hint = failed ? `${backgroundModelTaskLabels[failure.task]} · ${failure.attemptedModel} 不可用`
            : listed ? "目录已列出，可移除映射" : providerBackgroundModelLabels[source] || "";
          return `<label class="codex-usage-hud-provider-background-model-row">
            <span><b title="${escapeHtml(source)}">${escapeHtml(source)}</b><small title="${escapeHtml(hint)}">${escapeHtml(hint)}</small></span>
            <select data-provider-background-model-source="${escapeHtml(source)}" aria-label="${escapeHtml(source)} 的替代模型">
              <option value="">未设置</option>
              ${options.map(({ model, price }) => `<option value="${escapeHtml(model)}"${model === target ? " selected" : ""}>${escapeHtml(model)} · ${price ? pricingShortPrice(price) : "无单价"}${catalog?.length && !catalog.includes(model) ? "（列表未列出）" : ""}</option>`).join("")}
            </select>
          </label>`;
        }).join("");
        state.note.textContent = !catalog?.length && candidates.length ? "请确认供应商支持所选模型。单价为美元 / 百万 token。"
          : failure && !catalog?.length ? "应用供应商设置后生效。"
          : !catalog?.length ? "未获取模型列表，可以移除已有映射。"
          : list.innerHTML ? "单价为美元 / 百万 token。应用供应商设置后生效。"
          : "供应商列表已列出这些后台模型。";
        state.heading.textContent = failure ? "后台模型不可用"
          : !catalog?.length && candidates.length ? "官方模型价格列表"
          : catalog?.length && sourceModels.some((source) => !catalog.includes(source))
          ? "列表未列出的后台模型" : "已有映射";
      }

      function bindProviderBackgroundPicker(layer, picker, initialMappings, failure) {
        const entry = picker.querySelector('[data-provider-background-models-open=""]');
        if (!entry) return null;
        const models = picker.querySelector('[data-provider-models-view=""]');
        const mappingsView = picker.querySelector('[data-provider-background-models-view=""]');
        const back = mappingsView.querySelector('[data-provider-background-models-back=""]');
        const done = mappingsView.querySelector('[data-provider-background-models-done=""]');
        const list = mappingsView.querySelector('[data-provider-background-models-list=""]');
        const state = {
          entry, list, failure, catalog: null, mappings: new Map(Object.entries(initialMappings || {})),
          note: mappingsView.querySelector('[data-provider-background-models-note=""]'),
          heading: mappingsView.querySelector('[data-provider-background-models-heading=""]'),
          show(open) {
            models.hidden = open;
            mappingsView.hidden = !open;
          },
        };
        providerBackgroundPickers.set(layer, state);
        entry.addEventListener("click", () => {
          syncProviderBackgroundPicker(layer);
          state.show(true);
          back.focus();
        });
        const returnToModels = () => {
          state.show(false);
          entry.focus();
        };
        back.addEventListener("click", returnToModels);
        done.addEventListener("click", returnToModels);
        list.addEventListener("change", (event) => {
          const source = event.target.getAttribute("data-provider-background-model-source");
          if (!source) return;
          if (event.target.value) state.mappings.set(source, event.target.value);
          else state.mappings.delete(source);
          if (!state.catalog?.length && !state.mappings.size) syncProviderBackgroundPicker(layer);
        });
        syncProviderBackgroundPicker(layer);
        return state;
      }

      function providerDesktopModelOptionsHtml(models, selected = []) {
        const chosen = Array.isArray(selected) ? selected : [selected];
        const values = [...new Set([...chosen, ...(models || [])].map((model) => String(model || "").trim()).filter(Boolean))];
        return values.map((model) => {
          const checked = chosen.includes(model);
          const isDefault = checked && model === chosen[0];
          return `<label class="codex-usage-hud-provider-config-model-option"${isDefault ? ' data-provider-config-model-default="true"' : ""}>
            <input type="checkbox" data-provider-config-model-option="" value="${escapeHtml(model)}" ${checked ? "checked" : ""}>
            <span title="${escapeHtml(model)}">${escapeHtml(model)}</span>
            ${isDefault ? '<small>默认</small>' : ""}
          </label>`;
        }).join("");
      }

      function syncProviderDesktopModelBadges(list) {
        const nodes = Array.from(list?.querySelectorAll?.('[data-provider-config-model-option=""]') || []);
        const firstChecked = nodes.find((node) => node.checked);
        nodes.forEach((node) => {
          const option = node.closest?.(".codex-usage-hud-provider-config-model-option");
          if (!option) return;
          const isDefault = node === firstChecked;
          option.toggleAttribute("data-provider-config-model-default", isDefault);
          let badge = option.querySelector("small");
          if (isDefault && !badge) {
            badge = document.createElement("small");
            badge.textContent = "默认";
            option.appendChild(badge);
          } else if (!isDefault && badge) {
            badge.remove();
          }
        });
      }

      function syncProviderDesktopModelPicker(layer) {
        const picker = layer?.querySelector('[data-provider-config-models=""]');
        if (!picker) return;
        const nodes = Array.from(picker.querySelectorAll('[data-provider-config-model-option=""]'));
        const selected = providerDesktopModelSelectionValues(layer);
        const summary = picker.querySelector('[data-provider-config-models-summary=""]');
        if (summary) {
          summary.textContent = selected.length ? `模型 · ${selected.length}` : "选择模型";
          summary.title = selected.join("、");
        }
        const panel = picker.querySelector('[data-provider-config-models-panel=""]');
        picker.querySelector('[data-provider-config-models-toggle=""]')?.setAttribute("aria-expanded", String(panel?.matches(":popover-open") === true));
        const query = String(picker.querySelector('[data-provider-config-models-search=""]')?.value || "").trim().toLowerCase();
        const matches = nodes.filter((node) => {
          const option = node.closest(".codex-usage-hud-provider-config-model-option");
          option.hidden = !String(node.value).toLowerCase().includes(query);
          return !option.hidden;
        });
        const empty = picker.querySelector('[data-provider-config-models-empty=""]');
        if (empty) {
          empty.hidden = matches.length > 0;
          empty.textContent = nodes.length ? "没有匹配的模型"
            : picker.dataset.modelsLoading === "true" ? "正在获取模型列表..." : "未获取到模型，请填写连接信息后重试。";
        }
        const selectAll = picker.querySelector('[data-provider-config-models-select-all=""]');
        if (selectAll) {
          selectAll.textContent = query ? "全选搜索结果" : "全选";
          selectAll.disabled = !matches.length || matches.every((node) => node.checked);
        }
        const clear = picker.querySelector('[data-provider-config-models-clear=""]');
        if (clear) clear.disabled = !selected.length;
        const refresh = picker.querySelector('[data-provider-config-models-refresh=""]');
        if (refresh) refresh.disabled = picker.dataset.modelsLoading === "true";
      }

      function setProviderDesktopModelsChecked(layer, checked) {
        const list = layer?.querySelector?.('[data-provider-config-models-list=""]');
        list?.querySelectorAll?.('[data-provider-config-model-option=""]').forEach((node) => {
          if (!checked || !node.closest(".codex-usage-hud-provider-config-model-option").hidden) node.checked = checked;
        });
        syncProviderDesktopModelBadges(list);
        syncProviderDesktopModelPicker(layer);
      }

      function providerDesktopModelSelectionValues(layer) {
        const nodes = layer?.querySelectorAll?.('[data-provider-config-model-option=""]');
        return Array.from(nodes || [])
          .filter((node) => node.checked)
          .map((node) => String(node.value || "").trim())
          .filter(Boolean);
      }

      function renderProviderDesktopModelOptions(layer, models) {
        const container = layer?.querySelector('[data-provider-config-models=""]');
        if (!container) return;
        const list = container.querySelector('[data-provider-config-models-list=""]');
        if (!list) return;
        const selected = providerDesktopModelSelectionValues(layer);
        list.innerHTML = providerDesktopModelOptionsHtml(models, selected);
        container.dataset.modelsLoaded = "true";
        const background = providerBackgroundPickers.get(layer);
        if (background) {
          background.catalog = models.length ? [...new Set(models)] : null;
          syncProviderBackgroundPicker(layer);
        }
        syncProviderDesktopModelPicker(layer);
      }

      function bindProviderDesktopModelPicker(layer, initialMappings, backgroundFailure = null) {
        const picker = layer.querySelector('[data-provider-config-models=""]');
        if (!picker) return;
        const list = picker.querySelector('[data-provider-config-models-list=""]');
        const search = picker.querySelector('[data-provider-config-models-search=""]');
        const toggle = picker.querySelector('[data-provider-config-models-toggle=""]');
        const panel = picker.querySelector('[data-provider-config-models-panel=""]');
        const background = bindProviderBackgroundPicker(layer, picker, initialMappings, backgroundFailure);
        list?.addEventListener("change", () => {
          syncProviderDesktopModelBadges(list);
          syncProviderDesktopModelPicker(layer);
        });
        search?.addEventListener("input", () => syncProviderDesktopModelPicker(layer));
        picker.querySelector('[data-provider-config-models-select-all=""]')?.addEventListener("click", () => setProviderDesktopModelsChecked(layer, true));
        picker.querySelector('[data-provider-config-models-clear=""]')?.addEventListener("click", () => setProviderDesktopModelsChecked(layer, false));
        picker.querySelector('[data-provider-config-models-refresh=""]')?.addEventListener("click", () => testProviderConnectivityFromDialog());
        panel?.addEventListener("beforetoggle", (event) => {
          if (event.newState !== "open") return;
          const rect = toggle.getBoundingClientRect();
          const width = Math.min(380, window.innerWidth - 32);
          const below = window.innerHeight - rect.bottom - 16;
          const above = rect.top - 16;
          const down = below >= 260 || below >= above;
          panel.style.width = `${width}px`;
          panel.style.left = `${Math.max(16, Math.min(rect.right - width, window.innerWidth - width - 16))}px`;
          panel.style.top = down ? `${rect.bottom + 5}px` : "auto";
          panel.style.bottom = down ? "auto" : `${window.innerHeight - rect.top + 5}px`;
          panel.style.maxHeight = `${Math.max(80, Math.min(320, (down ? below : above) - 5))}px`;
          const isNew = layer.dataset?.providerConfigMode === "new";
          if (isNew && background) syncProviderBackgroundPicker(layer);
          const ready = !isNew
            || !!(layer.querySelector('[data-provider-config-field="base_url"]')?.value.trim()
              && layer.querySelector('[data-provider-config-field="api_key"]')?.value.trim());
          if (ready && picker.dataset.modelsLoaded !== "true") testProviderConnectivityFromDialog();
        });
        panel?.addEventListener("toggle", (event) => {
          toggle?.setAttribute("aria-expanded", String(event.newState === "open"));
          if (event.newState === "open") {
            if (background && !background.list.closest('[data-provider-background-models-view=""]').hidden) {
              background.list.querySelector("select, input")?.focus();
            } else search?.focus();
          }
          else background?.show(false);
        });
        panel?.addEventListener("keydown", (event) => {
          if (event.key !== "Escape" || !panel.matches(":popover-open")) return;
          event.preventDefault();
          event.stopPropagation();
          panel.hidePopover();
          toggle?.setAttribute("aria-expanded", "false");
          toggle?.focus();
        });
        ["base_url", "base_url_v1", "api_key", "use_proxy", "proxy_port", "section_text"].forEach((field) => {
          const node = layer.querySelector(`[data-provider-config-field="${field}"]`);
          const invalidateModels = () => {
            picker.dataset.modelsLoaded = "false";
            picker.dataset.modelsLoading = "false";
            if (background) {
              background.catalog = null;
              background.show(false);
              syncProviderBackgroundPicker(layer);
            }
            if (pricingWorkflowState.providerModelsDialog === layer) {
              pricingWorkflowState.providerModelsFetching = false;
              pricingWorkflowState.providerModelsDialog = null;
            }
            const status = layer.querySelector('[data-provider-config-connectivity-status=""]');
            if (status) status.textContent = "";
            syncProviderDesktopModelPicker(layer);
          };
          node?.addEventListener("input", invalidateModels);
          node?.addEventListener("change", invalidateModels);
        });
        syncProviderDesktopModelPicker(layer);
      }

      function showProviderChatTest(layer, { force = false } = {}) {
        if (!layer) return;
        const chatTest = layer.querySelector('[data-provider-config-chat-test=""]');
        if (!chatTest) return;
        chatTest.hidden = false;
        if (force) chatTest.open = true;
      }

      function chatTestProviderFromDialog() {
        const layer = providerConfigDialogLayer();
        if (!layer) return false;
        const baseUrl = String(
          layer.querySelector('[data-provider-config-field="base_url"]')?.value || "",
        ).trim();
        const apiKey = String(
          layer.querySelector('[data-provider-config-field="api_key"]')?.value || "",
        ).trim();
        const model = String(
          layer.querySelector('[data-provider-config-field="chat_model"]')?.value || "",
        ).trim();
        const resultNode = layer.querySelector('[data-provider-config-chat-result=""]');
        const chatButton = layer.querySelector('[data-action="settings-provider-chat-test"]');
        if (!baseUrl) {
          setSettingsStatus("请先填写 Base URL。", "error");
          return false;
        }
        if (!apiKey) {
          setSettingsStatus("请先填写 API key（或输入已保存的密钥）。", "error");
          return false;
        }
        if (!model) {
          setSettingsStatus("请输入自定义模型名称。", "error");
          if (resultNode) resultNode.textContent = "请输入自定义模型名称。";
          return false;
        }
        if (resultNode) resultNode.textContent = "正在发送聊天测试...";
        if (chatButton) chatButton.disabled = true;
        return submitSettingsCommand(
          {
            action: "providerChatTest",
            requestId: typedSettingsRequestId("provider-chat-test"),
            baseUrl,
            apiKey,
            model,
            message: "hi",
            useProxy: layer.querySelector('[data-provider-config-field="use_proxy"]')?.checked === true,
            proxyPort: Number(layer.querySelector('[data-provider-config-field="proxy_port"]')?.value || "7897"),
          },
          "正在发送聊天测试...",
          { preserveOverlay: true },
        );
      }

      function applyProviderChatTestStatus(status) {
        const layer = providerConfigDialogLayer();
        if (!layer || !status || typeof status !== "object") return;
        if (String(status.action || "") !== "providerChatTest") return;
        const result = status?.providerChatTest;
        const resultNode = layer.querySelector('[data-provider-config-chat-result=""]');
        const chatButton = layer.querySelector('[data-action="settings-provider-chat-test"]');
        if (chatButton) chatButton.disabled = false;
        if (!resultNode) return;
        const ok = result?.ok === true;
        const reply = String(result?.reply || "").trim();
        const error = String(result?.error || "").trim();
        if (ok) {
          resultNode.textContent = `模型 ${result?.model || "?"} 可用：${reply}`;
          resultNode.classList.remove("codex-usage-hud-provider-config-chat-result-error");
        } else {
          resultNode.textContent = error || "聊天测试失败。";
          resultNode.classList.add("codex-usage-hud-provider-config-chat-result-error");
        }
      }

      function openProviderConfigDialog(provider = "", { isNew = false, backgroundFailure = null } = {}) {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        const settings = hudSettingsFromPayload();
        ensureSettingsProviderDraft(settings);
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const registryEntry = settings.provider_registry?.[normalizedProvider] || {};
        // 原 auth.json 供应商第一次修改 Key 后也改为同 ID 的配置凭据。
        const usesCodexAuth = !isNew && registryEntry.usesCodexAuth === true;
        const usesExperimentalBearer = registryEntry.usesExperimentalBearer === true;
        if (!isNew && registryEntry.officialAccount === true) {
          setSettingsStatus("官方账号登录时，默认 Codex App Provider 由 Codex Desktop 管理，不支持编辑。", "error");
          return;
        }
        const target = isNew ? null : ensureCodexProviderDraft(settings, normalizedProvider);
        // 优先从 provider registry 刷新 API key；新增配置尚未回写 payload 时，
        // 保留本次提交的草稿值，避免异步保存期间重开后密钥显示为空。
        if (target) {
          target.currentApiKey = providerApiKeyForEditor(target, registryEntry);
          if (typeof registryEntry.hasApiKey === "boolean") {
            target.hasApiKey = registryEntry.hasApiKey;
          }
          target.name = String(registryEntry.name || target.name || "");
          target.envKey = String(registryEntry.envKey || target.originalEnvKey || target.envKey || "");
          target.baseUrl = String(registryEntry.baseUrl || target.baseUrl || "");
          target.configText = String(registryEntry.configText || target.configText || "");
          target.desktopModel = String(registryEntry.desktopModel || "");
          target.desktopModels = Array.isArray(registryEntry.desktopModels)
            ? registryEntry.desktopModels.map((model) => String(model || "").trim()).filter(Boolean)
            : [String(registryEntry.desktopModel || "").trim()].filter(Boolean);
          target.backgroundModelMappings = registryEntry.backgroundModelMappings || target.backgroundModelMappings || {};
        }
        // 供应商显示名称：编辑时回显 config.toml 的 name 键，缺省与 Provider ID 一致；
        // 新增时留空并跟随 Provider ID 输入联动，保存时缺省同样回退为 Provider ID。
        const initialProviderName = isNew
          ? ""
          : String(target?.name || registryEntry.name || normalizedProvider).trim() || normalizedProvider;
        const providerDisplayTitle = initialProviderName || normalizedProvider;
        // 自动补 /v1 开关：新增时默认开启；编辑时若现有 Base URL 明确未以 /v1
        // 结尾则默认关闭，避免失焦时改写用户既有的非 /v1 配置。
        const initialV1Enabled = isNew
          || /\/v1\/?$/i.test(String(target?.baseUrl || registryEntry.baseUrl || "").trim());
        const targetEnvKey = target?.envKey || (
          (isNew || usesExperimentalBearer)
            ? suggestedProviderEnvironmentKey(normalizedProvider)
            : ""
        );
        const initialConfigText = String(
          target?.configText
            || defaultProviderSectionText(normalizedProvider, target?.baseUrl || "", targetEnvKey, {
              isDefault: usesCodexAuth,
            }),
        );
        const sourceOptions = isNew ? settingsProviderDraft.order.map((item) => `
          <option value="${escapeHtml(item)}">${escapeHtml(providerDisplayName(settings, item))}</option>
        `).join("") : "";
        closeSettingsConfirm();
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.providerConfigDialog = "true";
        layer.dataset.providerConfigMode = isNew ? "new" : "edit";
        layer.dataset.providerConfigProvider = normalizedProvider;
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card codex-usage-hud-provider-config-card" role="dialog" aria-modal="true" aria-label="${isNew ? "新增供应商" : "编辑供应商配置"}">
            <div class="codex-usage-hud-settings-confirm-kicker">Codex model provider</div>
            <div class="codex-usage-hud-settings-confirm-title">${isNew ? "新增供应商" : `编辑 ${escapeHtml(providerDisplayTitle)} 供应商`}</div>
            <div class="codex-usage-hud-provider-config-grid">
              <div class="codex-usage-hud-provider-config-split">
                <label>Provider ID
                  <input data-provider-config-field="provider_id" value="${escapeHtml(normalizedProvider)}" ${isNew ? "" : "readonly"} autocomplete="off">
                </label>
                <label>供应商名称
                  <input data-provider-config-field="name" value="${escapeHtml(initialProviderName)}" ${usesCodexAuth ? "readonly" : ""} placeholder="默认与 Provider ID 相同" autocomplete="off">
                </label>
              </div>
              <div class="codex-usage-hud-provider-config-proxy">
                <span>Desktop / CLI 请求代理</span>
                <div>
                  <label><input type="checkbox" data-provider-config-field="use_proxy" ${registryEntry.useProxy === true ? "checked" : ""}> 使用本机代理</label>
                  <input data-provider-config-field="proxy_port" type="number" min="1" max="65535" value="${escapeHtml(String(registryEntry.proxyPort || "7897"))}" aria-label="代理端口" ${registryEntry.useProxy === true ? "" : "hidden"}>
                </div>
              </div>
              <div class="codex-usage-hud-provider-config-field">
                <div class="codex-usage-hud-provider-config-headrow">
                  <span>Base URL</span>
                  <label class="codex-usage-hud-provider-config-v1-toggle" title="开启后，Base URL 失焦时若未以 /v1 结尾将自动补上">
                    <input type="checkbox" data-provider-config-field="base_url_v1" ${initialV1Enabled ? "checked" : ""}>
                    <span>自动补 /v1</span>
                  </label>
                </div>
                <input data-provider-config-field="base_url" value="${escapeHtml(target?.baseUrl || "")}" placeholder="https://api.example.com/v1" autocomplete="url">
              </div>
              ${usesCodexAuth
                ? `<div class="codex-usage-hud-provider-config-auth-note">Codex App 使用 auth.json 中的 OPENAI_API_KEY，不使用用户环境变量。</div>`
                : `<label>用户环境变量名称
                  <input data-provider-config-field="env_key" value="${escapeHtml(targetEnvKey)}" autocomplete="off">
                </label>`}
              <div class="codex-usage-hud-provider-config-apikey">
                <div class="codex-usage-hud-provider-config-apikey-entry">
                  <label for="codex-usage-hud-provider-api-key-${version}">API key</label>
                  <span class="codex-usage-hud-provider-config-apikey-field">
                    <input id="codex-usage-hud-provider-api-key-${version}" data-provider-config-field="api_key" type="password" value="${escapeHtml(isNew ? "" : (target?.currentApiKey || ""))}" placeholder="${isNew ? "请输入 API key" : (target?.hasApiKey ? "已填充当前密钥，可修改" : "请输入 API key")}" autocomplete="new-password">
                    <button type="button" class="codex-usage-hud-settings-icon-action codex-usage-hud-provider-config-eye" data-action="settings-provider-toggle-api-key" aria-label="显示明文" title="显示明文"><span aria-hidden="true">👁</span></button>
                    <span class="codex-usage-hud-provider-config-models" data-provider-config-models="">
                      <button type="button" class="codex-usage-hud-settings-action codex-usage-hud-provider-config-models-toggle" data-provider-config-models-toggle="" popovertarget="codex-usage-hud-provider-models-${version}" aria-label="选择要添加到 Codex 的模型" aria-expanded="false" title="获取供应商模型，勾选后添加到 Codex 原生模型选择器">
                        <span data-provider-config-models-summary="" aria-live="polite"></span><span class="codex-usage-hud-provider-config-models-chevron" aria-hidden="true">⌄</span>
                      </button>
                      <div id="codex-usage-hud-provider-models-${version}" popover="auto" class="codex-usage-hud-provider-config-models-panel" data-provider-config-models-panel="">
                        <div data-provider-models-view="">
                          <div class="codex-usage-hud-provider-config-models-toolbar">
                            <input type="search" data-provider-config-models-search="" placeholder="搜索模型" aria-label="搜索供应商模型" autocomplete="off">
                            <button type="button" data-provider-config-models-refresh="" aria-label="刷新模型列表" title="重新检测连接并获取模型列表">↻</button>
                            <button type="button" data-provider-config-models-select-all="">全选</button>
                            <button type="button" data-provider-config-models-clear="">取消全选</button>
                          </div>
                          <div class="codex-usage-hud-provider-config-models-list" data-provider-config-models-list="" role="group" aria-label="可添加的模型">${providerDesktopModelOptionsHtml([], providerDesktopModelSelection(target))}</div>
                          <div class="codex-usage-hud-provider-config-models-empty" data-provider-config-models-empty="" role="status"></div>
                          <div class="codex-usage-hud-provider-models-footer">
                            <span class="codex-usage-hud-provider-config-models-note">列表中首个勾选项为默认模型。</span>
                            <button type="button" data-provider-background-models-open="" hidden>后台模型映射</button>
                          </div>
                        </div>
                        <div data-provider-background-models-view="" hidden>
                          <div class="codex-usage-hud-provider-background-models-heading">
                            <button type="button" data-provider-background-models-back="">‹ 供应商模型</button>
                            <strong>后台模型映射</strong>
                          </div>
                          <div class="codex-usage-hud-provider-config-models-note" data-provider-background-models-heading=""></div>
                          <div data-provider-background-models-list=""></div>
                          <div class="codex-usage-hud-provider-models-footer">
                            <span class="codex-usage-hud-provider-config-models-note" data-provider-background-models-note=""></span>
                            <button type="button" data-provider-background-models-done="">完成</button>
                          </div>
                        </div>
                      </div>
                    </span>
                  </span>
                </div>
                <div class="codex-usage-hud-provider-config-models-feedback">
                  <span class="codex-usage-hud-provider-config-fetch-status" data-provider-config-connectivity-status="" aria-live="polite"></span>
                  <span class="codex-usage-hud-provider-config-models-hint">勾选第三方自定义模型，保存后可在 Codex 原生模型选择器中切换。</span>
                </div>
                <details class="codex-usage-hud-provider-config-chat-test" data-provider-config-chat-test="" hidden>
                  <summary>没有可用的模型列表？改用自定义模型名发送简短聊天测试</summary>
                  <div class="codex-usage-hud-provider-config-chat-test-body">
                    <label>自定义模型名称
                      <input data-provider-config-field="chat_model" value="${escapeHtml(target?.model || "")}" placeholder="例如 Deepseek-v4-flash" autocomplete="off">
                    </label>
                    <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-chat-test">发送聊天测试 (hi)</button>
                    <div class="codex-usage-hud-provider-config-chat-result" data-provider-config-chat-result="" aria-live="polite"></div>
                  </div>
                </details>
              </div>
              ${isNew ? `<fieldset class="codex-usage-hud-provider-config-scope">
                <legend>统计范围</legend>
                <label><input type="radio" name="codex-provider-scope" value="notification" checked> 仅气泡通知不统计</label>
                <label><input type="radio" name="codex-provider-scope" value="included"> 纳入统计</label>
                <label class="codex-usage-hud-provider-config-copy">复制模型列表 / 单价配置
                  <select data-provider-config-field="source_provider">
                    <option value="">${latestOfficialModelPrices(settings) ? "最新官方模型价格（默认）" : "内置默认价格"}</option>
                    ${sourceOptions}
                  </select>
                </label>
              </fieldset>` : ""}
            </div>
            <details class="codex-usage-hud-provider-config-preview">
              <summary>展开 config.toml 多行配置预览</summary>
              <label class="codex-usage-hud-provider-config-section">config.toml 配置（[model_providers.${escapeHtml(normalizedProvider || "xxxx")}]）
                <textarea data-provider-config-field="section_text" rows="8" spellcheck="false">${escapeHtml(initialConfigText)}</textarea>
                <span>此处内容会写回用户 config.toml；Base URL 和环境变量名会与上面的字段同步。</span>
              </label>
            </details>
            <div class="codex-usage-hud-settings-confirm-body">保存后新会话可直接使用，无需重启。同供应商的当前会话从下一条消息使用所选模型。API key 会保存在 Codex config.toml 中；供应商名称、ID 和已有会话保留。</div>
            <div class="codex-usage-hud-provider-config-status" data-provider-config-status="true" role="alert" aria-live="polite"></div>
            <div class="codex-usage-hud-provider-config-proxy-note">此供应商的代理选择同时用于 Desktop 和 CLI；Desktop 使用此设置时需保持 HUD 运行。</div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-cancel" data-variant="ghost">取消</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-apply" data-primary="true">${isNew ? "添加" : "应用"}</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        const idNode = layer.querySelector('[data-provider-config-field="provider_id"]');
        const nameNode = layer.querySelector('[data-provider-config-field="name"]');
        const envNode = layer.querySelector('[data-provider-config-field="env_key"]');
        const sectionNode = layer.querySelector('[data-provider-config-field="section_text"]');
        const baseUrlNode = layer.querySelector('[data-provider-config-field="base_url"]');
        const v1Node = layer.querySelector('[data-provider-config-field="base_url_v1"]');
        const proxyNode = layer.querySelector('[data-provider-config-field="use_proxy"]');
        const proxyPortNode = layer.querySelector('[data-provider-config-field="proxy_port"]');
        proxyNode?.addEventListener("change", () => { if (proxyPortNode) proxyPortNode.hidden = !proxyNode.checked; });
        if (
          usesExperimentalBearer
          && envNode
          && !providerSectionBasicString(sectionNode?.value || "", "env_key")
        ) {
          syncProviderSectionFromFields(layer);
        }
        let generatedEnvKey = isNew
          ? suggestedProviderEnvironmentKey(idNode?.value)
          : "";
        // 名称跟随 Provider ID 联动：仅当名称仍等于上次程序化同步值（或为空）时跟随，
        // 用户手动填写过名称后不再覆盖。
        let generatedName = isNew ? String(idNode?.value || "").trim() : "";
        const syncNameFromProviderId = (nextId) => {
          if (!isNew || !nameNode) return;
          const trimmed = String(nextId || "").trim();
          if (nameNode.value === generatedName || !nameNode.value) {
            nameNode.value = trimmed;
          }
          generatedName = trimmed;
        };
        if (isNew && idNode && envNode) {
          idNode.addEventListener("input", () => {
            if (envNode.value === generatedEnvKey || !envNode.value) {
              generatedEnvKey = suggestedProviderEnvironmentKey(idNode.value);
              envNode.value = generatedEnvKey;
            } else {
              generatedEnvKey = suggestedProviderEnvironmentKey(idNode.value);
            }
            syncNameFromProviderId(idNode.value);
            syncProviderSectionFromFields(layer);
          });
        }
        nameNode?.addEventListener("input", () => syncProviderSectionFromFields(layer));
        [baseUrlNode, envNode].forEach((node) => {
          node?.addEventListener("input", () => {
            if (isNew && node === baseUrlNode && idNode) {
              const suggestedProvider = suggestedProviderIdFromBaseUrl(baseUrlNode.value);
              if (suggestedProvider) {
                const shouldUpdateEnvKey = !envNode || envNode.value === generatedEnvKey || !envNode.value;
                idNode.value = suggestedProvider;
                generatedEnvKey = suggestedProviderEnvironmentKey(suggestedProvider);
                if (shouldUpdateEnvKey && envNode) envNode.value = generatedEnvKey;
                syncNameFromProviderId(suggestedProvider);
              }
            }
            syncProviderSectionFromFields(layer);
          });
        });
        // Base URL 失焦时若未以 /v1 结尾且「自动补 /v1」开关开启，则自动补上
        // （仅 UI 规范化，保存值随之更新；关闭开关后不再自动追加）。
        baseUrlNode?.addEventListener("change", () => {
          if (v1Node?.checked) {
            const next = normalizeProviderBaseUrlInput(baseUrlNode.value);
            if (next !== baseUrlNode.value) baseUrlNode.value = next;
          }
          syncProviderSectionFromFields(layer);
        });
        // 开关切换：打开时立即对当前值补 /v1；关闭时保留当前值，仅停止后续自动补全。
        v1Node?.addEventListener("change", () => {
          if (v1Node.checked && baseUrlNode) {
            const next = normalizeProviderBaseUrlInput(baseUrlNode.value);
            if (next !== baseUrlNode.value) baseUrlNode.value = next;
          }
          syncProviderSectionFromFields(layer);
        });
        sectionNode?.addEventListener("input", () => syncProviderFieldsFromSection(layer));
        bindProviderDesktopModelPicker(layer, target?.backgroundModelMappings, backgroundFailure);
        if (backgroundFailure) {
          providerBackgroundPickers.get(layer)?.show(true);
          layer.querySelector('[data-provider-config-models-panel=""]')?.showPopover();
          return;
        }
        // 编辑时自动选中 API key 输入框，便于直接替换密钥；
        // 新增时聚焦 Base URL 方便输入地址。
        const apiKeyNode = layer.querySelector('[data-provider-config-field="api_key"]');
        const initialFocusNode = isNew ? baseUrlNode : apiKeyNode;
        initialFocusNode?.focus?.();
        initialFocusNode?.select?.();
      }

      function setProviderConfigDialogError(message) {
        setSettingsStatus(message, "error");
        const layer = document.querySelector(`#${settingsModalId} [data-provider-config-dialog="true"]`);
        const target = layer?.querySelector('[data-provider-config-status="true"]');
        if (target) {
          target.textContent = String(message || "");
          target.dataset.kind = "error";
        }
      }

      function applyProviderConfigDialog() {
        const layer = document.querySelector(`#${settingsModalId} [data-provider-config-dialog="true"]`);
        if (!layer || !settingsProviderDraft) return false;
        const isNew = layer.dataset.providerConfigMode === "new";
        const idNode = layer.querySelector('[data-provider-config-field="provider_id"]');
        const nameNode = layer.querySelector('[data-provider-config-field="name"]');
        const sourceNode = layer.querySelector('[data-provider-config-field="source_provider"]');
        const baseUrlNode = layer.querySelector('[data-provider-config-field="base_url"]');
        const envNode = layer.querySelector('[data-provider-config-field="env_key"]');
        const apiKeyNode = layer.querySelector('[data-provider-config-field="api_key"]');
        const sectionNode = layer.querySelector('[data-provider-config-field="section_text"]');
        const provider = String(idNode?.value || "").trim().toLowerCase();
        // 显示名称缺省时回退 Provider ID（默认名称与 Provider ID 一致）。
        const displayName = String(nameNode?.value || "").trim() || provider;
        const settings = hudSettingsFromPayload();
        const providerRegistryEntry = settings.provider_registry?.[provider] || {};
        const usesCodexAuth = !isNew && providerRegistryEntry.usesCodexAuth === true;
        const usesExperimentalBearer = providerRegistryEntry.usesExperimentalBearer === true;
        if (!isNew && providerRegistryEntry.officialAccount === true) {
          setProviderConfigDialogError("官方账号登录时，默认 Codex App Provider 由 Codex Desktop 管理，不支持编辑。");
          return false;
        }
        const sectionText = String(sectionNode?.value || "");
        const baseUrl = sectionNode
          ? providerSectionBasicString(sectionText, "base_url").trim().replace(/\/+$/, "")
          : String(baseUrlNode?.value || "").trim().replace(/\/+$/, "");
        const envKey = usesCodexAuth
          ? ""
          : sectionNode
          ? providerSectionBasicString(sectionText, "env_key").trim()
          : String(envNode?.value || "").trim();
        const apiKey = String(apiKeyNode?.value || "");
        const desktopModels = providerDesktopModelSelectionValues(layer);
        const desktopModel = desktopModels[0] || "";
        const useProxy = layer.querySelector('[data-provider-config-field="use_proxy"]')?.checked === true;
        const proxyPort = Number(layer.querySelector('[data-provider-config-field="proxy_port"]')?.value || "7897");
        if (!Number.isInteger(proxyPort) || proxyPort < 1 || proxyPort > 65535) {
          setProviderConfigDialogError("代理端口必须为 1–65535。");
          return false;
        }
        if (!/^[A-Za-z0-9_-]+$/.test(provider) || (isNew && provider === "custom")) {
          setProviderConfigDialogError("Provider ID 只能使用字母、数字、连字符或下划线，且不能是 custom。");
          return false;
        }
        if (["openai", "ollama", "lmstudio"].includes(String(provider).toLowerCase())) {
          setProviderConfigDialogError("Provider ID 与 Codex 内置 Provider 重名（openai / ollama / lmstudio），内置 Provider 无法覆盖，请改用其它 ID（例如 ollama-local）。");
          return false;
        }
        if (!baseUrl || /[\r\n]/.test(baseUrl)) {
          setProviderConfigDialogError("Base URL 不能为空且必须是单行文本。");
          return false;
        }
        const existingCodex = codexProviderDrafts.get(provider);
        if (envKey && !/^[A-Za-z_][A-Za-z0-9_]*$/.test(envKey)) {
          setProviderConfigDialogError("请输入有效的用户环境变量名称。");
          return false;
        }
        if (!envKey && (isNew || (!usesCodexAuth && existingCodex?.originalEnvKey))) {
          setProviderConfigDialogError("请输入有效的用户环境变量名称。");
          return false;
        }
        const existing = settingsProviderDraft.providers[provider];
        if (isNew && providerDeleteUiState.get(provider)?.pending) {
          setProviderConfigDialogError(`Provider ${provider} 正在后台删除，请等待完成后再添加。`);
          return false;
        }
        if (isNew && existing) {
          setProviderConfigDialogError(`Provider ${provider} 已存在。`);
          return false;
        }
        if (
          !apiKey
          && (isNew || (usesCodexAuth && !existingCodex?.hasApiKey))
          && !existingCodex?.hasApiKey
        ) {
          setProviderConfigDialogError(
            isNew
              ? "新增供应商时请输入 API key。"
              : "默认 Codex App Provider 尚未配置 API key，请填写后再保存。",
          );
          return false;
        }
        // API key 随原供应商配置热读；保存后自动刷新预创建会话。
        if (isNew) {
          providerDeleteUiState.delete(provider);
          const sourceProvider = String(sourceNode?.value || "").trim().toLowerCase();
          const sourceEntry = settingsProviderDraft.providers[sourceProvider];
          const sourceTable = sourceEntry?.settings?.model_prices
            || latestOfficialModelPrices(settings)
            || settings.default_model_prices
            || settings.model_prices;
          const includeInStats = layer.querySelector('input[name="codex-provider-scope"]:checked')?.value === "included";
          settingsProviderDraft.order.push(provider);
          settingsProviderDraft.providers[provider] = {
            enabled: includeInStats,
            notificationOnly: !includeInStats,
            settings: {
              model_prices: cloneProviderModelPrices(sourceTable, provider),
              pricing_url: "",
              weekly_adjustment_usd: 0,
            },
          };
          settingsProviderDraft.activeProvider = provider;
          window[settingsProviderName] = provider;
        } else if (!existing) {
          setProviderConfigDialogError(`Provider ${provider} 当前没有可编辑的价格草稿。`);
          return false;
        }
        codexProviderDrafts.set(provider, {
          providerId: provider,
          name: displayName,
          baseUrl,
          envKey,
          configText: sectionText,
          useProxy,
          proxyPort: String(proxyPort),
          desktopModel,
          desktopModels,
          backgroundModelMappings: providerBackgroundMappings(layer),
          apiKey,
          isNew: isNew || existingCodex?.isNew === true,
          hasApiKey: !!apiKey || existingCodex?.hasApiKey === true,
          originalEnvKey: existingCodex?.originalEnvKey || "",
        });
        codexProviderDirty.add(provider);
        // 输入了自定义模型名时，把它一并写入该供应商的模型单价列表（单价默认 0）。
        const addedCustomModelPrice = addCustomModelPriceToDraft(
          provider,
          String(
            layer.querySelector('[data-provider-config-field="chat_model"]')?.value || "",
          ).trim(),
        );
        if (addedCustomModelPrice) settingsDirtyProviders.add(provider);
        closeSettingsConfirm();
        renderSettingsProviderEditor();
        renderSettingsProviderTabs();
        // 新增/编辑供应商后直接自动保存生效，无需再点设置页「保存」。
        if (isNew) {
          // 新增供应商时直接保存新价格，不再弹出「保存新价格」确认对话框。
          commitSettingsFromDraft(`正在保存供应商 ${displayName} 配置...`, {
            skipPricingDialog: true,
          });
          return true;
        }
        // 编辑供应商只保存 provider 配置（Base URL / 环境变量 / API key / config.toml 段），
        // 不提交 model 单价，避免触发价格变更校验或「保存新价格」确认流程。
        const submitted = submitSettingsCommand(
          { action: "save", codexProviders: collectCodexProviderUpdates() },
          `正在保存供应商 ${displayName} 配置...`,
        );
        if (submitted) {
          codexProviderDirty.clear();
          renderSettingsProviderTabs();
        }
        return true;
      }

      function addCustomModelPriceToDraft(provider, model) {
        // 把对话框中输入的「自定义模型名称」也写入该供应商的模型单价列表，
        // 单价默认全为 0，便于用户后续直接在此列表填写真实价格。
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const normalizedModel = String(model || "").trim();
        if (!normalizedProvider || !normalizedModel) return false;
        const entry = settingsProviderDraft?.providers?.[normalizedProvider];
        if (!entry) return false;
        const table = entry.settings?.model_prices && typeof entry.settings.model_prices === "object"
          ? entry.settings.model_prices
          : {};
        const exists = Object.entries(table).some(([key, row]) => {
          const rowModel = String(row?.model || key || "").trim().toLowerCase();
          return rowModel === normalizedModel.toLowerCase();
        });
        if (exists) return false;
        entry.settings = {
          ...entry.settings,
          model_prices: {
            ...table,
            [normalizedModel]: {
              model: normalizedModel,
              input: 0,
              cached_input: 0,
              cache_write: 0,
              output: 0,
              reasoning: 0,
              provider: normalizedProvider,
            },
          },
        };
        return true;
      }

      function openProviderDeleteDialog(provider = "") {
        const dialog = settingsDialogRoot();
        if (!dialog || !settingsProviderDraft) return;
        const settings = hudSettingsFromPayload();
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider || normalizedProvider === settingsProviderDraft.appProvider) {
          setSettingsStatus("默认 Codex App Provider 不支持删除。", "error");
          return;
        }
        if (!settingsProviderDraft.providers?.[normalizedProvider]) {
          setSettingsStatus("找不到要删除的供应商。", "error");
          return;
        }
        closeSettingsConfirm();
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.providerDeleteDialog = "true";
        layer.dataset.providerDeleteProvider = normalizedProvider;
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card codex-usage-hud-provider-delete-card" data-tone="danger" role="alertdialog" aria-modal="true" aria-label="删除供应商">
            <div class="codex-usage-hud-settings-confirm-title">删除供应商：${escapeHtml(providerDisplayName(settings, normalizedProvider))}？</div>
            <div class="codex-usage-hud-settings-confirm-body">默认会删除 config.toml 中该供应商的相关配置，引用它的 Provider profile，以及响应的 API key 用户环境变量。下面两项为可选删除内容，默认不勾选。会话清理失败时保留残留记录，不影响删除供应商。</div>
            <div class="codex-usage-hud-provider-delete-options">
              <label><input type="checkbox" data-provider-delete-model-prices="true"><span>同时删除模型单价配置</span></label>
              <label><input type="checkbox" data-provider-delete-session-history="true"><span>删除相关会话（包括当前、运行中和已归档的 App 会话；保留正在活动的 CLI 会话）</span></label>
            </div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-delete-cancel" data-variant="ghost">取消</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-delete-confirm" data-primary="true" data-danger="true">删除供应商</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        layer.querySelector('[data-action="settings-provider-delete-confirm"]')?.focus?.();
      }

      function confirmProviderDeleteDialog() {
        const layer = document.querySelector(`#${settingsModalId} [data-provider-delete-dialog="true"]`);
        if (!layer) return false;
        const provider = String(layer.dataset.providerDeleteProvider || "").trim().toLowerCase();
        if (!provider || provider === settingsProviderDraft?.appProvider) {
          setSettingsStatus("默认 Codex App Provider 不支持删除。", "error");
          return false;
        }
        const deleteModelPrices = !!layer.querySelector('[data-provider-delete-model-prices="true"]')?.checked;
        const deleteSessionHistory = !!layer.querySelector('[data-provider-delete-session-history="true"]')?.checked;
        const requestId = typedSettingsRequestId("provider-delete");
        pricingWorkflowState.providerDeleteRequestId = requestId;
        pricingWorkflowState.providerDeleteProvider = provider;
        pricingWorkflowState.providerDeleteHasSessionHistory = deleteSessionHistory;
        providerDeleteUiState.set(provider, {
          requestId,
          pending: true,
          entry: settingsProviderDraft?.providers?.[provider],
          index: settingsProviderDraft?.order.indexOf(provider) ?? -1,
          codexDraft: codexProviderDrafts.get(provider),
          dirty: settingsDirtyProviders.has(provider),
          codexDirty: codexProviderDirty.has(provider),
          quickLaunch: settingsProviderDraft?.quickLaunchProviders?.has(provider),
        });
        closeSettingsConfirm();
        removeProviderFromSettingsUi(provider);
        const submitted = submitSettingsCommand(
          {
            action: "deleteProvider",
            requestId,
            provider,
            deleteModelPrices,
            deleteSessionHistory,
          },
          deleteSessionHistory
            ? "正在删除供应商并安全清理会话历史..."
            : "正在删除供应商 config.toml 配置...",
          { preserveOverlay: true },
        );
        if (!submitted) {
          restoreProviderInSettingsUi(provider, requestId);
          clearProviderDeleteWorkflow();
          closeSettingsConfirm();
        }
        return submitted;
      }

      function typedSettingsRequestId(prefix) {
        return `${String(prefix || "request")}-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
      }

      function refreshSessionIndexIfStale() {
        // Warm-index status is delivered via settingsCommandStatus responses
        // (sessionIndexStatus / sessionIndexControl). When the storage tab has
        // never seen a snapshot (fresh renderer or daemon restart), pull one
        // on open so the coverage banner and hints are not blank.
        const current = currentPayload();
        const cached = sessionCleanupState?.sessionIndex;
        const hasSnapshot = cached && typeof cached === "object" && Object.keys(cached).length > 0;
        const payloadSnapshot = current?.settingsCommandStatus?.sessionIndex
          || current?.sessionIndex;
        const hasPayloadSnapshot = payloadSnapshot
          && typeof payloadSnapshot === "object"
          && Object.keys(payloadSnapshot).length > 0;
        if (sessionCleanupState?.sessionIndexUiAttached === true && (hasSnapshot || hasPayloadSnapshot)) return;
        if (sessionCleanupState?.sessionIndexRefreshing) return;
        sessionCleanupState.sessionIndexUiAttached = true;
        sessionCleanupState.sessionIndexRefreshing = true;
        const requestId = typedSettingsRequestId("session-index-status");
        const submitted = submitSettingsCommand(
          { action: "sessionIndexStatus", requestId },
          "正在读取搜索索引状态...",
          { preserveOverlay: true, quiet: true },
        );
        if (!submitted) {
          sessionCleanupState.sessionIndexRefreshing = false;
          sessionCleanupState.sessionIndexUiAttached = false;
        }
        ctx.lifecycle.timeout("session_index_status_watchdog", () => {
          sessionCleanupState.sessionIndexRefreshing = false;
          if (sessionCleanupState.sessionIndexUiAttached === true && !hasSnapshot && !hasPayloadSnapshot) {
            sessionCleanupState.sessionIndexUiAttached = false;
          }
        }, 6000);
      }

      function detachSessionIndexUi() {
        if (sessionCleanupState?.sessionIndexUiAttached !== true) return false;
        sessionCleanupState.sessionIndexUiAttached = false;
        sessionCleanupState.sessionIndexRefreshing = false;
        const requestId = typedSettingsRequestId("session-index-detach");
        return submitSettingsCommand(
          { action: "sessionIndexControl", requestId, control: "cancel_ui" },
          "",
          { preserveOverlay: true, quiet: true },
        );
      }

      function forceFastSettingHtml(settings) {
        return `
          <label class="codex-usage-hud-fast-setting" title="为所有会话的 Responses 请求强制附加 Fast 档位；首次启用会接管 Codex 请求并提示重新加载配置，具体档位由上游支持情况决定。">
            <input type="checkbox" data-setting-key="force_fast_requests" ${settings.force_fast_requests ? "checked" : ""}>
            强制启用 Fast
          </label>
        `;
      }

        function renderSettingsModal(tab = "settings", status = "", { resetProviderDraft = false } = {}) {
        const root = document.getElementById(rootId);
        const modal = document.getElementById(settingsModalId);
        if (!root || !modal) return;
        if (modal.hidden) settingsModelListExpanded = false;
        const activeTab = ["storage", "backgroundUsage", "support", "about"].includes(tab) ? tab : "settings";
        if (activeTab === "storage" && settingsActiveTab === "storage" && !modal.hidden
          && sessionCleanupState.composingSearch && modal.contains(sessionCleanupState.composingSearch)) {
          sessionCleanupState.refreshAfterComposition = true;
          if (status) setSettingsStatus(status);
          return;
        }
        if (settingsActiveTab === "storage" && activeTab !== "storage") {
          sessionCleanupState.composingSearch = null;
          sessionCleanupState.refreshAfterComposition = false;
          detachSessionIndexUi();
        }
        const preserveSecondaryLayers = !modal.hidden
          && settingsActiveTab === activeTab
          && !resetProviderDraft;
        if (!preserveSecondaryLayers && sessionTransferState.open) {
          closeSessionTransferDialog();
        }
        const preservedSecondaryLayers = preserveSecondaryLayers
          ? Array.from(modal.querySelectorAll(
            ".codex-usage-hud-settings-dialog > .codex-usage-hud-settings-confirm-layer, "
            + ".codex-usage-hud-settings-dialog > .codex-usage-hud-codex-cli-layer"
          ))
          : [];
        const sessionCleanupConfirmToken = String(
          modal.querySelector('[data-session-cleanup-confirm="true"]')?.dataset.sessionCleanupConfirmToken || "",
        );
        if (!modal.hidden) {
          captureSettingsProviderForm();
          if (settingsActiveTab === "backgroundUsage") {
            captureBackgroundUsageScrollPositions();
          }
          if (settingsActiveTab === "storage") captureStorageUiState();
        }
        const settings = hudSettingsFromPayload();
        settingsActiveTab = activeTab;
        autoSavedSettingsSignature = JSON.stringify(settingsWithPersistedPriceTables(settings, settings));
        // 重新打开设置界面时重置粘性错误，避免上一轮的旧错误残留到新一轮。
        settingsStatusErrorSticky = false;
        writeSettingsUiState(true, activeTab);
        if (activeTab === "settings") ensureSettingsProviderDraft(settings, resetProviderDraft);
        const path = settingsPathLabel();
        const bridge = settingsBridgeUrl();
        const defaultStatus = activeTab === "about"
          ? "可检查 GitHub Release 并启动 Windows 安装器。"
          : activeTab === "storage"
            ? "扫描和永久删除仅在用户明确操作时执行。"
            : activeTab === "backgroundUsage"
            ? "费用为 HUD 本机估算 · 按本地日期统计"
            : (bridge ? "设置将保存到本地配置文件" : "设置桥接未连接，无法保存本地配置文件");
        modal.innerHTML = `
          <div class="codex-usage-hud-settings-dialog" data-active-tab="${escapeHtml(activeTab)}" role="dialog" aria-modal="true" aria-label="codex-usage-hud 设置">
            <div class="codex-usage-hud-settings-head">
              <div class="codex-usage-hud-settings-title">codex-usage-hud v${escapeHtml(appVersion())}</div>
              <button type="button" class="codex-usage-hud-settings-close" data-action="settings-close" aria-label="关闭">×</button>
            </div>
            <div class="codex-usage-hud-settings-tabs" role="tablist">
              <button type="button" class="codex-usage-hud-settings-tab" data-action="settings-tab" data-tab="settings" data-active="${activeTab === "settings"}">设置</button>
              <button type="button" class="codex-usage-hud-settings-tab" data-action="settings-tab" data-tab="storage" data-active="${activeTab === "storage"}">会话管理</button>
              <button type="button" class="codex-usage-hud-settings-tab" data-action="settings-tab" data-tab="backgroundUsage" data-active="${activeTab === "backgroundUsage"}">用量总览</button>
              <button type="button" class="codex-usage-hud-settings-tab" data-action="settings-tab" data-tab="support" data-active="${activeTab === "support"}">请作者喝咖啡</button>
              <button type="button" class="codex-usage-hud-settings-tab" data-action="settings-tab" data-tab="about" data-active="${activeTab === "about"}">版本更新</button>
            </div>
            <div class="codex-usage-hud-settings-body">
              ${activeTab === "support" ? supportPanelHtml(settings, path) : activeTab === "about" ? aboutPanelHtml(path) : activeTab === "storage" ? storagePanelHtml() : activeTab === "backgroundUsage" ? backgroundUsagePanelHtml() : settingsPanelHtml(settings, bridge, path)}
            </div>
            <div class="codex-usage-hud-settings-actions">
              <div class="codex-usage-hud-settings-status" data-settings-status="true">${escapeHtml(status || defaultStatus)}</div>
              <div>
                ${activeTab === "settings" ? forceFastSettingHtml(settings) : ""}
                ${activeTab === "settings" ? '<button type="button" class="codex-usage-hud-settings-action" data-action="settings-manage" data-variant="ghost">重载/退出</button>' : ""}
                ${activeTab === "settings" ? '<button type="button" class="codex-usage-hud-settings-action" data-action="settings-restart" hidden>立即重启 HUD</button>' : activeTab === "backgroundUsage" ? '<button type="button" class="codex-usage-hud-settings-action" data-action="background-usage-refresh">刷新</button> <button type="button" class="codex-usage-hud-settings-action" data-action="settings-close" data-primary="true">关闭</button>' : activeTab === "about" ? '<button type="button" class="codex-usage-hud-settings-action" data-action="settings-check-update">检查更新</button> <button type="button" class="codex-usage-hud-settings-action" data-action="settings-install-update" data-primary="true" disabled>安装更新</button>' : '<button type="button" class="codex-usage-hud-settings-action" data-action="settings-close" data-primary="true">关闭</button>'}
              </div>
            </div>
          </div>
        `;
        const nextDialog = modal.querySelector(".codex-usage-hud-settings-dialog");
        if (nextDialog) {
          for (const layer of preservedSecondaryLayers) nextDialog.appendChild(layer);
        }
        modal.hidden = false;
        const overlayBackendSelect = nextDialog?.querySelector('[data-setting-key="work_overlay_backend"]');
        overlayBackendSelect?.addEventListener("change", syncDesktopOverlayDependency);
        syncDesktopOverlayDependency();
        if (activeTab === "settings") {
          syncSettingsProviderTabNavigation(nextDialog);
          revealSettingsProviderTab(nextDialog?.querySelector('[data-provider-tab="true"][aria-selected="true"]'));
          syncSettingsProviderTabNavigation(nextDialog);
        }
        ensureRestReminderCountdownTicker();
        ensureSessionCleanupElapsedTicker();
        updateAboutActionButtons(currentUpdateState());
        if (activeTab === "storage") {
          restoreStorageUiState();
          restoreSessionCleanupConfirm(sessionCleanupConfirmToken);
          requestSessionCleanupWorkdirOptions({ force: true });
          refreshSessionIndexIfStale();
          if (
            String(sessionCleanupState.search || "").trim()
            && !sessionCleanupState.searchRequestId
            && sessionCleanupState.searchResultState !== "completed"
          ) {
            requestSessionCleanupSearch(sessionCleanupState.search);
          }
        }
        if (activeTab === "backgroundUsage") {
          restoreBackgroundUsageScrollPositions();
          if (backgroundUsageSessionRankingMode()) {
            void loadBackgroundUsage();
          } else {
            const revision = Math.max(0, Number(currentPayload()?.backgroundUsageRevision || 0));
            if (!backgroundUsageState.data || backgroundUsageState.loadedRevision !== revision
                || backgroundUsageState.loadedFilterKey !== backgroundUsageFilterKey()) {
              void loadBackgroundUsage({ force: true });
            } else if (backgroundUsageState.selectedEventId && !backgroundUsageState.detail) {
              // Keep default markViewed=false here: explicit list click and the open
              // notification path pass markViewed:true themselves.
              void loadBackgroundUsageDetail(backgroundUsageState.selectedEventId);
            }
          }
        }
      }

      function restoreOpenSettingsModal() {
        const modal = document.getElementById(settingsModalId);
        const settingsUiState = readSettingsUiState();
        if (!modal || !modal.hidden || settingsUiState?.open !== true) return false;
        renderSettingsModal(String(settingsUiState.tab || settingsActiveTab));
        return true;
      }
      // 供会话内检索浮窗的「返回会话管理」按钮调用：直接打开设置页到会话管理标签。
      window.__codexUsageHudOpenSessionCleanup = (tab = "storage") => renderSettingsModal(tab);

      function settingsPanelHtml(settings, bridge, path) {
        ensureSettingsProviderDraft(settings);
        const overlaySelectableMax = workOverlaySelectableMax();
        const overlayValue = Math.min(
          overlaySelectableMax,
          Math.max(0, Math.round(Number(settings.work_overlay_max_items) || 0)),
        );
        const overlayOptions = Array.from({ length: overlaySelectableMax + 1 }, (_, index) => `
          <option value="${index}" ${overlayValue === index ? "selected" : ""}>${index}${index === 0 ? " - 不启用" : ""}</option>
        `).join("");
        const overlaySide = String(settings.work_overlay_side || "right").toLowerCase() === "left"
          ? "left"
          : "right";
        const overlaySideOptions = `
          <option value="right" ${overlaySide === "right" ? "selected" : ""}>右侧</option>
          <option value="left" ${overlaySide === "left" ? "selected" : ""}>左侧</option>
        `;
        const overlayDependency = desktopOverlayDependency();
        const rustOverlayOptionDisabled = overlayDependency.rustAvailable ? "" : "disabled";
        const pysideOverlayOptionDisabled = overlayDependency.pyside6Selectable === false ? "disabled" : "";
        const workOverlayBackend = selectedWorkOverlayBackend(settings);
        const weekdayOptions = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
          .map((label, index) => `<option value="${index}" ${Number(settings.weekly_reset_weekday) === index ? "selected" : ""}>${label}</option>`)
          .join("");
        return `
          <div class="codex-usage-hud-settings-grid">
            <div class="codex-usage-hud-settings-field">
              <label>日额度 USD</label>
              <input data-setting-key="daily_budget_usd" type="number" min="0" step="0.01" value="${escapeHtml(settings.daily_budget_usd)}">
            </div>
            <div class="codex-usage-hud-settings-field">
              <label>周额度 USD</label>
              <input data-setting-key="weekly_budget_usd" type="number" min="0" step="0.01" value="${escapeHtml(settings.weekly_budget_usd)}">
            </div>
            <div class="codex-usage-hud-settings-field">
              <label>日额度重置时间</label>
              <input data-setting-key="daily_reset_time" type="time" value="${escapeHtml(settings.daily_reset_time)}">
            </div>
            <div class="codex-usage-hud-settings-field">
              <label>周额度重置</label>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                <select data-setting-key="weekly_reset_weekday">${weekdayOptions}</select>
                <input data-setting-key="weekly_reset_time" type="time" value="${escapeHtml(settings.weekly_reset_time)}">
              </div>
            </div>
            <div class="codex-usage-hud-settings-compact-row">
              <div class="codex-usage-hud-settings-compact-inputs">
                <div class="codex-usage-hud-settings-field">
                  <label>超额提醒阈值</label>
                  <input data-setting-key="budget_thresholds" value="${escapeHtml(thresholdText(settings))}" placeholder="50,80,100">
                </div>
                <div class="codex-usage-hud-settings-field">
                  <label>会话进度气泡数量（0 为关闭）</label>
                  <select data-setting-key="work_overlay_max_items">${overlayOptions}</select>
                </div>
              </div>
              <div class="codex-usage-hud-settings-field">
                <label>气泡运行环境</label>
                <div class="codex-usage-hud-overlay-runtime-row">
                  <select data-setting-key="work_overlay_backend" aria-label="气泡运行环境">
                    <option value="rust" ${rustOverlayOptionDisabled} ${workOverlayBackend === "rust" ? "selected" : ""}>Rust 原生</option>
                    <option value="pyside6" ${pysideOverlayOptionDisabled} ${workOverlayBackend !== "rust" ? "selected" : ""}>PySide6</option>
                  </select>
                  <div data-desktop-overlay-dependency="true">${desktopOverlayDependencyHtml()}</div>
                  <label class="codex-usage-hud-overlay-side-control" title="选择会话进度气泡显示在屏幕哪一侧">
                    <select data-setting-key="work_overlay_side" aria-label="气泡位置">${overlaySideOptions}</select>
                  </label>
                </div>
              </div>
            </div>
          </div>
          <div class="codex-usage-hud-provider-editor" data-provider-editor="true" data-active-provider="${escapeHtml(settingsProviderDraft?.activeProvider || "")}">
            ${settingsProviderEditorHtml(settings)}
          </div>
        `;
      }

      function restReminderStatusTitle(state, configEnabled) {
        if (!configEnabled) return "未开启";
        switch (String(state || "")) {
          case "work": return "专注中";
          case "prompt": return "等待选择";
          case "postponed": return "已延迟";
          case "resting":
          case "break": return "休息中";
          case "lunch": return "午休";
          case "away": return "离开中";
          case "off": return "非工作时段";
          case "disabled": return "未开启";
          default: return "专注中";
        }
      }

"""

_TEXT_SUFFIX = r"""      // 状态栏是否正在展示一条「粘性错误」。为 true 时，兜底刷新（后台每轮
      // 渲染都会清空 settings_command_status，下一轮只带来 updateState 文案）
      // 不得覆盖当前错误文本，只有真实的新结果或用户操作才会清除，从而
      // 让错误信息显示久一点，不被后来的信息刷掉。
      let settingsStatusErrorSticky = false;
      let settingsRestartPending = false;
      let settingsRestartCodex = false;
      // 默认供应商编辑时，用户在重启确认弹窗中做出的决策：
      // null = 尚未决策（点击「应用」时弹出确认框）；
      // "later" = 稍后重启（保存但不重启）；
      // "now" = 立即重启（保存后自动重启 Codex Desktop）。
      let providerRestartDecision = null;
      // 保存提交后待执行的重启动作，由 applySettingsCommandStatus 在保存成功后消费。
      let pendingProviderRestartAfterSave = null;
      let providerCloneRequestId = "";
      let providerCloneLoadingTimer = null;
      let providerClonePollTimer = null;
      let providerCloneExpectedId = "";
      let providerCloneSourceId = "";
      let providerCloneDisplayName = "";

      function setSettingsStatus(text, kind = "") {
        const node = document.querySelector(`#${settingsModalId} [data-settings-status="true"]`);
        if (!node) return;
        text = String(text || "");
        kind = String(kind || "");
        if (text && kind === "error") {
          settingsStatusErrorSticky = true;
        } else {
          settingsStatusErrorSticky = false;
        }
        node.textContent = text;
        node.dataset.kind = kind;
      }

      function setSettingsRestartVisible(visible, { codex = false } = {}) {
        const node = document.querySelector(`#${settingsModalId} [data-action="settings-restart"]`);
        if (!node) return;
        node.hidden = !visible;
        node.dataset.restartTarget = codex ? "codex" : "hud";
        node.textContent = codex ? "立即重启 Codex Desktop" : "立即重启 HUD";
      }

      function clearSettingsRestartPrompt() {
        settingsRestartPending = false;
        settingsRestartCodex = false;
        setSettingsRestartVisible(false);
      }

      function setSettingsActionState(actionName, { label = "", disabled = false } = {}) {
        const node = document.querySelector(`#${settingsModalId} [data-action="${actionName}"]`);
        if (!(node instanceof HTMLButtonElement)) return;
        if (label) node.textContent = label;
        node.disabled = !!disabled;
      }

      function formatRestReminderClock(milliseconds) {
        if (!Number.isFinite(milliseconds) || milliseconds <= 0) return "--:--:--";
        return new Date(milliseconds).toLocaleTimeString("zh-CN", {
          hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
        });
      }

      function formatRestReminderInputTime(milliseconds) {
        const value = Number.isFinite(milliseconds) && milliseconds > 0
          ? new Date(milliseconds)
          : new Date();
        return [value.getHours(), value.getMinutes()]
          .map((item) => String(item).padStart(2, "0"))
          .join(":");
      }

      function formatRestReminderRemaining(seconds) {
        if (!Number.isFinite(seconds) || seconds < 0) return "--:--:--";
        const total = Math.max(0, Math.ceil(seconds));
        const hours = Math.floor(total / 3600);
        const minutes = Math.floor((total % 3600) / 60);
        const remainder = total % 60;
        return [hours, minutes, remainder].map((value) => String(value).padStart(2, "0")).join(":");
      }

      function restReminderSummarySeconds(timing, now = Date.now()) {
        const completed = Math.max(0, Number(timing?.completedTodaySeconds) || 0);
        const saved = Math.max(0, Number(timing?.todayRestedSeconds) || 0);
        const state = String(timing?.state || "");
        if (state !== "resting" && state !== "break") return Math.max(saved, completed);
        const started = Number(timing?.restStartedAtMs) || 0;
        const ends = Number(timing?.restEndsAtMs || timing?.breakEndsAtMs) || 0;
        const elapsed = started > 0
          ? Math.max(0, (Math.min(now, ends || now) - started) / 1000)
          : Math.max(0, Number(timing?.currentRestElapsedSeconds) || 0);
        return Math.max(saved, completed + elapsed);
      }

      function restReminderSummaryCount(timing) {
        const saved = Math.max(0, Math.round(Number(timing?.todayRestedCount) || 0));
        const completed = Math.max(0, Math.round(Number(timing?.completedTodayCount) || 0));
        const state = String(timing?.state || "");
        const active = (state === "resting" || state === "break")
          && Number(timing?.restStartedAtMs) > 0;
        return Math.max(saved, completed + (active ? 1 : 0));
      }

      function restReminderSummaryText(timing, now = Date.now()) {
        return `今日已休息 ${formatRestReminderRemaining(restReminderSummarySeconds(timing, now))} 共${restReminderSummaryCount(timing)}次`;
      }

      function syncRestReminderCountdown() {
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden || settingsActiveTab !== "support") return;
        const timing = currentPayload()?.restReminder;
        const configEnabled = !!timing?.enabled;
        const running = configEnabled && timing?.running !== false;
        const state = String(timing?.state || (configEnabled ? "work" : "disabled"));
        const statusBox = modal.querySelector('.codex-usage-hud-rest-reminder-status');
        const statusTitle = modal.querySelector('[data-rest-reminder-status-title="true"]');
        const remaining = modal.querySelector('[data-rest-reminder-remaining="true"]');
        const summary = modal.querySelector('[data-rest-reminder-summary="true"]');
        const startInput = modal.querySelector('[data-rest-reminder-start-time="true"]');
        if (statusBox) statusBox.dataset.state = state;
        if (statusTitle) statusTitle.textContent = restReminderStatusTitle(state, configEnabled);
        if (summary) {
          const summaryText = restReminderSummaryText(timing);
          summary.textContent = summaryText;
          summary.title = summaryText;
        }
        if (startInput && startInput.dataset.userEdited !== "true") {
          const nextStart = formatRestReminderInputTime(Number(timing?.timerStartedAtMs));
          if (startInput.value !== nextStart) startInput.value = nextStart;
        }
        if (remaining) {
          if (state === "resting" || state === "break") {
            remaining.textContent = formatRestReminderRemaining(
              (Number(timing?.restEndsAtMs || timing?.breakEndsAtMs) - Date.now()) / 1000,
            );
          } else if (state === "prompt") {
            remaining.textContent = timing?.promptWaitInfinite === true
              ? "等待你的选择"
              : formatRestReminderRemaining(
                (Number(timing?.promptEndsAtMs) - Date.now()) / 1000,
              );
          } else if (state === "postponed") {
            remaining.textContent = formatRestReminderRemaining(
              (Number(timing?.postponeEndsAtMs) - Date.now()) / 1000,
            );
          } else {
            remaining.textContent = running
              ? formatRestReminderRemaining((Number(timing?.nextReminderAtMs) - Date.now()) / 1000)
              : "--:--:--";
          }
        }
      }

      function ensureRestReminderCountdownTicker() {
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden || settingsActiveTab !== "support") {
          if (restReminderCountdownTimer) {
            ctx.lifecycle.clearInterval(restReminderCountdownTimer);
            restReminderCountdownTimer = 0;
          }
          return;
        }
        syncRestReminderCountdown();
        if (!restReminderCountdownTimer) {
          restReminderCountdownTimer = ctx.lifecycle.interval(
            "rest_reminder_settings",
            syncRestReminderCountdown,
            1000,
          );
        }
      }

      function canInstallUpdate(state) {
        const phase = String(state?.phase || "");
        return ["available", "paused", "ready"].includes(phase)
          || (phase === "error" && !!state?.visible && !!state?.assetName);
      }

      function updateAboutActionButtons(state) {
        const phase = String(state?.phase || "");
        const progressText = String(state?.progressText || "").trim();
        let checkLabel = "检查更新";
        let installLabel = "安装更新";
        let disableCheck = false;
        let disableInstall = !canInstallUpdate(state);
        if (phase === "checking") {
          checkLabel = "检查中...";
          installLabel = "请稍候";
          disableCheck = true;
          disableInstall = true;
        } else if (phase === "downloading") {
          installLabel = progressText ? `下载中 ${progressText}` : "下载中...";
          disableCheck = true;
          disableInstall = true;
        } else if (phase === "ready") {
          installLabel = "打开安装器";
        }
        setSettingsActionState("settings-check-update", {
          label: checkLabel,
          disabled: disableCheck,
        });
        setSettingsActionState("settings-install-update", {
          label: installLabel,
          disabled: disableInstall,
        });
      }

      function showSettingsRestartPrompt(message, kind = "error", { codex = false } = {}) {
        settingsRestartPending = true;
        settingsRestartCodex = codex;
        setSettingsStatus(
          `${message} 是否立即重启${codex ? " Codex Desktop" : " HUD"}？关闭窗口可稍后重启。`,
          kind,
        );
        setSettingsRestartVisible(true, { codex });
      }

      // 默认供应商编辑时，点击「应用」后弹出的重启确认框。
      // 三个选项：取消（不保存）、稍后重启（保存不重启）、立即重启（保存并重启）。
      function openProviderRestartConfirmDialog(provider = "") {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        const registryEntry = hudSettingsFromPayload().provider_registry?.[normalizedProvider] || {};
        const usesCodexAuth = normalizedProvider === "custom"
          || registryEntry.requiresOpenaiAuth === true;
        const credentialReloadText = usesCodexAuth
          ? "API key 写入 auth.json 后，Codex Desktop 在运行中不会重新读取，重启后才会生效"
          : "API key 写入用户环境变量后，已运行的 Codex Desktop 不会获得新的值，重启后才会生效";
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.providerRestartDialog = "true";
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card" role="alertdialog" aria-modal="true" aria-label="修改 API key 生效方式">
            <div class="codex-usage-hud-settings-confirm-kicker">Codex Desktop</div>
            <div class="codex-usage-hud-settings-confirm-title">修改 API key 的生效方式</div>
            <div class="codex-usage-hud-settings-confirm-body">${credentialReloadText}；Base URL / 名称等修改已即时生效（新会话）。\n\n也可以把当前供应商克隆为一个带新 key 的新供应商并切换为默认——新 key 直接写入 config.toml，无需重启即可生效，原供应商保留。\n\n选择操作方式：</div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-restart-cancel" data-variant="ghost">取消</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-clone-switch" data-primary="true">克隆并切换（无需重启）</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-restart-now">立即重启</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-provider-restart-later">稍后重启</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        layer.querySelector('[data-action="settings-provider-clone-switch"]')?.focus?.();
      }

      function closeProviderRestartConfirmDialog() {
        const layer = document.querySelector(`#${settingsModalId} [data-provider-restart-dialog="true"]`);
        if (layer) layer.remove();
      }

      // 弹窗按钮回调：设置重启决策后重新执行 applyProviderConfigDialog 完成保存。
      function applyProviderConfigWithRestartDecision(decision) {
        providerRestartDecision = decision;
        closeProviderRestartConfirmDialog();
        applyProviderConfigDialog();
      }

      // 后端已在克隆 config.toml 的同一工作流中持久化 HUD 单价与供应商顺序；
      // 这里仅做即时 UI 对齐，不再发起容易被后续 payload 覆盖的级联保存命令。
      function handleProviderCloneSwitchResult(result) {
        const newId = String(result.newProviderId || "").trim().toLowerCase();
        const sourceId = String(result.providerId || "").trim().toLowerCase();
        if (!newId || !sourceId || newId === sourceId) return false;
        const settings = hudSettingsFromPayload();
        const draft = ensureSettingsProviderDraft(settings);
        const sourceEntry = draft.providers[sourceId];
        const sourceTable = sourceEntry?.settings?.model_prices
          || settings.default_model_prices
          || settings.model_prices
          || {};
        if (!draft.order.includes(newId)) draft.order.push(newId);
        if (!draft.providers[newId]) {
          draft.providers[newId] = {
            enabled: true,
            notificationOnly: false,
            settings: {
              model_prices: cloneProviderModelPrices(sourceTable, newId),
              pricing_url: sourceEntry?.settings?.pricing_url || "",
              weekly_adjustment_usd: sourceEntry?.settings?.weekly_adjustment_usd || 0,
            },
          };
        }
        draft.activeProvider = newId;
        // 默认供应商标记立即对齐：不依赖后端 settings_changed 的时序，前端先把
        // HUD 侧 appProvider 与 config.toml 已切换的顶层 model_provider 保持一致。
        draft.appProvider = newId;
        window[settingsProviderName] = newId;
        renderSettingsProviderTabs();
        renderSettingsProviderEditor();
        return result.hudSettingsCloned === true;
      }

      function finishProviderCloneWorkflow(requestId = "") {
        const expected = String(providerCloneRequestId || "");
        const received = String(requestId || "");
        if (expected && received && expected !== received) return false;
        if (providerCloneLoadingTimer !== null) {
          window.clearTimeout(providerCloneLoadingTimer);
          providerCloneLoadingTimer = null;
        }
        if (providerClonePollTimer !== null) {
          window.clearTimeout(providerClonePollTimer);
          providerClonePollTimer = null;
        }
        const layer = document.querySelector(
          `#${settingsModalId} [data-loading-mode="provider-clone"]`,
        );
        if (layer) layer.remove();
        providerCloneRequestId = "";
        providerCloneExpectedId = "";
        providerCloneSourceId = "";
        providerCloneDisplayName = "";
        return true;
      }

      function expectedProviderCloneId(sourceProvider) {
        const source = String(sourceProvider || "").trim().toLowerCase();
        const existing = new Set(settingsProviderNames(hudSettingsFromPayload()));
        const base = `${source}-copy`;
        let candidate = base;
        let suffix = 2;
        while (existing.has(candidate)) {
          candidate = `${base}${suffix}`;
          suffix += 1;
        }
        return candidate;
      }

      function pollProviderClonePersistence(requestId) {
        const expected = String(providerCloneExpectedId || "");
        const bridge = settingsBridgeUrl();
        if (!expected || !bridge || providerCloneRequestId !== requestId) return;
        fetch(`${bridge}/settings`, { cache: "no-store" })
          .then((response) => response.ok ? response.json() : null)
          .then((payload) => {
            if (providerCloneRequestId !== requestId) return;
            const settings = payload?.settings;
            const order = Array.isArray(settings?.provider_order)
              ? settings.provider_order.map((item) => String(item || "").trim().toLowerCase())
              : [];
            const persisted = settings?.provider_settings?.[expected];
            if (order.includes(expected) && persisted && typeof persisted === "object") {
              const result = {
                providerId: providerCloneSourceId,
                newProviderId: expected,
                name: `${providerCloneDisplayName}（副本）`,
                hudSettingsCloned: true,
              };
              finishProviderCloneWorkflow(requestId);
              handleProviderCloneSwitchResult(result);
              setSettingsStatus(
                `已克隆为供应商「${result.name}」并切换为默认（新 key 已生效，无需重启），原供应商保留。`,
                "",
              );
              return;
            }
            providerClonePollTimer = window.setTimeout(
              () => pollProviderClonePersistence(requestId),
              100,
            );
          })
          .catch(() => {
            if (providerCloneRequestId !== requestId) return;
            providerClonePollTimer = window.setTimeout(
              () => pollProviderClonePersistence(requestId),
              200,
            );
          });
      }

      function beginProviderCloneWorkflow(requestId, displayName, sourceProvider) {
        finishProviderCloneWorkflow();
        providerCloneRequestId = String(requestId || "");
        providerCloneSourceId = String(sourceProvider || "").trim().toLowerCase();
        providerCloneExpectedId = expectedProviderCloneId(providerCloneSourceId);
        providerCloneDisplayName = String(displayName || providerCloneSourceId);
        const expected = providerCloneRequestId;
        providerClonePollTimer = window.setTimeout(
          () => pollProviderClonePersistence(expected),
          100,
        );
        providerCloneLoadingTimer = window.setTimeout(() => {
          providerCloneLoadingTimer = null;
          if (!expected || providerCloneRequestId !== expected) return;
          openSettingsLoading({
            kicker: "正在克隆",
            title: `正在克隆供应商 ${displayName} 并切换`,
            body: "正在写入供应商配置、复制模型单价并切换默认供应商。完成后会自动打开副本。",
            mode: "provider-clone",
            dismissible: false,
          });
          const layer = document.querySelector(
            `#${settingsModalId} [data-loading-mode="provider-clone"]`,
          );
          if (layer) layer.dataset.providerCloneRequestId = expected;
        }, 350);
      }

      function setSettingsLoadingText({ kicker = "", title = "", body = "" } = {}) {
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"][data-loading-mode]`);
        if (!layer) return;
        const kickerNode = layer.querySelector(".codex-usage-hud-settings-confirm-kicker");
        const titleNode = layer.querySelector(".codex-usage-hud-settings-confirm-title");
        const bodyNode = layer.querySelector(".codex-usage-hud-settings-confirm-body");
        if (kickerNode) kickerNode.textContent = String(kicker || "");
        if (titleNode) titleNode.textContent = String(title || "");
        if (bodyNode) bodyNode.textContent = String(body || "");
      }

      function syncSettingsUpdateLoading(payload) {
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"][data-loading-mode]`);
        if (!layer) return;
        const mode = String(layer.dataset.loadingMode || "");
        const state = updateStateFromPayload(payload);
        const phase = String(state?.phase || "");
        const progressText = String(state?.progressText || "").trim();
        if (mode === "check-update") {
          if (phase === "checking") {
            setSettingsLoadingText({
              kicker: "正在检查",
              title: "正在检查更新",
              body: "HUD daemon 正在查询 GitHub Release。通常只需 1 到 3 秒。",
            });
            return;
          }
          closeSettingsConfirm();
          return;
        }
        if (mode === "install-update") {
          if (phase === "checking") {
            setSettingsLoadingText({
              kicker: "正在准备",
              title: "正在检查并准备安装更新",
              body: "HUD daemon 正在查询 GitHub Release，并准备下载安装包。",
            });
            return;
          }
          if (phase === "downloading") {
            setSettingsLoadingText({
              kicker: "正在下载",
              title: "正在下载安装更新",
              body: progressText
                ? `当前进度：${progressText}\n\n下载完成后会自动启动安装器。`
                : "正在下载 Windows 安装包。\n\n下载完成后会自动启动安装器。",
            });
            return;
          }
          closeSettingsConfirm();
        }
      }

      function pricingArtifactSeen(status, suffix) {
        const requestId = String(status?.requestId || "");
        const action = String(status?.action || "pricing");
        const key = `${requestId || action}:${suffix}`;
        if (pricingWorkflowState.handledArtifacts.has(key)) return true;
        pricingWorkflowState.handledArtifacts.set(key, true);
        while (pricingWorkflowState.handledArtifacts.size > 64) {
          const oldest = pricingWorkflowState.handledArtifacts.keys().next().value;
          pricingWorkflowState.handledArtifacts.delete(oldest);
        }
        return false;
      }

      function pricingPreviewRequestMatches(status) {
        if (String(status?.action || "") !== "fetchPricesPreview") return true;
        const expectedRequestId = String(pricingWorkflowState.pricingPreviewRequestId || "");
        const receivedRequestId = String(status?.requestId || "");
        return !!expectedRequestId && (!receivedRequestId || expectedRequestId === receivedRequestId);
      }

      function pricingPreviewLoadingMatches(status) {
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"][data-loading-mode="pricing-fetch"]`);
        return !!layer && pricingPreviewRequestMatches(status);
      }

      function closePricingPreviewLoading(status) {
        if (!pricingPreviewRequestMatches(status)) return;
        if (pricingPreviewLoadingMatches(status)) closeSettingsConfirm();
        pricingWorkflowState.pricingPreviewRequestId = "";
      }

      function discardPricingPreviewRequest() {
        pricingWorkflowState.pricingPreviewRequestId = "";
      }

      function applyPricingCommandStatus(status) {
        if (!status || typeof status !== "object") return;
        const action = String(status.action || "");
        const isPricingPreview = ["pricingImportPreview", "fetchPricesPreview"].includes(action);
        const previewResponseMatches = !isPricingPreview || pricingPreviewRequestMatches(status);
        if (!previewResponseMatches) return;
        if (action === "fetchPricesPreview") {
          closePricingPreviewLoading(status);
        }
        if (status.pricingSync && typeof status.pricingSync === "object") {
          hudSettingsFromPayload().pricing_sync = { ...status.pricingSync };
        }
        if (isPricingPreview && String(status.kind || "") === "error") {
          setPricingPreviewRefreshState(false, String(status.message || "价格获取失败。"));
          return;
        }
        if (String(status.kind || "") === "error") return;
        if (action === "fetchPricesPreview" && Array.isArray(status.pricingSync?.official_prices)) {
          pricingWorkflowState.latestOfficialSync = status.pricingSync;
        }
        // 「确认更新」提交成功后必须立刻反映新价格：否则价格弹窗与单价表会停在
        // 旧值上，看起来像没有生效。当前供应商若有未保存的单价草稿则保留表单，
        // 不覆盖用户正在编辑的内容。
        if (action === "pricingImportCommit") {
          closeSettingsConfirm();
          // 提交会把官方价格写入某个供应商的单价表：后台同步走默认(App)供应商，
          // 手动「检查价格更新」走当时选中的供应商。这里不猜 provider：把状态里
          // 携带的已提交单价表并入当前 payload，再让对账函数按单价表指纹决定重绘
          // 哪些供应商，这样不必等设置域重载或重启 HUD。
          const settings = currentPayload().settings;
          if (status.providerSettings && typeof status.providerSettings === "object") {
            const prev = settings.provider_settings && typeof settings.provider_settings === "object"
              ? settings.provider_settings
              : {};
            settings.provider_settings = { ...prev, ...status.providerSettings };
          }
          syncSettingsProviderDraftFromPayload();
          syncPricingApplyDirtyState();
          syncPricingUnreadIndicators();
          return;
        }
        if (
          status.pricingPreview
          && isPricingPreview
          && !pricingArtifactSeen(status, "preview")
        ) {
          openPricingImportPreview(status.pricingPreview, status.pricingPayload, {
            official: action === "fetchPricesPreview",
            checkedAt: status.pricingCheckedAt || status.pricingSync?.last_success_at || "",
            pricingSync: status.pricingSync,
            pricingSource: status.pricingSource,
          });
        }
        if (
          status.pricingPath
          && action === "pricingExport"
          && !pricingArtifactSeen(status, "export")
        ) {
          openPricingExportPrompt(status);
        }
        if (action === "savePricing") {
          settingsDirtyProviders.clear();
          codexProviderDirty.clear();
          renderSettingsProviderTabs();
          syncPricingApplyDirtyState();
        }
      }

      const sessionTransferPageSize = 50;
      // The session inventory is a snapshot: its ``status``/``selectable`` flags
      // were computed against whatever session the HUD was following at scan
      // time.  Opening the dialog right after switching sessions used to reuse a
      // minutes-old snapshot and keep rows disabled for a reason the user could
      // not see, so a stale snapshot is refreshed on open instead of trusted.
      const sessionTransferSnapshotStaleMs = 10000;
      let sessionTransferElapsedTimer = 0;

      function sessionTransferSnapshotStale(data) {
        if (!String(data?.revision || "").trim()) return true;
        const generatedAt = sessionCleanupDateValue(data?.generatedAt);
        if (generatedAt === null) return true;
        return Date.now() - generatedAt > sessionTransferSnapshotStaleMs;
      }

      function sessionTransferProviderTargets(settings, sourceProvider) {
        const draft = ensureSettingsProviderDraft(settings);
        const source = String(sourceProvider || "").trim().toLowerCase();
        const registry = settings?.provider_registry && typeof settings.provider_registry === "object"
          ? settings.provider_registry
          : {};
        const providerSettings = settings?.provider_settings && typeof settings.provider_settings === "object"
          ? settings.provider_settings
          : {};
        return (draft?.order || []).filter((provider) => {
          const normalized = String(provider || "").trim().toLowerCase();
          if (!normalized || normalized === source || normalized === "unknown") return false;
          const detail = registry[normalized] && typeof registry[normalized] === "object"
            ? registry[normalized]
            : {};
          if (detail.historicalOnly === true) return false;
          const profiles = Array.isArray(detail.profiles) && detail.profiles.length > 0;
          return normalized === String(draft?.appProvider || "").trim().toLowerCase()
            || detail.defined === true
            || profiles
            || Object.prototype.hasOwnProperty.call(providerSettings, normalized);
        });
      }

      function normaliseSessionTransferTargetProvider(settings, sourceProvider) {
        const targets = sessionTransferProviderTargets(settings, sourceProvider);
        const current = String(sessionTransferState.targetProvider || "").trim().toLowerCase();
        const next = targets.find((provider) => (
          String(provider || "").trim().toLowerCase() === current
        )) || targets[0] || "";
        sessionTransferState.targetProvider = String(next || "").trim();
        return targets;
      }

      function sessionTransferDataFromPayload() {
        return sessionCleanupFromPayload();
      }

      function sessionTransferCompletedSourceIds(operation = sessionTransferOperation()) {
        const action = String(operation?.action || "").trim().toLowerCase();
        const mode = String(operation?.mode || "").trim().toLowerCase();
        const state = String(operation?.state || "").trim().toLowerCase();
        if (
          action !== "sessiontransfer"
          || mode !== "migrate"
          || !new Set(["completed", "partial", "failed"]).has(state)
          || !Array.isArray(operation?.results)
        ) return new Set();
        return new Set(
          operation.results
            .filter((item) => item?.targetVisible === true && item?.targetResumable === true)
            .map((item) => String(item?.id || "").trim())
            .filter(Boolean),
        );
      }

      // The checkbox used to be gated by ``selectable`` alone, but that flag is
      // the *permanent deletion* protection.  It conflates two axes, and the
      // session the HUD currently follows lands on the wrong side of it: a copy
      // never deletes the source, so a stopped current session is a perfectly
      // good copy source, while a migration (which does delete it) is not.
      // ``active`` is the axis that must hold in both modes -- forking a
      // transcript that is still being written stops mid-turn.
      function sessionTransferRowEligible(item, mode = sessionTransferState.mode) {
        if (item?.selectable === true) return true;
        if (String(mode || "copy").toLowerCase() === "migrate") return false;
        return String(item?.status || "") === "current" && item?.active !== true;
      }

      // The scan core's ``blockedReason`` is an internal English sentence and
      // must never reach the screen; the user-visible reason is derived from
      // the status published next to it.
      function sessionTransferBlockedHint(item, mode = sessionTransferState.mode) {
        const status = String(item?.status || "idle");
        if (status === "current") {
          if (String(mode || "copy").toLowerCase() === "migrate") {
            return item?.active === true
              ? "当前会话仍在运行中，请先停止任务后再迁移"
              : "当前会话不能迁移（迁移会删除源会话），请先切换到其它会话后重新扫描";
          }
          return "当前会话仍在运行中，请先停止任务后重新扫描";
        }
        if (status === "running") return "会话仍在运行中，请先停止任务后重新扫描";
        if (status === "unresolved") return "会话映射无法确认，暂不可复制或迁移";
        if (status === "unavailable") return "本机当前无法执行该操作";
        return "该会话暂不可复制或迁移";
      }

      function sessionTransferRows(data = sessionCleanupFromPayload()) {
        const source = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
        if (!source) return [];
        const completedSourceIds = sessionTransferCompletedSourceIds();
        return sessionCleanupRows(data, {
          search: String(sessionTransferState.search || ""),
          dateStart: "",
          dateEnd: "",
          archive: "all",
          availability: "all",
          clientKind: "all",
          // Provider values are normalized by the scan core, but keep this
          // surface case-insensitive so old inventories remain selectable.
          modelProvider: "all",
          sort: "recent",
        }).filter((item) => (
          (item?.transferable !== false || item?.archived === true)
          && !completedSourceIds.has(String(item?.id || "").trim())
          // A verified target copy already exists for this source; its
          // deletion is still pending, so do not offer a duplicate copy.
          // (The source stays listed in storage management for deletion.)
          && item?.pendingSourceCleanup !== true
          && String(item?.modelProvider || "").trim().toLowerCase() === source
        )).map((item) => {
          const archived = item?.archived === true;
          const eligible = !archived && sessionTransferRowEligible(item);
          return {
            ...item,
            selectable: eligible,
            // One source of truth for the row notice: the dialog renders this
            // text for every blocked row, not only for archived ones.
            transferBlockedReason: eligible
              ? ""
              : (archived
                ? "会话已归档，请先解除归档后再复制或迁移。"
                : sessionTransferBlockedHint(item)),
          };
        });
      }

      function sessionTransferView(data = sessionCleanupFromPayload()) {
        const allRows = sessionTransferRows(data);
        const totalPages = Math.max(1, Math.ceil(allRows.length / sessionTransferPageSize));
        const page = Math.min(
          Math.max(0, Number(sessionTransferState.page || 0)),
          totalPages - 1,
        );
        sessionTransferState.page = page;
        const rows = allRows.slice(
          page * sessionTransferPageSize,
          (page + 1) * sessionTransferPageSize,
        );
        const selectableIds = allRows
          .filter((item) => item?.selectable === true)
          .map((item) => String(item?.id || "").trim())
          .filter(Boolean);
        const selectableSet = new Set(selectableIds);
        const selected = new Set(
          Array.from(sessionTransferState.selectedIds).filter((id) => selectableSet.has(id)),
        );
        if (selected.size !== sessionTransferState.selectedIds.size) {
          sessionTransferState.selectedIds = selected;
        }
        return {
          rows,
          allRows,
          selectableIds,
          selectableSet,
          selected,
          page,
          totalPages,
        };
      }

      function sessionTransferSelectableIds(data = sessionCleanupFromPayload()) {
        return new Set(sessionTransferView(data).selectableIds);
      }

      function syncSessionTransferSelection(input) {
        const id = String(input?.dataset?.sessionTransferId || "").trim();
        if (!id) return false;
        if (input.checked) sessionTransferState.selectedIds.add(id);
        else sessionTransferState.selectedIds.delete(id);
        syncSessionTransferDialogControls();
        return true;
      }

      function syncSessionTransferSelectAll(input) {
        const selectedIds = sessionTransferSelectableIds();
        for (const id of selectedIds) {
          if (input?.checked) sessionTransferState.selectedIds.add(id);
          else sessionTransferState.selectedIds.delete(id);
        }
        syncSessionTransferDialogControls();
        return true;
      }

      function moveSessionTransferPage(direction) {
        const view = sessionTransferView();
        const delta = Number(direction || 0) < 0 ? -1 : 1;
        const nextPage = Math.min(
          Math.max(0, view.page + delta),
          view.totalPages - 1,
        );
        if (nextPage === view.page) return false;
        sessionTransferState.page = nextPage;
        renderSessionTransferDialog();
        return true;
      }

      function sessionTransferOperation() {
        const operation = sessionTransferState.operation && typeof sessionTransferState.operation === "object"
          ? sessionTransferState.operation
          : sessionTransferState.data?.operation;
        if (!operation || typeof operation !== "object") return {};
        if (String(operation?.action || "").toLowerCase() !== "sessiontransfer") return operation;
        if (!sessionTransferOperationMatchesCurrentPair(operation)) return {};
        return operation;
      }

      function sessionTransferOperationMatchesCurrentPair(operation) {
        const source = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
        const target = String(sessionTransferState.targetProvider || "").trim().toLowerCase();
        const operationSource = String(operation?.sourceProvider || "").trim().toLowerCase();
        const operationTarget = String(operation?.targetProvider || "").trim().toLowerCase();
        return !!source && !!target && !!operationSource && !!operationTarget
          && operationSource === source
          && operationTarget === target;
      }

      function sessionTransferBusy(operation = sessionTransferOperation()) {
        if (sessionTransferState.providerForkTask?.active === true) return true;
        const state = String(operation?.state || "").toLowerCase();
        const sharedScanRequestId = String(activeSessionCleanupScanRequestId() || "").trim();
        const cancelledRequestId = String(sessionTransferState.cancelledRequestId || "").trim();
        return !!sessionTransferState.scanRequestId
          || !!sessionTransferState.requestId
          || (!!sharedScanRequestId && sharedScanRequestId !== cancelledRequestId)
          || new Set(["scanning", "accepted", "running"]).has(state);
      }

      function sessionTransferProgressModel(
        data = sessionCleanupFromPayload(),
        operation = sessionTransferOperation(),
      ) {
        const dataValue = data && typeof data === "object" ? data : {};
        const providerForkTask = sessionTransferState.providerForkTask;
        if (providerForkTask?.active === true) {
          return {
            active: true, scanning: false, scanOnly: false, transferring: true,
            mode: "copy", startedAt: Number(providerForkTask.startedAt || Date.now()),
            progress: 0, completed: 0, total: 1, targetReady: 0, migrated: 0,
            retained: 1, sourceCleanupCompleted: 0, sourceCleanupTotal: 0,
            elapsed: formatSessionCleanupElapsed(Number(providerForkTask.startedAt || Date.now())),
            phaseLabel: "复制当前会话并切换到新副本", phaseCount: 1, phaseIndex: 1,
            progressMetaPrefix: "正在处理 · 已用时 ", title: "正在复制会话",
            subtitle: "当前会话复制任务仍在进行，请稍候",
            stage: "两个界面共享同一复制任务",
          };
        }
        const operationValue = operation && typeof operation === "object" ? operation : {};
        const action = String(operationValue?.action || "").toLowerCase();
        const state = String(operationValue?.state || "").toLowerCase();
        const activeStates = new Set(["scanning", "accepted", "running"]);
        const cancelledRequestId = String(sessionTransferState.cancelledRequestId || "").trim();
        const sharedScanRequestId = String(activeSessionCleanupScanRequestId(dataValue) || "").trim();
        const transferOperationActive = !!sessionTransferState.requestId
          || (action === "sessiontransfer" && activeStates.has(state));
        const scanning = !!sessionTransferState.scanRequestId
          || (!!sharedScanRequestId && sharedScanRequestId !== cancelledRequestId)
          || (new Set(["scan", "sessioncleanupscan"]).has(action) && activeStates.has(state));
        const scanOnly = scanning && !transferOperationActive;
        const transferring = transferOperationActive;
        const active = scanning || transferring;
        const mode = String(
          operationValue?.mode || sessionTransferState.mode || "copy",
        ).toLowerCase() === "migrate" ? "migrate" : "copy";
        const operationStartedAt = Math.max(0, Number(operationValue?.startedAt || 0));
        let startedAt = scanning
          ? Number(sessionCleanupState.scanStartedAt || 0)
          : Math.max(
            Number(sessionTransferState.startedAt || 0),
            operationStartedAt,
          );
        if (active && !startedAt) {
          startedAt = Date.now();
          if (scanning) sessionCleanupState.scanStartedAt = startedAt;
          else sessionTransferState.startedAt = startedAt;
        }
        const rawProgress = Math.max(0, Math.min(100, Number(operationValue?.progress || 0)));
        const progress = active ? Math.min(99, rawProgress) : rawProgress;
        const selectedIds = Array.isArray(operationValue?.selectedIds)
          ? operationValue.selectedIds
          : [];
        const total = Math.max(
          0,
          Number(operationValue?.sessionCount || selectedIds.length || sessionTransferState.selectedIds.size || 0),
        );
        const completed = Math.max(0, Number(operationValue?.completedCount || 0));
        const targetReady = Math.max(
          0,
          Number(operationValue?.targetReadyCount ?? operationValue?.copiedCount ?? 0),
        );
        const migrated = Math.max(0, Number(operationValue?.migratedCount || 0));
        const retained = Math.max(0, Number(operationValue?.sourceRetainedCount || 0));
        const sourceCleanupCompleted = Math.max(
          0,
          Number(operationValue?.sourceCleanupCompletedCount || migrated),
        );
        const sourceCleanupTotal = Math.max(
          0,
          Number(operationValue?.sourceCleanupTotalCount || total),
        );
        const elapsed = formatSessionCleanupElapsed(startedAt);
        const fallbackPhaseCount = mode === "migrate" ? 2 : 1;
        const phaseLabel = scanOnly
          ? sessionCleanupPhaseLabel(operationValue)
          : String(
            operationValue?.phaseLabel
              || (mode === "migrate" ? "复制目标并安全清理源会话" : "复制目标会话"),
          );
        const phaseCount = scanOnly
          ? Math.max(1, Number(operationValue?.phaseCount || 3))
          : Math.max(1, Number(operationValue?.phaseCount || fallbackPhaseCount));
        const phaseIndex = scanOnly
          ? Math.max(1, Number(operationValue?.phaseIndex || 1))
          : Math.min(
            phaseCount,
            Math.max(
              1,
              Number(
                operationValue?.phaseIndex
                  || (mode === "migrate" && completed >= total && total > 0 ? 2 : 1),
              ),
            ),
          );
        const progressMetaPrefix = scanOnly
          ? `第 ${phaseIndex}/${phaseCount} 步 · 约 ${Math.max(progress, 1)}% · 已用时 `
          : `${completed}/${total || "--"} 个会话 · 约 ${Math.max(progress, 1)}% · 已用时 `;
        const title = scanOnly
          ? "正在扫描会话"
          : (mode === "migrate" ? "正在迁移会话" : "正在复制会话");
        const subtitle = scanOnly
          ? "按主会话归并本地记录与关联子任务"
          : `${completed}/${total || "--"} 个会话 · 目标可见可续聊 ${targetReady} 个`;
        const stage = scanOnly
          ? "列表与提交将在完成后解锁"
          : `目标就绪 ${targetReady} · 源已删除 ${migrated} · 源保留 ${retained}`
            + (mode === "migrate" && sourceCleanupTotal > 0
              ? ` · 源清理 ${sourceCleanupCompleted}/${sourceCleanupTotal}`
              : "");
        return {
          active,
          scanning,
          scanOnly,
          transferring,
          mode,
          progress,
          progressMetaPrefix,
          phaseLabel,
          phaseIndex,
          phaseCount,
          title,
          subtitle,
          stage,
          elapsed,
          cancelAction: scanOnly ? "session-cleanup-cancel" : "session-transfer-cancel",
          cancelLabel: scanOnly ? "取消扫描" : (mode === "migrate" ? "取消迁移" : "取消复制"),
        };
      }

      function sessionTransferProgressHtml(model) {
        const view = model && typeof model === "object" ? model : {};
        const scanOnly = view.scanOnly === true;
        const icon = scanOnly ? "scan" : "copy";
        const progress = Math.max(0, Math.min(99, Number(view.progress || 0)));
        return `<div class="codex-usage-hud-session-transfer-progress-state" data-session-transfer-progress-state="true" aria-live="polite"><div class="codex-usage-hud-cleanup-scan-strip"><div class="codex-usage-hud-cleanup-scan-strip-top"><div class="codex-usage-hud-cleanup-scan-strip-title"><span class="codex-usage-hud-cleanup-mini-spinner"></span>${escapeHtml(scanOnly ? "扫描本地会话" : "处理 Provider 会话")}</div><div class="codex-usage-hud-cleanup-scan-strip-meta">${escapeHtml(view.progressMetaPrefix || "处理中 · 已用时 ")}<span data-session-transfer-elapsed="true">${escapeHtml(view.elapsed || "0:00")}</span></div></div><div class="codex-usage-hud-cleanup-scan-track"><div class="codex-usage-hud-cleanup-scan-fill" data-indeterminate="${progress <= 0}" style="width:${Math.max(progress, 8)}%"></div></div><div class="codex-usage-hud-cleanup-scan-stage"><span>当前：<strong>${escapeHtml(view.phaseLabel || "处理中")}</strong></span><span>${escapeHtml(view.stage || "完成后恢复列表")}</span></div></div><div class="codex-usage-hud-cleanup-empty-state" style="min-height:180px"><div class="codex-usage-hud-cleanup-scan-mark" data-live="true">${cleanupIconSvg(icon, "codex-usage-hud-cleanup-icon-lg")}</div><h2 class="codex-usage-hud-cleanup-empty-title">${escapeHtml(view.title || "正在处理会话")}</h2><p class="codex-usage-hud-cleanup-empty-meta">${escapeHtml(view.subtitle || "请稍候")}</p><button type="button" class="codex-usage-hud-settings-action" data-action="${escapeHtml(view.cancelAction || "session-transfer-cancel")}">${escapeHtml(view.cancelLabel || "取消")}</button></div></div>`;
      }

      function stopSessionTransferElapsedTicker() {
        if (sessionTransferElapsedTimer) {
          ctx.lifecycle.clearInterval(sessionTransferElapsedTimer);
          sessionTransferElapsedTimer = 0;
        }
      }

      function syncSessionTransferElapsed() {
        const layer = sessionTransferDialogLayer();
        const model = sessionTransferProgressModel();
        if (!layer || !sessionTransferState.open || !model.active) {
          stopSessionTransferElapsedTicker();
          return false;
        }
        layer.querySelectorAll('[data-session-transfer-elapsed="true"]').forEach((node) => {
          node.textContent = model.elapsed;
        });
        return true;
      }

      function ensureSessionTransferElapsedTicker() {
        if (!syncSessionTransferElapsed()) return false;
        if (!sessionTransferElapsedTimer) {
          sessionTransferElapsedTimer = ctx.lifecycle.interval(
            "session_transfer_elapsed",
            syncSessionTransferElapsed,
            1000,
          );
        }
        return true;
      }

      function sessionTransferModeValue(input) {
        return String(input?.value || input?.dataset?.sessionTransferMode || "copy").toLowerCase() === "migrate"
          ? "migrate"
          : "copy";
      }

      function syncSessionTransferModeFromDialog() {
        const checked = sessionTransferDialogLayer()?.querySelector?.('[data-session-transfer-mode]:checked');
        if (checked) sessionTransferState.mode = sessionTransferModeValue(checked);
        return sessionTransferState.mode;
      }

      function syncSessionTransferSubmitButton(mode = sessionTransferState.mode) {
        const submit = sessionTransferDialogLayer()?.querySelector?.('[data-session-transfer-submit-button="true"]');
        if (!submit) return false;
        submit.textContent = String(mode || "copy").toLowerCase() === "migrate" ? "开始迁移" : "开始复制";
        return true;
      }

      function bindSessionTransferModeControls(layer) {
        if (!layer) return false;
        layer.querySelectorAll?.('[data-session-transfer-mode]').forEach((input) => {
          const apply = () => {
            const next = sessionTransferModeValue(input);
            const changed = next !== sessionTransferState.mode;
            sessionTransferState.mode = next;
            syncSessionTransferSubmitButton(next);
            // Row eligibility depends on the mode (a copy may take the current
            // session, a migration may not), so the list has to be rebuilt --
            // otherwise switching to "迁移" leaves a row checked and enabled
            // that the submit path would then have to reject.
            if (changed) renderSessionTransferDialog();
          };
          input.addEventListener("input", apply);
          input.addEventListener("change", apply);
          input.addEventListener("click", apply);
        });
        return true;
      }

      function sessionTransferErrorHint(error) {
        const text = String(error || "");
        if (
          /thread[- ]store internal error/i.test(text)
          || /thread history projection/i.test(text)
          || /expected ordinal/i.test(text)
          || /failed to prepare paginated fork/i.test(text)
        ) {
          return "该会话的本地历史记录不一致（Codex 已知问题，暂未修复）：会话仍可在原 Provider 打开继续使用，但目前无法被复制或迁移。可先升级 Codex CLI 后重试。";
        }
        return "";
      }

      function sessionTransferErrorHtml(title, error) {
        const errorText = String(error || "未知错误");
        const hint = sessionTransferErrorHint(errorText);
        return `<div class="codex-usage-hud-session-transfer-error">${escapeHtml(title)}：${escapeHtml(errorText)}${hint ? `<small data-kind="hint">${escapeHtml(hint)}</small>` : ""}</div>`;
      }

      function sessionTransferResultHtml(operation) {
        const action = String(operation?.action || "");
        const state = String(operation?.state || "").toLowerCase();
        if (action !== "sessionTransfer" || !new Set(["completed", "partial", "failed"]).has(state)) {
          return "";
        }
        const mode = String(operation?.mode || "copy").toLowerCase() === "migrate" ? "迁移" : "复制";
        const copied = Math.max(0, Number(operation?.copiedCount || 0));
        const targetReady = Math.max(0, Number(operation?.targetReadyCount ?? copied));
        const migrated = Math.max(0, Number(operation?.migratedCount || 0));
        const targetFailed = Math.max(0, Number(operation?.targetFailedCount ?? operation?.failedCount ?? 0));
        const retained = mode === "迁移"
          ? Math.max(0, Number(operation?.sourceRetainedCount || 0))
          : 0;
        const cleanupPending = mode === "迁移"
          ? Math.max(0, Number(operation?.sourceCleanupPendingCount || 0))
          : 0;
        const headline = state === "completed"
          ? `${mode}完成：${targetReady} 个会话已可在目标 Provider 继续工作${cleanupPending ? `，${cleanupPending} 个源会话待清理` : ""}`
          : `${mode}${state === "partial" ? "部分完成" : "失败"}`;
        const details = mode === "迁移" && state !== "completed"
          ? `目标可见可续聊 ${targetReady} · 源已删除 ${migrated} · 源保留 ${retained} · 目标未就绪 ${targetFailed}`
          : mode === "迁移"
            ? `目标可见可续聊 ${targetReady} · 源已删除 ${migrated} · 源保留 ${retained}`
          : `目标可见可续聊 ${targetReady} · 目标未就绪 ${targetFailed}`;
        const operationError = String(operation?.error || "").trim();
        const targetProvider = String(operation?.targetProvider || "").trim().toLowerCase();
        const targetNotice = targetReady
          ? '<span class="codex-usage-hud-session-transfer-target-notice">已按目标 Provider 的会话列表确认落盘。启动 Codex CLI 时勾选“来自迁移”可选择对应工作目录。</span>'
          : "";
        const errors = [
          operationError
            ? sessionTransferErrorHtml("会话迁移", operationError)
            : "",
          ...(Array.isArray(operation?.results) && state !== "completed" ? operation.results : [])
          .filter((item) => String(item?.error || "").trim())
          .slice(0, 4)
          .map((item) => sessionTransferErrorHtml(item?.title || "会话", item?.error)),
        ].join("");
        return `<div class="codex-usage-hud-session-transfer-result" data-kind="${state === "completed" ? "success" : "error"}"><strong>${escapeHtml(headline)}</strong><span>${escapeHtml(details)}</span>${targetNotice}${errors}</div>`;
      }

      function syncSessionTransferDialogControls(data = sessionCleanupFromPayload(), viewOverride = null) {
        const layer = sessionTransferDialogLayer();
        if (!layer || !sessionTransferState.open) return false;
        syncSessionTransferModeFromDialog();
        const dataValue = data && typeof data === "object" ? data : {};
        const view = viewOverride || sessionTransferView(dataValue);
        const source = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
        const settings = hudSettingsFromPayload();
        const targets = normaliseSessionTransferTargetProvider(settings, source);
        const operation = sessionTransferOperation();
        const busy = sessionTransferBusy(operation);
        const progressModel = sessionTransferProgressModel(dataValue, operation);
        const selected = view.selected;
        const selectableIds = view.selectableIds;
        const allSelected = selectableIds.length > 0 && selectableIds.every((id) => selected.has(id));
        const submitDisabled = busy
          || !String(dataValue?.revision || "").trim()
          || !selected.size
          || !source
          || !sessionTransferState.targetProvider;
        layer.querySelectorAll('[data-session-transfer-id]').forEach((checkbox) => {
          const id = String(checkbox.dataset.sessionTransferId || "");
          checkbox.checked = selected.has(id);
        });
        const selectAll = layer.querySelector('[data-session-transfer-select-all="true"]');
        if (selectAll) {
          selectAll.checked = allSelected;
          selectAll.indeterminate = selected.size > 0 && !allSelected;
          selectAll.disabled = busy || !selectableIds.length;
        }
        const count = layer.querySelector('[data-session-transfer-selection-count="true"]');
        if (count) count.textContent = `${selected.size} / ${selectableIds.length} 个可选会话`;
        layer.querySelectorAll('[data-session-transfer-mode]').forEach((radio) => {
          radio.checked = String(radio.value || radio.dataset.sessionTransferMode || "copy").toLowerCase() === sessionTransferState.mode;
          radio.disabled = busy;
        });
        const target = layer.querySelector('[data-session-transfer-target="true"]');
        if (target) {
          if (sessionTransferState.targetProvider) target.value = sessionTransferState.targetProvider;
          target.disabled = busy || !targets.length;
        }
        const search = layer.querySelector('[data-session-transfer-search="true"]');
        if (search) search.disabled = busy;
        const submit = layer.querySelector('[data-session-transfer-submit-button="true"]');
        if (submit) {
          submit.disabled = submitDisabled;
          syncSessionTransferSubmitButton(sessionTransferState.mode);
        }
        const scanButton = layer.querySelector('[data-action="session-transfer-scan"]');
        if (scanButton) {
          scanButton.disabled = busy;
          scanButton.textContent = progressModel.scanning ? "正在扫描..." : "重新扫描";
        }
        const list = layer.querySelector('[data-session-transfer-list="true"]');
        if (list) {
          const nextState = progressModel.active ? "progress" : "list";
          if (list.dataset.state !== nextState) {
            renderSessionTransferDialog(dataValue);
            return true;
          }
          if (progressModel.active) {
            list.innerHTML = sessionTransferProgressHtml(progressModel);
          }
        }
        const resultLayer = layer.querySelector('[data-session-transfer-result="true"]');
        if (resultLayer) {
          const result = sessionTransferResultHtml(operation);
          resultLayer.innerHTML = result;
          resultLayer.hidden = !result;
        }
        const card = layer.querySelector('.codex-usage-hud-session-transfer-card');
        if (card) card.setAttribute("aria-busy", String(busy));
        if (progressModel.active) ensureSessionTransferElapsedTicker();
        else stopSessionTransferElapsedTicker();
        return true;
      }

      function sessionTransferDialogHtml(dataOverride = null) {
        const data = dataOverride && typeof dataOverride === "object"
          ? dataOverride
          : (sessionCleanupFromPayload() || sessionTransferState.data || {});
        const source = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
        const settings = hudSettingsFromPayload();
        const targets = normaliseSessionTransferTargetProvider(settings, source);
        const operation = sessionTransferOperation();
        const view = sessionTransferView(data);
        const rows = view.rows;
        const selectableIds = view.selectableIds;
        const selected = view.selected;
        const allSelected = selectableIds.length > 0 && selectableIds.every((id) => selected.has(id));
        const busy = sessionTransferBusy(operation);
        const progressModel = sessionTransferProgressModel(data, operation);
        const revision = String(data?.revision || "").trim();
        const rowHtml = rows.length
          ? rows.map((item) => {
            const id = String(item?.id || "");
            const selectable = item?.selectable === true;
            const checked = selected.has(id);
            const updated = String(item?.updatedAt || "").replace("T", " ").replace(/([+-]\d\d:\d\d|Z)$/, "");
            const blockedReason = String(item?.transferBlockedReason || "").trim();
            // A disabled checkbox with no explanation was the single most
            // confusing part of this dialog: every blocked row now says why.
            const blockedNotice = selectable || !blockedReason
              ? ""
              : `<small data-kind="warning">${escapeHtml(blockedReason)}</small>`;
            return `<label class="codex-usage-hud-session-transfer-row" data-session-transfer-row="true"><input type="checkbox" data-session-transfer-id="${escapeHtml(id)}" ${checked ? "checked" : ""} ${selectable ? "" : "disabled"}><span class="codex-usage-hud-session-transfer-main"><strong>${escapeHtml(item?.title || "未命名会话")}</strong><small>${escapeHtml(item?.workdirName || "未记录工作目录")} · ${escapeHtml(providerDisplayName(settings, item?.modelProvider || "unknown"))}</small>${blockedNotice}</span><span class="codex-usage-hud-session-transfer-time">${escapeHtml(updated || "--")}</span></label>`;
          }).join("")
          : '<div class="codex-usage-hud-session-transfer-empty">没有找到可选的源 Provider 会话。请先扫描，或调整搜索条件。</div>';
        const targetOptions = targets.length
          ? targets.map((provider) => `<option value="${escapeHtml(provider)}" ${provider === sessionTransferState.targetProvider ? "selected" : ""}>${escapeHtml(providerDisplayName(settings, provider))}</option>`).join("")
          : '<option value="">没有可用目标 Provider</option>';
        const totalRows = view.allRows.length;
        const pageStart = totalRows ? view.page * sessionTransferPageSize + 1 : 0;
        const pageEnd = Math.min(totalRows, (view.page + 1) * sessionTransferPageSize);
        const pagination = !progressModel.active && view.totalPages > 1
          ? `<div class="codex-usage-hud-session-transfer-pagination"><button type="button" class="codex-usage-hud-settings-icon-action" data-action="session-transfer-page" data-direction="prev" aria-label="上一页" title="上一页" ${busy || view.page <= 0 ? "disabled" : ""}>‹</button><span>第 ${view.page + 1}/${view.totalPages} 页 · ${pageStart}-${pageEnd}/${totalRows}</span><button type="button" class="codex-usage-hud-settings-icon-action" data-action="session-transfer-page" data-direction="next" aria-label="下一页" title="下一页" ${busy || view.page >= view.totalPages - 1 ? "disabled" : ""}>›</button></div>`
          : "";
        const result = sessionTransferResultHtml(operation);
        const transferList = progressModel.active
          ? `<div class="codex-usage-hud-session-transfer-list" data-session-transfer-list="true" data-state="progress">${sessionTransferProgressHtml(progressModel)}</div>`
          : `<div class="codex-usage-hud-session-transfer-list" data-session-transfer-list="true" data-state="list">${rowHtml}</div>`;
        return `<div class="codex-usage-hud-settings-confirm-card codex-usage-hud-session-transfer-card" role="dialog" aria-modal="true" aria-label="复制或迁移 Provider 会话">
          <div class="codex-usage-hud-session-transfer-head"><div><div class="codex-usage-hud-settings-confirm-kicker">Provider 会话</div><div class="codex-usage-hud-settings-confirm-title">复制或迁移会话</div></div><button type="button" class="codex-usage-hud-settings-icon-action" data-action="session-transfer-close" aria-label="关闭" title="关闭">×</button></div>
          <div class="codex-usage-hud-session-transfer-body">
            <div class="codex-usage-hud-session-transfer-context"><span>源 Provider</span><strong>${escapeHtml(source ? providerDisplayName(settings, source) : "未选择")}</strong><span>目标 Provider</span><select data-session-transfer-target="true" ${busy || !targets.length ? "disabled" : ""}>${targetOptions}</select></div>
            <div class="codex-usage-hud-session-transfer-mode"><label><input type="radio" name="codex-session-transfer-mode" data-session-transfer-mode="copy" value="copy" ${sessionTransferState.mode === "copy" ? "checked" : ""} ${busy ? "disabled" : ""}><span>复制</span><small>保留源会话</small></label><label><input type="radio" name="codex-session-transfer-mode" data-session-transfer-mode="migrate" value="migrate" ${sessionTransferState.mode === "migrate" ? "checked" : ""} ${busy ? "disabled" : ""}><span>迁移</span><small>复制成功后删除源会话</small></label></div>
            <div class="codex-usage-hud-session-transfer-search"><span aria-hidden="true">⌕</span><input type="search" data-session-transfer-search="true" value="${escapeHtml(sessionTransferState.search)}" placeholder="搜索标题、会话 ID 或工作目录" aria-label="搜索会话" ${busy ? "disabled" : ""}></div>
             <div class="codex-usage-hud-session-transfer-toolbar"><label><input type="checkbox" data-session-transfer-select-all="true" ${allSelected ? "checked" : ""} ${busy || !selectableIds.length ? "disabled" : ""}>全选当前筛选</label><span data-session-transfer-selection-count="true">${selected.size} / ${selectableIds.length} 个可选会话</span></div>
             ${transferList}
             ${pagination}
             <div data-session-transfer-result="true" ${result ? "" : "hidden"}>${result}</div>
           </div>
           <div class="codex-usage-hud-settings-confirm-actions"><button type="button" class="codex-usage-hud-settings-action" data-action="session-transfer-scan" ${busy ? "disabled" : ""}>${progressModel.scanning ? "正在扫描..." : "重新扫描"}</button><button type="button" class="codex-usage-hud-settings-action" data-action="session-transfer-submit" data-session-transfer-submit-button="true" data-primary="true" ${busy || !revision || !selected.size || !source || !sessionTransferState.targetProvider ? "disabled" : ""}>${sessionTransferState.mode === "migrate" ? "开始迁移" : "开始复制"}</button><button type="button" class="codex-usage-hud-settings-action" data-action="session-transfer-close" data-variant="ghost">关闭</button></div>
         </div>`;
      }

      function sessionTransferDialogLayer() {
        return document.querySelector(`#${settingsModalId} [data-session-transfer-dialog="true"]`);
      }

      function renderSessionTransferDialog(dataOverride = null) {
        const layer = sessionTransferDialogLayer();
        if (!layer || !sessionTransferState.open) return;
        // Preserve the user's last mode when a list/scan update replaces the
        // dialog DOM. The native radio state is authoritative between renders.
        syncSessionTransferModeFromDialog();
        layer.innerHTML = sessionTransferDialogHtml(dataOverride);
        bindSessionTransferModeControls(layer);
        syncSessionTransferDialogControls(dataOverride || sessionCleanupFromPayload());
      }

      function closeSessionTransferDialog() {
        const providerForkTask = sessionTransferState.providerForkTask;
        stopSessionTransferElapsedTicker();
        sessionTransferDialogLayer()?.remove();
        delete window[sessionTransferStateName];
        sessionTransferState.open = false;
        sessionTransferState.sourceProvider = "";
        sessionTransferState.targetProvider = "";
        sessionTransferState.mode = "copy";
        sessionTransferState.search = "";
        sessionTransferState.page = 0;
        sessionTransferState.selectedIds.clear();
        sessionTransferState.scanRequestId = "";
        sessionTransferState.requestId = "";
        sessionTransferState.startedAt = 0;
        sessionTransferState.cancelledRequestId = "";
        sessionTransferState.resumeRequestId = "";
        sessionTransferState.resumeSessionId = "";
        sessionTransferState.resumeState = "";
        sessionTransferState.resumeMessage = "";
        sessionTransferState.data = null;
        sessionTransferState.operation = null;
        sessionTransferState.providerForkTask = providerForkTask && providerForkTask.active === true
          ? providerForkTask
          : null;
      }

      function requestSessionTransferScan() {
        if (!sessionTransferState.open || sessionTransferState.requestId) return false;
        sessionTransferState.cancelledRequestId = "";
        return requestSessionCleanupScan({ preserveTransfer: true });
      }

      function openSessionTransferDialog(provider = "", preferredTarget = "") {
        const dialog = settingsDialogRoot();
        if (!dialog) return false;
        const settings = hudSettingsFromPayload();
        ensureSettingsProviderDraft(settings);
        const source = String(provider || settingsProviderDraft?.activeProvider || "").trim().toLowerCase();
        const targets = sessionTransferProviderTargets(settings, source);
        if (!source) {
          setSettingsStatus("未找到源 Provider，无法打开会话迁移。", "error");
          return false;
        }
        if (!targets.length) {
          setSettingsStatus("当前没有已配置的目标 Provider。请先添加或配置另一个 Provider。", "error");
          return false;
        }
        closeCodexCliDialog();
        closeSettingsConfirm();
        closeSessionTransferDialog();
        sessionTransferState.open = true;
        window[sessionTransferStateName] = sessionTransferState;
        sessionTransferState.sourceProvider = source;
        const preferred = String(preferredTarget || "").trim().toLowerCase();
        sessionTransferState.targetProvider = targets.some(
          (item) => String(item || "").trim().toLowerCase() === preferred,
        ) ? preferred : targets[0];
        sessionTransferState.mode = "copy";
        sessionTransferState.search = "";
        sessionTransferState.page = 0;
        const data = sessionTransferDataFromPayload();
        sessionTransferState.data = data && typeof data === "object" ? data : null;
        const operation = sessionTransferState.data?.operation;
        sessionTransferState.operation = operation && typeof operation === "object"
          && String(operation?.action || "").toLowerCase() === "sessiontransfer"
          && String(operation?.sourceProvider || "").trim().toLowerCase() === source
          && String(operation?.targetProvider || "").trim().toLowerCase() === String(targets[0] || "").trim().toLowerCase()
          ? operation
          : null;
        if (sessionTransferState.operation && sessionTransferProgressModel(sessionTransferState.data, sessionTransferState.operation).active) {
          const persistedStartedAt = Math.max(
            Number(sessionTransferState.startedAt || 0),
            Number(sessionTransferState.operation?.startedAt || 0),
          );
          sessionTransferState.startedAt = persistedStartedAt || Date.now();
        }
        const sharedScanRequestId = activeSessionCleanupScanRequestId(sessionTransferState.data);
        if (sharedScanRequestId) sessionTransferState.scanRequestId = sharedScanRequestId;
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.sessionTransferDialog = "true";
        dialog.appendChild(layer);
        renderSessionTransferDialog();
        if (
          sessionTransferSnapshotStale(sessionTransferState.data)
          && !sharedScanRequestId
        ) requestSessionTransferScan();
        if (sessionTransferState.providerForkTask?.active === true) renderSessionTransferDialog();
        return true;
      }

      function requestSessionTransferCancel() {
        if (!sessionTransferState.open || !sessionTransferBusy()) return false;
        const operation = sessionTransferOperation();
        const transferOperationActive = !!sessionTransferState.requestId
          || String(operation?.action || "").toLowerCase() === "sessiontransfer";
        if (
          (sessionTransferState.scanRequestId || activeSessionCleanupScanRequestId())
          && !transferOperationActive
        ) {
          return requestSessionCleanupCancel();
        }
        const targetRequestId = String(
          sessionTransferState.requestId || sessionTransferState.operation?.requestId || "",
        ).trim();
        const requestId = typedSettingsRequestId("session-transfer-cancel");
        const submitted = submitSettingsCommand(
          {
            action: "sessionCleanupCancel",
            requestId,
            targetRequestId,
          },
          "正在取消会话复制/迁移...",
          { preserveOverlay: true },
        );
        if (!submitted) return false;
        sessionTransferState.cancelledRequestId = targetRequestId;
        sessionTransferState.requestId = "";
        sessionTransferState.startedAt = 0;
        sessionTransferState.operation = {
          ...(sessionTransferState.operation && typeof sessionTransferState.operation === "object"
            ? sessionTransferState.operation
            : {}),
          action: "cancel",
          state: "cancelled",
          requestId: targetRequestId || requestId,
          progress: 100,
        };
        renderSessionTransferDialog();
        return true;
      }

      function submitSessionTransfer() {
        if (!sessionTransferState.open || sessionTransferBusy()) return false;
        const data = sessionCleanupFromPayload() || sessionTransferState.data || {};
        const view = sessionTransferView(data);
        const itemIds = Array.from(sessionTransferState.selectedIds).filter((id) => view.selectableSet.has(id));
        const sourceProvider = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
        const targetProvider = String(sessionTransferState.targetProvider || "").trim().toLowerCase();
        const inventoryRevision = String(data?.revision || "").trim();
        if (!itemIds.length || !sourceProvider || !targetProvider || !inventoryRevision) {
          setSettingsStatus("请选择至少一个会话，并确认已完成扫描和目标 Provider 选择。", "error");
          renderSessionTransferDialog();
          return false;
        }
        const requestId = typedSettingsRequestId("session-transfer");
        sessionTransferState.requestId = requestId;
        sessionTransferState.startedAt = Date.now();
        sessionTransferState.cancelledRequestId = "";
        sessionTransferState.operation = {
          action: "sessionTransfer",
          state: "accepted",
          requestId,
          sourceProvider,
          targetProvider,
          mode: sessionTransferState.mode,
          selectedIds: itemIds,
          progress: 0,
          startedAt: sessionTransferState.startedAt,
        };
        renderSessionTransferDialog();
        const submitted = submitSettingsCommand(
          {
            action: "sessionTransfer",
            requestId,
            itemIds,
            inventoryRevision,
            sourceProvider,
            targetProvider,
            mode: sessionTransferState.mode,
          },
          sessionTransferState.mode === "migrate" ? "正在复制并安全删除源会话..." : "正在复制会话...",
          { preserveOverlay: true },
        );
        if (!submitted) {
          sessionTransferState.requestId = "";
          sessionTransferState.startedAt = 0;
          sessionTransferState.operation = null;
          renderSessionTransferDialog();
        }
        return submitted;
      }

      function applySessionTransferPayload(payload) {
        const incoming = payload?.sessionCleanup;
        if (!incoming || typeof incoming !== "object") return;
        const previous = sessionTransferState.data && typeof sessionTransferState.data === "object"
          ? sessionTransferState.data
          : {};
        const previousRevision = String(previous?.revision || "").trim();
        const previousOperationSignature = JSON.stringify(sessionTransferOperation() || {});
        const data = Array.isArray(incoming.sessions) || !Array.isArray(previous.sessions)
          ? incoming
          : { ...previous, ...incoming, sessions: previous.sessions };
        const revisionChanged = String(data?.revision || "").trim() !== previousRevision;
        sessionTransferState.data = data;
        const operation = data?.operation && typeof data.operation === "object" ? data.operation : {};
        const action = String(operation?.action || "").toLowerCase();
        const state = String(operation?.state || "").toLowerCase();
        const responseRequestId = String(operation?.requestId || "");
        const terminal = new Set(["completed", "partial", "failed", "cancelled"]).has(state);
        const cancelledRequestId = String(sessionTransferState.cancelledRequestId || "");
        const cancellationMatches = !!cancelledRequestId && responseRequestId === cancelledRequestId;
        if (new Set(["scan", "sessioncleanupscan"]).has(action)) {
          const requestMatches = (
            (sessionTransferState.scanRequestId && responseRequestId === sessionTransferState.scanRequestId)
            || (!sessionTransferState.scanRequestId && !sessionTransferState.requestId)
          );
          if ((requestMatches || cancellationMatches) && (!cancellationMatches || terminal)) {
            sessionTransferState.operation = operation;
            if (terminal) {
              sessionTransferState.scanRequestId = "";
              sessionTransferState.startedAt = 0;
              if (cancellationMatches) sessionTransferState.cancelledRequestId = "";
            }
          }
        } else if (action === "sessiontransfer") {
          if (sessionTransferState.open) {
            const source = String(sessionTransferState.sourceProvider || "").trim().toLowerCase();
            normaliseSessionTransferTargetProvider(hudSettingsFromPayload(), source);
          }
          const pairMatches = !sessionTransferState.open
            || sessionTransferOperationMatchesCurrentPair(operation);
          const requestMatches = !sessionTransferState.requestId
            || responseRequestId === sessionTransferState.requestId;
          if (pairMatches && requestMatches && (!cancellationMatches || terminal)) {
            sessionTransferState.operation = operation;
            const operationStartedAt = Math.max(0, Number(operation?.startedAt || 0));
            if (!terminal && operationStartedAt > 0) {
              sessionTransferState.startedAt = Math.max(
                Number(sessionTransferState.startedAt || 0),
                operationStartedAt,
              );
            }
            if (terminal) {
              codexCliPersistTransferWorkdirs(operation);
              sessionTransferState.requestId = "";
              sessionTransferState.startedAt = 0;
              if (cancellationMatches) sessionTransferState.cancelledRequestId = "";
              sessionTransferState.selectedIds.clear();
            }
          }
        } else if (action === "cancel") {
          sessionTransferState.operation = operation;
          sessionTransferState.scanRequestId = "";
          sessionTransferState.requestId = "";
          sessionTransferState.startedAt = 0;
        }
        if (!sessionTransferState.open) return;
        const layer = sessionTransferDialogLayer();
        const operationChanged = JSON.stringify(sessionTransferOperation() || {}) !== previousOperationSignature;
        // Keep native controls mounted while repeated status payloads arrive.
        // Replacing the dialog DOM closes an open Provider <select>; the
        // control sync below can update progress/result state in place and
        // already rebuilds when the list enters or leaves progress mode. A
        // newly terminal operation still gets one rebuild because it can
        // change row eligibility without changing the inventory revision.
        if (layer && !revisionChanged && !(terminal && operationChanged)) {
          syncSessionTransferDialogControls(data);
        } else {
          renderSessionTransferDialog(data);
        }
      }

      let lastProviderSaveRefreshRequestId = "";
      function applySettingsCommandStatus(payload) {
        const status = payload?.settingsCommandStatus;
        applyGatewayCommandStatus(status);
        if (status?.action === "exit" && status.kind === "error") {
          closeSettingsConfirm();
          openSettingsManagement("exit");
          hudManagementStatus(status.message || "退出失败，HUD 继续运行。", "error");
        }
        sessionViewDomain.applySearchJump(status?.sessionCleanupSessionJump);
        if (String(status?.action || "") === "providerSetDefault") {
          const failed = String(status?.kind || "") === "error";
          const requestId = String(status?.requestId || "");
          const provider = String(status?.providerSetDefaultProvider || "").trim().toLowerCase();
          if (!failed && status?.providerSetDefault?.gateway) {
            finishDefaultProviderSwitch({ requestId, provider, ok: true });
            return;
          }
          if (!failed && requestId && provider && requestId === codexProviderSwitchMenuState.pendingRequestId) {
            if (codexProviderSwitchMenuState.refreshPendingRequestId !== requestId) {
              codexProviderSwitchMenuState.refreshPendingRequestId = requestId;
              refreshCodexProviderRuntime(provider, requestId, {
                modelConfiguration: status?.providerSetDefault?.desktopModelConfiguration,
              }).then(() => {
                finishDefaultProviderSwitch({
                  requestId,
                  provider,
                  ok: true,
                  message: status?.message,
                });
              }).catch((error) => {
                console.warn("[Codex HUD] Provider runtime refresh failed", error);
                finishDefaultProviderSwitch({
                  requestId,
                  provider,
                  ok: false,
                  message: "默认供应商已保存，但 HUD 未能确认自动刷新结果。请新建会话验证；若仍使用原供应商，再重试切换。",
                });
              });
            }
          } else {
            finishDefaultProviderSwitch({
              requestId,
              provider,
              ok: !failed && !!provider,
              message: status?.message,
            });
          }
        }
        if (status?.codexProvidersSaved && status.kind !== "error") {
          const requestId = String(status.requestId || "");
          if (requestId && requestId !== lastProviderSaveRefreshRequestId) {
            lastProviderSaveRefreshRequestId = requestId;
            refreshCodexProviderRuntime("", "", {
              modelUpdates: status.codexProvidersSaved.desktopModelUpdates || [],
              modelConfiguration: status.codexProvidersSaved.desktopModelConfiguration,
            }).then(() => {
              if (lastProviderSaveRefreshRequestId !== requestId) return;
              clearSettingsRestartPrompt();
              setSettingsStatus("供应商已保存，无需重启。同供应商的当前会话从下一条消息使用所选模型。", "");
            }).catch((error) => {
              if (lastProviderSaveRefreshRequestId !== requestId) return;
              setSettingsStatus(`配置已保存，但新会话配置刷新失败：${String(error?.message || error)}。请重新切换供应商后再新建会话。`, "error");
            });
          }
        }
        const providerCloneSwitch = status?.providerCloneSwitch;
        if (providerCloneSwitch && typeof providerCloneSwitch === "object") {
          finishProviderCloneWorkflow(status?.requestId);
          if (handleProviderCloneSwitchResult(providerCloneSwitch)) {
            setSettingsStatus(
              status?.message || "供应商已克隆并切换为默认，新 key 已生效（无需重启），原供应商保留。",
              "",
            );
          }
        } else if (String(status?.action || "") === "providerCloneSwitch") {
          finishProviderCloneWorkflow(status?.requestId);
        }
        const sessionIndex = status?.sessionIndex || payload?.sessionIndex;
        if (sessionIndex && typeof sessionIndex === "object") {
          // Capture the prior job state BEFORE the optimistic overwrite so we
          // can detect a build finishing on this exact frame (running/attached
          // -> idle). The overwrite below would otherwise hide the transition.
          const prevIndexJobState = String(sessionCleanupState.sessionIndex?.jobState || "");
          // Terminal range_done/idle snapshots must replace the optimistic
          // progress state immediately, including when the modal is open.
          sessionCleanupState.sessionIndex = { ...sessionIndex };
          sessionCleanupState.sessionIndexRefreshing = false;
          const responseRequestId = String(sessionIndex.requestId || status?.requestId || "");
          const controlRequestId = String(sessionCleanupState.sessionIndexControlRequestId || "");
          const isControlResponse = Object.prototype.hasOwnProperty.call(sessionIndex, "accepted");
          if (controlRequestId && isControlResponse && (!responseRequestId || responseRequestId === controlRequestId)) {
            sessionCleanupState.sessionIndexControlRequestId = "";
          }
          if (settingsActiveTab === "storage") {
            refreshStoragePanelIfVisible();
            const modal = document.getElementById(settingsModalId);
            if (
              String(responseRequestId).startsWith("session-index-status-")
              && modal
              && !modal.hidden
              && settingsActiveTab === "storage"
            ) {
              sessionCleanupState.sessionIndexUiAttached = new Set(["running", "attached", "paused"]).has(
                String(sessionIndex.jobState || ""),
              );
            }
          }
          // When a warm-index build (initial build OR range extension) reaches
          // its terminal idle state, immediately re-run any active session
          // search so the newly indexed sessions surface without a manual
          // re-query. Only the running/attached -> idle transition fires; the
          // follow-up idle snapshot emitted by the off-thread finalizer is
          // suppressed by this guard because prevIndexJobState is already idle.
          const newIndexJobState = String(sessionIndex.jobState || "idle");
          if (
            new Set(["running", "attached"]).has(prevIndexJobState)
            && newIndexJobState === "idle"
            && sessionIndex.enabled !== false
            && !sessionCleanupSearchTimer
            && String(sessionCleanupState.search || "").trim()
          ) {
            // The live input can contain an unfinished IME candidate. When
            // typing has already queued a query, let that request run once.
            requestSessionCleanupSearch();
          }
        }
        const workdirOptionsResponse = status?.sessionCleanupWorkdirOptions;
        if (workdirOptionsResponse && typeof workdirOptionsResponse === "object") {
          const responseRequestId = String(workdirOptionsResponse.requestId || "");
          const expectedRequestId = String(sessionCleanupState.workdirOptionsRequestId || "");
          if (!expectedRequestId || !responseRequestId || responseRequestId === expectedRequestId) {
            const responseError = String(workdirOptionsResponse.error || "");
            sessionCleanupState.workdirOptionsRetryBlocked = !!responseError;
            if (Array.isArray(workdirOptionsResponse.options)) {
              const current = Array.isArray(sessionCleanupState.workdirOptions)
                ? sessionCleanupState.workdirOptions
                : [];
              const byId = new Map(
                current
                  .filter((item) => item && typeof item === "object" && String(item?.id || ""))
                  .map((item) => [String(item.id), item]),
              );
              for (const item of workdirOptionsResponse.options) {
                const id = String(item?.id || "");
                if (!id) continue;
                // Preserve a path-bearing entry already received from the
                // latest scan when an older request completes afterward.
                byId.set(id, { ...byId.get(id), ...item });
              }
              sessionCleanupState.workdirOptions = Array.from(byId.values());
            }
            sessionCleanupState.workdirOptionsRequestId = "";
            const safeOptions = Array.isArray(sessionCleanupState.data?.workdirs)
              ? sessionCleanupState.data.workdirs
              : [];
            const detailedIds = new Set(
              sessionCleanupState.workdirOptions
                .filter((item) => item?.path)
                .map((item) => String(item?.id || "")),
            );
            const responseReady = !responseError
              && workdirOptionsResponse.detailed === true
              && Array.isArray(workdirOptionsResponse.options)
              && workdirOptionsResponse.options.length > 0;
            if (responseReady && safeOptions.some((item) => String(item?.id || "") && !detailedIds.has(String(item.id)))) {
              requestSessionCleanupWorkdirOptions();
            }
            if (settingsActiveTab === "storage") refreshStoragePanelIfVisible();
          }
        }
        if (status && typeof status === "object" && String(status.action || "")) {
          // Quick launch is intentionally independent from the Settings modal.
          // Consume its request-scoped statuses even while Settings stays hidden.
          applyCodexCliCommandStatus(status);
        }
        if (
          sessionTransferState.open
          && sessionTransferState.resumeRequestId
          && status
          && typeof status === "object"
        ) {
          const statusAction = String(status.action || "");
          const statusRequestId = String(status.requestId || "");
          if (
            statusRequestId === String(sessionTransferState.resumeRequestId)
            && new Set(["codexCliLaunchPending", "codexCliLaunch"]).has(statusAction)
          ) {
            if (statusAction === "codexCliLaunchPending") {
              sessionTransferState.resumeState = "starting";
              sessionTransferState.resumeMessage = "正在打开目标 Provider 会话...";
            } else {
              const failed = String(status.kind || "").toLowerCase() === "error"
                || !status.codexCliLaunch;
              sessionTransferState.resumeState = failed ? "error" : "completed";
              sessionTransferState.resumeMessage = String(
                status.message
                || (failed ? "目标 Provider 会话启动失败。" : "已打开目标 Provider 会话，可继续聊天。"),
              );
              sessionTransferState.resumeRequestId = "";
            }
            renderSessionTransferDialog();
          }
        }
        syncProviderDeleteUi(payload, status);
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden) return;
        const state = updateStateFromPayload(payload);
        updateAboutActionButtons(state);
        syncDesktopOverlayDependency();
        syncSettingsUpdateLoading(payload);
        applySessionTransferPayload(payload);
        let providerDeleteTerminalHandled = false;
        const cleanupOperation = payload?.sessionCleanup?.operation;
        if (cleanupOperation && typeof cleanupOperation === "object"
          && String(cleanupOperation.action || "") === "providerDelete") {
          const operationRequestId = String(cleanupOperation.requestId || "");
          const operationProvider = String(
            cleanupOperation.provider
              || cleanupOperation.providerResult?.providerId
              || "",
          ).trim().toLowerCase();
          const expectedRequestId = String(pricingWorkflowState.providerDeleteRequestId || "");
          const expectedProvider = String(pricingWorkflowState.providerDeleteProvider || "").trim().toLowerCase();
          const requestMatches = !expectedRequestId || operationRequestId === expectedRequestId;
          const providerMatches = !expectedProvider || operationProvider === expectedProvider;
          const terminal = ["completed", "partial", "failed"].includes(String(cleanupOperation.state || ""));
          if (expectedProvider && requestMatches && providerMatches && terminal) {
            const loadingLayer = modal.querySelector('[data-provider-delete-loading="true"]');
            const loadingRequestId = String(loadingLayer?.dataset.providerDeleteRequestId || "");
            const loadingProvider = String(loadingLayer?.dataset.providerDeleteProvider || "").trim().toLowerCase();
            if (
              loadingLayer
              && (!loadingRequestId || loadingRequestId === operationRequestId)
              && (!loadingProvider || loadingProvider === operationProvider)
            ) {
              closeSettingsConfirm();
            }
            if (String(cleanupOperation.state || "") === "failed") {
              setSettingsStatus(
                `供应商 ${providerDisplayName(hudSettingsFromPayload(), expectedProvider)} 删除失败：${String(cleanupOperation.error || "未知错误")}`,
                "error",
              );
              providerDeleteTerminalHandled = true;
            } else {
              const providerResult = cleanupOperation.providerResult;
              const message = String(
                providerResult?.message || `供应商 ${providerDisplayName(hudSettingsFromPayload(), expectedProvider)} 已删除。`,
              );
              setSettingsStatus(message, String(cleanupOperation.state || "") === "partial" ? "warning" : "");
              providerDeleteTerminalHandled = true;
            }
            clearProviderDeleteWorkflow();
          }
        }
        if (status && typeof status === "object" && String(status.message || "")) {
          if (String(status.action || "") === "deleteProvider" && !providerDeleteTerminalHandled) {
            const expectedRequestId = String(pricingWorkflowState.providerDeleteRequestId || "");
            const statusRequestId = String(
              status.requestId || status.providerDeleteRequestId || "",
            );
            if (!expectedRequestId || !statusRequestId || statusRequestId === expectedRequestId) {
              pricingWorkflowState.providerDeleteRequestId = String(
                status.providerDeleteRequestId || pricingWorkflowState.providerDeleteRequestId || "",
              );
              pricingWorkflowState.providerDeleteProvider = String(
                status.provider || pricingWorkflowState.providerDeleteProvider || "",
              ).trim().toLowerCase();
              const terminalError = String(status.kind || "") === "error";
              // 入队只是开始，保留关联信息直到后台清理和配置删除均完成。
              const pendingHistory = Boolean(status.providerDeletePending) && !terminalError;
              // 界面已先行移除供应商，后台清理期间只保留结果关联。
              const loadingLayer = modal.querySelector('[data-provider-delete-loading="true"]');
              const loadingRequestId = String(loadingLayer?.dataset.providerDeleteRequestId || "");
              if (
                loadingLayer
                && (!loadingRequestId || !statusRequestId || loadingRequestId === statusRequestId)
              ) {
                closeSettingsConfirm();
              }
              if (!pendingHistory) clearProviderDeleteWorkflow();
            }
          }
          if (!providerDeleteTerminalHandled) {
            if (status.restartVisible) {
              // 默认供应商保存后，若用户已在弹窗中做出重启决策，则按决策执行，
              // 不再走旧的「状态栏 + 底部立即重启按钮」流程。
              if (pendingProviderRestartAfterSave === "now") {
                pendingProviderRestartAfterSave = null;
                setSettingsStatus(status.message || "", status.kind || "");
                restartCodexFromModal();
              } else if (pendingProviderRestartAfterSave === "later") {
                pendingProviderRestartAfterSave = null;
                setSettingsStatus("默认 Codex App Provider 配置已保存，稍后重启 Codex Desktop 即可生效。", "");
              } else {
                showSettingsRestartPrompt(status.message || "配置已保存。", status.kind || "", {
                  codex: status.restartCodex === true,
                });
              }
            } else {
              // 保存未返回 restartVisible（或出错）时清除待执行的重启决策，
              // 避免残留状态影响后续操作。
              pendingProviderRestartAfterSave = null;
              setSettingsStatus(status.message || "", status.kind || "");
            }
          }
          // 重启提示是粘性的：一旦因默认供应商等配置显示，就只能由用户
          // 「立即重启」/关闭窗口「稍后重启」来关闭，不能被后续轮次的普通
          // 状态消息（如其它后台命令的 message）或空状态自动清掉。这里仅在
          // 尚未有待处理的重启提示时才按本轮状态同步可见性（幂等无操作）。
          if (!status.restartVisible && !settingsRestartPending) {
            clearSettingsRestartPrompt();
          }
          applyPricingCommandStatus(status);
          applyProviderConnectivityStatus(status);
          applyProviderChatTestStatus(status);
          const restSaveRequestId = String(status.restReminderSaveRequestId || "");
          if (
            status.restReminderSaved === true
            && !String(status.kind || "")
            && restSaveRequestId
            && restSaveRequestId !== restReminderSavedRequestId
          ) {
            const startNode = modal.querySelector('[data-rest-reminder-start-time="true"]');
            if (startNode) delete startNode.dataset.userEdited;
            restReminderSavedRequestId = restSaveRequestId;
          }
          return;
        }
        // 兜底：仅在确实有非空文案、且当前没有粘性错误在展示时才覆盖状态栏。
        // 后台的 settings_command_status 每轮渲染后会清空，若这里无条件写空串，
        // 会把当轮刚展示的错误信息在下一轮刷新时立刻刷掉（一闪而过）。
        const fallbackText = String(state?.message || state?.title || "").trim();
        if (settingsActiveTab !== "backgroundUsage" && !settingsRestartPending && fallbackText && !settingsStatusErrorSticky) {
          setSettingsStatus(state.message || state.title || "", state.error ? "error" : "");
        }
        if (settingsRestartPending) {
          setSettingsRestartVisible(true, { codex: settingsRestartCodex });
        } else {
          clearSettingsRestartPrompt();
        }
      }

      function submitSettingsCommand(command, pendingMessage, { preserveOverlay = false, quiet = false } = {}) {
        const payload = {
          id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
          createdAt: Date.now(),
          ...command,
        };
        const bridge = settingsBridgeUrl();
        const bindingAvailable = !!ctx.bindings?.available?.(settingsCommandBindingName);
        if (!bindingAvailable && !bridge) {
          setSettingsStatus("无法提交设置命令：settings bridge 未连接", "error");
          return false;
        }
        const dismissRestReminder = [
          "restReminderAck", "restReminderStart", "restReminderCredit", "restReminderPostpone",
        ].includes(String(command?.action || ""));
        if (dismissRestReminder) restReminderDomain.dismiss();
        try {
          if (bindingAvailable) {
            try {
              const sent = ctx.bindings.send(settingsCommandBindingName, payload);
              if (sent === false) throw new Error("settings command binding unavailable");
            } catch (error) {
              handleSettingsCommandSubmissionError(error, command);
              return false;
            }
          } else {
          fetch(`${bridge}/command`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
            keepalive: true,
          }).then((response) => {
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
          }).catch((error) => {
            handleSettingsCommandSubmissionError(error, command);
          });
          }
        } catch (error) {
          handleSettingsCommandSubmissionError(error, command);
          return false;
        }
        const providerDeleteRequestId = String(command?.requestId || command?.id || "");
        const providerDeleteHandledSynchronously = String(command?.action || "") === "deleteProvider"
          && Boolean(providerDeleteRequestId)
          && !String(pricingWorkflowState.providerDeleteRequestId || "");
        if (!providerDeleteHandledSynchronously && !quiet) {
          setSettingsStatus(pendingMessage || "设置命令已提交，等待 HUD daemon 写入本地配置...");
        }
        clearSettingsRestartPrompt();
        if (!preserveOverlay) closeSettingsConfirm();
        return true;
      }

      function settingsDialogRoot() {
        return document.querySelector(`#${settingsModalId} .codex-usage-hud-settings-dialog`);
      }

      function closeSettingsConfirm() {
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"]`);
        if (layer?.dataset.hudManagement === "true" && layer.dataset.busy === "true") return;
        if (layer && pricingWorkflowState.providerModelsDialog === layer) {
          pricingWorkflowState.providerModelsDialog = null;
          pricingWorkflowState.providerModelsRequestId = "";
          pricingWorkflowState.providerModelsFetching = false;
        }
        if (layer) layer.remove();
      }

      function clearProviderDeleteWorkflow() {
        pricingWorkflowState.providerDeleteRequestId = "";
        pricingWorkflowState.providerDeleteProvider = "";
        pricingWorkflowState.providerDeleteHasSessionHistory = false;
      }

      // 确认后立即隐藏；旧 payload 和重开设置不能让后台删除中的供应商重新出现。
      function removeProviderFromSettingsUi(provider) {
        provider = String(provider || "").trim().toLowerCase();
        if (!provider) return;
        if (!providerDeleteUiState.has(provider)) {
          providerDeleteUiState.set(provider, { requestId: "", pending: false });
        }
        if (!settingsProviderDraft) return;
        if (!settingsProviderDraft.providers?.[provider]) return;
        delete settingsProviderDraft.providers?.[provider];
        settingsProviderDraft.order = settingsProviderDraft.order.filter(
          (item) => item !== provider,
        );
        codexProviderDrafts.delete(provider);
        codexProviderDirty.delete(provider);
        settingsDirtyProviders.delete(provider);
        settingsProviderDraft.quickLaunchProviders?.delete(provider);
        if (settingsProviderDraft.activeProvider === provider) {
          settingsProviderDraft.activeProvider = settingsProviderDraft.order.includes(
            settingsProviderDraft.appProvider,
          )
            ? settingsProviderDraft.appProvider
            : (settingsProviderDraft.order[0] || "");
          window[settingsProviderName] = settingsProviderDraft.activeProvider;
        }
        renderSettingsProviderEditor();
        renderSettingsProviderTabs();
      }

      function restoreProviderInSettingsUi(provider, requestId = "") {
        const saved = providerDeleteUiState.get(provider);
        if (!saved?.pending || (requestId && saved.requestId !== requestId)) return;
        providerDeleteUiState.delete(provider);
        if (!settingsProviderDraft || !saved.entry) return;
        settingsProviderDraft.providers[provider] = saved.entry;
        if (!settingsProviderDraft.order.includes(provider)) {
          settingsProviderDraft.order.splice(Math.max(0, saved.index), 0, provider);
        }
        if (saved.codexDraft) codexProviderDrafts.set(provider, saved.codexDraft);
        if (saved.dirty) settingsDirtyProviders.add(provider);
        if (saved.codexDirty) codexProviderDirty.add(provider);
        if (saved.quickLaunch) settingsProviderDraft.quickLaunchProviders?.add(provider);
        renderSettingsProviderEditor();
        renderSettingsProviderTabs();
      }

      // 即使设置已关闭也处理回执；每个请求独立对账，避免旧回执影响下一次删除。
      function syncProviderDeleteUi(payload, status) {
        const operation = payload?.sessionCleanup?.operation;
        const terminal = String(operation?.action || "") === "providerDelete"
          && ["completed", "partial", "failed"].includes(String(operation.state || ""));
        const results = [];
        if (terminal) results.push({
          provider: operation.provider || operation.providerResult?.providerId,
          requestId: operation.requestId,
          failed: String(operation.state || "") === "failed",
        });
        if (String(status?.action || "") === "deleteProvider"
          && (String(status.kind || "") === "error" || !status.providerDeletePending)) {
          results.push({
            provider: status.provider || status.providerId,
            requestId: status.requestId || status.providerDeleteRequestId,
            failed: String(status.kind || "") === "error",
          });
        }
        results.forEach((result) => {
          const requestId = String(result.requestId || "");
          const provider = String(result.provider || "").trim().toLowerCase()
            || Array.from(providerDeleteUiState).find(([, entry]) => entry.requestId === requestId)?.[0];
          const saved = providerDeleteUiState.get(provider);
          if (!saved?.pending || (requestId && saved.requestId !== requestId)) return;
          if (result.failed) {
            restoreProviderInSettingsUi(provider, requestId);
          } else {
            providerDeleteUiState.set(provider, { requestId: saved.requestId, pending: false });
            removeProviderFromSettingsUi(provider);
          }
        });
      }

      function handleSettingsCommandSubmissionError(error, command = {}) {
        if (String(command?.action || "") === "providerSetDefault") {
          finishDefaultProviderSwitch({
            requestId: command?.requestId || command?.id || "",
            ok: false,
            message: `切换命令提交失败：${error?.message || error}`,
          });
        }
        if (["restReminderAck", "restReminderStart", "restReminderCredit", "restReminderPostpone"].includes(String(command?.action || ""))) {
          restReminderDomain.restore();
        }
        if (String(command?.action || "") === "fetchPricesPreview") {
          closePricingPreviewLoading({ requestId: command?.requestId || command?.id || "" });
        }
        if (String(command?.action || "") === "providerCloneSwitch") {
          finishProviderCloneWorkflow(command?.requestId || command?.id || "");
        }
        setSettingsStatus(`设置命令提交失败：${error?.message || error}`, "error");
        if (String(command?.action || "") !== "deleteProvider") return;
        const requestId = String(command?.requestId || command?.id || "");
        restoreProviderInSettingsUi(
          String(command.provider || command.providerId || "").trim().toLowerCase(),
          requestId,
        );
        const expectedRequestId = String(pricingWorkflowState.providerDeleteRequestId || "");
        if (expectedRequestId && requestId && expectedRequestId !== requestId) return;
        const loadingLayer = document.querySelector(
          `#${settingsModalId} [data-provider-delete-loading="true"]`,
        );
        const loadingRequestId = String(loadingLayer?.dataset.providerDeleteRequestId || "");
        if (loadingLayer && (!loadingRequestId || !requestId || loadingRequestId === requestId)) {
          closeSettingsConfirm();
        }
        clearProviderDeleteWorkflow();
      }

      function openSettingsLoading({
        kicker = "正在处理",
        title = "",
        body = "",
        mode = "",
        dismissible = true,
      } = {}) {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        closeSettingsConfirm();
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        if (mode) layer.dataset.loadingMode = mode;
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card" role="status" aria-live="polite" aria-label="${escapeHtml(title || "正在处理设置变更")}">
            ${dismissible ? '<button type="button" class="codex-usage-hud-settings-confirm-close" data-action="settings-confirm-close" aria-label="关闭">×</button>' : ""}
            <div class="codex-usage-hud-settings-confirm-kicker">${escapeHtml(kicker)}</div>
            <div class="codex-usage-hud-settings-confirm-title">${escapeHtml(title)}</div>
            <div class="codex-usage-hud-settings-confirm-body">${escapeHtml(body)}</div>
            <div class="codex-usage-hud-settings-loading-track" aria-hidden="true">
              <div class="codex-usage-hud-settings-loading-bar"></div>
              <div class="codex-usage-hud-settings-loading-glow"></div>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        const closeBtn = layer.querySelector('[data-action="settings-confirm-close"]');
        if (closeBtn) {
          closeBtn.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            closeSettingsConfirm();
          });
        }
      }

      function openProviderDeleteLoading(requestId, provider, deleteSessionHistory = false) {
        openSettingsLoading({
          kicker: "正在删除",
          title: "正在删除供应商",
          body: deleteSessionHistory
            ? "正在清理相关会话；保留正在活动的 CLI 会话，完成后移除供应商配置。"
            : "正在更新 config.toml 和模型单价配置，请勿关闭此窗口。",
          mode: "provider-delete",
        });
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"]`);
        if (!layer) return false;
        layer.dataset.providerDeleteLoading = "true";
        layer.dataset.providerDeleteRequestId = String(requestId || "");
        layer.dataset.providerDeleteProvider = String(provider || "").trim().toLowerCase();
        return true;
      }

      function collectSettingsForm() {
        const modal = document.getElementById(settingsModalId);
        const settings = hudSettingsFromPayload();
        const settingNode = (key) => modal?.querySelector(`[data-setting-key="${key}"]`);
        const read = (key) => settingNode(key)?.value;
        const numberValue = (key, fallback) => {
          const value = Number(read(key));
          return Number.isFinite(value) && value >= 0 ? value : fallback;
        };
        const integerValue = (key, fallback, min, max) => {
          const value = Number(read(key));
          if (!Number.isFinite(value)) return fallback;
          return Math.min(max, Math.max(min, Math.round(value)));
        };
        captureSettingsProviderForm();
        const draft = ensureSettingsProviderDraft(settings);
        const providerSettings = { ...(settings.provider_settings || {}) };
        draft.order.forEach((provider) => {
          providerSettings[provider] = {
            ...(providerSettings[provider] || {}),
            ...(draft.providers[provider]?.settings || {}),
          };
        });
        const selectedProviders = draft.order.filter((provider) => (
          provider === draft.appProvider || !!draft.providers[provider]?.enabled
        ));
        const notificationOnlyProviders = draft.order.filter((provider) => (
          provider !== draft.appProvider
          && !draft.providers[provider]?.enabled
          && !!draft.providers[provider]?.notificationOnly
        ));
        const allProvidersSelected = draft.order.every((provider) => selectedProviders.includes(provider));
        const displayMode = "renderer";
        const next = {
          ...settings,
          daily_budget_usd: numberValue("daily_budget_usd", settings.daily_budget_usd),
          weekly_budget_usd: numberValue("weekly_budget_usd", settings.weekly_budget_usd),
          daily_reset_time: String(read("daily_reset_time") || settings.daily_reset_time),
          weekly_reset_weekday: Number(read("weekly_reset_weekday") ?? settings.weekly_reset_weekday),
          weekly_reset_time: String(read("weekly_reset_time") || settings.weekly_reset_time),
          display_mode: displayMode,
          work_overlay_max_items: integerValue(
            "work_overlay_max_items",
            Number(settings.work_overlay_max_items) || 0,
            0,
            workOverlaySelectableMax(),
          ),
          work_overlay_side: String(read("work_overlay_side") || settings.work_overlay_side || "right"),
          work_overlay_backend: String(read("work_overlay_backend") || selectedWorkOverlayBackend(settings)),
          pricing_url: String(settings.pricing_url || "").trim(),
          provider_settings: providerSettings,
          provider_order: draft.order,
          provider_scope_mode: allProvidersSelected ? "all" : "custom",
          selected_providers: selectedProviders,
          notification_only_providers: notificationOnlyProviders,
          quick_launch_providers: Array.from(draft.quickLaunchProviders || [])
            .filter((provider) => draft.order.includes(provider)),
          budget_thresholds: String(read("budget_thresholds") || "")
            .split(",")
            .map((item) => Number(item.trim()))
            .filter((item) => Number.isFinite(item) && item > 0),
          weekly_adjustment_usd: settings.weekly_adjustment_usd,
          support_url: String(settings.support_url || "https://github.com/fengbuming/codex-usage-hud").trim(),
          model_prices: settings.model_prices,
        };
        // Official snapshot and comparison status are maintained by the daemon.
        delete next.pricing_sync;
        if (settingNode("stop_hud_on_lock_screen")) {
          next.stop_hud_on_lock_screen = !!settingNode("stop_hud_on_lock_screen").checked;
        }
        if (settingNode("force_fast_requests")) {
          next.force_fast_requests = !!settingNode("force_fast_requests").checked;
        }
        // Rest-reminder controls live on the support tab; keep previous values when absent.
        if (settingNode("rest_reminder_enabled")) {
          next.rest_reminder_enabled = !!settingNode("rest_reminder_enabled").checked;
        }
        if (settingNode("rest_reminder_interval_minutes")) {
          next.rest_reminder_interval_minutes = integerValue(
            "rest_reminder_interval_minutes",
            Number(settings.rest_reminder_interval_minutes) || 45,
            1,
            180,
          );
        }
        if (settingNode("rest_reminder_break_minutes")) {
          next.rest_reminder_break_minutes = integerValue(
            "rest_reminder_break_minutes",
            Number(settings.rest_reminder_break_minutes) || 2,
            1,
            10,
          );
        }
        if (settingNode("rest_reminder_postpone_minutes")) {
          next.rest_reminder_postpone_minutes = integerValue(
            "rest_reminder_postpone_minutes",
            Number(settings.rest_reminder_postpone_minutes) || 10,
            5,
            30,
          );
        }
        [
          "rest_reminder_work_start_time",
          "rest_reminder_work_end_time",
          "rest_reminder_lunch_start_time",
          "rest_reminder_lunch_end_time",
        ].forEach((key) => {
          if (settingNode(key)) next[key] = String(read(key) || settings[key] || "");
        });
        if (settingNode("rest_reminder_lunch_enabled")) {
          next.rest_reminder_lunch_enabled = !!settingNode("rest_reminder_lunch_enabled").checked;
        }
        const startNode = modal?.querySelector('[data-rest-reminder-start-time="true"]');
        if (startNode?.value && startNode.dataset.userEdited === "true") {
          const [hour, minute] = String(startNode.value).split(":").map(Number);
          if (Number.isFinite(hour) && Number.isFinite(minute)) {
            const started = new Date();
            started.setHours(hour, minute, 0, 0);
            next.rest_reminder_timer_started_at_ms = started.getTime();
          }
        }
        return next;
      }

      function collectCodexProviderUpdates() {
        return Array.from(codexProviderDirty).map((provider) => {
          const draft = codexProviderDrafts.get(provider) || {};
          return {
            provider_id: String(draft.providerId || provider).trim().toLowerCase(),
            base_url: String(draft.baseUrl || "").trim(),
            env_key: String(draft.envKey || "").trim(),
            api_key: String(draft.apiKey || ""),
            section_text: String(draft.configText || ""),
            use_proxy: draft.useProxy === true,
            proxy_port: Number(draft.proxyPort || "7897"),
            desktop_model: String(draft.desktopModel || "").trim(),
            desktop_models: Array.isArray(draft.desktopModels)
              ? draft.desktopModels.map((model) => String(model || "").trim()).filter(Boolean)
              : [],
            background_model_mappings: draft.backgroundModelMappings || {},
            is_new: draft.isNew === true,
          };
        });
      }

      function pricingTableFingerprint(settings) {
        const providers = settings?.provider_settings && typeof settings.provider_settings === "object"
          ? settings.provider_settings
          : {};
        const normalizedProviders = Object.fromEntries(Object.entries(providers).sort(([left], [right]) => left.localeCompare(right)).map(([provider, value]) => [
          provider,
          value?.model_prices && typeof value.model_prices === "object" ? value.model_prices : {},
        ]));
        return JSON.stringify({
          model_prices: settings?.model_prices && typeof settings.model_prices === "object" ? settings.model_prices : {},
          provider_settings: normalizedProviders,
        });
      }

      function pricingChanged(settings) {
        return pricingTableFingerprint(settings) !== pricingTableFingerprint(hudSettingsFromPayload());
      }

      function settingsWithPersistedPriceTables(candidate, base = hudSettingsFromPayload()) {
        const baseProviders = base?.provider_settings && typeof base.provider_settings === "object"
          ? base.provider_settings
          : {};
        const candidateProviders = candidate?.provider_settings && typeof candidate.provider_settings === "object"
          ? candidate.provider_settings
          : {};
        const providerSettings = Object.fromEntries(Object.entries(candidateProviders).map(([provider, value]) => [
          provider,
          {
            ...(value && typeof value === "object" ? value : {}),
            model_prices: baseProviders[provider]?.model_prices && typeof baseProviders[provider].model_prices === "object"
              ? baseProviders[provider].model_prices
              : {},
          },
        ]));
        return {
          ...candidate,
          model_prices: base?.model_prices && typeof base.model_prices === "object" ? base.model_prices : {},
          provider_settings: providerSettings,
        };
      }

      function autoSaveNonPricingSettingsFromModal({ section = "" } = {}) {
        const settings = settingsWithPersistedPriceTables(collectSettingsForm());
        const signature = JSON.stringify(settings);
        if (signature === autoSavedSettingsSignature) return false;
        const submitted = submitSettingsCommand(
          { action: "save", settings, ...(section ? { section } : {}) },
          section === "restReminder" ? "正在自动保存提醒设置..." : "正在自动保存设置...",
        );
        if (submitted) autoSavedSettingsSignature = signature;
        return submitted;
      }

      function pricingTablesByScope(settings) {
        const tables = new Map();
        tables.set("", settings?.model_prices && typeof settings.model_prices === "object" ? settings.model_prices : {});
        const providers = settings?.provider_settings && typeof settings.provider_settings === "object"
          ? settings.provider_settings
          : {};
        Object.entries(providers).forEach(([provider, value]) => {
          tables.set(
            String(provider || "").trim().toLowerCase(),
            value?.model_prices && typeof value.model_prices === "object" ? value.model_prices : {},
          );
        });
        return tables;
      }

      function pricingRowFingerprint(row, fallbackModel = "") {
        const number = (value) => {
          const parsed = Number(value);
          return Number.isFinite(parsed) ? parsed : 0;
        };
        return JSON.stringify({
          model: String(row?.model || fallbackModel || "").trim(),
          provider: String(row?.provider || "").trim().toLowerCase(),
          baseUrl: String(row?.base_url || row?.baseUrl || "").trim(),
          input: number(row?.input),
          cachedInput: number(row?.cached_input),
          cacheWrite: number(row?.cache_write),
          output: number(row?.output),
          reasoning: number(row?.reasoning ?? row?.output),
        });
      }

      function pricingShortPrice(row) {
        if (!row || typeof row !== "object") return "未设置";
        const number = (value) => {
          const parsed = Number(value);
          return Number.isFinite(parsed) ? parsed : 0;
        };
        return `输入 ${number(row.input)} / 输出 ${number(row.output)}`;
      }

      function pricingModelName(row, fallback = "") {
        return String(row?.model || fallback || "").trim();
      }

      function pricingModelsMatch(left, right) {
        const leftModel = pricingModelName(null, left);
        const rightModel = pricingModelName(null, right);
        if (!leftModel || !rightModel) return false;
        const normalizedLeft = normalizePriceModel(leftModel);
        const normalizedRight = normalizePriceModel(rightModel);
        const leftIsPattern = normalizedLeft.includes("*") || normalizedLeft.includes("?");
        const rightIsPattern = normalizedRight.includes("*") || normalizedRight.includes("?");
        return normalizedLeft === normalizedRight
          || (leftIsPattern && priceModelPatternMatches(normalizedLeft, normalizedRight))
          || (rightIsPattern && priceModelPatternMatches(normalizedRight, normalizedLeft));
      }

      function pricingNumber(value) {
        const parsed = Number(value);
        return Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
      }

      function pricingPriceFields(row, fallbackModel = "") {
        const output = pricingNumber(row?.output);
        return {
          model: pricingModelName(row, fallbackModel),
          input: pricingNumber(row?.input),
          cached_input: pricingNumber(row?.cached_input),
          cache_write: pricingNumber(row?.cache_write),
          output,
          reasoning: pricingNumber(row?.reasoning ?? output),
        };
      }

      function clonePricingSettings(settings) {
        const source = settings && typeof settings === "object" ? settings : {};
        const providerSettings = source.provider_settings && typeof source.provider_settings === "object"
          ? Object.fromEntries(Object.entries(source.provider_settings).map(([provider, value]) => [
            provider,
            {
              ...(value && typeof value === "object" ? value : {}),
              model_prices: cloneSettingsPriceTable(value?.model_prices),
            },
          ]))
          : {};
        return {
          ...source,
          model_prices: cloneSettingsPriceTable(source.model_prices),
          provider_settings: providerSettings,
        };
      }

      function pricingTableForProvider(settings, provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) {
          return settings?.model_prices && typeof settings.model_prices === "object"
            ? settings.model_prices
            : {};
        }
        const entry = settings?.provider_settings?.[normalizedProvider];
        return entry?.model_prices && typeof entry.model_prices === "object"
          ? entry.model_prices
          : {};
      }

      function pricingChangedRows(previous, candidate, provider) {
        const before = pricingTableForProvider(previous, provider);
        const after = pricingTableForProvider(candidate, provider);
        return Object.entries(after).filter(([key, row]) => (
          pricingRowFingerprint(before[key], key) !== pricingRowFingerprint(row, key)
        ));
      }

      function applyPricingToAllProviders(previous, candidate, provider = "") {
        const changedRows = pricingChangedRows(previous, candidate, provider);
        if (!changedRows.length) return candidate;
        const result = clonePricingSettings(candidate);
        const providers = settingsProviderNames(result);
        if (!providers.length) {
          result.model_prices = cloneSettingsPriceTable(result.model_prices);
          changedRows.forEach(([key, sourceRow]) => {
            result.model_prices[key] = pricingPriceFields(sourceRow, key);
          });
          return result;
        }
        providers.forEach((targetProvider) => {
          const currentSettings = result.provider_settings?.[targetProvider] || {};
          const table = cloneSettingsPriceTable(currentSettings.model_prices);
          changedRows.forEach(([sourceKey, sourceRow]) => {
            const model = pricingModelName(sourceRow, sourceKey);
            const matchingKeys = Object.keys(table).filter((key) => (
              pricingModelsMatch(pricingModelName(table[key], key), model)
            ));
            if (matchingKeys.length) {
              matchingKeys.forEach((key) => {
                const targetRow = table[key] && typeof table[key] === "object" ? table[key] : {};
                table[key] = {
                  ...targetRow,
                  ...pricingPriceFields(sourceRow, model),
                  model: pricingModelName(targetRow, key) || model,
                };
              });
              return;
            }
            table[model] = {
              ...pricingPriceFields(sourceRow, model),
              provider: targetProvider,
            };
          });
          result.provider_settings[targetProvider] = {
            ...currentSettings,
            model_prices: table,
          };
        });
        return result;
      }

      function syncCurrentProviderPricesToOthers() {
        const sourceProvider = captureSettingsProviderForm();
        const draft = settingsProviderDraft;
        const sourceEntry = draft?.providers?.[sourceProvider];
        const sourceTable = sourceEntry?.settings?.model_prices && typeof sourceEntry.settings.model_prices === "object"
          ? sourceEntry.settings.model_prices
          : {};
        const sourceRows = Object.entries(sourceTable).filter(([key, row]) => pricingModelName(row, key));
        if (!draft || !sourceProvider || !sourceRows.length) {
          setSettingsStatus("当前 Provider 没有可同步的模型单价。", "error");
          return;
        }
        let providerCount = 0;
        let addedCount = 0;
        let updatedCount = 0;
        draft.order.forEach((targetProvider) => {
          if (targetProvider === sourceProvider) return;
          const targetEntry = draft.providers?.[targetProvider];
          if (!targetEntry) return;
          const currentSettings = targetEntry.settings || {};
          const table = cloneSettingsPriceTable(currentSettings.model_prices);
          let providerTouched = false;
          sourceRows.forEach(([sourceKey, sourceRow]) => {
            const model = pricingModelName(sourceRow, sourceKey);
            if (!model) return;
            const matchingKeys = Object.keys(table).filter((key) => (
              pricingModelsMatch(pricingModelName(table[key], key), model)
            ));
            if (matchingKeys.length) {
              matchingKeys.forEach((key) => {
                const targetRow = table[key] && typeof table[key] === "object" ? table[key] : {};
                const nextRow = {
                  ...targetRow,
                  ...pricingPriceFields(sourceRow, model),
                  model: pricingModelName(targetRow, key) || model,
                };
                if (pricingRowFingerprint(targetRow, key) !== pricingRowFingerprint(nextRow, key)) {
                  updatedCount += 1;
                  providerTouched = true;
                }
                table[key] = nextRow;
              });
              return;
            }
            table[model] = {
              ...pricingPriceFields(sourceRow, model),
              provider: targetProvider,
            };
            addedCount += 1;
            providerTouched = true;
          });
          if (!providerTouched) return;
          targetEntry.settings = {
            ...currentSettings,
            model_prices: canonicalSettingsPriceTable(table, targetProvider),
          };
          settingsDirtyProviders.add(targetProvider);
          providerCount += 1;
        });
        renderSettingsProviderTabs();
        if (!providerCount) {
          setSettingsStatus("其它 Provider 的模型单价已是最新。");
          return;
        }
        setSettingsStatus(
          "已同步 "
          + sourceRows.length
          + " 个模型到 "
          + providerCount
          + " 个 Provider：新增 "
          + addedCount
          + "，更新 "
          + updatedCount
          + "。保存后生效。"
        );
      }

      function pricingChangeSummaryHtml(previous, candidate) {
        const beforeTables = pricingTablesByScope(previous);
        const afterTables = pricingTablesByScope(candidate);
        const scopes = Array.from(new Set([...beforeTables.keys(), ...afterTables.keys()])).sort();
        const changes = [];
        scopes.forEach((scope) => {
          const before = beforeTables.get(scope) || {};
          const after = afterTables.get(scope) || {};
          const models = Array.from(new Set([...Object.keys(before), ...Object.keys(after)])).sort();
          models.forEach((model) => {
            const oldRow = before[model];
            const newRow = after[model];
            if (pricingRowFingerprint(oldRow, model) === pricingRowFingerprint(newRow, model)) return;
            changes.push({
              provider: scope || "全局",
              model: String(newRow?.model || oldRow?.model || model || "未命名模型"),
              oldRow,
              newRow,
            });
          });
        });
        if (!changes.length) return "";
        const rows = changes.slice(0, 6).map((change) => `
          <div><strong>${escapeHtml(change.provider)}</strong> · ${escapeHtml(change.model)}<br><span>${escapeHtml(pricingShortPrice(change.oldRow))} -> ${escapeHtml(pricingShortPrice(change.newRow))}</span></div>
        `).join("");
        const more = changes.length > 6 ? `<div>另有 ${changes.length - 6} 个模型价格变更</div>` : "";
        return `<div class="codex-usage-hud-pricing-preview-list" data-pricing-change-summary="true" aria-label="价格变更摘要">${rows}${more}</div>`;
      }

      function openPricingEffectiveDialog({ mode, settings = null, provider = "", url = "" }) {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        closeSettingsConfirm();
        pricingWorkflowState.pendingSettings = settings;
        pricingWorkflowState.pendingSettingsBase = settings;
        pricingWorkflowState.pendingApplyAll = false;
        pricingWorkflowState.pendingMode = "save";
        pricingWorkflowState.pendingProvider = String(provider || "").trim().toLowerCase();
        pricingWorkflowState.pendingUrl = String(url || "").trim();
        const changeSummary = pricingChangeSummaryHtml(hudSettingsFromPayload(), settings);
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card" role="alertdialog" aria-modal="true" aria-label="设置新价格的生效时间">
            <div class="codex-usage-hud-settings-confirm-kicker">价格版本</div>
            <div class="codex-usage-hud-settings-confirm-title">保存新价格</div>
            <div class="codex-usage-hud-settings-confirm-body">新价格从确认保存时起对后续请求生效；已有记录保持原来的统计结果，不进行历史重算。</div>
            ${changeSummary}
            <div class="codex-usage-hud-settings-confirm-actions">
              <label class="codex-usage-hud-pricing-apply-all"><input type="checkbox" data-pricing-apply-all="true"><span>应用于所有 providers</span></label>
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-effective-cancel" data-variant="ghost">取消</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-effective-confirm" data-primary="true">确认并保存</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        layer.querySelector('[data-action="pricing-effective-confirm"]')?.focus?.();
      }

      function updatePricingApplyAllPreview(enabled) {
        if (String(pricingWorkflowState.pendingMode || "") !== "save") return;
        const base = pricingWorkflowState.pendingSettingsBase || pricingWorkflowState.pendingSettings;
        if (!base) return;
        pricingWorkflowState.pendingApplyAll = !!enabled;
        pricingWorkflowState.pendingSettings = enabled
          ? applyPricingToAllProviders(
            hudSettingsFromPayload(),
            base,
            pricingWorkflowState.pendingProvider,
          )
          : base;
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"]`);
        if (!layer) return;
        const current = layer.querySelector('[data-pricing-change-summary="true"]');
        const next = pricingChangeSummaryHtml(
          hudSettingsFromPayload(),
          pricingWorkflowState.pendingSettings,
        );
        if (current) {
          if (next) current.outerHTML = next;
          else current.remove();
        } else if (next) {
          layer.querySelector(".codex-usage-hud-settings-confirm-body")?.insertAdjacentHTML("afterend", next);
        }
      }

      function requestLatestPricingPreview() {
        if (pricingWorkflowState.pricingPreviewRequestId) return false;
        const requestId = typedSettingsRequestId("pricing-preview");
        pricingWorkflowState.pricingPreviewRequestId = requestId;
        setPricingPreviewRefreshState(true);
        const submitted = submitSettingsCommand({
          action: "fetchPricesPreview",
          requestId,
          provider: pricingWorkflowState.pendingProvider,
          url: pricingWorkflowState.pendingUrl,
          reason: "official-sync",
        }, "正在后台获取最新模型价格...", { preserveOverlay: true });
        if (!submitted) {
          pricingWorkflowState.pricingPreviewRequestId = "";
          setPricingPreviewRefreshState(false, "价格获取请求未能提交，请稍后重试。");
        }
        return submitted;
      }

      function confirmPricingEffectiveAt() {
        const applyAllNode = document.querySelector(`#${settingsModalId} [data-pricing-apply-all="true"]`);
        if (applyAllNode) updatePricingApplyAllPreview(!!applyAllNode.checked);
        submitSettingsCommand({
          action: "savePricing",
          settings: pricingWorkflowState.pendingSettings || collectSettingsForm(),
          codexProviders: collectCodexProviderUpdates(),
        }, "正在保存新的价格版本...");
      }

      function openPricingExportPrompt(status) {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        const path = String(status?.pricingPath || "").trim();
        const filename = String(
          status?.filename || path.split(/[\\/]/).pop() || "codex-usage-hud-pricing.json",
        ).trim();
        if (!path || !filename) return;
        closeSettingsConfirm();
        const usedTemplate = status?.pricingUsedTemplate === true;
        const body = usedTemplate
          ? `当前模型价格表为空，已使用 gpt-5.6-sol 内置价格作为模板。\n\n文件已生成到：\n${path}\n\n是否打开这个文件？`
          : `已按当前用户模型单价配置生成。\n\n文件已生成到：\n${path}\n\n是否打开这个文件？`;
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.pricingExportPrompt = "true";
        layer.dataset.pricingFilename = filename;
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card" role="alertdialog" aria-modal="true" aria-label="价格 JSON 已生成">
            <div class="codex-usage-hud-settings-confirm-kicker">价格 JSON</div>
            <div class="codex-usage-hud-settings-confirm-title">价格文件已生成</div>
            <div class="codex-usage-hud-settings-confirm-body">${escapeHtml(body)}</div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-open-cancel" data-variant="ghost">暂不打开</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-open" data-primary="true">打开文件</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        layer.querySelector('[data-action="pricing-open"]')?.focus?.();
      }

      function openPricingImportDialog() {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        closeSettingsConfirm();
        pricingWorkflowState.importPayload = null;
        pricingWorkflowState.importSourcePayload = null;
        pricingWorkflowState.importPreview = null;
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card codex-usage-hud-pricing-dialog" role="dialog" aria-modal="true" aria-label="导入价格 JSON">
            <div class="codex-usage-hud-settings-confirm-kicker">价格 JSON</div>
            <div class="codex-usage-hud-settings-confirm-title">导入并预览</div>
            <label class="codex-usage-hud-pricing-field">选择 JSON 文件
              <input type="file" accept="application/json,.json" data-pricing-import-file="true">
            </label>
            <label class="codex-usage-hud-pricing-field">或粘贴 JSON
              <textarea data-pricing-import-text="true" spellcheck="false" placeholder="{ &quot;schema_version&quot;: 1, &quot;unit&quot;: &quot;USD_per_1M_tokens&quot;, &quot;prices&quot;: [] }"></textarea>
            </label>
            <div class="codex-usage-hud-pricing-impact">导入的新增价格从确认导入时起对后续请求生效；已有记录不变。</div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-import-cancel" data-variant="ghost">取消</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-import-preview" data-primary="true">校验并预览</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
      }

      async function readPricingImportFile(input) {
        const file = input?.files?.[0];
        if (!file) return;
        try {
          if (Number(file.size || 0) > 2 * 1024 * 1024) {
            throw new Error("价格 JSON 文件不能超过 2 MiB。");
          }
          const text = await file.text();
          const textarea = document.querySelector(`#${settingsModalId} [data-pricing-import-text="true"]`);
          if (textarea) textarea.value = text;
          setSettingsStatus(`已读取 ${file.name}，等待校验。`);
        } catch (error) {
          setSettingsStatus(`价格文件读取失败：${error?.message || error}`, "error");
        }
      }

      function previewPricingImport() {
        const layer = document.querySelector(`#${settingsModalId} [data-settings-confirm="true"]`);
        const textarea = layer?.querySelector('[data-pricing-import-text="true"]');
        try {
          const payload = JSON.parse(String(textarea?.value || ""));
          pricingWorkflowState.importSourcePayload = payload;
          pricingWorkflowState.importPayload = payload;
          submitSettingsCommand({
            action: "pricingImportPreview",
            payload,
          }, "正在校验价格 JSON 并生成导入预览...");
        } catch (error) {
          setSettingsStatus(`价格 JSON 无法预览：${error?.message || error}`, "error");
        }
      }

      function formatPricingCheckedAt(value) {
        // Legacy contract marker: 最后获取： remains distinct from the snapshot date.
        const raw = String(value || "").trim();
        if (!raw) return "尚未获取";
        const date = new Date(raw);
        if (!Number.isFinite(date.getTime())) return raw;
        return date.toLocaleString("zh-CN", { hour12: false });
      }

      function pricingCachedPreview(settings, provider) {
        const sync = settings?.pricing_sync && typeof settings.pricing_sync === "object"
          ? settings.pricing_sync
          : {};
        const scope = String(sync.scope_provider || "").trim().toLowerCase();
        const active = String(provider || "").trim().toLowerCase();
        const scopeMatches = !scope || scope === active;
        // Collapse provider-scoped duplicates so a model the user prices once per
        // provider still renders as a single row with a single diff count.
        const prices = scopeMatches && Array.isArray(sync.pending_prices)
          ? pricingCachedRows(sync.pending_prices, (row) => normalizePriceModel(row.model))
          : [];
        const cachedChanges = scopeMatches && Array.isArray(sync.pending_changes)
          ? pricingCachedRows(
            sync.pending_changes,
            (row) => `${normalizePriceModel(row.model)}|${String(row.field || "")}|${String(row.kind || "")}`,
          )
          : [];
        // "removed" means the snapshot does not list the model. A cached payload
        // that also carries an official row for it predates the provider-scope
        // collapse, so that stale entry must not be reported.
        const officialModels = new Set(
          prices.filter((row) => String(row.catalog_status || "active") === "active")
            .map((row) => normalizePriceModel(row.model)),
        );
        const priceChanges = cachedChanges.filter(
          (row) => String(row.kind || "") !== "removed"
            || !officialModels.has(normalizePriceModel(row.model)),
        );
        return {
          prices,
          priceChanges,
          changeCount: priceChanges.filter((row) => String(row.kind || "") !== "removed").length,
          checkedAt: scopeMatches ? String(sync.last_success_at || sync.last_checked_at || "") : "",
          snapshotCheckedAt: scopeMatches ? String(sync.snapshot_checked_at || "") : "",
          result: scopeMatches ? String(sync.last_result || "") : "",
          error: scopeMatches ? String(sync.last_error || "") : "",
          source: scopeMatches && String(sync.last_result || "") === "fallback" ? "bundled" : "",
          cached: true,
        };
      }

      function setPricingPreviewRefreshState(refreshing, error = "") {
        const layer = document.querySelector(`#${settingsModalId} [data-pricing-preview-layer="true"]`);
        if (!layer) return;
        const button = layer.querySelector('[data-action="pricing-preview-refresh"]');
        const state = layer.querySelector('[data-pricing-refresh-state="true"]');
        if (button) {
          button.disabled = !!refreshing;
          button.textContent = refreshing ? "正在获取…" : "重新获取";
        }
        if (state) {
          state.dataset.tone = error ? "error" : (refreshing ? "loading" : "");
          state.textContent = error || (refreshing ? "正在后台获取最新价格，当前先展示上一次结果。" : "");
        }
      }

      function openPricingImportPreview(preview, payload, options = {}) {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        closeSettingsConfirm();
        const officialPreview = options.official === true || Number.isFinite(Number(preview?.changeCount));
        pricingWorkflowState.pendingMode = officialPreview ? "fetch" : "import";
        pricingWorkflowState.importPreview = preview;
        const importPayload = officialPreview && payload && typeof payload === "object"
          ? {
            ...payload,
            prices: Array.isArray(payload.prices)
              ? payload.prices.filter(
                (row) => String(row?.catalog_status || "active") === "active" && !row?.officialMissing,
              )
              : [],
          }
          : payload;
        if (importPayload) {
          pricingWorkflowState.importSourcePayload = importPayload;
          pricingWorkflowState.importPayload = importPayload;
        }
        const added = Number(preview?.addedCount ?? preview?.added ?? 0);
        const updated = Number(preview?.updatedCount ?? preview?.updated ?? 0);
        const skipped = Number(preview?.skippedCount ?? preview?.skipped ?? 0);
        const changeCount = Number(preview?.changeCount || 0);
        const conflicts = Array.isArray(preview?.conflicts) ? preview.conflicts : [];
        const warnings = (Array.isArray(preview?.warnings) ? preview.warnings : []).filter(
          (warning) => !officialPreview || !/^(?:ignored top-level fields:|prices\[\d+\] ignored fields:)/.test(String(warning)),
        );
        const prices = Array.isArray(preview?.prices) ? preview.prices : [];
        const historicalCount = prices.filter(
          (row) => String(row?.catalog_status || "active") === "historical",
        ).length;
        const priceChanges = Array.isArray(preview?.priceChanges) ? preview.priceChanges : [];
        const changesByModel = new Map();
        priceChanges.forEach((change) => {
          const model = String(change?.model || "");
          if (!changesByModel.has(model)) changesByModel.set(model, []);
          changesByModel.get(model).push(change);
        });
        const displayPrice = (value) => {
          const amount = Number(value);
          if (!Number.isFinite(amount)) return "—";
          return amount.toLocaleString("en-US", { maximumFractionDigits: 6 });
        };
        const fieldCell = (item, modelChanges, field) => {
          const change = modelChanges.find((entry) => String(entry?.field || "") === field);
          const value = displayPrice(item?.[field] ?? (field === "reasoning" ? item?.output : undefined));
          if (!change) return `<span role="cell">${escapeHtml(value)}</span>`;
          return `<span role="cell" data-price-changed="true"><del>${escapeHtml(displayPrice(change.local))}</del><strong>${escapeHtml(value)}</strong></span>`;
        };
        const priceList = prices.length ? `
          <div class="codex-usage-hud-pricing-table-scroll" data-pricing-model-list="true" aria-label="拉取到的模型价格">
            <div class="codex-usage-hud-pricing-model-table" role="table">
              <div class="codex-usage-hud-pricing-model-row" role="row" data-header="true">
                <span role="columnheader">模型 / 差异</span><span role="columnheader">输入</span><span role="columnheader">缓存读取</span><span role="columnheader">缓存写入</span><span role="columnheader">输出</span><span role="columnheader">推理</span>
              </div>
              ${prices.map((item) => {
                const model = String(item.model || item.model_pattern || "模型");
                const catalogStatus = String(item.catalog_status || "active").toLowerCase();
                const officialMissing = item.officialMissing === true || catalogStatus === "local_only";
                const historical = catalogStatus === "historical";
                const modelChanges = catalogStatus === "active" ? changesByModel.get(model) || [] : [];
                const addedChange = modelChanges.find((entry) => String(entry?.kind || "") === "added");
                const changeLabel = historical
                  ? "历史型号"
                  : officialMissing
                  ? "官方未收录"
                  : addedChange ? "新增" : modelChanges.length ? `${modelChanges.length} 项变更` : "";
                const badgeTone = historical || officialMissing ? "muted" : "changed";
                return `<div class="codex-usage-hud-pricing-model-row" role="row" data-changed="${modelChanges.length ? "true" : "false"}" data-official-missing="${officialMissing ? "true" : "false"}" data-catalog-status="${escapeHtml(catalogStatus)}"><strong role="cell" title="${escapeHtml(model)}"><span>${escapeHtml(model)}</span>${changeLabel ? `<em data-tone="${badgeTone}">${escapeHtml(changeLabel)}</em>` : ""}</strong>${fieldCell(item, modelChanges, "input")}${fieldCell(item, modelChanges, "cached_input")}${fieldCell(item, modelChanges, "cache_write")}${fieldCell(item, modelChanges, "output")}${fieldCell(item, modelChanges, "reasoning")}</div>`;
              }).join("")}
            </div>
          </div>
        ` : '<div class="codex-usage-hud-pricing-impact">还没有成功获取过模型价格。点击“重新获取”后，结果会保留在这里。</div>';
        const removedChanges = priceChanges.filter((item) => String(item?.kind || "") === "removed");
        const checkedAt = String(options.checkedAt || preview?.checkedAt || "");
        const sync = options.pricingSync && typeof options.pricingSync === "object"
          ? options.pricingSync
          : {};
        const sourceMetadata = options.pricingSource && typeof options.pricingSource === "object"
          ? options.pricingSource
          : {};
        const isFallback = String(sync.last_result || "") === "fallback"
          || sourceMetadata.bundled === true;
        const snapshotDate = String(sync.snapshot_checked_at || sourceMetadata.checked_at || "").trim();
        const downloadError = String(sync.last_error || sourceMetadata.download_error || "").trim();
        const pricingOrigin = isFallback
          ? `缓存快照（下载失败） · 原始日期：${formatPricingCheckedAt(snapshotDate || checkedAt)}`
          : `在线获取 · 获取时间：${formatPricingCheckedAt(checkedAt)}`;
        const canCommit = !!pricingWorkflowState.importPayload && (!officialPreview || changeCount > 0);
        const commitLabel = officialPreview
          ? (!prices.length ? "暂无价格" : changeCount ? "确认更新" : "已是最新")
          : conflicts.length ? "覆盖冲突并导入" : "确认导入";
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.pricingPreviewLayer = "true";
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card codex-usage-hud-pricing-dialog" role="dialog" aria-modal="true" aria-label="${officialPreview ? "官方模型价格" : "模型价格预览"}">
            <div class="codex-usage-hud-settings-confirm-kicker">${officialPreview ? "价格检查" : "导入预览"}</div>
            <div class="codex-usage-hud-settings-confirm-title">${officialPreview ? "官方模型价格" : "模型价格预览"}</div>
            <div class="codex-usage-hud-pricing-preview-meta"><span>USD / 1M tokens</span><span>${prices.length} 个模型</span><span>${escapeHtml(pricingOrigin)}</span><strong data-tone="${changeCount ? "changed" : "stable"}">${officialPreview ? `差异 ${changeCount}` : `新增 ${added} · 更新 ${updated} · 跳过 ${skipped}`}</strong></div>
            ${isFallback ? `<div class="codex-usage-hud-pricing-preview-notice" data-tone="warning">在线价格下载失败，当前使用内置缓存快照。${downloadError ? `原因：${escapeHtml(downloadError)}` : ""}</div>` : ""}
            <div class="codex-usage-hud-pricing-refresh-state" data-pricing-refresh-state="true" aria-live="polite"></div>
            ${priceList}
            ${historicalCount ? `<div class="codex-usage-hud-pricing-preview-notice">已保留 ${historicalCount} 个历史型号的最近一次官方价格；历史型号不会触发更新提醒或自动覆盖本地价格。</div>` : ""}
            ${removedChanges.length ? `<div class="codex-usage-hud-pricing-preview-notice">官方快照暂未收录 ${removedChanges.length} 个本地模型（${removedChanges.map((item) => escapeHtml(String(item.model || "模型"))).join("、")}），仍按本地价格统计，不受影响。</div>` : ""}
            ${conflicts.length ? `<div class="codex-usage-hud-pricing-preview-notice" data-tone="warning">${conflicts.length} 项价格版本冲突，确认后将覆盖冲突版本。</div>` : ""}
            ${warnings.length ? `<div class="codex-usage-hud-pricing-preview-notice">${warnings.map((item) => escapeHtml(String(item))).join("<br>")}</div>` : ""}
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-import-cancel" data-variant="ghost">关闭</button>
              ${officialPreview ? '<button type="button" class="codex-usage-hud-settings-action" data-action="pricing-preview-refresh">重新获取</button>' : ""}
              <button type="button" class="codex-usage-hud-settings-action" data-action="pricing-import-commit" data-primary="true" ${canCommit ? "" : "disabled"}>${commitLabel}</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
        setPricingPreviewRefreshState(options.refreshing === true);
      }

      function pricingUnreadChangeCount(settings = hudSettingsFromPayload()) {
        const count = Number(settings?.pricing_sync?.unread_change_count || 0);
        return Number.isFinite(count) && count > 0 ? Math.floor(count) : 0;
      }

      function syncPricingUnreadIndicators(root = document.getElementById(rootId)) {
        // Background pricing sync only records unread differences; this keeps the
        // top-bar settings button and the in-panel check button in step with it.
        // Every write is change-guarded: the HUD runs a body-wide MutationObserver.
        if (!root) return false;
        const count = pricingUnreadChangeCount();
        const hasUnread = count > 0;
        const detail = `有 ${count} 项官方价格差异待确认`;
        const settingsLabel = hasUnread ? `设置，${detail}` : "设置";
        const settingsTitle = hasUnread ? `设置 · ${detail}` : "设置";
        root.querySelectorAll('[data-action="settings-open"]').forEach((button) => {
          const dot = button.querySelector('[data-pricing-settings-dot="true"]');
          if (dot && dot.hidden === hasUnread) dot.hidden = !hasUnread;
          if (button.getAttribute("aria-label") !== settingsLabel) {
            button.setAttribute("aria-label", settingsLabel);
          }
          if (button.getAttribute("title") !== settingsTitle) {
            button.setAttribute("title", settingsTitle);
          }
        });
        const checkLabel = hasUnread ? `检查价格更新，有 ${count} 项未读差异` : "检查价格更新";
        root.querySelectorAll('[data-action="settings-fetch-prices"]').forEach((button) => {
          let dot = button.querySelector('[data-pricing-sync-dot="true"]');
          if (hasUnread && !dot) {
            dot = document.createElement("span");
            dot.className = "codex-usage-hud-pricing-check-dot";
            dot.dataset.pricingSyncDot = "true";
            dot.setAttribute("aria-hidden", "true");
            button.appendChild(dot);
          }
          if (dot && dot.hidden === hasUnread) dot.hidden = !hasUnread;
          if (button.getAttribute("aria-label") !== checkLabel) {
            button.setAttribute("aria-label", checkLabel);
          }
        });
        return hasUnread;
      }

      function openBackgroundPricingPreview({ provider = "" } = {}) {
        // Surfaces the cached official snapshot the background sync already
        // fetched. No network request is issued here: the pending rows are the
        // very differences the unread indicator is reporting.
        const settings = hudSettingsFromPayload();
        if (!pricingUnreadChangeCount(settings)) return false;
        const activeProvider = String(
          provider || settingsProviderDraft?.activeProvider || settings.app_provider || "",
        ).trim().toLowerCase();
        const cached = pricingCachedPreview(settings, activeProvider);
        const committablePrices = cached.prices.filter((row) => !row.officialMissing);
        const activeCommittablePrices = committablePrices.filter(
          (row) => String(row.catalog_status || "active") === "active",
        );
        pricingWorkflowState.pendingMode = "fetch";
        pricingWorkflowState.pendingProvider = activeProvider;
        pricingWorkflowState.pendingUrl = String(
          settings?.provider_settings?.[activeProvider]?.pricing_url || settings.pricing_url || "",
        ).trim();
        pricingWorkflowState.importSourcePayload = activeCommittablePrices.length
          ? { schema_version: 1, unit: "USD_per_1M_tokens", prices: activeCommittablePrices }
          : null;
        pricingWorkflowState.importPayload = pricingWorkflowState.importSourcePayload;
        openPricingImportPreview(cached, null, {
          official: true,
          checkedAt: cached.checkedAt,
          pricingSync: settings.pricing_sync,
          pricingSource: cached.source === "bundled" ? { bundled: true, checked_at: cached.snapshotCheckedAt, download_error: cached.error } : null,
          refreshing: false,
        });
        return true;
      }

      function commitPricingImport() {
        const payload = pricingWorkflowState.importSourcePayload || pricingWorkflowState.importPayload;
        if (!payload) {
          setSettingsStatus("当前没有可应用的价格更新，请先重新获取。", "error");
          return false;
        }
        return submitSettingsCommand({
          action: "pricingImportCommit",
          payload,
          conflictPolicy: "overwrite",
        }, "正在原子写入价格版本...");
      }

      function copyPricingExample() {
        const example = {
          model: "your-model",
          provider: "your-provider",
          base_url: "https://api.example.com/v1",
          input: 1,
          cached_input: 0.1,
          cache_write: 1.25,
          output: 6,
          reasoning: 6,
          effective_at: new Date().toISOString(),
        };
        copyHudText(JSON.stringify(example, null, 2)).then(
          () => setSettingsStatus("已复制最小合法价格示例。"),
          (error) => setSettingsStatus(`复制示例失败：${error?.message || error}`, "error"),
        );
      }

      function commitSettingsFromDraft(pendingMessage, { skipPricingDialog = false } = {}) {
        const settings = collectSettingsForm();
        if (pricingChanged(settings)) {
          // 新增供应商时直接保存新价格，跳过「保存新价格」确认对话框。
          if (skipPricingDialog) {
            const codexProviders = collectCodexProviderUpdates();
            const submitted = submitSettingsCommand(
              {
                action: "savePricing",
                settings,
                ...(codexProviders.length ? { codexProviders } : {}),
              },
              pendingMessage || "正在保存新的价格版本...",
            );
            if (submitted) {
              settingsDirtyProviders.clear();
              codexProviderDirty.clear();
              renderSettingsProviderTabs();
            }
            return;
          }
          openPricingEffectiveDialog({
            mode: "save",
            settings,
            provider: String(settingsProviderDraft?.activeProvider || "").trim().toLowerCase(),
          });
          return;
        }
        const codexProviders = collectCodexProviderUpdates();
        const submitted = submitSettingsCommand(
          { action: "save", settings, ...(codexProviders.length ? { codexProviders } : {}) },
          pendingMessage || "正在保存设置..."
        );
        if (submitted) {
          settingsDirtyProviders.clear();
          codexProviderDirty.clear();
          renderSettingsProviderTabs();
        }
      }

      function applyModelPricesFromModal() {
        const settings = collectSettingsForm();
        if (!pricingChanged(settings)) {
          setSettingsStatus("模型单价没有待应用的修改。", "");
          return false;
        }
        openPricingEffectiveDialog({
          mode: "save",
          settings,
          provider: String(settingsProviderDraft?.activeProvider || "").trim().toLowerCase(),
        });
        return true;
      }

      function saveSettingsFromModal({ section = "" } = {}) {
        // The rest-reminder panel keeps its explicit Save action. It must not
        // submit a pending model-price draft through the generic save path.
        const settings = section === "restReminder"
          ? settingsWithPersistedPriceTables(collectSettingsForm())
          : collectSettingsForm();
        const codexProviders = section ? [] : collectCodexProviderUpdates();
        const submitted = submitSettingsCommand(
          { action: "save", settings, ...(section ? { section } : {}), ...(codexProviders.length ? { codexProviders } : {}) },
          section === "restReminder" ? "正在保存提醒设置..." : "正在保存设置...",
        );
        if (submitted && !section) {
          settingsDirtyProviders.clear();
          codexProviderDirty.clear();
          renderSettingsProviderTabs();
        }
      }

      function fetchPricesFromModal() {
        const settings = collectSettingsForm();
        const pricingSync = hudSettingsFromPayload().pricing_sync;
        const provider = String(settingsProviderDraft?.activeProvider || "").trim().toLowerCase();
        const url = String(settings?.provider_settings?.[provider]?.pricing_url || settings.pricing_url || "").trim();
        pricingWorkflowState.pendingMode = "fetch";
        pricingWorkflowState.pendingProvider = provider;
        pricingWorkflowState.pendingUrl = url;
        pricingWorkflowState.importSourcePayload = null;
        pricingWorkflowState.importPayload = null;
        const cached = pricingCachedPreview({ pricing_sync: pricingSync }, provider);
        const committablePrices = cached.prices.filter((row) => !row.officialMissing);
        const activeCommittablePrices = committablePrices.filter(
          (row) => String(row.catalog_status || "active") === "active",
        );
        if (activeCommittablePrices.length) {
          pricingWorkflowState.importSourcePayload = {
            schema_version: 1,
            unit: "USD_per_1M_tokens",
            prices: activeCommittablePrices,
          };
          pricingWorkflowState.importPayload = pricingWorkflowState.importSourcePayload;
        }
        openPricingImportPreview(cached, null, {
          official: true,
          checkedAt: cached.checkedAt,
          pricingSync,
          pricingSource: cached.source === "bundled" ? { bundled: true, checked_at: cached.snapshotCheckedAt, download_error: cached.error } : null,
          refreshing: true,
        });
        requestLatestPricingPreview();
      }

      function restartHudFromModal() {
        submitSettingsCommand(
          { action: "restart", reason: "settings" },
          "重启请求已提交，等待 HUD daemon 处理..."
        );
      }

      function hudManagementDraftsPending() {
        captureSettingsProviderForm();
        if (!settingsDirtyProviders.size && !codexProviderDirty.size) return false;
        setSettingsStatus("请先应用或取消未保存的修改，再管理 HUD 或切换代理。", "error");
        return true;
      }

      function hudDirectProviderSelection(settings) {
        const selected = String(settings.provider_gateway?.default_provider || settings.default_provider || settings.app_provider || "");
        const providers = settingsProviderNames(settings).filter((provider) => provider !== "codex_hud");
        return `<label class="codex-usage-hud-management-field">接下来使用的供应商<select data-provider-exit-selection="true" aria-label="直连供应商">${providers.map((provider) => `<option value="${escapeHtml(provider)}" ${provider === selected ? "selected" : ""}>${escapeHtml(providerDisplayName(settings, provider))}</option>`).join("")}</select></label>`;
      }

      function hudManagementStatus(message, kind = "") {
        const node = document.querySelector('[data-hud-management-status="true"]');
        if (node) { node.textContent = message; node.dataset.kind = kind; }
        setSettingsStatus(message, kind);
      }

      function hudManagementBusy(busy) {
        const layer = document.querySelector('[data-hud-management="true"]');
        if (!layer) return;
        layer.dataset.busy = String(busy);
        layer.querySelectorAll("button, select").forEach((node) => { node.disabled = busy; });
      }

      function openSettingsManagement(view = "reload") {
        const dialog = settingsDialogRoot();
        if (!dialog || hudManagementDraftsPending()) return;
        closeSettingsConfirm();
        const settings = hudSettingsFromPayload();
        const gateway = !!settings.provider_gateway?.active;
        const exiting = view === "exit";
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.dataset.hudManagement = "true";
        const body = exiting ? `
          <h3>退出 HUD</h3>
          <p>关闭 HUD 界面并停止后台守护进程。</p>
          ${gateway ? hudDirectProviderSelection(settings) + '<p class="codex-usage-hud-management-note">先等待回复完成。退出前保存直连配置；保存失败会保留 HUD。旧窗口仍可能需要重新打开 Codex。</p>' : '<p class="codex-usage-hud-management-note">供应商请求代理已关闭，无需切换供应商。</p>'}
        ` : `
          <h3>重载 HUD</h3>
          <p>载入最新代码，Codex 保持打开。</p>
          <label class="codex-usage-hud-management-field">重载范围<select data-hud-reload-mode="true" aria-label="重载范围">
            <option value="hud">HUD 界面与主程序</option>
            ${gateway ? '<option value="proxy">仅代理处理逻辑</option><option value="all">HUD 与代理处理逻辑</option>' : ''}
          </select></label>
          <p class="codex-usage-hud-management-note">界面会短暂重连。${gateway ? "独立代理继续运行，已有请求继续完成；代理重载只影响后续请求。" : "供应商请求代理已关闭，只重载 HUD。"}</p>
        `;
        layer.innerHTML = `<div class="codex-usage-hud-settings-confirm-card codex-usage-hud-management-card" role="dialog" aria-modal="true" aria-label="管理 HUD">
          <div class="codex-usage-hud-management-header"><strong>管理 HUD</strong><span>${gateway ? "请求代理已开启" : "请求代理已关闭"}</span></div>
          <div class="codex-usage-hud-management-tabs" role="group" aria-label="管理操作">
            <button type="button" data-action="settings-manage-reload" aria-pressed="${!exiting}">重载</button>
            <button type="button" data-action="settings-manage-exit" aria-pressed="${exiting}">退出</button>
          </div>
          <div class="codex-usage-hud-management-body">${body}<div data-hud-management-status="true" role="status" aria-live="polite"></div></div>
          <div class="codex-usage-hud-settings-confirm-actions">
            <button type="button" class="codex-usage-hud-settings-action" data-action="settings-reload-cancel" data-variant="ghost">取消</button>
            <button type="button" class="codex-usage-hud-settings-action" data-action="${exiting ? "settings-exit-confirm" : "settings-reload-confirm"}" ${exiting ? 'data-danger="true"' : 'data-primary="true"'}>${exiting ? (gateway ? "保存直连并退出" : "退出 HUD") : "重载"}</button>
          </div></div>`;
        dialog.appendChild(layer);
        layer.querySelector('[data-action="settings-reload-cancel"]')?.focus();
      }

      function openSettingsReloadConfirm() {
        openSettingsManagement("reload");
      }

      async function reloadHudFromModal() {
        const selection = document.querySelector('[data-hud-reload-mode="true"]');
        const mode = selection?.value || "";
        if (!['hud', 'proxy', 'all'].includes(mode) || selection.disabled) return;
        selection.disabled = true;
        hudManagementBusy(true);
        hudManagementStatus("正在确认重载，请稍候...");
        try {
          await codexGatewayCommand({ action: "developmentReload", mode });
          hudManagementBusy(false);
          closeSettingsConfirm();
          if (mode === "proxy") setSettingsStatus("代理处理逻辑已重载，已有请求继续完成。");
          else closeSettingsModal({ force: true });
        } catch (error) {
          hudManagementBusy(false);
          selection.disabled = false;
          hudManagementStatus(`无法重载：${error?.message || error}`, "error");
        }
      }

      function restartCodexFromModal() {
        submitSettingsCommand(
          { action: "restartCodex", reason: "provider-config" },
          "重启请求已提交，等待 HUD daemon 重启 Codex Desktop..."
        );
      }

      function installDesktopOverlayFromModal() {
        submitSettingsCommand(
          { action: "installDesktopOverlay" },
          "正在准备安装气泡组件..."
        );
      }

      function enableDesktopOverlayFromModal() {
        submitSettingsCommand(
          { action: "enableDesktopOverlay" },
          "正在重新检测气泡组件..."
        );
      }

      async function exitHudFromModal() {
        if (document.querySelector('[data-hud-management="true"]')?.dataset?.busy === "true") return;
        const gateway = hudSettingsFromPayload()?.provider_gateway?.active;
        const provider = document.querySelector('[data-provider-exit-selection="true"]')?.value || "";
        let exitToken = "";
        if (gateway) {
          if (!provider) { hudManagementStatus("请选择退出后使用的供应商。", "error"); return; }
          hudManagementBusy(true);
          hudManagementStatus("正在保存直连配置…");
          try {
            const result = await codexGatewayCommand({ action: "providerPrepareExit", provider });
            exitToken = result.exitToken || "";
            if (!exitToken) throw new Error("直连配置尚未确认，HUD 将继续运行。");
          } catch (error) {
            hudManagementBusy(false);
            hudManagementStatus(`无法退出：${error?.message || error}`, "error");
            return;
          }
        }
        hudManagementBusy(false);
        openSettingsLoading({
          kicker: "正在退出",
          title: "正在停止 HUD",
          body: "HUD 正在退出当前界面，并停止后台守护进程（如果正在运行）。",
        });
        const submitted = submitSettingsCommand(
          { action: "exit", reason: "settings", exitToken, expiresAt: Date.now() + 10000 },
          "退出请求已提交，正在停止 HUD...",
          { preserveOverlay: true }
        );
        if (!submitted) {
          closeSettingsConfirm();
          openSettingsManagement("exit");
          hudManagementStatus("退出命令未提交，HUD 继续运行。请确认桥接连接后重试。", "error");
        }
      }

      function checkUpdateFromModal() {
        openSettingsLoading({
          kicker: "正在检查",
          title: "正在检查更新",
          body: "HUD daemon 正在查询 GitHub Release。通常只需 1 到 3 秒。",
          mode: "check-update",
        });
        submitSettingsCommand(
          { action: "checkUpdate" },
          "检查更新请求已提交，等待 HUD daemon 查询 GitHub Release...",
          { preserveOverlay: true }
        );
      }

      function installUpdateFromModal() {
        if (!canInstallUpdate(currentUpdateState())) return;
        openSettingsLoading({
          kicker: "正在准备",
          title: "正在检查并准备安装更新",
          body: "HUD daemon 会先检查 GitHub Release，再后台下载 Windows 安装包。",
          mode: "install-update",
        });
        submitSettingsCommand(
          { action: "installUpdate" },
          "安装更新请求已提交，等待 HUD daemon 下载并启动安装器...",
          { preserveOverlay: true }
        );
      }

      function openSettingsExitConfirm() {
        openSettingsManagement("exit");
      }

      function runUpdateAction() {
        const state = currentUpdateState();
        let pending = "更新操作请求已提交，等待 HUD daemon 处理...";
        if (String(state?.phase || "") === "downloading") {
          pending = "暂停下载请求已提交...";
        } else if (String(state?.phase || "") === "paused") {
          pending = "继续下载请求已提交...";
        } else if (String(state?.phase || "") === "ready") {
          pending = "正在打开已下载的安装程序...";
        }
        submitSettingsCommand(
          { action: "updateAction" },
          pending
        );
      }

      function dismissWarningsToday() {
        const root = document.getElementById(rootId);
        if (root) {
          setText(root, "topWarnings", "");
          root.querySelectorAll('[data-field-panel="topWarnings"]').forEach((node) => {
            node.hidden = true;
          });
        }
        submitSettingsCommand(
          { action: "dismissWarningsToday" },
          "今天不再显示预算预警。"
        );
      }

      function priceClipboardValues(text) {
        const values = String(text ?? "").trim().split(/\s+/).filter(Boolean);
        if (values.length !== 5 || !values[0]) return null;
        const prices = values.slice(1).map((line) => {
          const value = line.replace(/^\$\s*/, "").trim();
          return /^(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) ? value : "";
        });
        if (prices.some((value) => !value)) return null;
        return {
          model: values[0],
          input: prices[0],
          cached_input: prices[1],
          cache_write: prices[2],
          output: prices[3],
        };
      }

      function fillPriceRowFromClipboard(row, text) {
        if (!row?.matches?.('[data-price-row="true"]')) return false;
        const values = priceClipboardValues(text);
        if (!values) return false;
        const fields = [
          "model",
          "input",
          "cached_input",
          "cache_write",
          "output",
        ].map((name) => row.querySelector(`[data-price-field="${name}"]`));
        if (fields.some((field) => !field)) return false;
        const names = ["model", "input", "cached_input", "cache_write", "output"];
        fields.forEach((field, index) => {
          field.value = values[names[index]];
        });
        return true;
      }

      function addModelPriceRow(initialModel = "") {
        const rows = document.querySelector(`#${settingsModalId} [data-price-rows="true"]`);
        if (!rows) return;
        const toggle = document.querySelector(`#${settingsModalId} [data-action="settings-toggle-model-list"]`);
        toggleSettingsModelList(toggle, true);
        const row = document.createElement("div");
        row.className = "codex-usage-hud-price-row";
        row.dataset.priceRow = "true";
        row.innerHTML = `
          <input data-price-field="model" value="${escapeHtml(initialModel)}" aria-label="模型">
          <input data-price-field="input" type="number" min="0" step="0.000001" value="0" aria-label="输入单价">
          <input data-price-field="cached_input" type="number" min="0" step="0.000001" value="0" aria-label="缓存读取单价">
          <input data-price-field="cache_write" type="number" min="0" step="0.000001" value="0" aria-label="缓存写入单价">
          <input data-price-field="output" type="number" min="0" step="0.000001" value="0" aria-label="输出单价">
          <input class="codex-usage-hud-price-advanced" data-price-field="provider" value="" aria-label="渠道">
          <input class="codex-usage-hud-price-advanced" data-price-field="base_url" value="" aria-label="Base URL">
        `;
        rows.appendChild(row);
        markSettingsProviderDirty();
        const target = initialModel ? row.querySelector('[data-price-field="input"]') : row.querySelector("input");
        target?.focus?.();
      }

      function openSettingsDiscardConfirm() {
        const dialog = settingsDialogRoot();
        if (!dialog) return;
        closeSettingsConfirm();
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.innerHTML = `
          <div class="codex-usage-hud-settings-confirm-card" role="alertdialog" aria-modal="true" aria-label="放弃待应用的模型单价修改">
            <div class="codex-usage-hud-settings-confirm-kicker">未保存修改</div>
            <div class="codex-usage-hud-settings-confirm-title">关闭设置并放弃修改？</div>
            <div class="codex-usage-hud-settings-confirm-body">${settingsDirtyProviders.size} 个 Provider 仍有待应用的模型单价修改。</div>
            <div class="codex-usage-hud-settings-confirm-actions">
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-discard-cancel" data-variant="ghost">继续编辑</button>
              <button type="button" class="codex-usage-hud-settings-action" data-action="settings-discard-confirm" data-primary="true">放弃修改</button>
            </div>
          </div>
        `;
        dialog.appendChild(layer);
      }

      function closeSettingsModal({ force = false } = {}) {
        const modal = document.getElementById(settingsModalId);
        if (!modal) return;
        captureSettingsProviderForm();
        if (!force && settingsDirtyProviders.size) {
          openSettingsDiscardConfirm();
          return;
        }
        closeCodexCliDialog();
        closeSessionTransferDialog();
        closeSettingsConfirm();
        clearSettingsRestartPrompt();
        if (settingsActiveTab === "backgroundUsage") {
          captureBackgroundUsageScrollPositions();
          clearBackgroundUsageRequestTimeout("query");
          clearBackgroundUsageRequestTimeout("detail");
        }
        modal.hidden = true;
        sessionCleanupState.composingSearch = null;
        sessionCleanupState.refreshAfterComposition = false;
        writeSettingsUiState(false, settingsActiveTab);
        // Rebuilt on the next open. Release large hidden tables/forms now,
        // after their draft and scroll state have been captured above.
        modal.querySelector(".codex-usage-hud-settings-body")?.replaceChildren();
        ensureRestReminderCountdownTicker();
        stopSessionCleanupElapsedTicker();
        stopSessionCleanupSearchTimer();
        sessionCleanupState.sessionIndexRefreshing = false;
        detachSessionIndexUi();
        sessionCleanupState.sessionIndexControlRequestId = "";
        resetSessionCleanupPendingRequests();
        settingsProviderDraft = null;
        settingsDirtyProviders.clear();
        codexProviderDrafts.clear();
        codexProviderDirty.clear();
        syncCodexCliQuickLaunchMenu();
      }

      function applySettingsPayload(root, payload) {
        themeDomain.apply(root, payload || {});
        renderUpdateButtons(root, payload || {});
        applySettingsCommandStatus(payload || {});
        reconcileDefaultProviderSwitch(payload || {});
        // 设置域 payload 是单价的权威来源。命令状态可能因为快照刷新被提前清空
        // （status 一旦丢了，提交就不会再触发重绘），所以这里按 payload 本身对账，
        // 保证任何后台写入都会反映到单价表上。
        syncSettingsProviderDraftFromPayload();
        const detectedModels = document.querySelector(`#${settingsModalId} [data-detected-price-models="true"]`);
        const provider = settingsProviderDraft?.activeProvider || "";
        const providerSettings = settingsProviderDraft?.providers?.[provider]?.settings;
        if (detectedModels && providerSettings) {
          const html = detectedPriceModelsHtml(providerSettings, provider);
          if (detectedModels.innerHTML !== html) detectedModels.innerHTML = html;
        }
        root?.querySelectorAll('[data-missing-price-provider]').forEach((badge) => {
          const badgeProvider = badge.dataset.missingPriceProvider;
          const entry = settingsProviderDraft?.providers?.[badgeProvider];
          const count = entry ? unknownPriceModels(entry.settings, badgeProvider).length : 0;
          badge.hidden = !count;
          const text = `缺价 ${count}`;
          if (badge.textContent !== text) badge.textContent = text;
        });
        restReminderDomain.apply(root, payload || {});
        refreshComposerBadgeState(root);
        syncPricingUnreadIndicators(root);
        syncCodexCliQuickLaunchMenu();
      }

      function codexCliQuickLaunchMenuProviders(settings = hudSettingsFromPayload()) {
        const modal = document.getElementById(settingsModalId);
        const useDraft = !!settingsProviderDraft && !!modal && !modal.hidden;
        const available = useDraft
          ? settingsProviderDraft.order
          : settingsProviderNames(settings);
        const configured = useDraft
          ? Array.from(settingsProviderDraft.quickLaunchProviders || [])
          : (Array.isArray(settings.quick_launch_providers) ? settings.quick_launch_providers : []);
        const allowed = new Set(available.map((provider) => String(provider || "").trim().toLowerCase()).filter(Boolean));
        const seen = new Set();
        return configured
          .map((provider) => String(provider || "").trim().toLowerCase())
          .filter((provider) => provider && allowed.has(provider) && !seen.has(provider) && seen.add(provider));
      }

      function codexDesktopApplicationMenu() {
        return Array.from(document.querySelectorAll('[role="menubar"]')).find((node) => (
          !node.closest?.(`#${rootId}`)
          && node.querySelector?.('button[id^="application-menu-trigger-"], [role="menuitem"][aria-haspopup="menu"]')
        )) || null;
      }

      function ensureCodexCliQuickLaunchMenuStyle() {
        const styleId = "codex-usage-hud-codex-cli-menu-style";
        if (document.getElementById(styleId) || !document.head) return;
        const style = document.createElement("style");
        style.id = styleId;
        style.textContent = `
          [data-codex-usage-hud-cli-menu-surface="true"] {
            position: fixed;
            z-index: 2147483000;
            min-width: 190px;
            max-width: min(300px, calc(100vw - 12px));
            padding: 4px;
            border: 1px solid color-mix(in srgb, var(--border-subtle, #47505c) 80%, transparent);
            border-radius: 8px;
            background: var(--surface-elevated, #20252d);
            color: var(--text-primary, #f2f4f7);
            box-shadow: 0 14px 34px rgba(0, 0, 0, .36);
            pointer-events: auto;
            -webkit-app-region: no-drag;
          }
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitem"],
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitemcheckbox"] {
            width: 100%;
            min-height: 30px;
            display: flex;
            align-items: center;
            gap: 10px;
            box-sizing: border-box;
            padding: 5px 10px;
            border: 0;
            border-radius: 5px;
            background: transparent;
            color: inherit;
            font: inherit;
            text-align: left;
            cursor: pointer;
            pointer-events: auto;
            -webkit-app-region: no-drag;
          }
          [data-codex-usage-hud-cli-provider-row="true"] {
            display: grid;
            grid-template-columns: minmax(0, 1fr) auto;
            align-items: center;
            gap: 2px;
          }
          [data-codex-usage-hud-cli-provider-row="true"] [data-codex-usage-hud-cli-provider="true"] {
            min-width: 0;
          }
          [data-codex-usage-hud-cli-provider-workdirs="true"] {
            min-width: 0;
            min-height: 30px;
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 5px 8px;
            border: 0;
            border-radius: 5px;
            background: transparent;
            color: var(--text-tertiary, #a9b2bf);
            font: 600 11px/1 system-ui, sans-serif;
            cursor: pointer;
            pointer-events: auto;
            -webkit-app-region: no-drag;
          }
          [data-codex-usage-hud-cli-provider-workdirs="true"]:hover,
          [data-codex-usage-hud-cli-provider-workdirs="true"]:focus-visible {
            outline: none;
            background: var(--surface-hover, rgba(255, 255, 255, .1));
            color: inherit;
          }
          [data-codex-usage-hud-cli-workdir-surface="true"] {
            min-width: 250px;
            max-width: min(360px, calc(100vw - 12px));
          }
          [data-codex-usage-hud-cli-workdir="true"] {
            align-items: center;
          }
          [data-codex-usage-hud-cli-workdir="true"] > span:first-child {
            min-width: 0;
            display: grid;
            gap: 2px;
            flex: 1 1 auto;
          }
          [data-codex-usage-hud-cli-workdir="true"] strong,
          [data-codex-usage-hud-cli-workdir="true"] small {
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }
          [data-codex-usage-hud-cli-workdir="true"] strong {
            font: 600 12px/1.25 system-ui, sans-serif;
          }
          [data-codex-usage-hud-cli-workdir="true"] small {
            color: var(--text-tertiary, #a9b2bf);
            font: 400 10px/1.25 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
          }
          [data-codex-usage-hud-cli-workdir="true"][data-default="true"] {
            background: color-mix(in srgb, var(--accent, #7aa2ff) 16%, transparent);
            box-shadow: inset 2px 0 0 var(--accent, #7aa2ff);
          }
          [data-codex-usage-hud-cli-workdir-default="true"] {
            flex: 0 0 auto;
            padding: 2px 5px;
            border-radius: 4px;
            color: var(--accent, #7aa2ff);
            background: color-mix(in srgb, var(--accent, #7aa2ff) 13%, transparent);
            font: 700 10px/1 system-ui, sans-serif;
          }
          [data-codex-usage-hud-cli-menu-toggle="true"] {
            pointer-events: auto;
            -webkit-app-region: no-drag;
          }
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitem"]:hover,
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitem"]:focus-visible,
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitemcheckbox"]:hover,
          [data-codex-usage-hud-cli-menu-surface="true"] [role="menuitemcheckbox"]:focus-visible {
            outline: none;
            background: var(--surface-hover, rgba(255, 255, 255, .1));
          }
          [data-codex-usage-hud-cli-menu-surface="true"] [data-codex-usage-hud-cli-provider="true"]::before {
            content: ">_";
            color: var(--text-tertiary, #a9b2bf);
            font: 700 11px Consolas, "Cascadia Mono", ui-monospace, monospace;
          }
          [data-codex-cli-quick-launch="true"] {
            position: fixed;
            inset: 0;
            z-index: 2147483100;
            display: grid;
            place-items: center;
            padding: 16px;
            background: rgba(8, 11, 16, .42);
            backdrop-filter: blur(3px);
            animation: codexUsageHudCliQuickFade 140ms ease-out both;
          }
          .codex-usage-hud-cli-quick-surface {
            width: min(390px, calc(100vw - 32px));
            box-sizing: border-box;
            padding: 16px;
            border: 1px solid color-mix(in srgb, var(--border-subtle, #47505c) 72%, transparent);
            border-radius: 12px;
            background: color-mix(in srgb, var(--surface-elevated, #20252d) 96%, #111722);
            color: var(--text-primary, #f2f4f7);
            box-shadow: 0 22px 60px rgba(0, 0, 0, .42);
            animation: codexUsageHudCliQuickRise 180ms cubic-bezier(.2, .8, .2, 1) both;
          }
          .codex-usage-hud-cli-quick-head {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
          }
          .codex-usage-hud-cli-quick-head > div {
            display: flex;
            align-items: baseline;
            gap: 9px;
            min-width: 0;
          }
          .codex-usage-hud-cli-quick-head span {
            color: var(--text-tertiary, #a9b2bf);
            font: 700 10px/1 Consolas, "Cascadia Mono", ui-monospace, monospace;
            letter-spacing: .14em;
          }
          .codex-usage-hud-cli-quick-head strong {
            overflow: hidden;
            font: 650 12px/1.2 system-ui, sans-serif;
            text-overflow: ellipsis;
            white-space: nowrap;
          }
          .codex-usage-hud-cli-quick-head button {
            width: 26px;
            height: 26px;
            padding: 0;
            border: 0;
            border-radius: 6px;
            background: transparent;
            color: var(--text-tertiary, #a9b2bf);
            font: 400 19px/1 system-ui, sans-serif;
            cursor: pointer;
          }
          .codex-usage-hud-cli-quick-head button:hover { background: rgba(255, 255, 255, .08); }
          .codex-usage-hud-cli-quick-title {
            margin-top: 16px;
            font: 650 16px/1.35 system-ui, sans-serif;
          }
          .codex-usage-hud-cli-quick-body {
            margin-top: 7px;
            color: var(--text-secondary, #c7ced8);
            font: 400 12px/1.55 system-ui, sans-serif;
          }
          .codex-usage-hud-cli-quick-track {
            height: 3px;
            margin-top: 16px;
            overflow: hidden;
            border-radius: 999px;
            background: rgba(255, 255, 255, .09);
          }
          .codex-usage-hud-cli-quick-track span {
            display: block;
            width: 42%;
            height: 100%;
            border-radius: inherit;
            background: var(--accent, #7aa2ff);
            animation: codexUsageHudCliQuickProgress 1.15s ease-in-out infinite;
          }
          .codex-usage-hud-cli-quick-actions {
            display: flex;
            justify-content: flex-end;
            gap: 8px;
            margin-top: 16px;
          }
          .codex-usage-hud-cli-quick-actions button {
            min-height: 30px;
            padding: 5px 12px;
            border: 1px solid rgba(255, 255, 255, .12);
            border-radius: 7px;
            background: transparent;
            color: inherit;
            font: 600 12px/1 system-ui, sans-serif;
            cursor: pointer;
          }
          .codex-usage-hud-cli-quick-actions button:hover { background: rgba(255, 255, 255, .08); }
          .codex-usage-hud-cli-quick-actions button[data-primary="true"] {
            border-color: color-mix(in srgb, var(--accent, #7aa2ff) 65%, transparent);
            background: color-mix(in srgb, var(--accent, #7aa2ff) 18%, transparent);
          }
          @keyframes codexUsageHudCliQuickFade { from { opacity: 0; } to { opacity: 1; } }
          @keyframes codexUsageHudCliQuickRise {
            from { opacity: 0; transform: translateY(7px) scale(.985); }
            to { opacity: 1; transform: translateY(0) scale(1); }
          }
          @keyframes codexUsageHudCliQuickProgress {
            0% { transform: translateX(-115%); }
            55%, 100% { transform: translateX(260%); }
          }
          .codex-usage-hud-cli-provider-label {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            max-width: 260px;
            cursor: pointer;
            user-select: none;
            opacity: .78;
          }
          .codex-usage-hud-cli-provider-label:empty { display: none; }
          .codex-usage-hud-cli-provider-label::before {
            content: "";
            flex: 0 0 auto;
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: color-mix(in srgb, currentColor 55%, transparent);
          }
          .codex-usage-hud-cli-provider-label[data-gateway="true"] {
            opacity: .9;
          }
          .codex-usage-hud-cli-provider-label[data-gateway="true"]::before {
            content: "代理";
            width: auto;
            height: auto;
            padding: 2px 6px;
            border: 1px solid color-mix(in srgb, var(--status-success, #3fb68b) 45%, transparent);
            border-radius: 999px;
            color: var(--status-success, #3fb68b);
            background: color-mix(in srgb, var(--status-success, #3fb68b) 15%, transparent);
            font: 700 10px/1.1 system-ui, sans-serif;
            letter-spacing: .04em;
          }
          .codex-usage-hud-cli-provider-name {
            min-width: 0;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }
          .codex-usage-hud-cli-provider-suffix {
            flex: 0 0 auto;
            padding: 1px 5px;
            border-radius: 4px;
            color: var(--text-tertiary, #a9b2bf);
            background: rgba(255, 255, 255, .07);
            font: 600 10px/1.2 system-ui, sans-serif;
          }
          .codex-usage-hud-cli-provider-label::after {
            content: "▾";
            flex: 0 0 auto;
            color: var(--text-tertiary, #a9b2bf);
            font: 700 10px/1 system-ui, sans-serif;
          }
          .codex-usage-hud-cli-provider-label:hover,
          .codex-usage-hud-cli-provider-label:focus-visible {
            outline: none;
            opacity: 1;
            background: var(--surface-hover, rgba(255, 255, 255, .1));
          }
          .codex-usage-hud-cli-provider-label[data-mismatch="true"] {
            color: var(--status-warning, #e2a23a);
            opacity: 1;
          }
          .codex-usage-hud-cli-provider-label[data-mismatch="true"]::before {
            background: var(--status-warning, #e2a23a);
          }
          .codex-usage-hud-cli-provider-label[data-gateway="true"][data-mismatch="true"]::before {
            border-color: color-mix(in srgb, var(--status-warning, #e2a23a) 45%, transparent);
            color: var(--status-warning, #e2a23a);
            background: color-mix(in srgb, var(--status-warning, #e2a23a) 15%, transparent);
          }
          .codex-usage-hud-cli-provider-label[data-switching="true"]::before {
            background: var(--accent, #7aa2ff);
            animation: codexUsageHudProviderSwitchPulse .7s ease-in-out infinite alternate;
          }
          .codex-usage-hud-cli-provider-label[data-gateway="true"][data-switching="true"]::before {
            color: var(--accent, #7aa2ff);
            border-color: color-mix(in srgb, var(--accent, #7aa2ff) 45%, transparent);
            background: color-mix(in srgb, var(--accent, #7aa2ff) 15%, transparent);
            animation: codexUsageHudProviderGatewayPulse .7s ease-in-out infinite alternate;
          }
          @keyframes codexUsageHudProviderSwitchPulse {
            from { opacity: .35; transform: scale(.75); }
            to { opacity: 1; transform: scale(1.15); }
          }
          @keyframes codexUsageHudProviderGatewayPulse {
            from { opacity: .45; }
            to { opacity: 1; }
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [data-codex-usage-hud-provider-gateway-toggle="true"] {
            min-height: 42px;
            justify-content: space-between;
            gap: 14px;
          }
          .codex-usage-hud-provider-gateway-copy {
            display: grid;
            gap: 3px;
            min-width: 0;
          }
          .codex-usage-hud-provider-gateway-copy strong {
            font: 650 12px/1.2 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-gateway-copy small {
            color: var(--text-tertiary, #a9b2bf);
            font: 400 11px/1.2 system-ui, sans-serif;
          }
          [data-codex-usage-hud-provider-gateway-toggle="true"][aria-checked="true"] .codex-usage-hud-provider-gateway-copy small {
            color: var(--status-success, #3fb68b);
          }
          .codex-usage-hud-provider-gateway-track {
            position: relative;
            flex: 0 0 auto;
            width: 30px;
            height: 17px;
            border-radius: 999px;
            background: rgba(255, 255, 255, .16);
            transition: background .15s ease;
          }
          .codex-usage-hud-provider-gateway-track::after {
            content: "";
            position: absolute;
            top: 2px;
            left: 2px;
            width: 13px;
            height: 13px;
            border-radius: 50%;
            background: #fff;
            box-shadow: 0 1px 3px rgba(0, 0, 0, .35);
            transition: transform .15s ease;
          }
          [data-codex-usage-hud-provider-gateway-toggle="true"][aria-checked="true"] .codex-usage-hud-provider-gateway-track {
            background: var(--status-success, #3fb68b);
          }
          [data-codex-usage-hud-provider-gateway-toggle="true"][aria-checked="true"] .codex-usage-hud-provider-gateway-track::after {
            transform: translateX(13px);
          }
          .codex-usage-hud-provider-switch-divider {
            height: 1px;
            margin: 4px 6px;
            background: color-mix(in srgb, var(--border-subtle, #47505c) 70%, transparent);
          }
          .codex-usage-hud-provider-gateway-field {
            margin-top: 12px;
          }
          .codex-usage-hud-provider-gateway-field label {
            display: grid;
            gap: 6px;
            color: var(--text-secondary, #c7ced8);
            font: 600 12px/1.3 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-gateway-field select {
            min-height: 30px;
            padding: 4px 8px;
            border: 1px solid rgba(255, 255, 255, .14);
            border-radius: 7px;
            background: rgba(255, 255, 255, .05);
            color: inherit;
            font: 400 12px/1.3 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-gateway-note {
            margin: 10px 0 0;
            color: var(--text-tertiary, #a9b2bf);
            font: 400 11px/1.5 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-gateway-status {
            margin-top: 10px;
            color: var(--text-secondary, #c7ced8);
            font: 400 12px/1.5 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-gateway-status[data-kind="error"] {
            color: var(--status-error, #ff8a8a);
          }
          [data-codex-provider-gateway-layer="true"][data-busy="true"] button {
            opacity: .55;
            cursor: wait;
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [role="menuitem"] {
            min-height: 32px;
            justify-content: space-between;
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [role="menuitem"] small {
            flex: 0 0 auto;
            padding: 2px 6px;
            border-radius: 4px;
            color: var(--text-tertiary, #a9b2bf);
            background: rgba(255, 255, 255, .07);
            font: 700 10px/1 system-ui, sans-serif;
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [role="menuitem"][data-current="true"] {
            color: var(--accent, #7aa2ff);
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [role="menuitem"][data-current="true"] small {
            color: var(--accent, #7aa2ff);
            background: color-mix(in srgb, var(--accent, #7aa2ff) 14%, transparent);
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [role="menuitem"][data-active="true"] small {
            color: var(--status-warning, #e2a23a);
            background: color-mix(in srgb, var(--status-warning, #e2a23a) 13%, transparent);
          }
          [data-codex-provider-migrate-layer="true"],
          [data-codex-provider-gateway-layer="true"],
          [data-codex-provider-switch-feedback="true"] {
            position: fixed;
            inset: 0;
            z-index: 2147483100;
            display: grid;
            place-items: center;
            padding: 16px;
            background: rgba(8, 11, 16, .42);
            backdrop-filter: blur(3px);
            animation: codexUsageHudCliQuickFade 140ms ease-out both;
          }
          .codex-usage-hud-provider-migrate-surface {
            width: min(400px, calc(100vw - 32px));
            box-sizing: border-box;
            padding: 16px;
            border: 1px solid color-mix(in srgb, var(--border-subtle, #47505c) 72%, transparent);
            border-radius: 12px;
            background: color-mix(in srgb, var(--surface-elevated, #20252d) 96%, #111722);
            color: var(--text-primary, #f2f4f7);
            box-shadow: 0 22px 60px rgba(0, 0, 0, .42);
            animation: codexUsageHudCliQuickRise 180ms cubic-bezier(.2, .8, .2, 1) both;
          }
          [data-codex-background-model-failure="true"] {
            position: fixed;
            z-index: 2147483100;
            right: 16px;
            bottom: 72px;
            overflow-wrap: anywhere;
          }
          .codex-usage-hud-provider-migrate-head {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
          }
          .codex-usage-hud-provider-migrate-head strong {
            overflow: hidden;
            font: 650 14px/1.3 system-ui, sans-serif;
            text-overflow: ellipsis;
          }
          .codex-usage-hud-provider-migrate-head button {
            width: 26px;
            height: 26px;
            padding: 0;
            border: 0;
            border-radius: 6px;
            background: transparent;
            color: var(--text-tertiary, #a9b2bf);
            font: 400 19px/1 system-ui, sans-serif;
            cursor: pointer;
          }
          .codex-usage-hud-provider-migrate-head button:hover { background: rgba(255, 255, 255, .08); }
          .codex-usage-hud-provider-migrate-body {
            margin-top: 10px;
            color: var(--text-secondary, #c7ced8);
            font: 400 12px/1.6 system-ui, sans-serif;
          }
          .codex-usage-hud-provider-migrate-actions {
            display: flex;
            justify-content: flex-end;
            gap: 8px;
            margin-top: 16px;
          }
          .codex-usage-hud-provider-migrate-actions button {
            min-height: 30px;
            padding: 5px 12px;
            border: 1px solid rgba(255, 255, 255, .12);
            border-radius: 7px;
            background: transparent;
            color: inherit;
            font: 600 12px/1 system-ui, sans-serif;
            cursor: pointer;
          }
          .codex-usage-hud-provider-migrate-actions button:hover { background: rgba(255, 255, 255, .08); }
          .codex-usage-hud-provider-migrate-actions button[data-primary="true"] {
            border-color: color-mix(in srgb, var(--accent, #7aa2ff) 65%, transparent);
            background: color-mix(in srgb, var(--accent, #7aa2ff) 18%, transparent);
          }
          .codex-usage-hud-privacy-surface {
            width: min(470px, calc(100vw - 32px));
            max-height: calc(100vh - 32px);
            overflow: auto;
            padding: 22px;
            border-radius: 16px;
            font: 400 13px/1.5 system-ui, sans-serif;
          }
          .codex-usage-hud-privacy-surface .codex-usage-hud-provider-migrate-head strong {
            font: 680 20px/1.3 system-ui, sans-serif;
          }
          .codex-usage-hud-privacy-intro {
            margin: 7px 0 18px;
            color: var(--text-secondary, #c7ced8);
          }
          .codex-usage-hud-privacy-main {
            padding: 13px 14px;
            border-radius: 11px;
            border: 1px solid color-mix(in srgb, var(--border-subtle, #47505c) 74%, transparent);
            background: color-mix(in srgb, var(--text-primary, #f2f4f7) 5%, transparent);
          }
          .codex-usage-hud-privacy-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            min-height: 40px;
          }
          .codex-usage-hud-privacy-row strong { font-weight: 650; }
          .codex-usage-hud-privacy-row small,
          .codex-usage-hud-privacy-state,
          .codex-usage-hud-privacy-section p {
            display: block;
            color: var(--text-secondary, #c7ced8);
            font: 400 12px/1.55 system-ui, sans-serif;
          }
          .codex-usage-hud-privacy-state { margin-top: 2px; }
          .codex-usage-hud-privacy-main[data-enabled="true"] .codex-usage-hud-privacy-state {
            color: var(--status-success, #5cdbad);
          }
          .codex-usage-hud-privacy-surface button.codex-usage-hud-privacy-switch {
            --switch-width: 36px;
            --switch-height: 22px;
            --switch-thumb: 16px;
            appearance: none;
            position: relative;
            display: block;
            flex: 0 0 var(--switch-width);
            width: var(--switch-width);
            height: var(--switch-height);
            min-height: 0;
            padding: 0;
            border: 0;
            border-radius: 100px;
            background: #626c7a;
            cursor: pointer;
            transition: background 160ms ease;
          }
          .codex-usage-hud-privacy-surface button[data-privacy-master] {
            --switch-width: 52px;
            --switch-height: 30px;
            --switch-thumb: 24px;
          }
          .codex-usage-hud-privacy-switch::after {
            content: "";
            position: absolute;
            top: 3px;
            left: 3px;
            width: var(--switch-thumb);
            height: var(--switch-thumb);
            border-radius: 50%;
            background: #fff;
            box-shadow: 0 1px 4px rgba(0, 0, 0, .23);
            transition: transform 160ms ease;
          }
          .codex-usage-hud-privacy-surface button.codex-usage-hud-privacy-switch[aria-checked="true"] {
            background: #208965;
          }
          .codex-usage-hud-privacy-switch[aria-checked="true"]::after {
            transform: translateX(calc(var(--switch-width) - var(--switch-thumb) - 6px));
          }
          .codex-usage-hud-privacy-switch:focus-visible,
          .codex-usage-hud-privacy-section summary:focus-visible {
            outline: 2px solid var(--accent, #7aa2ff);
            outline-offset: 4px;
          }
          .codex-usage-hud-privacy-surface button:disabled {
            cursor: default;
            opacity: .55;
          }
          .codex-usage-hud-privacy-surface textarea,
          .codex-usage-hud-privacy-surface pre {
            box-sizing: border-box;
            width: 100%;
            padding: 8px 10px;
            margin: 4px 0;
            border: 1px solid var(--border-subtle, #47505c);
            border-radius: 7px;
            background: color-mix(in srgb, var(--surface-elevated, #20252d) 82%, #080b10);
            color: var(--text-primary, #f2f4f7);
            font: inherit;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
          }
          .codex-usage-hud-privacy-surface textarea { resize: vertical; }
          .codex-usage-hud-privacy-surface pre { max-height: 120px; overflow: auto; }
          .codex-usage-hud-privacy-section {
            border-bottom: 1px solid color-mix(in srgb, var(--border-subtle, #47505c) 70%, transparent);
          }
          .codex-usage-hud-privacy-section summary {
            padding: 12px 1px;
            cursor: pointer;
            font-weight: 600;
          }
          .codex-usage-hud-privacy-section summary::marker { color: var(--text-secondary, #c7ced8); }
          .codex-usage-hud-privacy-section > div { padding: 0 2px 12px; }
          .codex-usage-hud-privacy-section p { margin: 4px 0 7px; }
          .codex-usage-hud-privacy-section [data-kind="error"] { color: var(--status-error, #ff8a8a); }
          .codex-usage-hud-privacy-surface .codex-usage-hud-provider-migrate-actions { margin-top: 9px; }
          @media (prefers-reduced-motion: reduce) {
            .codex-usage-hud-privacy-surface button.codex-usage-hud-privacy-switch,
            .codex-usage-hud-privacy-switch::after { transition: none; }
          }
          [data-codex-usage-hud-provider-switch-surface="true"] [data-codex-provider-privacy="true"][data-enabled="true"] small {
            color: var(--status-success, #5cdbad);
          }
          .codex-usage-hud-provider-migrate-spinner {
            display: inline-block;
            width: 11px;
            height: 11px;
            margin-right: 5px;
            border: 2px solid color-mix(in srgb, var(--accent, #7aa2ff) 30%, transparent);
            border-top-color: var(--accent, #7aa2ff);
            border-radius: 50%;
            vertical-align: -1px;
            animation: codexUsageHudProviderMigrateSpin .7s linear infinite;
          }
          @keyframes codexUsageHudProviderMigrateSpin { to { transform: rotate(360deg); } }
          @media (prefers-reduced-motion: reduce) {
            [data-codex-cli-quick-launch="true"],
            .codex-usage-hud-cli-quick-surface,
            .codex-usage-hud-cli-quick-track span,
            [data-codex-provider-migrate-layer="true"],
            [data-codex-provider-gateway-layer="true"],
            [data-codex-provider-switch-feedback="true"],
            .codex-usage-hud-provider-migrate-surface,
            .codex-usage-hud-provider-migrate-spinner,
            .codex-usage-hud-cli-provider-label[data-switching="true"]::before,
            .codex-usage-hud-cli-provider-label[data-gateway="true"][data-switching="true"]::before { animation: none; }
            .codex-usage-hud-provider-gateway-track,
            .codex-usage-hud-provider-gateway-track::after { transition: none; }
          }
        `;
        document.head.appendChild(style);
      }

      function closeCodexCliQuickLaunchMenu() {
        codexCliQuickLaunchMenuState.open = false;
        if (codexCliQuickLaunchMenuState.toggle) {
          codexCliQuickLaunchMenuState.toggle.setAttribute("aria-expanded", "false");
          codexCliQuickLaunchMenuState.toggle.dataset.state = "closed";
        }
        codexCliQuickLaunchMenuState.surface?.remove();
        codexCliQuickLaunchMenuState.surface = null;
        codexCliQuickLaunchMenuState.workdirSurface?.remove();
        codexCliQuickLaunchMenuState.workdirSurface = null;
        codexCliQuickLaunchMenuState.workdirProvider = "";
        codexCliQuickLaunchMenuState.workdirToggle = null;
        codexCliQuickLaunchMenuState.workdirExpanded = false;
      }

      function closeCodexCliQuickLaunchWorkdirMenu() {
        codexCliQuickLaunchMenuState.workdirSurface?.remove();
        codexCliQuickLaunchMenuState.workdirSurface = null;
        codexCliQuickLaunchMenuState.workdirProvider = "";
        codexCliQuickLaunchMenuState.workdirToggle = null;
        codexCliQuickLaunchMenuState.workdirExpanded = false;
      }

      function codexCliWorkdirMenuItemHtml(provider, item, index) {
        const path = String(item?.path || "");
        const label = String(item?.label || codexCliWorkdirRecentLabel(path));
        const defaultState = codexCliDefaultWorkdir(provider);
        const defaultWorkdir = !defaultState.noProject && !!defaultState.path
          && codexCliTransferWorkdirIdentity(defaultState.path) === codexCliTransferWorkdirIdentity(path);
        return `
          <button type="button" role="menuitem" tabindex="-1" data-codex-usage-hud-cli-workdir="true" data-provider="${escapeHtml(provider)}" data-workdir="${escapeHtml(path)}" ${defaultWorkdir ? 'data-default="true"' : ""} title="${escapeHtml(path)}">
            <span><strong>${escapeHtml(label)}</strong><small>${escapeHtml(path)}</small></span>
            ${defaultWorkdir ? '<span data-codex-usage-hud-cli-workdir-default="true">默认</span>' : ""}
          </button>
        `;
      }

      function renderCodexCliQuickLaunchWorkdirMenu(provider, toggle, expanded = false) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider || !toggle?.isConnected) {
          closeCodexCliQuickLaunchWorkdirMenu();
          return;
        }
        let surface = codexCliQuickLaunchMenuState.workdirSurface;
        if (!surface?.isConnected) {
          surface = document.createElement("div");
          surface.dataset.codexUsageHudCliMenuSurface = "true";
          surface.dataset.codexUsageHudCliWorkdirSurface = "true";
          surface.setAttribute("role", "menu");
          document.body.appendChild(surface);
          codexCliQuickLaunchMenuState.workdirSurface = surface;
        }
        const recents = codexCliRecentWorkdirs(normalizedProvider);
        const visible = recents.slice(0, expanded ? 10 : 3);
        const defaultState = codexCliDefaultWorkdir(normalizedProvider);
        surface.setAttribute("aria-label", `${normalizedProvider} 工作目录`);
        surface.innerHTML = `
          <button type="button" role="menuitem" tabindex="-1" data-codex-usage-hud-cli-workdir="true" data-provider="${escapeHtml(normalizedProvider)}" data-no-project="true" ${defaultState.noProject ? 'data-default="true"' : ""}>
            <span><strong>不在项目中工作</strong><small>清除 Codex 项目上下文</small></span>
            ${defaultState.noProject ? '<span data-codex-usage-hud-cli-workdir-default="true">默认</span>' : ""}
          </button>
          ${visible.map((item, index) => codexCliWorkdirMenuItemHtml(normalizedProvider, item, index)).join("")}
          ${!expanded && recents.length > 3 ? `<button type="button" role="menuitem" tabindex="-1" data-codex-usage-hud-cli-workdir-more="true" data-provider="${escapeHtml(normalizedProvider)}">更多...</button>` : ""}
        `;
        const rect = toggle.getBoundingClientRect();
        const width = Math.min(360, Math.max(250, surface.scrollWidth || 250));
        const rightAligned = rect.right + 4 + width > innerWidth - 6;
        const left = rightAligned ? rect.left - width - 4 : rect.right + 4;
        surface.style.left = `${Math.round(Math.max(6, Math.min(left, innerWidth - width - 6)))}px`;
        surface.style.top = `${Math.round(Math.max(6, Math.min(rect.top, innerHeight - 8)))}px`;
        surface.style.maxHeight = `${Math.max(120, innerHeight - 16)}px`;
        surface.style.overflowY = "auto";
        surface.hidden = false;
        codexCliQuickLaunchMenuState.workdirProvider = normalizedProvider;
        codexCliQuickLaunchMenuState.workdirToggle = toggle;
        codexCliQuickLaunchMenuState.workdirExpanded = expanded;
      }

      function toggleCodexCliQuickLaunchWorkdirMenu(provider, toggle) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (
          codexCliQuickLaunchMenuState.workdirSurface?.isConnected
          && codexCliQuickLaunchMenuState.workdirProvider === normalizedProvider
          && codexCliQuickLaunchMenuState.workdirToggle === toggle
        ) {
          closeCodexCliQuickLaunchWorkdirMenu();
          return;
        }
        closeCodexCliQuickLaunchWorkdirMenu();
        renderCodexCliQuickLaunchWorkdirMenu(normalizedProvider, toggle, false);
      }

      function renderCodexCliQuickLaunchMenu() {
        const toggle = codexCliQuickLaunchMenuState.toggle;
        const providers = codexCliQuickLaunchMenuState.providers;
        if (!toggle?.isConnected || !providers.length) {
          closeCodexCliQuickLaunchMenu();
          return;
        }
        let surface = codexCliQuickLaunchMenuState.surface;
        if (!surface?.isConnected) {
          surface = document.createElement("div");
          surface.dataset.codexUsageHudCliMenuSurface = "true";
          surface.setAttribute("role", "menu");
          surface.setAttribute("aria-label", "启动CLI Provider");
          document.body.appendChild(surface);
          codexCliQuickLaunchMenuState.surface = surface;
        }
        surface.innerHTML = providers.map((provider) => {
          const displayName = providerDisplayName(hudSettingsFromPayload(), provider);
          return `
          <div data-codex-usage-hud-cli-provider-row="true">
            <button type="button" role="menuitem" tabindex="-1" data-codex-usage-hud-cli-provider="true" data-provider="${escapeHtml(provider)}">${escapeHtml(displayName)}</button>
            <button type="button" tabindex="-1" data-codex-usage-hud-cli-provider-workdirs="true" data-provider="${escapeHtml(provider)}" aria-label="选择 ${escapeHtml(displayName)} 的工作目录">工作目录 <span aria-hidden="true">›</span></button>
          </div>
        `;
        }).join("");
        const rect = toggle.getBoundingClientRect();
        const width = Math.min(300, Math.max(190, surface.scrollWidth || 190));
        const left = Math.max(6, Math.min(rect.left, innerWidth - width - 6));
        surface.style.left = `${Math.round(left)}px`;
        surface.style.top = `${Math.round(Math.min(innerHeight - 8, rect.bottom + 4))}px`;
        surface.style.maxHeight = `${Math.max(120, innerHeight - rect.bottom - 16)}px`;
        surface.style.overflowY = "auto";
        surface.hidden = false;
        codexCliQuickLaunchMenuState.open = true;
        toggle.setAttribute("aria-expanded", "true");
        toggle.dataset.state = "open";
      }

      function toggleCodexCliQuickLaunchMenu() {
        if (codexCliQuickLaunchMenuState.open) {
          closeCodexCliQuickLaunchMenu();
          return;
        }
        renderCodexCliQuickLaunchMenu();
      }

      function clearDefaultProviderSwitchFeedback() {
        const state = codexProviderSwitchMenuState;
        window.clearTimeout(state.loadingTimer);
        window.clearTimeout(state.timeoutTimer);
        state.loadingTimer = 0;
        state.timeoutTimer = 0;
        state.feedbackLayer?.remove();
        state.feedbackLayer = null;
      }

      function showDefaultProviderSwitchFeedback(message, failed = false, completed = false) {
        const state = codexProviderSwitchMenuState;
        state.feedbackLayer?.remove();
        const layer = document.createElement("div");
        layer.dataset.codexProviderSwitchFeedback = "true";
        layer.setAttribute("role", "dialog");
        layer.setAttribute("aria-modal", "true");
        const title = completed ? "已切换默认供应商" : failed ? "供应商切换未确认" : "正在切换默认供应商";
        layer.setAttribute("aria-label", title);
        layer.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-surface">
            <div class="codex-usage-hud-provider-migrate-head"><strong>${title}</strong></div>
            <div class="codex-usage-hud-provider-migrate-body" role="status">
              ${failed || completed ? "" : '<span class="codex-usage-hud-provider-migrate-spinner" aria-hidden="true"></span>'}
              ${escapeHtml(message)}
            </div>
            ${failed || completed ? '<div class="codex-usage-hud-provider-migrate-actions"><button type="button">关闭</button></div>' : ""}
          </div>`;
        if (failed || completed) layer.querySelector("button")?.addEventListener("click", clearDefaultProviderSwitchFeedback);
        document.body.appendChild(layer);
        state.feedbackLayer = layer;
      }

      function beginDefaultProviderSwitch({ provider, requestId, migration = null } = {}) {
        const normalized = String(provider || "").trim().toLowerCase();
        if (!normalized || !requestId || codexProviderSwitchMenuState.pendingRequestId) return false;
        clearDefaultProviderSwitchFeedback();
        codexProviderSwitchMenuState.pendingProvider = normalized;
        codexProviderSwitchMenuState.pendingRequestId = String(requestId || "");
        const gateway = hudSettingsFromPayload().provider_gateway;
        codexProviderSwitchMenuState.pendingGatewayDefault = gateway?.active
          ? String(gateway.default_provider || "").trim().toLowerCase() : null;
        codexProviderSwitchMenuState.migration = migration;
        codexProviderSwitchMenuState.loadingTimer = window.setTimeout(() => {
          showDefaultProviderSwitchFeedback(codexProviderSwitchMenuState.pendingGatewayDefault !== null
            ? `正在切换代理上游到「${providerDisplayName(hudSettingsFromPayload(), normalized)}」…`
            : `正在保存「${providerDisplayName(hudSettingsFromPayload(), normalized)}」为默认供应商…`);
        }, 350);
        codexProviderSwitchMenuState.timeoutTimer = window.setTimeout(() => {
          finishDefaultProviderSwitch({ requestId, ok: false, message:
            codexProviderSwitchMenuState.pendingGatewayDefault !== null
              ? "暂未收到代理路由切换结果，请关闭后查看菜单中的默认标记。"
              : "暂未收到切换结果。配置可能已保存，请关闭后查看菜单中的默认标记。" });
        }, 15000);
        syncCodexCliQuickLaunchMenu();
        return true;
      }

      function reconcileDefaultProviderSwitch(payload) {
        const state = codexProviderSwitchMenuState;
        const gateway = payload?.settings?.provider_gateway;
        // A later authoritative route snapshot can confirm a lost one-shot
        // command ack. An unchanged/stale route must never confirm a request.
        if (!state.pendingRequestId || state.pendingGatewayDefault == null
          || state.pendingGatewayDefault === state.pendingProvider
          || !gateway?.active) return;
        const provider = String(gateway.default_provider || "").trim().toLowerCase();
        if (provider === state.pendingProvider) {
          finishDefaultProviderSwitch({ requestId: state.pendingRequestId, provider });
        }
      }

      function finishDefaultProviderSwitch({ requestId = "", provider = "", ok = true, message = "" } = {}) {
        const expected = String(codexProviderSwitchMenuState.pendingRequestId || "");
        const received = String(requestId || "");
        if (!expected || expected !== received) return false;
        clearDefaultProviderSwitchFeedback();
        const settings = hudSettingsFromPayload();
        const confirmed = String(provider || "")
          .trim().toLowerCase();
        ok = ok && confirmed === codexProviderSwitchMenuState.pendingProvider;
        const migration = codexProviderSwitchMenuState.migration;
        if (ok) {
          settings.default_provider = confirmed;
          if (settings.provider_gateway?.active) settings.provider_gateway.default_provider = confirmed;
          if (settingsProviderDraft) settingsProviderDraft.appProvider = confirmed;
        }
        codexProviderSwitchMenuState.pendingProvider = "";
        codexProviderSwitchMenuState.pendingRequestId = "";
        codexProviderSwitchMenuState.pendingGatewayDefault = null;
        codexProviderSwitchMenuState.refreshPendingRequestId = "";
        codexProviderSwitchMenuState.migration = null;
        syncCodexCliQuickLaunchMenu();
        if (codexProviderSwitchMenuState.open) renderCodexProviderSwitchMenu();
        if (!ok) showDefaultProviderSwitchFeedback(message || "未能切换默认供应商，请稍后重试。", true);
        if (ok && migration && typeof migration === "object") {
          openCodexProviderMigrateDialog(migration);
        }
        completeCodexProviderMismatchSwitch(received, ok);
        return true;
      }

""" + DESKTOP_RPC + r"""      function desktopModelReasoningEffort(model, catalog, requested = "") {
        const info = catalog.find((item) => item.model === model || item.id === model);
        if (!info) return requested || "low";
        const supported = (info.supportedReasoningEfforts || []).map((item) => String(item.reasoningEffort || ""));
        return supported.includes(requested) ? requested : String(info.defaultReasoningEffort || supported[0] || "low");
      }

      async function syncDesktopProviderModels(manager, read, options, assertCurrent) {
        const configuration = options.modelConfiguration;
        const updates = Array.isArray(options.modelUpdates) ? options.modelUpdates : [];
        const globalChange = configuration && (configuration.customModel || configuration.restoredNativeModel);
        const activeUpdates = updates.filter((item) => item.customModel || item.preferenceChanged);
        if (!globalChange && !activeUpdates.length) return;
        const list = await manager.sendRequest("model/list", { includeHidden: true, cursor: null, limit: 100 });
        assertCurrent();
        const catalog = Array.isArray(list?.data) ? list.data : [];
        const nativeDefault = catalog.find((item) => item.isDefault)?.model || catalog[0]?.model || "";
        if (globalChange) {
          const model = String(configuration.model || nativeDefault);
          if (configuration.model && String(read.config?.model || "") !== configuration.model) {
            throw new Error("有效默认模型与保存结果不一致");
          }
          const requested = configuration.customModel && configuration.modelChanged
            ? "" : String(configuration.reasoningEffort || "");
          const effort = desktopModelReasoningEffort(model, catalog, requested);
          if (configuration.model && effort !== String(read.config?.model_reasoning_effort || "")) {
            assertCurrent();
            const saved = await manager.setDefaultModelConfig(model, effort, null);
            if (saved?.status === "okOverridden") throw new Error("当前配置层覆盖了供应商模型设置");
            assertCurrent();
            const confirmed = await manager.sendRequest("config/read", { includeLayers: false, cwd: null });
            if (String(confirmed.config?.model || "") !== model
              || String(confirmed.config?.model_reasoning_effort || "") !== effort) throw new Error("Desktop 未确认默认模型设置");
          }
        }
        const selection = modelPickerDomain.selectionContext();
        const threadId = String(selection?.conversationId || "");
        if (!threadId || !/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(threadId)) return;
        const candidates = globalChange ? [...activeUpdates, configuration] : activeUpdates;
        const current = await manager.sendRequest("thread/read", { threadId, includeTurns: false });
        assertCurrent();
        if (modelPickerDomain.selectionContext()?.conversationId !== threadId) return;
        const actualProvider = String(current?.thread?.modelProvider || "").trim().toLowerCase();
        const update = candidates.find((item) => String(item.providerId || "").toLowerCase() === actualProvider);
        if (!update) return;
        const model = String(update.model || nativeDefault);
        if (!model) throw new Error("未找到 Desktop 默认模型");
        const conversation = await manager.getConversation(threadId);
        assertCurrent();
        if (modelPickerDomain.selectionContext()?.conversationId !== threadId) return;
        if (conversation?.latestModel === model) return;
        const effort = desktopModelReasoningEffort(model, catalog, update.customModel ? "" : String(update.reasoningEffort || ""));
        const applied = await manager.updateThreadSettingsForNextTurn(threadId, { model, effort });
        if (applied === false) throw new Error("当前会话未确认模型更新");
        assertCurrent();
        const confirmed = await manager.getConversation(threadId);
        if (confirmed?.latestModel && confirmed.latestModel !== model) throw new Error("当前会话仍在使用旧模型");
      }

      async function refreshCodexProviderRuntime(provider = "", requestId = "", options = {}) {
        const generation = (refreshCodexProviderRuntime.generation || 0) + 1;
        refreshCodexProviderRuntime.generation = generation;
        const assertCurrent = () => {
          if (refreshCodexProviderRuntime.generation !== generation) throw new Error("配置刷新请求已被后续操作替代");
          if (requestId && codexProviderSwitchMenuState.pendingRequestId !== requestId) throw new Error("切换请求已结束");
        };
        const { manager, scope } = await resolveCodexProviderRuntime();
        const read = await manager.sendRequest("config/read", { includeLayers: false, cwd: null });
        assertCurrent();
        const actual = String(read?.config?.model_provider || "openai").trim().toLowerCase();
        if (provider && actual !== provider) throw new Error(`有效默认供应商仍为 ${actual}`);
        if (options.modelConfiguration || options.modelUpdates?.length) {
          await syncDesktopProviderModels(manager, read, options, assertCurrent);
        }
        // Refresh native config caches before clearing prewarm so any subsequent
        // prewarm reads the selected provider. Keep existing threads and drafts.
        await scope.queryClient.invalidateQueries({ queryKey: ["user-saved-config"] });
        assertCurrent();
        await manager.clearPrewarmedThreads();
        if (typeof modelPickerDomain !== "undefined") modelPickerDomain.apply();
      }

      function renderCodexProviderSwitchMenu() {
        const label = codexProviderSwitchMenuState.toggle;
        const settings = hudSettingsFromPayload();
        const providers = settingsProviderNames(settings);
        // 默认徽标基于 config.toml 顶层 model_provider（稳定值），而非会被
        // 活跃会话供应商观察覆盖的 app_provider。
        const appProvider = String(
          settings.default_provider
            || settings.app_provider
            || ""
        ).trim().toLowerCase();
        const activeSession = codexProviderSwitchSessionContext().provider;
        if (!label?.isConnected || !providers.length) {
          closeCodexProviderSwitchMenu();
          return;
        }
        codexProviderSwitchMenuState.providers = providers;
        let surface = codexProviderSwitchMenuState.surface;
        if (!surface?.isConnected) {
          surface = document.createElement("div");
          surface.dataset.codexUsageHudCliMenuSurface = "true";
          surface.dataset.codexUsageHudProviderSwitchSurface = "true";
          surface.setAttribute("role", "menu");
          surface.setAttribute("aria-label", "切换默认供应商");
          document.body.appendChild(surface);
          codexProviderSwitchMenuState.surface = surface;
        }
        const gatewayActive = !!settings.provider_gateway?.active;
        const gatewayRow = `
          <button type="button" role="menuitemcheckbox" tabindex="-1" aria-checked="${gatewayActive}" data-codex-usage-hud-provider-gateway-toggle="true" title="${gatewayActive ? "HUD 请求代理已开启，点击关闭" : "HUD 请求代理已关闭，点击开启"}">
            <span class="codex-usage-hud-provider-gateway-copy">
              <strong>HUD 请求代理</strong>
              <small>${gatewayActive ? "已开启 · HUD 统一转发" : "已关闭 · 直连供应商"}</small>
            </span>
            <span class="codex-usage-hud-provider-gateway-track" aria-hidden="true"></span>
          </button>
          <button type="button" role="menuitem" tabindex="-1" data-codex-provider-privacy="true"
            data-enabled="${gatewayActive && settings.provider_gateway?.privacy_masking?.enabled === true}"
            aria-haspopup="dialog">
            <span>出站文本脱敏</span>
            <small>${gatewayActive ? (settings.provider_gateway?.privacy_masking?.enabled ? "已开启" : "已关闭") : "需启用代理"}</small>
          </button>
          <div class="codex-usage-hud-provider-switch-divider" role="separator"></div>
        `;
        surface.innerHTML = gatewayRow + providers.map((provider) => {
          const name = providerDisplayName(settings, provider);
          const current = provider === appProvider;
          const isActive = provider === activeSession;
          const badge = isActive ? "当前会话" : current ? "默认" : "";
          return `
          <button type="button" role="menuitem" tabindex="-1" data-codex-usage-hud-provider-switch="true" data-provider="${escapeHtml(provider)}" ${current ? 'data-current="true"' : ""} ${isActive ? 'data-active="true"' : ""} title="${escapeHtml(isActive ? `当前会话正在使用 ${name}` : current ? `当前默认供应商：${name}` : `切换默认供应商到 ${name}`)}">
            <span>${escapeHtml(name)}</span>
            ${badge ? `<small>${escapeHtml(badge)}</small>` : ""}
          </button>
        `;
        }).join("");
        const rect = label.getBoundingClientRect();
        const width = Math.min(300, Math.max(190, surface.scrollWidth || 190));
        const left = Math.max(6, Math.min(rect.left, innerWidth - width - 6));
        surface.style.left = `${Math.round(left)}px`;
        surface.style.top = `${Math.round(Math.min(innerHeight - 8, rect.bottom + 4))}px`;
        surface.style.maxHeight = `${Math.max(120, innerHeight - rect.bottom - 16)}px`;
        surface.style.overflowY = "auto";
        surface.hidden = false;
        codexProviderSwitchMenuState.open = true;
        label.setAttribute("aria-expanded", "true");
        label.dataset.state = "open";
      }

      function closeCodexProviderSwitchMenu() {
        codexProviderSwitchMenuState.open = false;
        if (codexProviderSwitchMenuState.toggle) {
          codexProviderSwitchMenuState.toggle.setAttribute("aria-expanded", "false");
          codexProviderSwitchMenuState.toggle.dataset.state = "closed";
        }
        codexProviderSwitchMenuState.surface?.remove();
        codexProviderSwitchMenuState.surface = null;
        codexProviderSwitchMenuState.providers = [];
      }

      function toggleCodexProviderSwitchMenu() {
        const label = codexProviderSwitchMenuState.toggle;
        if (!label?.isConnected) return;
        if (codexProviderSwitchMenuState.surface?.isConnected) {
          closeCodexProviderSwitchMenu();
          return;
        }
        closeCodexCliQuickLaunchMenu();
        renderCodexProviderSwitchMenu();
      }

      function openCodexCliFromApplicationMenu(provider) {
        const normalizedProvider = String(provider || "").trim().toLowerCase();
        if (!normalizedProvider) return;
        const requestedWorkdir = codexCliState.requestedWorkdir;
        closeCodexCliQuickLaunchMenu();
        if (
          settingsDirtyProviders.has(normalizedProvider)
          || codexProviderDirty.has(normalizedProvider)
        ) {
          const modal = document.getElementById(settingsModalId);
          const resetProviderDraft = !modal || modal.hidden;
          if (!modal || modal.hidden || settingsActiveTab !== "settings") {
            renderSettingsModal("settings", "", { resetProviderDraft });
          }
          openCodexCliDialog(normalizedProvider);
          return;
        }
        if (requestedWorkdir) openCodexCliQuickLaunch(normalizedProvider, requestedWorkdir);
        else openCodexCliQuickLaunch(normalizedProvider);
      }

      // 直接向当前运行的 Codex Desktop App Server 发一次 JSON-RPC 请求
      // （window.electronBridge），不经过 HUD 的 Python 运行时，保证最快路径
      // 亚秒级完成；响应经 window message 的 "mcp-response" 异步返回。
      function codexBridgeRequestFallback(method, params, timeoutMs = 20000) {
        return new Promise((resolve) => {
          const bridge = window.electronBridge;
          if (!bridge || typeof bridge.sendMessageFromView !== "function") {
            resolve({ error: { message: "desktop-bridge-unavailable" } });
            return;
          }
          const id = `hud-provider-migrate-${String(method || "").replace(/[^a-z]/g, "-")}-${
            typeof crypto?.randomUUID === "function"
              ? crypto.randomUUID()
              : `${Date.now()}-${Math.random().toString(36).slice(2)}`
          }`;
          const onMessage = (event) => {
            const data = event?.data;
            if (!data || data.hostId !== "local" || data.type !== "mcp-response") return;
            if (data.message?.id !== id) return;
            window.clearTimeout(timer);
            window.removeEventListener("message", onMessage);
            resolve(data.message);
          };
          window.addEventListener("message", onMessage);
          const timer = window.setTimeout(() => {
            window.removeEventListener("message", onMessage);
            resolve({ error: { message: "timeout" } });
          }, timeoutMs);
          Promise.resolve(bridge.sendMessageFromView({
            type: "mcp-request",
            hostId: "local",
            request: { id, method, params },
            priority: "critical",
            source: "hud-provider-migrate",
            timeoutMs,
            expiresAtMs: Date.now() + timeoutMs,
          })).catch((error) => {
            window.clearTimeout(timer);
            window.removeEventListener("message", onMessage);
            resolve({ error: { message: String(error || "send-failed") } });
          });
        });
      }

      async function codexBridgeRequest(method, params, timeoutMs = 20000) {
        // Current Desktop builds expose the App Server through the live
        // manager. Their preload bridge accepts navigation messages but does
        // not implement the generic `mcp-request` message used by older HUD
        // builds. Prefer the manager and normalize its direct result shape so
        // the migration workflow remains compatible with both generations.
        let runtime;
        try {
          runtime = await resolveCodexProviderRuntime({ requireProviderControls: false });
        } catch (_) {
          return codexBridgeRequestFallback(method, params, timeoutMs);
        }
        try {
          const response = await runtime.manager.sendRequest(method, params);
          if (response && typeof response === "object"
            && (Object.prototype.hasOwnProperty.call(response, "result")
              || Object.prototype.hasOwnProperty.call(response, "error"))) {
            return response;
          }
          return { result: response };
        } catch (error) {
          const message = String(error?.message || error || "");
          return { error: { message } };
        }
      }

      function openCodexProviderMigrateDialog({ targetProvider, targetName, activeProvider, activeSessionId } = {}) {
        const target = String(targetProvider || "").trim().toLowerCase();
        const source = String(activeProvider || "").trim().toLowerCase();
        const sourceId = String(activeSessionId || "").trim();
        if (!target || !source || !sourceId) return false;
        if (codexProviderMigrateDialogState.busy) return false;
        ensureCodexCliQuickLaunchMenuStyle();
        closeCodexProviderMigrateDialog();
        const settings = hudSettingsFromPayload();
        const state = codexProviderMigrateDialogState;
        state.targetProvider = target;
        state.targetName = String(targetName || providerDisplayName(settings, target));
        state.activeProvider = source;
        state.activeSessionId = sourceId;
        const layer = document.createElement("div");
        layer.dataset.codexProviderMigrateLayer = "true";
        document.body.appendChild(layer);
        state.layer = layer;
        state.surface = layer;
        renderCodexProviderMigrateDialog();
        bindCodexProviderMigrateDialogClicks();
        return true;
      }

      function closeCodexProviderGatewayDialog({ force = false } = {}) {
        const state = codexProviderGatewayDialogState;
        if (state.busy && !force) return;
        state.layer?.remove();
        state.layer = null;
      }

      function codexProviderGatewayDialogStatus(message, kind = "") {
        const node = codexProviderGatewayDialogState.layer?.querySelector('[data-codex-provider-gateway-status="true"]');
        if (!node) return;
        node.textContent = String(message || "");
        node.dataset.kind = kind;
        node.hidden = !message;
      }

      async function openCodexProviderPrivacyDialog() {
        const state = codexProviderGatewayDialogState;
        if (state.busy) return;
        ensureCodexCliQuickLaunchMenuStyle();
        closeCodexProviderGatewayDialog();
        const active = hudSettingsFromPayload()?.provider_gateway?.active === true;
        const ruleRow = (name, label, description) => `
          <div class="codex-usage-hud-privacy-row">
            <span><strong id="codex-hud-privacy-${name}">${label}</strong><small>${description}</small></span>
            <button type="button" class="codex-usage-hud-privacy-switch" data-privacy-rule="${name}" role="switch"
              aria-labelledby="codex-hud-privacy-${name}" aria-checked="false" disabled></button>
          </div>
        `;
        const layer = document.createElement("div");
        layer.dataset.codexProviderGatewayLayer = "true";
        layer.setAttribute("role", "dialog");
        layer.setAttribute("aria-modal", "true");
        layer.setAttribute("aria-labelledby", "codex-hud-privacy-title");
        layer.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-surface codex-usage-hud-privacy-surface">
            <div class="codex-usage-hud-provider-migrate-head">
              <strong id="codex-hud-privacy-title">出站文本脱敏</strong>
              <button type="button" data-privacy-dismiss aria-label="关闭">×</button>
            </div>
            <p class="codex-usage-hud-privacy-intro">经 HUD 代理发送的文字，会先在本机脱敏。</p>
            <section class="codex-usage-hud-privacy-main" data-privacy-main>
              <div class="codex-usage-hud-privacy-row">
                <div>
                  <strong id="codex-hud-privacy-master">自动脱敏</strong>
                  <span class="codex-usage-hud-privacy-state" data-privacy-state role="status">正在读取…</span>
                </div>
                <button type="button" class="codex-usage-hud-privacy-switch" data-privacy-master role="switch"
                  aria-labelledby="codex-hud-privacy-master" aria-checked="false" disabled></button>
              </div>
              ${active ? "" : `<div class="codex-usage-hud-provider-migrate-actions">
                <button type="button" data-privacy-activate-gateway data-primary="true">开启 HUD 请求代理…</button>
              </div>`}
              <div class="codex-usage-hud-provider-gateway-status" data-codex-provider-gateway-status="true" role="status" aria-live="polite" hidden></div>
            </section>
            <details class="codex-usage-hud-privacy-section">
              <summary>保护范围</summary>
              <div>
                ${ruleRow("secrets_enabled", "密码与密钥", "常见密码、API Key 和 Token")}
                ${ruleRow("personal", "个人信息", "邮箱、手机号、有效身份证号和银行卡号")}
                ${ruleRow("block_attachments", "拦截未经检查的附件", "关闭时，图片、音频和文件会原样发送；同一请求里的文字仍会脱敏。开启后，聊天历史中的附件也会触发拦截。")}
                <p><label for="codex-hud-privacy-terms">自定义脱敏词</label><br>
                  <span id="codex-hud-privacy-hint">填要隐藏的原文，每行一个，也可以用逗号分隔。</span></p>
                <textarea id="codex-hud-privacy-terms" rows="3" maxlength="8192" aria-describedby="codex-hud-privacy-hint"
                  placeholder="张小明&#10;Nightjar&#10;git.example.internal" spellcheck="false" autocomplete="off" disabled></textarea>
                ${ruleRow("ignore_case", "忽略英文大小写", "Nightjar 也会匹配 NIGHTJAR")}
                <div class="codex-usage-hud-provider-migrate-actions">
                  <button type="button" data-privacy-save disabled>保存保护范围</button>
                </div>
                <p data-privacy-rules-status role="status" hidden></p>
              </div>
            </details>
            <details class="codex-usage-hud-privacy-section">
              <summary>试一试</summary>
              <div>
                <p>使用当前保护范围预览。测试文本只在本机处理。</p>
                <textarea data-privacy-sample rows="3" maxlength="4000" aria-label="脱敏测试文本"
                  placeholder="粘贴一段测试文字" spellcheck="false" autocomplete="off"></textarea>
                <div class="codex-usage-hud-provider-migrate-actions">
                  <button type="button" data-privacy-example>填入示例</button>
                  <button type="button" data-privacy-preview disabled>预览脱敏</button>
                </div>
                <p data-privacy-preview-status role="status"></p>
                <pre data-privacy-result hidden></pre>
              </div>
            </details>
          </div>
        `;
        const find = (selector) => layer.querySelector(selector);
        const master = find("[data-privacy-master]");
        const main = find("[data-privacy-main]");
        const status = find("[data-privacy-state]");
        const save = find("[data-privacy-save]");
        const rulesStatus = find("[data-privacy-rules-status]");
        const preview = find("[data-privacy-preview]");
        const previewStatus = find("[data-privacy-preview-status]");
        const terms = find("#codex-hud-privacy-terms");
        const sample = find("[data-privacy-sample]");
        const output = find("[data-privacy-result]");
        const switches = Array.from(layer.querySelectorAll("[data-privacy-rule]"));
        let saved = null;
        let pending = "";
        let previewing = false;
        const draft = () => ({
          ...Object.fromEntries(switches.map((node) => [node.dataset.privacyRule, node.getAttribute("aria-checked") === "true"])),
          terms: terms.value,
        });
        const dirty = () => saved && Object.entries(draft()).some(([key, value]) => value !== saved[key]);
        const setDraft = (value) => {
          for (const node of switches) node.setAttribute("aria-checked", String(value[node.dataset.privacyRule] === true));
          terms.value = value.terms;
        };
        const updateControls = () => {
          const enabled = active && saved?.enabled === true;
          const locked = !saved || Boolean(pending);
          master.setAttribute("aria-checked", String(enabled));
          master.disabled = locked || !active;
          main.dataset.enabled = String(enabled);
          const labels = [
            saved?.secrets_enabled ? "密码与密钥" : "",
            saved?.personal ? "个人信息" : "",
            saved?.terms ? "自定义词" : "",
          ].filter(Boolean);
          const coverage = labels.join("、") || "密码与密钥";
          status.textContent = pending === "master" ? (enabled ? "正在关闭…" : "正在开启…")
            : active ? (enabled ? `已开启 · 保护${coverage}` : `已关闭 · 开启后保护${coverage}`)
            : "需要先开启 HUD 请求代理";
          switches.forEach((node) => { node.disabled = locked; });
          terms.disabled = locked;
          save.disabled = locked || !dirty();
          preview.disabled = locked || previewing || !sample.value.trim();
        };
        const clearPreview = () => {
          output.hidden = true;
          output.textContent = "";
          previewStatus.textContent = "";
        };
        const persist = async (options, target) => {
          if (!saved || state.busy) return;
          const syncDraft = target === "rules" || !dirty();
          state.busy = true;
          pending = target;
          updateControls();
          const report = (message, kind = "") => {
            if (!layer.isConnected) return;
            if (target === "master") {
              codexProviderGatewayDialogStatus(message, kind);
            } else {
              rulesStatus.textContent = message;
              rulesStatus.hidden = !message;
              rulesStatus.dataset.kind = kind;
            }
          };
          report(target === "rules" ? "正在保存保护范围…" : "");
          try {
            const result = await codexGatewayCommand({ action: "privacyMaskingSet", ...options });
            saved = { ...saved, ...options, ...result };
            if (syncDraft) setDraft(saved);
            const gateway = currentPayload()?.settings?.provider_gateway;
            if (gateway) gateway.privacy_masking = result;
            report(
              target === "rules" ? "保护范围已保存。" : result.enabled ? "下一次经 HUD 代理发送的请求开始生效。" : "",
            );
          } catch (error) {
            report(error.message, "error");
          } finally {
            state.busy = false;
            pending = "";
            updateControls();
            if (layer.isConnected && target === "master") master.focus();
          }
        };
        layer.addEventListener("click", (event) => {
          if (event.target === layer || event.target?.closest?.("[data-privacy-dismiss]")) closeCodexProviderGatewayDialog();
        });
        find("[data-privacy-activate-gateway]")?.addEventListener("click", () => {
          openCodexProviderGatewayDialog({ returnToPrivacy: true });
        });
        master.addEventListener("click", async () => {
          if (master.disabled) return;
          const { enabled, secrets_enabled, personal, ignore_case } = saved;
          const useDefault = !enabled && !secrets_enabled && !personal && !saved.terms;
          await persist({ enabled: !enabled, secrets_enabled: useDefault || secrets_enabled, personal, ignore_case }, "master");
        });
        save.addEventListener("click", async () => {
          if (!save.disabled) await persist({ enabled: active && saved.enabled, ...draft() }, "rules");
        });
        switches.forEach((node) => {
          node.addEventListener("click", () => {
            node.setAttribute("aria-checked", String(node.getAttribute("aria-checked") !== "true"));
            clearPreview();
            updateControls();
          });
        });
        terms.addEventListener("input", () => { clearPreview(); updateControls(); });
        sample.addEventListener("input", () => { clearPreview(); updateControls(); });
        find("[data-privacy-example]").addEventListener("click", () => {
          sample.value = "请联系 Nightjar 项目组，邮箱 demo@example.com，DB_PASSWORD=sample-example-only";
          clearPreview();
          updateControls();
          sample.focus();
        });
        preview.addEventListener("click", async () => {
          if (preview.disabled) return;
          const text = sample.value;
          const options = draft();
          const useDefault = !options.secrets_enabled && !options.personal && !options.terms.trim();
          previewing = true;
          updateControls();
          previewStatus.textContent = "正在预览…";
          try {
            const result = await codexGatewayCommand({
              action: "privacyMaskingPreview", ...options, secrets_enabled: useDefault || options.secrets_enabled, text,
            });
            if (sample.value !== text || Object.entries(draft()).some(([key, value]) => value !== options[key])) return;
            output.textContent = result.text;
            output.hidden = false;
            previewStatus.textContent = result.hitCount ? `已替换 ${result.hitCount} 个不同的值${useDefault ? "（默认密码与密钥规则）" : ""}。`
              : "没有命中当前保护范围。";
          } catch (error) {
            previewStatus.textContent = error.message;
          } finally {
            previewing = false;
            updateControls();
          }
        });
        document.body.appendChild(layer);
        state.layer = layer;
        find("[data-privacy-dismiss]").focus();
        try {
          const result = await codexGatewayCommand({ action: "privacyMaskingRead" });
          saved = { ...result, terms: result.terms || "" };
          setDraft(saved);
          updateControls();
        } catch (error) {
          if (layer.isConnected) {
            status.textContent = "无法读取脱敏设置";
            codexProviderGatewayDialogStatus(error.message, "error");
          }
        }
      }

      function openCodexProviderGatewayDialog({ returnToPrivacy = false } = {}) {
        if (codexProviderGatewayDialogState.busy) return false;
        if (codexProviderSwitchMenuState.pendingRequestId) {
          showDefaultProviderSwitchFeedback("正在切换供应商，请完成后再切换代理。", true);
          return false;
        }
        if (hudManagementDraftsPending()) {
          showDefaultProviderSwitchFeedback("设置中有未保存的供应商修改，请先应用或取消后再切换代理。", true);
          return false;
        }
        ensureCodexCliQuickLaunchMenuStyle();
        closeCodexProviderGatewayDialog();
        const settings = hudSettingsFromPayload();
        const enabled = !settings.provider_gateway?.active;
        const layer = document.createElement("div");
        layer.dataset.codexProviderGatewayLayer = "true";
        layer.dataset.returnToPrivacy = String(returnToPrivacy);
        layer.setAttribute("role", "dialog");
        layer.setAttribute("aria-modal", "true");
        layer.setAttribute("aria-label", `${enabled ? "开启" : "关闭"} HUD 请求代理`);
        const selection = enabled ? "" : hudDirectProviderSelection(settings);
        layer.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-surface" data-gateway-target="${enabled ? "on" : "off"}">
            <div class="codex-usage-hud-provider-migrate-head">
              <strong>${enabled ? "开启" : "关闭"} HUD 请求代理</strong>
              <button type="button" data-codex-provider-gateway-dismiss="true" aria-label="关闭" title="关闭">×</button>
            </div>
            <div class="codex-usage-hud-provider-migrate-body">
              ${enabled
                ? "由 HUD 本机网关统一转发供应商请求，并按会话保留供应商路由。开启前会备份当前配置。"
                : "恢复所选供应商的直连配置，HUD 界面和用量统计继续运行。请先等待正在生成的回复完成。"}
            </div>
            ${selection ? `<div class="codex-usage-hud-provider-gateway-field">${selection}</div>` : ""}
            <p class="codex-usage-hud-provider-gateway-note">新会话生效，无需重启；已打开的窗口如无法发送，请重新打开 Codex。</p>
            <div class="codex-usage-hud-provider-gateway-status" data-codex-provider-gateway-status="true" role="status" aria-live="polite" hidden></div>
            <div class="codex-usage-hud-provider-migrate-actions">
              <button type="button" data-codex-provider-gateway-dismiss="true" data-variant="ghost">取消</button>
              <button type="button" data-codex-provider-gateway-confirm="true" data-enabled="${enabled}" data-primary="true">${enabled ? "开启代理" : "关闭代理"}</button>
            </div>
          </div>
        `;
        layer.addEventListener("click", (event) => {
          if (event.target === layer || event.target?.closest?.('[data-codex-provider-gateway-dismiss="true"]')) {
            event.preventDefault();
            event.stopPropagation();
            closeCodexProviderGatewayDialog();
            return;
          }
          const confirm = event.target?.closest?.('[data-codex-provider-gateway-confirm="true"]');
          if (confirm) {
            event.preventDefault();
            event.stopPropagation();
            void toggleCodexProviderGateway(confirm.dataset.enabled === "true");
          }
        });
        document.body.appendChild(layer);
        codexProviderGatewayDialogState.layer = layer;
        layer.querySelector('[data-codex-provider-gateway-confirm="true"]')?.focus?.();
        return true;
      }

      async function toggleCodexProviderGateway(enabled) {
        const state = codexProviderGatewayDialogState;
        const layer = state.layer;
        if (!layer || state.busy) return;
        const provider = String(layer.querySelector('[data-provider-exit-selection="true"]')?.value || "");
        if (!enabled && !provider) {
          codexProviderGatewayDialogStatus("请选择关闭代理后使用的供应商。", "error");
          return;
        }
        state.busy = true;
        layer.dataset.busy = "true";
        layer.querySelectorAll("button, select").forEach((node) => { node.disabled = true; });
        codexProviderGatewayDialogStatus(enabled ? "正在开启代理…" : "正在保存直连配置并关闭代理…");
        try {
          const result = await codexGatewayCommand({ action: "providerGatewayToggle", enabled, provider });
          const settings = currentPayload()?.settings;
          if (settings && typeof settings === "object") {
            settings.provider_gateway_enabled = result.enabled === true;
            settings.provider_gateway = { ...(settings.provider_gateway || {}), active: result.gateway === true };
            if (result.gateway !== true && provider) settings.default_provider = provider;
          }
          state.busy = false;
          closeCodexProviderGatewayDialog({ force: true });
          syncCodexCliQuickLaunchMenu();
          if (codexProviderSwitchMenuState.open) renderCodexProviderSwitchMenu();
          // Best effort: drop prewarmed threads so the next chat reads the new route.
          refreshCodexProviderRuntime().catch((error) => {
            console.warn("[Codex HUD] Gateway runtime refresh failed", error);
          });
          if (layer.dataset.returnToPrivacy === "true" && result.gateway === true) {
            void openCodexProviderPrivacyDialog();
            return;
          }
          showDefaultProviderSwitchFeedback(
            result.gateway === true
              ? "HUD 请求代理已开启，新会话将通过 HUD 转发。"
              : `HUD 请求代理已关闭，新会话直连「${providerDisplayName(hudSettingsFromPayload(), provider)}」。`,
            false,
            true,
          );
        } catch (error) {
          state.busy = false;
          layer.dataset.busy = "false";
          layer.querySelectorAll("button, select").forEach((node) => { node.disabled = false; });
          codexProviderGatewayDialogStatus(`无法切换代理：${error?.message || error}`, "error");
        }
      }

      function closeCodexProviderMigrateDialog() {
        const state = codexProviderMigrateDialogState;
        state.layer?.remove();
        state.layer = null;
        state.surface = null;
        // Dismissing progress must not permit another fork while this one runs.
        if (state.busy) return;
        state.result = null;
        state.startedAt = 0;
      }

      function codexProviderMigrateResultText(result) {
        const state = codexProviderMigrateDialogState;
        const targetName = state.targetName;
        const detail = result && typeof result === "object" ? result : {};
        if (detail.ok !== true) {
          return String(detail.error || "未知错误");
        }
        const title = String(detail.title || "").trim();
        if (detail.named === true && detail.navigated === true) {
          return `已复制到「${targetName}」并切换到新会话「${title}」，原会话保留，可以直接继续聊天。`;
        }
        if (detail.named === true) {
          return `已复制到「${targetName}」，新会话「${title}」已生成，原会话保留。自动切换未成功，请从会话列表打开新副本。`;
        }
        if (detail.navigated === true) {
          return `已复制到「${targetName}」并切换到新会话，原会话保留。副本标题设置失败，请手动重命名。`;
        }
        return `已复制到「${targetName}」，原会话保留。自动切换未成功，请从会话列表打开新副本。`;
      }

      function renderCodexProviderMigrateDialog() {
        const state = codexProviderMigrateDialogState;
        const layer = state.layer;
        if (!layer) return;
        const targetName = state.targetName;
        const activeName = providerDisplayName(hudSettingsFromPayload(), state.activeProvider);
        const closeButton = `<button type="button" data-codex-provider-migrate-close="true" aria-label="关闭" title="关闭">×</button>`;
        if (state.result) {
          const ok = state.result.ok === true;
          layer.innerHTML = `
            <div class="codex-usage-hud-provider-migrate-surface">
              <div class="codex-usage-hud-provider-migrate-head">
                <strong>${escapeHtml(ok ? (state.result.navigated ? "已切换到复制会话" : "会话已复制") : "迁移未完成")}</strong>
                ${closeButton}
              </div>
              <div class="codex-usage-hud-provider-migrate-body">${escapeHtml(codexProviderMigrateResultText(state.result))}</div>
              <div class="codex-usage-hud-provider-migrate-actions">
                <button type="button" data-codex-provider-migrate-dismiss="true" data-primary="true">${escapeHtml(ok ? "开始聊天" : "关闭")}</button>
              </div>
            </div>
          `;
          return;
        }
        if (state.busy) {
          layer.innerHTML = `
            <div class="codex-usage-hud-provider-migrate-surface">
              <div class="codex-usage-hud-provider-migrate-head">
                <strong>正在复制到「${escapeHtml(targetName)}」</strong>
                ${closeButton}
              </div>
              <div class="codex-usage-hud-provider-migrate-body">
                <span class="codex-usage-hud-provider-migrate-spinner" aria-hidden="true"></span>
                正在复制当前会话并切换到新副本，请稍候…
              </div>
              <div class="codex-usage-hud-provider-migrate-actions">
                <button type="button" data-codex-provider-migrate-dismiss="true" data-variant="ghost">稍后处理</button>
              </div>
            </div>
          `;
          return;
        }
        layer.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-surface">
            <div class="codex-usage-hud-provider-migrate-head">
              <strong>${escapeHtml(`当前会话仍在使用 ${activeName}`)}</strong>
              ${closeButton}
            </div>
            <div class="codex-usage-hud-provider-migrate-body">
              当前会话使用「${escapeHtml(activeName)}」。仅切换会将默认供应商改为「${escapeHtml(targetName)}」，不复制会话，当前会话保持原供应商。也可复制会话并使用「${escapeHtml(targetName)}」继续，副本标题以「(复制)」开头，原会话保留。
            </div>
            <div class="codex-usage-hud-provider-migrate-actions">
              <button type="button" data-codex-provider-migrate-dismiss="true" data-variant="ghost">取消</button>
              <button type="button" data-codex-provider-migrate-switch-only="true">仅切换</button>
              <button type="button" data-codex-provider-migrate-run="true" data-primary="true">复制并使用 ${escapeHtml(targetName)}</button>
            </div>
          </div>
        `;
      }

      function codexSourceSessionTitle(sourceId) {
        // 优先读侧边栏当前行（与用户所见一致），读不到再回退到 thread/read
        // 的首条消息预览。返回空串时调用方使用兜底标题。
        const sourceIdText = String(sourceId || "").trim();
        if (!sourceIdText) return Promise.resolve("");
        const row = document.querySelector(
          `[data-app-action-sidebar-thread-id="local:${sourceIdText}"]`
        );
        const titleNode = row?.querySelector("[data-thread-title], .truncate.select-none, .truncate.text-base, .truncate");
        const rowText = titleNode ? String(titleNode.textContent || "").trim() : "";
        if (rowText) return Promise.resolve(rowText);
        return codexBridgeRequest("thread/read", {
          threadId: sourceIdText,
          includeTurns: false,
        }, 8000).then((response) => {
          const thread = response?.result?.thread || {};
          return String(thread?.name || thread?.preview || "").trim();
        }).catch(() => "");
      }

      function codexNavigateToThread(threadId) {
        const bridge = window.electronBridge;
        if (!bridge || typeof bridge.sendMessageFromView !== "function") {
          return Promise.resolve(false);
        }
        return Promise.resolve(bridge.sendMessageFromView({
          type: "open-in-main-window",
          path: `/local/${String(threadId).trim()}?hostId=local`,
          appEntryAttribution: { channel: "hud", source: "hud" },
        })).then(() => true).catch(() => false);
      }

      function codexWaitForSidebarActive(threadId, timeoutMs = 5000) {
        const threadIdText = String(threadId || "").trim();
        return new Promise((resolve) => {
          const isActive = () => {
            // A collapsed sidebar has no row; the local route still identifies
            // the opened conversation exactly.
            const route = String(window.location?.hash || "").replace(/^#/, "")
              || String(window.location?.pathname || "");
            if (route.split("?")[0] === `/local/${threadIdText}`) return true;
            const rows = document.querySelectorAll(
              `[data-app-action-sidebar-thread-id="local:${threadIdText}"]`
            );
            return Array.from(rows).some((row) => (
              row.getAttribute("aria-current") === "page"
              || row.getAttribute("aria-current") === "true"
              || row.getAttribute("aria-selected") === "true"
              || row.getAttribute("data-app-action-sidebar-thread-active") === "true"
            ));
          };
          const finish = (active) => {
            observer.disconnect();
            window.clearTimeout(timer);
            window.removeEventListener("popstate", check);
            window.removeEventListener("hashchange", check);
            resolve(active);
          };
          const check = () => { if (isActive()) finish(true); };
          const observer = new MutationObserver(check);
          const timer = window.setTimeout(() => finish(isActive()), Math.max(0, Number(timeoutMs) || 5000));
          observer.observe(document.body, { childList: true, subtree: true, attributes: true,
            attributeFilter: ["aria-current", "aria-selected", "data-app-action-sidebar-thread-active"] });
          window.addEventListener("popstate", check);
          window.addEventListener("hashchange", check);
          check();
        });
      }

      function codexProviderMismatchThreadId() {
        const route = String(window.location?.hash || "").replace(/^#/, "")
          || String(window.location?.pathname || "");
        const routed = route.match(/^\/local\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:[?/#]|$)/i)?.[1] || "";
        if (routed) return routed;
        if (/^\/(?:remote|ssh|c|cloud)\//i.test(route)) return "";
        // Desktop uses an in-memory router. Prefer its visible selection over
        // the asynchronous Python payload when a user has just changed chats.
        if (typeof readActiveSessionRef === "function") {
          const ref = readActiveSessionRef();
          const identity = String(ref?.rendererSessionId || "");
          if (ref?.newSession || ref?.pendingSession || (identity.includes(":") && !identity.startsWith("local:"))) return "";
          const selected = String(ref?.sessionId || "").trim();
          if (/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(selected)) return selected;
        }
        const active = String(currentPayload()?.sessionId || "").trim();
        return /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(active) ? active : "";
      }

      function parseCodexProviderMismatch(text) {
        const match = String(text || "").match(/This chat uses ([A-Za-z0-9_-]+), but your current provider is ([A-Za-z0-9_-]+)\. Switch to ([A-Za-z0-9_-]+) to continue\./i);
        if (!match || match[1].toLowerCase() !== match[3].toLowerCase()
          || match[1].toLowerCase() === match[2].toLowerCase()) return null;
        return { provider: match[1].toLowerCase(), currentProvider: match[2].toLowerCase() };
      }

      function closeCodexProviderMismatchDialog() {
        if (codexProviderMismatchState.context) codexProviderMismatchState.dismissedKey = codexProviderMismatchState.context.key;
        codexProviderMismatchState.layer?.remove();
        codexProviderMismatchState.layer = null;
        codexProviderMismatchState.context = null;
      }

      function codexProviderMismatchDraft(composer) {
        const input = composer?.querySelector?.("textarea, [contenteditable='true'], [role='textbox'], .ProseMirror");
        if (!input) return "";
        const attachments = Array.from(composer.querySelectorAll(
          ".composer-attachment-surface, [data-testid*='attachment'], [class*='file-attachment']"
        )).map((node) => node.outerHTML);
        return JSON.stringify([input.value ?? input.innerHTML ?? input.textContent, attachments]);
      }

      function captureCodexProviderMismatchAttempt(event) {
        const composer = composerElement();
        if (!composer?.contains(event.target) || codexProviderSwitchMenuState.pendingRequestId) return;
        const button = event.target?.closest?.("button, [role='button']");
        const enter = event.type === "keydown" && event.key === "Enter"
          && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey && !event.isComposing;
        if (!enter && !(event.type === "click" && activeSessionComposerSubmitButton(button))) return;
        const submit = enter ? Array.from(composer.querySelectorAll("button, [role='button']"))
          .find(activeSessionComposerSubmitButton) : button;
        codexProviderMismatchState.attempt = {
          threadId: codexProviderMismatchThreadId(), composer, submit,
          draft: codexProviderMismatchDraft(composer), createdAt: Date.now(),
        };
        codexProviderMismatchState.dismissedKey = "";
      }

      function openCodexProviderMismatchDialog(mismatch) {
        const state = codexProviderMismatchState;
        const threadId = codexProviderMismatchThreadId();
        if (!threadId || state.requestId || codexProviderSwitchMenuState.pendingRequestId) return;
        const key = threadId + ":" + mismatch.provider + ":" + mismatch.currentProvider;
        if (state.dismissedKey === key) return;
        if (state.context?.key === key && state.layer?.isConnected) return;
        closeCodexProviderMismatchDialog();
        const settings = hudSettingsFromPayload();
        const gateway = !!settings.provider_gateway?.active;
        const name = providerDisplayName(settings, mismatch.provider);
        const currentName = providerDisplayName(settings, mismatch.currentProvider);
        const attempt = state.attempt;
        state.context = { ...mismatch, threadId, key,
          attempt: attempt?.threadId === threadId && Date.now() - attempt.createdAt < 60000 ? attempt : null };
        const layer = document.createElement("div");
        layer.dataset.codexProviderMismatchLayer = "true";
        layer.dataset.codexProviderMigrateLayer = "true";
        layer.setAttribute("role", "dialog");
        layer.setAttribute("aria-modal", "true");
        layer.setAttribute("aria-label", "切换供应商后继续会话");
        layer.innerHTML = `
          <div class="codex-usage-hud-provider-migrate-surface">
            <div class="codex-usage-hud-provider-migrate-head"><strong>该会话需要供应商 ${escapeHtml(name)}</strong></div>
            <div class="codex-usage-hud-provider-migrate-body">
              ${gateway
                ? `当前 Codex 核心限制恢复使用「${escapeHtml(name)}」的历史会话。可手动重启并使用兼容核心继续，原会话与供应商绑定会保留。<p>请先等待任务结束并保存草稿。HUD 将提供安装及启动步骤，由你手动执行；也可关闭 HUD 请求代理、选择原供应商后重试。</p>`
                : `当前默认供应商为「${escapeHtml(currentName)}」。是否切换到「${escapeHtml(name)}」后重试？<p>这会修改所有窗口共用的默认供应商，并持续生效。已发出的请求通常不受影响；其他供应商会话后续发送可能需要切回。</p><p>通常无需重启。HUD 确认生效后会尝试重试；若草稿已变化，请手动发送。</p>`}
            </div>
            <div class="codex-usage-hud-provider-migrate-actions">
              <button type="button" data-provider-mismatch-cli="true" data-variant="ghost">使用此供应商启动 CLI</button>
              <button type="button" data-provider-mismatch-cancel="true" data-variant="ghost">${gateway ? "稍后处理" : "暂不切换"}</button>
              <button type="button" data-provider-mismatch-confirm="true" data-primary="true">${gateway ? "手动兼容启动说明" : `切换到 ${escapeHtml(name)} 并重试`}</button>
            </div>
          </div>`;
        layer.querySelector('[data-provider-mismatch-cli]')?.addEventListener("click", () => {
          const selectedProvider = state.context?.provider;
          closeCodexProviderMismatchDialog();
          state.attempt = null;
          openCodexCliFromApplicationMenu(selectedProvider);
        });
        layer.querySelector('[data-provider-mismatch-cancel]')?.addEventListener("click", closeCodexProviderMismatchDialog);
        layer.querySelector('[data-provider-mismatch-confirm]')?.addEventListener("click", () => { void confirmCodexProviderMismatchSwitch(); });
        document.body.appendChild(layer);
        state.layer = layer;
      }

      async function confirmCodexProviderMismatchSwitch() {
        const state = codexProviderMismatchState;
        const context = state.context;
        if (!context || state.checking || state.requestId || codexProviderSwitchMenuState.pendingRequestId) return;
        if (codexProviderMismatchThreadId() !== context.threadId) { closeCodexProviderMismatchDialog(); return; }
        if (hudSettingsFromPayload()?.provider_gateway?.active) {
          await openCodexProviderCompatibilityHelp(context);
          return;
        }
        const requestId = typedSettingsRequestId("provider-mismatch");
        state.checking = true;
        try {
          // Recheck the thread and effective default after the user's decision;
          // an error toast or HUD payload can outlive a config/navigation change.
          const thread = await codexBridgeRequest("thread/read", { threadId: context.threadId, includeTurns: false }, 8000);
          const read = await codexBridgeRequest("config/read", { includeLayers: false, cwd: null }, 8000);
          if (state.context !== context || codexProviderMismatchThreadId() !== context.threadId) return;
          if (thread.error || read.error) throw new Error("无法确认当前会话与默认供应商，请稍后重试。");
          if (String(thread.result?.thread?.modelProvider || "").toLowerCase() !== context.provider) {
            throw new Error("会话供应商已变化，请重新发送以获取最新提示。");
          }
          const actual = String(read.result?.config?.model_provider || "openai").toLowerCase();
          if (actual !== context.currentProvider && actual !== context.provider) {
            throw new Error("默认供应商已被其他操作修改，请重新发送以获取最新提示。");
          }
          // Claim the existing switching lifecycle only after confirmation.
          if (!beginDefaultProviderSwitch({ provider: context.provider, requestId })) return;
          state.requestId = requestId;
          state.layer?.remove(); state.layer = null;
          if (actual === context.provider) {
            await refreshCodexProviderRuntime(context.provider, requestId);
            finishDefaultProviderSwitch({ requestId, provider: context.provider });
          } else {
            const submitted = submitSettingsCommand(
              { action: "providerSetDefault", provider: context.provider, requestId },
              "正在切换默认供应商…", { preserveOverlay: true, quiet: true },
            );
            if (!submitted) finishDefaultProviderSwitch({ requestId, ok: false });
          }
        } catch (error) {
          if (state.requestId === requestId) finishDefaultProviderSwitch({ requestId, ok: false, message: String(error?.message || error) });
          else if (state.context === context) { closeCodexProviderMismatchDialog(); showDefaultProviderSwitchFeedback(String(error?.message || error), true); }
        } finally {
          state.checking = false;
        }
      }

      async function openCodexProviderCompatibilityHelp(context) {
        const state = codexProviderMismatchState;
        state.checking = true;
        try {
          const help = await codexGatewayCommand({ action: "providerCompatibilityHelp" });
          if (state.context !== context || codexProviderMismatchThreadId() !== context.threadId || !state.layer?.isConnected) return;
          const layer = state.layer;
          layer.innerHTML = `<div class="codex-usage-hud-provider-migrate-surface">
            <div class="codex-usage-hud-provider-migrate-head"><strong>手动使用兼容核心 ${escapeHtml(help.version)}</strong></div>
            <div class="codex-usage-hud-provider-migrate-body">
              <p>1. 等待所有任务结束，保存草稿，关闭所有 Codex 窗口。HUD 与独立代理可保持运行。</p>
              <p>2. 在终端执行安装命令，首次需要 Node.js/npm。兼容核心安装在独立目录。</p>
              <textarea readonly rows="3" aria-label="安装兼容核心命令" style="width:100%;box-sizing:border-box">${escapeHtml(help.installCommand)}</textarea>
              <p>3. 执行启动命令，重新打开原会话。只有这次启动使用兼容核心；下次从系统正常打开会使用应用自带核心。</p>
              <textarea readonly rows="3" aria-label="启动兼容核心命令" style="width:100%;box-sizing:border-box">${escapeHtml(help.launchCommand)}</textarea>
              <p>此方案已通过离线跨供应商恢复检查，完整桌面功能仍需实际使用确认。</p>
            </div>
            <div class="codex-usage-hud-provider-migrate-actions"><button type="button" data-provider-mismatch-cancel="true">关闭</button></div>
          </div>`;
          layer.querySelector('[data-provider-mismatch-cancel]')?.addEventListener("click", closeCodexProviderMismatchDialog);
        } catch (error) {
          if (state.context === context) {
            closeCodexProviderMismatchDialog();
            showDefaultProviderSwitchFeedback(`无法准备兼容启动说明：${error?.message || error}`, true);
          }
        } finally {
          state.checking = false;
        }
      }

      function completeCodexProviderMismatchSwitch(requestId, ok) {
        const state = codexProviderMismatchState;
        if (state.requestId !== requestId) return;
        const context = state.context;
        state.requestId = "";
        closeCodexProviderMismatchDialog();
        state.attempt = null;
        if (!ok || !context || codexProviderMismatchThreadId() !== context.threadId) return;
        const attempt = context.attempt;
        // Replay only the still-present, unchanged native draft. Never construct
        // a turn/start request: that would lose attachments/settings or duplicate input.
        if (attempt?.composer?.isConnected && attempt.submit?.isConnected
          && attempt.composer.contains(attempt.submit)
          && codexProviderMismatchDraft(attempt.composer) === attempt.draft
          && activeSessionComposerSubmitButton(attempt.submit)) {
          attempt.submit.click();
        } else {
          showDefaultProviderSwitchFeedback("默认供应商已切换，通常无需重启。请在当前会话重新发送；若仍提示供应商不一致，请重新打开该会话。", false, true);
        }
      }

      function codexProviderMismatchCandidateText(node) {
        // Never flatten a conversation ancestor's textContent for each token.
        // Bound both text size and traversal work, including empty elements.
        const walker = document.createTreeWalker(node, 0xffffffff);
        let text = "";
        let visited = 0;
        for (let child = walker.nextNode(); child; child = walker.nextNode()) {
          if (++visited > 96) return "";
          if (child.nodeType !== 3) continue;
          const value = child.nodeValue || "";
          if (text.length + value.length > 1500) return "";
          text += value;
        }
        return text;
      }

      function observeCodexProviderMismatchErrors(records = null) {
        const state = codexProviderMismatchState;
        if (state.context && codexProviderMismatchThreadId() !== state.context.threadId && !state.requestId) {
          closeCodexProviderMismatchDialog();
        }
        const selector = ".codex-toast-area [data-sonner-toast], [role='alert'], [data-sonner-toast], [data-state][role='status'], [class*='destructive'], [class*='error-banner'], [class*='ErrorBanner']";
        const candidates = new Set();
        const add = (node, descendants = false) => {
          const element = node?.nodeType === 3 ? node.parentElement : node;
          if (!element?.querySelectorAll || element.closest?.("#" + rootId + ", [data-codex-provider-migrate-layer], [data-codex-provider-switch-feedback]")) return;
          const banner = element.closest?.(selector);
          if (banner) candidates.add(banner);
          // React may insert the entire Sonner list at once, with the toast
          // inside it. Query only added subtrees for the native notification.
          if (descendants) element.querySelectorAll("[data-sonner-toast]")
            .forEach((toast) => candidates.add(toast));
          // Codex's native provider error is a top-of-window toast in some
          // Desktop builds and carries no alert role or stable CSS class.
          // Inspect only this changed subtree and a short ancestor chain.
          let current = element;
          for (let depth = 0; current && depth < 8; depth += 1, current = current.parentElement) {
            if (current === document.body || current === document.documentElement || current.id === "root") break;
            candidates.add(current);
          }
        };
        if (records) records.forEach((record) => {
          add(record.target);
          record.addedNodes?.forEach((node) => add(node, true));
          record.removedNodes?.forEach((node) => {
            if (node?.nodeType === 1) {
              state.seen.delete(node);
              node.querySelectorAll?.(selector).forEach((child) => state.seen.delete(child));
            }
          });
        });
        else document.querySelectorAll(selector).forEach((node) => candidates.add(node));
        for (const node of candidates) {
          if (node.closest?.("#" + rootId + ", [data-codex-provider-migrate-layer], [data-codex-provider-switch-feedback]")) continue;
          const text = codexProviderMismatchCandidateText(node);
          if (!text || state.seen.get(node) === text) continue;
          const mismatch = parseCodexProviderMismatch(text);
          if (!mismatch) { state.seen.delete(node); continue; }
          // Geometry reads can force synchronous layout during streaming.
          // Ordinary conversation mutations must never reach this point.
          if (!visible(node)) continue;
          const nativeToast = node.matches?.("[data-sonner-toast]") && node.closest?.(".codex-toast-area");
          if (!nativeToast) {
            const rect = node.getBoundingClientRect?.();
            if (!rect || rect.top < -8 || rect.top > 220 || rect.height < 24 || rect.height > 180) continue;
            const position = String(window.getComputedStyle?.(node)?.position || node.style?.position || "");
            const dismiss = node.querySelector?.("button[aria-label*='close' i], button[aria-label*='dismiss' i], button[aria-label*='关闭']");
            if (position !== "fixed" && position !== "absolute" && !dismiss) continue;
          }
          if (node.getAttribute?.("data-visible") === "false" || node.getAttribute?.("data-removed") === "true") continue;
          state.seen.set(node, text);
          openCodexProviderMismatchDialog(mismatch);
          break;
        }
      }

      function startCodexProviderMigrate() {
        const state = codexProviderMigrateDialogState;
        if (state.busy) return;
        const target = state.targetProvider;
        const sourceId = state.activeSessionId;
        if (!target || !sourceId) return;
        const settings = hudSettingsFromPayload();
        const targetEntry = settings?.provider_registry?.[target] || {};
        if (
          targetEntry.requiresOpenaiAuth !== true
          && targetEntry.envKey
          && targetEntry.hasApiKey !== true
          && targetEntry.bearerToken !== true
        ) {
          state.result = {
            ok: false,
            error: `目标供应商缺少环境变量 ${String(targetEntry.envKey)}，请先保存 API key 并重启 Codex Desktop 后再迁移。`,
          };
          renderCodexProviderMigrateDialog();
          return;
        }
        state.busy = true;
        state.result = null;
        state.startedAt = Date.now();
        sessionTransferState.providerForkTask = {
          active: true,
          startedAt: state.startedAt,
          sourceProvider: state.activeProvider,
          targetProvider: state.targetProvider,
          sourceSessionId: sourceId,
        };
        renderCodexProviderMigrateDialog();
        const gateway = settings?.provider_gateway;
        const gatewayProvider = gateway?.active ? gateway.provider_id || "codex_hud" : "";
        let nativeTarget = target;
        const fork = () => codexBridgeRequest("thread/fork", {
          threadId: sourceId,
          modelProvider: nativeTarget,
          ...(gatewayProvider ? { config: { model_provider: nativeTarget } } : {}),
          ...(targetEntry.desktopModel ? { model: String(targetEntry.desktopModel) } : {}),
          threadSource: "user",
          ephemeral: false,
        });
        const operation = gatewayProvider
          ? codexBridgeRequest("thread/read", { threadId: sourceId, includeTurns: false }, 8000).then(async (response) => {
            const reportedProvider = String(
              response?.result?.thread?.modelProvider
                || response?.thread?.modelProvider
                || response?.result?.modelProvider
                || "",
            ).trim().toLowerCase();
            // Preserve configured legacy identities for older cores. A HUD
            // session's upstream can be deleted independently of its native
            // identity, so use the gateway identity for the other copies.
            nativeTarget = settings?.provider_registry?.[reportedProvider]?.configured === true
              ? reportedProvider : gatewayProvider;
            const result = await fork();
            const missingProvider = String(result?.error?.message || "")
              .match(/Model provider `([^`]+)` not found\b/i)?.[1]?.toLowerCase();
            // Registry data can lag behind a config edit. This error occurs
            // before the fork is created, so retry once with the gateway.
            if (nativeTarget !== gatewayProvider && missingProvider === nativeTarget) {
              nativeTarget = gatewayProvider;
              return fork();
            }
            return result;
          }) : fork();
        operation.then(async (response) => {
          const error = response?.error;
          const thread = response?.result?.thread || {};
          const newId = String(thread?.id || response?.result?.threadId || response?.result?.id || "");
          const got = String(thread?.modelProvider || response?.result?.modelProvider || "").trim().toLowerCase();
          if (error || !newId || (got && got !== nativeTarget)) {
            const rawError = error ? String(error?.message || "未知错误") : "";
            state.result = {
              ok: false,
              error: error
                ? (/Missing environment variable:/i.test(rawError)
                    ? `${rawError} 请先保存目标供应商 API key 并重启 Codex Desktop 后再迁移。`
                    : rawError)
                : (!newId
                    ? "Codex 未返回新会话。"
                    : `新会话使用了「${got}」，未按目标迁移。`),
            };
            state.busy = false;
            if (sessionTransferState.providerForkTask) sessionTransferState.providerForkTask.active = false;
            if (state.layer) renderCodexProviderMigrateDialog();
            if (sessionTransferState.open) renderSessionTransferDialog();
            return;
          }
          if (gatewayProvider) {
            // Bind before naming/navigation: a new tab must never send its
            // first turn to the default or the source's upstream by accident.
            await codexGatewayCommand({
              action: "providerBindSession",
              provider: target,
              sessionId: newId,
              copiedFrom: sourceId,
              sourceProvider: state.activeProvider,
            });
            await codexGatewayCommand({ action: "providerSetDefault", provider: target });
          }
          // fork 成功：取原标题 → 命名副本 → 导航切换 → 确认目标会话已打开
          const finish = (detail) => {
            state.result = detail;
            state.busy = false;
            if (sessionTransferState.providerForkTask) {
              sessionTransferState.providerForkTask.active = false;
              sessionTransferState.providerForkTask.result = detail;
            }
            if (detail?.ok && detail.named && detail.navigated) closeCodexProviderMigrateDialog();
            else if (state.layer) renderCodexProviderMigrateDialog();
            if (sessionTransferState.open) renderSessionTransferDialog();
          };
          codexSourceSessionTitle(sourceId).then((sourceTitle) => {
            const title = `(复制)${(sourceTitle || "会话").replace(/^(?:\(复制\)\s*)+/, "")}`;
            return codexBridgeRequest("thread/name/set", {
              threadId: newId,
              name: title,
            }, 8000).then((nameResponse) => ({
              title,
              named: !nameResponse?.error,
            })).catch(() => ({ title, named: false }));
          }).then(async ({ title, named }) => {
            const navigated = await codexNavigateToThread(newId);
            const active = navigated ? await codexWaitForSidebarActive(newId) : false;
            finish({
              ok: true,
              newId,
              title: named ? title : "",
              named,
              navigated: navigated && active,
            });
          }).catch((innerError) => {
            finish({
              ok: false,
              error: String(innerError?.message || innerError || "迁移后续处理失败。"),
            });
          });
        }).catch((error) => {
          state.result = { ok: false, error: String(error?.message || error) };
          state.busy = false;
          if (sessionTransferState.providerForkTask) sessionTransferState.providerForkTask.active = false;
          if (state.layer) renderCodexProviderMigrateDialog();
        });
      }

      function switchCodexProviderOnly() {
        const state = codexProviderMigrateDialogState;
        if (state.busy || state.result || !state.layer) return;
        const provider = String(state.targetProvider || "").trim().toLowerCase();
        if (!provider) return;
        const requestId = typedSettingsRequestId("provider-set-default");
        if (!beginDefaultProviderSwitch({ provider, requestId })) return;
        const name = providerDisplayName(hudSettingsFromPayload(), provider);
        closeCodexProviderMigrateDialog();
        const submitted = submitSettingsCommand(
          { action: "providerSetDefault", provider, requestId },
          `正在切换默认供应商到「${name}」...`,
          { preserveOverlay: true, quiet: true },
        );
        if (!submitted) finishDefaultProviderSwitch({ requestId, ok: false });
      }

      function bindCodexProviderMigrateDialogClicks() {
        const layer = codexProviderMigrateDialogState.layer;
        if (!layer) return;
        layer.addEventListener("click", (event) => {
          // 点击遮罩（弹窗外空白处）即关闭
          if (event.target === layer) {
            closeCodexProviderMigrateDialog();
            return;
          }
          if (
            event.target?.closest?.('[data-codex-provider-migrate-close="true"]')
            || event.target?.closest?.('[data-codex-provider-migrate-dismiss="true"]')
          ) {
            event.preventDefault();
            event.stopPropagation();
            closeCodexProviderMigrateDialog();
            return;
          }
          if (event.target?.closest?.('[data-codex-provider-migrate-switch-only="true"]')) {
            event.preventDefault();
            event.stopPropagation();
            switchCodexProviderOnly();
            return;
          }
          if (event.target?.closest?.('[data-codex-provider-migrate-run="true"]')) {
            event.preventDefault();
            event.stopPropagation();
            startCodexProviderMigrate();
          }
        });
      }

      function codexProviderSwitchSessionContext() {
        const payload = currentPayload() || {};
        const live = typeof readActiveSessionRef === "function" ? readActiveSessionRef() : null;
        // A live empty selection must clear the previous HUD snapshot, even
        // when new-chat chrome has not supplied an explicit newSession flag.
        const ref = live || payload;
        let sessionId = ref.newSession || ref.pendingSession ? "" : String(ref.sessionId || "").trim();
        const payloadId = String(payload.sessionId || "").trim();
        const rawId = String(ref.rendererSessionId || ref.rawSessionId || "").trim();
        if (!ref.newSession && ref.pendingSession && rawId
          && rawId === payload.rendererSessionId && !payload.newSession
          && !payload.pendingSession && !payload.cachedPreview && payload.followState === "confirmed"
          && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(payloadId)) {
          sessionId = payloadId;
        }
        const provider = sessionId && sessionId === payloadId
          ? String(payload.activeSessionProvider || "").trim().toLowerCase() : "";
        const awaitingIdentity = ref.pendingSession || (!sessionId && ref.title
          && ["sidebar-row", "header-title"].includes(ref.matchedBy));
        const reading = !ref.newSession && !provider && (!!sessionId || !!awaitingIdentity);
        return {
          sessionId,
          provider,
          reading,
        };
      }

      function handleCodexCliQuickLaunchMenuClick(event) {
        const quickAction = event.target?.closest?.('[data-codex-cli-quick-action]');
        if (quickAction && codexCliQuickLaunchLayer()?.contains(quickAction)) {
          event.preventDefault();
          event.stopPropagation();
          const action = String(quickAction.dataset.codexCliQuickAction || "");
          if (action === "stop") stopCodexCliQuickLaunch();
          else if (action === "configure") openCodexCliQuickLaunchConfiguration();
          else dismissCodexCliQuickLaunch();
          return;
        }
        const workdirMore = event.target?.closest?.('[data-codex-usage-hud-cli-workdir-more="true"]');
        if (workdirMore && codexCliQuickLaunchMenuState.workdirSurface?.contains(workdirMore)) {
          event.preventDefault();
          event.stopPropagation();
          renderCodexCliQuickLaunchWorkdirMenu(
            workdirMore.dataset.provider || "",
            codexCliQuickLaunchMenuState.workdirToggle,
            true,
          );
          return;
        }
        const workdirItem = event.target?.closest?.('[data-codex-usage-hud-cli-workdir="true"]');
        if (workdirItem && codexCliQuickLaunchMenuState.workdirSurface?.contains(workdirItem)) {
          event.preventDefault();
          event.stopPropagation();
          const requestedWorkdir = workdirItem.dataset.noProject === "true"
            ? { noProject: true }
            : { workdir: workdirItem.dataset.workdir || "" };
          codexCliState.requestedWorkdir = requestedWorkdir;
          openCodexCliFromApplicationMenu(workdirItem.dataset.provider || "");
          return;
        }
        const workdirToggle = event.target?.closest?.('[data-codex-usage-hud-cli-provider-workdirs="true"]');
        if (workdirToggle && codexCliQuickLaunchMenuState.surface?.contains(workdirToggle)) {
          event.preventDefault();
          event.stopPropagation();
          toggleCodexCliQuickLaunchWorkdirMenu(workdirToggle.dataset.provider || "", workdirToggle);
          return;
        }
        const providerItem = event.target?.closest?.('[data-codex-usage-hud-cli-provider="true"]');
        if (providerItem && codexCliQuickLaunchMenuState.surface?.contains(providerItem)) {
          event.preventDefault();
          event.stopPropagation();
          openCodexCliFromApplicationMenu(providerItem.dataset.provider || "");
          return;
        }
        const providerSwitchItem = event.target?.closest?.('[data-codex-usage-hud-provider-switch="true"]');
        const privacyItem = event.target?.closest?.('[data-codex-provider-privacy="true"]');
        if (privacyItem && codexProviderSwitchMenuState.surface?.contains(privacyItem)) {
          event.preventDefault();
          event.stopPropagation();
          closeCodexProviderSwitchMenu();
          void openCodexProviderPrivacyDialog();
          return;
        }
        const gatewayToggle = event.target?.closest?.('[data-codex-usage-hud-provider-gateway-toggle="true"]');
        if (gatewayToggle && codexProviderSwitchMenuState.surface?.contains(gatewayToggle)) {
          event.preventDefault();
          event.stopPropagation();
          closeCodexProviderSwitchMenu();
          openCodexProviderGatewayDialog();
          return;
        }
        if (providerSwitchItem && codexProviderSwitchMenuState.surface?.contains(providerSwitchItem)) {
          event.preventDefault();
          event.stopPropagation();
          const provider = String(providerSwitchItem.dataset.provider || "").trim();
          closeCodexProviderSwitchMenu();
          if (!provider) return;
          const settings = hudSettingsFromPayload();
          const session = codexProviderSwitchSessionContext();
          if (session.reading) {
            showDefaultProviderSwitchFeedback("正在读取当前会话供应商，请稍后再选择。", true);
            return;
          }
          const activeProvider = session.provider;
          const activeSessionId = session.sessionId;
          const name = providerDisplayName(settings, provider);
          if (codexProviderSwitchMenuState.pendingRequestId) return;
          const requestId = typedSettingsRequestId("provider-set-default");
          const migration = activeProvider && activeProvider !== provider && activeSessionId
            ? {
              targetProvider: provider,
              targetName: name,
              activeProvider,
              activeSessionId,
            }
            : null;
          if (settings?.provider_gateway?.active && migration) {
            openCodexProviderMigrateDialog(migration);
            return;
          }
          if (settings?.provider_gateway?.active && activeProvider === provider && activeSessionId) return;
          if (!beginDefaultProviderSwitch({ provider, requestId, migration })) return;
          const submitted = submitSettingsCommand(
            { action: "providerSetDefault", provider, requestId },
            `正在切换默认供应商到「${name}」...`,
            { preserveOverlay: true, quiet: true },
          );
          if (!submitted) finishDefaultProviderSwitch({ requestId, ok: false });
          return;
        }
        const providerLabel = event.target?.closest?.('[data-codex-usage-hud-cli-provider-label="true"]');
        if (providerLabel && codexProviderSwitchMenuState.toggle === providerLabel) {
          event.preventDefault();
          event.stopPropagation();
          toggleCodexProviderSwitchMenu();
          return;
        }
        const toggle = event.target?.closest?.('[data-codex-usage-hud-cli-menu-toggle="true"]');
        if (toggle && codexCliQuickLaunchMenuState.toggle === toggle) {
          event.preventDefault();
          event.stopPropagation();
          toggleCodexCliQuickLaunchMenu();
        }
      }

      function codexCliQuickLaunchProviderLabelState() {
        const session = codexProviderSwitchSessionContext();
        const active = session.provider;
        const pending = String(codexProviderSwitchMenuState.pendingProvider || "")
          .trim().toLowerCase();
        const gateway = !!hudSettingsFromPayload()?.provider_gateway?.active;
        const gatewayTitle = gateway ? "（HUD 请求代理已开启）" : "";
        if (session.reading) {
          return {
            provider: "", mismatch: false, switching: false, gateway,
            text: "识别中…", suffix: "",
            title: "正在确认当前会话供应商，请稍后" + gatewayTitle,
          };
        }
        // config.toml 顶层 model_provider 的稳定默认（新会话默认供应商）；
        // app_provider 会被活跃会话供应商观察覆盖，不能作为「默认」展示。
        const fallback = String(
          pending
            || hudSettingsFromPayload().default_provider
            || hudSettingsFromPayload().app_provider
            || ""
        ).trim().toLowerCase();
        if (active) {
          const mismatch = !!fallback && fallback !== active;
          const settings = hudSettingsFromPayload();
          const activeName = providerDisplayName(settings, active);
          const fallbackName = providerDisplayName(settings, fallback);
          return {
            provider: active,
            mismatch,
            switching: !!pending,
            gateway,
            text: activeName,
            suffix: "",
            title: (pending
              ? `正在切换默认供应商为：${fallbackName}`
              : mismatch
              ? `当前会话供应商：${activeName}（新会话默认：${fallbackName}）`
              : `当前会话供应商：${activeName}`) + gatewayTitle,
          };
        }
        if (fallback) {
          const fallbackName = providerDisplayName(hudSettingsFromPayload(), fallback);
          return {
            provider: fallback,
            mismatch: false,
            switching: !!pending,
            gateway,
            text: pending ? `正在切换 ${fallbackName}…` : fallbackName,
            suffix: pending ? "" : "默认",
            title: (pending
              ? `正在切换默认供应商为：${fallbackName}`
              : `默认供应商：${fallbackName}（当前无活跃会话）`) + gatewayTitle,
          };
        }
        return null;
      }

      function syncCodexCliQuickLaunchProviderLabel(menubar, toggle) {
        let label = menubar.querySelector('[data-codex-usage-hud-cli-provider-label="true"]');
        const state = codexCliQuickLaunchProviderLabelState();
        if (!state) {
          label?.remove();
          closeCodexProviderSwitchMenu();
          codexProviderSwitchMenuState.toggle = null;
          return;
        }
        if (!label) {
          label = document.createElement("button");
          label.type = "button";
          label.dataset.codexUsageHudCliProviderLabel = "true";
          label.setAttribute("role", "menuitem");
          label.setAttribute("aria-haspopup", "menu");
          label.setAttribute("aria-expanded", "false");
          label.dataset.state = "closed";
          const template = menubar.querySelector('button[role="menuitem"][aria-haspopup="menu"]');
          label.className = `${template?.className || ""} codex-usage-hud-cli-provider-label`.trim();
        }
        codexProviderSwitchMenuState.toggle = label;
        // The body-wide MutationObserver re-runs this sync on every DOM write,
        // so steady state must write nothing: touch the DOM only when the
        // placement or content actually differs, otherwise the renderer ends
        // in a mutation/observer feedback loop and freezes the app.
        if (toggle) {
          if (label.parentElement !== menubar || label.previousElementSibling !== toggle) {
            toggle.insertAdjacentElement("afterend", label);
          }
        } else {
          const anchor = menubar.querySelector("#application-menu-content-anchor");
          if (label.parentElement !== menubar || label.nextElementSibling !== anchor) {
            menubar.insertBefore(label, anchor);
          }
        }
        const signature = JSON.stringify([
          state.provider, state.mismatch, state.switching, !!state.gateway,
          state.text, state.suffix || "", state.title,
        ]);
        if (label.dataset.signature !== signature) {
          label.dataset.signature = signature;
          label.dataset.provider = state.provider;
          label.dataset.mismatch = String(state.mismatch);
          label.dataset.switching = String(state.switching);
          label.dataset.gateway = String(!!state.gateway);
          label.innerHTML = `<span class="codex-usage-hud-cli-provider-name">${escapeHtml(state.text)}</span>${
            state.suffix ? `<small class="codex-usage-hud-cli-provider-suffix">${escapeHtml(state.suffix)}</small>` : ""
          }`;
          label.title = state.title;
          label.setAttribute("aria-label", `${state.title}，点击切换供应商或代理`);
        }
      }

      function syncCodexCliQuickLaunchMenu() {
        if (document.hidden) return;
        const providers = codexCliQuickLaunchMenuProviders();
        const menubar = codexDesktopApplicationMenu();
        const existing = document.querySelector('[data-codex-usage-hud-cli-menu-toggle="true"]');
        if (!menubar) {
          closeCodexCliQuickLaunchMenu();
          closeCodexProviderSwitchMenu();
          existing?.remove();
          document.querySelector('[data-codex-usage-hud-cli-provider-label="true"]')?.remove();
          codexCliQuickLaunchMenuState.toggle = null;
          codexCliQuickLaunchMenuState.providers = [];
          codexProviderSwitchMenuState.toggle = null;
          return;
        }
        // CLI shortcuts are optional; the current-provider switcher is not
        // controlled by that separate preference.
        if (!providers.length) {
          closeCodexCliQuickLaunchMenu();
          existing?.remove();
          codexCliQuickLaunchMenuState.toggle = null;
          codexCliQuickLaunchMenuState.providers = [];
          syncCodexCliQuickLaunchProviderLabel(menubar, null);
          return;
        }
        let toggle = menubar.querySelector('[data-codex-usage-hud-cli-menu-toggle="true"]');
        if (!toggle) {
          toggle = document.createElement("button");
          toggle.type = "button";
          toggle.id = "codex-usage-hud-cli-menu-trigger";
          toggle.setAttribute("role", "menuitem");
          toggle.setAttribute("aria-haspopup", "menu");
          toggle.setAttribute("aria-expanded", "false");
          toggle.dataset.state = "closed";
          toggle.dataset.codexUsageHudCliMenuToggle = "true";
          const template = menubar.querySelector('button[role="menuitem"][aria-haspopup="menu"]');
          toggle.className = template?.className || "no-drag rounded-md border border-transparent px-2.5 py-1 text-base font-normal leading-none outline-none text-tertiary";
          toggle.textContent = "启动CLI";
          const anchor = menubar.querySelector("#application-menu-content-anchor");
          if (anchor) menubar.insertBefore(toggle, anchor);
          else menubar.appendChild(toggle);
        }
        codexCliQuickLaunchMenuState.toggle = toggle;
        const previousProviders = codexCliQuickLaunchMenuState.providers.join("\u0000");
        codexCliQuickLaunchMenuState.providers = providers;
        syncCodexCliQuickLaunchProviderLabel(menubar, toggle);
        if (codexCliQuickLaunchMenuState.open && previousProviders !== providers.join("\u0000")) {
          renderCodexCliQuickLaunchMenu();
        }
      }

      function installCodexCliQuickLaunchMenu() {
        ensureCodexCliQuickLaunchMenuStyle();
        const blockPendingProviderSend = (event) => {
          if (!codexProviderSwitchMenuState.pendingRequestId) return;
          const composer = composerElement();
          if (!composer?.contains(event.target)) return;
          const enter = event.type === "keydown" && event.key === "Enter"
            && !event.shiftKey && !event.isComposing;
          const button = event.target?.closest?.("button, [role='button']");
          const send = event.type === "click" && activeSessionComposerSubmitButton(button);
          if (!enter && !send) return;
          event.preventDefault();
          event.stopImmediatePropagation();
          showDefaultProviderSwitchFeedback("正在确认新会话供应商，请稍候…");
        };
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", window, "keydown", blockPendingProviderSend, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", window, "click", blockPendingProviderSend, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", window, "keydown", captureCodexProviderMismatchAttempt, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", window, "click", captureCodexProviderMismatchAttempt, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", document, "click", handleCodexCliQuickLaunchMenuClick, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", document, "pointerdown", (event) => {
          if (!codexCliQuickLaunchMenuState.open && !codexProviderSwitchMenuState.open) return;
          const surface = codexCliQuickLaunchMenuState.surface;
          const workdirSurface = codexCliQuickLaunchMenuState.workdirSurface;
          const toggle = codexCliQuickLaunchMenuState.toggle;
          const providerSurface = codexProviderSwitchMenuState.surface;
          const providerLabel = codexProviderSwitchMenuState.toggle;
          if (
            !surface?.contains(event.target)
            && !workdirSurface?.contains(event.target)
            && event.target !== toggle
            && !toggle?.contains(event.target)
            && !providerSurface?.contains(event.target)
            && event.target !== providerLabel
            && !providerLabel?.contains(event.target)
          ) {
            closeCodexCliQuickLaunchMenu();
            closeCodexProviderSwitchMenu();
          }
        }, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", document, "keydown", (event) => {
          if (event.key !== "Escape") return;
          if (codexProviderGatewayDialogState.layer) {
            event.preventDefault();
            closeCodexProviderGatewayDialog();
            return;
          }
          if (codexProviderMismatchState.layer) {
            event.preventDefault();
            closeCodexProviderMismatchDialog();
            return;
          }
          if (codexProviderMigrateDialogState.layer) {
            event.preventDefault();
            closeCodexProviderMigrateDialog();
            return;
          }
          if (codexCliQuickLaunchLayer()) {
            event.preventDefault();
            event.stopPropagation();
            dismissCodexCliQuickLaunch();
            return;
          }
          if (codexProviderSwitchMenuState.open) {
            event.preventDefault();
            closeCodexProviderSwitchMenu();
            return;
          }
          if (codexCliQuickLaunchMenuState.workdirSurface) {
            event.preventDefault();
            closeCodexCliQuickLaunchWorkdirMenu();
            return;
          }
          if (codexCliQuickLaunchMenuState.open) {
            event.preventDefault();
            closeCodexCliQuickLaunchMenu();
          }
        }, true);
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", window, "resize", () => {
          if (codexCliQuickLaunchMenuState.open) renderCodexCliQuickLaunchMenu();
          if (codexProviderSwitchMenuState.open) renderCodexProviderSwitchMenu();
          if (codexCliQuickLaunchMenuState.workdirSurface) {
            renderCodexCliQuickLaunchWorkdirMenu(
              codexCliQuickLaunchMenuState.workdirProvider,
              codexCliQuickLaunchMenuState.workdirToggle,
              codexCliQuickLaunchMenuState.workdirExpanded,
            );
          }
        }, { passive: true });
        if (document.body) {
          const observer = ctx.observers.set("codex_cli_quick_launch_menu", new MutationObserver((records) => {
            if (!document.getElementById(rootId)) return;
            // Chromium can continue delivering body mutations while the
            // Desktop page is hidden. Defer the menu scan until the page is
            // visible again so streamed chat output cannot compete with the
            // hidden renderer.
            if (document.hidden) return;
            syncCodexCliQuickLaunchMenu();
            observeCodexProviderMismatchErrors(records);
          }));
          observer?.observe(document.body, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: ["data-mounted", "data-visible", "data-removed"],
          });
        }
        ctx.lifecycle.listen("codex_cli_quick_launch_menu", document, "visibilitychange", () => {
          if (document.hidden || !document.getElementById(rootId)) return;
          syncCodexCliQuickLaunchMenu();
          observeCodexProviderMismatchErrors();
        });
        syncCodexCliQuickLaunchMenu();
        observeCodexProviderMismatchErrors();
      }

      function disposeCodexCliQuickLaunchMenu() {
        disposeGatewayCommands();
        closeCodexProviderGatewayDialog({ force: true });
        codexProviderGatewayDialogState.busy = false;
        closeCodexProviderMismatchDialog();
        codexProviderMismatchState.requestId = "";
        codexProviderMismatchState.attempt = null;
        codexProviderMismatchState.seen = new WeakMap();
        clearDefaultProviderSwitchFeedback();
        codexProviderSwitchMenuState.pendingRequestId = "";
        codexProviderSwitchMenuState.refreshPendingRequestId = "";
        codexProviderSwitchMenuState.pendingProvider = "";
        codexProviderSwitchMenuState.migration = null;
        ctx.observers.clear("codex_cli_quick_launch_menu");
        closeCodexCliQuickLaunchMenu();
        closeCodexProviderSwitchMenu();
        document.querySelector('[data-codex-usage-hud-cli-menu-toggle="true"]')?.remove();
        document.querySelector('[data-codex-usage-hud-cli-provider-label="true"]')?.remove();
        document.getElementById("codex-usage-hud-codex-cli-menu-style")?.remove();
        codexCliQuickLaunchLayer()?.remove();
        codexCliQuickLaunchMenuState.toggle = null;
        codexCliQuickLaunchMenuState.providers = [];
        codexProviderSwitchMenuState.toggle = null;
      }

    function install() {
      installCodexCliQuickLaunchMenu();
      return true;
    }

    function apply(root, payload) {
      return applySettingsPayload(root, payload || {});
    }

    function dispose() {
      backgroundModelFailureNotice?.remove();
      disposeCodexCliQuickLaunchMenu();
      stopSessionTransferElapsedTicker();
      return true;
    }

    return {
      install,
      apply,
      dispose,
      syncBackgroundModelFailureNotice,
      settingsChromeMarkup,
      loadPersistedSupportImages,
      persistSupportImages,
      defaultHudSettings,
      hudSettingsFromPayload,
      normalizePriceModel,
      priceModelPatternMatches,
      configuredPriceModels,
      observedPriceModels,
      unknownPriceModels,
      settingsBridgeUrl,
      settingsPathLabel,
      appVersion,
      currentUpdateState,
      workOverlaySelectableMax,
      desktopOverlayDependency,
      desktopOverlayDependencyHtml,
      syncDesktopOverlayDependency,
      updateStateFromPayload,
      updateActionGlyph,
      renderUpdateButtons,
      thresholdText,
      priceRowsHtml,
      toggleSettingsModelList,
      detectedPriceModelsHtml,
      settingsProviderNames,
      cloneSettingsPriceTable,
      suggestedProviderEnvironmentKey,
      ensureCodexProviderDraft,
      providerDraftFromSettings,
      ensureSettingsProviderDraft,
      openCodexCliDialog,
      closeCodexCliDialog,
      refreshCodexCliDialog,
      requestCodexCliModels,
      codexCliCopyCommand,
      codexCliFieldInput,
      codexCliFieldChange,
      launchCodexCliFromDialog,
      chatTestCodexCliFromDialog,
       settingsProviderTabBadge,
       settingsProviderMeta,
       settingsProviderTabHtml,
       settingsProviderTabsHtml,
       settingsProviderEditorHtml,
      applyPricingToAllProviders,
       syncCurrentProviderPricesToOthers,
       revealSettingsProviderTab,
       syncSettingsProviderTabNavigation,
       scrollSettingsProviderRail,
       renderSettingsProviderTabs,
      captureSettingsProviderForm,
      priceClipboardValues,
      fillPriceRowFromClipboard,
      updateSettingsProviderDraftStatus,
      markSettingsProviderDirty,
       renderSettingsProviderEditor,
       activateSettingsProviderTab,
       switchSettingsProvider,
      providerConfigDialogLayer,
      toggleProviderApiKeyVisibility,
      testProviderConnectivityFromDialog,
      applyProviderConnectivityStatus,
      showProviderChatTest,
      chatTestProviderFromDialog,
      applyProviderChatTestStatus,
      openProviderConfigDialog,
      applyProviderConfigDialog,
      openProviderRestartConfirmDialog,
      closeProviderRestartConfirmDialog,
      applyProviderConfigWithRestartDecision,
      openProviderDeleteDialog,
      confirmProviderDeleteDialog,
      typedSettingsRequestId,
      renderSettingsModal,
      restoreOpenSettingsModal,
      settingsPanelHtml,
      restReminderStatusTitle,
      supportPanelHtml,
      aboutPanelHtml,
      setSettingsStatus,
      setSettingsRestartVisible,
      setSettingsActionState,
      formatRestReminderClock,
      formatRestReminderInputTime,
      formatRestReminderRemaining,
      syncRestReminderCountdown,
      ensureRestReminderCountdownTicker,
      updateAboutActionButtons,
      showSettingsRestartPrompt,
      setSettingsLoadingText,
      syncSettingsUpdateLoading,
      applySettingsCommandStatus,
      syncSettingsProviderDraftFromPayload,
      refreshSessionIndexIfStale,
      openSessionTransferDialog,
      renderSessionTransferDialog,
      closeSessionTransferDialog,
      requestSessionTransferScan,
      requestSessionTransferCancel,
      submitSessionTransfer,
      sessionTransferSelectableIds,
      sessionTransferRows,
      sessionTransferDialogHtml,
      syncSessionTransferSelection,
      syncSessionTransferSelectAll,
      moveSessionTransferPage,
      applySessionTransferPayload,
      submitSettingsCommand,
      codexGatewayCommand,
      settingsDialogRoot,
      closeSettingsConfirm,
      discardPricingPreviewRequest,
      openSettingsLoading,
      collectSettingsForm,
      collectCodexProviderUpdates,
      commitSettingsFromDraft,
      settingsWithPersistedPriceTables,
      autoSaveNonPricingSettingsFromModal,
      applyModelPricesFromModal,
      saveSettingsFromModal,
      fetchPricesFromModal,
      requestLatestPricingPreview,
      pricingUnreadChangeCount,
      syncPricingUnreadIndicators,
      openBackgroundPricingPreview,
      confirmPricingEffectiveAt,
      updatePricingApplyAllPreview,
      openPricingImportDialog,
      readPricingImportFile,
      previewPricingImport,
      commitPricingImport,
      copyPricingExample,
      restartHudFromModal,
      openSettingsManagement,
      openSettingsReloadConfirm,
      reloadHudFromModal,
      restartCodexFromModal,
      installDesktopOverlayFromModal,
      enableDesktopOverlayFromModal,
      exitHudFromModal,
      checkUpdateFromModal,
      installUpdateFromModal,
      openSettingsExitConfirm,
      runUpdateAction,
      dismissWarningsToday,
      addModelPriceRow,
      openSettingsDiscardConfirm,
      closeSettingsModal,
      applySettingsPayload,
      syncCodexCliQuickLaunchMenu,
    };
  }

  const settingsShellDomain = ctx.domains.register(
    "settings_shell",
    createSettingsShellDomain(ctx, shared),
  );
  const {
    settingsChromeMarkup,
    loadPersistedSupportImages,
    persistSupportImages,
    defaultHudSettings,
    hudSettingsFromPayload,
    normalizePriceModel,
    priceModelPatternMatches,
    configuredPriceModels,
    observedPriceModels,
    unknownPriceModels,
    settingsBridgeUrl,
    settingsPathLabel,
    appVersion,
    currentUpdateState,
    workOverlaySelectableMax,
    desktopOverlayDependency,
    desktopOverlayDependencyHtml,
    syncDesktopOverlayDependency,
    updateStateFromPayload,
    updateActionGlyph,
    renderUpdateButtons,
    thresholdText,
    priceRowsHtml,
    toggleSettingsModelList,
    detectedPriceModelsHtml,
    settingsProviderNames,
    cloneSettingsPriceTable,
    suggestedProviderEnvironmentKey,
    ensureCodexProviderDraft,
    providerDraftFromSettings,
    ensureSettingsProviderDraft,
    openCodexCliDialog,
    closeCodexCliDialog,
    refreshCodexCliDialog,
    requestCodexCliModels,
    codexCliCopyCommand,
    codexCliFieldInput,
    codexCliFieldChange,
    launchCodexCliFromDialog,
    chatTestCodexCliFromDialog,
    settingsProviderTabBadge,
    settingsProviderMeta,
    settingsProviderTabHtml,
    settingsProviderTabsHtml,
      settingsProviderEditorHtml,
      applyPricingToAllProviders,
    syncCurrentProviderPricesToOthers,
    revealSettingsProviderTab,
    syncSettingsProviderTabNavigation,
    scrollSettingsProviderRail,
    renderSettingsProviderTabs,
      captureSettingsProviderForm,
      priceClipboardValues,
      fillPriceRowFromClipboard,
      updateSettingsProviderDraftStatus,
      markSettingsProviderDirty,
    renderSettingsProviderEditor,
    activateSettingsProviderTab,
    switchSettingsProvider,
    providerConfigDialogLayer,
    syncCodexCliQuickLaunchMenu,
    toggleProviderApiKeyVisibility,
    testProviderConnectivityFromDialog,
    applyProviderConnectivityStatus,
    showProviderChatTest,
    chatTestProviderFromDialog,
    applyProviderChatTestStatus,
    openProviderConfigDialog,
    applyProviderConfigDialog,
    openProviderRestartConfirmDialog,
    closeProviderRestartConfirmDialog,
    applyProviderConfigWithRestartDecision,
    openProviderDeleteDialog,
    confirmProviderDeleteDialog,
    typedSettingsRequestId,
    renderSettingsModal,
    restoreOpenSettingsModal,
    settingsPanelHtml,
    restReminderStatusTitle,
    supportPanelHtml,
    aboutPanelHtml,
    setSettingsStatus,
    setSettingsRestartVisible,
    setSettingsActionState,
    formatRestReminderClock,
    formatRestReminderInputTime,
    formatRestReminderRemaining,
    syncRestReminderCountdown,
    ensureRestReminderCountdownTicker,
    updateAboutActionButtons,
    showSettingsRestartPrompt,
    setSettingsLoadingText,
    syncSettingsUpdateLoading,
    applySettingsCommandStatus,
    syncSettingsProviderDraftFromPayload,
    openSessionTransferDialog,
    renderSessionTransferDialog,
    closeSessionTransferDialog,
    requestSessionTransferScan,
    submitSessionTransfer,
    sessionTransferSelectableIds,
    sessionTransferRows,
    sessionTransferDialogHtml,
    syncSessionTransferSelection,
    syncSessionTransferSelectAll,
    moveSessionTransferPage,
    applySessionTransferPayload,
    submitSettingsCommand,
    settingsDialogRoot,
    closeSettingsConfirm,
    discardPricingPreviewRequest,
    openSettingsLoading,
    collectSettingsForm,
    collectCodexProviderUpdates,
    commitSettingsFromDraft,
    settingsWithPersistedPriceTables,
    autoSaveNonPricingSettingsFromModal,
    applyModelPricesFromModal,
    saveSettingsFromModal,
    fetchPricesFromModal,
    requestLatestPricingPreview,
    pricingUnreadChangeCount,
    syncPricingUnreadIndicators,
    openBackgroundPricingPreview,
    confirmPricingEffectiveAt,
    updatePricingApplyAllPreview,
    openPricingImportDialog,
    readPricingImportFile,
    previewPricingImport,
    commitPricingImport,
    copyPricingExample,
    restartHudFromModal,
    openSettingsManagement,
    openSettingsReloadConfirm,
    reloadHudFromModal,
    restartCodexFromModal,
    installDesktopOverlayFromModal,
    enableDesktopOverlayFromModal,
    exitHudFromModal,
    checkUpdateFromModal,
    installUpdateFromModal,
    openSettingsExitConfirm,
    runUpdateAction,
    dismissWarningsToday,
    addModelPriceRow,
    openSettingsDiscardConfirm,
    closeSettingsModal,
    applySettingsPayload,
  } = settingsShellDomain;
"""

TEXT = _TEXT_PREFIX + SETTINGS_SUPPORT_PANELS + _TEXT_SUFFIX
# These assembly-only strings otherwise remain alongside the complete TEXT
# for the lifetime of the main process. Public renderer bytes stay identical.
del _TEXT_PREFIX, _TEXT_SUFFIX

__all__ = ["TEXT"]
