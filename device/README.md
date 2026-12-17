# 在 Kindle 上显示看板

这是一套给 Kindle Paperwhite 4 使用的 KUAL 扩展。它每轮下载一张灰度 PNG，图片相同时跳过刷新。显示第 10、20、30… 张新图时执行一次全刷。

**适用范围**　设备已经能运行 KUAL，并且有 `wget`、`eips`、`lipc-get-prop` 和 `lipc-set-prop`。本目录只提供扩展源码，不含越狱工具、固件或 KUAL 本体。公开版通过了模拟测试，尚未在真机上验证。

如果设备还没越狱，请先查看[Kindle Modding 社区越狱指南（英文）](https://kindlemodding.org/jailbreaking/)，确认机型和固件是否支持。能打开 KUAL 后，再按下面的步骤安装看板。

## 第一次运行

1. 在电脑上按[主说明](../README.md#接到-kindle)启动图片生成器和 HTTP 服务。先用同一 Wi-Fi 下的手机确认能看到时钟。只在可信局域网里使用，HTTP 图片没有加密或访问控制。
2. 把 [server.example.txt](kindle-dashboard/server.example.txt) 在原文件夹内复制为 `server.txt`。把示例 `192.0.2.10:8080` 换成电脑的 IPv4 地址和端口，只写一行。不要加协议或路径，扩展会自动请求 `/dashboard.png`。示例地址不能直接运行，Git 默认忽略你的 `server.txt`。
3. 通过 USB 把整个 [kindle-dashboard](kindle-dashboard/) 文件夹复制到 Kindle 根目录的 `extensions` 下。检查 `extensions/kindle-dashboard/menu.json` 是否存在。若已有同名目录，请先备份，避免覆盖自己的设置。
4. 安全弹出 Kindle，拔掉 USB 数据线，连接同一 Wi-Fi。在 KUAL 中选择 **Kindle Dashboard → Start dashboard**。让电脑保持唤醒，观察看板上的分钟是否变化。

如果第一次取图或显示失败，程序会退出。检查地址和服务后重新启动。首次显示成功后，程序会尝试暂时阻止自动屏保，耗电会增加。后续网络故障会保留上次成功显示的画面，约 60 秒后重试。

## 查看状态、停止和卸载

- **Status** 检查进程是否还在运行。画面是否跟上电脑，请对照时钟。查看状态后会请求重绘。
- **Stop dashboard** 结束本次刷新，正常退出时尝试恢复由它改动的屏保设置。确认停止后再接入 USB 修改配置或删除 `extensions/kindle-dashboard`。修改地址后重新启动才会生效。
- 若提示锁未核实，请勿强行删锁或反复启动。进程身份由启动标识和进程启动时间共同核实。旧版 KindleDash 安装与本扩展不应同时运行。

## 开发和排查

[bin/refresh.sh](kindle-dashboard/bin/refresh.sh) 只接受 1072 × 1448 的 8 位、非隔行灰度 PNG，最大 3 MiB。它检查文件大小、签名、图像头和结束块，不做完整解码或 CRC 检查。更换屏幕规格时，请同时调整电脑端布局和 [valid_png](kindle-dashboard/bin/runtime.sh) 中的校验。

扩展从 v6.1 的取图循环和进程管理脚本整理而来。运行中的脚本、图片、锁和轮换日志位于设备的 `/tmp/kdash-public`。不安装开机任务，不写系统分区，不修改前光或网络设置。设备已有终端时，可在扩展目录运行 `/bin/sh bin/status.sh`，或查看 `/tmp/kdash-public/dashboard.log`。请勿公开真实配置、日志或含个人数据的看板截图。

在 macOS 或 Linux 上从仓库根目录运行 `python3 -m unittest test_device`。测试使用临时目录、示例图片和模拟设备命令，不连接 Kindle。
