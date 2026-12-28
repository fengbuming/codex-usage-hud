# Rust 气泡基准版

这是独立的 Windows Win32/GDI 原生窗口基准，用来和 PySide6 气泡对比常驻进程开销。
它绘制一个 430 × 180 的半透明会话卡片，每 16 ms 更新一次动画，并在 35 秒后自动退出。

```powershell
$env:LIB = 'D:\Program Files\Microsoft Visual Studio\18\Enterprise\VC\Tools\MSVC\14.51.36231\lib\onecore\x64'
cargo build --release --manifest-path tools/rust_bubble_benchmark/Cargo.toml
cargo run --release --manifest-path tools/rust_bubble_benchmark/Cargo.toml
```

当前机器的链接器默认搜索路径缺少 `libcmt.lib`，所以需要先设置上面的本地 CRT 库路径。

当前基准只覆盖窗口绘制和动画。它不接入 HUD 状态 IPC，也不实现多气泡布局、点击操作或悬停同步，不能直接替换生产 helper。
