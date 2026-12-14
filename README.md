# Kindle Dashboard

把时钟、Codex / Work 额度、这台电脑记录的 Token 用量和一行诗排成 Kindle Paperwhite 4 的灰度看板。电脑生成 1072 × 1448 的 PNG，Kindle 通过局域网定时取图。

这里提供电脑端的渲染程序和图片服务。只想预览效果，用示例数据就能跑通，无需登录 Codex 或连接 Kindle。在真机上使用时，需要已有的定时取图客户端。

![Kindle Dashboard 正向预览，额度和用量均为合成数据](preview.png)

## 跑一遍演示

安装 Python 3.14 或更新版本。在项目目录创建并启用虚拟环境，macOS 和 Linux 可运行以下命令。Windows 可用 `py -3.14 -m venv .venv` 创建环境，在 PowerShell 运行 `.\.venv\Scripts\Activate.ps1`。

```sh
python3 -m venv .venv
source .venv/bin/activate
```

```sh
python -m pip install -r requirements.txt
python dashboard.py fonts
python dashboard.py demo
python -m unittest test_gpt_dashboard test_public_dashboard
```

`fonts` 从上游下载并校验两款中文字体（共约 47 MiB）。系统已有 Georgia 和 Georgia Bold 时优先使用，其他系统用 Noto Serif SC 渲染西文。演示和测试使用合成数据，准备好依赖和字体后可离线运行。`data/demo/preview.png` 用于正向阅读，`data/demo/dashboard.png` 供倒置摆放的 Kindle 使用。

```sh
python dashboard.py serve --image data/demo/dashboard.png
```

在浏览器打开 [本机取图地址](http://127.0.0.1:8080/dashboard.png)。

## 接入本机数据

使用 `--quota` 前，先确认 `codex` 命令在 PATH 中，并通过 Codex CLI 登录 ChatGPT。`--sessions` 接受本机的 Codex `sessions` 目录，可独立于额度开关使用。若使用默认会话目录，命令如下。

```sh
# macOS / Linux
python dashboard.py refresh --quota --sessions "$HOME/.codex/sessions" --watch
```

```powershell
# Windows PowerShell
python dashboard.py refresh --quota --sessions "$env:USERPROFILE\.codex\sessions" --watch
```

- 时钟和「今日」使用 UTC+8。`--watch` 每分钟刷新，账户额度正常时每五分钟查询一次，查询失败时保留上次成功结果并延长重试间隔。
- 额度来自 [Codex App Server](https://learn.chatgpt.com/docs/app-server)，百分比表示该窗口已用额度。Codex CLI 管理登录凭据。
- 用量取自指定目录的 `.jsonl` 和 `.jsonl.zst`，跨分支去重，并排除识别到的 Claude 导入记录。缓存输入计入输入，推理输出计入输出。普通 ChatGPT 对话、云端 Work 和其他电脑的用量不在该目录的统计范围内。
- 默认显示王维《山居秋暝》中的一句。`--online-poem` 可选用[今日诗词旧版接口](https://github.com/xenv/gushici)换句，失败时沿用缓存或默认诗句。

刷新进程输出 `data/dashboard.png`，加入 `--upright` 可供正向安装的屏幕使用。保持刷新进程运行，在另一个终端启动图片服务。给 Kindle 取图时，将示例中的地址换成电脑的局域网 IPv4 地址，再在已具备定时取图和显示能力的 Kindle 客户端中设置相同的 URL，例如 `http://192.0.2.10:8080/dashboard.png`。

```sh
python dashboard.py serve --bind 192.0.2.10
```

服务默认只监听本机，指定局域网地址后同网段客户端可读取图片。服务只提供 `/dashboard.png`。本机缓存和图片存放在 `data/`。

## 致谢

早期 Kindle 端的定时取图基于 peterson 的 Online Screensaver 和 alextrical 的 Paperwhite 分支。感谢 KindleModding 和 MobileRead 社区维护的设备工具，以及为主机端提供图像与排版支持的 Pillow、Noto Serif SC 和思源宋体项目。各项目的作者、采用范围及许可证见[第三方声明](THIRD_PARTY_NOTICES.md)。
