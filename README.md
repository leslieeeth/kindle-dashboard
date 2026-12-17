# Kindle Dashboard

把闲置的 Kindle 变成一块桌面看板。用 OpenAI 的编程助手 Codex 写代码时，抬眼就能看到几点了、账户额度用了多少、多久重置，以及今天这台电脑的用量。屏幕底部留给一句诗。

<img src="preview.png" width="360" alt="用示例数据生成的看板。上方是时间与日期，中间是两档额度和用量统计，底部是王维的诗句。">

**电脑每分钟生成一张图片，Kindle 通过 Wi-Fi 取图并刷新墨水屏。** 只想在电脑上看效果，做到第 1 步即可。没有 Codex 账户也可以用时钟和诗句。

[准备设备](#准备设备) · [安装和运行](#安装和运行) · [显示自己的用量](#显示自己的用量) · [排查问题](#排查问题) · [修改看板](#修改看板)

## 准备设备

- 电脑需要 [Python](https://www.python.org/downloads/) 3.14 或更高版本。运行时保持电脑唤醒，并让它和 Kindle 连接同一局域网。
- 看板扩展为 **Kindle Paperwhite 4**（2018 年款，第 10 代）设计，需要 **KUAL**，即越狱后启动第三方程序的菜单。若设备还没越狱，请先查阅 [Kindle Modding 社区越狱指南（英文）](https://kindlemodding.org/jailbreaking/)，确认机型和固件是否支持。KUAL 和越狱工具需另行准备。

电脑端在 macOS 上测试过。公开版扩展仅做过模拟测试，尚未在 Kindle 真机上验证。

## 安装和运行

### 1. 在电脑上生成预览

[下载项目 ZIP](https://github.com/leslieeeth/kindle-dashboard/archive/refs/heads/main.zip) 并解压。找到包含 `dashboard.py` 的文件夹（项目目录），在这里打开终端。

按系统选择一行，从左到右执行两条命令，为项目准备独立的 Python 环境。以下以 Python 3.14 为例。

| 系统 | 创建环境（只做一次） | 启用环境（每个新终端都要做） |
| --- | --- | --- |
| macOS / Linux | `python3.14 -m venv .venv` | `source .venv/bin/activate` |
| Windows PowerShell | `py -3.14 -m venv .venv` | `.\.venv\Scripts\Activate.ps1` |

安装绘图库，下载并校验两款中文字体（约 47 MiB），然后生成预览。

```sh
python -m pip install -r requirements.txt
python dashboard.py fonts
python dashboard.py demo
```

打开 `data/demo/preview.png`。如果能看到 **09:41** 和「示例数据」，说明绘图成功。演示时间固定，不读取你的账户或会话。

### 2. 让电脑持续更新图片

在刚才的终端运行下面的命令。Kindle 正放时保留 `--upright`，倒放时删掉它，画面会旋转 180°。

```sh
python dashboard.py refresh --upright --watch
```

打开 `data/dashboard.png`，确认时间已变为北京时间（UTC+8）。还没接入 Codex 时，额度区会显示「等待同步」。

### 3. 让 Kindle 能访问图片

在电脑的网络设置里找到当前连接的 **IPv4 地址**，用它替换下文所有的 `192.0.2.10`。图片服务没有密码，也不加密。能访问网址的人都能看到看板，请只在可信的局域网内使用。

让第一个终端继续更新图片。在项目目录打开**第二个终端**，按第 1 步的表格启用环境，启动图片服务。

```sh
python dashboard.py serve --bind 192.0.2.10 --port 8080
```

用同一 Wi-Fi 下的手机打开下表中的网址，看到时钟后再配置 Kindle。如果你已有定时刷新图片的客户端，填入完整网址即可，跳过第 4 步。

| 填在哪里 | 示例 | 要填的内容 |
| --- | --- | --- |
| 手机浏览器 | `http://192.0.2.10:8080/dashboard.png` | 完整图片网址 |
| Kindle 配置文件 `server.txt` | `192.0.2.10:8080` | 只写一行地址和端口，扩展会补上协议和路径 |

### 4. 把扩展复制到 Kindle

1. 在电脑上打开 [device/kindle-dashboard](device/kindle-dashboard/)，把 [server.example.txt](device/kindle-dashboard/server.example.txt) 复制为同目录下的 `server.txt`，按上表填写并保存。
2. 用 USB 连接 Kindle。把 `device` 里的整个 `kindle-dashboard` 文件夹复制到 Kindle 根目录的 `extensions` 下。如有同名文件夹，先备份。复制后，`extensions/kindle-dashboard/` 里应同时有 `menu.json` 和 `server.txt`。
3. 安全弹出 Kindle，拔掉数据线，连接 Wi-Fi。打开 **KUAL → Kindle Dashboard → Start dashboard**。看到时钟后等一两分钟，确认分钟数会变化。

扩展每轮取图后等待约 60 秒。图片没变时跳过重绘，每显示 10 张新图做一次全屏刷新。首次显示成功后，扩展会尝试阻止自动屏保，耗电会增加。

## 显示自己的用量

在**第一个终端**按 Ctrl+C 停止生成图片，再运行下面的命令。第二个终端和 Kindle 保持原样。如果之前去掉了 `--upright`，这里也去掉。

```sh
python dashboard.py refresh --upright --watch --quota --sessions "$HOME/.codex/sessions"
```

三个选项可以自由组合。只看账户额度时，删掉 `--sessions` 和它后面的目录。

| 选项 | 数据从哪里来 | 屏幕上显示什么 |
| --- | --- | --- |
| `--quota` | 电脑上已登录的 Codex 命令行工具（Codex CLI），通常每 5 分钟查询一次 | 账户各档额度的**已用百分比**和重置倒计时。同步失败时保留上次结果 |
| `--sessions 目录` | 指定目录下的 `.jsonl` 和 `.jsonl.zst` 会话记录。若记录保存在别处，替换命令里的路径 | 今日、近 5 小时、近 7 天、7 天日均和累计 Token 数。按 UTC+8 划分日期 |
| `--online-poem` | [今日诗词](https://github.com/xenv/gushici)，请求失败时沿用缓存 | 用在线诗句替换默认的王维《山居秋暝》 |

**账户额度和本机用量为什么不一起变？** 在另一台电脑上使用同一账户也会消耗共享额度，只有记录在本机指定目录中的会话才计入下方的 Token 数。

Token 是模型处理内容的计量单位。看板会去除会话分支中重复的响应。缓存输入和推理输出已经分别计入输入和输出，计算总量时无需再加一次。

## 停止、改地址或卸载

在 KUAL 中选择 **Kindle Dashboard → Stop dashboard**。扩展正常退出时会尝试恢复原来的屏保设置。看到 **Stopped** 后，在电脑的两个终端分别按 Ctrl+C。

- 下次启动时，在两个终端启用环境，分别运行 `refresh` 和 `serve`，再从 KUAL 启动看板。
- 电脑地址变了，用新地址启动 `serve`，并通过 USB 修改 Kindle 上的 `server.txt`。重新启动扩展后生效。
- 要卸载扩展，通过 USB 删除 Kindle 上的 `extensions/kindle-dashboard` 文件夹。

## 排查问题

| 现象 | 检查方法 |
| --- | --- |
| 打开的图片始终显示 09:41 | 核对打开的文件。`data/demo/preview.png` 是静态示例，实时图片在 `data/dashboard.png` |
| 电脑图片在变，手机打不开 | 检查第二个终端是否仍在运行、`--bind` 是否为电脑当前的局域网地址，以及防火墙是否允许局域网访问该端口。省略 `--bind` 时只有本机能打开 |
| KUAL 提示 `Edit server.txt` | 检查文件名是否多了一个 `.txt`，文件里是否还留着示例地址、`http://` 或 `/dashboard.png` |
| 手机能打开，Kindle 没显示 | 在 KUAL 里点 **Status**。首次取图或显示失败会退出，修好后要重新启动。若显示 **Running**，观察时钟是否走动。断网时屏幕会保留旧图，扩展会自动重试 |
| 提示 `Missing` | 报错会列出设备缺少的命令。扩展需要 `wget` 下载图片、`eips` 刷屏、`lipc-get-prop` 和 `lipc-set-prop` 读写屏保设置 |
| 提示 `Already started or locked` | 先看 **Status**。若无法确认进程身份，保留锁文件，检查是否有旧版 KindleDash 正在运行或已安装 |
| 开启 `--quota` 后仍显示「等待同步」 | 确认电脑上的 `codex` 命令可用且已登录，再查看 `data/quota-errors.log` 中的错误代码和重试时间 |

如果 Kindle 上有终端，可查看 `/tmp/kdash-public/dashboard.log` 中最近一次下载和显示的结果。反馈问题时，请隐去配置、日志和截图里的个人信息。

## 修改看板

| 想改什么 | 从哪里开始 |
| --- | --- |
| 版面和屏幕尺寸 | 在 [render_gpt.py](render_gpt.py) 调整 `W`、`H`、字号和坐标，同时修改 [runtime.sh](device/kindle-dashboard/bin/runtime.sh) 的 `valid_png` 和测试尺寸。图片须为 1072 × 1448 的 8 位非隔行灰度 PNG，最大 3 MiB |
| 字体和默认诗句 | [fonts.py](fonts.py) 的 `font()` 和 [dashboard.py](dashboard.py) 的 `DEFAULT_POEM` |
| 时区和统计周期 | [codex_usage_stats.py](codex_usage_stats.py) 的 `TZ` 和 `aggregate()` |
| 数据来源 | [dashboard.py](dashboard.py) 的 `refresh()` 组装实时数据。调版面时用 `demo()` 的固定数据对比前后效果 |

在项目目录运行以下测试。设备端测试用模拟命令代替 Kindle，在 Windows 上会跳过。

```sh
python -m unittest test_gpt_dashboard test_public_dashboard test_device
```

[MIT 许可证](LICENSE) · [第三方依赖与致谢](THIRD_PARTY_NOTICES.md)
