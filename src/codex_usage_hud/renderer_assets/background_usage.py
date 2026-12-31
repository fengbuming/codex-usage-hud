"""Renderer background usage domain asset."""

TEXT = r"""
  function createBackgroundUsageDomain(ctx, shared) {
      let backgroundUsagePolicySeq = 0;
      let ambientBackgroundMinimized = false;
      let backgroundUsagePolicyTimeoutId = 0;
      let backgroundUsageJumpEventId = "";
      let sessionBackground = null;
      let ambientBackground = null;
      let ambientRecords = [];
      let backgroundHoverTimer = 0;
      let backgroundLeaveTimer = 0;
      let gitMutationCache = null;
      let unsubscribeGitMutations = null;
      const observedGitMutations = new WeakSet();
      const gitMutationFeatures = new Map([
        ["generate-commit-message", "commit_message"],
        ["generate-pull-request-message", "pull_request_message"],
        ["generate-commit-pull-request-message", "commit_pull_request_message"],
      ]);

      function observeGitMutation({ type, action, mutation } = {}) {
        if (type !== "updated" || action?.type !== "pending" || !mutation
          || observedGitMutations.has(mutation)) return;
        const key = mutation.options?.mutationKey;
        if (!Array.isArray(key)) return;
        const [surface, operation, cwd, hostId, conversationId] = key;
        const featureKey = gitMutationFeatures.get(operation);
        const sessionId = typeof conversationId === "string" ? conversationId.replace(/^local:/, "") : "";
        if (surface !== "vscode" || hostId !== "local" || !featureKey || !cwd
          || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(sessionId)) return;
        if (submitBackgroundUsageCommand("recordBackgroundGitAction", { featureKey, sessionId, cwd })) {
          observedGitMutations.add(mutation);
        }
      }

      function connectGitMutationCache() {
        if (gitMutationCache) return;
        const root = document.getElementById("root");
        const key = root && Object.keys(root).find((name) => name.startsWith("__reactContainer$"));
        const container = root?.[key];
        const queue = [window.__codexRoot?._internalRoot?.current || container?.stateNode?.current || container];
        const seen = new Set();
        for (let cursor = 0; cursor < queue.length && cursor < 2000; cursor += 1) {
          const fiber = queue[cursor];
          if (!fiber || seen.has(fiber)) continue;
          seen.add(fiber);
          const props = fiber.memoizedProps;
          for (const client of [props?.client, props?.value?.queryClient, props?.value, props?.scope?.queryClient]) {
            if (typeof client?.getMutationCache !== "function") continue;
            const cache = client.getMutationCache();
            if (typeof cache?.subscribe !== "function") continue;
            unsubscribeGitMutations = cache.subscribe(observeGitMutation);
            gitMutationCache = cache;
            return;
          }
          queue.push(fiber.child, fiber.sibling);
        }
      }

      function clearBackgroundUsagePolicyTimeout() {
        ctx.lifecycle.clearTimeout(backgroundUsagePolicyTimeoutId);
        backgroundUsagePolicyTimeoutId = 0;
      }

      function scheduleBackgroundUsagePolicyTimeout(requestId) {
        clearBackgroundUsagePolicyTimeout();
        backgroundUsagePolicyTimeoutId = ctx.lifecycle.timeout(
          "background_usage_policy",
          () => {
            if (requestId !== backgroundUsageState.policyRequestId) return;
            backgroundUsagePolicyTimeoutId = 0;
            backgroundUsageState.policyRequestId = "";
            backgroundUsageState.policyPending = false;
            backgroundUsageState.policyLoading = false;
            backgroundUsageState.policyError = "后台任务控制请求超时，请重试。";
            syncBackgroundUsagePanel();
          },
          backgroundUsageRequestTimeoutMs,
        );
      }

      function backgroundUsagePolicyKey(detail) {
        return `${String(detail?.featureKey || "")}\u0000${String(detail?.eventId || "")}`;
      }

      function backgroundUsageBridgeUrl() {
        return String(currentPayload()?.backgroundUsageBridgeUrl || "").trim();
      }

      function backgroundUsageEndpoint(suffix = "") {
        const bridge = backgroundUsageBridgeUrl();
        if (!bridge) return null;
        try {
          const url = new URL(bridge, window.location.href);
          url.pathname = url.pathname.replace(
            /\/background-usage\/?$/,
            `/background-usage${suffix}`,
          );
          return url;
        } catch (_) {
          return null;
        }
      }

      function submitBackgroundUsageCommand(action, payload = {}) {
        if (!ctx.bindings.available(settingsCommandBindingName)) return "";
        const requestId = `background-${Date.now()}-${Math.random().toString(36).slice(2)}`;
        try {
          ctx.bindings.send(settingsCommandBindingName, {
            id: requestId,
            createdAt: Date.now(),
            action,
            ...payload,
            requestId,
          });
          return requestId;
        } catch (error) {
          backgroundUsageState.error = `用量总览命令提交失败：${error?.message || error}`;
          return "";
        }
      }

      // Legacy contract marker: function readThemeStorage

      function backgroundUsageFormatCost(value) {
        if (value === null || value === undefined || !Number.isFinite(Number(value))) {
          return "估算不可用";
        }
        const amount = Number(value);
        const digits = amount >= 10 ? 2 : amount >= 1 ? 3 : 6;
        return `估算 $${amount.toFixed(digits).replace(/0+$/, "").replace(/\.$/, "")}`;
      }

      function normalizeBackgroundUsageRange(value) {
        const normalized = String(value || "today").trim().toLowerCase();
        return new Set(["today", "7d", "30d", "all"]).has(normalized)
          ? normalized
          : "today";
      }

      function renderBackgroundUsageNotification(root, payload) {
        const notification = sessionBackgroundNotification(payload);
        const visible = !!notification?.records.length;
        const signature = notification
          ? JSON.stringify([notification.sessionId, backgroundRecordsSignature(notification.records)]) : "";
        if (sessionBackground && (!visible || notification.sessionId !== sessionBackground.sessionId)) {
          closeSessionBackground(root);
        }
        root.querySelectorAll('[data-action="background-usage-open-notification"]').forEach((button) => {
          button.dataset.visible = String(visible);
          if (!visible) button.dataset.active = "false";
          if (visible && button.dataset.signature !== signature && !document.hidden && button.getClientRects().length) {
            button.dataset.active = "true";
          }
          button.dataset.signature = signature;
          const collapsed = button.closest(".codex-usage-hud-collapsed");
          const header = button.closest(".codex-usage-hud-panel-header");
          if (collapsed) collapsed.dataset.notificationVisible = String(visible);
          if (header) header.dataset.notificationVisible = String(visible);
          button.setAttribute("aria-hidden", String(!visible));
          button.setAttribute("aria-expanded", String(sessionBackground?.anchor === button));
          button.tabIndex = visible ? 0 : -1;
          const label = visible ? "查看关联中的后台工作" : "关联后台工作";
          button.title = label;
          button.setAttribute("aria-label", label);
        });
        renderAmbientBackground(root, payload);
        if (sessionBackground) syncSessionBackground(root, notification);
      }

      function backgroundRecordsSignature(records) {
        // Reading a record only changes its acknowledgement fields. Such a
        // change must not restart a visual signal or create a new task to clear.
        return JSON.stringify(records.map((record) => [
          record.eventId, record.lastSeenAt, record.requestCount, record.totalTokens,
        ]));
      }

      function ambientBackgroundRecords(payload) {
        const records = payload?.backgroundUsageNotification?.ambientRecords;
        return Array.isArray(records)
          ? records.filter((record) => record && typeof record === "object" && record.eventId)
          : [];
      }

      function backgroundPopoverRows(records, action, linked = false) {
        const now = Date.now();
        return records.map((record) => {
          const eventId = String(record?.eventId || "").trim();
          if (!eventId) return "";
          const label = String(record?.featureLabel || "后台任务");
          const models = Array.isArray(record?.models) && record.models.length
            ? record.models.join(" + ") : "未知模型";
          const timestamp = String(record?.lastSeenAt || "");
          const minutes = Math.max(0, Math.floor((now - Date.parse(timestamp)) / 60000));
          const time = minutes < 1 ? "刚刚" : minutes < 60 ? `${minutes} 分钟前`
            : backgroundUsageTime(timestamp, { compact: true });
          const subtitle = linked ? `与此会话相关 · ${models}` : models;
          return `<button type="button" data-action="${action}" data-event-id="${escapeHtml(eventId)}" title="${escapeHtml(label)}">
            <span><strong>${escapeHtml(label)}</strong><small title="${escapeHtml(subtitle)}">${escapeHtml(subtitle)}</small></span>
            <time datetime="${escapeHtml(timestamp)}" title="${escapeHtml(backgroundUsageTime(timestamp))}">${escapeHtml(time)}</time>
          </button>`;
        }).join("");
      }

      function renderAmbientBackground(root, payload) {
        if (payload?.cachedPreview) return;
        const controls = root.querySelector("[data-background-ambient-controls]");
        const popup = root.querySelector("[data-background-ambient]");
        if (!controls || !popup) return;
        const records = ambientBackgroundRecords(payload);
        ambientRecords = records;
        const visible = records.length > 0;
        const signature = backgroundRecordsSignature(records);
        const previousSignature = controls.dataset.signature || "";
        controls.dataset.visible = String(visible);
        const trace = root.querySelector("[data-background-ambient-trace]");
        controls.dataset.signature = signature;
        if (!visible) {
          ambientBackgroundMinimized = false;
          positionAmbientBackground(root);
          return;
        }
        if (ambientBackground) {
          const body = popup.querySelector("[data-background-ambient-body]");
          const markup = backgroundPopoverRows(records, "background-ambient-open-record");
          if (body && ambientBackground.markup !== markup) {
            const focusId = document.activeElement?.closest?.('[data-action="background-ambient-open-record"]')?.dataset.eventId;
            body.innerHTML = markup;
            ambientBackground.markup = markup;
            if (focusId) Array.from(body.querySelectorAll("[data-event-id]"))
              .find((button) => button.dataset.eventId === focusId)?.focus({ preventScroll: true });
          }
        }
        if (signature !== previousSignature || ambientBackground) positionAmbientBackground(root);
        if (signature !== previousSignature && !document.hidden && trace && !trace.hidden) {
          trace.dataset.pulse = "true";
        }
      }

      function positionAmbientBackground(root) {
        const controls = root.querySelector("[data-background-ambient-controls]");
        if (!controls) return;
        const panel = root.querySelector('[data-panel="request"]');
        const bounds = panel?.getBoundingClientRect();
        const trace = root.querySelector("[data-background-ambient-trace]");
        const available = controls.dataset.visible === "true" && bounds?.width > 0 && bounds?.height > 0
          && panel.dataset.awaitingChrome !== "true" && root.dataset.hudReady !== "false";
        const showShelf = available && !ambientBackgroundMinimized;
        const showRestore = available && ambientBackgroundMinimized;
        controls.hidden = !showShelf;
        if (trace) trace.hidden = !showShelf;
        root.querySelectorAll('[data-action="background-usage-open-ambient-collapsed"]').forEach((button) => {
          button.dataset.visible = String(showRestore);
          button.setAttribute("aria-hidden", String(!showRestore));
          button.tabIndex = showRestore ? 0 : -1;
        });
        if (!showShelf) {
          if (trace) trace.dataset.pulse = "false";
          closeAmbientBackground(root);
          return;
        }
        const top = bounds.top >= 42 ? bounds.top - 30 : Math.max(8, Math.min(innerHeight - 30, bounds.bottom + 8));
        const left = Math.max(8, Math.min(bounds.right - 12, innerWidth - 8) - controls.offsetWidth);
        controls.style.left = `${left}px`;
        controls.style.top = `${top}px`;
        if (trace) {
          trace.style.left = `${left}px`;
          trace.style.top = `${top - 2}px`;
        }
        if (!ambientBackground) return;
        const popup = root.querySelector("[data-background-ambient]");
        if (popup) positionBackgroundPopup(popup, controls.getBoundingClientRect());
      }

      function closeAmbientBackground(root, restoreFocus = false) {
        if (!ambientBackground) return false;
        cancelBackgroundHover();
        const { anchor, preview } = ambientBackground;
        ambientBackground = null;
        const popup = root.querySelector("[data-background-ambient]");
        const shouldRestoreFocus = restoreFocus && (!preview || popup?.contains(document.activeElement));
        if (popup) popup.hidden = true;
        root.querySelectorAll('[data-action="background-usage-open-ambient"]').forEach((button) =>
          button.setAttribute("aria-expanded", "false"));
        if (shouldRestoreFocus) anchor.focus({ preventScroll: true });
        return true;
      }

      function toggleAmbientBackground(root, anchor, preview = false) {
        cancelBackgroundHover();
        if (ambientBackground) {
          if (preview) return;
          if (ambientBackground.preview) {
            ambientBackground.preview = false;
            root.querySelector("[data-background-ambient-body] [data-event-id]")?.focus({ preventScroll: true });
            return;
          }
          closeAmbientBackground(root);
          return;
        }
        closeSessionBackground(root);
        const popup = root.querySelector("[data-background-ambient]");
        if (!ambientRecords.length || !popup) return;
        ambientBackground = { anchor, preview, markup: "" };
        anchor.setAttribute("aria-expanded", "true");
        popup.hidden = false;
        const body = popup.querySelector("[data-background-ambient-body]");
        ambientBackground.markup = backgroundPopoverRows(ambientRecords, "background-ambient-open-record");
        body.innerHTML = ambientBackground.markup;
        positionAmbientBackground(root);
        if (!preview) body.querySelector("[data-event-id]")?.focus({ preventScroll: true });
      }

      function collapseAmbientBackground(root) {
        ambientBackgroundMinimized = true;
        positionAmbientBackground(root);
        Array.from(root.querySelectorAll('[data-action="background-usage-open-ambient-collapsed"]'))
          .find((button) => button.getClientRects().length)?.focus({ preventScroll: true });
      }

      function restoreCollapsedAmbientBackground(root) {
        ambientBackgroundMinimized = false;
        positionAmbientBackground(root);
        const shelf = root.querySelector('[data-action="background-usage-open-ambient"]');
        if (shelf?.getClientRects().length) toggleAmbientBackground(root, shelf);
      }

      function openAmbientBackgroundRecord(root, eventId) {
        const normalized = String(eventId || "").trim();
        if (!ambientBackground || !normalized || !ambientRecords.some((record) => String(record?.eventId || "") === normalized)) return;
        closeAmbientBackground(root, true);
        if (!submitSettingsCommand({ action: "openBackgroundUsage", eventId: normalized }, "", { quiet: true })) {
          renderSettingsModal("backgroundUsage", "无法打开所选后台记录。");
        }
      }

      function sessionBackgroundNotification(payload) {
        const notification = payload?.backgroundUsageNotification;
        return !payload?.newSession && !payload?.pendingSession && !payload?.cachedPreview
          && notification?.sessionId && notification.sessionId === payload?.sessionId
          && Array.isArray(notification.records) ? notification : null;
      }

      function cancelBackgroundHover() {
        ctx.lifecycle.clearTimeout(backgroundHoverTimer);
        ctx.lifecycle.clearTimeout(backgroundLeaveTimer);
        backgroundHoverTimer = 0;
        backgroundLeaveTimer = 0;
      }

      const backgroundSurfaceSelector = '[data-session-background], [data-background-ambient], [data-action="background-usage-open-notification"], [data-action="background-usage-open-ambient"], [data-action="background-usage-open-ambient-collapsed"], [data-action="background-usage-collapse-ambient"]';

      function backgroundPointerOver(root, event) {
        if (event.pointerType !== "mouse") return;
        const surface = event.target?.closest?.(backgroundSurfaceSelector);
        if (!surface || !root.contains(surface) || surface.contains(event.relatedTarget)) return;
        cancelBackgroundHover();
        const action = surface.dataset.action;
        if (action !== "background-usage-open-ambient" && action !== "background-usage-open-notification") return;
        if ((sessionBackground && !sessionBackground.preview) || (ambientBackground && !ambientBackground.preview)) return;
        backgroundHoverTimer = ctx.lifecycle.timeout("background_hover", () => {
          backgroundHoverTimer = 0;
          if (action === "background-usage-open-ambient") toggleAmbientBackground(root, surface, true);
          else toggleSessionBackground(root, surface, true);
        }, 220);
      }

      function backgroundPointerOut(root, event) {
        if (event.pointerType !== "mouse") return;
        const surface = event.target?.closest?.(backgroundSurfaceSelector);
        if (!surface || !root.contains(surface) || surface.contains(event.relatedTarget)) return;
        if (event.relatedTarget?.closest?.(backgroundSurfaceSelector)) return;
        cancelBackgroundHover();
        if (!sessionBackground?.preview && !ambientBackground?.preview) return;
        backgroundLeaveTimer = ctx.lifecycle.timeout("background_leave", () => {
          backgroundLeaveTimer = 0;
          if (sessionBackground?.preview) closeSessionBackground(root);
          if (ambientBackground?.preview) closeAmbientBackground(root);
        }, 200);
      }

      function positionBackgroundPopup(popup, bounds) {
        popup.style.left = `${Math.max(8, Math.min(bounds.right - popup.offsetWidth, innerWidth - popup.offsetWidth - 8))}px`;
        const above = Math.max(0, Math.min(innerHeight, bounds.top) - 8);
        const below = Math.max(0, innerHeight - Math.max(0, bounds.bottom) - 8);
        const openAbove = above >= Math.min(popup.scrollHeight, 220) || above >= below;
        popup.style.maxHeight = `${Math.min(280, Math.max(0, (openAbove ? above : below) - 8))}px`;
        popup.style.top = `${openAbove ? Math.max(8, bounds.top - 8 - popup.offsetHeight) : Math.max(8, bounds.bottom + 8)}px`;
      }

      function positionSessionBackground(root) {
        positionAmbientBackground(root);
        if (!sessionBackground) return;
        const popup = root.querySelector("[data-session-background]");
        if (!popup) {
          closeSessionBackground(root);
          return;
        }
        const anchor = sessionBackground.anchor;
        const panel = anchor.closest('[data-panel="request"]');
        const bounds = panel?.getBoundingClientRect();
        if (!bounds?.width || !bounds.height || (anchor.getClientRects && !anchor.getClientRects().length)) {
          closeSessionBackground(root);
          return;
        }
        positionBackgroundPopup(popup, bounds);
      }

      function closeSessionBackground(root, restoreFocus = false) {
        if (!sessionBackground) return false;
        cancelBackgroundHover();
        const { anchor, preview } = sessionBackground;
        sessionBackground = null;
        const popup = root.querySelector("[data-session-background]");
        const shouldRestoreFocus = restoreFocus && (!preview || popup?.contains(document.activeElement));
        if (popup) popup.hidden = true;
        root.querySelectorAll('[data-action="background-usage-open-notification"]').forEach((button) =>
          button.setAttribute("aria-expanded", "false"));
        if (shouldRestoreFocus) anchor.focus({ preventScroll: true });
        return true;
      }

      function syncSessionBackground(root, notification) {
        const popup = root.querySelector("[data-session-background]");
        if (!popup || !sessionBackground || !notification) return;
        const body = popup.querySelector("[data-session-background-body]");
        const state = sessionBackground;
        const markup = backgroundPopoverRows(notification.records, "session-background-open-record", true);
        if (state.markup !== markup) {
          const focusId = document.activeElement?.closest?.('[data-action="session-background-open-record"]')?.dataset.eventId;
          body.innerHTML = markup;
          state.markup = markup;
          if (focusId) {
            Array.from(body.querySelectorAll('[data-action="session-background-open-record"]'))
              .find((button) => button.dataset.eventId === focusId)?.focus({ preventScroll: true });
          }
          positionSessionBackground(root);
        }
      }

      function toggleSessionBackground(root, anchor, preview = false) {
        cancelBackgroundHover();
        if (sessionBackground) {
          if (preview) return;
          if (sessionBackground.preview) {
            sessionBackground.preview = false;
            root.querySelector("[data-session-background-body] [data-event-id]")?.focus({ preventScroll: true });
            return;
          }
          closeSessionBackground(root);
          return;
        }
        closeAmbientBackground(root);
        const payload = currentPayload();
        const notification = sessionBackgroundNotification(payload);
        const popup = root.querySelector("[data-session-background]");
        if (!notification?.records.length || !popup) return;
        sessionBackground = { sessionId: notification.sessionId, anchor, preview };
        anchor.setAttribute("aria-expanded", "true");
        popup.hidden = false;
        syncSessionBackground(root, notification);
        if (!preview) popup.querySelector("[data-event-id]")?.focus({ preventScroll: true });
      }

      function openSessionBackgroundRecord(root, eventId) {
        const notification = sessionBackgroundNotification(currentPayload());
        if (!sessionBackground || notification?.sessionId !== sessionBackground.sessionId) return;
        if (!notification.records.some((record) => record.eventId === eventId)) return;
        closeSessionBackground(root, true);
        if (!submitSettingsCommand({ action: "openBackgroundUsage", eventId }, "", { quiet: true })) {
          renderSettingsModal("backgroundUsage", "无法打开所选后台记录。");
        }
      }

      function markBackgroundUsageEventViewed(eventId) {
        const normalized = String(eventId || "").trim();
        if (!normalized) return;
        const data = backgroundUsageState.data;
        if (data && Array.isArray(data.events)) {
          backgroundUsageState.data = {
            ...data,
            events: data.events.map((event) => (
              String(event?.eventId || "") === normalized
                ? { ...event, unread: false }
                : event
            )),
          };
        }
        if (
          backgroundUsageState.detail
          && String(backgroundUsageState.detail?.eventId || "") === normalized
        ) {
          backgroundUsageState.detail = {
            ...backgroundUsageState.detail,
            unread: false,
          };
        }
      }

      function backgroundUsageTime(value, { compact = false } = {}) {
        const parsed = new Date(String(value || ""));
        if (Number.isNaN(parsed.getTime())) return "--";
        return parsed.toLocaleString([], compact
          ? { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }
          : { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
      }

      function backgroundUsageRedactedPrompt(value) {
        return String(value || "")
          .replace(/([A-Za-z]:\\Users\\)[^\\/\r\n]+/gi, "$1[user]")
          .replace(/(\/Users\/)[^\/\r\n]+/g, "$1[user]")
          .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[email]");
      }

      function backgroundUsageWorkdirAssociationText(value) {
        const normalized = String(value || "").trim();
        return normalized === "verified_session"
          ? "已验证关联会话"
          : normalized === "log_observed"
          ? "仅日志观察"
          : "未记录";
      }

      function backgroundUsageListRow({ label, meta, count, tokens, cost, priced, requests, attributes, unread = false }) {
        const coverage = priced < requests ? `已计价 ${priced}/${requests} 笔` : "";
        return `<button type="button" class="codex-usage-hud-overview-list-row" ${attributes}>
          <span class="codex-usage-hud-overview-row-title">
            <strong>${escapeHtml(label)}${unread ? ' <span class="codex-usage-hud-overview-unread" aria-label="未查看">•</span>' : ""}</strong>
            <small title="${escapeHtml(meta)}">${escapeHtml(meta)}</small>
          </span>
          <span>${Number(count || 0).toLocaleString()}</span>
          <span>${escapeHtml(usageInsightsFormatTokens(tokens))}</span>
          <span title="${escapeHtml(coverage)}">${escapeHtml(usageOverviewFormatCost(cost))}
            ${coverage ? `<small>${escapeHtml(coverage)}</small>` : ""}</span>
          <span class="codex-usage-hud-overview-chevron" aria-hidden="true"></span>
        </button>`;
      }

      function backgroundUsageEventHtml(event) {
        const eventId = String(event?.eventId || "");
        const selected = !!eventId && eventId === backgroundUsageState.selectedEventId;
        const detail = selected ? backgroundUsageState.detail : null;
        const eventTime = backgroundUsageTime(event?.lastSeenAt, { compact: true });
        return backgroundUsageListRow({
          label: eventTime,
          meta: event.models?.join(" · ") || "未知模型",
          count: event.requestCount,
          tokens: event.totalTokens,
          cost: event.estimatedCostUsd,
          priced: event.pricedRequestCount,
          requests: event.requestCount,
          unread: event.unread === true,
          attributes: `data-action="background-usage-select" data-event-id="${escapeHtml(eventId)}" aria-expanded="${selected}"`,
        }) + (selected ? `<div class="codex-usage-hud-overview-inline-detail" data-background-usage-detail-loaded="${!!detail}">
          ${detail ? '<div class="codex-usage-hud-overview-detail-note">该记录的完整请求</div>' : ""}
          ${backgroundUsageDetailHtml(detail)}
        </div>` : "");
      }

      function backgroundUsageGroupHtml(group) {
        return backgroundUsageListRow({
          label: group.featureLabel,
          meta: group.models?.join(" · ") || "未知模型",
          count: group.eventCount,
          tokens: group.totalTokens,
          cost: group.estimatedCostUsd,
          priced: group.pricedRequestCount,
          requests: group.requestCount,
          attributes: `data-action="background-usage-feature" data-usage-feature="${escapeHtml(group.featureKey)}"`,
        });
      }

      function backgroundUsageDetailHtml(detail) {
        if (backgroundUsageState.detailLoading && !detail) {
          return '<div class="codex-usage-hud-background-empty">正在读取请求明细...</div>';
        }
        if (!detail || typeof detail !== "object") {
          return '<div class="codex-usage-hud-background-empty">选择一项后台任务查看请求明细。</div>';
        }
        const models = Array.isArray(detail.models) ? detail.models.filter(Boolean) : [];
        const requests = Array.isArray(detail.requests) ? detail.requests : [];
        const detailTime = backgroundUsageTime(detail.lastSeenAt, { compact: true });
        const detailTimeTitle = backgroundUsageTime(detail.lastSeenAt);
        const rawPrompt = String(detail.prompt || "");
        const redactedPrompt = backgroundUsageRedactedPrompt(rawPrompt);
        const promptText = backgroundUsageState.promptExpanded
          ? rawPrompt
          : `${redactedPrompt.slice(0, 520)}${redactedPrompt.length > 520 ? "\n…" : ""}`;
        const requestRows = requests.map((request, index) => `
          <div class="codex-usage-hud-background-request">
            <span>${escapeHtml(backgroundUsageTime(request?.occurredAt, { compact: true }))}</span>
            <span class="codex-usage-hud-background-request-endpoint">POST ${escapeHtml(request?.endpoint || "/responses")}</span>
            <span title="${escapeHtml(request?.model || "")}">${escapeHtml(request?.model || "未知模型")}</span>
            <strong>${escapeHtml(humanizeTokens(request?.totalTokens || 0))}</strong>
            <span>${escapeHtml(backgroundUsageFormatCost(request?.estimatedCostUsd))}</span>
            <span class="codex-usage-hud-background-request-index">#${index + 1}</span>
          </div>
        `).join("");
        const processText = String(detail.processUuid || "");
        const threadText = String(detail.threadId || detail.eventId || "");
        const sourceSessions = Array.isArray(detail.relatedSessionIds) ? detail.relatedSessionIds : [detail.relatedSessionId].filter(Boolean);
        const ownerText = sourceSessions.join("\n");
        const eventId = String(detail.eventId || "").trim();
        const workdir = String(detail.cwd || "").trim();
        const workdirAvailable = detail?.workdirAvailable === true;
        const workdirAssociation = backgroundUsageWorkdirAssociationText(detail?.workdirAssociation);
        const policy = backgroundUsageState.policy && typeof backgroundUsageState.policy === "object" ? backgroundUsageState.policy : null;
        const capability = String(policy?.capability || "");
        const verification = String(policy?.verificationState || "");
        const canDisable = policy?.canDisable === true;
        const canEnable = policy?.canEnable === true;
        const disabled = capability === "unsupported" || capability === "unknown";
        const desiredState = String(policy?.desiredState || "enabled");
        const effectiveState = backgroundUsagePolicyEffectiveState(policy);
        const isDisabled = effectiveState === "disabled";
        const actionState = backgroundUsagePolicyTargetState(policy);
        const displayDisabled = isDisabled;
        const label = backgroundUsageState.policyPending
          ? "正在提交..."
          : actionState === "enabled"
          ? "启用此类任务"
          : "禁用此类任务";
        const policyButton = detail?.classificationState !== "source_pending"
          && policy && !disabled && (canDisable || canEnable)
          ? `<button type="button" class="codex-usage-hud-background-policy-switch" role="switch" aria-checked="${displayDisabled ? "false" : "true"}" aria-label="${escapeHtml(label)}" data-action="background-usage-policy" data-feature-key="${escapeHtml(String(detail.featureKey || "unknown"))}" data-event-id="${escapeHtml(eventId)}" title="${escapeHtml(String(policy?.message || ""))}" ${backgroundUsageState.policyPending ? "disabled" : ""}><span class="codex-usage-hud-background-policy-switch-track" aria-hidden="true"><span class="codex-usage-hud-background-policy-switch-thumb"></span></span><span class="codex-usage-hud-background-policy-switch-label">${escapeHtml(label)}</span></button>`
          : "";
        const policyMessage = backgroundUsageState.policyLoading
          ? "正在读取后台任务控制能力..."
          : backgroundUsageState.policyError || String(policy?.message || "");
        const workdirHtml = workdir && eventId && workdirAvailable
          ? `<button type="button" class="codex-usage-hud-background-workdir-link" data-action="background-usage-open-workdir" data-event-id="${escapeHtml(eventId)}" aria-label="打开记录时运行目录 ${escapeHtml(workdir)}" title="记录时运行目录 · ${escapeHtml(workdirAssociation)} · ${escapeHtml(workdir)}">${escapeHtml(workdir)}</button>`
          : `<strong title="${workdir ? `记录时运行目录 · ${escapeHtml(workdirAssociation)} · 当前目录不可用` : "未记录运行目录"}">${escapeHtml(workdir || "--")}</strong>`;
        const detailLabel = String(detail.featureLabel || "未知后台任务");
        const detailEnLabel = String(detail.featureEnLabel || "").trim();
        const detailPurpose = String(detail.featurePurpose || "").trim();
        const detailTitle = detailEnLabel
          ? `${detailLabel}（${detailEnLabel}）`
          : detailLabel;
        const sourcePending = detail?.classificationState === "source_pending";
        const sourceHint = String(detail?.sourceHint || "");
        const detailSubText = sourcePending
          ? sourceHint === "codex_memory_workdir"
            ? "运行目录命中本机 Codex 记忆目录，较可能是记忆后台任务；原始任务标签缺失，仍待确认。"
            : "已记录请求用量；当前日志缺少可确认具体后台功能的来源特征。"
          : detailPurpose
          ? `由 Codex App 官方 agent 工具在后台发起的请求 · 官方作用：${detailPurpose}`
          : "由 Codex App 官方 agent 工具在后台发起的请求";
        return `
          <div class="codex-usage-hud-background-detail-head">
            <div>
              <h3>${escapeHtml(detailTitle)}</h3>
              <span class="codex-usage-hud-background-detail-sub">${escapeHtml(detailSubText)}</span>
            </div>
            ${policyButton}
          </div>
          <div class="codex-usage-hud-background-detail-grid">
            <div><span>模型</span><strong>${escapeHtml(models.join(" + ") || "未知")}</strong></div>
            <div><span>请求</span><strong>${Number(detail.requestCount || 0).toLocaleString()} 次</strong></div>
            <div title="${escapeHtml(threadText)}"><span>线程</span><strong>${escapeHtml(threadText ? `…${threadText.slice(-12)}` : "--")}</strong></div>
            <div title="${escapeHtml(ownerText || processText)}"><span>关联会话</span><strong>${sourceSessions.length ? sourceSessions.map(id => `<button type="button" class="codex-usage-hud-background-workdir-link" data-action="background-usage-open-session" data-event-id="${escapeHtml(eventId)}" data-session-id="${escapeHtml(id)}" title="${escapeHtml(id)}">…${escapeHtml(String(id).slice(-12))}</button>`).join(" ") : "待追溯"}</strong></div>
            <div class="codex-usage-hud-background-detail-wide"><span>时段</span><strong>${escapeHtml(backgroundUsageTime(detail.firstSeenAt))} - ${escapeHtml(backgroundUsageTime(detail.lastSeenAt))}</strong></div>
            <div class="codex-usage-hud-background-detail-wide" title="${escapeHtml(workdir)}"><span>记录时运行目录 · ${escapeHtml(workdirAssociation)}</span>${workdirHtml}</div>
          </div>
          ${policyMessage ? `<div class="codex-usage-hud-background-policy-message" role="status">${escapeHtml(policyMessage)}</div>` : ""}
          <section class="codex-usage-hud-background-requests">
            <div class="codex-usage-hud-background-section-title">请求明细 <span>${requests.length}</span></div>
            <div class="codex-usage-hud-background-request-list">${requestRows || '<div class="codex-usage-hud-background-empty">没有可用请求明细。</div>'}</div>
          </section>
          ${rawPrompt ? `
            <section class="codex-usage-hud-background-prompt">
              <div class="codex-usage-hud-background-section-title">
                <span>请求内容</span>
                <span>
                  <button type="button" class="codex-usage-hud-settings-link" data-action="background-usage-toggle-prompt">${backgroundUsageState.promptExpanded ? "收起原文" : "展开原文"}</button>
                  <button type="button" class="codex-usage-hud-settings-link" data-action="background-usage-copy-prompt">复制原文</button>
                </span>
              </div>
              <pre data-expanded="${backgroundUsageState.promptExpanded}">${escapeHtml(promptText)}</pre>
            </section>
          ` : ""}
        `;
      }

      function backgroundUsageSessionRankingMode() {
        return backgroundUsageState.scope === "sessions" ? backgroundUsageState.rankBy : "";
      }

      function backgroundUsageSessionRankingRange() {
        if (backgroundUsageState.range === "today") return "today";
        if (backgroundUsageState.range === "30d") return "month";
        return "week";
      }

      function backgroundUsageSessionRankingDetailHtml(session, mode) {
        if (!session || typeof session !== "object") {
          return '<div class="codex-usage-hud-background-empty">选择一个会话查看用量汇总。</div>';
        }
        const sessionId = String(session?.id || session?.sessionId || "");
        const actionable = (session?.actionable === true || session?.canActivate === true) && !!sessionId;
        const coverage = session?.costCoverage && typeof session.costCoverage === "object"
          ? session.costCoverage
          : {};
        const totalEvents = Math.max(0, Number(coverage?.totalEventCount || 0));
        const pricedEvents = Math.max(0, Number(coverage?.pricedEventCount || 0));
        const completeCost = coverage?.hasCompleteCost !== false && (!totalEvents || pricedEvents >= totalEvents);
        const title = usageInsightsRankLabel(session, "sessions");
        const latestEventAt = String(session?.latestEventAt || "");
        const workdir = String(session?.workdirName || "").trim();
        const workdirPath = String(session?.workdir || "").trim();
        const workdirText = workdir || workdirPath || "--";
        const workdirHtml = workdirPath && sessionId
          ? `<button type="button" class="codex-usage-hud-background-workdir-link" data-action="usage-insights-open-workdir" data-usage-session-id="${escapeHtml(sessionId)}" aria-label="打开工作目录 ${escapeHtml(workdirPath)}" title="${escapeHtml(workdirPath)}">${escapeHtml(workdirText)}</button>`
          : `<strong>${escapeHtml(workdirText)}</strong>`;
        const modelNames = usageInsightsSessionModelNames(session);
        const modelText = modelNames.join("、") || "未知模型";
        const costText = usageInsightsFormatCost(session?.costUsd);
        const costNote = completeCost ? "HUD 本地估算" : (session?.costUsd == null ? "费用不可估" : "费用部分可估");
        return `
          <div class="codex-usage-hud-background-detail-head">
            <div>
              <h3>${escapeHtml(title)}</h3>
              <span class="codex-usage-hud-background-detail-sub">会话用量 · 本地聚合</span>
            </div>
            ${actionable ? '<button type="button" class="codex-usage-hud-settings-action" data-action="usage-insights-session" data-usage-session-id="' + escapeHtml(sessionId) + '" data-target-title="' + escapeHtml(title) + '" data-workdir="' + escapeHtml(workdir) + '">打开会话</button>' : '<span class="codex-usage-hud-background-status">仅统计</span>'}
          </div>
          <div class="codex-usage-hud-background-detail-grid">
            <div><span>Provider</span><strong>${escapeHtml(session?.provider ? providerRegistryDisplayName(currentPayload()?.settings, session.provider) : "未知")}</strong></div>
            <div><span>Tokens</span><strong>${escapeHtml(usageInsightsFormatTokens(session?.tokens ?? session?.totalTokens))}</strong></div>
            <div><span>输入</span><strong>${escapeHtml(usageInsightsFormatTokens(session?.inputTokens))}</strong></div>
            <div><span>缓存命中</span><strong>${escapeHtml(usageInsightsFormatRatio(session?.cacheRatio))}</strong></div>
            <div><span>金额</span><strong>${escapeHtml(costText)}</strong></div>
            <div><span>费用覆盖</span><strong>${escapeHtml(costNote)}</strong></div>
            <div><span>已计价请求</span><strong>${Math.min(pricedEvents, totalEvents).toLocaleString()} / ${totalEvents.toLocaleString()}</strong></div>
            <div><span>最近活动</span><strong>${escapeHtml(latestEventAt ? backgroundUsageTime(latestEventAt, { compact: true }) : "--")}</strong></div>
            <div class="codex-usage-hud-background-detail-full" title="${escapeHtml(modelText)}"><span>使用模型${modelNames.length > 1 ? `（${modelNames.length} 个）` : ""}</span><strong>${escapeHtml(modelText)}</strong></div>
            <div class="codex-usage-hud-background-detail-full" title="${escapeHtml(workdirPath || workdir)}"><span>工作目录</span>${workdirHtml}</div>
          </div>
          <section class="codex-usage-hud-background-requests">
            <div class="codex-usage-hud-background-section-title"><span>${escapeHtml(mode === "cost" ? "金额排名" : "用量排名")}</span><span>${escapeHtml(mode === "cost" ? costText : `${usageInsightsFormatTokens(session?.tokens ?? session?.totalTokens)} tokens`)}</span></div>
            <div class="codex-usage-hud-insights-meta">会话详情只展示本地聚合统计；打开会话后可继续查看原对话。</div>
          </section>
        `;
      }

      function usageOverviewProviderLabel(key) {
        if (!key || key === "unknown") return "未知供应商";
        return providerRegistryDisplayName(currentPayload()?.settings, key);
      }

      function usageOverviewHeading(scope, count, providers) {
        const range = backgroundUsageState.range;
        const ranges = [["today", "今天"], ["7d", "近 7 天"], ["30d", "近 30 天"]];
        if (range === "all") ranges.push(["all", "全部"]);
        const scopes = [
          ["sessions", "会话", null],
          ["background", "已识别后台", count?.backgroundEventCount],
          ["source_pending", "来源待确认", count?.sourcePendingEventCount],
        ];
        const registry = currentPayload()?.settings?.provider_registry || {};
        const selected = backgroundUsageState.provider;
        const keys = Array.from(new Set([...providers.map((row) => row.provider), ...Object.keys(registry), selected]))
          .filter(Boolean).sort((a, b) => (a === "unknown") - (b === "unknown") || usageOverviewProviderLabel(a).localeCompare(usageOverviewProviderLabel(b)));
        const view = backgroundUsageState.view;
        const detailLabel = scope === "sessions" ? "高消耗会话" : scope === "source_pending" ? "待确认用量明细" : "后台用量明细";
        return `<header class="codex-usage-hud-overview-heading">
          <div><h2>用量总览</h2>
            <div class="codex-usage-hud-overview-filters">
              <div class="codex-usage-hud-overview-controls codex-usage-hud-overview-segments" role="group" aria-label="日期范围">
                ${ranges.map(([key, label]) => `<button type="button" data-action="background-usage-range" data-background-range="${key}" aria-pressed="${range === key}">${label}</button>`).join("")}
              </div>
              <span class="codex-usage-hud-overview-provider-filter" data-filtered="${!!selected}">
                <select class="codex-usage-hud-overview-provider-select" data-usage-provider-select="true" aria-label="筛选供应商">
                  <option value="">全部供应商</option>
                  ${keys.map((key) => `<option value="${escapeHtml(key)}" ${selected === key ? "selected" : ""}>${escapeHtml(usageOverviewProviderLabel(key))}</option>`).join("")}
                </select>
              </span>
            </div>
          </div>
          <div class="codex-usage-hud-overview-navigation">
            <div class="codex-usage-hud-overview-tabs" role="tablist" aria-label="查看内容">
              ${[["overview", "总览"], ["ranking", detailLabel]].map(([key, label]) => `
                <button type="button" id="${rootId}-usage-${key}" role="tab" aria-controls="${rootId}-usage-panel"
                  aria-selected="${view === key}" tabindex="${view === key ? 0 : -1}" data-action="background-usage-view" data-usage-view="${key}">${label}</button>`).join("")}
            </div>
            <div class="codex-usage-hud-overview-controls codex-usage-hud-overview-sources" role="group" aria-label="用量来源">
              ${scopes.map(([key, label, value]) => `<button type="button" data-action="background-usage-scope" data-usage-scope="${key}" aria-pressed="${scope === key}">${label}${Number(value) > 0 ? ` <small>${Number(value).toLocaleString()}</small>` : ""}</button>`).join("")}
            </div>
          </div>
        </header>`;
      }

      function usageOverviewProviderRows(overview, range) {
        if (!overview?.byProvider) return usageInsightsRangeData(overview, range).providers;
        return Object.entries(overview.byProvider).flatMap(([provider, view]) => {
          const totals = view[range]?.totals || {};
          return totals.tokens || totals.costCoverage?.totalEventCount ? [{ provider, ...totals }] : [];
        });
      }

      function usageOverviewBody(total, data, range, providers) {
        const selected = backgroundUsageState.provider;
        const combined = providers.reduce((sum, row) => sum + (Number(row.costUsd) || 0), 0);
        const rows = [...providers].sort((a, b) => (b.costUsd ?? -1) - (a.costUsd ?? -1)).map((row) => {
          const name = usageOverviewProviderLabel(row.provider);
          const width = combined > 0 ? Math.max(0, Math.min(100, 100 * (Number(row.costUsd) || 0) / combined)) : 0;
          return `<button type="button" class="codex-usage-hud-overview-provider-row" data-action="background-usage-provider"
            data-usage-provider="${escapeHtml(row.provider)}" aria-pressed="${selected === row.provider}">
            <span class="codex-usage-hud-overview-provider-icon" aria-hidden="true">${escapeHtml(row.provider === "unknown" ? "?" : [...name][0]?.toUpperCase())}</span>
            <span><span class="codex-usage-hud-overview-provider-line"><span title="${escapeHtml(name)}">${escapeHtml(name)}</span>
              <strong data-unpriced="${row.costUsd == null}">${escapeHtml(row.costUsd == null ? "待估" : usageOverviewFormatCost(row.costUsd))}</strong></span>
              <span class="codex-usage-hud-overview-provider-share" aria-hidden="true"><i style="width:${width}%"></i></span></span>
            <span class="codex-usage-hud-overview-chevron" aria-hidden="true"></span></button>`;
        }).join("");
        return `<div class="codex-usage-hud-overview-board">
          <section class="codex-usage-hud-overview-summary">
            ${total}
            <div class="codex-usage-hud-overview-section-head"><h3>费用走势</h3><small>${backgroundUsageState.range === "all" ? "近 30 天" : "按日"} · USD</small></div>
            ${usageOverviewTrend(data, range)}
          </section>
          <section class="codex-usage-hud-overview-providers" aria-label="供应商分布">
            <div class="codex-usage-hud-overview-section-head"><h3>供应商分布</h3>
              ${selected ? '<button type="button" class="codex-usage-hud-settings-link" data-action="background-usage-provider" data-usage-provider="">查看全部</button>' : ""}
            </div>
            <p>按估算费用占比</p>
            ${rows ? `<div class="codex-usage-hud-overview-provider-list">${rows}</div>`
              : '<div class="codex-usage-hud-overview-empty" data-empty="providers">本期暂无供应商用量</div>'}
          </section>
        </div>`;
      }

      function selectBackgroundUsageProvider(provider) {
        if (provider === backgroundUsageState.provider) return;
        backgroundUsageState.provider = provider;
        backgroundUsageState.selectedSessionId = "";
        collapseBackgroundUsageDetail();
        void loadBackgroundUsage();
      }

      function usageOverviewPanel(scope, count, providers, content, busy) {
        return `<div class="codex-usage-hud-background codex-usage-hud-overview" data-background-usage-root="true"
          data-background-usage-filter-key="${escapeHtml(backgroundUsageFilterKey())}" aria-busy="${busy}">
          ${usageOverviewHeading(scope, count, providers)}
          <div class="codex-usage-hud-overview-content" id="${rootId}-usage-panel" role="tabpanel"
            aria-labelledby="${rootId}-usage-${backgroundUsageState.view}" tabindex="0">${content}</div>
        </div>`;
      }

      function usageOverviewFormatCost(amount) {
        return Number(amount) === 0 && amount != null ? "$0.00" : usageInsightsFormatCost(amount);
      }

      function usageOverviewTotal(label, amount, tokens, count, countUnit, coverage, { feature = "" } = {}) {
        const priced = Number(coverage?.pricedEventCount || 0);
        const requests = Number(coverage?.totalEventCount || 0);
        const cost = amount == null ? '费用待估'
          : `<span aria-hidden="true">$</span>${escapeHtml(usageOverviewFormatCost(amount).slice(1))}`;
        return `<div class="codex-usage-hud-overview-total">
          <div class="codex-usage-hud-overview-estimate">
            <div><span>${escapeHtml(label)}</span>
              ${feature ? '<button type="button" class="codex-usage-hud-settings-link" data-action="background-usage-feature" data-usage-feature="">全部功能</button>' : "<small>USD</small>"}
            </div>
            <strong data-unpriced="${amount == null}" aria-label="${escapeHtml(amount == null ? "费用待估" : usageOverviewFormatCost(amount) + " USD")}">${cost}</strong>
          </div>
          <div class="codex-usage-hud-overview-meta"><span><b>${escapeHtml(usageInsightsFormatTokens(tokens))}</b> Tokens</span>
            <span>${Number(count || 0).toLocaleString()} ${countUnit}</span>
            ${requests > 0 ? `<span class="codex-usage-hud-overview-coverage" data-partial="${priced < requests}">已计价 ${priced.toLocaleString()}/${requests.toLocaleString()} 笔</span>` : ""}
          </div>
        </div>`;
      }

      function usageOverviewTrend(data, range) {
        const limit = range === "today" ? 1 : range === "week" ? 7 : 30;
        const days = Array.isArray(data?.dailyTrend) ? data.dailyTrend.slice(-limit) : [];
        const amounts = days.map((day) => day?.costUsd == null ? null : Number(day.costUsd));
        if (!amounts.some((amount) => Number.isFinite(amount) && amount > 0)) {
          const hasUsage = days.some((day) => Number(day?.costCoverage?.totalEventCount) > 0);
          const hasPricedUsage = days.some((day) => Number(day?.costCoverage?.pricedEventCount) > 0);
          const message = hasPricedUsage ? "本期已计价费用为 $0.00" : hasUsage ? "本期费用待估" : "本期暂无费用记录";
          return `<div class="codex-usage-hud-overview-empty" data-empty="trend">${message}</div>`;
        }
        const peak = Math.max(...amounts.map((amount) => Number.isFinite(amount) ? amount : 0));
        const exponent = 10 ** Math.floor(Math.log10(peak / 3));
        const step = [1, 2, 2.5, 5, 10].find((size) => size * exponent >= peak / 3) || 10;
        const interval = step * exponent;
        const ceiling = interval * 3;
        const axis = [ceiling, interval * 2, interval, 0].map((value) =>
          `<span>$${Number(value.toPrecision(3)).toLocaleString(undefined, { maximumFractionDigits: 4 })}</span>`).join("");
        return `<figure class="codex-usage-hud-overview-chart" aria-label="每日估算费用">
          <div class="codex-usage-hud-overview-bars" data-dense="${days.length > 7}">
            ${days.map((day, index) => {
              const amount = amounts[index];
              const coverage = day.costCoverage || {};
              const indicated = Number(coverage.pricedEventCount || 0) < Number(coverage.totalEventCount || 0);
              const value = amount == null ? "费用待估" : usageOverviewFormatCost(amount);
              const label = `${day.date} · ${amount == null && !coverage.totalEventCount ? "无用量" : value}${indicated && amount != null ? "（部分请求未计价）" : ""}`;
              const showDate = days.length <= 7 || index === days.length - 1 || (index % 7 === 0 && index < days.length - 3);
              const height = Number.isFinite(amount) ? 100 * amount / ceiling : 0;
              return `<button type="button" class="codex-usage-hud-overview-day" aria-label="${escapeHtml(label)}" data-latest="${index === days.length - 1}" data-partial="${indicated}" style="--bar-height:${height.toFixed(2)}%">
                <span aria-hidden="true"></span><small aria-hidden="true">${showDate ? escapeHtml(String(day.date).slice(5).replace("-", "/")) : ""}</small>
                <span class="codex-usage-hud-overview-chart-tip" aria-hidden="true">${escapeHtml(label)}</span>
              </button>`;
            }).join("")}
          </div>
          <div class="codex-usage-hud-overview-chart-axis" aria-hidden="true">${axis}</div>
        </figure>`;
      }

      function backgroundUsageSessionRankingPanelHtml() {
        const mode = backgroundUsageSessionRankingMode();
        const data = usageInsightsFromPayload();
        const overview = data?.overview || data;
        const provider = backgroundUsageState.provider;
        const selectedView = provider ? overview?.byProvider?.[provider] : overview;
        const state = String(data?.state || data?.status || "").toLowerCase();
        const range = backgroundUsageSessionRankingRange();
        const scoped = usageInsightsRangeData(selectedView, range);
        const providers = usageOverviewProviderRows(overview, range);
        const totals = scoped.totals;
        const sessions = scoped[mode === "cost" ? "topSessionsByCost" : "topSessionsByUsage"];
        const count = Number(totals.sessionCount || 0).toLocaleString();
        const selectedId = backgroundUsageState.selectedSessionId;
        const selected = sessions.find((item) => String(item?.id || item?.sessionId || "") === selectedId);
        const error = String(data?.error || usageInsightsState.error || "");
        const loading = !data || state === "idle" || state === "loading";
        const unavailable = error || state === "error" || state === "failed";
        const total = usageOverviewTotal("会话估算费用", totals.costUsd ?? (totals.tokens || scoped.costCoverage.totalEventCount ? null : 0),
          totals.tokens, totals.sessionCount, "个会话", scoped.costCoverage);
        const rankingRows = backgroundUsageState.view === "ranking" ? sessions.map((session, index) => {
          const id = String(session?.id || session?.sessionId || "");
          const title = usageInsightsRankLabel(session, "sessions");
          const value = mode === "cost" ? usageOverviewFormatCost(session.costUsd) : usageInsightsFormatTokens(session.tokens);
          const modelProviders = [...new Set((session.models || []).map((model) => model.provider).filter(Boolean))];
          const names = (provider ? [provider] : modelProviders.length ? modelProviders : [session.provider]).map(usageOverviewProviderLabel).join("、");
          return `<button type="button" class="codex-usage-hud-overview-rank-row" data-action="background-usage-session-select"
            data-usage-session-id="${escapeHtml(id)}" aria-pressed="${!!id && id === selectedId}" ${id ? "" : "disabled"}>
            <span class="codex-usage-hud-overview-rank-index">${index + 1}</span>
            <span class="codex-usage-hud-overview-rank-title" title="${escapeHtml(title)}">${escapeHtml(title)}</span>
            <span class="codex-usage-hud-overview-rank-provider" title="${escapeHtml(names)}">${escapeHtml(names)}</span><strong>${escapeHtml(value)}</strong>
            <span class="codex-usage-hud-overview-chevron" aria-hidden="true"></span>
          </button>`;
        }).join("") : "";
        const content = unavailable
            ? `<div class="codex-usage-hud-background-error" role="alert">${escapeHtml(error || "会话用量读取失败。")}</div>`
            : loading ? '<div class="codex-usage-hud-background-empty" role="status">正在汇总会话用量…</div>'
            : backgroundUsageState.view === "overview" ? usageOverviewBody(total, selectedView, range, providers)
            : `<div class="codex-usage-hud-overview-session">
                <section><div class="codex-usage-hud-overview-section-head"><small>显示 ${sessions.length} 个 · 共 ${count} 个会话</small>
                  <div class="codex-usage-hud-overview-controls codex-usage-hud-overview-segments" role="group" aria-label="排行依据">
                    <button type="button" data-action="background-usage-sort" data-usage-sort="cost" aria-pressed="${mode === "cost"}">估算费用</button>
                    <button type="button" data-action="background-usage-sort" data-usage-sort="usage" aria-pressed="${mode === "usage"}">Tokens</button>
                  </div></div>
                  ${rankingRows ? `<div class="codex-usage-hud-overview-list-group">
                    <div class="codex-usage-hud-overview-rank-label"><span>排名</span><span>会话</span><span>供应商</span><span>${mode === "cost" ? "估算费用" : "Tokens"}</span><span aria-hidden="true"></span></div>
                    <div class="codex-usage-hud-overview-rank-scroll" data-overview-rank-mode="${mode}"
                      tabindex="0" role="region" aria-label="高消耗会话排名">${rankingRows}</div>
                  </div>` : '<div class="codex-usage-hud-overview-empty" data-empty="detail">本期没有可排行的会话</div>'}
                </section>
                ${selected ? `<section class="codex-usage-hud-overview-rank-detail" data-session-ranking-detail="true">${backgroundUsageSessionRankingDetailHtml(selected, mode)}</section>` : ""}
              </div>`;
        return usageOverviewPanel("sessions", provider ? null : scoped.background, providers, content, loading && !unavailable);
      }

      function backgroundUsagePanelHtml() {
        if (backgroundUsageSessionRankingMode()) return backgroundUsageSessionRankingPanelHtml();
        const scope = backgroundUsageState.scope || "background";
        const pending = scope === "source_pending";
        const feature = backgroundUsageState.feature;
        const grouped = !pending && !feature;
        const counts = usageInsightsRangeData(usageInsightsFromPayload(), backgroundUsageSessionRankingRange()).background;
        const data = backgroundUsageState.loadedFilterKey === backgroundUsageFilterKey() ? backgroundUsageState.data : null;
        const summary = data?.summary || {};
        const events = data?.events || [];
        const featureLabel = feature
          ? data?.filters?.features?.find((item) => item.key === feature)?.label || events[0]?.featureLabel
          : "";
        const error = backgroundUsageState.error || (!backgroundUsageBridgeUrl() ? "后台用量当前不可用。" : "");
        const busy = !error && (!data || backgroundUsageState.loading);
        const coverage = { pricedEventCount: summary.pricedRequestCount, totalEventCount: summary.requestCount };
        const selected = events.find((event) => event.eventId === backgroundUsageState.selectedEventId);
        const showDetail = backgroundUsageState.view === "ranking" || error || busy;
        const rows = !showDetail ? "" : grouped
          ? (data?.featureGroups || []).map((group) => backgroundUsageGroupHtml(group)
            + (selected?.featureKey === group.featureKey ? backgroundUsageEventHtml(selected) : "")).join("")
          : events.map(backgroundUsageEventHtml).join("");
        const omitted = !grouped && events.length < Number(summary.eventCount);
        const activeCount = pending ? "sourcePendingEventCount" : "backgroundEventCount";
        const sourceCounts = data && !feature ? { ...counts, [activeCount]: summary.eventCount } : counts;
        const providers = data?.providers || backgroundUsageState.data?.providers || [];
        const range = backgroundUsageState.range === "all" ? "month" : backgroundUsageSessionRankingRange();
        const label = pending ? "待确认记录估算费用" : featureLabel ? `${featureLabel}估算费用` : "已识别后台估算费用";
        const total = usageOverviewTotal(label, summary.estimatedCostUsd, summary.totalTokens,
          summary.eventCount, "条记录", coverage, { feature });
        const detail = `<section class="codex-usage-hud-overview-list" aria-label="${pending ? "待确认记录" : "后台用量记录"}">
            ${feature ? '<button type="button" class="codex-usage-hud-settings-link" data-action="background-usage-feature" data-usage-feature="">‹ 全部功能</button>' : ""}
            ${error ? `<div class="codex-usage-hud-background-error" role="alert">${escapeHtml(error)}</div>` : ""}
            ${rows ? `<div class="codex-usage-hud-overview-list-group"><div class="codex-usage-hud-overview-list-label">
              <span>${grouped ? "后台功能" : "记录时间"}</span><span>${grouped ? "记录数" : "请求数"}</span>
              <span>Tokens</span><span>估算费用</span><span aria-hidden="true"></span>
            </div>${rows}</div>` : !error ? `<div class="codex-usage-hud-overview-empty" data-empty="detail" role="status">${busy ? "正在读取后台用量…" : "本期暂无记录"}</div>` : ""}
            ${omitted ? `<p class="codex-usage-hud-overview-detail-note">显示最近 ${events.length} 条，共 ${summary.eventCount} 条</p>` : ""}
          </section>`;
        const content = showDetail ? detail : usageOverviewBody(total, data, range, providers);
        return usageOverviewPanel(scope,
          backgroundUsageState.range === "all" || backgroundUsageState.provider ? null : sourceCounts,
          providers, content, busy);
      }

      function backgroundUsageFilterKey() {
        return JSON.stringify([
          backgroundUsageState.range,
          backgroundUsageState.scope,
          backgroundUsageState.feature,
          backgroundUsageState.model,
          backgroundUsageState.provider,
        ]);
      }

      function captureBackgroundUsageScrollPositions() {
        const modal = document.getElementById(settingsModalId);
        const body = modal?.querySelector?.(".codex-usage-hud-settings-body");
        const panel = body?.querySelector?.('[data-background-usage-root="true"]');
        if (!body || !panel) return;
        const filterKey = String(panel.dataset.backgroundUsageFilterKey || "");
        const content = panel.querySelector(".codex-usage-hud-overview-content");
        const ranking = panel.querySelector("[data-overview-rank-mode]");
        if (filterKey && content) backgroundUsageBodyScrollTops.set(filterKey + content.getAttribute("aria-labelledby"), content.scrollTop);
        if (ranking) backgroundUsageRankScrollTops.set(filterKey + ranking.dataset.overviewRankMode, ranking.scrollTop);
      }

      function restoreBackgroundUsageScrollPositions() {
        const modal = document.getElementById(settingsModalId);
        const body = modal?.querySelector?.(".codex-usage-hud-settings-body");
        const panel = body?.querySelector?.('[data-background-usage-root="true"]');
        if (!body || !panel) return;
        const filterKey = String(panel.dataset.backgroundUsageFilterKey || "");
        const content = panel.querySelector(".codex-usage-hud-overview-content");
        const ranking = panel.querySelector("[data-overview-rank-mode]");
        if (content) content.scrollTop = backgroundUsageBodyScrollTops.get(filterKey + content.getAttribute("aria-labelledby")) || 0;
        if (ranking) ranking.scrollTop = backgroundUsageRankScrollTops.get(filterKey + ranking.dataset.overviewRankMode) || 0;
        if (backgroundUsageJumpEventId !== backgroundUsageState.selectedEventId) backgroundUsageJumpEventId = "";
        if (backgroundUsageJumpEventId) {
          const row = content?.querySelector('[data-action="background-usage-select"][aria-expanded="true"]');
          if (row?.dataset.eventId === backgroundUsageJumpEventId) {
            backgroundUsageJumpEventId = "";
            row.scrollIntoView({ block: "start" });
            row.focus({ preventScroll: true });
          }
        }
      }

      function clearBackgroundUsageRequestTimeout(kind) {
        if (kind === "query") {
          ctx.lifecycle.clearTimeout(backgroundUsageQueryTimeoutId);
          backgroundUsageQueryTimeoutId = 0;
          return;
        }
        ctx.lifecycle.clearTimeout(backgroundUsageDetailTimeoutId);
        backgroundUsageDetailTimeoutId = 0;
      }

      function scheduleBackgroundUsageRequestTimeout(kind, requestId, eventId = "") {
        clearBackgroundUsageRequestTimeout(kind);
        const onTimeout = () => {
          if (kind === "query") {
            if (requestId !== backgroundUsageState.queryRequestId) return;
            backgroundUsageQueryTimeoutId = 0;
            backgroundUsageState.loading = false;
            backgroundUsageState.error = "用量总览读取超时，请重试。";
          } else {
            if (
              requestId !== backgroundUsageState.detailRequestId
              || eventId !== backgroundUsageState.selectedEventId
            ) return;
            backgroundUsageDetailTimeoutId = 0;
            backgroundUsageState.detailLoading = false;
            backgroundUsageState.error = "请求明细读取超时，请重试。";
          }
          syncBackgroundUsagePanel();
        };
        const timeoutId = ctx.lifecycle.timeout(
          "background_usage_request",
          onTimeout,
          backgroundUsageRequestTimeoutMs,
        );
        if (kind === "query") backgroundUsageQueryTimeoutId = timeoutId;
        else backgroundUsageDetailTimeoutId = timeoutId;
      }

      async function fetchBackgroundUsageWithTimeout(url, options = {}) {
        const controller = new AbortController();
        const releaseAbort = ctx.teardown.add(
          "background_usage_fetch",
          () => controller.abort(),
        );
        const timeoutId = ctx.lifecycle.timeout(
          "background_usage_fetch",
          () => controller.abort(),
          backgroundUsageRequestTimeoutMs,
        );
        try {
          return await fetch(url, {
            cache: "no-store",
            ...options,
            signal: controller.signal,
          });
        } finally {
          ctx.lifecycle.clearTimeout(timeoutId);
          releaseAbort(false);
        }
      }

      function syncBackgroundUsagePanel() {
        if (!ctx.lifecycle.active()) return;
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden || settingsActiveTab !== "backgroundUsage") return;
        const body = modal.querySelector(".codex-usage-hud-settings-body");
        if (!body) return;
        const focusSelector = "[data-action], [data-overview-rank-mode], [data-usage-provider-select], .codex-usage-hud-overview-day";
        const focused = document.activeElement?.closest?.(focusSelector);
        const focusKey = (node) => JSON.stringify([node.dataset, node.getAttribute("aria-label")]);
        const key = focused && body.contains(focused) ? focusKey(focused) : "";
        captureBackgroundUsageScrollPositions();
        body.innerHTML = backgroundUsagePanelHtml();
        restoreBackgroundUsageScrollPositions();
        if (key) {
          const replacement = Array.from(body.querySelectorAll(focusSelector)).find((node) => focusKey(node) === key);
          (replacement || (focused?.dataset.action === "background-usage-provider"
            ? body.querySelector("[data-usage-provider-select]") : null))?.focus({ preventScroll: true });
        }
      }

      function collapseBackgroundUsageDetail() {
        backgroundUsageDetailSeq += 1;
        clearBackgroundUsageRequestTimeout("detail");
        clearBackgroundUsagePolicyTimeout();
        backgroundUsageState.selectedEventId = "";
        backgroundUsageState.detail = null;
        backgroundUsageState.detailRequestId = "";
        backgroundUsageState.detailLoading = false;
        backgroundUsageState.policyRequestId = "";
        backgroundUsageState.error = "";
      }

      async function loadBackgroundUsageDetail(eventId, { markViewed = false } = {}) {
        const normalized = String(eventId || "").trim();
        const url = backgroundUsageEndpoint("/detail");
        if (!normalized || backgroundUsageSessionRankingMode()) return;
        const requestSeq = ++backgroundUsageDetailSeq;
        backgroundUsageState.detailLoading = true;
        backgroundUsageState.promptExpanded = false;
        clearBackgroundUsageRequestTimeout("detail");
        backgroundUsageState.detailRequestId = "";
        syncBackgroundUsagePanel();
        const bindingRequestId = submitBackgroundUsageCommand(
          "backgroundUsageDetail",
          { eventId: normalized, markViewed: markViewed === true },
        );
        if (bindingRequestId) {
          backgroundUsageState.detailRequestId = bindingRequestId;
          scheduleBackgroundUsageRequestTimeout("detail", bindingRequestId, normalized);
          return;
        }
        if (!url) {
          backgroundUsageState.detailLoading = false;
          backgroundUsageState.error ||= "用量总览桥接未连接";
          syncBackgroundUsagePanel();
          return;
        }
        url.searchParams.set("eventId", normalized);
        try {
          if (markViewed) {
            const confirmUrl = backgroundUsageEndpoint("/confirm");
            if (!confirmUrl) throw new Error("用量总览确认桥接未连接");
            const confirmResponse = await fetchBackgroundUsageWithTimeout(
              confirmUrl.toString(),
              {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ eventId: normalized }),
              },
            );
            const confirmPayload = await confirmResponse.json();
            if (!confirmResponse.ok || confirmPayload?.status !== "ok") {
              throw new Error(confirmPayload?.message || `HTTP ${confirmResponse.status}`);
            }
          }
          const response = await fetchBackgroundUsageWithTimeout(url.toString());
          const payload = await response.json();
          if (!response.ok || payload?.status !== "ok") {
            throw new Error(payload?.message || `HTTP ${response.status}`);
          }
          if (requestSeq !== backgroundUsageDetailSeq || backgroundUsageState.selectedEventId !== normalized) return;
          backgroundUsageState.detail = payload.backgroundUsageDetail || null;
          void loadBackgroundUsagePolicy(backgroundUsageState.detail);
          if (markViewed && backgroundUsageState.detail?.unread === false) {
            markBackgroundUsageEventViewed(normalized);
          }
          backgroundUsageState.error = "";
        } catch (error) {
          if (requestSeq !== backgroundUsageDetailSeq) return;
          backgroundUsageState.error = error?.name === "AbortError"
            ? "请求明细读取超时，请重试。"
            : `请求明细读取失败：${error?.message || error}`;
        } finally {
          if (requestSeq === backgroundUsageDetailSeq) {
            backgroundUsageState.detailLoading = false;
            syncBackgroundUsagePanel();
          }
        }
      }

      function loadBackgroundUsagePolicy(detail) {
        const featureKey = String(detail?.featureKey || "").trim();
        const eventId = String(detail?.eventId || "").trim();
        if (!featureKey || !eventId) return;
        const requestSeq = ++backgroundUsagePolicySeq;
        const policyKey = backgroundUsagePolicyKey(detail);
        clearBackgroundUsagePolicyTimeout();
        backgroundUsageState.policyRequestId = "";
        backgroundUsageState.policy = null;
        backgroundUsageState.policyError = "";
        backgroundUsageState.policyLoading = true;
        syncBackgroundUsagePanel();
        const requestId = submitBackgroundUsageCommand("backgroundUsagePolicyQuery", { featureKey, eventId });
        if (requestId) {
          backgroundUsageState.policyRequestId = requestId;
          scheduleBackgroundUsagePolicyTimeout(requestId);
          return;
        }
        const url = backgroundUsageEndpoint("/policy");
        if (!url) {
          backgroundUsageState.policyLoading = false;
          backgroundUsageState.policyError = "后台任务控制能力当前不可用。";
          syncBackgroundUsagePanel();
          return;
        }
        url.searchParams.set("feature", featureKey); url.searchParams.set("eventId", eventId);
        void fetchBackgroundUsageWithTimeout(url.toString()).then((response) => response.json().then((payload) => ({ response, payload }))).then(({response, payload}) => {
          if (
            requestSeq !== backgroundUsagePolicySeq
            || backgroundUsagePolicyKey(backgroundUsageState.detail) !== policyKey
          ) return;
          backgroundUsageState.policyLoading = false;
          if (response.ok && payload?.status === "ok") backgroundUsageState.policy = payload.backgroundUsagePolicy || null;
          else backgroundUsageState.policyError = payload?.message || "后台任务控制能力读取失败。";
          syncBackgroundUsagePanel();
        }).catch((error) => {
          if (
            requestSeq !== backgroundUsagePolicySeq
            || backgroundUsagePolicyKey(backgroundUsageState.detail) !== policyKey
          ) return;
          backgroundUsageState.policyLoading = false;
          backgroundUsageState.policyError = `后台任务控制能力读取失败：${error?.message || error}`;
          syncBackgroundUsagePanel();
        });
      }

      function backgroundUsagePolicyTargetState(policy) {
        const desiredState = String(policy?.desiredState || "enabled");
        const verification = String(policy?.verificationState || "");
        if (verification === "requires_user_action") {
          return desiredState;
        }
        const effectiveState = backgroundUsagePolicyEffectiveState(policy);
        return effectiveState === "disabled" ? "enabled" : "disabled";
      }

      function backgroundUsagePolicyEffectiveState(policy) {
        const explicitState = String(policy?.effectiveState || "");
        if (explicitState === "enabled" || explicitState === "disabled") {
          return explicitState;
        }
        const desiredState = String(policy?.desiredState || "enabled");
        const verification = String(policy?.verificationState || "");
        if (verification === "verified") return desiredState;
        if (verification === "requires_user_action") {
          return desiredState === "disabled" ? "enabled" : "disabled";
        }
        return "enabled";
      }

      function backgroundUsagePolicyCopy(detail, desiredState) {
        const featureKey = String(detail?.featureKey || "");
        const featureLabel = String(detail?.featureLabel || "后台任务");
        const disabling = desiredState === "disabled";
        const title = `${disabling ? "禁用" : "启用"}“${featureLabel}”`;
        let body = "";
        if (featureKey === "suggestion_safety") {
          body = disabling
            ? "“建议安全检查”没有独立公开开关。继续操作会打开 Codex 设置；关闭上下文建议后，这条建议链路及其后续安全检查请求也会停止，前台会话不受影响。"
            : "“建议安全检查”没有独立公开开关。继续操作会打开 Codex 设置；启用上下文建议后，这条建议链路及其后续安全检查请求也可以恢复，前台会话不受影响。";
        } else if (featureKey === "memory_consolidation") {
          body = disabling
            ? "将关闭 Codex 的 Memories 总开关。以后新的记忆整理后台任务不会启动；已有后台用量和请求明细会保留，不会被删除或重算。"
            : "将开启 Codex 的 Memories 总开关。以后新的记忆整理后台任务可以恢复；已有后台用量和请求明细不会被删除或重算。";
        } else {
          body = `将打开 Codex 设置以${disabling ? "关闭" : "启用"} Suggested prompts。HUD 当前无法自动读取该开关状态，请以 Codex 设置页显示的状态为准。`;
        }
        return {
          title,
          body,
          confirmLabel: disabling ? "确认禁用" : "确认启用",
        };
      }

      function backgroundUsagePolicyConfirm(detail) {
        const policy = backgroundUsageState.policy || {};
        const featureKey = String(detail?.featureKey || "");
        const desiredState = backgroundUsagePolicyTargetState(policy);
        const copy = backgroundUsagePolicyCopy(detail, desiredState);
        const dialog = settingsDialogRoot(); if (!dialog) return;
        closeSettingsConfirm();
        const layer = document.createElement("div"); layer.className = "codex-usage-hud-settings-confirm-layer"; layer.dataset.settingsConfirm = "true";
        layer.innerHTML = `<div class="codex-usage-hud-settings-confirm-card"><div class="codex-usage-hud-settings-confirm-title">${escapeHtml(copy.title)}</div><div class="codex-usage-hud-settings-confirm-body">${escapeHtml(copy.body)}</div><div class="codex-usage-hud-settings-confirm-actions"><button type="button" class="codex-usage-hud-settings-action" data-action="background-usage-policy-cancel">取消</button><button type="button" class="codex-usage-hud-settings-action" data-primary="true" data-action="background-usage-policy-confirm" data-feature-key="${escapeHtml(featureKey)}" data-event-id="${escapeHtml(String(detail?.eventId || ""))}" data-desired-state="${desiredState}">${escapeHtml(copy.confirmLabel)}</button></div></div>`;
        dialog.appendChild(layer);
      }

      function backgroundUsagePolicyNotice(detail, policy) {
        const dialog = settingsDialogRoot(); if (!dialog) return;
        const disabling = String(policy?.desiredState || "disabled") === "disabled";
        const title = disabling ? "Memories 已禁用" : "Memories 已启用";
        const body = String(policy?.message || "设置已写入并立即更新显示状态。部分 Codex 版本可能需要重启后才会完全采用新配置。");
        closeSettingsConfirm();
        const layer = document.createElement("div");
        layer.className = "codex-usage-hud-settings-confirm-layer";
        layer.dataset.settingsConfirm = "true";
        layer.innerHTML = `<div class="codex-usage-hud-settings-confirm-card"><div class="codex-usage-hud-settings-confirm-title">${escapeHtml(title)}</div><div class="codex-usage-hud-settings-confirm-body">${escapeHtml(body)}</div><div class="codex-usage-hud-settings-confirm-actions"><button type="button" class="codex-usage-hud-settings-action" data-primary="true" data-action="background-usage-policy-cancel">知道了</button></div></div>`;
        dialog.appendChild(layer);
      }

      function applyBackgroundUsagePolicy(featureKey, eventId, desiredState) {
        const requestSeq = ++backgroundUsagePolicySeq;
        const policyKey = `${String(featureKey || "")}\u0000${String(eventId || "")}`;
        clearBackgroundUsagePolicyTimeout();
        backgroundUsageState.policyRequestId = "";
        backgroundUsageState.policyPending = true;
        backgroundUsageState.policyError = desiredState === "disabled"
          ? "正在写入 Codex 禁用设置..."
          : "正在写入 Codex 启用设置...";
        syncBackgroundUsagePanel();
        const command = { featureKey, eventId, desiredState, expectedPolicyRevision: backgroundUsageState.policy?.policyRevision, source: "usage_detail" };
        const requestId = submitBackgroundUsageCommand("backgroundUsagePolicySet", command);
        if (requestId) {
          backgroundUsageState.policyRequestId = requestId;
          scheduleBackgroundUsagePolicyTimeout(requestId);
          return;
        }
        const url = backgroundUsageEndpoint("/policy"); if (!url) { backgroundUsageState.policyPending = false; backgroundUsageState.policyError = "后台任务控制桥接未连接。"; syncBackgroundUsagePanel(); return; }
        void fetchBackgroundUsageWithTimeout(url.toString(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(command) }).then((response) => response.json().then((payload) => ({response, payload}))).then(({response, payload}) => {
          if (
            requestSeq !== backgroundUsagePolicySeq
            || backgroundUsagePolicyKey(backgroundUsageState.detail) !== policyKey
          ) return;
          backgroundUsageState.policyPending = false;
          if (response.ok && payload?.status === "ok") {
            backgroundUsageState.policy = payload.backgroundUsagePolicy || null;
            backgroundUsageState.policyError = String(payload?.backgroundUsagePolicy?.message || "");
            backgroundUsagePolicyNotice(backgroundUsageState.detail, payload.backgroundUsagePolicy);
          } else {
            backgroundUsageState.policyError = payload?.message || "后台任务控制失败。";
          }
          syncBackgroundUsagePanel();
        }).catch((error) => {
          if (
            requestSeq !== backgroundUsagePolicySeq
            || backgroundUsagePolicyKey(backgroundUsageState.detail) !== policyKey
          ) return;
          backgroundUsageState.policyPending = false;
          backgroundUsageState.policyError = `后台任务控制失败：${error?.message || error}`;
          syncBackgroundUsagePanel();
        });
      }

      async function loadBackgroundUsage({ eventId = "", force = false } = {}) {
        if (backgroundUsageSessionRankingMode()) {
          clearBackgroundUsageRequestTimeout("query");
          clearBackgroundUsageRequestTimeout("detail");
          backgroundUsageFetchSeq += 1;
          backgroundUsageDetailSeq += 1;
          backgroundUsageState.queryRequestId = "";
          backgroundUsageState.detailRequestId = "";
          clearBackgroundUsagePolicyTimeout();
          backgroundUsageState.policyRequestId = "";
          backgroundUsageState.loading = false;
          backgroundUsageState.detailLoading = false;
          const insights = usageInsightsFromPayload();
          const state = String(insights?.state || insights?.status || "").toLowerCase();
          if (force || !insights || state === "idle") {
            requestUsageInsightsRefresh({ force });
          }
          syncBackgroundUsagePanel();
          return;
        }
        const url = backgroundUsageEndpoint();
        const revision = Math.max(0, Number(currentPayload()?.backgroundUsageRevision || 0));
        const filterKey = backgroundUsageFilterKey();
        const requestedEventId = String(eventId || backgroundUsageState.selectedEventId || "").trim();
        if (
          !force
          && backgroundUsageState.data
          && backgroundUsageState.loadedRevision === revision
          && backgroundUsageState.loadedFilterKey === filterKey
        ) {
          if (requestedEventId && requestedEventId !== backgroundUsageState.selectedEventId) {
            backgroundUsageState.selectedEventId = requestedEventId;
            backgroundUsageState.detail = null;
            syncBackgroundUsagePanel();
            await loadBackgroundUsageDetail(requestedEventId);
          }
          return;
        }
        const requestSeq = ++backgroundUsageFetchSeq;
        backgroundUsageDetailSeq += 1;
        clearBackgroundUsageRequestTimeout("detail");
        backgroundUsageState.detailRequestId = "";
        backgroundUsageState.detailLoading = false;
        backgroundUsageState.loading = true;
        backgroundUsageState.error = "";
        clearBackgroundUsageRequestTimeout("query");
        backgroundUsageState.queryRequestId = "";
        backgroundUsageState.queryFilterKey = filterKey;
        syncBackgroundUsagePanel();
        const bindingRequestId = submitBackgroundUsageCommand(
          "backgroundUsageQuery",
          {
            filters: {
              range: backgroundUsageState.range,
              scope: backgroundUsageState.scope || "background",
              feature: backgroundUsageState.feature,
              model: backgroundUsageState.model,
              provider: backgroundUsageState.provider,
              eventId: requestedEventId,
            },
          },
        );
        if (bindingRequestId) {
          backgroundUsageState.queryRequestId = bindingRequestId;
          scheduleBackgroundUsageRequestTimeout("query", bindingRequestId);
          return;
        }
        if (!url) {
          backgroundUsageState.loading = false;
          backgroundUsageState.error ||= "用量总览桥接未连接";
          syncBackgroundUsagePanel();
          return;
        }
        url.searchParams.set("range", backgroundUsageState.range);
        url.searchParams.set("scope", backgroundUsageState.scope || "background");
        if (backgroundUsageState.feature) url.searchParams.set("feature", backgroundUsageState.feature);
        if (backgroundUsageState.model) url.searchParams.set("model", backgroundUsageState.model);
        if (backgroundUsageState.provider) url.searchParams.set("provider", backgroundUsageState.provider);
        if (requestedEventId) url.searchParams.set("eventId", requestedEventId);
        try {
          const response = await fetchBackgroundUsageWithTimeout(url.toString());
          const payload = await response.json();
          if (!response.ok || payload?.status !== "ok") {
            throw new Error(payload?.message || `HTTP ${response.status}`);
          }
          if (requestSeq !== backgroundUsageFetchSeq) return;
          backgroundUsageState.data = payload.backgroundUsage || null;
          backgroundUsageState.loadedRevision = revision;
          backgroundUsageState.loadedFilterKey = filterKey;
          const selected = backgroundUsageState.selectedEventId || requestedEventId;
          backgroundUsageState.selectedEventId = payload?.backgroundUsage?.events?.some(
            (event) => event.eventId === selected,
          ) ? selected : "";
          backgroundUsageState.detail = null;
          backgroundUsageState.error = "";
          syncBackgroundUsagePanel();
          if (backgroundUsageState.selectedEventId) {
            await loadBackgroundUsageDetail(backgroundUsageState.selectedEventId);
          }
        } catch (error) {
          if (requestSeq !== backgroundUsageFetchSeq) return;
          backgroundUsageState.error = error?.name === "AbortError"
            ? "用量总览读取超时，请重试。"
            : `用量总览读取失败：${error?.message || error}`;
          backgroundUsageState.data = null;
          backgroundUsageState.detail = null;
          syncBackgroundUsagePanel();
        } finally {
          if (requestSeq === backgroundUsageFetchSeq) {
            backgroundUsageState.loading = false;
            syncBackgroundUsagePanel();
          }
        }
      }

      function backgroundUsageSelectedDetail(responsePayload, eventId) {
        const detail = responsePayload?.selectedDetail;
        if (!detail || typeof detail !== "object") return null;
        const detailEventId = String(detail.eventId || "").trim();
        return detailEventId && detailEventId === eventId ? detail : null;
      }

      function applyBackgroundUsagePayload(root, payload) {
        renderBackgroundUsageNotification(root, payload || {});
        const response = payload?.settingsCommandStatus?.backgroundUsageResponse;
        const openEventId = String(
          payload?.settingsCommandStatus?.backgroundUsageOpenEventId || ""
        ).trim();
        if (response && typeof response === "object") {
          const kind = String(response.kind || "");
          const requestId = String(response.requestId || "");
          const responseError = String(response.error || "");
          if (kind === "query") {
            if (requestId !== backgroundUsageState.queryRequestId) return;
            clearBackgroundUsageRequestTimeout("query");
            backgroundUsageState.loading = false;
            backgroundUsageState.data = response.payload || null;
            backgroundUsageState.loadedRevision = Math.max(
              0,
              Number(response?.payload?.revision ?? payload?.backgroundUsageRevision ?? 0),
            );
            backgroundUsageState.loadedFilterKey = responseError
              ? ""
              : backgroundUsageState.queryFilterKey;
            const selected = backgroundUsageState.selectedEventId;
            backgroundUsageState.selectedEventId = response?.payload?.events?.some(
              (event) => event.eventId === selected,
            ) ? selected : "";
            backgroundUsageState.detail = backgroundUsageSelectedDetail(
              response.payload,
              backgroundUsageState.selectedEventId,
            );
            backgroundUsageState.error = responseError;
            syncBackgroundUsagePanel();
            if (!responseError && backgroundUsageState.selectedEventId) {
              void loadBackgroundUsageDetail(backgroundUsageState.selectedEventId);
            }
            return;
          }
          if (kind === "detail") {
            if (requestId !== backgroundUsageState.detailRequestId) return;
            if (String(response.eventId || "") !== backgroundUsageState.selectedEventId) return;
            clearBackgroundUsageRequestTimeout("detail");
            backgroundUsageState.detailLoading = false;
            backgroundUsageState.detail = response.payload || null;
            void loadBackgroundUsagePolicy(backgroundUsageState.detail);
            if (backgroundUsageState.detail?.unread === false) {
              markBackgroundUsageEventViewed(response.eventId);
            }
            backgroundUsageState.error = responseError;
            syncBackgroundUsagePanel();
            return;
          }
          if (kind === "policyQuery" || kind === "policyApply") {
            if (requestId !== backgroundUsageState.policyRequestId) return;
            clearBackgroundUsagePolicyTimeout();
            backgroundUsageState.policyPending = false;
            backgroundUsageState.policyLoading = false;
            backgroundUsageState.policy = response.payload || null;
            backgroundUsageState.policyError = responseError;
            syncBackgroundUsagePanel();
            if (kind === "policyApply" && !responseError) {
              backgroundUsagePolicyNotice(backgroundUsageState.detail, response.payload);
            }
            return;
          }
          if (kind === "open") {
            clearBackgroundUsageRequestTimeout("query");
            clearBackgroundUsageRequestTimeout("detail");
            backgroundUsageFetchSeq += 1;
            backgroundUsageDetailSeq += 1;
            backgroundUsageState.queryRequestId = "";
            backgroundUsageState.detailRequestId = "";
            backgroundUsageState.range = normalizeBackgroundUsageRange(
              response?.payload?.range,
            );
            backgroundUsageState.feature = "";
            backgroundUsageState.model = "";
            backgroundUsageState.selectedSessionId = "";
            backgroundUsageState.view = "ranking";
            backgroundUsageState.provider = "";
            const eventId = String(response.eventId || openEventId || response?.payload?.selectedEventId || "");
            const preview = backgroundUsageSelectedDetail(response.payload, eventId);
            const opened = preview || response?.payload?.events?.find((record) => record.eventId === eventId);
            backgroundUsageState.scope = opened?.classificationState === "source_pending"
              ? "source_pending" : "background";
            if (backgroundUsageState.scope === "background" && opened?.featureKey) {
              backgroundUsageState.feature = String(opened.featureKey);
            }
            backgroundUsageState.loading = false;
            backgroundUsageState.detailLoading = false;
            backgroundUsageState.data = response.payload || null;
            backgroundUsageState.loadedRevision = Math.max(
              0,
              Number(response?.payload?.revision ?? payload?.backgroundUsageRevision ?? 0),
            );
            backgroundUsageState.loadedFilterKey = "";
            backgroundUsageState.selectedEventId = eventId;
            backgroundUsageJumpEventId = backgroundUsageState.selectedEventId;
            backgroundUsageState.detail = preview;
            backgroundUsageState.promptExpanded = false;
            backgroundUsageState.error = responseError;
            const hasPreview = !!backgroundUsageState.detail;
            renderSettingsModal("backgroundUsage");
            // Auto-located open path: mark the jumped-to event as viewed.
            if (hasPreview && backgroundUsageState.selectedEventId) {
              void loadBackgroundUsageDetail(
                backgroundUsageState.selectedEventId,
                { markViewed: true },
              );
            } else if (backgroundUsageState.selectedEventId) {
              markBackgroundUsageEventViewed(backgroundUsageState.selectedEventId);
              syncBackgroundUsagePanel();
            }
            return;
          }
        }
        if (openEventId) {
          clearBackgroundUsageRequestTimeout("query");
          clearBackgroundUsageRequestTimeout("detail");
          const notification = payload?.backgroundUsageNotification;
          backgroundUsageState.range = normalizeBackgroundUsageRange(
            String(notification?.eventId || "") === openEventId
              ? notification?.range
              : "today",
          );
          backgroundUsageState.feature = "";
          backgroundUsageState.scope = "background";
          backgroundUsageState.model = "";
          backgroundUsageState.selectedSessionId = "";
          backgroundUsageState.view = "ranking";
          backgroundUsageState.provider = "";
          backgroundUsageState.selectedEventId = openEventId;
          backgroundUsageJumpEventId = openEventId;
          backgroundUsageState.data = null;
          backgroundUsageState.detail = null;
          backgroundUsageState.loadedRevision = -1;
          backgroundUsageState.promptExpanded = false;
          // Fallback open path (no correlated open response yet): still mark viewed.
          markBackgroundUsageEventViewed(openEventId);
          renderSettingsModal("backgroundUsage");
          return;
        }
        const modal = document.getElementById(settingsModalId);
        if (!modal || modal.hidden || settingsActiveTab !== "backgroundUsage") return;
        if (backgroundUsageSessionRankingMode()) {
          const insights = usageInsightsFromPayload();
          const state = String(insights?.state || insights?.status || "").toLowerCase();
          if (!insights || state === "idle") {
            void loadBackgroundUsage();
          }
          return;
        }
        const revision = Math.max(0, Number(payload?.backgroundUsageRevision || 0));
        if (!backgroundUsageState.data || backgroundUsageState.loadedRevision !== revision) {
          void loadBackgroundUsage({ force: true });
        }
      }

    function install() {
      connectGitMutationCache();
      ctx.lifecycle.listen("background_usage_git", document, "pointerdown", connectGitMutationCache, true);
      ctx.lifecycle.listen("background_usage_git", document, "keydown", connectGitMutationCache, true);
      ctx.lifecycle.listen("background_usage_ambient", document, "animationend", (event) => {
        if (event.animationName === "codex-usage-hud-background-trace") {
          const trace = event.target?.closest?.(`#${rootId} [data-background-ambient-trace]`);
          if (trace) trace.dataset.pulse = "false";
        }
        if (event.animationName === "codex-usage-hud-background-breathe") {
          const button = event.target?.closest?.(`#${rootId} [data-action="background-usage-open-notification"]`);
          if (button) button.dataset.active = "false";
        }
      });
      ctx.lifecycle.listen("background_usage_ambient", document, "visibilitychange", () => {
        if (!document.hidden) return;
        cancelBackgroundHover();
        const root = document.getElementById(rootId);
        root?.querySelectorAll('[data-active="true"][data-action="background-usage-open-notification"]').forEach((button) => {
          button.dataset.active = "false";
        });
        const trace = root?.querySelector("[data-background-ambient-trace]");
        if (trace) trace.dataset.pulse = "false";
        if (root && sessionBackground?.preview) closeSessionBackground(root);
        if (root && ambientBackground?.preview) closeAmbientBackground(root);
      });
      return true;
    }

    function apply(root, payload) {
      return applyBackgroundUsagePayload(root, payload || {});
    }

    function dispose() {
      cancelBackgroundHover();
      ambientRecords = [];
      ambientBackground = null;
      sessionBackground = null;
      unsubscribeGitMutations?.();
      unsubscribeGitMutations = null;
      gitMutationCache = null;
      clearBackgroundUsagePolicyTimeout();
      return true;
    }

    return {
      install,
      apply,
      dispose,
      backgroundUsageBridgeUrl,
      backgroundUsageEndpoint,
      submitBackgroundUsageCommand,
      backgroundUsageFormatCost,
      normalizeBackgroundUsageRange,
      renderBackgroundUsageNotification,
      toggleAmbientBackground,
      collapseAmbientBackground,
      restoreCollapsedAmbientBackground,
      closeAmbientBackground,
      openAmbientBackgroundRecord,
      backgroundPointerOver,
      backgroundPointerOut,
      toggleSessionBackground,
      closeSessionBackground,
      openSessionBackgroundRecord,
      positionSessionBackground,
      markBackgroundUsageEventViewed,
      backgroundUsageTime,
      backgroundUsageRedactedPrompt,
      backgroundUsageEventHtml,
      backgroundUsageDetailHtml,
      backgroundUsageSessionRankingMode,
      backgroundUsageSessionRankingRange,
      backgroundUsageSessionRankingDetailHtml,
      backgroundUsageSessionRankingPanelHtml,
      backgroundUsagePanelHtml,
      selectBackgroundUsageProvider,
      backgroundUsageFilterKey,
      captureBackgroundUsageScrollPositions,
      restoreBackgroundUsageScrollPositions,
      clearBackgroundUsageRequestTimeout,
      scheduleBackgroundUsageRequestTimeout,
      fetchBackgroundUsageWithTimeout,
      syncBackgroundUsagePanel,
      collapseBackgroundUsageDetail,
      loadBackgroundUsageDetail,
      loadBackgroundUsagePolicy,
      backgroundUsagePolicyTargetState,
      backgroundUsagePolicyEffectiveState,
      backgroundUsagePolicyCopy,
      backgroundUsagePolicyConfirm,
      backgroundUsagePolicyNotice,
      applyBackgroundUsagePolicy,
      loadBackgroundUsage,
      backgroundUsageSelectedDetail,
      applyBackgroundUsagePayload,
    };
  }

  const backgroundUsageDomain = ctx.domains.register(
    "background_usage",
    createBackgroundUsageDomain(ctx, shared),
  );
  const {
    backgroundUsageBridgeUrl,
    backgroundUsageEndpoint,
    submitBackgroundUsageCommand,
    backgroundUsageFormatCost,
    normalizeBackgroundUsageRange,
    renderBackgroundUsageNotification,
    markBackgroundUsageEventViewed,
    backgroundUsageTime,
    backgroundUsageRedactedPrompt,
    backgroundUsageEventHtml,
    backgroundUsageDetailHtml,
    backgroundUsageSessionRankingMode,
    backgroundUsageSessionRankingRange,
    backgroundUsageSessionRankingDetailHtml,
    backgroundUsageSessionRankingPanelHtml,
    backgroundUsagePanelHtml,
    backgroundUsageFilterKey,
    captureBackgroundUsageScrollPositions,
    restoreBackgroundUsageScrollPositions,
    clearBackgroundUsageRequestTimeout,
    scheduleBackgroundUsageRequestTimeout,
    fetchBackgroundUsageWithTimeout,
    syncBackgroundUsagePanel,
    loadBackgroundUsageDetail,
    loadBackgroundUsagePolicy,
    backgroundUsagePolicyTargetState,
    backgroundUsagePolicyEffectiveState,
    backgroundUsagePolicyCopy,
    backgroundUsagePolicyConfirm,
    backgroundUsagePolicyNotice,
    applyBackgroundUsagePolicy,
    loadBackgroundUsage,
    backgroundUsageSelectedDetail,
    applyBackgroundUsagePayload,
  } = backgroundUsageDomain;
"""

__all__ = ["TEXT"]
