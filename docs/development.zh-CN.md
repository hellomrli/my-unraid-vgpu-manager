# 开发与验证

[文档入口](index.md) · [使用指南](guide.zh-CN.md)

```bash
# 修改源码或版本号后重建包，并刷新 .plg 的 MD5 / SHA-256
python3 scripts/build-plugin.py

# PHP / Bash / JS / JSON / XML、隔离的生命周期回归测试、包与源码一致性
./scripts/check.sh

# 浏览器交互验证（需要 Chrome / Chromium）
npm ci
python3 tests/browser_server.py
```

检查依赖 PHP CLI（含 SimpleXML）、Python 3.9+、Node.js、ShellCheck、jq、bubblewrap 与 GNU coreutils，与 Unraid 自带的环境一致。回归测试在无网络、无宿主 GPU 的隔离文件系统中运行，从不调用宿主的驱动管理命令。浏览器测试用同一套隔离文件系统配合本地 HTTP 服务，覆盖表单、跟随 Unraid 语言、驱动版本提示、通知入口、移动布局，以及无响应、超时后重试和迟到响应的处理。

CI 在 `ubuntu-24.04` 上执行同样的命令，并把抓取到的界面截图作为工作流产物上传。
