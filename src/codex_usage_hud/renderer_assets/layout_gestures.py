"""Static raw Renderer layout asset fragment."""

TEXT = r"""
      function beginGesture(event, name, action, edge = "", toggleOnTap = false) {
        if (layoutGeometryFrozen()) return;
        const panel = document.querySelector(`#${rootId} [data-panel="${name}"]`);
        if (!panel) return;
        const rect = panel.getBoundingClientRect();
        const expanded = panel.dataset.expanded === "true";
        const startState = getPanelState(name);
        // A session switch queues a few settling passes so the native footer
        // can finish mounting. Once the user starts a gesture, those passes
        // must yield to the user's geometry for this session.
        for (const timer of (window[settleTimerName] || [])) {
          ctx.lifecycle.clearTimeout(timer);
        }
        window[settleTimerName] = [];
        const startHeight = desiredHeight(name, startState, expanded, rect.height);
        const startAnchor = name === "top"
          ? topAnchor(startHeight, startState.width)
          : requestAnchor(startHeight, startState.width);
        const gestureScope = ctx.lifecycle.scope("layout_gesture");
        const DRAG_THRESHOLD = 4;
        const gesture = {
          action,
          edge: edge || "right",
          name,
          expanded,
          anchor: startAnchor,
          startX: event.clientX,
          startY: event.clientY,
          left: rect.left,
          top: rect.top,
          width: rect.width,
          height: rect.height,
          toggleOnTap,
          moved: !toggleOnTap,
        };
        const move = (nextEvent) => {
          const dx = nextEvent.clientX - gesture.startX;
          const dy = nextEvent.clientY - gesture.startY;
          // When the gesture started on a tap-toggle target, wait for real movement
          // before treating it as a drag, so a plain click still toggles.
          if (!gesture.moved) {
            if (Math.abs(dx) <= DRAG_THRESHOLD && Math.abs(dy) <= DRAG_THRESHOLD) return;
            gesture.moved = true;
            // Real drag started: swallow the trailing click so it doesn't toggle.
            if (gesture.toggleOnTap) window.__codexHudDragSuppressClick = true;
          }
          if (gesture.action === "move") {
            // The rect under the pointer is authoritative during a move. A
            // stale persisted width must not snap request back before the
            // user can drag it.
            const width = desiredWidth(name, {}, gesture.expanded, gesture.width, gesture.anchor.maxWidth);
            const height = desiredHeight(name, getPanelState(name), gesture.expanded, gesture.height);
            const left = clamp(gesture.left + dx, 8, Math.max(8, innerWidth - width - 8));
            const top = clamp(gesture.top + dy, 8, Math.max(8, innerHeight - height - 8));
            applyRect(panel, left, top, width, height);
            setPanelState(name, manualPatchFor(name, left, top, width, gesture.anchor, {
              manual: true,
              width: Math.round(width),
            }));
          } else {
            const minWidth = minWidthFor(name, gesture.expanded);
            const minHeight = minHeightFor(name, gesture.expanded);
            const resizeFromLeft = gesture.edge === "left" || gesture.edge.endsWith("-left");
            const maxWidthFromViewport = resizeFromLeft
              ? Math.max(minWidth, gesture.width + gesture.left - 8)
              : Math.max(minWidth, innerWidth - gesture.left - 8);
            const maxWidth = gesture.anchor.maxWidth || maxWidthFromViewport;
            const widthBase = resizeFromLeft ? (gesture.width - dx) : (gesture.width + dx);
            const width = clamp(widthBase, minWidth, Math.max(minWidth, maxWidth));
            const left = resizeFromLeft ? (gesture.left + gesture.width - width) : gesture.left;
            let height = gesture.height;
            let top = gesture.top;
            if (gesture.expanded) {
              if (name === "request" && gesture.edge.startsWith("top")) {
                const bottom = gesture.top + gesture.height;
                height = clamp(gesture.height - dy, minHeight, Math.max(minHeight, bottom - 8));
                top = bottom - height;
              } else if (name === "top" && gesture.edge.startsWith("bottom")) {
                height = clamp(gesture.height + dy, minHeight, Math.max(minHeight, innerHeight - gesture.top - 8));
              }
            }
            applyRect(panel, left, top, width, height);
            const current = getPanelState(name);
            const patch = manualPatchFor(name, left, top, width, gesture.anchor, {
              manual: true,
              width: Math.round(width),
              [gesture.expanded ? "expandedHeight" : "collapsedHeight"]: Math.round(height),
            });
            if (current.manual) patch.y = Math.round(top);
            setPanelState(name, patch);
          }
        };
        const done = () => {
          gestureScope.dispose();
          // A pure tap (no movement) falls through to the click handler, which
          // toggles the panel. Only a real drag persists a new position, and
          // only a real drag re-syncs geometry — re-deriving anchors on a tap
          // would recalculate the session-settled width/position and resurrect
          // pre-switch manual state before the toggle even runs.
          // A manual gesture owns only its panel. Reflowing both panels here
          // can recalculate the unrelated top HUD width after moving request.
          if (!gesture.moved) return;
          syncPosition([gesture.name]);
          scheduleLayoutReport(
            gesture.action === "resize" ? "resize" : "move",
            gesture.name,
          );
        };
        gestureScope.listen(document, "pointermove", move, true);
        gestureScope.listen(document, "pointerup", done, true);
        gestureScope.listen(document, "pointercancel", done, true);
      }

      function beginRuntimeErrorsGesture(event) {
        const panel = document.querySelector(`#${rootId} [data-field="runtimeErrorsPanel"]`);
        if (!panel || panel.hidden) return;
        const rect = panel.getBoundingClientRect();
        const gestureScope = ctx.lifecycle.scope("runtime_errors_gesture");
        const gesture = {
          startX: event.clientX,
          startY: event.clientY,
          left: rect.left,
          top: rect.top,
          width: rect.width,
          height: rect.height,
        };
        const move = (nextEvent) => {
          const left = clamp(
            gesture.left + nextEvent.clientX - gesture.startX,
            8,
            Math.max(8, innerWidth - gesture.width - 8),
          );
          const top = clamp(
            gesture.top + nextEvent.clientY - gesture.startY,
            8,
            Math.max(8, innerHeight - gesture.height - 8),
          );
          panel.style.left = px(left);
          panel.style.top = px(top);
          panel.style.right = "auto";
          panel.style.bottom = "auto";
          setRuntimeErrorsPanelState({ x: Math.round(left), y: Math.round(top) });
        };
        const done = () => {
          gestureScope.dispose();
          applyRuntimeErrorsPanelState(panel);
        };
        gestureScope.listen(document, "pointermove", move, true);
        gestureScope.listen(document, "pointerup", done, true);
        gestureScope.listen(document, "pointercancel", done, true);
      }

      let nativeTitleRevealGeometry;
      let nativeTitleTextGeometry;
      let nativeTitleRevealPanel = null;
      let nativeTitleRevealPointer = null;
      let nativeTitleRevealTimer = 0;
      let nativeTitleContentFitTimer = 0;
      let nativeTitleRevealObserver = null;
      let nativeTitleRevealObserved = [];
      let nativeTitleRevealPanelStyle = null;
      const nativeTitleRevealGap = 8;

      function restoreNativeTitleRevealPanelStyle() {
        const panel = nativeTitleRevealPanel;
        const style = nativeTitleRevealPanelStyle;
        if (!panel || !style || !panel.style) return false;
        panel.style.width = style.width;
        panel.style.left = style.left;
        panel.style.right = style.right;
        nativeTitleRevealPanelStyle = null;
        return true;
      }

      function clearNativeTitleProgressMarquee(panel) {
        const strip = panel?.querySelector?.("[data-field='topCollapsedProgress']");
        if (!strip) return;
        delete strip.dataset.overflow;
        delete strip.dataset.overflowAvailable;
        delete strip.dataset.layoutSignature;
        strip.style?.removeProperty?.("--codex-usage-hud-progress-strip-distance");
        strip.style?.removeProperty?.("--codex-usage-hud-progress-strip-duration");
        strip.style?.removeProperty?.("grid-template-columns");
        strip.style?.removeProperty?.("width");
        strip.style?.removeProperty?.("min-width");
        strip.querySelectorAll?.(".codex-usage-hud-progress-rail").forEach((rail) => {
          rail.style?.removeProperty?.("width");
        });
        delete panel.dataset.topContentScroll;
      }

      function clearNativeTitleReveal() {
        ctx.lifecycle.clearTimeout(nativeTitleRevealTimer);
        nativeTitleRevealTimer = 0;
        ctx.lifecycle.clearTimeout(nativeTitleContentFitTimer);
        nativeTitleContentFitTimer = 0;
        const panel = nativeTitleRevealPanel;
        const restored = restoreNativeTitleRevealPanelStyle();
        panel?.removeAttribute("data-native-title-reveal");
        if (restored && panel?.dataset.panel === "top") {
          clearNativeTitleProgressMarquee(panel);
        }
        if (restored && panel?.dataset.panel === "top"
          && typeof refreshTopContentFit === "function") {
          // Wait for the width/left transition to settle before measuring the
          // collapsed strip; an intermediate width can create a short marquee.
          nativeTitleContentFitTimer = ctx.lifecycle.timeout(
            "native_title_restore",
            () => {
              nativeTitleContentFitTimer = 0;
              if (panel.isConnected && typeof refreshTopContentFit === "function") {
                refreshTopContentFit({ forceCollapsed: true });
              }
            },
            260,
          );
        }
        nativeTitleRevealPanel = null;
      }

      function resetNativeTitleReveal() {
        clearNativeTitleReveal();
        nativeTitleRevealPointer = null;
        nativeTitleRevealGeometry = undefined;
        nativeTitleTextGeometry = undefined;
        ctx.frames.cancel("native_title_reveal");
      }

      function invalidateNativeTitleReveal({ refreshContent = false } = {}) {
        clearNativeTitleReveal();
        nativeTitleRevealGeometry = undefined;
        nativeTitleTextGeometry = undefined;
        if (nativeTitleRevealPointer) {
          ctx.frames.schedule("native_title_reveal", updateNativeTitleReveal);
        }
        if (refreshContent) {
          ctx.frames.schedule("native_title_content", () => {
            if (!nativeTitleRevealPanel && !nativeTitleContentFitTimer) {
              refreshTopContentFit({ refreshProgress: false, fitGeometry: false });
            }
          });
        }
      }

      function nativeTitleRectIntersection(left, right) {
        const rect = {
          left: Math.max(left.left, right.left),
          top: Math.max(left.top, right.top),
          right: Math.min(left.right, right.right),
          bottom: Math.min(left.bottom, right.bottom),
        };
        return rect.right - rect.left > 1 && rect.bottom - rect.top > 1 ? rect : null;
      }

      function nativeTitlePointInside(point, rect) {
        return point && rect && point.x >= rect.left && point.x < rect.right
          && point.y >= rect.top && point.y < rect.bottom;
      }

      function measureNativeTitleText() {
        // New Desktop builds render the title in the main chat toolbar,
        // outside the shell header's (now empty) anchor surface.
        const toolbarTitle = document.querySelector(
          '[data-app-shell-focus-area="main"][role="toolbar"] [data-app-shell-titlebar-content]',
        );
        const header = visible(toolbarTitle) ? toolbarTitle : conversationHeaderElement();
        if (!visible(header)) return null;
        const candidates = Array.from(header.querySelectorAll([
          "[data-thread-title]",
          "[data-testid*='thread-title' i]",
          "[data-testid*='conversation-title' i]",
          ".truncate", "h1", "h2",
        ].join(", "))).filter((node) => (
          visible(node) && !node.closest(`#${rootId}`) && normalize(node.textContent)
        ));
        const titles = candidates.filter((node) => !candidates.some((other) => (
          other !== node && node.contains(other)
        )));
        // Ambiguous chrome must never make an unrelated HUD disappear.
        if (titles.length !== 1) return null;
        const title = titles[0];
        const observed = [header, title];
        if (observed.some((node, index) => node !== nativeTitleRevealObserved[index])) {
          nativeTitleRevealObserver?.disconnect();
          observed.forEach((node) => nativeTitleRevealObserver?.observe(node));
          nativeTitleRevealObserved = observed;
        }
        let clip = nativeTitleRectIntersection(title.getBoundingClientRect(), {
          left: 0, top: 0, right: innerWidth, bottom: innerHeight,
        });
        for (let node = title.parentElement; clip && node; node = node.parentElement) {
          const style = getComputedStyle(node);
          if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return null;
          const rect = node.getBoundingClientRect();
          clip = nativeTitleRectIntersection(clip, {
            left: /hidden|clip|auto|scroll/.test(style.overflowX) ? rect.left : clip.left,
            right: /hidden|clip|auto|scroll/.test(style.overflowX) ? rect.right : clip.right,
            top: /hidden|clip|auto|scroll/.test(style.overflowY) ? rect.top : clip.top,
            bottom: /hidden|clip|auto|scroll/.test(style.overflowY) ? rect.bottom : clip.bottom,
          });
        }
        if (!clip) return null;
        // Measure glyphs rather than a flex title container's empty space.
        // Clip intrinsic text widths to the native ellipsis/overflow region;
        // revealing the HUD never changes Desktop's own truncation.
        const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
        const range = document.createRange();
        const textRects = [];
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          if (!normalize(node.nodeValue) || node.parentElement?.closest("svg")) continue;
          range.selectNodeContents(node);
          for (const rect of range.getClientRects()) {
            const clipped = nativeTitleRectIntersection(rect, clip);
            if (clipped) textRects.push(clipped);
          }
        }
        return { title, textRects };
      }

      function getNativeTitleTextGeometry() {
        if (nativeTitleTextGeometry === undefined || nativeTitleTextGeometry?.title.isConnected === false) {
          nativeTitleTextGeometry = measureNativeTitleText();
        }
        return nativeTitleTextGeometry;
      }

      function collapsedTopCoversNativeTitle(panel) {
        if (!visible(panel) || panel.dataset.expanded === "true"
          || panel.dataset.awaitingChrome === "true" || panel.dataset.nativeTitleReveal === "true") return false;
        const geometry = getNativeTitleTextGeometry();
        if (!geometry) return false;
        if (typeof activeSessionTitleIsNewSession === "function"
          && activeSessionTitleIsNewSession(geometry.title.textContent)) return false;
        const cover = panel.getBoundingClientRect();
        return geometry.textRects.some((rect) => nativeTitleRectIntersection(rect, cover));
      }

      function measureNativeTitleReveal() {
        const panel = document.querySelector(`#${rootId} [data-panel="top"]`);
        if (!visible(panel)) return null;
        const geometry = getNativeTitleTextGeometry();
        if (!geometry) return null;
        const { title, textRects } = geometry;
        const cover = panel.getBoundingClientRect();
        if (!textRects.some((rect) => nativeTitleRectIntersection(rect, cover))) return null;
        const settings = panel.querySelector?.(".codex-usage-hud-settings-button");
        const collapsed = panel.querySelector?.(".codex-usage-hud-collapsed");
        const collapsedStyle = collapsed ? getComputedStyle(collapsed) : null;
        const settingsWidth = settings?.getBoundingClientRect?.().width || 18;
        const padding = (parseFloat(collapsedStyle?.paddingLeft) || 0)
          + (parseFloat(collapsedStyle?.paddingRight) || 0);
        const gap = parseFloat(collapsedStyle?.columnGap || collapsedStyle?.gap) || 0;
        const minWidth = Math.ceil(settingsWidth + padding + (gap * 2) + 2);
        return { title, panel, textRects, cover, minWidth };
      }

      function nativeTitleCollapsedContentWidth(geometry) {
        const panel = geometry.panel;
        const wasExpanded = panel?.dataset?.expanded === "true";
        if (wasExpanded) panel.dataset.expanded = "false";
        try {
          const collapsed = panel.querySelector?.(".codex-usage-hud-collapsed");
          const collapsedStyle = collapsed ? getComputedStyle(collapsed) : null;
          const settings = panel.querySelector?.(".codex-usage-hud-settings-button");
          const leftControls = panel.querySelector?.(".codex-usage-hud-left-controls");
          const progress = panel.querySelector?.("[data-field='topCollapsedProgress']");
          const layout = progress && typeof budgetDomain !== "undefined"
            ? budgetDomain.measureCollapsedProgressStrip(progress)
            : null;
          // The collapsed strip gives both tail tabs equal grid columns. Use
          // the equal-column fit width here too, so native-title reveal and
          // automatic restore settle on the same three-tab geometry.
          const measuredProgressWidth = Number(layout?.fitRequired || layout?.required || 0);
          const intrinsicMainWidth = measuredProgressWidth > 0
            ? measuredProgressWidth
            : Math.max(Number(progress?.scrollWidth || 0), 1);
          const padding = (parseFloat(collapsedStyle?.paddingLeft) || 0)
            + (parseFloat(collapsedStyle?.paddingRight) || 0);
          const gap = parseFloat(collapsedStyle?.columnGap || collapsedStyle?.gap) || 0;
          return Math.ceil(
            padding
            + (leftControls?.getBoundingClientRect?.().width || 0)
            + intrinsicMainWidth
            + (settings?.getBoundingClientRect?.().width || geometry.minWidth)
            + (gap * 2),
          );
        } finally {
          if (wasExpanded) panel.dataset.expanded = "true";
        }
      }

      function nativeTitleRevealTarget(geometry) {
        const textRight = Math.max(...geometry.textRects.map((rect) => rect.right));
        const minimumLeft = geometry.cover.right - geometry.minWidth;
        const contentWidth = nativeTitleCollapsedContentWidth(geometry);
        const contentFitLeft = geometry.cover.right - Math.max(geometry.minWidth, contentWidth);
        const left = Math.min(
          minimumLeft,
          Math.max(geometry.cover.left, textRight + nativeTitleRevealGap, contentFitLeft),
        );
        return {
          left,
          width: Math.max(geometry.minWidth, geometry.cover.right - left),
        };
      }

      function applyNativeTitleReveal(geometry) {
        const panel = geometry.panel;
        if (!panel?.style) return;
        ctx.lifecycle.clearTimeout(nativeTitleContentFitTimer);
        nativeTitleContentFitTimer = 0;
        const target = nativeTitleRevealTarget(geometry);
        nativeTitleRevealPanelStyle = {
          width: panel.style.width,
          left: panel.style.left,
          right: panel.style.right,
        };
        nativeTitleRevealPanel = panel;
        nativeTitleRevealPanel.dataset.nativeTitleReveal = "true";
        // Force the pre-transition geometry to be committed before changing
        // width/left so the browser animates the shrink from the right edge.
        panel.getBoundingClientRect();
        panel.style.left = `${target.left}px`;
        panel.style.right = "auto";
        panel.style.width = `${target.width}px`;
      }

      function updateNativeTitleReveal() {
        const point = nativeTitleRevealPointer;
        if (!point || !ctx.lifecycle.active() || !runtimeIsCurrent()) return;
        if (nativeTitleRevealGeometry?.title.isConnected === false
          || nativeTitleRevealGeometry?.panel.isConnected === false) {
          clearNativeTitleReveal();
          nativeTitleRevealGeometry = undefined;
        }
        if (nativeTitleRevealGeometry === undefined) {
          nativeTitleRevealGeometry = measureNativeTitleReveal();
        }
        const geometry = nativeTitleRevealGeometry;
        const hit = document.elementFromPoint(point.x, point.y);
        const blocked = hit?.closest(`#${rootId}, [role="dialog"], [role="menu"]`);
        const overTitle = geometry && !blocked
          && geometry.textRects.some((rect) => nativeTitlePointInside(point, rect));
        // After revealing, keep the entire native text area available as the
        // pointer crosses into the formerly covered part. The cached cover
        // remains authoritative even though the HUD is now transparent.
        const reveal = overTitle && (nativeTitleRevealPanel
          || !nativeTitlePointInside(point, geometry.cover));
        if (!reveal) {
          if (!nativeTitleRevealPanel) {
            clearNativeTitleReveal();
          } else if (!nativeTitleRevealTimer) {
            nativeTitleRevealTimer = ctx.lifecycle.timeout("native_title_restore", () => {
              clearNativeTitleReveal();
            }, 150);
          }
          return;
        }
        if (nativeTitleRevealPanel) {
          ctx.lifecycle.clearTimeout(nativeTitleRevealTimer);
          nativeTitleRevealTimer = 0;
        } else if (!nativeTitleRevealTimer) {
          nativeTitleRevealTimer = ctx.lifecycle.timeout("native_title_reveal", () => {
            nativeTitleRevealTimer = 0;
            if (!geometry.title.isConnected || !geometry.panel.isConnected) return;
            applyNativeTitleReveal(geometry);
          }, 150);
        }
      }

      function installNativeTitleReveal() {
        const scope = ctx.lifecycle.scope("native_title_reveal");
        nativeTitleRevealObserver = ctx.observers.set("native_title_reveal", new ResizeObserver(() => {
          invalidateNativeTitleReveal({ refreshContent: true });
        }));
        scope.listen(document, "transitionend", (event) => {
          if (event.target?.dataset?.panel === "top" && /^(width|left)$/.test(event.propertyName)
            && !nativeTitleRevealPanel && !nativeTitleContentFitTimer) {
            invalidateNativeTitleReveal({ refreshContent: true });
          }
        });
        scope.listen(document, "pointermove", (event) => {
          if (event.buttons || (event.pointerType && event.pointerType !== "mouse")) {
            resetNativeTitleReveal();
            return;
          }
          nativeTitleRevealPointer = { x: event.clientX, y: event.clientY };
          updateNativeTitleReveal();
        }, { capture: true, passive: true });
        scope.listen(document, "pointerout", (event) => {
          if (!event.relatedTarget) resetNativeTitleReveal();
        }, true);
        scope.listen(document, "pointerdown", resetNativeTitleReveal, true);
        scope.listen(document, "pointercancel", resetNativeTitleReveal, true);
        scope.listen(window, "blur", resetNativeTitleReveal);
        scope.listen(window, "resize", invalidateNativeTitleReveal);
        scope.listen(window, "scroll", invalidateNativeTitleReveal, true);
        scope.listen(document, "visibilitychange", () => {
          if (document.hidden) resetNativeTitleReveal();
        });
      }
"""

__all__ = ["TEXT"]
