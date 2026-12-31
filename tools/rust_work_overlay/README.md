# Rust 原生会话气泡

这是 Windows 原生 Win32/GDI 气泡 helper，通过现有 version 1 JSON 状态、命令、heartbeat 协议与 HUD supervisor 通信。

目前实现了活动会话卡片、完成总结徽章、系统状态卡片、休息提醒、气泡位置与数量设置、hover 透明度、会话切换、关闭气泡、工作目录打开、系统操作和休息按钮命令。状态更新使用目录变更通知，heartbeat 与窗口存活检查由低频定时器处理。

本地构建 release helper：

```powershell
cargo build --release --manifest-path tools/rust_work_overlay/Cargo.toml
```

Windows 默认使用 Rust 原生气泡。打包时会自动构建并嵌入 helper，默认排除 PySide6 和 shiboken6。源码环境可在「气泡运行环境」选择已安装的 PySide6，macOS 继续使用 PySide6。
