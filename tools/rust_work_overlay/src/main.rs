use serde_json::{json, Map, Value};
use std::ffi::OsStr;
use std::fs;
use std::os::windows::ffi::OsStrExt;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};
use std::thread;
use std::time::{SystemTime, UNIX_EPOCH};
use windows::core::{w, PCWSTR};
use windows::Win32::Foundation::{
    CloseHandle, COLORREF, HANDLE, HWND, LPARAM, LRESULT, RECT, WAIT_OBJECT_0, WPARAM,
};
use windows::Win32::Graphics::Gdi::{
    BeginPaint, CreateSolidBrush, DeleteObject, Ellipse, EndPaint, FillRect, InvalidateRect,
    RoundRect, SelectObject, SetBkMode, SetTextColor, TextOutW, HDC, PAINTSTRUCT, TRANSPARENT,
};
use windows::Win32::Storage::FileSystem::{
    FindFirstChangeNotificationW, FindNextChangeNotification, FILE_NOTIFY_CHANGE,
    FILE_NOTIFY_CHANGE_FILE_NAME, FILE_NOTIFY_CHANGE_LAST_WRITE,
};
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::System::Threading::{
    GetExitCodeProcess, OpenProcess, WaitForSingleObject, PROCESS_QUERY_LIMITED_INFORMATION,
};
use windows::Win32::UI::Controls::WM_MOUSELEAVE;
use windows::Win32::UI::Input::KeyboardAndMouse::{
    TrackMouseEvent, TRACKMOUSEEVENT, TRACKMOUSEEVENT_FLAGS,
};
use windows::Win32::UI::Shell::ShellExecuteW;
use windows::Win32::UI::WindowsAndMessaging::{
    AllowSetForegroundWindow, CreateWindowExW, DefWindowProcW, DestroyWindow, DispatchMessageW,
    GetMessageW, GetSystemMetrics, PostMessageW, PostQuitMessage, RegisterClassW,
    SetLayeredWindowAttributes, SetTimer, SetWindowPos, ShowWindow, TranslateMessage, CS_HREDRAW,
    CS_VREDRAW, HWND_TOPMOST, LWA_ALPHA, MSG, SM_CXSCREEN, SM_CYSCREEN, SWP_NOACTIVATE,
    SW_SHOWNOACTIVATE, WM_APP, WM_CREATE, WM_DESTROY, WM_LBUTTONUP, WM_MOUSEMOVE, WM_NCHITTEST,
    WM_PAINT, WM_TIMER, WNDCLASSW, WS_EX_LAYERED, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW,
    WS_EX_TOPMOST, WS_POPUP,
};

const WINDOW_WIDTH: i32 = 430;
const CARD_HEIGHT: i32 = 154;
const COMPLETED_SIZE: i32 = 168;
const CARD_GAP: i32 = 7;
const TOP_OFFSET: i32 = 56;
const SIDE_MARGIN: i32 = 16;
const BASE_ALPHA: u8 = 224;
const HOVER_ALPHA: u8 = 58;
const TRANSPARENT_COLOR: COLORREF = COLORREF(0x0001_02_03);
const TIMER_ID: usize = 1;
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
    Dismiss(Value),
    Workdir(String),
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
    hits: Vec<HitRegion>,
    window_rect: RECT,
    hovered: bool,
    ready_system_action: String,
    item_limit: usize,
    side: String,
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
            hits: Vec::new(),
            window_rect: RECT::default(),
            hovered: false,
            ready_system_action: String::new(),
            item_limit: 6,
            side: "right".to_string(),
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
        self.state = next;
        if bool_value(&self.state, "close") {
            return true;
        }
        self.owner_pid = uint_value(&self.state, "ownerPid") as u32;
        self.item_limit = uint_value(&self.state, "itemLimit").min(64) as usize;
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
                let mut item = system_notice_item(&notice);
                items.insert(0, std::mem::take(&mut item));
            }
        }
        if let Some(reminder) = object_value(&self.state, "restReminder") {
            if bool_value(&reminder, "bubbleVisible") {
                items.insert(0, rest_reminder_item(&reminder));
            }
        }
        items
    }

    fn update_layout(&mut self) {
        let items = self.effective_items();
        let screen_width = unsafe { GetSystemMetrics(SM_CXSCREEN) }.max(WINDOW_WIDTH);
        let screen_height = unsafe { GetSystemMetrics(SM_CYSCREEN) }.max(600);
        let mut rects = Vec::with_capacity(items.len());
        let mut y = TOP_OFFSET;
        let item_height_limit =
            ((screen_height - TOP_OFFSET - 24) / (CARD_HEIGHT + CARD_GAP)).max(1) as usize;
        for item in items.into_iter().take(item_height_limit) {
            let is_completed = string_value(&item, "status") == "recent";
            let is_rest = string_value(&item, "kind") == "rest_reminder";
            let height = if is_completed {
                COMPLETED_SIZE
            } else if is_rest {
                194
            } else {
                CARD_HEIGHT
            };
            let width = if is_completed {
                COMPLETED_SIZE
            } else {
                WINDOW_WIDTH
            };
            let card_x = if is_completed {
                (WINDOW_WIDTH - COMPLETED_SIZE) / 2
            } else {
                0
            };
            let card_rect = local_rect(card_x, y - TOP_OFFSET, width, height);
            if is_completed {
                rects.push(HitRegion {
                    rect: card_rect,
                    action: HitAction::Dismiss(item.clone()),
                });
            } else if is_rest {
                rects.push(HitRegion {
                    rect: card_rect,
                    action: HitAction::RestAction(json!({
                        "action": "restReminderAck",
                        "phase": string_value(&item, "phase"),
                    })),
                });
                let actions = array_value(&item, "restActions");
                let mut action_x = 12;
                let button_y = y - TOP_OFFSET + 151;
                for action in actions.iter().take(5) {
                    let label = string_value(action, "label");
                    let button_width = (label.chars().count() as i32 * 8 + 20).clamp(58, 125);
                    rects.push(HitRegion {
                        rect: local_rect(action_x, button_y, button_width, 30),
                        action: HitAction::RestAction(action.clone()),
                    });
                    action_x += button_width + 6;
                }
            } else {
                rects.push(HitRegion {
                    rect: card_rect,
                    action: if bool_value(&item, "systemAction") {
                        HitAction::SystemAction(item.clone())
                    } else if bool_value(&item, "systemNotice") && bool_value(&item, "dismissible")
                    {
                        HitAction::Dismiss(item.clone())
                    } else {
                        HitAction::Activate(item.clone())
                    },
                });
                let close_x = width - 30;
                rects.push(HitRegion {
                    rect: local_rect(close_x, y - TOP_OFFSET + 7, 22, 22),
                    action: HitAction::Dismiss(item.clone()),
                });
                let workdir = string_value(&item, "workdir");
                if !workdir.is_empty() {
                    rects.push(HitRegion {
                        rect: local_rect(12, y - TOP_OFFSET + 124, 208, 24),
                        action: HitAction::Workdir(workdir),
                    });
                }
            }
            y += height + CARD_GAP;
        }
        self.hits = rects;
        let content_height = (y - TOP_OFFSET - CARD_GAP).max(1);
        let window_height = content_height.min(screen_height - TOP_OFFSET - 12).max(1);
        let window_width = WINDOW_WIDTH.max(COMPLETED_SIZE);
        let window_x = if self.side == "left" {
            SIDE_MARGIN
        } else {
            screen_width - window_width - SIDE_MARGIN
        };
        self.window_rect = RECT {
            left: window_x,
            top: TOP_OFFSET,
            right: window_x + window_width,
            bottom: TOP_OFFSET + window_height,
        };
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
        if self.effective_items().is_empty() {
            let _ =
                unsafe { ShowWindow(self.hwnd, windows::Win32::UI::WindowsAndMessaging::SW_HIDE) };
        } else {
            let _ = unsafe { ShowWindow(self.hwnd, SW_SHOWNOACTIVATE) };
        }
    }

    fn hit_action(&self, x: i32, y: i32) -> Option<HitAction> {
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
        command.insert(
            "requestId".to_string(),
            json!(format!("{}-{now_ms}", std::process::id())),
        );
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

    fn activate_item(&self, item: &Value) {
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
        let _ = self.append_command(json!({
            "action": "activateSession",
            "sessionId": session_id,
            "targetTitle": target_title,
            "title": string_value(item, "title"),
            "workdir": string_value(item, "workdir"),
            "clientKind": string_value(item, "clientKind"),
            "source": string_value(item, "source"),
            "current": bool_value(item, "current"),
        }));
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
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE,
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
            if let Some(action) = object_value(&app.state, "systemAction") {
                let action_id = string_value(&action, "id");
                if !action_id.is_empty() {
                    let _ = app.append_command(json!({
                        "action": "systemActionReady",
                        "actionId": action_id,
                        "reportedAt": now_secs(),
                    }));
                    app.ready_system_action = action_id;
                }
            }
        }
    }
    unsafe {
        SetLayeredWindowAttributes(
            hwnd,
            TRANSPARENT_COLOR,
            BASE_ALPHA,
            LWA_ALPHA | windows::Win32::UI::WindowsAndMessaging::LWA_COLORKEY,
        )?;
        let _ = SetTimer(Some(hwnd), TIMER_ID, 5000, None);
    }
    write_heartbeat(&state_path);
    watch_state_directory(&state_path, hwnd);

    let mut message = MSG::default();
    while unsafe { GetMessageW(&mut message, None, 0, 0) }.as_bool() {
        unsafe {
            let _ = TranslateMessage(&message);
            DispatchMessageW(&message);
        }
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
        let _ = unsafe { PostMessageW(Some(hwnd), WM_STATE_CHANGED, WPARAM(0), LPARAM(0)) };
        if unsafe { FindNextChangeNotification(handle) }.is_err() {
            break;
        }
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
            if let Some(app) = APP.get() {
                if let Ok(mut app) = app.lock() {
                    should_close = app.read_state() && bool_value(&app.state, "close");
                    if !should_close {
                        app.update_layout();
                        if let Some(action) = object_value(&app.state, "systemAction") {
                            let action_id = string_value(&action, "id");
                            if !action_id.is_empty() && action_id != app.ready_system_action {
                                let _ = app.append_command(json!({
                                    "action": "systemActionReady",
                                    "actionId": action_id,
                                    "reportedAt": now_secs(),
                                }));
                                app.ready_system_action = action_id;
                            }
                        }
                    }
                }
            }
            if should_close {
                let _ = unsafe { DestroyWindow(hwnd) };
            } else {
                let _ = unsafe { InvalidateRect(Some(hwnd), None, false) };
            }
            LRESULT(0)
        }
        WM_TIMER => {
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
            let _ = unsafe { InvalidateRect(Some(hwnd), None, false) };
            LRESULT(0)
        }
        WM_NCHITTEST => {
            let screen_x = signed_loword(lparam.0);
            let screen_y = signed_hiword(lparam.0);
            let pass_through = APP.get().is_some_and(|app| {
                app.lock().map_or(true, |state| {
                    let local_x = screen_x - state.window_rect.left;
                    let local_y = screen_y - state.window_rect.top;
                    state.hit_action(local_x, local_y).is_none()
                })
            });
            if pass_through {
                LRESULT(-1)
            } else {
                LRESULT(1)
            }
        }
        WM_MOUSEMOVE => {
            let mut track = TRACKMOUSEEVENT {
                cbSize: std::mem::size_of::<TRACKMOUSEEVENT>() as u32,
                dwFlags: TRACKMOUSEEVENT_FLAGS(2),
                hwndTrack: hwnd,
                dwHoverTime: 0,
            };
            let _ = unsafe { TrackMouseEvent(&mut track) };
            if let Some(app) = APP.get() {
                if let Ok(mut app) = app.lock() {
                    if !app.hovered {
                        app.hovered = true;
                        let _ = unsafe {
                            SetLayeredWindowAttributes(
                                hwnd,
                                TRANSPARENT_COLOR,
                                HOVER_ALPHA,
                                LWA_ALPHA | windows::Win32::UI::WindowsAndMessaging::LWA_COLORKEY,
                            )
                        };
                    }
                }
            }
            LRESULT(0)
        }
        WM_MOUSELEAVE => {
            if let Some(app) = APP.get() {
                if let Ok(mut app) = app.lock() {
                    app.hovered = false;
                    let _ = unsafe {
                        SetLayeredWindowAttributes(
                            hwnd,
                            TRANSPARENT_COLOR,
                            BASE_ALPHA,
                            LWA_ALPHA | windows::Win32::UI::WindowsAndMessaging::LWA_COLORKEY,
                        )
                    };
                }
            }
            LRESULT(0)
        }
        WM_LBUTTONUP => {
            let x = signed_loword(lparam.0);
            let y = signed_hiword(lparam.0);
            let target = APP
                .get()
                .and_then(|app| app.lock().ok().and_then(|state| state.hit_action(x, y)));
            if let Some(target) = target {
                if let Some(app) = APP.get() {
                    if let Ok(app) = app.lock() {
                        match target {
                            HitAction::Activate(item) => {
                                if app.owner_pid > 0 {
                                    let _ = unsafe { AllowSetForegroundWindow(app.owner_pid) };
                                }
                                app.activate_item(&item);
                            }
                            HitAction::Dismiss(item) => {
                                app.dismiss_item(&item);
                                let _ = unsafe {
                                    PostMessageW(Some(hwnd), WM_STATE_CHANGED, WPARAM(0), LPARAM(0))
                                };
                            }
                            HitAction::Workdir(path) => open_workdir(&path),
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
    let dc = BeginPaint(hwnd, &mut paint);
    let background = CreateSolidBrush(TRANSPARENT_COLOR);
    let _ = FillRect(dc, &paint.rcPaint, background);
    let _ = DeleteObject(background.into());
    if let Some(app) = APP.get() {
        if let Ok(mut app) = app.lock() {
            let theme =
                object_value(&app.state, "theme").and_then(|value| value.as_object().cloned());
            let theme = theme.as_ref();
            let items = app.effective_items();
            let mut y = TOP_OFFSET - app.window_rect.top;
            let screen_height = unsafe { GetSystemMetrics(SM_CYSCREEN) }.max(600);
            let max_items =
                ((screen_height - TOP_OFFSET - 24) / (CARD_HEIGHT + CARD_GAP)).max(1) as usize;
            for item in items.iter().take(max_items) {
                let status = string_value(item, "status");
                if status == "recent" {
                    draw_completed_badge(dc, y, item, theme);
                    y += COMPLETED_SIZE + CARD_GAP;
                } else if string_value(item, "kind") == "rest_reminder" {
                    draw_rest_card(dc, y, item, theme);
                    y += 194 + CARD_GAP;
                } else {
                    draw_work_card(dc, y, item, theme);
                    y += CARD_HEIGHT + CARD_GAP;
                }
            }
            if app.hits.is_empty() && !items.is_empty() {
                app.update_layout();
            }
        }
    }
    let _ = EndPaint(hwnd, &paint);
}

unsafe fn draw_work_card(dc: HDC, y: i32, item: &Value, theme: Option<&Map<String, Value>>) {
    let status = string_value(item, "status");
    let color = status_color(&status, theme);
    let panel = color_ref(theme_color(theme, "panelSurface", "#141B24"));
    let border = color_ref(theme_color(theme, "panelBorder", "#263241"));
    let rect = RECT {
        left: 0,
        top: y,
        right: WINDOW_WIDTH,
        bottom: y + CARD_HEIGHT,
    };
    let brush = CreateSolidBrush(panel);
    let old = SelectObject(dc, brush.into());
    let _ = RoundRect(dc, 2, y + 2, WINDOW_WIDTH - 2, y + CARD_HEIGHT - 2, 22, 22);
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(brush.into());
    draw_outline(dc, rect, border);

    let dot = CreateSolidBrush(color_ref(&color));
    let old = SelectObject(dc, dot.into());
    let _ = Ellipse(dc, 14, y + 14, 26, y + 26);
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(dot.into());

    SetBkMode(dc, TRANSPARENT);
    text_color(dc, theme_color(theme, "text", "#DCE7F2"));
    draw_text(dc, 34, y + 10, &elide(&string_value(item, "title"), 41));
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    draw_text(dc, WINDOW_WIDTH - 42, y + 11, "×");

    let status_label = string_value(item, "statusLabel");
    let status_text = if status_label.is_empty() {
        status.clone()
    } else {
        status_label
    };
    draw_pill(dc, 14, y + 35, &status_text, &color);
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    let meta = [
        string_value(item, "modelName"),
        string_value(item, "elapsedText"),
    ]
    .into_iter()
    .filter(|value| !value.is_empty())
    .collect::<Vec<_>>()
    .join(" · ");
    draw_text(dc, 122, y + 39, &elide(&meta, 34));

    let detail = first_non_empty(item, &["lastText", "statusText", "detail"]);
    text_color(dc, theme_color(theme, "requestText", "#B8C6D8"));
    draw_text(dc, 14, y + 67, &elide(&detail, 56));
    let progress = first_non_empty(item, &["progress", "tokensText", "costText"]);
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    if !progress.is_empty() {
        draw_text(dc, 14, y + 91, &elide(&progress, 50));
    }
    let speed = positive_float(item, "outputTokensPerSecond");
    if speed > 0.0 {
        draw_pill(
            dc,
            14,
            y + 112,
            &format!("{speed:.1} tokens/s"),
            theme_color(theme, "info", "#9CCBFF"),
        );
    }
    let workdir = string_value(item, "workdirName");
    text_color(dc, theme_color(theme, "info", "#9CCBFF"));
    if !workdir.is_empty() {
        draw_text(dc, 14, y + 132, &format!("⌁ {}", elide(&workdir, 24)));
    }
    if bool_value(item, "systemNotice") {
        text_color(dc, theme_color(theme, "warning", "#FFB86B"));
        draw_text(dc, WINDOW_WIDTH - 124, y + 132, "点击关闭");
    }
}

unsafe fn draw_completed_badge(dc: HDC, y: i32, item: &Value, theme: Option<&Map<String, Value>>) {
    let x = (WINDOW_WIDTH - COMPLETED_SIZE) / 2;
    let fill = color_ref(theme_color(theme, "panelSurface", "#141B24"));
    let ring = color_ref(theme_color(theme, "success", "#8FE3A1"));
    let brush = CreateSolidBrush(fill);
    let old = SelectObject(dc, brush.into());
    let _ = Ellipse(
        dc,
        x + 3,
        y + 3,
        x + COMPLETED_SIZE - 3,
        y + COMPLETED_SIZE - 3,
    );
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(brush.into());
    let border = CreateSolidBrush(ring);
    let old = SelectObject(dc, border.into());
    let _ = Ellipse(
        dc,
        x + 4,
        y + 4,
        x + COMPLETED_SIZE - 4,
        y + COMPLETED_SIZE - 4,
    );
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(border.into());
    let inner = CreateSolidBrush(fill);
    let old = SelectObject(dc, inner.into());
    let _ = Ellipse(
        dc,
        x + 10,
        y + 10,
        x + COMPLETED_SIZE - 10,
        y + COMPLETED_SIZE - 10,
    );
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(inner.into());
    SetBkMode(dc, TRANSPARENT);
    text_color(dc, theme_color(theme, "text", "#DCE7F2"));
    draw_text(dc, x + 18, y + 34, "✓ 已完成");
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    draw_text(dc, x + 18, y + 62, &elide(&string_value(item, "title"), 18));
    let speed = positive_float(item, "sessionOutputTokensPerSecond");
    let speed_text = if speed > 0.0 {
        format!("{speed:.1} tokens/s")
    } else {
        first_non_empty(item, &["tokensText", "elapsedText"])
    };
    draw_text(dc, x + 18, y + 91, &elide(&speed_text, 20));
    text_color(dc, theme_color(theme, "success", "#8FE3A1"));
    draw_text(dc, x + 18, y + 120, "点击收起");
}

unsafe fn draw_rest_card(dc: HDC, y: i32, item: &Value, theme: Option<&Map<String, Value>>) {
    let rect = RECT {
        left: 0,
        top: y,
        right: WINDOW_WIDTH,
        bottom: y + 194,
    };
    let brush = CreateSolidBrush(color_ref(theme_color(theme, "panelSurface", "#141B24")));
    let old = SelectObject(dc, brush.into());
    let _ = RoundRect(dc, 2, y + 2, WINDOW_WIDTH - 2, y + 192, 22, 22);
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(brush.into());
    draw_outline(
        dc,
        rect,
        color_ref(theme_color(theme, "panelBorder", "#263241")),
    );
    SetBkMode(dc, TRANSPARENT);
    text_color(dc, theme_color(theme, "text", "#DCE7F2"));
    draw_text(dc, 14, y + 14, &elide(&string_value(item, "title"), 40));
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    draw_text(
        dc,
        14,
        y + 42,
        &elide(&string_value(item, "statusText"), 55),
    );
    text_color(dc, theme_color(theme, "requestText", "#B8C6D8"));
    draw_text(dc, 14, y + 70, &elide(&string_value(item, "lastText"), 60));
    let hint = string_value(item, "restHint");
    text_color(dc, theme_color(theme, "muted", "#8492A6"));
    draw_text(dc, 14, y + 96, &elide(&hint, 60));
    let actions = array_value(item, "restActions");
    let mut x = 12;
    for action in actions.iter().take(5) {
        let label = string_value(action, "label");
        let width = (label.chars().count() as i32 * 8 + 20).clamp(58, 125);
        draw_pill(
            dc,
            x,
            y + 151,
            &label,
            theme_color(theme, "accent", "#F3D27A"),
        );
        x += width + 6;
    }
}

unsafe fn draw_outline(dc: HDC, rect: RECT, color: COLORREF) {
    let brush = CreateSolidBrush(color);
    let old = SelectObject(dc, brush.into());
    let _ = RoundRect(dc, rect.left, rect.top, rect.right, rect.bottom, 22, 22);
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(brush.into());
}

unsafe fn draw_pill(dc: HDC, x: i32, y: i32, text: &str, color: &str) {
    let width = (text.chars().count() as i32 * 7 + 18).clamp(60, 180);
    let brush = CreateSolidBrush(color_ref(color));
    let old = SelectObject(dc, brush.into());
    let _ = RoundRect(dc, x, y, x + width, y + 23, 14, 14);
    let _ = SelectObject(dc, old);
    let _ = DeleteObject(brush.into());
    text_color(dc, "#10161D");
    draw_text(dc, x + 8, y + 3, &elide(text, 23));
}

unsafe fn draw_text(dc: HDC, x: i32, y: i32, text: &str) {
    let utf16: Vec<u16> = text.encode_utf16().collect();
    let _ = TextOutW(dc, x, y, &utf16);
}

unsafe fn text_color(dc: HDC, color: &str) {
    let _ = SetTextColor(dc, color_ref(color));
}

fn theme_color<'a>(theme: Option<&'a Map<String, Value>>, key: &str, fallback: &'a str) -> &'a str {
    theme
        .and_then(|theme| theme.get(key))
        .and_then(Value::as_str)
        .unwrap_or(fallback)
}

fn status_color(status: &str, theme: Option<&Map<String, Value>>) -> String {
    let key = match status {
        "error" | "failed" => "error",
        "warning" | "waiting_user" => "warning",
        "recent" | "completed" | "success" => "success",
        "tool" | "active" | "running" => "info",
        _ => "muted",
    };
    theme_color(theme, key, "#9CCBFF").to_string()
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

fn open_workdir(path: &str) {
    let operation = wide("open");
    let file = wide(path);
    let empty = [0u16];
    let _ = unsafe {
        ShellExecuteW(
            None,
            PCWSTR(operation.as_ptr()),
            PCWSTR(file.as_ptr()),
            PCWSTR::null(),
            PCWSTR(empty.as_ptr()),
            windows::Win32::UI::WindowsAndMessaging::SW_SHOWNORMAL,
        )
    };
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
