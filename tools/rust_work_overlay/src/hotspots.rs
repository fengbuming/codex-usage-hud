use windows::core::{w, Result};
use windows::Win32::Foundation::{COLORREF, HINSTANCE, HWND, LPARAM, LRESULT, RECT, WPARAM};
use windows::Win32::Graphics::Gdi::{
    BeginPaint, EndPaint, GetStockObject, HBRUSH, PAINTSTRUCT, WHITE_BRUSH,
};
use windows::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DefWindowProcW, GetWindow, GetWindowRect, LoadCursorW, PostMessageW,
    RegisterClassW, SetLayeredWindowAttributes, SetWindowPos, ShowWindow, GW_OWNER, HWND_TOPMOST,
    IDC_HAND, LWA_ALPHA, SWP_NOACTIVATE, SWP_SHOWWINDOW, SW_HIDE, WM_APP, WM_LBUTTONUP, WM_PAINT,
    WNDCLASSW, WS_EX_LAYERED, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_POPUP,
};

pub(super) const WM_HOTSPOT_CLICKED: u32 = WM_APP + 5;
const CLASS: windows::core::PCWSTR = w!("CodexHudWorkOverlayHotspot");

pub(super) fn register(instance: HINSTANCE) -> Result<()> {
    let class = WNDCLASSW {
        lpfnWndProc: Some(window_proc),
        hInstance: instance,
        hCursor: unsafe { LoadCursorW(None, IDC_HAND)? },
        hbrBackground: HBRUSH(unsafe { GetStockObject(WHITE_BRUSH) }.0),
        lpszClassName: CLASS,
        ..Default::default()
    };
    if unsafe { RegisterClassW(&class) } == 0 {
        return Err(windows::core::Error::from_thread());
    }
    Ok(())
}

#[derive(Default)]
pub(super) struct Hotspots {
    windows: Vec<HWND>,
    rects: Vec<RECT>,
}

impl Hotspots {
    pub(super) fn update(&mut self, parent: HWND, rects: Vec<RECT>) {
        if self.rects == rects {
            return;
        }
        self.rects.clear();
        for (index, rect) in rects.iter().enumerate() {
            let window = if let Some(window) = self.windows.get(index) {
                *window
            } else {
                let Ok(window) = (unsafe {
                    CreateWindowExW(
                        WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE,
                        CLASS,
                        w!(""),
                        WS_POPUP,
                        0,
                        0,
                        1,
                        1,
                        Some(parent),
                        None,
                        None,
                        None,
                    )
                }) else {
                    break;
                };
                self.windows.push(window);
                let _ = unsafe { SetLayeredWindowAttributes(window, COLORREF(0), 1, LWA_ALPHA) };
                window
            };
            let _ = unsafe {
                SetWindowPos(
                    window,
                    Some(HWND_TOPMOST),
                    rect.left,
                    rect.top,
                    rect.right - rect.left,
                    rect.bottom - rect.top,
                    SWP_NOACTIVATE | SWP_SHOWWINDOW,
                )
            };
            self.rects.push(*rect);
        }
        for window in &self.windows[self.rects.len()..] {
            let _ = unsafe { ShowWindow(*window, SW_HIDE) };
        }
    }
}

unsafe extern "system" fn window_proc(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
) -> LRESULT {
    match message {
        WM_LBUTTONUP => {
            let mut rect = RECT::default();
            if let Ok(parent) = unsafe { GetWindow(hwnd, GW_OWNER) } {
                if unsafe { GetWindowRect(hwnd, &mut rect) }.is_ok() {
                    let x = rect.left + super::signed_loword(lparam.0);
                    let y = rect.top + super::signed_hiword(lparam.0);
                    let _ = unsafe {
                        PostMessageW(
                            Some(parent),
                            WM_HOTSPOT_CLICKED,
                            WPARAM(x as usize),
                            LPARAM(y as isize),
                        )
                    };
                }
            }
            LRESULT(0)
        }
        WM_PAINT => {
            let mut paint = PAINTSTRUCT::default();
            let _ = unsafe { BeginPaint(hwnd, &mut paint) };
            let _ = unsafe { EndPaint(hwnd, &paint) };
            LRESULT(0)
        }
        _ => unsafe { DefWindowProcW(hwnd, message, wparam, lparam) },
    }
}

// Ownership of the movable block passes to Windows only after a successful write.
pub(super) fn copy_text(hwnd: HWND, text: &str) {
    use windows::Win32::Foundation::{GlobalFree, HANDLE};
    use windows::Win32::System::DataExchange::{
        CloseClipboard, EmptyClipboard, OpenClipboard, SetClipboardData,
    };
    use windows::Win32::System::Memory::{GlobalAlloc, GlobalLock, GlobalUnlock, GMEM_MOVEABLE};
    if text.is_empty() {
        return;
    }
    let encoded = super::wide(text);
    unsafe {
        let Ok(block) = GlobalAlloc(GMEM_MOVEABLE, encoded.len() * 2) else {
            return;
        };
        let ptr = GlobalLock(block);
        if !ptr.is_null() {
            std::ptr::copy_nonoverlapping(encoded.as_ptr(), ptr.cast(), encoded.len());
            let _ = GlobalUnlock(block);
            if OpenClipboard(Some(hwnd)).is_ok() {
                let transferred =
                    EmptyClipboard().is_ok() && SetClipboardData(13, Some(HANDLE(block.0))).is_ok();
                let _ = CloseClipboard();
                if transferred {
                    return;
                }
            }
        }
        let _ = GlobalFree(Some(block));
    }
}
