use super::*;
use std::ptr::null_mut;
use windows::Win32::Graphics::GdiPlus::{
    GdipSetStringFormatFlags, GdipStringFormatGetGenericTypographic,
    StringFormatFlagsMeasureTrailingSpaces, StringFormatFlagsNoClip, StringFormatFlagsNoWrap,
};

#[derive(Clone, Copy)]
enum Label {
    Check,
    Average,
    Provider,
    Directory,
}

const LABELS: [Label; 4] = [
    Label::Check,
    Label::Average,
    Label::Provider,
    Label::Directory,
];

#[derive(Default, PartialEq, Eq)]
pub(super) struct Labels {
    average: String,
    provider: String,
    directory: String,
}

impl Labels {
    pub(super) fn new(item: &Value) -> Self {
        let provider = item["presentation"]["profile"]
            .as_str()
            .or_else(|| item["modelProvider"].as_str())
            .unwrap_or_default();
        Self {
            average: rate_text(item, "sessionOutputTokensPerSecond"),
            provider: if provider.is_empty()
                || provider.eq_ignore_ascii_case("unknown")
                || provider == "n/a"
            {
                String::new()
            } else {
                format!("[{}]", elide(provider, 24))
            },
            directory: item["presentation"]["leaf"]
                .as_str()
                .or_else(|| item["workdirName"].as_str())
                .unwrap_or_default()
                .to_string(),
        }
    }

    pub(super) unsafe fn draw(
        &self,
        graphics: *mut GpGraphics,
        family: *mut GpFontFamily,
        format: *mut GpStringFormat,
        check_color: &str,
        title_color: &str,
        secondary_color: &str,
    ) {
        for (label, color) in
            LABELS
                .into_iter()
                .zip([check_color, title_color, secondary_color, secondary_color])
        {
            self.draw_label(graphics, family, format, label, color);
        }
    }

    unsafe fn draw_label(
        &self,
        graphics: *mut GpGraphics,
        family: *mut GpFontFamily,
        format: *mut GpStringFormat,
        label: Label,
        color: &str,
    ) {
        let (font, text, rect, size) = match label {
            Label::Check => (
                "Segoe UI Symbol",
                "✓",
                card::rect(50.0, 27.0, 68.0, 29.0),
                26.67,
            ),
            Label::Average => (
                "Consolas",
                self.average.as_str(),
                card::rect(55.0, 55.0, 58.0, 27.0),
                21.33,
            ),
            Label::Provider => (
                "Microsoft YaHei UI",
                self.provider.as_str(),
                card::rect(24.0, 137.0, 120.0, 12.0),
                8.0,
            ),
            Label::Directory => {
                draw_arc_text_gdiplus(
                    graphics,
                    family,
                    format,
                    &self.directory,
                    78.0,
                    145.0,
                    35.0,
                    12.0,
                    0,
                    color,
                    true,
                    true,
                );
                return;
            }
        };
        gdip_draw_text_in_rect(
            graphics,
            font,
            format,
            text,
            rect,
            size,
            FontStyleBold.0,
            color,
        );
    }
}

pub(super) unsafe fn text_format() -> *mut GpStringFormat {
    let mut format = null_mut();
    if GdipStringFormatGetGenericTypographic(&mut format).0 == 0 && !format.is_null() {
        GdipSetStringFormatAlign(format, StringAlignmentCenter);
        GdipSetStringFormatLineAlign(format, StringAlignmentCenter);
        GdipSetStringFormatFlags(
            format,
            StringFormatFlagsNoWrap.0
                | StringFormatFlagsNoClip.0
                | StringFormatFlagsMeasureTrailingSpaces.0,
        );
    }
    format
}

#[derive(Default)]
pub(super) struct LabelBounds {
    labels: Labels,
    rects: [Option<RECT>; 4],
}

impl LabelBounds {
    pub(super) fn hotspots(&mut self, item: &Value, slot: RECT) -> Vec<HitRegion> {
        let labels = Labels::new(item);
        if self.labels != labels {
            self.rects = unsafe { measure_bounds(&labels) };
            self.labels = labels;
        }
        let can_open = workdir_link_clickable(item);
        LABELS
            .into_iter()
            .zip(self.rects)
            .filter_map(|(label, rect)| {
                let mut rect = rect?;
                let action = match label {
                    Label::Check | Label::Average => HitAction::Dismiss(item.clone()),
                    Label::Provider | Label::Directory if can_open => {
                        HitAction::Activate(item.clone())
                    }
                    _ => return None,
                };
                offset(&mut rect, slot.left, slot.top);
                Some(HitRegion { rect, action })
            })
            .collect()
    }
}

unsafe fn measure_bounds(labels: &Labels) -> [Option<RECT>; 4] {
    let mut family = null_mut();
    if GdipCreateFontFamilyFromName(w!("Microsoft YaHei UI"), null_mut(), &mut family).0 != 0
        || family.is_null()
    {
        return [None; 4];
    }
    let format = text_format();
    let mut rects = [None; 4];
    if !format.is_null() {
        // Measure only the painted labels, including fallback fonts and the curved directory.
        let mut mask = Surface::new(COMPLETED_SIZE, COMPLETED_SIZE);
        for (label, rect) in LABELS.into_iter().zip(&mut rects) {
            mask.pixels.fill(0);
            mask.paint(|g| labels.draw_label(g, family, format, label, "#FFFFFF"));
            *rect = ink_bounds(&mask);
        }
        GdipDeleteStringFormat(format);
    }
    GdipDeleteFontFamily(family);
    rects
}

fn ink_bounds(mask: &Surface) -> Option<RECT> {
    let (mut left, mut right, mut top, mut bottom) = (mask.width, 0, mask.height, 0);
    for (y, row) in mask.pixels.chunks_exact(mask.width as usize).enumerate() {
        if let Some(first) = row.iter().position(|pixel| pixel >> 24 != 0) {
            let last = row
                .iter()
                .rposition(|pixel| pixel >> 24 != 0)
                .unwrap_or(first);
            left = left.min(first as i32);
            right = right.max(last as i32 + 1);
            top = top.min(y as i32);
            bottom = y as i32 + 1;
        }
    }
    (left < right).then(|| RECT {
        left: (left - 1).max(0),
        right: (right + 1).min(mask.width),
        top: (top - 1).max(0),
        bottom: (bottom + 1).min(mask.height),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn completed_badge_hotspots_follow_only_the_visible_action_labels() {
        let mut token = 0;
        let input = GdiplusStartupInput {
            GdiplusVersion: 1,
            ..Default::default()
        };
        assert_eq!(
            unsafe { GdiplusStartup(&mut token, &input, null_mut()) }.0,
            0
        );
        let slot = local_rect(30, 40, COMPLETED_SIZE, COMPLETED_ROW_HEIGHT);
        let mut labels = LabelBounds::default();
        let mut item = json!({
            "id": "badge", "status": "recent", "sessionOutputTokensPerSecond": 42.3,
            "presentation": {"profile": "xc", "leaf": "scan_project", "clickable": true}
        });
        let hits = labels.hotspots(&item, slot);
        assert_eq!(hits.len(), 4);
        let hit_at = |x, y| {
            hits.iter()
                .find(|hit| point_in_rect(&hit.rect, x + slot.left, y + slot.top))
                .map(|hit| &hit.action)
        };
        assert!(matches!(hit_at(84, 43), Some(HitAction::Dismiss(_))));
        assert!(matches!(hit_at(84, 70), Some(HitAction::Dismiss(_))));
        assert!(matches!(hit_at(84, 144), Some(HitAction::Activate(_))));
        assert!(matches!(hit_at(84, 156), Some(HitAction::Activate(_))));
        for (x, y) in [
            (84, 21),
            (37, 74),
            (131, 74),
            (84, 89),
            (84, 103),
            (84, 128),
            (34, 144),
        ] {
            assert!(hit_at(x, y).is_none(), "unexpected hotspot at ({x}, {y})");
            assert!(pointer_over_hover_region(
                local_rect(0, 0, 250, 250),
                &[(slot, true)],
                POINT {
                    x: x + slot.left,
                    y: y + slot.top
                },
            ));
        }
        item["presentation"]["profile"] = json!("unknown");
        item["presentation"]["leaf"] = json!("x");
        let shorter = labels.hotspots(&item, slot);
        assert_eq!(shorter.len(), 3);
        assert!(shorter[2].rect.left > hits[3].rect.left);
        item["presentation"]["clickable"] = json!(false);
        assert_eq!(labels.hotspots(&item, slot).len(), 2);
        unsafe { GdiplusShutdown(token) };
    }
}
