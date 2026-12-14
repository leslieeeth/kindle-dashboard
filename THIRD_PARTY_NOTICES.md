# 第三方来源与致谢

## 公开版运行依赖

| 项目及作者 | 使用位置 | 许可证或版权声明 |
| --- | --- | --- |
| [Python](https://www.python.org/)（Python Software Foundation 及贡献者） | Python 3.14 标准库处理 HTTP、JSON 和进程通信，[`compression.zstd`](https://docs.python.org/3.14/library/compression.zstd.html) 读取压缩会话 | [PSF License Agreement 及历史许可](https://docs.python.org/3/license.html) |
| [Pillow](https://github.com/python-pillow/Pillow)（Jeffrey ‘Alex’ Clark 及贡献者，继承 Fredrik Lundh 与 Secret Labs AB 的 PIL） | 通过 `pip` 安装，用于排版、栅格化与 PNG 验证 | MIT-CMU，版权和许可正文见 [Pillow LICENSE](https://github.com/python-pillow/Pillow/blob/12.3.0/LICENSE) |
| [Noto Serif SC](https://github.com/google/fonts/tree/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/notoserifsc)（Google / Noto 项目） | 中文正文和 Georgia 缺失时的西文替代。`fonts` 命令从 Google Fonts 下载未修改的可变字体 | Copyright 2012 Google Inc. All Rights Reserved. [SIL Open Font License 1.1](https://github.com/google/fonts/blob/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/notoserifsc/OFL.txt) |
| [Source Han Serif SC Heavy（思源宋体）](https://github.com/adobe-fonts/source-han-serif/releases/tag/2.003R)（Adobe 与贡献者） | 中文粗体小标题。`fonts` 命令下载 Adobe 发布的未修改字体 | Copyright 2017–2022 Adobe，保留字型名 `Source`。[SIL Open Font License 1.1](https://github.com/adobe-fonts/source-han-serif/blob/2.003R/LICENSE.txt) |
| [Georgia / Georgia Bold](https://learn.microsoft.com/en-us/typography/font-list/georgia)（Matthew Carter 设计，Microsoft） | 有系统字体时使用，用于时钟、西文标题和指标。随附示例为栅格 PNG | 专有字体，字体文件由用户的系统提供。[Microsoft 字体分发说明](https://learn.microsoft.com/en-us/typography/fonts/font-faq) |
| [Codex CLI / App Server](https://github.com/openai/codex)（OpenAI 及贡献者） | 可选。仅 `refresh --quota` 通过标准输入输出请求 `account/rateLimits/read`。请求、响应转换及重试逻辑由本项目编写 | 上游 CLI 使用 [Apache-2.0](https://github.com/openai/codex/blob/main/LICENSE)，账户连接使用已登录的 CLI |
| [一言·古诗词 API / 今日诗词](https://github.com/xenv/gushici)（xenv、今日诗词团队） | 可选。仅 `--online-poem` 请求 v1 接口，本项目实现取句、格式转换与缓存。默认示例直接采用唐代王维《山居秋暝》中的原文 | [旧版服务端源码 GPL-3.0](https://github.com/xenv/gushici/blob/master/LICENSE.txt)，公开版通过 HTTP 调用，未复制服务端源码或语料。如果使用新版接口，请参照[今日诗词接口文档](https://www.jinrishici.com/doc/) |

## 设备端的历史改编

早期设备端采用 **Online Screensaver**。感谢原作者 **peterson**，以及 **alextrical** 维护的 Paperwhite 1/2/3 分支。历史归档对应上游提交 `56970d3`。该分支标注 **MIT License，Copyright (c) 2024 Nico Kuhn**。覆盖上游代码及其重大部分的副本应保留版权和完整许可通知。该分支的源码及本项目的历史改编均未随本版发布。[peterson 原帖](https://www.mobileread.com/forums/showthread.php?t=236104) · [归档对应提交](https://github.com/alextrical/KindleOnlineScreensaver/commit/56970d3150ad7d6e90ff1add1a154305963b7579) · [完整 MIT 许可](https://github.com/alextrical/KindleOnlineScreensaver/blob/56970d3150ad7d6e90ff1add1a154305963b7579/LICENSE)

- 上游提供了定时下载 PNG、网络与唤醒调度、屏保更新脚本和 KUAL 菜单。本项目早期在其基础上调整了 BusyBox shell 兼容、超时、诊断日志、常亮和 `eips` 重绘，并为本地数据源编写了主机端渲染。
- 后续历史设备端版本使用自有的取图循环、维护菜单和帧提交机制，加入进程状态跟踪、帧验证与故障恢复。本版提供的 Python 服务负责生成并交付图片，设备端定时程序由读者已有的客户端承担。
- alextrical 分支也鸣谢 D. Krannich 的 Paperwhite 3 实践、64bits 的 Little-Langtale 及 Nico Kuhn（Kuhno92）的 PW2 分支。PW2 仓库标注 MIT。前两者的独立分发许可未核实，仅作间接参考。分支还将 Matthew Petroff 的 Kindle Weather Display 列为取图应用示例，并把 NiLuJe 的 `linkss` 列为原扩展的依赖。公开版没有采用这些项目的代码或素材。[上游鸣谢](https://github.com/alextrical/KindleOnlineScreensaver) · [D. Krannich](https://blog.krannich.de/fhem-status-auf-kindle-paperwhite-3/) · [Little-Langtale](https://github.com/64bits/Little-Langtale) · [PW2 分支](https://github.com/Kuhno92/onlinescreensaverPW2) · [Kindle Weather Display](https://github.com/mpetroff/kindle-weather-display) · [NiLuJe 快照索引](https://www.mobileread.com/forums/showthread.php?t=225030)

## 历史设备工具

这些来源用于说明原型的设备准备、维护或试验。公开版只交付主机端代码和合成预览，表内工具、二进制、固件及相关补丁未收录。

| 工具及作者 | 历史用途及本项目改动 | 许可情况 |
| --- | --- | --- |
| [AdBreak](https://github.com/KindleModding/AdBreak)（hhhhhhhhh，KindleModding；指南由 Penguins184 编写，上游鸣谢 Chris Evans） | 历史设备准备，项目曾写本地辅助脚本，未修改上游本体 | 上游仓库及已归档发行包未找到明确许可 |
| [SpringBreak](https://github.com/KindleModding/SpringBreak)（Penguins184；感谢 hhhhhhhhh、Hackerdude、Scam.net 等贡献者） | 历史目录保存了备选设备准备工具，缺少实际采用记录 | 仓库及已归档发行包未找到明确许可。[上游致谢](https://kindlemodding.org/jailbreaking/SpringBreak/) |
| [Universal Hotfix](https://github.com/KindleModding/Hotfix)（ThatHackerDudeFromCyberspace / KindleModding，基于 NiLuJe 的 K5 Hotfix） | 历史设备准备，使用上游二进制；项目曾有本地部署辅助脚本 | 上游仓库标注 [GPL-3.0](https://github.com/KindleModding/Hotfix/blob/rewrite-lite/LICENSE)，历史二进制的精确版本未核实 |
| [PEKI](https://github.com/KindleTweaks/PEKI)（Penguins184 编写脚本，Twobob 提供 KUAL Booklet，Dammit Jeff 设计图标） | 历史设备端安装或启动 KUAL。项目制作了自身的 KUAL 菜单与入口 | [CC BY-NC-SA 4.0](https://github.com/KindleTweaks/PEKI/blob/master/LICENSE)，上游另列 Booklet 来源 |
| [KUAL](https://www.mobileread.com/forums/showthread.php?t=203326)（ixtab、twobob、stepk、NiLuJe 等） | 历史设备端菜单宿主，项目提供菜单扩展和维护入口 | PEKI 所附 Booklet 的精确构建及独立许可未核实。[Booklet 相关源码](https://github.com/coplate/KUAL_Booklet) |
| [MobileRead Package Installer（MRPI）](https://www.mobileread.com/forums/showthread.php?t=251143)（NiLuJe）与 [KindleTool](https://github.com/NiLuJe/KindleTool)（NiLuJe 及贡献者） | 历史归档含 MRPI 及其内置的 KindleTool，用于设备扩展包；未发现本项目修改上游实现 | KindleTool 上游标注 GPL-3.0；MRPI 整个归档的许可未独立核实。[MRPI 快照索引](https://www.mobileread.com/forums/showthread.php?t=225030) |
| [USBNetwork](https://www.mobileread.com/forums/showthread.php?t=225030)（NiLuJe）与 [USBNetLite 1.0.M](https://github.com/notmarek/kindle-usbnetlite/releases/tag/1.0.M)（Marek Veselý） | 历史设备维护和网络连接。项目曾配置设备连接，未发现修改上游实现 | USBNetLite 发行页标注 1.0.M，未核实历史安装包的精确许可。[社区致谢](https://mip-wiki.pages.dev/database/usbnet/) |
| [Rename OTA Binaries](https://www.mobileread.com/forums/showthread.php?t=327879) | 历史维护手册提及的外部扩展。无随附归档或本项目改动证据 | 确切版本、作者及许可未核实 |
| [Kindle 固件](https://digprjsurvey.amazon.com/csad/help/node/GKMQC26VQQMM8XSW?theme=light)（Amazon）及其 `eips` / `lipc` 命令 | 历史固件存档及设备端绘图、电源管理调用 | 固件及随附组件以 Amazon 原始分发条款为准 |
