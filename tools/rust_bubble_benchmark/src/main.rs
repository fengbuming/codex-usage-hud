use std::sync::OnceLock;
use std::time::{Duration, Instant};
use windows::core::w;
use windows::Win32::Foundation::{COLORREF, HWND, LPARAM, LRESULT, WPARAM};
use windows::Win32::Graphics::Gdi::{
    BeginPaint, CreateSolidBrush, DeleteObject, Ellipse, EndPaint, InvalidateRect, RoundRect,
    SelectObject, SetBkMode, SetTextColor, TextOutW, HDC, PAINTSTRUCT, TRANSPARENT,
};
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DefWindowProcW, DispatchMessageW, GetMessageW, GetSystemMetrics,
    PostQuitMessage, RegisterClassW, SetLayeredWindowAttributes, SetTimer, TranslateMessage,
    CS_HREDRAW, CS_VREDRAW, LWA_ALPHA, MSG, SM_CXSCREEN, WM_CREATE, WM_DESTROY, WM_PAINT, WM_TIMER,
    WNDCLASSW, WS_EX_LAYERED, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_POPUP,
};

const RUN_FOR: Duration = Duration::from_secs(35);
const CARD_WIDTH: i32 = 430;
const CARD_HEIGHT: i32 = 180;
static STARTED: OnceLock<Instant> = OnceLock::new();

fn main() -> windows::core::Result<()> {
    let instance = unsafe { GetModuleHandleW(None)? };
    let class = WNDCLASSW {
        style: CS_HREDRAW | CS_VREDRAW,
        lpfnWndProc: Some(window_proc),
        hInstance: instance.into(),
        lpszClassName: w!("CodexHudRustBubbleBenchmark"),
        ..Default::default()
    };
    unsafe { RegisterClassW(&class) };

    let x = unsafe { GetSystemMetrics(SM_CXSCREEN) } - CARD_WIDTH - 24;
    let y = 64;
    let hwnd = unsafe {
        CreateWindowExW(
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE,
            w!("CodexHudRustBubbleBenchmark"),
            w!(""),
            WS_POPUP,
            x,
            y,
            CARD_WIDTH,
            CARD_HEIGHT,
            None,
            None,
            Some(instance.into()),
            None,
        )?
    };
    unsafe {
        SetLayeredWindowAttributes(hwnd, COLORREF(0), 238, LWA_ALPHA)?;
        let _ = SetTimer(Some(hwnd), 1, 16, None);
        let _ = windows::Win32::UI::WindowsAndMessaging::ShowWindow(
            hwnd,
            windows::Win32::UI::WindowsAndMessaging::SW_SHOWNOACTIVATE,
        );
    }
    STARTED.get_or_init(Instant::now);

    let mut message = MSG::default();
    while unsafe { GetMessageW(&mut message, None, 0, 0) }.as_bool() {
        unsafe {
            let _ = TranslateMessage(&message);
            DispatchMessageW(&message);
        }
    }
    Ok(())
}

unsafe extern "system" fn window_proc(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
) -> LRESULT {
    match message {
        WM_CREATE => {
            STARTED.get_or_init(Instant::now);
            LRESULT(0)
        }
        WM_TIMER => {
            if STARTED
                .get()
                .is_some_and(|started| started.elapsed() >= RUN_FOR)
            {
                PostQuitMessage(0);
            } else {
                let _ = InvalidateRect(Some(hwnd), None, false);
            }
            LRESULT(0)
        }
        WM_PAINT => {
            paint_bubble(hwnd);
            LRESULT(0)
        }
        WM_DESTROY => {
            PostQuitMessage(0);
            LRESULT(0)
        }
        _ => DefWindowProcW(hwnd, message, wparam, lparam),
    }
}

unsafe fn paint_bubble(hwnd: HWND) {
    let mut paint = PAINTSTRUCT::default();
    let dc = BeginPaint(hwnd, &mut paint);
    let background = CreateSolidBrush(COLORREF(0x00_24_28_36));
    let old_brush = SelectObject(dc, background.into());
    let _ = RoundRect(dc, 2, 2, CARD_WIDTH - 2, CARD_HEIGHT - 2, 36, 36);
    SelectObject(dc, old_brush);
    let _ = DeleteObject(background.into());

    SetBkMode(dc, TRANSPARENT);
    let elapsed = STARTED
        .get()
        .map_or(0.0, |started| started.elapsed().as_secs_f64());
    let pulse = 0.5 + 0.5 * (elapsed * 3.2).sin();
    let green = CreateSolidBrush(COLORREF(0x00_00_d1_9f));
    let old_brush = SelectObject(dc, green.into());
    let radius = 6 + (2.0 * pulse).round() as i32;
    let _ = Ellipse(dc, 24, 24, 24 + radius * 2, 24 + radius * 2);
    SelectObject(dc, old_brush);
    let _ = DeleteObject(green.into());

    SetTextColor(dc, COLORREF(0x00_fa_f7_f5));
    draw_text(dc, 50, 23, "Codex · 正在处理当前会话");
    SetTextColor(dc, COLORREF(0x00_d4_c7_be));
    draw_text(dc, 24, 58, "整理文件与状态 · E:/Project/codex-usage-hud");
    draw_text(dc, 24, 86, "已运行 00:42 · 3 个活动会话");

    let rail = CreateSolidBrush(COLORREF(0x00_5d_4e_45));
    let old_brush = SelectObject(dc, rail.into());
    let _ = RoundRect(dc, 24, 135, 406, 141, 6, 6);
    SelectObject(dc, old_brush);
    let _ = DeleteObject(rail.into());

    let progress_end = 24 + (380.0 * ((elapsed % 12.0) / 12.0)) as i32;
    let progress = CreateSolidBrush(COLORREF(0x00_ff_97_5b));
    let old_brush = SelectObject(dc, progress.into());
    let _ = RoundRect(dc, 24, 135, progress_end.max(30), 141, 6, 6);
    SelectObject(dc, old_brush);
    let _ = DeleteObject(progress.into());
    let _ = EndPaint(hwnd, &paint);
}

unsafe fn draw_text(dc: HDC, x: i32, y: i32, text: &str) {
    let text: Vec<u16> = text.encode_utf16().collect();
    let _ = TextOutW(dc, x, y, &text);
}
