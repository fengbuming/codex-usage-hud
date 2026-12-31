use super::*;
use std::ptr::null_mut;
use windows::Win32::Graphics::GdiPlus::{
    GdipSetClipRect, GdipSetStringFormatFlags, GdipSetStringFormatTrimming,
    GdipStringFormatGetGenericTypographic, StringAlignmentFar, StringAlignmentNear,
    StringFormatFlagsLineLimit, StringFormatFlagsNoWrap, StringTrimmingEllipsisCharacter,
    StringTrimmingNone,
};

const BODY_TOP: i32 = 36;
const BODY_HEIGHT: i32 = 46;
const ACTIVITY_TOP: i32 = BODY_TOP + BODY_HEIGHT + 2;
const FOOTER_TOP: i32 = ACTIVITY_TOP + 20;
const ROW_HEIGHT: i32 = 19;
const SPEED_ICON_LEFT: f32 = 6.0;
const SPEED_ICON_WIDTH: f32 = 26.0;
const SPEED_ICON_HEIGHT: f32 = 20.0;
const SPEED_ICON_BOTTOM: f32 = CARD_HEIGHT as f32 - 5.0;

pub(super) fn rect(x: f32, y: f32, w: f32, h: f32) -> RectF {
    RectF {
        X: x,
        Y: y,
        Width: w,
        Height: h,
    }
}

pub(super) fn footer_bounds(item: &Value) -> RECT {
    let label = directory(item);
    let round = if uint_value(item, "roundIndex") > 0 {
        26
    } else {
        0
    };
    let width = (label
        .chars()
        .map(|c| if c.is_ascii() { 6 } else { 10 })
        .sum::<i32>()
        + 4)
    .clamp(4, 170);
    local_rect(419 - round - width, FOOTER_TOP, width, ROW_HEIGHT)
}

pub(super) fn system_action_bounds() -> RECT {
    local_rect(11, FOOTER_TOP, 250, ROW_HEIGHT)
}

fn directory(item: &Value) -> String {
    let name = first_non_empty(&item["presentation"], &["directory", "leaf"]);
    if !name.is_empty() {
        return name;
    }
    let name = first_non_empty(item, &["workdirName", "workdir"]);
    name.rsplit(['/', '\\'])
        .next()
        .unwrap_or_default()
        .to_string()
}

pub(super) fn feed_button(expanded: bool) -> RECT {
    if expanded {
        local_rect(397, BODY_TOP, 22, ROW_HEIGHT)
    } else {
        local_rect(371, ACTIVITY_TOP, 48, ROW_HEIGHT)
    }
}

pub(super) fn rest_buttons(item: &Value) -> Vec<(RECT, &Value)> {
    let mut x = 11;
    let actions = array_value(item, "restActions");
    let mut result = Vec::new();
    for action in actions.iter().take(6) {
        let width = (string_value(action, "label")
            .chars()
            .map(|c| if c.is_ascii() { 6 } else { 11 })
            .sum::<i32>()
            + 16)
            .clamp(32, 88);
        let left = if bool_value(action, "primary") {
            419 - width
        } else {
            let left = x;
            x += width + 4;
            left
        };
        result.push((local_rect(left, 77, width, 24), action));
    }
    result
}

pub(super) fn elapsed_text(item: &Value) -> String {
    let start = positive_float(&item["presentation"], "start");
    if start > 0.0 {
        let seconds = (now_secs() - start).max(0.0) as u64;
        return match seconds {
            0..60 => format!("{seconds}s"),
            60..3600 => format!("{}m{:02}s", seconds / 60, seconds % 60),
            _ => format!(
                "{}h{:02}m{:02}s",
                seconds / 3600,
                seconds / 60 % 60,
                seconds % 60
            ),
        };
    }
    let value = string_value(item, "elapsedText");
    let folded = value.to_ascii_lowercase();
    for prefix in ["已处理", "worked for", "worked", "processed"] {
        if folded.starts_with(prefix) {
            let tail = &value[prefix.len()..];
            return tail.trim_start_matches([' ', ':', '：']).to_string();
        }
    }
    value
}

unsafe fn speed_width(
    g: *mut GpGraphics,
    format: *mut GpStringFormat,
    text: &str,
    size: f32,
) -> f32 {
    let mut family = null_mut();
    if GdipCreateFontFamilyFromName(w!("Microsoft YaHei UI"), null_mut(), &mut family).0 != 0 {
        return 0.0;
    }
    let mut font = null_mut();
    let width = if GdipCreateFont(family, size, FontStyleBold.0, UnitPixel, &mut font).0 == 0 {
        let width = gdip_measure_text_width(g, format, font, text).ceil() as f32;
        GdipDeleteFont(font);
        width
    } else {
        0.0
    };
    GdipDeleteFontFamily(family);
    width
}

pub(super) unsafe fn draw(g: *mut GpGraphics, item: &Value, app: &OverlayApp) {
    let theme = app.state["theme"].as_object();
    let view = &item["presentation"];
    let style = view.as_object();
    let status = string_value(item, "status");
    let id = string_value(item, "id");
    let accent = theme_color(
        style,
        "accent",
        theme_color(theme, status_color_key(&status), "#F3D27A"),
    );
    let text = theme_color(theme, "text", "#DCE7F2");
    let muted = theme_color(theme, "muted", "#8492A6");
    let info = theme_color(theme, "info", "#9CCBFF");
    let panel = mix_hex(
        theme_color(theme, "requestPanelSurface", "#10161D"),
        accent,
        0.12,
    );
    let border = mix_hex(theme_color(theme, "panelBorder", "#263241"), accent, 0.40);
    let expanded = app.expanded.contains(&id);
    let edge = if expanded {
        accent
    } else {
        theme_color(style, "border", &border)
    };
    gdip_draw_rounded_box(
        g,
        0.5,
        0.5,
        429.0,
        CARD_HEIGHT as f32 - 1.0,
        10.0,
        gdip_color(theme_color(style, "panel", &panel)),
        gdip_color(edge),
    );
    if bool_value(item, "current") {
        let mut token = 0;
        GdipSaveGraphics(g, &mut token);
        GdipSetClipRect(g, 0.0, 0.0, 8.0, CARD_HEIGHT as f32, CombineModeIntersect);
        gdip_draw_rounded_box(
            g,
            1.0,
            1.0,
            428.0,
            CARD_HEIGHT as f32 - 2.0,
            9.0,
            0,
            gdip_color(theme_color(theme, "accent", accent)),
        );
        GdipRestoreGraphics(g, token);
    }
    let mut fmt = null_mut();
    if GdipStringFormatGetGenericTypographic(&mut fmt).0 != 0 {
        return;
    }
    GdipSetStringFormatLineAlign(fmt, StringAlignmentCenter);
    GdipSetStringFormatTrimming(fmt, StringTrimmingEllipsisCharacter);
    GdipSetStringFormatFlags(fmt, StringFormatFlagsNoWrap.0);
    let label = |value: &str, area: RectF, size: f32, bold: bool, color: &str, align| {
        GdipSetStringFormatAlign(fmt, align);
        gdip_draw_text_in_rect(
            g,
            "Microsoft YaHei UI",
            fmt,
            value,
            area,
            size,
            if bold { 1 } else { 0 },
            color,
        );
    };
    let rest = item["kind"] == "rest_reminder";
    let mut title = string_value(view, "title");
    if title.is_empty() {
        title = elide(&string_value(item, "title"), 28)
    }
    let elapsed = elapsed_text(item);
    if rest {
        let extra = string_value(item, "headerElapsed");
        if !extra.is_empty() {
            title.push_str(&format!(" · {extra}"))
        }
    } else if !is_background_item(item)
        && !bool_value(item, "systemNotice")
        && !bool_value(item, "systemAction")
    {
        title = format!(
            "{} | {title}",
            if elapsed.is_empty() { "--" } else { &elapsed }
        );
    }
    let speed = if rest {
        string_value(item, "headerMeta")
    } else if view.is_object() {
        string_value(view, "speed")
    } else if positive_float(item, "outputTokensPerSecond") > 0.0 {
        format!("{} tok/s", rate_text(item, "outputTokensPerSecond"))
    } else {
        String::new()
    };
    let header_color = mix_hex(text, muted, 0.36);
    let speed_size = if rest { 9.33 } else { 10.67 };
    let speed_room = if speed.is_empty() {
        0.0
    } else {
        speed_width(g, fmt, &speed, speed_size).clamp(1.0, 170.0) + 2.0
    };
    let room = if speed_room == 0.0 {
        408.0
    } else {
        400.0 - speed_room
    };
    GdipSetStringFormatTrimming(fmt, StringTrimmingNone);
    label(
        &title,
        rect(11.0, 9.0, room, 22.0),
        12.0,
        true,
        theme_color(style, "headerInk", &header_color),
        StringAlignmentNear,
    );
    label(
        &speed,
        rect(419.0 - speed_room, 9.0, speed_room, 22.0),
        speed_size,
        true,
        if rest { muted } else { accent },
        StringAlignmentFar,
    );
    GdipSetStringFormatTrimming(fmt, StringTrimmingEllipsisCharacter);
    let body = view["body"]
        .as_str()
        .or_else(|| item["lastText"].as_str())
        .unwrap_or_default();
    if rest {
        label(
            body,
            rect(11.0, 30.0, 408.0, 20.0),
            10.67,
            false,
            text,
            StringAlignmentNear,
        );
        label(
            &string_value(item, "restHint"),
            rect(11.0, 53.0, 408.0, 18.0),
            9.33,
            false,
            muted,
            StringAlignmentNear,
        );
        for (button, action) in rest_buttons(item) {
            let primary = bool_value(action, "primary");
            let fill = if primary {
                accent
            } else {
                theme_color(style, "pill", &panel)
            };
            let area = rect(
                button.left as f32,
                button.top as f32,
                (button.right - button.left) as f32,
                24.0,
            );
            gdip_draw_rounded_box(
                g,
                area.X,
                area.Y,
                area.Width,
                24.0,
                7.0,
                gdip_color(fill),
                gdip_color(if primary { accent } else { edge }),
            );
            label(
                &string_value(action, "label"),
                area,
                10.67,
                true,
                if primary {
                    theme_color(theme, "surface", "#10161D")
                } else {
                    text
                },
                StringAlignmentCenter,
            );
        }
        GdipDeleteStringFormat(fmt);
        return;
    }
    if let Some(tide) = app.active_tide.get(&id) {
        draw_active_card_tide_gdiplus(g, accent, tide);
    }
    let rows = array_value(view, "rows");
    let mut saved = 0;
    GdipSaveGraphics(g, &mut saved);
    GdipSetClipRect(
        g,
        11.0,
        BODY_TOP as f32,
        408.0,
        (FOOTER_TOP - BODY_TOP) as f32,
        CombineModeIntersect,
    );
    if expanded {
        for (i, row) in rows.iter().take(3).enumerate() {
            label(
                &string_value(row, "text"),
                rect(
                    11.0,
                    BODY_TOP as f32 + i as f32 * 16.0,
                    if i == 0 { 384.0 } else { 408.0 },
                    16.0,
                ),
                10.67,
                false,
                text,
                StringAlignmentNear,
            );
        }
    } else {
        GdipSetStringFormatLineAlign(fmt, StringAlignmentNear);
        GdipSetStringFormatFlags(fmt, StringFormatFlagsLineLimit.0);
        let mut body_clip = 0;
        GdipSaveGraphics(g, &mut body_clip);
        GdipSetClipRect(
            g,
            11.0,
            BODY_TOP as f32,
            402.0,
            BODY_HEIGHT as f32,
            CombineModeIntersect,
        );
        if let Some((old, started)) = app.scroll.get(&id) {
            let shift =
                BODY_HEIGHT as f32 * ease_out_cubic(started.elapsed().as_secs_f64() / 0.18) as f32;
            label(
                old,
                rect(11.0, BODY_TOP as f32 - shift, 402.0, BODY_HEIGHT as f32),
                10.67,
                false,
                text,
                StringAlignmentNear,
            );
            label(
                body,
                rect(
                    11.0,
                    (BODY_TOP + BODY_HEIGHT) as f32 - shift,
                    402.0,
                    BODY_HEIGHT as f32,
                ),
                10.67,
                false,
                text,
                StringAlignmentNear,
            );
        } else {
            label(
                if body.is_empty() && !rows.is_empty() {
                    "等待输出"
                } else {
                    body
                },
                rect(11.0, BODY_TOP as f32, 402.0, BODY_HEIGHT as f32),
                10.67,
                false,
                text,
                StringAlignmentNear,
            );
        }
        GdipRestoreGraphics(g, body_clip);
        GdipSetStringFormatFlags(fmt, StringFormatFlagsNoWrap.0);
        GdipSetStringFormatLineAlign(fmt, StringAlignmentCenter);
        if let Some(row) = rows.last() {
            let symbol = match row["kind"].as_str() {
                Some("failed") => "×",
                Some("wait") => "!",
                _ => "…",
            };
            label(
                symbol,
                rect(11.0, ACTIVITY_TOP as f32, 16.0, ROW_HEIGHT as f32),
                10.67,
                false,
                info,
                StringAlignmentCenter,
            );
            label(
                &string_value(row, "text"),
                rect(29.0, ACTIVITY_TOP as f32, 338.0, ROW_HEIGHT as f32),
                9.33,
                false,
                muted,
                StringAlignmentNear,
            );
        }
    }
    GdipRestoreGraphics(g, saved);
    if !rows.is_empty() {
        let button = feed_button(expanded);
        let area = rect(
            button.left as f32,
            button.top as f32,
            (button.right - button.left) as f32,
            (button.bottom - button.top) as f32,
        );
        gdip_draw_rounded_box(
            g,
            area.X,
            area.Y,
            area.Width,
            area.Height,
            5.0,
            0xff212121,
            gdip_color(theme_color(theme, "panelBorder", "#323232")),
        );
        label(
            if expanded { "↓" } else { "展开" },
            area,
            10.67,
            true,
            "#76B8F6",
            StringAlignmentCenter,
        );
    }
    let index = uint_value(item, "roundIndex");
    if index > 0 {
        let badge = view["round"].as_object();
        gdip_draw_rounded_box(
            g,
            395.0,
            FOOTER_TOP as f32,
            24.0,
            18.0,
            9.0,
            gdip_color(theme_color(badge, "background", accent)),
            gdip_color(theme_color(badge, "border", edge)),
        );
        label(
            &index.to_string(),
            rect(395.0, FOOTER_TOP as f32, 24.0, 18.0),
            8.0,
            true,
            theme_color(badge, "text", "#10161D"),
            StringAlignmentCenter,
        );
    }
    let dir = footer_bounds(item);
    label(
        &directory(item),
        rect(
            dir.left as f32,
            dir.top as f32,
            (dir.right - dir.left) as f32,
            (dir.bottom - dir.top) as f32,
        ),
        9.33,
        false,
        if workdir_link_clickable(item) {
            info
        } else {
            theme_color(theme, "requestMuted", "#5E6A78")
        },
        StringAlignmentFar,
    );
    let mut footer = string_value(view, "footer");
    if footer.is_empty() {
        footer = first_non_empty(item, &["statusText", "statusLabel"])
    }
    let t = app
        .shimmer
        .get(&id)
        .map(|start| start.elapsed().as_secs_f64());
    if let Some(t) = t {
        if let Some(rest) = footer.strip_prefix('⠋') {
            let glyph =
                ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏'][(t / 0.12) as usize % 10];
            footer = format!("{glyph}{rest}");
        }
    }
    let speed_icon = rect(
        SPEED_ICON_LEFT,
        SPEED_ICON_BOTTOM - SPEED_ICON_HEIGHT,
        SPEED_ICON_WIDTH,
        SPEED_ICON_HEIGHT,
    );
    let has_icon = super::effects::vehicle(g, view, speed_icon, t.unwrap_or_default());
    let start = if has_icon {
        speed_icon.X + speed_icon.Width + 3.0
    } else {
        11.0
    };
    let width = (dir.left as f32 - start - 3.0).max(1.0);
    let area = rect(start, FOOTER_TOP as f32, width, ROW_HEIGHT as f32);
    label(
        &footer,
        area,
        10.67,
        true,
        theme_color(style, "footerInk", muted),
        StringAlignmentNear,
    );
    if let Some(t) = t {
        draw_shimmer_text_gdiplus(g, &footer, area, t, fmt);
    }
    GdipDeleteStringFormat(fmt);
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn collapsed_card_draws_three_complete_lines_above_activity() {
        let mut token = 0;
        let input = GdiplusStartupInput {
            GdiplusVersion: 1,
            ..Default::default()
        };
        assert_eq!(
            unsafe { GdiplusStartup(&mut token, &input, null_mut()) }.0,
            0
        );
        let app = OverlayApp::new("preview.json".into());
        let mut item = json!({
            "id": "card", "status": "tool", "title": "会话",
            "presentation": {"body": "第一行正文\n第二行正文", "rows": [{"text": "活动详情"}]}
        });
        let mut two_lines = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        let mut three_lines = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        let mut overflowing = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        unsafe {
            two_lines.paint(|graphics| draw(graphics, &item, &app));
            item["presentation"]["body"] = json!("第一行正文\n第二行正文\n第三行正文");
            three_lines.paint(|graphics| draw(graphics, &item, &app));
            item["presentation"]["body"] =
                json!("第一行正文\n第二行正文\n第三行正文\n第四行不应露出");
            overflowing.paint(|graphics| draw(graphics, &item, &app));
            GdiplusShutdown(token);
        }

        let activity = feed_button(false);
        let start = (BODY_TOP + 26) as usize * WINDOW_WIDTH as usize;
        let end = activity.top as usize * WINDOW_WIDTH as usize;
        assert_ne!(two_lines.pixels[start..end], three_lines.pixels[start..end]);
        assert_eq!(two_lines.pixels[end..], three_lines.pixels[end..]);
        // An ellipsis can change the third line horizontally, but must not add a row of ink.
        let last_ink_row = |frame: &surface::Surface| {
            (BODY_TOP as usize..activity.top as usize).rev().find(|y| {
                let start = y * WINDOW_WIDTH as usize + 11;
                let row = start..start + 402;
                frame.pixels[row.clone()] != two_lines.pixels[row]
            })
        };
        assert_eq!(last_ink_row(&overflowing), last_ink_row(&three_lines));
        assert!(activity.bottom <= footer_bounds(&item).top);
        assert!(footer_bounds(&item).bottom < CARD_HEIGHT);
    }

    #[test]
    fn speed_icon_paints_at_the_bottom_left_without_covering_the_activity_row() {
        let mut token = 0;
        let input = GdiplusStartupInput {
            GdiplusVersion: 1,
            ..Default::default()
        };
        assert_eq!(
            unsafe { GdiplusStartup(&mut token, &input, null_mut()) }.0,
            0
        );
        let mut app = OverlayApp::new("preview.json".into());
        let mut item = json!({
            "id": "card", "status": "tool", "title": "会话",
            "presentation": {
                "rate": 17.8, "vehicleColor": "#2DD4BF",
                "rows": [{"text": "$ cargo test"}],
            },
        });
        let mut without_icon = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        let mut with_icon = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        let mut animated = surface::Surface::new(WINDOW_WIDTH, CARD_HEIGHT);
        let vehicle = json!({
            "key": "walk", "viewBox": [0, 0, 20, 60],
            "parts": [{"role": "leg", "pivot": [10, 30],
                "commands": [["M", 10, 4], ["L", 10, 30], ["L", 15, 56]]}],
        });
        unsafe {
            without_icon.paint(|graphics| draw(graphics, &item, &app));
            item["presentation"]["vehicle"] = vehicle;
            with_icon.paint(|graphics| draw(graphics, &item, &app));
            app.shimmer.insert(
                "card".to_string(),
                Instant::now() - std::time::Duration::from_secs(2),
            );
            animated.paint(|graphics| draw(graphics, &item, &app));
            GdiplusShutdown(token);
        }
        let changed = |frame: &surface::Surface| {
            frame
                .pixels
                .iter()
                .zip(&without_icon.pixels)
                .enumerate()
                .filter(|(_, (left, right))| left != right)
                .map(|(i, _)| (i as i32 % WINDOW_WIDTH, i as i32 / WINDOW_WIDTH))
                .collect::<Vec<_>>()
        };
        let static_pixels = changed(&with_icon);
        let animated_pixels = changed(&animated);
        assert_ne!(static_pixels, animated_pixels);
        for pixels in [static_pixels, animated_pixels] {
            assert!(!pixels.is_empty());
            assert!(pixels
                .iter()
                .all(|&(x, y)| { (6..32).contains(&x) && (103..123).contains(&y) }));
            assert!(pixels.iter().any(|&(_, y)| y >= 117));
        }
    }
}
