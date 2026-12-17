# 第三方依赖

- 用 [Pillow](https://github.com/python-pillow/Pillow) 绘制看板，输出灰度 PNG。
- 开启 `--quota` 后，通过 [Codex CLI](https://github.com/openai/codex) 读取额度。开启 `--online-poem` 后，从[今日诗词](https://github.com/xenv/gushici)获取诗句。

以上项目沿用各自的许可条款。

## Kindle 扩展

早期的定时取图参考了 peterson 的 [Online Screensaver](https://www.mobileread.com/forums/showthread.php?t=236104) 和 alextrical 的 [Paperwhite 分支](https://github.com/alextrical/KindleOnlineScreensaver/commit/56970d3150ad7d6e90ff1add1a154305963b7579)。本仓库保留该分支的[版权声明和 MIT 许可全文](device/LICENSE-online-screensaver.txt)。

[设备端](device/)使用 KUAL 菜单和 Kindle 系统自带的显示、电源管理命令。仓库没有分发 KUAL、系统二进制、固件或越狱工具。
