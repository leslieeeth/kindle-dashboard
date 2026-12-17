# Kindle Dashboard 的第三方依赖与致谢

## 电脑端

- [Pillow](https://github.com/python-pillow/Pillow) 将时钟、用量和诗句绘制成灰度 PNG。[requirements.txt](requirements.txt) 指定了适用版本。
- [字体安装脚本](fonts.py) 从上游下载并校验 [Noto Serif SC](https://github.com/google/fonts/tree/main/ofl/notoserifsc) 和 [思源宋体](https://github.com/adobe-fonts/source-han-serif)。英文和数字优先使用电脑上已有的 Georgia，缺少时使用 Noto Serif SC。仓库不附带字体文件。
- 开启 `--quota` 时，看板通过本机的 [Codex CLI](https://github.com/openai/codex) 查询账户额度。开启 `--online-poem` 时，诗句由[今日诗词](https://github.com/xenv/gushici)提供。

## Kindle 端

[看板扩展](device/kindle-dashboard/) 由 Kindle 上的第三方程序启动器 KUAL 打开，调用设备自带的显示和电源管理命令。KUAL 需单独安装。

早期的定时取图功能参考了 peterson 的 [Online Screensaver](https://www.mobileread.com/forums/showthread.php?t=236104) 和 alextrical 维护的 [Paperwhite 分支](https://github.com/alextrical/KindleOnlineScreensaver/commit/56970d3150ad7d6e90ff1add1a154305963b7579)。该分支的[版权声明和 MIT 许可全文](device/LICENSE-online-screensaver.txt)随仓库保留。
