"""Resolve the live Codex Desktop App Server RPC from the renderer."""

TEXT = r"""      async function resolveCodexProviderRuntime({ requireProviderControls = true } = {}) {
        // Discover the native manager from loaded modules in both Rspack and
        // Rolldown builds, without pinning chunk IDs or minified exports.
        let managerForHost = resolveCodexProviderRuntime.managerForHost || null;
        let routeDispatcher = resolveCodexProviderRuntime.routeDispatcher || null;
        if (!managerForHost) {
          const assets = Array.from(document.querySelectorAll('link[href], script[src]'))
            .map((node) => node.href || node.src);
          const links = assets.filter((href) => /\/assets\/(?:app-(?:shared|initial|main)|index)-[A-Za-z0-9_-]+\.js$/.test(href));
          const isManagerFactory = (value) => {
            if (typeof value !== "function" || value.length < 2) return false;
            try {
              return Function.prototype.toString.call(value)
                .includes("AppServerManager RPC is unavailable for hostId:");
            } catch (_) { return false; }
          };
          const imported = new Set();
          const loadManagerFactory = async (href) => {
            if (imported.has(href)) return null;
            imported.add(href);
            try {
              const module = await import(href);
              return Object.values(module).find(isManagerFactory) || null;
            } catch (_) { return null; }
          };
          for (const href of assets.filter((href) => /\/assets\/\d+\.[A-Za-z0-9_-]+\.js$/.test(href))) {
            try {
              const module = await import(href);
              // Inspect only initialized module exports. Executing arbitrary
              // factories can register duplicate services or React hooks.
              const cache = module.__webpack_require__?.c;
              if (!cache) continue;
              for (const loaded of Object.values(cache)) {
                const exports = Object.values(loaded?.exports || {});
                managerForHost ||= exports.find(isManagerFactory) || null;
                if (!requireProviderControls) {
                  routeDispatcher ||= exports.find((value) => value && Object.hasOwn(value, "handlers")
                    && typeof value.dispatchHostMessage === "function"
                    && value.handlers?.["navigate-to-route"]?.size) || null;
                }
                if (managerForHost && (requireProviderControls || routeDispatcher)) break;
              }
            } catch (_) { /* Another loaded asset may own the runtime. */ }
            if (managerForHost && (requireProviderControls || routeDispatcher)) break;
          }
          for (const href of links.filter((href) => /\/app-(?:shared|initial)-/.test(href))) {
            if (managerForHost) break;
            managerForHost = await loadManagerFactory(href);
            if (managerForHost) break;
          }
          if (!managerForHost) {
            const queue = links.filter((href) => /\/(?:index|app-main)-/.test(href));
            const visited = new Set();
            while (queue.length && visited.size < 6 && !managerForHost) {
              const href = queue.shift();
              if (visited.has(href)) continue;
              visited.add(href);
              let source;
              try {
                const signal = typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function"
                  ? AbortSignal.timeout(1500) : undefined;
                const response = await fetch(href, { signal });
                if (!response.ok) continue;
                source = await response.text();
              } catch (_) { continue; }
              const dependencies = source.matchAll(/["'`](\.\/app-(?:shared|initial|main)-[A-Za-z0-9_-]+\.js)["'`]/g);
              for (const match of dependencies) {
                const dependency = new URL(match[1], href).href;
                if (/\/app-main-/.test(dependency)) {
                  if (!visited.has(dependency)) queue.push(dependency);
                } else {
                  managerForHost = await loadManagerFactory(dependency);
                  if (managerForHost) break;
                }
              }
            }
          }
        }
        if (!managerForHost) throw new Error("当前 Codex 版本暂时无法自动刷新供应商设置");
        const root = document.getElementById("root");
        const rootKey = root && Object.keys(root).find((key) => key.startsWith("__reactContainer$"));
        const queue = [window.__codexRoot?._internalRoot?.current || root?.[rootKey]?.stateNode?.current];
        const seen = new Set();
        for (let count = 0; count < queue.length && count < 12000; count += 1) {
          const fiber = queue[count];
          if (!fiber || seen.has(fiber)) continue;
          seen.add(fiber);
          queue.push(fiber.child, fiber.sibling);
          const scopes = [fiber.memoizedProps?.value, fiber.memoizedProps?.scope,
            fiber.type?._currentValue, fiber.type?._currentValue2];
          let hook = fiber.memoizedState;
          for (let depth = 0; hook && depth < 100; depth += 1, hook = hook.next) {
            scopes.push(hook.memoizedState, hook.memoizedState?.current);
          }
          for (const scope of scopes) {
            if (!scope?.node || !scope.query || typeof scope.get !== "function" || typeof scope.set !== "function") continue;
            let manager;
            try { manager = managerForHost(scope, "local"); }
            catch (_) { continue; }
            if (typeof manager?.sendRequest !== "function"
              || (requireProviderControls && typeof manager.clearPrewarmedThreads !== "function")) continue;
            // Resolve the live scope again on each request so replaced backends are never reused.
            resolveCodexProviderRuntime.managerForHost = managerForHost;
            resolveCodexProviderRuntime.routeDispatcher = routeDispatcher;
            return { manager, scope, routeDispatcher };
          }
        }
        throw new Error("Codex 界面尚未准备好，请稍后重试切换");
      }

"""

__all__ = ["TEXT"]
