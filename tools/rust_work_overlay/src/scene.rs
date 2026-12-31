use super::*;
use windows::Win32::Graphics::GdiPlus::{
    GdipSetStringFormatFlags, GdipStringFormatGetGenericTypographic,
};

pub(super) const PAD: i32 = 16;

pub(super) unsafe fn render(app: &OverlayApp) -> Surface {
    render_at(app, Instant::now())
}

pub(super) unsafe fn render_at(app: &OverlayApp, now: Instant) -> Surface {
    let mut frame = Surface::new(
        app.window_rect.right - app.window_rect.left,
        app.window_rect.bottom - app.window_rect.top,
    );
    for item in &app.displayed {
        let id = item["id"].as_str().unwrap_or_default();
        let Some(&target) = app.item_rects.get(id) else {
            continue;
        };
        let rect = if let Some(change) = &app.transition {
            if change.item_id == id {
                continue;
            }
            change.layout_rect(
                id,
                target,
                now.saturating_duration_since(change.started_at).as_millis(),
            )
        } else {
            target
        };
        let layer = draw_item(app, item, now);
        place_item(&mut frame, &layer, rect, 1.0);
    }
    if let Some(change) = &app.transition {
        animate(&mut frame, app, change, now);
    } else {
        for hit in &app.hits {
            if let HitAction::Dismiss(item) = &hit.action {
                if item["status"] == "recent" {
                    continue;
                }
                let layer = close_button(item, app);
                place(&mut frame, &layer, hit.rect, 1.0);
            }
        }
    }
    frame
}

fn place_item(frame: &mut Surface, layer: &Surface, mut rect: RECT, opacity: f64) {
    if layer.width == COMPLETED_SIZE && layer.height == COMPLETED_SIZE {
        // The badge's slot also reserves space below its circular artwork.
        let diameter = (rect.right - rect.left).min(rect.bottom - rect.top).max(1);
        rect.left += (rect.right - rect.left - diameter) / 2;
        rect.right = rect.left + diameter;
        rect.bottom = rect.top + diameter;
    }
    place(frame, layer, rect, opacity);
}

fn place(frame: &mut Surface, layer: &Surface, mut rect: RECT, opacity: f64) {
    offset(&mut rect, PAD, PAD);
    frame.composite(layer, rect, opacity);
}

unsafe fn close_button(item: &Value, app: &OverlayApp) -> Surface {
    let mut layer = Surface::new(22, 22);
    let style = item["presentation"].as_object();
    let hover = app.hot_action.as_deref() == item["id"].as_str();
    let fill = theme_color(style, if hover { "pill" } else { "panel" }, "#263241");
    let color = if hover {
        theme_color(style, "accent", "#9CCBFF")
    } else {
        "#A9B6C6"
    };
    layer.paint(|g| {
        gdip_draw_rounded_box(g, 0.5, 0.5, 21.0, 21.0, 6.0, gdip_color(fill), 0);
        let mut format = std::ptr::null_mut();
        if GdipStringFormatGetGenericTypographic(&mut format).0 == 0 {
            GdipSetStringFormatAlign(format, StringAlignmentCenter);
            GdipSetStringFormatLineAlign(format, StringAlignmentCenter);
            GdipSetStringFormatFlags(format, 4096);
            gdip_draw_text_in_rect(
                g,
                "Microsoft YaHei UI",
                format,
                if is_background_item(item) {
                    "✓"
                } else {
                    "×"
                },
                card::rect(0.0, 0.0, 22.0, 22.0),
                13.33,
                1,
                color,
            );
            GdipDeleteStringFormat(format);
        }
    });
    layer
}

unsafe fn draw_item(app: &OverlayApp, item: &Value, now: Instant) -> Surface {
    let id = item["id"].as_str().unwrap_or_default();
    let circle = item["status"] == "recent";
    let mut layer = if circle {
        Surface::new(COMPLETED_SIZE, COMPLETED_SIZE)
    } else {
        Surface::new(WINDOW_WIDTH, CARD_HEIGHT)
    };
    if circle {
        let theme = app.state["theme"].as_object();
        let eased = ease_out_cubic(app.completed_intro.get(id).map_or(1.0, |start| {
            now.saturating_duration_since(*start).as_secs_f64() * 1000.0 / COMPLETED_INTRO_MS as f64
        }));
        let content_alpha = ((eased - 0.24) / 0.42).clamp(0.0, 1.0);
        layer.paint(|g| draw_badge_background(g, theme, eased as f32));
        if content_alpha >= 1.0 {
            layer.paint(|g| draw_badge_content(g, item, theme, app.completed_liquid.get(id)));
        } else if content_alpha > 0.0 {
            let mut content = Surface::new(COMPLETED_SIZE, COMPLETED_SIZE);
            content.paint(|g| draw_badge_content(g, item, theme, app.completed_liquid.get(id)));
            layer.composite(
                &content,
                local_rect(0, 0, COMPLETED_SIZE, COMPLETED_SIZE),
                content_alpha,
            );
        }
    } else {
        layer.paint(|g| card::draw(g, item, app));
    }
    if let Some(pending) = app.pending.as_ref().filter(|p| p.id == id) {
        if circle {
            let size = (COMPLETED_SIZE as f64 * pending.launch_scale(now)).round() as i32;
            if size != COMPLETED_SIZE {
                let mut pressed = Surface::new(COMPLETED_SIZE, COMPLETED_SIZE);
                let pad = (COMPLETED_SIZE - size) / 2;
                pressed.composite(&layer, local_rect(pad, pad, size, size), 1.0);
                layer = pressed;
            }
        }
        layer.paint(|g| pending.draw(g, circle, now));
    }
    layer
}

unsafe fn animate(frame: &mut Surface, app: &OverlayApp, change: &ItemTransition, now: Instant) {
    let elapsed_ms = now.saturating_duration_since(change.started_at).as_millis();
    let elapsed = elapsed_ms as f64;
    let mut rect = change.rect_at(elapsed_ms);
    match change.kind {
        TransitionKind::CardToCompleted => {
            let handoff = ease_in_out_quad((elapsed - 143.0) / 77.0);
            if handoff < 1.0 {
                let progress = (elapsed / 220.0).min(1.0);
                let width = rect.right - rect.left;
                let mut morph = Surface::new(width, CARD_HEIGHT);
                let theme = app.state["theme"].as_object();
                let palette = app.state["theme"]["badge"].as_object();
                let stops = completed_fill_stops(theme);
                let radius = 10.0 + 44.3 * ease_out_cubic(progress) as f32;
                morph.paint(|g| {
                    draw_gradient_shape(
                        g,
                        card::rect(0.7, 0.7, width as f32 - 1.4, CARD_HEIGHT as f32 - 1.4),
                        radius,
                        (
                            theme_color(palette, "fillStart", &stops.0),
                            theme_color(palette, "fillMid", &stops.1),
                            theme_color(palette, "fillEnd", &stops.2),
                        ),
                        theme_color(palette, "border", "#918670"),
                    )
                });
                if progress < 0.7 {
                    let source = draw_item(app, &change.from_item, now);
                    let mask = morph.pixels.clone();
                    morph.composite(
                        &source,
                        local_rect(0, 0, width, CARD_HEIGHT),
                        1.0 - progress / 0.7,
                    );
                    for (pixel, base) in morph.pixels.iter_mut().zip(mask) {
                        if base >> 24 < 255 {
                            *pixel = base
                        }
                    }
                }
                place(frame, &morph, rect, 1.0 - handoff);
            }
            if handoff > 0.0 {
                if elapsed < 220.0 {
                    rect = change.edge_rect;
                }
                place_item(frame, &draw_item(app, &change.to_item, now), rect, handoff);
            }
        }
        TransitionKind::CompletedToCard => {
            let shift = change.shift_ms() as f64;
            if elapsed < shift + COMPLETED_TO_CARD_FADE_IN_MS as f64 {
                let alpha = if elapsed < shift {
                    1.0 - ease_in_out_quad(elapsed / COMPLETED_TO_CARD_FADE_OUT_MS as f64)
                } else {
                    ease_in_out_quad((elapsed - shift) / COMPLETED_TO_CARD_FADE_IN_MS as f64)
                };
                place_item(frame, &draw_item(app, &change.from_item, now), rect, alpha);
            } else {
                place(frame, &draw_item(app, &change.to_item, now), rect, 1.0);
            }
        }
        TransitionKind::CompletedDismiss => {
            let progress = elapsed / COMPLETED_DISMISS_MS as f64;
            place_item(
                frame,
                &draw_item(app, &change.from_item, now),
                rect,
                1.0 - ease_in_out_quad(progress),
            );
            let mut ring = Surface::new(200, 200);
            ring.paint(|g| {
                GdipTranslateWorldTransform(g, 16.0, 16.0, MatrixOrderPrepend);
                draw_completed_annihilation_ring_gdiplus(g, ease_out_cubic(progress));
            });
            place(
                frame,
                &ring,
                local_rect(rect.left - 16, rect.top - 16, 200, 200),
                1.0,
            );
        }
    }
}
