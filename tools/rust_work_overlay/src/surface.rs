//! Premultiplied BGRA frames. Only the finished frame reaches the desktop.
use super::*;
use windows::Win32::Graphics::Gdi::{
    CreateDIBSection, BITMAPINFO, BITMAPINFOHEADER, BLENDFUNCTION, DIB_RGB_COLORS,
};
use windows::Win32::Graphics::GdiPlus::{
    GdipCreateBitmapFromScan0, GdipDisposeImage, GdipGetImageGraphicsContext, GdipSetPageUnit,
};
use windows::Win32::UI::WindowsAndMessaging::{UpdateLayeredWindow, ULW_ALPHA};

pub(super) struct Surface {
    pub width: i32,
    pub height: i32,
    pub pixels: Vec<u32>,
}

impl Surface {
    pub fn new(width: i32, height: i32) -> Self {
        Self {
            width,
            height,
            pixels: vec![0; (width * height) as usize],
        }
    }

    pub unsafe fn paint(&mut self, draw: impl FnOnce(*mut GpGraphics)) {
        // GDI+ borrows the pixels only until the image is disposed.
        const PARGB32: i32 = 0x000e200b;
        let mut image = std::ptr::null_mut();
        if GdipCreateBitmapFromScan0(
            self.width,
            self.height,
            self.width * 4,
            PARGB32,
            Some(self.pixels.as_mut_ptr().cast()),
            &mut image,
        )
        .0 != 0
        {
            return;
        }
        let mut g = std::ptr::null_mut();
        if GdipGetImageGraphicsContext(image.cast(), &mut g).0 == 0 {
            GdipSetPageUnit(g, UnitPixel);
            GdipSetSmoothingMode(g, SmoothingModeAntiAlias8x8);
            GdipSetTextRenderingHint(g, TextRenderingHintAntiAliasGridFit);
            draw(g);
            GdipDeleteGraphics(g);
        }
        GdipDisposeImage(image.cast());
    }

    pub fn composite(&mut self, source: &Self, rect: RECT, opacity: f64) {
        let width = rect.right - rect.left;
        let height = rect.bottom - rect.top;
        let alpha = (255.0 * opacity.clamp(0.0, 1.0)).round() as u32;
        if alpha == 0 || width <= 0 || height <= 0 {
            return;
        }
        for y in rect.top.max(0)..rect.bottom.min(self.height) {
            let sy = (y - rect.top) * source.height / height;
            for x in rect.left.max(0)..rect.right.min(self.width) {
                let sx = (x - rect.left) * source.width / width;
                let pixel = source.pixels[(sy * source.width + sx) as usize];
                if pixel == 0 {
                    continue;
                }
                let dest = &mut self.pixels[(y * self.width + x) as usize];
                if pixel >> 24 == 255 && alpha == 255 {
                    *dest = pixel;
                } else {
                    let remaining = 255 - ((pixel >> 24) * alpha + 127) / 255;
                    let pair = |a: u32, b: u32| {
                        (((a & 0xff00ff) * alpha + (b & 0xff00ff) * remaining + 0x800080) >> 8)
                            & 0xff00ff
                    };
                    *dest = pair(pixel, *dest) | (pair(pixel >> 8, *dest >> 8) << 8);
                }
            }
        }
    }

    pub unsafe fn present(&self, hwnd: HWND, alpha: u8) {
        let info = BITMAPINFO {
            bmiHeader: BITMAPINFOHEADER {
                biSize: std::mem::size_of::<BITMAPINFOHEADER>() as u32,
                biWidth: self.width,
                biHeight: -self.height,
                biPlanes: 1,
                biBitCount: 32,
                ..Default::default()
            },
            ..Default::default()
        };
        let mut bits = std::ptr::null_mut();
        let Ok(bitmap) = CreateDIBSection(None, &info, DIB_RGB_COLORS, &mut bits, None, 0) else {
            return;
        };
        let dc = CreateCompatibleDC(None);
        if !dc.is_invalid() {
            let previous = SelectObject(dc, bitmap.into());
            if !previous.is_invalid() {
                std::ptr::copy_nonoverlapping(self.pixels.as_ptr(), bits.cast(), self.pixels.len());
                let blend = BLENDFUNCTION {
                    BlendOp: 0,
                    BlendFlags: 0,
                    SourceConstantAlpha: alpha,
                    AlphaFormat: 1,
                };
                let size = SIZE {
                    cx: self.width,
                    cy: self.height,
                };
                let _ = UpdateLayeredWindow(
                    hwnd,
                    None,
                    None,
                    Some(&size),
                    Some(dc),
                    Some(&POINT::default()),
                    COLORREF(0),
                    Some(&blend),
                    ULW_ALPHA,
                );
                let _ = SelectObject(dc, previous);
            }
            let _ = DeleteDC(dc);
        }
        let _ = DeleteObject(bitmap.into());
    }
}
