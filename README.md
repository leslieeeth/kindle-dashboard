# Kindle Dashboard

给闲置的 Kindle 找了一份新工作。

写代码时，抬头就能看到几点了、Codex 额度用了多少、多久重置，以及今天这台电脑用了多少 Token。屏幕最下面，留给一句诗。

<img src="preview.png" width="360" alt="Kindle 看板正向预览，显示时钟、两档额度、本机用量和王维的诗句。图中使用示例数据。">

**电脑负责生成图片，Kindle 负责显示。** 电脑每分钟把数据排成一张灰度 PNG，Kindle 通过 Wi-Fi 定时取回同一网址的图片，刷新墨水屏。Python 和 Codex 都运行在电脑上。

[在电脑上试跑](#在电脑上试跑) · [接到 Kindle](#接到-kindle) · [改成自己的看板](#改成自己的看板)

## 这套看板用的是什么设备？

| 部件 | 原型配置 |
| --- | --- |
| 阅读器 | Kindle Paperwhite 4（PW4，2018 款，Kindle 第 10 代），6 英寸 |
| 系统 | Amazon Kindle 固件。早期装机记录为 5.18.1，设备已越狱，通过 KUAL 启动自定义取图程序 |
| 屏幕 | 竖屏 1072 × 1448，8 位灰度。原型倒置摆放，默认把成图旋转 180° |
| 电脑 | Mac mini，运行 macOS。公开版在 Python 3.14.10 和 Pillow 12.3.0 下测试 |
| 网络 | 电脑和 Kindle 在同一局域网，设备每轮等待约 60 秒再请求 `/dashboard.png` |

仓库提供电脑端的图片生成器、HTTP 服务和 [Kindle 端 KUAL 扩展](device/)。扩展面向已安装 KUAL 的 PW4，公开版已通过离线模拟测试，尚未在真机验证。

如果 Kindle 还没越狱，请先查看[Kindle Modding 社区越狱指南（英文）](https://kindlemodding.org/jailbreaking/)，按机型和当前固件版本确认是否支持。表中的 5.18.1 仅为原型记录。仓库不含固件和越狱工具。

手边只有电脑也能试跑。Kindle 浏览器可以检查图片能否打开，定时刷新需要扩展或其他取图客户端。

## 在电脑上试跑

需要 Python 3.14 或更新版本。直接体验可以克隆下面的仓库。如果已经 fork，把 `leslieeeth` 换成自己的 GitHub 用户名。

```sh
git clone https://github.com/leslieeeth/kindle-dashboard.git
cd kindle-dashboard
python3.14 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell 用户可把最后两行换成 `py -3.14 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`。

```sh
python -m pip install -r requirements.txt
python dashboard.py fonts
python dashboard.py demo
```

打开 **`data/demo/preview.png`**，应该能看到和上面一样的 09:41。演示用固定时间和合成数据，不读取本机会话，也不需要登录。另一张 `data/demo/dashboard.png` 已经倒置，可以直接给原型那样摆放的设备使用。

`fonts` 首次运行会下载并校验两款中文字体（约 47 MiB）。西文优先用系统里的 Georgia 和 Georgia Bold，缺少时使用 Noto Serif SC。装好依赖和字体后，演示可以离线运行。

## 接到 Kindle

先用时钟和固定诗句测试整条链路，等屏幕能按分钟更新，再接入自己的用量数据。

**1. 在电脑上持续生成图片。** 正放 Kindle 时用下面的命令。倒放时去掉 `--upright`。

```sh
python dashboard.py refresh --upright --watch
```

**2. 在另一个终端提供图片。** 进入同一项目目录，重新激活虚拟环境。把示例地址 `192.0.2.10` 换成电脑的局域网 IPv4 地址。

```sh
python dashboard.py serve --bind 192.0.2.10 --port 8080
```

**3. 设置设备端取图。** 先用同一 Wi-Fi 下的手机打开 `http://192.0.2.10:8080/dashboard.png`，记得替换地址。能看到时钟后，按[设备端说明](device/)填写电脑地址和端口，复制扩展，在 KUAL 中选择 **Start dashboard**。已有其他取图客户端也可以直接使用图片网址。让电脑保持唤醒，两个终端保持运行。

- **手机打不开**：检查电脑地址和防火墙。省略 `--bind` 时，服务只接受本机访问。
- **时间一直是 09:41**：检查服务是否还在读取演示图。实时图片是 `data/dashboard.png`。
- **手机刷新能看到新时间，Kindle 不更新**：检查设备端的定时任务、休眠策略和屏幕刷新。

图片服务没有身份验证，只在可信局域网中使用。能访问这个地址的人都能看到看板上的数据。

## 显示自己的 Codex 用量

在第一个终端按 Ctrl+C 停止时钟，再运行下面的命令。图片服务和 Kindle 地址不用改。

```sh
python dashboard.py refresh --upright --watch --quota --sessions "$HOME/.codex/sessions"
```

Windows PowerShell 下可将会话目录换成 `"$env:USERPROFILE\.codex\sessions"`。以下选项可以单独使用。

| 选项 | 屏幕上会出现什么 |
| --- | --- |
| `--quota` | Codex / Work 共享额度的**已用百分比**和重置倒计时。需要电脑上有可用且已登录的 Codex CLI。正常时每五分钟查询一次，失败时保留上次结果并延长重试间隔 |
| `--sessions 目录` | 本机今日、近五小时、近七天和累计 Token 用量。只统计指定目录中的 `.jsonl` 和 `.jsonl.zst`，不会汇总其他电脑或云端会话 |
| `--online-poem` | 从[今日诗词](https://github.com/xenv/gushici)获取诗句。请求失败时沿用缓存。不开启时显示王维《山居秋暝》 |

账户额度和本机用量分别计算。统计时会去除分支里重复的响应，缓存输入和推理输出也不会重复相加。时钟和日期按 UTC+8 计算。

## 改成自己的看板

建议先改 [`dashboard.py`](dashboard.py) 里的 `demo()`，用固定数据调布局。每次运行 `python dashboard.py demo`，都能在电脑上对比同一时刻的画面。

| 想改什么 | 从哪里开始 |
| --- | --- |
| 换屏幕尺寸 | [`render_gpt.py`](render_gpt.py) 的 `W`、`H`、`M` 和 `render()`。版面使用固定像素坐标，改分辨率时也要调整字号、纵坐标和测试里的尺寸断言 |
| 换字体或诗句 | [`fonts.py`](fonts.py) 的 `font()` 和 [`dashboard.py`](dashboard.py) 的 `DEFAULT_POEM` |
| 换时区或统计周期 | [`codex_usage_stats.py`](codex_usage_stats.py) 的 `TZ` 和 `aggregate()` |
| 换数据源 | [`dashboard.py`](dashboard.py) 的 `refresh()` 组装数据，[`render_gpt.py`](render_gpt.py) 的 `render()` 负责绘图。保留 PNG 路径，就能继续用原来的取图客户端 |

改完后用合成数据跑测试。测试覆盖用量计算、图片方向、诗句缓存和本机 HTTP 取图，不需要连接 Kindle。

```sh
python -m unittest test_gpt_dashboard test_public_dashboard test_device
```

[MIT License](LICENSE) · [第三方依赖](THIRD_PARTY_NOTICES.md)
