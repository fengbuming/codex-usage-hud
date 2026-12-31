use super::*;
use std::f64::consts::{PI, TAU};
use windows::Win32::Graphics::GdiPlus::{
    GdipAddPathBezier, GdipAddPathLine, GdipDrawLine, GdipScaleWorldTransform, GdipSetPenEndCap,
    GdipSetPenLineJoin, GdipSetPenStartCap, GdipStartPathFigure, LineCapRound, LineJoinRound,
    MatrixOrderPrepend,
};

pub(super) struct Tide {
    pub heat: f64,
    pub phase: f64,
    pub bubbles: f64,
    pub target: f64,
    last: Instant,
}

impl Tide {
    pub fn new() -> Self {
        Self {
            heat: 0.0,
            phase: 0.0,
            bubbles: 0.0,
            target: 0.0,
            last: Instant::now(),
        }
    }
    pub fn advance(&mut self, now: Instant) {
        let dt = now
            .saturating_duration_since(self.last)
            .as_secs_f64()
            .min(0.08);
        self.last = now;
        self.heat += (self.target - self.heat) * (1.0 - (-dt / 0.22).exp());
        self.phase += dt * (1.2 + 4.8 * self.heat);
        self.bubbles = (self.bubbles + dt * (0.16 + 0.28 * self.heat)) % 1.0;
    }
}

pub(super) struct Liquid {
    pub phase: f64,
    pub bubbles: f64,
    pub heat: f64,
    pub elapsed: f64,
    started: Instant,
    last: Instant,
    flying: bool,
}
impl Liquid {
    pub fn new(item: &Value, flying: bool, now: Instant) -> Self {
        Self {
            started: now,
            last: now,
            phase: 0.0,
            bubbles: 0.0,
            heat: liquid_heat(item, 0.0),
            elapsed: 0.0,
            flying,
        }
    }
    pub fn advance(&mut self, item: &Value, now: Instant) {
        let dt = now.saturating_duration_since(self.last).as_secs_f64();
        self.last = now;
        let t = now.saturating_duration_since(self.started).as_secs_f64();
        self.elapsed = t;
        let sweep_start_ms = if self.flying {
            CARD_TO_COMPLETED_SHRINK_MS + CARD_TO_COMPLETED_PAUSE_MS
        } else {
            COMPLETED_INTRO_MS
        };
        self.heat = liquid_heat(item, t - sweep_start_ms as f64 / 1000.0);
        self.phase += dt * (1.5 + 3.0 * self.heat);
        self.bubbles += dt * (0.22 + 0.16 * self.heat);
    }
}

pub(super) fn liquid_heat(item: &Value, t: f64) -> f64 {
    let mean = positive_float(item, "sessionOutputTokensPerSecond");
    let min = positive_float(item, "sessionOutputMinTokensPerSecond");
    let low = if min > 0.0 { min.min(mean) } else { mean };
    let high = positive_float(item, "sessionOutputMaxTokensPerSecond").max(mean);
    let smooth = |t: f64| {
        let p = t.clamp(0.0, 1.0);
        p * p * (3.0 - 2.0 * p)
    };
    let rate = if t <= 2.6 {
        low + (high - low) * smooth((t - 0.9) / 1.4)
    } else {
        high + (mean - high) * smooth((t - 2.6) / 1.1)
    };
    (rate / 400.0).powf(0.6).min(1.0)
}

pub(super) unsafe fn vehicle(g: *mut GpGraphics, view: &Value, slot: RectF, t: f64) -> bool {
    let art = &view["vehicle"];
    let key = art["key"].as_str().unwrap_or_default();
    let values = |v: &Value, i: usize| v[i].as_f64().unwrap_or_default() as f32;
    let bounds = &art["viewBox"];
    let width = values(bounds, 2);
    let height = values(bounds, 3);
    if width <= 0.0 || height <= 0.0 {
        return false;
    }
    // Leave room for strokes and movement within the icon slot.
    let scale = ((slot.Width - 6.0) / width).min((slot.Height - 4.0) / height);
    let animated = t >= 0.8 && positive_float(view, "rate") >= 0.5;
    let (dx, dy) = if !animated {
        (0.0, 0.0)
    } else {
        match key {
            "bulletTrain" | "maglev" => (2.0 * (t * TAU / 0.85).sin(), -0.5),
            "jetliner" | "fighterJet" | "hypersonic" => (0.0, 1.5 * (t * TAU / 1.2).cos()),
            "rocket" => {
                let d = (t * TAU / 0.3).sin();
                (d, -d)
            }
            _ => (
                0.0,
                -0.7 * (1.0 - (t * TAU / if key == "walk" { 0.8 } else { 0.4 }).cos()),
            ),
        }
    };
    let mut saved = 0;
    GdipSaveGraphics(g, &mut saved);
    GdipTranslateWorldTransform(
        g,
        slot.X + (slot.Width - width * scale) / 2.0 + dx as f32,
        slot.Y + slot.Height - 2.0 - height * scale + dy as f32,
        MatrixOrderPrepend,
    );
    GdipScaleWorldTransform(g, scale, scale, MatrixOrderPrepend);
    GdipTranslateWorldTransform(
        g,
        -values(bounds, 0),
        -values(bounds, 1),
        MatrixOrderPrepend,
    );
    let mut leg = 1.0;
    for part in array_value(art, "parts") {
        let mut path = std::ptr::null_mut();
        if GdipCreatePath(FillModeWinding, &mut path).0 != 0 {
            continue;
        }
        let role = part["role"].as_str().unwrap_or_default();
        let circle = &part["circle"];
        if circle.is_array() {
            let radius = values(circle, 2);
            GdipAddPathEllipse(
                path,
                values(circle, 0) - radius,
                values(circle, 1) - radius,
                radius * 2.0,
                radius * 2.0,
            );
        }
        let (mut x, mut y) = (0.0, 0.0);
        for command in array_value(part, "commands") {
            let a = |i| values(command, i);
            match command[0].as_str() {
                Some("M") => {
                    GdipStartPathFigure(path);
                    x = a(1);
                    y = a(2);
                }
                Some("L") => {
                    GdipAddPathLine(path, x, y, a(1), a(2));
                    x = a(1);
                    y = a(2);
                }
                Some("C") => {
                    GdipAddPathBezier(path, x, y, a(1), a(2), a(3), a(4), a(5), a(6));
                    x = a(5);
                    y = a(6);
                }
                Some("Z") => {
                    GdipClosePathFigure(path);
                }
                _ => {}
            }
        }
        let mut state = 0;
        GdipSaveGraphics(g, &mut state);
        let pivot = &part["pivot"];
        if animated && pivot.is_array() {
            let angle = if role == "leg" {
                let a = leg * 18.0 * (t * TAU / 1.6).sin();
                leg = -leg;
                a
            } else {
                let period = match key {
                    "car" | "sportsCar" | "raceCar" => 0.3,
                    "ebike" | "motorcycle" => 0.45,
                    _ => 0.65,
                };
                t / period * 360.0
            };
            GdipTranslateWorldTransform(g, values(pivot, 0), values(pivot, 1), MatrixOrderPrepend);
            GdipRotateWorldTransform(g, angle as f32, MatrixOrderPrepend);
            GdipTranslateWorldTransform(
                g,
                -values(pivot, 0),
                -values(pivot, 1),
                MatrixOrderPrepend,
            );
        }
        let mut alpha = if matches!(role, "detail" | "rim" | "spoke") {
            0.72
        } else {
            1.0
        };
        if animated && matches!(role, "flame" | "flameCore" | "shock" | "glow") {
            alpha *= 0.55
                + 0.225
                    * (1.0 + (t * TAU / 0.36 + if role == "flameCore" { PI } else { 0.0 }).sin());
        }
        let weight = if alpha < 1.0 {
            0.9
        } else if role == "wheel" {
            1.25
        } else {
            1.45
        };
        let mut pen = std::ptr::null_mut();
        if GdipCreatePen1(
            gdip_color_alpha(&string_value(view, "vehicleColor"), (alpha * 255.0) as u8),
            weight / scale,
            windows::Win32::Graphics::GdiPlus::UnitWorld,
            &mut pen,
        )
        .0 == 0
        {
            GdipSetPenLineJoin(pen, LineJoinRound);
            GdipSetPenStartCap(pen, LineCapRound);
            GdipSetPenEndCap(pen, LineCapRound);
            GdipDrawPath(g, pen, path);
            GdipDeletePen(pen);
        }
        GdipRestoreGraphics(g, state);
        GdipDeletePath(path);
    }
    GdipRestoreGraphics(g, saved);
    true
}

pub(super) struct Pending {
    pub id: String,
    pub request: String,
    pub start: Instant,
    pub completed: Option<Instant>,
}

impl Pending {
    pub fn expired(&self) -> bool {
        self.completed.map_or_else(
            || self.start.elapsed().as_secs_f64() > 45.0,
            |time| time.elapsed().as_secs_f64() > 0.85,
        )
    }
    pub fn launch_scale(&self, now: Instant) -> f64 {
        if self.completed.is_some() {
            return 1.0;
        }
        let progress = (now.saturating_duration_since(self.start).as_secs_f64() / 0.45).min(1.0);
        if progress < 0.52 {
            1.0 - 0.032 * (PI * progress / 0.52).sin()
        } else {
            1.0 + 0.012 * (PI * (progress - 0.52) / 0.48).sin()
        }
    }

    pub unsafe fn draw(&self, g: *mut GpGraphics, circle: bool, now: Instant) {
        let t = now.saturating_duration_since(self.start).as_secs_f64();
        let p = self.completed.map_or(0.0, |time| {
            (now.saturating_duration_since(time).as_secs_f64() / 0.85).min(1.0)
        });
        let done = self.completed.is_some();
        let launch = if done { 1.0 } else { (t / 0.45).min(1.0) };
        let opacity = if done {
            1.0 - ease_out_cubic((p - 0.35) / 0.65)
        } else {
            (t / 0.16).min(1.0)
        };
        let motion = 1.0 - ease_out_cubic(p);
        let (cx, cy) = if circle { (84.0, 84.0) } else { (215.0, 55.0) };
        let frame = |grow: f32, color: u32| {
            if circle {
                let mut pen = std::ptr::null_mut();
                if GdipCreatePen1(color, 1.6, UnitPixel, &mut pen).0 == 0 {
                    let radius = 77.0 + grow;
                    GdipDrawEllipse(g, pen, cx - radius, cy - radius, 2.0 * radius, 2.0 * radius);
                    GdipDeletePen(pen);
                }
            } else {
                gdip_draw_rounded_box(
                    g,
                    9.5 - grow,
                    8.5 - grow * 0.5,
                    411.0 + grow * 2.0,
                    93.0 + grow,
                    10.0,
                    0,
                    color,
                );
            }
        };
        if !circle {
            gdip_draw_rounded_box(
                g,
                1.5,
                1.5,
                427.0,
                107.0,
                10.0,
                gdip_color_alpha("#03111B", (54.0 * opacity) as u8),
                0,
            );
        }
        frame(
            0.0,
            gdip_color_alpha(
                "#5DD8FF",
                (if circle { 170.0 } else { 128.0 } * motion) as u8,
            ),
        );
        if launch < 1.0 {
            frame(
                10.0 * ease_out_cubic(launch) as f32,
                gdip_color_alpha("#52DAFF", (155.0 * (1.0 - launch)) as u8),
            )
        }
        if done {
            frame(
                18.0 * ease_out_cubic(p) as f32,
                gdip_color_alpha("#66FFDA", (185.0 * (1.0 - p)) as u8),
            )
        }
        let mut points = [(0.0f32, 0.0f32, 0.0f64); 3];
        for (i, point) in points.iter_mut().enumerate() {
            let i = i as f64;
            let angle = (TAU * i / 3.0
                + t * (4.8 + 0.58 * (t * 3.4 + i * 1.37).sin())
                + 0.18 * (t * 11.5 + i * 2.1).sin()
                + 0.05 * (t * 24.0 + i * 0.73).sin())
            .rem_euclid(TAU);
            let jitter = 0.62 * (t * 15.0 + i * 1.91).sin() + 0.34 * (t * 27.0 + i * 0.43).sin();
            let pulse = (((t * 9.0 + i * 2.2).sin() - 0.35) / 0.65).clamp(0.0, 1.0);
            let (x, y) = if circle {
                let r = 77.0 + jitter * 4.2;
                (84.0 + r * angle.cos(), 84.0 + r * angle.sin())
            } else {
                let d = angle / TAU * 1008.0;
                if d < 411.0 {
                    (9.5 + d, 8.5 + jitter)
                } else if d < 504.0 {
                    (420.5 + jitter, 8.5 + d - 411.0)
                } else if d < 915.0 {
                    (420.5 - d + 504.0, 101.5 + jitter)
                } else {
                    (9.5 + jitter, 101.5 - d + 915.0)
                }
            };
            *point = (x as f32, y as f32, pulse);
        }
        for (i, &(x, y, pulse)) in points.iter().enumerate() {
            let (nx, ny, other) = points[(i + 1) % 3];
            let strength = pulse.min(other);
            let mut pen = std::ptr::null_mut();
            if strength > 0.08
                && GdipCreatePen1(
                    gdip_color_alpha("#66FFDA", (150.0 * strength * motion) as u8),
                    strength.max(0.55) as f32,
                    UnitPixel,
                    &mut pen,
                )
                .0 == 0
            {
                GdipDrawLine(g, pen, x, y, nx, ny);
                GdipDeletePen(pen);
            }
            for (radius, color, a) in [
                (5.8 + pulse * 2.2, "#42E1FF", 95.0 + pulse * 90.0),
                (2.0, "#EEFFFF", 242.0),
            ] {
                let r = radius as f32;
                let mut brush = std::ptr::null_mut();
                if GdipCreateSolidFill(gdip_color_alpha(color, (a * motion) as u8), &mut brush).0
                    == 0
                {
                    GdipFillEllipse(g, brush.cast(), x - r, y - r, r * 2.0, r * 2.0);
                    GdipDeleteBrush(brush.cast());
                }
            }
        }
        let mut fmt = std::ptr::null_mut();
        if GdipStringFormatGetGenericDefault(&mut fmt).0 == 0 {
            GdipSetStringFormatAlign(fmt, StringAlignmentCenter);
            GdipSetStringFormatLineAlign(fmt, StringAlignmentCenter);
            let width = if circle { 90.0 } else { 94.0 };
            let area = card::rect(cx - width / 2.0, cy - 16.0, width, 32.0);
            gdip_draw_rounded_box(
                g,
                area.X,
                area.Y,
                width,
                32.0,
                10.0,
                gdip_color_alpha("#051722", (150.0 * opacity) as u8),
                gdip_color_alpha(
                    if done { "#76FFCA" } else { "#4CD5FF" },
                    (190.0 * opacity) as u8,
                ),
            );
            if opacity > 0.05 {
                gdip_draw_text_in_rect(
                    g,
                    "Microsoft YaHei UI",
                    fmt,
                    if done { "已跳转" } else { "正在跳转" },
                    area,
                    13.33,
                    1,
                    if done { "#CCFFE8" } else { "#E5FAFF" },
                );
            }
            GdipDeleteStringFormat(fmt);
        }
    }
}
