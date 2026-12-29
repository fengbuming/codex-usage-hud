#![windows_subsystem = "windows"]

mod card;
mod effects;
mod hotspots;
mod scene;
mod surface;
use effects::{Liquid, Pending, Tide};
use surface::Surface;

use hotspots::{Hotspots, WM_HOTSPOT_CLICKED};
use serde_json::{json, Map, Value};
use std::collections::{HashMap, HashSet};
use std::ffi::OsStr;
use std::fs;
use std::os::windows::ffi::OsStrExt;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};
use std::thread;
use std::time::{Instant, SystemTime, UNIX_EPOCH};
use windows::core::{w, PCWSTR};
use windows::Win32::Foundation::{
    CloseHandle, COLORREF, HANDLE, HWND, LPARAM, LRESULT, POINT, RECT, SIZE, WAIT_OBJECT_0, WPARAM,
};
use windows::Win32::Graphics::Gdi::{
    BeginPaint, CreateCompatibleDC, DeleteDC, DeleteObject, EndPaint, InvalidateRect, SelectObject,
    PAINTSTRUCT,
};
use windows::Win32::Graphics::GdiPlus::{
    CombineModeIntersect, DashStyleDash, FillModeWinding, FontStyleBold, GdipAddPathArc,
    GdipAddPathEllipse, GdipAddPathLine2, GdipClosePathFigure, GdipCreateFont,
    GdipCreateFontFamilyFromName, GdipCreateLineBrushFromRect, GdipCreatePath,
    GdipCreatePathGradientFromPath, GdipCreatePen1, GdipCreateSolidFill, GdipDeleteBrush,
    GdipDeleteFont, GdipDeleteFontFamily, GdipDeleteGraphics, GdipDeletePath, GdipDeletePen,
    GdipDeleteStringFormat, GdipDrawEllipse, GdipDrawPath, GdipDrawString, GdipFillEllipse,
    GdipFillPath, GdipMeasureString, GdipRestoreGraphics, GdipRotateWorldTransform,
    GdipSaveGraphics, GdipSetClipPath, GdipSetLinePresetBlend, GdipSetPathGradientCenterColor,
    GdipSetPathGradientSurroundColorsWithCount, GdipSetPenDashStyle, GdipSetSmoothingMode,
    GdipSetStringFormatAlign, GdipSetStringFormatLineAlign, GdipSetTextRenderingHint,
    GdipStringFormatGetGenericDefault, GdipTranslateWorldTransform, GdiplusShutdown,
    GdiplusStartup, GdiplusStartupInput, GdiplusStartupOutput, GpBrush, GpFont, GpFontFamily,
    GpGraphics, GpLineGradient, GpPath, GpPathGradient, GpPen, GpStringFormat,
    LinearGradientModeForwardDiagonal, LinearGradientModeHorizontal, LinearGradientModeVertical,
    MatrixOrderPrepend, PointF, RectF, SmoothingModeAntiAlias8x8, StringAlignmentCenter,
    TextRenderingHintAntiAliasGridFit, UnitPixel, WrapModeTileFlipXY,
};
use windows::Win32::Storage::FileSystem::{
    FindFirstChangeNotificationW, FindNextChangeNotification, FILE_NOTIFY_CHANGE,
    FILE_NOTIFY_CHANGE_FILE_NAME, FILE_NOTIFY_CHANGE_LAST_WRITE,
};
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::System::Threading::{
    GetExitCodeProcess, OpenProcess, WaitForSingleObject, PROCESS_QUERY_LIMITED_INFORMATION,
};
use windows::Win32::UI::WindowsAndMessaging::{
    AllowSetForegroundWindow, CreateWindowExW, DefWindowProcW, DestroyWindow, DispatchMessageW,
    GetCursorPos, GetMessageW, GetSystemMetrics, KillTimer, PostMessageW, PostQuitMessage,
    RegisterClassW, SetTimer, SetWindowPos, ShowWindow, TranslateMessage, CS_HREDRAW, CS_VREDRAW,
    HWND_TOPMOST, MSG, SM_CXSCREEN, SM_CYSCREEN, SWP_NOACTIVATE, SW_SHOWNOACTIVATE, WM_APP,
    WM_CREATE, WM_DESTROY, WM_ERASEBKGND, WM_PAINT, WM_TIMER, WNDCLASSW, WS_EX_LAYERED,
    WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_EX_TRANSPARENT, WS_POPUP,
};

const WINDOW_WIDTH: i32 = 430;
const CARD_HEIGHT: i32 = 110;
const COMPLETED_SIZE: i32 = 168;
const COMPLETED_ROW_HEIGHT: i32 = 180;
const COMPLETED_GAP: i32 = 8;
const CARD_GAP: i32 = 8;
const COMPLETED_INTRO_MS: u128 = 520;
const TOP_OFFSET: i32 = 56;
const SIDE_MARGIN: i32 = 16;
const BASE_ALPHA: u8 = 224;
const HOVER_ALPHA: u8 = 56;

const TIMER_ID: usize = 1;
const ANIMATION_TIMER_ID: usize = 2;
const POINTER_TIMER_ID: usize = 3;
const CARD_TO_COMPLETED_SHRINK_MS: u128 = 220;
const CARD_TO_COMPLETED_PAUSE_MS: u128 = 140;
const CARD_TO_COMPLETED_FLY_MS: u128 = 520;
const COMPLETED_TO_CARD_SHIFT_MS: u128 = 300;
const COMPLETED_TO_CARD_FADE_OUT_MS: u128 = 200;
const COMPLETED_TO_CARD_FADE_IN_MS: u128 = 150;
const COMPLETED_TO_CARD_DESCEND_MS: u128 = 400;
const COMPLETED_DISMISS_MS: u128 = 1200;
const WM_STATE_CHANGED: u32 = WM_APP + 4;
const ERROR_STILL_ACTIVE: u32 = 259;

unsafe impl Send for OverlayApp {}

static APP: OnceLock<Mutex<OverlayApp>> = OnceLock::new();

#[derive(Clone)]
struct HitRegion {
    rect: RECT,
    action: HitAction,
}

#[derive(Clone)]
enum HitAction {
    Activate(Value),
    Toggle(String),
    Copy(String),
    Dismiss(Value),
    SystemAction(Value),
    RestAction(Value),
}

struct OverlayApp {
    hwnd: HWND,
    state_path: PathBuf,
    command_path: PathBuf,
    dismissal_path: PathBuf,
    owner_pid: u32,
    state: Value,
    displayed: Vec<Value>,
    hits: Vec<HitRegion>,
    hotspots: Hotspots,
    hover_regions: Vec<(RECT, bool)>,
    item_rects: HashMap<String, RECT>,
    window_rect: RECT,
    hovered: bool,
    hot_action: Option<String>,
    ready_system_action: String,
    item_limit: usize,
    side: String,
    transition: Option<ItemTransition>,
    completed_intro: HashMap<String, Instant>,
    expanded: HashSet<String>,
    scroll: HashMap<String, (String, Instant)>,
    pending: Option<Pending>,
    completed_liquid: HashMap<String, Liquid>,
    active_tide: HashMap<String, Tide>,
    shimmer: HashMap<String, Instant>,
    visible: bool,
    animation_timer_interval: u32,
    pointer_timer_running: bool,
}

struct ItemTransition {
    item_id: String,
    kind: TransitionKind,
    from_item: Value,
    to_item: Value,
    from_rect: RECT,
    edge_rect: RECT,
    to_rect: RECT,
    old_rects: HashMap<String, RECT>,
    new_rects: HashMap<String, RECT>,
    layout_width: i32,
    started_at: Instant,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum TransitionKind {
    CardToCompleted,
    CompletedToCard,
    CompletedDismiss,
}

impl ItemTransition {
    fn shift_ms(&self) -> u128 {
        if self
            .old_rects
            .values()
            .filter(|rect| rect.right - rect.left == COMPLETED_SIZE)
            .count()
            <= 1
        {
            COMPLETED_TO_CARD_FADE_OUT_MS
        } else {
            COMPLETED_TO_CARD_SHIFT_MS
        }
    }

    fn rect_at(&self, elapsed: u128) -> RECT {
        match self.kind {
            TransitionKind::CardToCompleted => {
                if elapsed < CARD_TO_COMPLETED_SHRINK_MS {
                    let progress =
                        ease_out_cubic(elapsed as f64 / CARD_TO_COMPLETED_SHRINK_MS as f64);
                    interpolate_rect(self.from_rect, self.edge_rect, progress)
                } else if elapsed < CARD_TO_COMPLETED_SHRINK_MS + CARD_TO_COMPLETED_PAUSE_MS {
                    self.edge_rect
                } else {
                    let fly_elapsed =
                        elapsed - CARD_TO_COMPLETED_SHRINK_MS - CARD_TO_COMPLETED_PAUSE_MS;
                    let progress =
                        ease_in_out_quad(fly_elapsed as f64 / CARD_TO_COMPLETED_FLY_MS as f64);
                    interpolate_rect(self.edge_rect, self.to_rect, progress)
                }
            }
            TransitionKind::CompletedToCard => {
                let start = self.shift_ms() + COMPLETED_TO_CARD_FADE_IN_MS;
                if elapsed < self.shift_ms() {
                    self.from_rect
                } else if elapsed < start {
                    self.edge_rect
                } else {
                    interpolate_rect(
                        self.edge_rect,
                        self.to_rect,
                        ease_out_back(
                            (elapsed - start) as f64 / COMPLETED_TO_CARD_DESCEND_MS as f64,
                        ),
                    )
                }
            }
            TransitionKind::CompletedDismiss => self.from_rect,
        }
    }

    fn finished(&self) -> bool {
        let duration = match self.kind {
            TransitionKind::CardToCompleted => {
                CARD_TO_COMPLETED_SHRINK_MS + CARD_TO_COMPLETED_PAUSE_MS + CARD_TO_COMPLETED_FLY_MS
            }
            TransitionKind::CompletedToCard => {
                self.shift_ms() + COMPLETED_TO_CARD_FADE_IN_MS + COMPLETED_TO_CARD_DESCEND_MS
            }
            TransitionKind::CompletedDismiss => COMPLETED_DISMISS_MS,
        };
        self.started_at.elapsed().as_millis() >= duration
    }

    fn layout_rect(&self, item_id: &str, final_rect: RECT, elapsed: u128) -> RECT {
        let (Some(old_rect), Some(new_rect)) =
            (self.old_rects.get(item_id), self.new_rects.get(item_id))
        else {
            return final_rect;
        };
        match self.kind {
            TransitionKind::CardToCompleted => {
                let move_start = CARD_TO_COMPLETED_SHRINK_MS + CARD_TO_COMPLETED_PAUSE_MS;
                let fly = elapsed.saturating_sub(move_start) as f64;
                if old_rect.right - old_rect.left == WINDOW_WIDTH
                    && old_rect.top < self.from_rect.top
                {
                    let travel = (self.edge_rect.top + 55 - 84).abs().max(1) as f64;
                    let delay =
                        (520.0 * (self.edge_rect.top - old_rect.top) as f64 / travel).round();
                    let start = (delay - 86.0).clamp(0.0, 173.0);
                    let mut away = *old_rect;
                    offset(
                        &mut away,
                        if self.edge_rect.left == self.from_rect.left {
                            176
                        } else {
                            -176
                        },
                        0,
                    );
                    if fly < 347.0 {
                        return interpolate_rect(
                            *old_rect,
                            away,
                            ease_in_out_quad((fly - start) / 173.0),
                        );
                    }
                    return interpolate_rect(
                        away,
                        *new_rect,
                        ease_in_out_quad((fly - 347.0) / 173.0),
                    );
                }
                interpolate_rect(
                    *old_rect,
                    *new_rect,
                    ease_in_out_quad(fly / CARD_TO_COMPLETED_FLY_MS as f64),
                )
            }
            TransitionKind::CompletedToCard => {
                let start = self.shift_ms() + COMPLETED_TO_CARD_FADE_IN_MS;
                let progress =
                    elapsed.saturating_sub(start) as f64 / COMPLETED_TO_CARD_DESCEND_MS as f64;
                if old_rect.right - old_rect.left == COMPLETED_SIZE {
                    let mut staged = *new_rect;
                    offset(
                        &mut staged,
                        if self.edge_rect.left == 0 { 176 } else { -176 },
                        0,
                    );
                    if elapsed < start {
                        return interpolate_rect(
                            *old_rect,
                            staged,
                            ease_in_out_quad(elapsed as f64 / self.shift_ms() as f64),
                        );
                    }
                    return interpolate_rect(staged, *new_rect, ease_in_out_quad(progress));
                }
                interpolate_rect(*old_rect, *new_rect, ease_out_back(progress))
            }
            TransitionKind::CompletedDismiss => {
                if old_rect.right - old_rect.left == WINDOW_WIDTH
                    || elapsed <= COMPLETED_DISMISS_MS - COMPLETED_TO_CARD_SHIFT_MS
                {
                    *old_rect
                } else {
                    let shift_elapsed =
                        elapsed - (COMPLETED_DISMISS_MS - COMPLETED_TO_CARD_SHIFT_MS);
                    let progress =
                        ease_in_out_quad(shift_elapsed as f64 / COMPLETED_TO_CARD_SHIFT_MS as f64);
                    interpolate_rect(*old_rect, *new_rect, progress)
                }
            }
        }
    }
}

fn ease_out_cubic(value: f64) -> f64 {
    let value = value.clamp(0.0, 1.0);
    1.0 - (1.0 - value).powi(3)
}

fn ease_in_out_quad(value: f64) -> f64 {
    let value = value.clamp(0.0, 1.0);
    if value < 0.5 {
        2.0 * value * value
    } else {
        1.0 - (-2.0 * value + 2.0).powi(2) / 2.0
    }
}

fn ease_out_back(value: f64) -> f64 {
    let value = value.clamp(0.0, 1.0);
    let c1 = 1.70158;
    let c3 = c1 + 1.0;
    1.0 + c3 * (value - 1.0).powi(3) + c1 * (value - 1.0).powi(2)
}

fn interpolate_rect(start: RECT, end: RECT, progress: f64) -> RECT {
    RECT {
        left: interpolate_i32(start.left, end.left, progress),
        top: interpolate_i32(start.top, end.top, progress),
        right: interpolate_i32(start.right, end.right, progress),
        bottom: interpolate_i32(start.bottom, end.bottom, progress),
    }
}

fn interpolate_i32(start: i32, end: i32, progress: f64) -> i32 {
    (start as f64 + (end - start) as f64 * progress).round() as i32
}

fn detect_item_transition(
    previous: &[Value],
    next: &[Value],
    side: &str,
) -> Option<ItemTransition> {
    let layout_width = item_layout_width(previous)
        .max(item_layout_width(next))
        .max(WINDOW_WIDTH + 176);
    let previous_rects = layout_item_rects(previous, side, layout_width);
    let next_rects = layout_item_rects(next, side, layout_width);
    for old_item in previous {
        let item_id = string_value(old_item, "id");
        if item_id.is_empty() {
            continue;
        }
        let Some(new_item) = next.iter().find(|item| string_value(item, "id") == item_id) else {
            continue;
        };
        let was_completed = string_value(old_item, "status") == "recent";
        let is_completed = string_value(new_item, "status") == "recent";
        if was_completed == is_completed {
            continue;
        }
        let Some(from_rect) = previous_rects.get(&item_id).cloned() else {
            continue;
        };
        let Some(to_rect) = next_rects.get(&item_id).cloned() else {
            continue;
        };
        return Some(ItemTransition {
            item_id,
            kind: if was_completed {
                TransitionKind::CompletedToCard
            } else {
                TransitionKind::CardToCompleted
            },
            from_item: old_item.clone(),
            to_item: new_item.clone(),
            from_rect,
            edge_rect: if was_completed {
                local_rect(
                    if side == "left" {
                        0
                    } else {
                        layout_width - COMPLETED_SIZE
                    },
                    0,
                    COMPLETED_SIZE,
                    COMPLETED_ROW_HEIGHT,
                )
            } else {
                edge_circle_rect(from_rect, side)
            },
            to_rect,
            old_rects: previous_rects,
            new_rects: next_rects,
            layout_width,
            started_at: Instant::now(),
        });
    }
    None
}

fn edge_circle_rect(card: RECT, side: &str) -> RECT {
    let diameter = card.bottom - card.top;
    let left = if side == "left" {
        card.left
    } else {
        card.right - diameter
    };
    local_rect(left, card.top, diameter, diameter)
}

fn item_layout_width(items: &[Value]) -> i32 {
    let completed_count = items
        .iter()
        .filter(|item| string_value(item, "status") == "recent")
        .count();
    (completed_count as i32 * COMPLETED_SIZE
        + COMPLETED_GAP * completed_count.saturating_sub(1) as i32)
        .max(WINDOW_WIDTH)
}

fn layout_item_rects(items: &[Value], side: &str, layout_width: i32) -> HashMap<String, RECT> {
    let completed: Vec<&Value> = items
        .iter()
        .filter(|item| string_value(item, "status") == "recent")
        .collect();
    let active: Vec<&Value> = items
        .iter()
        .filter(|item| string_value(item, "status") != "recent")
        .collect();
    let row_width = completed.len() as i32 * COMPLETED_SIZE
        + COMPLETED_GAP * completed.len().saturating_sub(1) as i32;
    let layout_width = layout_width.max(WINDOW_WIDTH).max(row_width);
    let mut x = layout_width - row_width;
    let mut rects = HashMap::with_capacity(items.len());
    for item in completed {
        let card_x = if side == "left" {
            layout_width - x - COMPLETED_SIZE
        } else {
            x
        };
        rects.insert(
            string_value(item, "id"),
            local_rect(card_x, 0, COMPLETED_SIZE, COMPLETED_ROW_HEIGHT),
        );
        x += COMPLETED_SIZE + COMPLETED_GAP;
    }
    let card_top = if rects.is_empty() {
        0
    } else {
        COMPLETED_ROW_HEIGHT + CARD_GAP
    };
    for (index, item) in active.into_iter().enumerate() {
        let top = card_top + index as i32 * (CARD_HEIGHT + CARD_GAP);
        let card_x = if side == "left" {
            0
        } else {
            layout_width - WINDOW_WIDTH
        };
        rects.insert(
            string_value(item, "id"),
            local_rect(card_x, top, WINDOW_WIDTH, CARD_HEIGHT),
        );
    }
    rects
}

fn work_card_hotspots(item: &Value, card_rect: RECT) -> Vec<HitRegion> {
    let is_rest = string_value(item, "kind") == "rest_reminder";
    let is_notice = bool_value(item, "systemNotice");
    let mut hits = Vec::with_capacity(3);
    if !is_rest
        && !bool_value(item, "systemAction")
        && (!is_notice || bool_value(item, "dismissible"))
    {
        hits.push(HitRegion {
            rect: local_rect(
                card_rect.left + WINDOW_WIDTH - 11,
                card_rect.top - 11,
                22,
                22,
            ),
            action: HitAction::Dismiss(item.clone()),
        });
    }
    if bool_value(item, "systemAction") {
        hits.push(HitRegion {
            rect: local_rect(card_rect.left + 10, card_rect.top + 81, 250, 18),
            action: HitAction::SystemAction(item.clone()),
        });
    }
    if !is_rest && !is_notice && !bool_value(item, "systemAction") && workdir_link_clickable(item) {
        let mut rect = card::footer_bounds(item);
        offset(&mut rect, card_rect.left, card_rect.top);
        hits.push(HitRegion {
            rect,
            action: HitAction::Activate(item.clone()),
        });
    }
    hits
}

fn offset(rect: &mut RECT, x: i32, y: i32) {
    rect.left += x;
    rect.right += x;
    rect.top += y;
    rect.bottom += y;
}

fn pointer_over_hover_region(window_rect: RECT, regions: &[(RECT, bool)], point: POINT) -> bool {
    if !point_in_rect(&window_rect, point.x, point.y) {
        return false;
    }
    let x = point.x - window_rect.left;
    let y = point.y - window_rect.top;
    regions.iter().any(|(rect, completed)| {
        if *completed {
            let dx = x - rect.left - COMPLETED_SIZE / 2;
            let dy = y - rect.top - COMPLETED_SIZE / 2;
            dx * dx + dy * dy <= (COMPLETED_SIZE / 2).pow(2)
        } else {
            point_in_rect(rect, x, y)
        }
    })
}

fn workdir_link_clickable(item: &Value) -> bool {
    if let Some(clickable) = item["presentation"]["clickable"].as_bool() {
        return clickable;
    }
    if is_background_item(item) {
        return !first_non_empty(item, &["eventId", "id"]).is_empty();
    }
    let session_id = first_non_empty(item, &["sessionId", "id"]);
    let target_title = string_value(item, "targetTitle");
    if string_value(item, "clientKind").eq_ignore_ascii_case("cli") {
        return !string_value(item, "sessionId").is_empty()
            && !bool_value(item, "isSubagent")
            && !bool_value(item, "is_subagent");
    }
    !string_value(item, "workdir").is_empty()
        && (!session_id.is_empty() || !target_title.is_empty())
}

impl OverlayApp {
    fn new(state_path: PathBuf) -> Self {
        let command_path = state_path.with_file_name(format!(
            "{}-commands.jsonl",
            state_path
                .file_stem()
                .and_then(|stem| stem.to_str())
                .unwrap_or("work-overlay")
        ));
        let dismissal_path = state_path
            .parent()
            .unwrap_or_else(|| Path::new("."))
            .join("overlay-dismissals.json");
        Self {
            hwnd: HWND::default(),
            state_path,
            command_path,
            dismissal_path,
            owner_pid: 0,
            state: Value::Null,
            displayed: Vec::new(),
            hits: Vec::new(),
            hotspots: Hotspots::default(),
            hover_regions: Vec::new(),
            item_rects: HashMap::new(),
            window_rect: RECT::default(),
            hovered: false,
            hot_action: None,
            ready_system_action: String::new(),
            item_limit: 6,
            side: "right".to_string(),
            transition: None,
            completed_intro: HashMap::new(),
            expanded: HashSet::new(),
            scroll: HashMap::new(),
            pending: None,
            completed_liquid: HashMap::new(),
            active_tide: HashMap::new(),
            shimmer: HashMap::new(),
            visible: false,
            animation_timer_interval: 0,
            pointer_timer_running: false,
        }
    }

    fn read_state(&mut self) -> bool {
        let raw = match fs::read(&self.state_path) {
            Ok(raw) => raw,
            Err(_) => return false,
        };
        let next: Value = match serde_json::from_slice(&raw) {
            Ok(state) => state,
            Err(_) => return false,
        };
        if let Some(path) = next
            .get("commandPath")
            .and_then(Value::as_str)
            .filter(|v| !v.is_empty())
        {
            self.command_path = PathBuf::from(path);
        }
        self.state = next;
        if bool_value(&self.state, "close") {
            return true;
        }
        self.owner_pid = uint_value(&self.state, "ownerPid") as u32;
        if let Some(limit) = self.state["itemLimit"].as_u64() {
            self.item_limit = limit.clamp(1, 64) as usize;
        }
        self.side = string_value(&self.state, "side");
        if self.side != "left" {
            self.side = "right".to_string();
        }
        true
    }

    fn visible_items(&self) -> Vec<Value> {
        let raw = array_value(&self.state, "items");
        let dismissals = read_dismissals(&self.dismissal_path);
        let mut active = Vec::new();
        let mut completed = Vec::new();
        for item in raw {
            let item_id = string_value(item, "id");
            let saved = dismissals
                .get(&item_id)
                .and_then(|record| record.get("key"))
                .and_then(Value::as_str);
            if saved.is_some_and(|key| key == dismissal_key(item)) {
                continue;
            }
            if string_value(item, "status") == "recent" {
                completed.push(item.clone());
            } else {
                active.push(item.clone());
            }
        }
        let active_limit = self.item_limit.min(active.len());
        active.truncate(active_limit);
        let remaining = self.item_limit.saturating_sub(active.len());
        if completed.len() > remaining {
            completed.drain(..completed.len() - remaining);
        }
        active.extend(completed);
        active
    }

    fn effective_items(&self) -> Vec<Value> {
        let mut items = self.visible_items();
        if let Some(action) = object_value(&self.state, "systemAction") {
            if !string_value(&action, "id").is_empty() {
                items.insert(0, system_action_item(&action));
            }
        }
        if let Some(notice) = object_value(&self.state, "systemNotice") {
            if !string_value(&notice, "id").is_empty() {
                let item = system_notice_item(&notice);
                if !bool_value(&item, "dismissible")
                    || read_dismissals(&self.dismissal_path)
                        .get(&string_value(&item, "id"))
                        .is_none_or(|saved| saved["key"] != dismissal_key(&item))
                {
                    items.insert(0, item);
                }
            }
        }
        if let Some(card) = object_value(&self.state, "restCard") {
            items.insert(0, card);
        } else if let Some(reminder) = object_value(&self.state, "restReminder") {
            if bool_value(&reminder, "bubbleVisible") {
                items.insert(0, rest_reminder_item(&reminder));
            }
        }
        items
    }

    fn sync_animations(&mut self, items: &[Value]) {
        self.expanded.retain(|id| {
            items.iter().any(|item| {
                item["id"] == *id && !array_value(&item["presentation"], "rows").is_empty()
            })
        });
        for item in items {
            if let Some(old) = self.displayed.iter().find(|old| {
                old["id"] == item["id"] && old["status"] != "recent" && item["status"] != "recent"
            }) {
                let before = string_value(old, "lastText");
                if !before.is_empty()
                    && before != string_value(item, "lastText")
                    && array_value(&item["presentation"], "rows").is_empty()
                {
                    self.scroll
                        .insert(string_value(item, "id"), (before, Instant::now()));
                }
            }
        }
        self.sync_pending(items);
        let shimmer_ids: HashSet<String> = items
            .iter()
            .filter(|item| {
                !matches!(
                    string_value(item, "status").as_str(),
                    "recent" | "background_usage" | "draft"
                ) && !bool_value(item, "systemNotice")
                    && !bool_value(item, "systemAction")
                    && string_value(item, "kind") != "rest_reminder"
                    && (!first_non_empty(item, &["statusText", "statusLabel"]).is_empty()
                        || !string_value(&item["presentation"], "footer").is_empty()
                        || positive_float(&item["presentation"], "start") > 0.0)
            })
            .map(|item| string_value(item, "id"))
            .filter(|item_id| !item_id.is_empty())
            .collect();
        self.shimmer
            .retain(|item_id, _| shimmer_ids.contains(item_id));
        for item_id in shimmer_ids {
            self.shimmer.entry(item_id).or_insert_with(Instant::now);
        }
        let active_targets: HashMap<String, f64> = items
            .iter()
            .filter(|item| {
                matches!(
                    string_value(item, "status").as_str(),
                    "running" | "active" | "tool"
                ) && matches!(
                    string_value(item, "outputSpeedMode").as_str(),
                    "estimated" | "measured"
                )
            })
            .map(|item| {
                (
                    string_value(item, "id"),
                    positive_float(item, "outputTokensPerSecond"),
                )
            })
            .filter(|(item_id, speed)| !item_id.is_empty() && *speed >= 0.5)
            .collect();
        self.active_tide.retain(|id, tide| {
            if !active_targets.contains_key(id) {
                tide.target = 0.0;
            }
            items
                .iter()
                .any(|item| item["id"] == *id && item["status"] != "recent")
        });
        for (id, speed) in active_targets {
            let tide = self.active_tide.entry(id).or_insert_with(Tide::new);
            tide.target = ((speed / 6.0).ln_1p() / (400.0f64 / 6.0).ln_1p()).min(1.0);
        }
        let completed_liquids: HashMap<String, &Value> = items
            .iter()
            .filter(|item| string_value(item, "status") == "recent")
            .filter(|item| positive_float(item, "sessionOutputTokensPerSecond") > 0.0)
            .map(|item| (string_value(item, "id"), item))
            .filter(|(item_id, _)| !item_id.is_empty())
            .collect();
        let departing_badge = self.transition.as_ref().filter(|transition| {
            matches!(
                transition.kind,
                TransitionKind::CompletedToCard | TransitionKind::CompletedDismiss
            )
        });
        self.completed_liquid.retain(|item_id, _| {
            completed_liquids.contains_key(item_id)
                || departing_badge.is_some_and(|transition| transition.item_id == *item_id)
        });
        for (id, item) in completed_liquids {
            let flying = self.transition.as_ref().filter(|transition| {
                transition.kind == TransitionKind::CardToCompleted && transition.item_id == id
            });
            if self.displayed.iter().any(|old| {
                old["id"] == id
                    && (item["taskStartedAt"] != old["taskStartedAt"]
                        || item["taskIndex"] != old["taskIndex"])
            }) {
                self.completed_liquid.remove(&id);
            }
            let started = flying.map_or_else(Instant::now, |transition| transition.started_at);
            self.completed_liquid
                .entry(id)
                .or_insert_with(|| Liquid::new(item, flying.is_some(), started));
        }
        let completed_ids: Vec<String> = items
            .iter()
            .filter(|item| string_value(item, "status") == "recent")
            .map(|item| string_value(item, "id"))
            .filter(|item_id| !item_id.is_empty())
            .collect();
        self.completed_intro
            .retain(|item_id, _| completed_ids.contains(item_id));
        let transitioning_id = self
            .transition
            .as_ref()
            .filter(|transition| transition.kind == TransitionKind::CardToCompleted)
            .map(|transition| transition.item_id.clone());
        for item_id in completed_ids {
            if self
                .displayed
                .iter()
                .any(|old| old["id"] == item_id && old["status"] == "recent")
                || self.completed_intro.contains_key(&item_id)
                || transitioning_id.as_deref() == Some(item_id.as_str())
            {
                continue;
            }
            self.completed_intro.insert(item_id, Instant::now());
        }
    }

    fn sync_pending(&mut self, items: &[Value]) {
        let Some(pending) = self.pending.as_mut() else {
            return;
        };
        if self.state["systemNotice"]["relatedRequestId"] == pending.request || pending.expired() {
            self.pending = None;
        } else if let Some(item) = items.iter().find(|item| item["id"] == pending.id) {
            if bool_value(item, "current") {
                pending.completed.get_or_insert_with(Instant::now);
            }
        } else {
            self.pending = None
        }
    }

    fn tick(&mut self) {
        let now = Instant::now();
        self.scroll
            .retain(|_, (_, time)| time.elapsed().as_millis() < 180);
        if self.pending.as_ref().is_some_and(Pending::expired) {
            self.pending = None;
        }
        self.active_tide.retain(|_, tide| {
            tide.advance(now);
            tide.target > 0.0 || tide.heat > 0.006
        });
        for item in &self.displayed {
            if item["status"] != "recent" {
                continue;
            }
            if let Some(liquid) = self
                .completed_liquid
                .get_mut(item["id"].as_str().unwrap_or_default())
            {
                liquid.advance(item, now);
            }
        }
        if let Some(transition) = self
            .transition
            .as_ref()
            .filter(|t| t.from_item["status"] == "recent")
        {
            if let Some(liquid) = self.completed_liquid.get_mut(&transition.item_id) {
                liquid.advance(&transition.from_item, now);
            }
        }
        self.completed_intro
            .retain(|_, started| started.elapsed().as_millis() < COMPLETED_INTRO_MS);
        if self
            .transition
            .as_ref()
            .is_some_and(ItemTransition::finished)
        {
            self.transition = None;
            self.update_layout();
        }
        self.schedule();
    }

    fn schedule(&mut self) {
        if self.transition.is_some() || !self.scroll.is_empty() {
            self.ensure_animation_timer(16)
        } else if self.pending.is_some() {
            self.ensure_animation_timer(24)
        } else if self.has_active_animation() {
            self.ensure_animation_timer(33)
        } else {
            self.stop_animation_timer()
        }
    }

    fn ensure_animation_timer(&mut self, interval_ms: u32) {
        if self.animation_timer_interval == interval_ms {
            return;
        }
        let result = unsafe { SetTimer(Some(self.hwnd), ANIMATION_TIMER_ID, interval_ms, None) };
        if result != 0 {
            self.animation_timer_interval = interval_ms;
        }
    }

    fn stop_animation_timer(&mut self) {
        if self.animation_timer_interval == 0 {
            return;
        }
        let _ = unsafe { KillTimer(Some(self.hwnd), ANIMATION_TIMER_ID) };
        self.animation_timer_interval = 0;
    }

    fn has_active_animation(&self) -> bool {
        self.transition.is_some()
            || !self.completed_intro.is_empty()
            || !self.completed_liquid.is_empty()
            || !self.active_tide.is_empty()
            || !self.shimmer.is_empty()
    }

    fn update_layout(&mut self) {
        let mut items = self.effective_items();
        if self.transition.is_none() {
            let mut first = None;
            for item in &mut items {
                if let Some(old) = self.displayed.iter().find(|old| {
                    old["id"] == item["id"]
                        && (old["status"] == "recent") != (item["status"] == "recent")
                }) {
                    if first.is_some() {
                        *item = old.clone()
                    } else {
                        first = Some(string_value(item, "id"));
                    }
                }
            }
            if first.is_some() {
                self.transition = detect_item_transition(&self.displayed, &items, &self.side);
            }
        }
        self.sync_animations(&items);
        let screen_width = unsafe { GetSystemMetrics(SM_CXSCREEN) }.max(WINDOW_WIDTH);
        let screen_height = unsafe { GetSystemMetrics(SM_CYSCREEN) }.max(600);
        let transition_width = self
            .transition
            .as_ref()
            .map(|transition| transition.layout_width)
            .unwrap_or_default();
        let layout_width = item_layout_width(&items).max(transition_width);
        let item_rects = layout_item_rects(&items, &self.side, layout_width);
        let mut rects = Vec::with_capacity(items.len());
        self.hover_regions.clear();
        for item in &items {
            let is_completed = string_value(&item, "status") == "recent";
            let is_rest = string_value(&item, "kind") == "rest_reminder";
            let Some(card_rect) = item_rects.get(&string_value(item, "id")).cloned() else {
                continue;
            };
            self.hover_regions.push((card_rect, is_completed));
            if is_completed {
                rects.push(HitRegion {
                    rect: local_rect(card_rect.left + 16, card_rect.top + 18, 136, 86),
                    action: HitAction::Dismiss(item.clone()),
                });
                if workdir_link_clickable(item) {
                    rects.push(HitRegion {
                        rect: local_rect(
                            card_rect.left + 12,
                            card_rect.top + 124,
                            COMPLETED_SIZE - 24,
                            40,
                        ),
                        action: HitAction::Activate(item.clone()),
                    });
                }
            } else if is_rest {
                for (mut rect, action) in card::rest_buttons(item) {
                    offset(&mut rect, card_rect.left, card_rect.top);
                    let mut command = action.clone();
                    command["phase"] = item["phase"].clone();
                    rects.push(HitRegion {
                        rect,
                        action: HitAction::RestAction(command),
                    });
                }
            } else {
                rects.extend(work_card_hotspots(item, card_rect));
                let rows = array_value(&item["presentation"], "rows");
                if !rows.is_empty() {
                    let id = string_value(item, "id");
                    let expanded = self.expanded.contains(&id);
                    if expanded {
                        for (i, row) in rows.iter().enumerate() {
                            if row["action"] == "copy_command" && i + 1 < rows.len() {
                                rects.push(HitRegion {
                                    rect: local_rect(
                                        card_rect.left + 11,
                                        card_rect.top + 36 + i as i32 * 16,
                                        382,
                                        16,
                                    ),
                                    action: HitAction::Copy(string_value(row, "command")),
                                });
                            }
                        }
                    }
                    let mut rect = card::feed_button(expanded);
                    offset(&mut rect, card_rect.left, card_rect.top);
                    rects.push(HitRegion {
                        rect,
                        action: HitAction::Toggle(id),
                    });
                }
            }
        }
        self.hits = rects;
        self.item_rects = item_rects;
        let completed_count = items
            .iter()
            .filter(|item| string_value(item, "status") == "recent")
            .count();
        let active_count = items.len().saturating_sub(completed_count);
        let completed_height = if completed_count > 0 {
            COMPLETED_ROW_HEIGHT + if active_count > 0 { CARD_GAP } else { 0 }
        } else {
            0
        };
        let active_height = if active_count > 0 {
            active_count as i32 * (CARD_HEIGHT + CARD_GAP) - CARD_GAP
        } else {
            0
        };
        let dismissal_height = if self
            .transition
            .as_ref()
            .is_some_and(|transition| transition.kind == TransitionKind::CompletedDismiss)
        {
            COMPLETED_ROW_HEIGHT
        } else {
            0
        };
        let content_height = (completed_height + active_height)
            .max(dismissal_height)
            .max(
                self.transition
                    .as_ref()
                    .and_then(|t| t.old_rects.values().map(|r| r.bottom).max())
                    .unwrap_or(0),
            )
            .max(1);
        let window_height = content_height.min(screen_height - TOP_OFFSET - 12).max(1);
        let window_width = layout_width;

        let window_x = if self.side == "left" {
            SIDE_MARGIN
        } else {
            screen_width - window_width - SIDE_MARGIN
        };
        let next_window_rect = RECT {
            left: window_x - scene::PAD,
            top: TOP_OFFSET - scene::PAD,
            right: window_x + window_width + scene::PAD,
            bottom: TOP_OFFSET + window_height + scene::PAD,
        };
        if next_window_rect.left != self.window_rect.left
            || next_window_rect.top != self.window_rect.top
            || next_window_rect.right != self.window_rect.right
            || next_window_rect.bottom != self.window_rect.bottom
        {
            self.window_rect = next_window_rect;
            let _ = unsafe {
                SetWindowPos(
                    self.hwnd,
                    Some(HWND_TOPMOST),
                    self.window_rect.left,
                    self.window_rect.top,
                    self.window_rect.right - self.window_rect.left,
                    self.window_rect.bottom - self.window_rect.top,
                    SWP_NOACTIVATE,
                )
            };
        }
        let should_show = !items.is_empty() || self.transition.is_some();
        if should_show != self.visible {
            self.visible = should_show;
            let _ = unsafe {
                ShowWindow(
                    self.hwnd,
                    if should_show {
                        SW_SHOWNOACTIVATE
                    } else {
                        windows::Win32::UI::WindowsAndMessaging::SW_HIDE
                    },
                )
            };
        }
        let mut screen_hits = Vec::new();
        if self.transition.is_none() {
            screen_hits.extend(self.hits.iter().filter_map(|hit| {
                let rect = RECT {
                    left: self.window_rect.left + scene::PAD + hit.rect.left,
                    top: self.window_rect.top + scene::PAD + hit.rect.top,
                    right: self.window_rect.left + scene::PAD + hit.rect.right,
                    bottom: (self.window_rect.top + scene::PAD + hit.rect.bottom)
                        .min(self.window_rect.bottom),
                };
                (rect.top < rect.bottom).then_some(rect)
            }));
        }
        self.hotspots.update(self.hwnd, screen_hits);
        if items.is_empty() && self.pointer_timer_running {
            let _ = unsafe { KillTimer(Some(self.hwnd), POINTER_TIMER_ID) };
            self.pointer_timer_running = false;
        } else if !items.is_empty() && !self.pointer_timer_running {
            let _ = unsafe { SetTimer(Some(self.hwnd), POINTER_TIMER_ID, 60, None) };
            self.pointer_timer_running = true;
        }
        self.displayed = items;
        self.sync_system_action_ready();
        self.schedule();
        self.sync_pointer();
    }

    fn sync_system_action_ready(&mut self) {
        let id = string_value(&self.state["systemAction"], "id");
        if id.is_empty() {
            self.ready_system_action.clear();
        } else if self.ready_system_action != id
            && self.append_command(json!({
                "action": "systemActionReady",
                "actionId": id,
                "reportedAt": now_secs(),
            }))
        {
            self.ready_system_action = id;
        }
    }

    fn sync_pointer(&mut self) {
        let mut point = POINT::default();
        if unsafe { GetCursorPos(&mut point) }.is_err() {
            return;
        }
        let x = point.x - self.window_rect.left - scene::PAD;
        let y = point.y - self.window_rect.top - scene::PAD;
        let hot = self
            .transition
            .is_none()
            .then(|| {
                self.hits
                    .iter()
                    .rev()
                    .find(|hit| point_in_rect(&hit.rect, x, y))
            })
            .flatten();
        let action = hot.and_then(|hit| match &hit.action {
            HitAction::Dismiss(item) => Some(string_value(item, "id")),
            _ => None,
        });
        let hovered = hot.is_none()
            && pointer_over_hover_region(
                self.window_rect,
                &self.hover_regions,
                POINT {
                    x: point.x - scene::PAD,
                    y: point.y - scene::PAD,
                },
            );
        if hovered != self.hovered || self.hot_action != action {
            self.hot_action = action;
            self.hovered = hovered;
            let _ = unsafe { InvalidateRect(Some(self.hwnd), None, false) };
        }
    }

    fn hit_action(&self, x: i32, y: i32) -> Option<HitAction> {
        if self
            .transition
            .as_ref()
            .is_some_and(|transition| !transition.finished())
        {
            return None;
        }
        self.hits
            .iter()
            .rev()
            .find(|hit| point_in_rect(&hit.rect, x, y))
            .map(|hit| hit.action.clone())
    }

    fn append_command(&self, fields: Value) -> bool {
        let now_ms = now_millis();
        let request_id = format!("{}-{now_ms}", std::process::id());
        let mut command = fields.as_object().cloned().unwrap_or_default();
        command.insert("schemaVersion".to_string(), json!(1));
        command.insert("messageType".to_string(), json!("overlay.command"));
        command.insert("messageId".to_string(), json!(request_id));
        command.insert("createdAt".to_string(), json!(now_iso()));
        command.entry("requestId").or_insert(json!(request_id));
        command.insert("requestedAt".to_string(), json!(now_secs()));
        let mut bytes = match serde_json::to_vec(&Value::Object(command)) {
            Ok(bytes) => bytes,
            Err(_) => return false,
        };
        bytes.push(b'\n');
        use std::io::Write;
        let mut file = match fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&self.command_path)
        {
            Ok(file) => file,
            Err(_) => return false,
        };
        file.write_all(&bytes).is_ok()
    }

    fn dismiss_item(&self, item: &Value) {
        let item_id = string_value(item, "id");
        if item_id.is_empty() {
            return;
        }
        if is_background_item(item) {
            let event_id = string_value(item, "eventId");
            let _ = self.append_command(json!({
                "action": "dismissBackgroundUsage",
                "eventId": if event_id.is_empty() { item_id } else { event_id },
            }));
            return;
        }
        let mut dismissals = read_dismissals(&self.dismissal_path);
        dismissals.insert(
            item_id,
            json!({ "key": dismissal_key(item), "dismissedAt": now_secs() }),
        );
        persist_dismissals(&self.dismissal_path, &dismissals);
    }

    fn start_completed_dismissal(&mut self, item: &Value) -> bool {
        let item_id = string_value(item, "id");
        let Some(from_rect) = self.item_rects.get(&item_id).cloned() else {
            return false;
        };
        let old_rects = self.item_rects.clone();
        let layout_width = self.window_rect.right - self.window_rect.left - 2 * scene::PAD;
        self.dismiss_item(item);
        if !self.read_state() || bool_value(&self.state, "close") {
            return false;
        }
        let next_items = self.effective_items();
        let new_rects = layout_item_rects(&next_items, &self.side, layout_width);
        self.transition = Some(ItemTransition {
            item_id,
            kind: TransitionKind::CompletedDismiss,
            from_item: item.clone(),
            to_item: Value::Null,
            from_rect,
            edge_rect: from_rect,
            to_rect: from_rect,
            old_rects,
            new_rects,
            layout_width,
            started_at: Instant::now(),
        });
        self.update_layout();
        true
    }

    fn activate_item(&mut self, item: &Value) {
        if is_background_item(item) {
            let event_id = string_value(item, "eventId");
            if !event_id.is_empty() {
                let _ = self.append_command(json!({
                    "action": "openBackgroundUsage",
                    "eventId": event_id,
                }));
            }
            return;
        }
        let session_id = string_value(item, "sessionId");
        let session_id = if session_id.is_empty() {
            string_value(item, "id")
        } else {
            session_id
        };
        let target_title = string_value(item, "targetTitle");
        let target_title = if target_title.is_empty() {
            string_value(item, "title")
        } else {
            target_title
        };
        if session_id.is_empty() && target_title.is_empty() {
            return;
        }
        let request = format!("{}-{}", std::process::id(), now_millis());
        if self.append_command(json!({
            "requestId": request,
            "action": "activateSession",
            "sessionId": session_id,
            "targetTitle": target_title,
            "title": string_value(item, "title"),
            "workdir": string_value(item, "workdir"),
            "clientKind": string_value(item, "clientKind"),
            "source": string_value(item, "source"),
            "current": bool_value(item, "current"),
        })) {
            self.pending = Some(Pending {
                id: string_value(item, "id"),
                request,
                start: Instant::now(),
                completed: None,
            });
            self.schedule();
        }
    }

    fn activate_rest_action(&self, action: &Value) {
        let action_name = string_value(action, "action");
        if action_name.is_empty() {
            return;
        }
        let minutes = uint_value(action, "minutes");
        let mut command = json!({
            "action": action_name,
            "phase": string_value(action, "phase"),
        });
        if minutes > 0 {
            command["minutes"] = json!(minutes);
        } else if command["action"] == "restReminderCreditMore" {
            command["action"] = json!("restReminderCredit");
            command["minutes"] = json!(15);
        }
        let _ = self.append_command(command);
    }
}

fn main() -> windows::core::Result<()> {
    let state_path = parse_state_path()?;
    let instance = unsafe { GetModuleHandleW(None)? };
    hotspots::register(instance.into())?;
    let class_name = w!("CodexHudNativeWorkOverlay");
    let class = WNDCLASSW {
        style: CS_HREDRAW | CS_VREDRAW,
        lpfnWndProc: Some(window_proc),
        hInstance: instance.into(),
        lpszClassName: class_name,
        ..Default::default()
    };
    unsafe { RegisterClassW(&class) };
    let app = OverlayApp::new(state_path.clone());
    let _ = APP.set(Mutex::new(app));
    let hwnd = unsafe {
        CreateWindowExW(
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
            class_name,
            w!("Codex 会话气泡"),
            WS_POPUP,
            0,
            0,
            WINDOW_WIDTH,
            1,
            None,
            None,
            Some(instance.into()),
            None,
        )?
    };
    if let Some(app) = APP.get() {
        if let Ok(mut app) = app.lock() {
            app.hwnd = hwnd;
            let _ = app.read_state();
            app.update_layout();
        }
    }
    unsafe {
        let _ = SetTimer(Some(hwnd), TIMER_ID, 5000, None);
    }
    write_heartbeat(&state_path);
    watch_state_directory(&state_path, hwnd);

    let startup_input = GdiplusStartupInput {
        GdiplusVersion: 1,
        ..Default::default()
    };
    let mut gdiplus_token = 0usize;
    let mut startup_output = GdiplusStartupOutput::default();
    let gdiplus_started =
        unsafe { GdiplusStartup(&mut gdiplus_token, &startup_input, &mut startup_output).0 == 0 };

    let _ = unsafe { InvalidateRect(Some(hwnd), None, false) };
    let mut message = MSG::default();
    while unsafe { GetMessageW(&mut message, None, 0, 0) }.as_bool() {
        unsafe {
            let _ = TranslateMessage(&message);
            DispatchMessageW(&message);
        }
    }
    if gdiplus_started {
        unsafe { GdiplusShutdown(gdiplus_token) };
    }
    Ok(())
}

fn parse_state_path() -> windows::core::Result<PathBuf> {
    let mut args = std::env::args_os().skip(1);
    while let Some(arg) = args.next() {
        if arg == "--state-file" {
            if let Some(path) = args.next() {
                return Ok(PathBuf::from(path));
            }
        }
    }
    Err(windows::core::Error::new(
        windows::core::HRESULT(0x80070057u32 as i32),
        "missing --state-file argument",
    ))
}

fn watch_state_directory(state_path: &Path, hwnd: HWND) {
    let Some(parent) = state_path.parent() else {
        return;
    };
    let Ok(directory) = wide_path(parent) else {
        return;
    };
    let change_types =
        FILE_NOTIFY_CHANGE(FILE_NOTIFY_CHANGE_FILE_NAME.0 | FILE_NOTIFY_CHANGE_LAST_WRITE.0);
    let directory = PCWSTR(directory.as_ptr());
    let Ok(handle) = (unsafe { FindFirstChangeNotificationW(directory, false, change_types) })
    else {
        return;
    };
    let handle_value = handle.0 as isize;
    let hwnd_value = hwnd.0 as isize;
    thread::spawn(move || loop {
        let handle = HANDLE(handle_value as *mut std::ffi::c_void);
        let hwnd = HWND(hwnd_value as *mut std::ffi::c_void);
        let wait = unsafe { WaitForSingleObject(handle, u32::MAX) };
        if wait != WAIT_OBJECT_0 {
            break;
        }
        if unsafe { FindNextChangeNotification(handle) }.is_err() {
            break;
        }
        let _ = unsafe { PostMessageW(Some(hwnd), WM_STATE_CHANGED, WPARAM(0), LPARAM(0)) };
    });
}

unsafe extern "system" fn window_proc(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
) -> LRESULT {
    match message {
        WM_CREATE => LRESULT(0),
        WM_STATE_CHANGED => {
            let mut should_close = false;
            let mut state_changed = false;
            if let Some(app) = APP.get() {
                if let Ok(mut app) = app.lock() {
                    let previous_theme = object_value(&app.state, "theme");
                    let previous_side = app.side.clone();
                    should_close = app.read_state() && bool_value(&app.state, "close");
                    if !should_close {
                        let next_items = app.effective_items();
                        state_changed = app.displayed != next_items
                            || previous_theme != object_value(&app.state, "theme")
                            || previous_side != app.side;
                        app.sync_pending(&next_items);
                        if state_changed && app.transition.is_none() {
                            app.update_layout();
                        }
                    }
                }
            }
            if should_close {
                let _ = unsafe { DestroyWindow(hwnd) };
            } else if state_changed {
                let _ = unsafe { InvalidateRect(Some(hwnd), None, false) };
            }
            LRESULT(0)
        }
        WM_TIMER => {
            if wparam.0 == POINTER_TIMER_ID {
                if let Some(app) = APP.get() {
                    if let Ok(mut app) = app.lock() {
                        app.sync_pointer();
                    }
                }
                return LRESULT(0);
            }
            if wparam.0 == ANIMATION_TIMER_ID {
                if let Some(mut state) = APP.get().and_then(|app| app.lock().ok()) {
                    state.tick();
                }
                let _ = unsafe { InvalidateRect(Some(hwnd), None, false) };
                return LRESULT(0);
            }
            let path = APP
                .get()
                .and_then(|app| app.lock().ok().map(|state| state.state_path.clone()));
            if let Some(path) = path {
                write_heartbeat(&path);
                if let Some(owner_pid) = APP
                    .get()
                    .and_then(|app| app.lock().ok().map(|state| state.owner_pid))
                {
                    if owner_pid > 0 && !process_is_alive(owner_pid) {
                        let _ = unsafe { DestroyWindow(hwnd) };
                    }
                }
            }
            LRESULT(0)
        }
        WM_HOTSPOT_CLICKED => {
            let screen_x = wparam.0 as u32 as i32;
            let screen_y = lparam.0 as i32;
            let local = APP.get().and_then(|app| {
                app.lock().ok().map(|state| {
                    (
                        screen_x - state.window_rect.left - scene::PAD,
                        screen_y - state.window_rect.top - scene::PAD,
                    )
                })
            });
            let Some((x, y)) = local else {
                return LRESULT(0);
            };
            let target = APP
                .get()
                .and_then(|app| app.lock().ok().and_then(|state| state.hit_action(x, y)));
            if let Some(target) = target {
                if let Some(app) = APP.get() {
                    if let Ok(mut app) = app.lock() {
                        match target {
                            HitAction::Toggle(id) => {
                                if !app.expanded.remove(&id) {
                                    app.expanded.insert(id);
                                }
                                app.update_layout();
                                let _ = InvalidateRect(Some(hwnd), None, false);
                            }
                            HitAction::Copy(text) => {
                                hotspots::copy_text(hwnd, &text);
                            }
                            HitAction::Activate(item) => {
                                if app.owner_pid > 0 {
                                    let _ = unsafe { AllowSetForegroundWindow(app.owner_pid) };
                                }
                                app.activate_item(&item);
                            }
                            HitAction::Dismiss(item) => {
                                if string_value(&item, "status") == "recent"
                                    && app.start_completed_dismissal(&item)
                                {
                                    app.schedule();
                                } else {
                                    app.dismiss_item(&item);
                                    let _ = unsafe {
                                        PostMessageW(
                                            Some(hwnd),
                                            WM_STATE_CHANGED,
                                            WPARAM(0),
                                            LPARAM(0),
                                        )
                                    };
                                }
                            }
                            HitAction::SystemAction(item) => {
                                let _ = app.append_command(json!({
                                    "action": string_value(&item, "action"),
                                    "actionId": string_value(&item, "id"),
                                }));
                            }
                            HitAction::RestAction(action) => app.activate_rest_action(&action),
                        }
                    }
                }
            }
            LRESULT(0)
        }
        WM_ERASEBKGND => LRESULT(1),
        WM_PAINT => {
            paint_window(hwnd);
            LRESULT(0)
        }
        WM_DESTROY => {
            PostQuitMessage(0);
            LRESULT(0)
        }
        _ => DefWindowProcW(hwnd, message, wparam, lparam),
    }
}

unsafe fn paint_window(hwnd: HWND) {
    let mut paint = PAINTSTRUCT::default();
    let _ = BeginPaint(hwnd, &mut paint);
    if let Some(app) = APP.get().and_then(|app| app.try_lock().ok()) {
        if app.visible {
            let frame = scene::render(&app);
            frame.present(hwnd, if app.hovered { HOVER_ALPHA } else { BASE_ALPHA });
        }
    }
    let _ = EndPaint(hwnd, &paint);
}

unsafe fn draw_active_card_tide_gdiplus(graphics: *mut GpGraphics, accent: &str, tide: &Tide) {
    let heat = tide.heat;
    if heat <= 0.006 {
        return;
    }
    let phase = tide.phase;
    let bubble_phase = tide.bubbles;
    let presence = (heat / 0.035).min(1.0);
    let amplitude = 2.0 + 11.0 * heat.powf(1.4);
    let level = CARD_HEIGHT as f64 - 12.0 - 2.0 * heat;
    let light_alpha = ((0.10 + 0.13 * heat) * presence * 255.0).round() as u8;
    let dark_alpha = ((0.04 + 0.07 * heat) * presence * 255.0).round() as u8;
    let surface_alpha = ((0.45 + 0.35 * heat) * presence * 255.0).round() as u8;
    let mut state = 0;
    GdipSaveGraphics(graphics, &mut state);
    let clip = rounded_path(1.0, 1.0, 428.0, 108.0, 9.0);
    if !clip.is_null() {
        GdipSetClipPath(graphics, clip, CombineModeIntersect);
        GdipDeletePath(clip);
    }
    for layer in [2usize, 1, 0] {
        let mut points = Vec::with_capacity((WINDOW_WIDTH / 4 + 1) as usize);
        for x in (0..WINDOW_WIDTH + 4).step_by(4) {
            let x = x as f64;
            let angle = x * 0.021 + phase + layer as f64 * 0.8;
            let surface_y = level
                + layer as f64 * 2.6
                + amplitude
                    * (angle.sin()
                        + (x * 0.041 - phase * 0.73 + layer as f64).sin() * 0.20
                        + (2.0 * angle + 0.4).sin() * 0.15 * heat);
            points.push(PointF {
                X: x as f32,
                Y: surface_y as f32,
            });
        }
        let mut area_points = points.clone();
        area_points.push(PointF {
            X: WINDOW_WIDTH as f32,
            Y: CARD_HEIGHT as f32,
        });
        area_points.push(PointF {
            X: 0.0,
            Y: CARD_HEIGHT as f32,
        });
        let mut area: *mut GpPath = std::ptr::null_mut();
        if GdipCreatePath(FillModeWinding, &mut area).0 == 0 && !area.is_null() {
            let _ = GdipAddPathLine2(area, area_points.as_ptr(), area_points.len() as i32);
            let _ = GdipClosePathFigure(area);
            let gradient_rect = RectF {
                X: 0.0,
                Y: (level - amplitude) as f32,
                Width: WINDOW_WIDTH as f32,
                Height: (CARD_HEIGHT as f64 - level + amplitude) as f32,
            };
            let mut gradient: *mut GpLineGradient = std::ptr::null_mut();
            if GdipCreateLineBrushFromRect(
                &gradient_rect,
                gdip_color_alpha(accent, light_alpha),
                gdip_color_alpha(accent, dark_alpha),
                LinearGradientModeVertical,
                WrapModeTileFlipXY,
                &mut gradient,
            )
            .0 == 0
                && !gradient.is_null()
            {
                let _ = GdipFillPath(graphics, gradient as *mut GpBrush, area);
                let _ = GdipDeleteBrush(gradient as *mut GpBrush);
            }
            let opacity = if layer == 0 {
                surface_alpha
            } else {
                (0.38 * surface_alpha as f64).round() as u8
            };
            let mut pen: *mut GpPen = std::ptr::null_mut();
            if GdipCreatePen1(
                gdip_color_alpha(accent, opacity),
                if layer == 0 { 1.0 } else { 0.7 },
                UnitPixel,
                &mut pen,
            )
            .0 == 0
                && !pen.is_null()
            {
                let mut surface: *mut GpPath = std::ptr::null_mut();
                if GdipCreatePath(FillModeWinding, &mut surface).0 == 0 && !surface.is_null() {
                    let _ = GdipAddPathLine2(surface, points.as_ptr(), points.len() as i32);
                    let _ = GdipDrawPath(graphics, pen, surface);
                    let _ = GdipDeletePath(surface);
                }
                let _ = GdipDeletePen(pen);
            }
            let _ = GdipDeletePath(area);
        }
    }
    let lanes = [
        0.018f64, 0.982, 0.035, 0.965, 0.07, 0.93, 0.12, 0.88, 0.2, 0.8, 0.34, 0.66,
    ];
    let count = ((4.0 + 8.0 * heat).ceil() as usize).min(lanes.len());
    for (index, lane) in lanes.iter().take(count).enumerate() {
        let progress = (bubble_phase + index as f64 * 0.618034).rem_euclid(1.0);
        let edge_lane = *lane < 0.06 || *lane > 0.94;
        let rise = if edge_lane {
            38.0 + 15.0 * heat
        } else {
            17.0 + 8.0 * heat
        };
        let x = WINDOW_WIDTH as f64 * lane + (phase * 0.6 + index as f64).sin() * 1.4;
        let y = CARD_HEIGHT as f64 - 2.0 - progress * rise;
        let radius = 1.1 + (index % 3) as f64 * 0.4 + 0.6 * heat;
        let alpha = ((0.38 + 0.28 * heat)
            * (progress * std::f64::consts::PI).sin().powf(0.7)
            * presence
            * 255.0)
            .round() as u8;
        let mut pen: *mut GpPen = std::ptr::null_mut();
        if GdipCreatePen1(gdip_color_alpha(accent, alpha), 0.85, UnitPixel, &mut pen).0 == 0
            && !pen.is_null()
        {
            let _ = GdipDrawEllipse(
                graphics,
                pen,
                (x - radius) as f32,
                (y - radius) as f32,
                (radius * 2.0) as f32,
                (radius * 2.0) as f32,
            );
            let _ = GdipDeletePen(pen);
        }
    }
    GdipRestoreGraphics(graphics, state);
}

unsafe fn draw_badge_background(
    graphics: *mut GpGraphics,
    theme: Option<&Map<String, Value>>,
    eased: f32,
) {
    let palette = theme
        .and_then(|t| t.get("badge"))
        .and_then(Value::as_object);
    let stops = completed_fill_stops(theme);
    let fill_stops = (
        theme_color(palette, "fillStart", &stops.0),
        theme_color(palette, "fillMid", &stops.1),
        theme_color(palette, "fillEnd", &stops.2),
    );
    let rect = card::rect(0.0, 31.0 * (1.0 - eased), 168.0, 118.0 + 50.0 * eased);
    draw_gradient_shape(
        graphics,
        rect,
        10.0 + 74.0 * eased,
        fill_stops,
        theme_color(palette, "border", "#918670"),
    );
}

unsafe fn draw_badge_content(
    graphics: *mut GpGraphics,
    item: &Value,
    theme: Option<&Map<String, Value>>,
    liquid: Option<&Liquid>,
) {
    let palette = theme
        .and_then(|t| t.get("badge"))
        .and_then(Value::as_object);
    let title_color = theme_color(palette, "titleText", theme_color(theme, "text", "#DCE7F2"));
    let secondary_color = theme_color(
        palette,
        "workdirText",
        theme_color(theme, "muted", "#8492A6"),
    );
    let elapsed_color = theme_color(palette, "elapsedText", secondary_color);
    let light = parse_rgb(theme_color(palette, "fillMid", "#10161D"))
        .is_some_and(|(r, g, b)| u16::from(r.max(g).max(b)) + u16::from(r.min(g).min(b)) > 255);
    if let Some(liquid) = liquid {
        draw_completed_liquid_gdiplus(graphics, light, liquid);
    }
    {
        let ring_color = gdip_color(theme_color(palette, "ring", "#CBD889"));
        let mut ring: *mut GpPen = std::ptr::null_mut();
        if GdipCreatePen1(ring_color, 2.0, UnitPixel, &mut ring).0 == 0 && !ring.is_null() {
            let _ = GdipDrawEllipse(graphics, ring, 4.0, 4.0, 160.0, 160.0);
            let _ = GdipDeletePen(ring);
        }
        if positive_float(item, "sessionOutputTokensPerSecond") == 0.0 {
            draw_dashed_inner_ring_gdiplus(
                graphics,
                theme_color(palette, "dashedRing", secondary_color),
            );
        }
    }

    let mut family: *mut GpFontFamily = std::ptr::null_mut();
    if GdipCreateFontFamilyFromName(w!("Microsoft YaHei UI"), std::ptr::null_mut(), &mut family).0
        != 0
        || family.is_null()
    {
        return;
    }
    let mut format = std::ptr::null_mut();
    if windows::Win32::Graphics::GdiPlus::GdipStringFormatGetGenericTypographic(&mut format).0 == 0
        && !format.is_null()
    {
        GdipSetStringFormatAlign(format, StringAlignmentCenter);
        GdipSetStringFormatLineAlign(format, StringAlignmentCenter);
        windows::Win32::Graphics::GdiPlus::GdipSetStringFormatFlags(format, 4096 | 16384 | 2048);
        draw_arc_text_gdiplus(
            graphics,
            family,
            format,
            item["title"]
                .as_str()
                .filter(|value| !value.trim().is_empty())
                .unwrap_or("Codex 工作"),
            67.0,
            -149.0,
            -31.0,
            14.67,
            FontStyleBold.0,
            &title_color,
            false,
            false,
        );
        draw_arc_text_gdiplus(
            graphics,
            family,
            format,
            item["presentation"]["leaf"]
                .as_str()
                .or_else(|| item["workdirName"].as_str())
                .unwrap_or_default(),
            78.0,
            145.0,
            35.0,
            12.0,
            0,
            secondary_color,
            true,
            true,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Segoe UI Symbol",
            format,
            "✓",
            RectF {
                X: 50.0,
                Y: 27.0,
                Width: 68.0,
                Height: 29.0,
            },
            26.67,
            FontStyleBold.0,
            theme_color(palette, "checkText", title_color),
        );
        gdip_draw_text_in_rect(
            graphics,
            "Microsoft YaHei UI",
            format,
            "最低",
            RectF {
                X: 19.0,
                Y: 54.0,
                Width: 36.0,
                Height: 12.0,
            },
            8.0,
            0,
            elapsed_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Microsoft YaHei UI",
            format,
            "最高",
            RectF {
                X: 113.0,
                Y: 54.0,
                Width: 36.0,
                Height: 12.0,
            },
            8.0,
            0,
            elapsed_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Consolas",
            format,
            &rate_text(item, "sessionOutputMinTokensPerSecond"),
            RectF {
                X: 19.0,
                Y: 68.0,
                Width: 36.0,
                Height: 16.0,
            },
            12.0,
            FontStyleBold.0,
            &title_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Consolas",
            format,
            &rate_text(item, "sessionOutputTokensPerSecond"),
            RectF {
                X: 55.0,
                Y: 55.0,
                Width: 58.0,
                Height: 27.0,
            },
            21.33,
            FontStyleBold.0,
            &title_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Consolas",
            format,
            &rate_text(item, "sessionOutputMaxTokensPerSecond"),
            RectF {
                X: 113.0,
                Y: 68.0,
                Width: 36.0,
                Height: 16.0,
            },
            12.0,
            FontStyleBold.0,
            &title_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Microsoft YaHei UI",
            format,
            "平均 tok/s",
            RectF {
                X: 54.0,
                Y: 82.0,
                Width: 60.0,
                Height: 12.0,
            },
            8.0,
            0,
            elapsed_color,
        );
        gdip_draw_text_in_rect(
            graphics,
            "Microsoft YaHei UI",
            format,
            &elide(
                item["elapsedText"]
                    .as_str()
                    .filter(|value| !value.trim().is_empty())
                    .unwrap_or("已处理 --"),
                18,
            ),
            RectF {
                X: 22.0,
                Y: 96.0,
                Width: 124.0,
                Height: 12.0,
            },
            9.33,
            0,
            elapsed_color,
        );
        for (index, (label, key, fallback)) in [
            ("Tokens", "tokensText", "0"),
            ("Cost", "costText", "$0"),
            ("Cache", "cacheHitText", "--"),
        ]
        .into_iter()
        .enumerate()
        {
            let left = 20.0 + index as f32 * 44.0;
            gdip_draw_rounded_box(
                graphics,
                left,
                110.0,
                40.0,
                23.0,
                6.0,
                gdip_color_alpha(theme_color(palette, "statBoxFill", "#23312F"), 105),
                gdip_color_alpha(theme_color(palette, "statBoxBorder", "#69715A"), 130),
            );
            let value = first_non_empty(item, &[key]);
            gdip_draw_text_in_rect(
                graphics,
                "Microsoft YaHei UI",
                format,
                if value.is_empty() { fallback } else { &value },
                RectF {
                    X: left + 1.0,
                    Y: 111.0,
                    Width: 38.0,
                    Height: 12.0,
                },
                9.33,
                FontStyleBold.0,
                theme_color(palette, "statValue", title_color),
            );
            gdip_draw_text_in_rect(
                graphics,
                "Microsoft YaHei UI",
                format,
                label,
                RectF {
                    X: left + 1.0,
                    Y: 123.0,
                    Width: 38.0,
                    Height: 10.0,
                },
                6.67,
                0,
                theme_color(palette, "statLabel", secondary_color),
            );
        }
        let provider = item["presentation"]["profile"]
            .as_str()
            .or_else(|| item["modelProvider"].as_str())
            .unwrap_or_default();
        if !provider.is_empty() && provider.to_lowercase() != "unknown" && provider != "n/a" {
            gdip_draw_text_in_rect(
                graphics,
                "Microsoft YaHei UI",
                format,
                &format!("[{}]", elide(&provider, 24)),
                RectF {
                    X: 24.0,
                    Y: 137.0,
                    Width: 120.0,
                    Height: 12.0,
                },
                8.0,
                1,
                secondary_color,
            );
        }
        let _ = GdipDeleteStringFormat(format);
    }
    let _ = GdipDeleteFontFamily(family);
}

unsafe fn draw_completed_liquid_gdiplus(
    graphics: *mut GpGraphics,
    is_light: bool,
    liquid: &Liquid,
) {
    let heat = liquid.heat;
    let elapsed = liquid.elapsed;
    let color = liquid_color(heat);
    let reveal_progress = (elapsed.max(0.0) / 0.9).clamp(0.0, 1.0);
    let reveal = 1.0 - (1.0 - reveal_progress).powi(3);
    let inner_left = 5.0f32;
    let inner_top = 5.0f32;
    let inner_width = 158.0f32;
    let inner_bottom = 163.0f32;
    let level = inner_bottom as f64 - inner_width as f64 * (0.12 + 0.74 * heat * reveal);
    let amplitude = 1.4 + 5.2 * heat;
    let phase = liquid.phase;
    let bubble_phase = liquid.bubbles;
    let dark_color = mix_hex(&color, "#0D1B25", 0.55);
    let surface_color = mix_hex(&color, "#F7F1DD", 0.36);
    let samples = (inner_width / 2.0).ceil() as usize;

    let mut clip_path: *mut GpPath = std::ptr::null_mut();
    if GdipCreatePath(FillModeWinding, &mut clip_path).0 != 0 || clip_path.is_null() {
        return;
    }
    let _ = GdipAddPathEllipse(clip_path, inner_left, inner_top, inner_width, inner_width);
    let mut saved_state = 0u32;
    let _ = GdipSaveGraphics(graphics, &mut saved_state);
    let _ = GdipSetClipPath(graphics, clip_path, CombineModeIntersect);

    for layer in [1usize, 0] {
        let mut surface_points = Vec::with_capacity(samples + 1);
        for index in 0..=samples {
            let x = inner_left as f64 + inner_width as f64 * index as f64 / samples as f64;
            let first_angle = (x - inner_left as f64) * 0.047;
            let second_angle = x * 0.09;
            let y = level
                + layer as f64 * 2.0
                + (first_angle + phase + layer as f64 * 1.4).sin() * amplitude
                + (second_angle - phase * 0.73 + layer as f64).sin() * amplitude * 0.3;
            surface_points.push(PointF {
                X: x as f32,
                Y: y as f32,
            });
        }
        let mut area_points = surface_points.clone();
        area_points.push(PointF {
            X: inner_left + inner_width,
            Y: inner_bottom,
        });
        area_points.push(PointF {
            X: inner_left,
            Y: inner_bottom,
        });
        let mut area_path: *mut GpPath = std::ptr::null_mut();
        if GdipCreatePath(FillModeWinding, &mut area_path).0 == 0 && !area_path.is_null() {
            let _ = GdipAddPathLine2(area_path, area_points.as_ptr(), area_points.len() as i32);
            let _ = GdipClosePathFigure(area_path);
            let start_alpha = if is_light {
                107
            } else if layer == 0 {
                99
            } else {
                51
            };
            let start_color = gdip_color_alpha(&color, start_alpha);
            let end_color = gdip_color_alpha(&dark_color, if is_light { 61 } else { 82 });
            let gradient_rect = RectF {
                X: inner_left,
                Y: (level - 5.0) as f32,
                Width: inner_width,
                Height: (inner_bottom as f64 - level + 5.0) as f32,
            };
            let mut gradient: *mut GpLineGradient = std::ptr::null_mut();
            if GdipCreateLineBrushFromRect(
                &gradient_rect,
                start_color,
                end_color,
                LinearGradientModeVertical,
                WrapModeTileFlipXY,
                &mut gradient,
            )
            .0 == 0
                && !gradient.is_null()
            {
                let _ = GdipFillPath(graphics, gradient as *mut GpBrush, area_path);
                let _ = GdipDeleteBrush(gradient as *mut GpBrush);
            }
            let surface_alpha = if layer == 0 { 212 } else { 64 };
            let mut pen: *mut GpPen = std::ptr::null_mut();
            if GdipCreatePen1(
                gdip_color_alpha(&surface_color, surface_alpha),
                if layer == 0 { 1.0 } else { 0.7 },
                UnitPixel,
                &mut pen,
            )
            .0 == 0
                && !pen.is_null()
            {
                let mut surface_path: *mut GpPath = std::ptr::null_mut();
                if GdipCreatePath(FillModeWinding, &mut surface_path).0 == 0
                    && !surface_path.is_null()
                {
                    let _ = GdipAddPathLine2(
                        surface_path,
                        surface_points.as_ptr(),
                        surface_points.len() as i32,
                    );
                    let _ = GdipDrawPath(graphics, pen, surface_path);
                    let _ = GdipDeletePath(surface_path);
                }
                let _ = GdipDeletePen(pen);
            }
            let _ = GdipDeletePath(area_path);
        }
    }

    let bubble_count = 11 + (heat * 7.0).round() as usize;
    let bubble_color = mix_hex(&color, "#F5F7EE", 0.6);
    for index in 0..bubble_count {
        let progress = (bubble_phase + index as f64 * 0.177).rem_euclid(1.0);
        let x = 84.0 + (index as f64 * 13.7).sin() * 60.0;
        let y = inner_bottom as f64 - progress * (inner_bottom as f64 - level + 14.0);
        if y < level + 2.0 {
            continue;
        }
        let alpha = (progress * std::f64::consts::PI).sin() * 0.55;
        let radius = 0.8 + (index % 3) as f64 * 0.25;
        let jitter = (elapsed * 1.6 + index as f64).sin();
        let mut bubble_pen: *mut GpPen = std::ptr::null_mut();
        if GdipCreatePen1(
            gdip_color_alpha(&bubble_color, (alpha * 255.0).round() as u8),
            0.55,
            UnitPixel,
            &mut bubble_pen,
        )
        .0 == 0
            && !bubble_pen.is_null()
        {
            let _ = GdipDrawEllipse(
                graphics,
                bubble_pen,
                (x + jitter - radius) as f32,
                (y - radius) as f32,
                (radius * 2.0) as f32,
                (radius * 2.0) as f32,
            );
            let _ = GdipDeletePen(bubble_pen);
        }
    }

    let mut shade: *mut GpPathGradient = std::ptr::null_mut();
    if !is_light && GdipCreatePathGradientFromPath(clip_path, &mut shade).0 == 0 && !shade.is_null()
    {
        let _ = GdipSetPathGradientCenterColor(shade, 0x0000_0000);
        let surrounds = [0x4000_0000];
        let mut count = 1;
        let _ = GdipSetPathGradientSurroundColorsWithCount(shade, surrounds.as_ptr(), &mut count);
        let _ = GdipFillPath(graphics, shade as *mut GpBrush, clip_path);
        let _ = GdipDeleteBrush(shade as *mut GpBrush);
    }
    let _ = GdipRestoreGraphics(graphics, saved_state);
    let _ = GdipDeletePath(clip_path);
}

fn liquid_color(heat: f64) -> String {
    let stops = [
        (0.0, "#66B2E2"),
        (0.38, "#64D1BC"),
        (0.67, "#F1CD70"),
        (1.0, "#FF8958"),
    ];
    for pair in stops.windows(2) {
        if heat <= pair[1].0 {
            return mix_hex(
                pair[0].1,
                pair[1].1,
                (heat - pair[0].0) / (pair[1].0 - pair[0].0),
            );
        }
    }
    stops[3].1.to_string()
}

unsafe fn draw_completed_annihilation_ring_gdiplus(graphics: *mut GpGraphics, progress: f64) {
    use windows::Win32::Graphics::GdiPlus::GdipSetPathGradientPresetBlend;

    let progress = progress.clamp(0.0, 1.0);
    let alpha = (255.0 * (1.0 - progress * progress)) as u8;
    if alpha == 0 {
        return;
    }
    let max_radius = COMPLETED_SIZE as f64 / 2.0 + 16.0;
    let radius = (10.0 + (max_radius - 10.0) * progress) as f32;
    let inner = (0.85 * ((progress - 0.1) / 0.9).max(0.0)) as f32;
    let mut path = std::ptr::null_mut();
    if GdipCreatePath(FillModeWinding, &mut path).0 == 0 {
        GdipAddPathEllipse(
            path,
            84.0 - radius,
            84.0 - radius,
            radius * 2.0,
            radius * 2.0,
        );
        let mut gradient = std::ptr::null_mut();
        if GdipCreatePathGradientFromPath(path, &mut gradient).0 == 0 {
            // GDI+ places the first stop on the path boundary.
            let colors = [
                gdip_color_alpha("#87CEFA", 0),
                gdip_color_alpha("#87CEFA", (alpha as f64 * 0.3) as u8),
                gdip_color_alpha("#00BFFF", alpha),
                0,
                0,
            ];
            let stops = [0.0, 0.05, (1.0 - inner) * 0.7, 1.0 - inner, 1.0];
            let count = if inner == 0.0 { 4 } else { 5 };
            if GdipSetPathGradientPresetBlend(gradient, colors.as_ptr(), stops.as_ptr(), count).0
                == 0
            {
                GdipFillPath(graphics, gradient.cast(), path);
            }
            GdipDeleteBrush(gradient.cast());
        }
        GdipDeletePath(path);
    }
    if progress > 0.4 {
        let delayed = (progress - 0.4).clamp(0.0, 1.0);
        let delayed_radius = 10.0 + (max_radius - 10.0) * delayed;
        let delayed_alpha = (100.0 * (1.0 - delayed)).round() as u8;
        let mut delayed_pen: *mut GpPen = std::ptr::null_mut();
        if GdipCreatePen1(
            gdip_color_alpha("#00BFFF", delayed_alpha),
            1.5,
            UnitPixel,
            &mut delayed_pen,
        )
        .0 == 0
            && !delayed_pen.is_null()
        {
            let _ = GdipDrawEllipse(
                graphics,
                delayed_pen,
                (84.0 - delayed_radius) as f32,
                (84.0 - delayed_radius) as f32,
                (delayed_radius * 2.0) as f32,
                (delayed_radius * 2.0) as f32,
            );
            let _ = GdipDeletePen(delayed_pen);
        }
    }
}

unsafe fn draw_dashed_inner_ring_gdiplus(graphics: *mut GpGraphics, color: &str) {
    let mut ring: *mut GpPen = std::ptr::null_mut();
    if GdipCreatePen1(gdip_color_alpha(color, 145), 1.1, UnitPixel, &mut ring).0 != 0
        || ring.is_null()
    {
        return;
    }
    let _ = GdipSetPenDashStyle(ring, DashStyleDash);
    let _ = GdipDrawEllipse(graphics, ring, 17.0, 17.0, 134.0, 134.0);
    let _ = GdipDeletePen(ring);
}

unsafe fn gdip_draw_text_in_rect(
    graphics: *mut GpGraphics,
    family_name: &str,
    format: *mut GpStringFormat,
    text: &str,
    rect: RectF,
    font_size: f32,
    font_style: i32,
    color: &str,
) {
    if text.is_empty() {
        return;
    }
    let family_wide = wide(family_name);
    let mut family: *mut GpFontFamily = std::ptr::null_mut();
    if GdipCreateFontFamilyFromName(
        PCWSTR(family_wide.as_ptr()),
        std::ptr::null_mut(),
        &mut family,
    )
    .0 != 0
        || family.is_null()
    {
        return;
    }
    let mut font: *mut GpFont = std::ptr::null_mut();
    if GdipCreateFont(family, font_size, font_style, UnitPixel, &mut font).0 != 0 || font.is_null()
    {
        let _ = GdipDeleteFontFamily(family);
        return;
    }
    let mut brush = std::ptr::null_mut();
    if GdipCreateSolidFill(gdip_color(color), &mut brush).0 == 0 && !brush.is_null() {
        let encoded: Vec<u16> = text.encode_utf16().collect();
        let _ = GdipDrawString(
            graphics,
            PCWSTR(encoded.as_ptr()),
            encoded.len() as i32,
            font,
            &rect,
            format,
            brush as *mut GpBrush,
        );
        let _ = GdipDeleteBrush(brush as *mut GpBrush);
    }
    let _ = GdipDeleteFont(font);
    let _ = GdipDeleteFontFamily(family);
}

unsafe fn gdip_draw_rounded_box(
    graphics: *mut GpGraphics,
    x: f32,
    y: f32,
    width: f32,
    height: f32,
    radius: f32,
    fill_color: u32,
    border_color: u32,
) {
    let path = rounded_path(x, y, width, height, radius);
    if path.is_null() {
        return;
    }
    paint_box(graphics, path, fill_color, border_color);
    GdipDeletePath(path);
}
unsafe fn rounded_path(x: f32, y: f32, width: f32, height: f32, radius: f32) -> *mut GpPath {
    let mut path = std::ptr::null_mut();
    if GdipCreatePath(FillModeWinding, &mut path).0 != 0 {
        return std::ptr::null_mut();
    }
    let diameter = 2.0 * radius.min(width / 2.0).min(height / 2.0);
    let right = x + width;
    let bottom = y + height;
    let _ = GdipAddPathArc(path, x, y, diameter, diameter, 180.0, 90.0);
    let _ = GdipAddPathArc(path, right - diameter, y, diameter, diameter, 270.0, 90.0);
    let _ = GdipAddPathArc(
        path,
        right - diameter,
        bottom - diameter,
        diameter,
        diameter,
        0.0,
        90.0,
    );
    let _ = GdipAddPathArc(path, x, bottom - diameter, diameter, diameter, 90.0, 90.0);
    let _ = GdipClosePathFigure(path);
    path
}
unsafe fn paint_box(
    graphics: *mut GpGraphics,
    path: *mut GpPath,
    fill_color: u32,
    border_color: u32,
) {
    let mut fill: *mut _ = std::ptr::null_mut();
    if GdipCreateSolidFill(fill_color, &mut fill).0 == 0 && !fill.is_null() {
        let _ = GdipFillPath(graphics, fill as *mut GpBrush, path);
        let _ = GdipDeleteBrush(fill as *mut GpBrush);
    }
    let mut border: *mut GpPen = std::ptr::null_mut();
    if GdipCreatePen1(border_color, 0.8, UnitPixel, &mut border).0 == 0 && !border.is_null() {
        let _ = GdipDrawPath(graphics, border, path);
        let _ = GdipDeletePen(border);
    }
}

unsafe fn draw_gradient_shape(
    g: *mut GpGraphics,
    rect: RectF,
    radius: f32,
    colors: (&str, &str, &str),
    border: &str,
) {
    let path = rounded_path(rect.X, rect.Y, rect.Width, rect.Height, radius);
    if path.is_null() {
        return;
    }
    let mut gradient = std::ptr::null_mut();
    let stops = [
        gdip_color(colors.0),
        gdip_color(colors.1),
        gdip_color(colors.2),
    ];
    if GdipCreateLineBrushFromRect(
        &rect,
        stops[0],
        stops[2],
        LinearGradientModeForwardDiagonal,
        WrapModeTileFlipXY,
        &mut gradient,
    )
    .0 == 0
    {
        GdipSetLinePresetBlend(gradient, stops.as_ptr(), [0.0, 0.5, 1.0].as_ptr(), 3);
        GdipFillPath(g, gradient.cast(), path);
        GdipDeleteBrush(gradient.cast());
    }
    let mut pen = std::ptr::null_mut();
    if GdipCreatePen1(gdip_color(border), 1.4, UnitPixel, &mut pen).0 == 0 {
        GdipDrawPath(g, pen, path);
        GdipDeletePen(pen);
    }
    GdipDeletePath(path);
}

unsafe fn draw_arc_text_gdiplus(
    graphics: *mut GpGraphics,
    family: *mut GpFontFamily,
    format: *mut GpStringFormat,
    text: &str,
    radius: f64,
    start_degrees: f64,
    end_degrees: f64,
    font_size: f32,
    font_style: i32,
    color: &str,
    bottom: bool,
    compact_spacing: bool,
) {
    let compact: String = text.split_whitespace().collect::<Vec<_>>().join(" ");
    if compact.is_empty() {
        return;
    }
    let mut font: *mut GpFont = std::ptr::null_mut();
    if GdipCreateFont(family, font_size, font_style, UnitPixel, &mut font).0 != 0 || font.is_null()
    {
        return;
    }
    let arc_span = (end_degrees - start_degrees).abs();
    let max_width = arc_span.to_radians() * radius * 0.86;
    let arc_text = gdip_arc_limited_text(graphics, format, font, &compact, max_width);
    let widths: Vec<f64> = arc_text
        .chars()
        .map(|character| gdip_measure_text_width(graphics, format, font, &character.to_string()))
        .collect();
    let total_width: f64 = widths.iter().sum();
    let effective_span = if compact_spacing {
        arc_span.min((total_width / radius).to_degrees())
    } else {
        arc_span
    };
    let degrees_per_pixel = effective_span / total_width.max(1.0);
    let direction = if end_degrees >= start_degrees {
        1.0
    } else {
        -1.0
    };
    let mut current = start_degrees + direction * (arc_span - effective_span) / 2.0;
    let brush_color = gdip_color(color);
    let mut brush = std::ptr::null_mut();
    if GdipCreateSolidFill(brush_color, &mut brush).0 != 0 || brush.is_null() {
        let _ = GdipDeleteFont(font);
        return;
    }
    for (character, width) in arc_text.chars().zip(widths) {
        let angle = current + direction * width * degrees_per_pixel / 2.0;
        let radians = angle.to_radians();
        let center_x = 84.0 + radians.cos() * radius;
        let center_y = 84.0 + radians.sin() * radius;
        let rotation = if bottom { angle - 90.0 } else { angle + 90.0 };
        let mut state = 0u32;
        let _ = GdipSaveGraphics(graphics, &mut state);
        let _ = GdipTranslateWorldTransform(
            graphics,
            center_x as f32,
            center_y as f32,
            MatrixOrderPrepend,
        );
        let _ = GdipRotateWorldTransform(graphics, rotation as f32, MatrixOrderPrepend);
        let encoded: Vec<u16> = character.to_string().encode_utf16().collect();
        let line_height = font_size as f64 * 1.3;
        let rect = RectF {
            X: (-width / 2.0 - 1.0) as f32,
            Y: -font_size * 1.02,
            Width: (width + 2.0) as f32,
            Height: line_height as f32,
        };
        let _ = GdipDrawString(
            graphics,
            PCWSTR(encoded.as_ptr()),
            encoded.len() as i32,
            font,
            &rect,
            format,
            brush as *mut GpBrush,
        );
        let _ = GdipRestoreGraphics(graphics, state);
        current += direction * width * degrees_per_pixel;
    }
    let _ = GdipDeleteBrush(brush as *mut GpBrush);
    let _ = GdipDeleteFont(font);
}

unsafe fn gdip_arc_limited_text(
    graphics: *mut GpGraphics,
    format: *mut GpStringFormat,
    font: *mut GpFont,
    text: &str,
    max_width: f64,
) -> String {
    if gdip_measure_text_width(graphics, format, font, text) <= max_width {
        return text.to_string();
    }
    let suffix = "...";
    let suffix_width = gdip_measure_text_width(graphics, format, font, suffix);
    let mut result = String::new();
    for character in text.chars() {
        if gdip_measure_text_width(graphics, format, font, &format!("{result}{character}"))
            + suffix_width
            > max_width
        {
            break;
        }
        result.push(character);
    }
    if result.is_empty() {
        suffix.to_string()
    } else {
        format!("{}{}", result.trim_end(), suffix)
    }
}

unsafe fn gdip_measure_text_width(
    graphics: *mut GpGraphics,
    format: *mut GpStringFormat,
    font: *mut GpFont,
    text: &str,
) -> f64 {
    let encoded: Vec<u16> = text.encode_utf16().collect();
    let layout = RectF {
        X: 0.0,
        Y: 0.0,
        Width: 2048.0,
        Height: 64.0,
    };
    let mut bounds = RectF::default();
    let mut fitted = 0;
    let mut lines = 0;
    if GdipMeasureString(
        graphics,
        PCWSTR(encoded.as_ptr()),
        encoded.len() as i32,
        font,
        &layout,
        format,
        &mut bounds,
        &mut fitted,
        &mut lines,
    )
    .0 != 0
    {
        0.0
    } else {
        bounds.Width as f64
    }
}

fn gdip_color(value: &str) -> u32 {
    let value = color_ref(value).0;
    let red = (value & 0x000000ff) << 16;
    let green = value & 0x0000ff00;
    let blue = (value & 0x00ff0000) >> 16;
    0xff000000 | red | green | blue
}

fn gdip_color_alpha(value: &str, alpha: u8) -> u32 {
    (gdip_color(value) & 0x00ff_ffff) | ((alpha as u32) << 24)
}

unsafe fn draw_shimmer_text_gdiplus(
    graphics: *mut GpGraphics,
    text: &str,
    rect: RectF,
    elapsed: f64,
    format: *mut GpStringFormat,
) {
    if text.is_empty() {
        return;
    }
    let mut family: *mut GpFontFamily = std::ptr::null_mut();
    if GdipCreateFontFamilyFromName(w!("Microsoft YaHei UI"), std::ptr::null_mut(), &mut family).0
        != 0
        || family.is_null()
    {
        return;
    }
    let mut font: *mut GpFont = std::ptr::null_mut();
    if GdipCreateFont(family, 10.67, FontStyleBold.0, UnitPixel, &mut font).0 != 0 || font.is_null()
    {
        let _ = GdipDeleteFontFamily(family);

        return;
    }
    let center = rect.X + ((elapsed * 3.5 / 0.03) as f32 % (rect.Width + 116.0)) - 58.0;
    let gradient_rect = card::rect(center - 58.0, rect.Y, 116.0, rect.Height);
    let colors = [
        0x00ff_ffff,
        0x5aff_ffff,
        0xf5ff_ffff,
        0x5aff_ffff,
        0x00ff_ffff,
    ];
    let positions = [0.0f32, 0.36, 0.5, 0.64, 1.0];
    let mut gradient: *mut GpLineGradient = std::ptr::null_mut();
    if GdipCreateLineBrushFromRect(
        &gradient_rect,
        colors[0],
        colors[4],
        LinearGradientModeHorizontal,
        WrapModeTileFlipXY,
        &mut gradient,
    )
    .0 == 0
        && !gradient.is_null()
    {
        let _ = GdipSetLinePresetBlend(gradient, colors.as_ptr(), positions.as_ptr(), 5);
        let mut saved = 0;
        GdipSaveGraphics(graphics, &mut saved);
        windows::Win32::Graphics::GdiPlus::GdipSetClipRect(
            graphics,
            gradient_rect.X,
            rect.Y,
            116.0,
            rect.Height,
            CombineModeIntersect,
        );
        let text_wide: Vec<u16> = text.encode_utf16().collect();
        let _ = GdipDrawString(
            graphics,
            PCWSTR(text_wide.as_ptr()),
            text_wide.len() as i32,
            font,
            &rect,
            format,
            gradient as *mut GpBrush,
        );
        GdipRestoreGraphics(graphics, saved);
        GdipDeleteBrush(gradient.cast());
    }
    GdipDeleteFont(font);
    GdipDeleteFontFamily(family);
}

fn rate_text(item: &Value, key: &str) -> String {
    let speed = positive_float(item, key);
    if speed >= 100.0 {
        format!("{}", speed.round() as u64)
    } else if speed >= 10.0 {
        format!("{speed:.1}")
    } else if speed > 0.0 {
        format!("{speed:.2}")
    } else {
        "—".to_string()
    }
}

fn theme_color<'a>(theme: Option<&'a Map<String, Value>>, key: &str, fallback: &'a str) -> &'a str {
    theme
        .and_then(|theme| theme.get(key))
        .and_then(Value::as_str)
        .unwrap_or(fallback)
}

fn status_color_key(status: &str) -> &'static str {
    match status {
        "error" | "failed" => "error",
        "warning" | "waiting_user" => "warning",
        "recent" | "completed" | "success" => "success",
        "tool" => "info",
        _ => "accent",
    }
}

fn mix_hex(start: &str, end: &str, amount: f64) -> String {
    let start = parse_rgb(start).unwrap_or((20, 27, 36));
    let end = parse_rgb(end).unwrap_or((156, 203, 255));
    let amount = amount.clamp(0.0, 1.0);
    let mix = |a: u8, b: u8| (a as f64 + (b as f64 - a as f64) * amount).round() as u8;
    format!(
        "#{:02X}{:02X}{:02X}",
        mix(start.0, end.0),
        mix(start.1, end.1),
        mix(start.2, end.2)
    )
}

fn completed_fill_stops(theme: Option<&Map<String, Value>>) -> (String, String, String) {
    let surface = theme_color(theme, "surface", "#10161D");
    let panel = theme_color(theme, "panelSurface", "#141B24");
    let request_panel = theme_color(theme, "requestPanelSurface", "#10161D");
    let accent = theme_color(theme, "accent", "#F3D27A");
    let success = theme_color(theme, "success", "#8FE3A1");
    let fill_start = mix_hex(panel, accent, 0.10);
    let fill_mid = mix_hex(request_panel, &mix_hex(success, accent, 0.10), 0.16);
    let fill_end = mix_hex(surface, &mix_hex(accent, success, 0.20), 0.12);
    (fill_start, fill_mid, fill_end)
}

fn parse_rgb(value: &str) -> Option<(u8, u8, u8)> {
    let value = value.trim_start_matches('#');
    if value.len() != 6 {
        return None;
    }
    let rgb = u32::from_str_radix(value, 16).ok()?;
    Some(((rgb >> 16) as u8, (rgb >> 8) as u8, rgb as u8))
}

fn color_ref(value: &str) -> COLORREF {
    let value = value.trim_start_matches('#');
    if value.len() != 6 {
        return COLORREF(0x00242836);
    }
    let Ok(rgb) = u32::from_str_radix(value, 16) else {
        return COLORREF(0x00242836);
    };
    COLORREF(((rgb & 0xff) << 16) | (rgb & 0xff00) | ((rgb >> 16) & 0xff))
}

fn system_action_item(action: &Value) -> Value {
    json!({
        "id": string_value(action, "id"),
        "title": string_value(action, "title"),
        "status": "warning",
        "statusLabel": string_value(action, "label"),
        "statusText": string_value(action, "label"),
        "lastText": string_value(action, "message"),
        "systemAction": true,
        "action": string_value(action, "action"),
    })
}

fn system_notice_item(notice: &Value) -> Value {
    let label = if bool_value(notice, "dismissible") {
        "等待恢复"
    } else {
        "请稍候"
    };
    json!({
        "id": string_value(notice, "id"),
        "title": string_value(notice, "title"),
        "status": string_value(notice, "status"),
        "statusLabel": label,
        "statusText": label,
        "lastText": string_value(notice, "message"),
        "systemNotice": true,
        "dismissible": bool_value(notice, "dismissible"),
        "taskStartedAt": string_value(notice, "instanceId"),
    })
}

fn rest_reminder_item(reminder: &Value) -> Value {
    let phase = string_value(reminder, "phase");
    let (title, status, hint, action) = match phase.as_str() {
        "postponed" => (
            "☕ 休息已延迟",
            "延迟不计入休息",
            "如果已经休息过，可以点击分钟数标记",
            "restReminderStart",
        ),
        "resting" => (
            "☕ 休息中",
            "专注休息时间",
            "点击卡片可结束休息",
            "restReminderFinish",
        ),
        "completed" => (
            "☕ 休息完成",
            "今天做得很好",
            "点击卡片关闭提醒",
            "restReminderAck",
        ),
        _ => (
            "☕ 该休息一下了",
            "等待你的选择 · 不会自动跳过",
            "提前休息可选择分钟数登记",
            "restReminderAck",
        ),
    };
    let mut actions = array_value(reminder, "restActions").to_vec();
    if actions.is_empty() {
        if bool_value(reminder, "canPostpone") {
            actions.push(json!({
                "action": "restReminderPostpone",
                "label": format!("延迟 {} 分钟", uint_value(reminder, "postponeMinutes")),
            }));
        }
        for minutes in [3, 5, 10] {
            actions.push(json!({
                "action": "restReminderCredit",
                "minutes": minutes,
                "label": format!("{minutes}分钟"),
            }));
        }
        actions.push(json!({ "action": action, "phase": phase, "label": "开始休息" }));
    }
    json!({
        "id": "rest-reminder",
        "kind": "rest_reminder",
        "phase": phase,
        "title": title,
        "statusText": status,
        "lastText": string_value(reminder, "message"),
        "restHint": hint,
        "restActions": actions,
    })
}

fn is_background_item(item: &Value) -> bool {
    string_value(item, "kind") == "background_usage" || bool_value(item, "backgroundUsage")
}

fn dismissal_key(item: &Value) -> String {
    if let Some(key) = item["presentation"]["dismissKey"].as_str() {
        return key.to_owned();
    }
    let status = string_value(item, "status");
    let error_text = if status == "error" {
        let text = string_value(item, "statusText");
        if text.is_empty() {
            string_value(item, "detail")
        } else {
            text
        }
    } else {
        String::new()
    };
    let task_started = item
        .get("taskStartedAt")
        .filter(|value| !value.is_null() && !value.as_str().is_some_and(str::is_empty))
        .or_else(|| item.get("startedAt"))
        .cloned()
        .unwrap_or_else(|| json!(""));
    let mut key = format!(
        "{{\"errorText\": {}, \"id\": {}, \"status\": {}, \"taskStartedAt\": {}",
        serde_json::to_string(&error_text).unwrap_or_else(|_| "\"\"".to_string()),
        serde_json::to_string(&string_value(item, "id")).unwrap_or_else(|_| "\"\"".to_string()),
        serde_json::to_string(if status == "error" { "error" } else { "work" })
            .unwrap_or_else(|_| "\"work\"".to_string()),
        serde_json::to_string(&task_started).unwrap_or_else(|_| "\"\"".to_string()),
    );
    let steer = string_value(item, "userSteerAt");
    if !steer.is_empty() {
        key.push_str(&format!(
            ", \"userSteerAt\": {}",
            serde_json::to_string(&steer).unwrap_or_else(|_| "\"\"".to_string())
        ));
    }
    key.push('}');
    key
}

fn read_dismissals(path: &Path) -> Map<String, Value> {
    fs::read(path)
        .ok()
        .and_then(|raw| serde_json::from_slice::<Value>(&raw).ok())
        .and_then(|value| value.get("items").and_then(Value::as_object).cloned())
        .unwrap_or_default()
}

fn persist_dismissals(path: &Path, items: &Map<String, Value>) {
    let payload = json!({ "schemaVersion": 1, "items": items });
    let temp = path.with_extension(format!("{}.tmp", std::process::id()));
    if let Ok(raw) = serde_json::to_vec(&payload) {
        if fs::write(&temp, raw).is_ok() {
            let _ = fs::rename(temp, path);
        }
    }
}

fn write_heartbeat(state_path: &Path) {
    let heartbeat_path = state_path.with_file_name(format!(
        "{}-heartbeat",
        state_path
            .file_stem()
            .and_then(|stem| stem.to_str())
            .unwrap_or("work-overlay")
    ));
    let _ = fs::write(heartbeat_path, format!("{:.6}", now_secs()));
}

fn process_is_alive(pid: u32) -> bool {
    let process = unsafe { OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid) };
    let Ok(process) = process else {
        return true;
    };
    let mut exit_code = 0;
    let alive = unsafe { GetExitCodeProcess(process, &mut exit_code) }.is_ok()
        && exit_code == ERROR_STILL_ACTIVE;
    let _ = unsafe { CloseHandle(process) };
    alive
}

fn wide(value: &str) -> Vec<u16> {
    OsStr::new(value).encode_wide().chain(Some(0)).collect()
}

fn wide_path(value: &Path) -> windows::core::Result<Vec<u16>> {
    Ok(value.as_os_str().encode_wide().chain(Some(0)).collect())
}

fn string_value(value: &Value, key: &str) -> String {
    value
        .get(key)
        .and_then(Value::as_str)
        .unwrap_or_default()
        .trim()
        .to_string()
}

fn first_non_empty(value: &Value, keys: &[&str]) -> String {
    keys.iter()
        .map(|key| string_value(value, key))
        .find(|text| !text.is_empty())
        .unwrap_or_default()
}

fn bool_value(value: &Value, key: &str) -> bool {
    value.get(key).and_then(Value::as_bool).unwrap_or(false)
}

fn uint_value(value: &Value, key: &str) -> u64 {
    value.get(key).and_then(Value::as_u64).unwrap_or(0)
}

fn positive_float(value: &Value, key: &str) -> f64 {
    value
        .get(key)
        .and_then(Value::as_f64)
        .filter(|number| number.is_finite() && *number > 0.0)
        .unwrap_or(0.0)
}

fn array_value<'a>(value: &'a Value, key: &str) -> &'a [Value] {
    value
        .get(key)
        .and_then(Value::as_array)
        .map(Vec::as_slice)
        .unwrap_or(&[])
}

fn object_value(value: &Value, key: &str) -> Option<Value> {
    value.get(key).filter(|value| value.is_object()).cloned()
}

fn elide(value: &str, max_chars: usize) -> String {
    if value.chars().count() <= max_chars {
        return value.to_string();
    }
    let prefix: String = value.chars().take(max_chars.saturating_sub(1)).collect();
    format!("{prefix}…")
}

fn now_secs() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs_f64())
        .unwrap_or_default()
}

fn now_millis() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or_default()
}

fn now_iso() -> String {
    format!("{:.6}", now_secs())
}

fn local_rect(left: i32, top: i32, width: i32, height: i32) -> RECT {
    RECT {
        left,
        top,
        right: left + width,
        bottom: top + height,
    }
}

fn point_in_rect(rect: &RECT, x: i32, y: i32) -> bool {
    x >= rect.left && x < rect.right && y >= rect.top && y < rect.bottom
}

fn signed_loword(value: isize) -> i32 {
    (value as u16 as i16) as i32
}

fn signed_hiword(value: isize) -> i32 {
    ((value >> 16) as u16 as i16) as i32
}

#[cfg(test)]
mod tests {
    use super::{
        local_rect, pointer_over_hover_region, work_card_hotspots, HitAction, COMPLETED_SIZE,
    };
    use serde_json::json;
    use windows::Win32::Foundation::POINT;

    #[test]
    fn phase_boundaries_and_low_speed_sweep() {
        let item = json!({"sessionOutputTokensPerSecond":80,"sessionOutputMinTokensPerSecond":10,"sessionOutputMaxTokensPerSecond":400});
        assert_eq!(
            super::effects::liquid_heat(&item, 0.0),
            super::effects::liquid_heat(&item, 0.9)
        );
        assert_eq!(super::effects::liquid_heat(&item, 2.4), 1.0);
        assert!(super::effects::liquid_heat(&item, 3.7) < 1.0);
        assert_eq!(
            super::rate_text(&item, "sessionOutputMaxTokensPerSecond"),
            "400"
        );
        assert_eq!(super::rate_text(&json!({"rate":3.45}), "rate"), "3.45");
    }

    #[test]
    fn native_frame_renders_without_a_desktop() {
        use std::time::{Duration, Instant};

        let mut token = 0;
        let input = super::GdiplusStartupInput {
            GdiplusVersion: 1,
            ..Default::default()
        };
        assert_eq!(
            unsafe { super::GdiplusStartup(&mut token, &input, std::ptr::null_mut()) }.0,
            0
        );
        let mut app = super::OverlayApp::new("preview.json".into());
        let sample = std::env::var_os("HUD_BUBBLE_FIXTURE");
        app.state = if let Some(path) = &sample {
            serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
        } else {
            json!({"items":[{"id":"card","title":"运行","status":"tool","statusText":"处理中","lastText":"输出","roundIndex":24},{"id":"badge","status":"recent","title":"完成","sessionOutputTokensPerSecond":42.3,"sessionOutputMinTokensPerSecond":5.2,"sessionOutputMaxTokensPerSecond":89.4}]})
        };
        app.displayed = super::array_value(&app.state, "items").to_vec();
        app.item_rects = super::layout_item_rects(&app.displayed, "right", 430);
        app.window_rect = local_rect(0, 0, 462, 330);
        let start = Instant::now();
        let badge = app
            .displayed
            .iter()
            .find(|item| item["status"] == "recent")
            .unwrap();
        let id = super::string_value(badge, "id");
        let mut liquid = super::Liquid::new(badge, false, start);
        let settled = start + Duration::from_secs(5);
        liquid.advance(badge, settled);
        app.completed_liquid.insert(id.clone(), liquid);
        let frame = unsafe { super::scene::render_at(&app, settled) };
        assert_eq!(frame.pixels[0], 0);
        let slot = app.item_rects[&id];
        let center_x = (slot.left + super::scene::PAD + COMPLETED_SIZE / 2) as usize;
        let bottom = (slot.top + super::scene::PAD + COMPLETED_SIZE) as usize;
        assert_ne!(frame.pixels[(bottom - 3) * 462 + center_x] >> 24, 0);
        assert_eq!(frame.pixels[(bottom + 4) * 462 + center_x], 0);
        assert!(
            frame
                .pixels
                .iter()
                .filter(|pixel| **pixel >> 24 > 200)
                .count()
                > 40000
        );
        let peak = start + Duration::from_millis(2_920);
        let mut liquid = super::Liquid::new(badge, false, start);
        liquid.advance(badge, peak);
        app.completed_liquid.insert(id, liquid);
        let crest = unsafe { super::scene::render_at(&app, peak) };
        assert_ne!(frame.pixels, crest.pixels);
        if let Some(path) = sample {
            let bytes: Vec<u8> = frame.pixels.iter().flat_map(|p| p.to_le_bytes()).collect();
            let path = std::path::PathBuf::from(path);
            std::fs::write(path.with_extension("bgra"), bytes).unwrap();
            let bytes: Vec<u8> = crest.pixels.iter().flat_map(|p| p.to_le_bytes()).collect();
            std::fs::write(path.with_extension("peak.bgra"), bytes).unwrap();
        }
        unsafe { super::GdiplusShutdown(token) };
    }

    #[test]
    fn transition_handoff_leaves_room_for_the_badge_and_restored_card() {
        let running = json!({"id":"session","status":"running"});
        let completed = json!({"id":"session","status":"recent"});
        let other = json!({"id":"other","status":"recent"});
        for side in ["left", "right"] {
            let before = [running.clone(), other.clone()];
            let after = [other.clone(), completed.clone()];
            let finish = super::detect_item_transition(&before, &after, side).unwrap();
            assert_eq!(finish.rect_at(0), finish.from_rect);
            assert_eq!(finish.rect_at(220), finish.edge_rect);
            assert_eq!(finish.rect_at(359), finish.edge_rect);
            assert_eq!(finish.rect_at(880), finish.to_rect);

            let restore = super::detect_item_transition(&after, &before, side).unwrap();
            assert_eq!(restore.rect_at(199), restore.from_rect);
            assert_eq!(restore.rect_at(300), restore.edge_rect);
            assert_eq!(restore.rect_at(450), restore.edge_rect);
            assert_eq!(restore.rect_at(850), restore.to_rect);
        }
    }

    #[test]
    fn active_card_body_does_not_capture_clicks() {
        let item = json!({"id":"session-1","status":"tool","clientKind":"cli"});
        let card = local_rect(0, 100, 430, 110);
        let hotspots = work_card_hotspots(&item, card);

        assert_eq!(hotspots.len(), 1);
        assert!(matches!(hotspots[0].action, HitAction::Dismiss(_)));
        assert!(!hotspots
            .iter()
            .any(|hotspot| super::point_in_rect(&hotspot.rect, 200, 150)));
    }

    #[test]
    fn workdir_link_and_close_button_have_separate_hotspots() {
        let item = json!({
            "id":"session-1",
            "sessionId":"session-1",
            "clientKind":"cli",
            "workdir":"E:\\work",
            "status":"tool"
        });
        let hotspots = work_card_hotspots(&item, local_rect(0, 100, 430, 110));

        assert_eq!(hotspots.len(), 2);
        assert!(matches!(hotspots[0].action, HitAction::Dismiss(_)));
        assert!(matches!(hotspots[1].action, HitAction::Activate(_)));
    }

    #[test]
    fn completed_hover_region_uses_the_circle_outline() {
        let window = local_rect(100, 50, 430, 180);
        let regions = [(local_rect(240, 0, COMPLETED_SIZE, 180), true)];

        assert!(pointer_over_hover_region(
            window,
            &regions,
            POINT { x: 424, y: 134 }
        ));
        assert!(!pointer_over_hover_region(
            window,
            &regions,
            POINT { x: 346, y: 56 }
        ));
    }
}
