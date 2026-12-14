"""Install and use the upstream Chinese font files without bundling them."""
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
from urllib.request import urlopen

from PIL import ImageFont

from codex_source import HERE

FONT_DIR = HERE / "fonts"
NOTO = "NotoSerifSC-VF.ttf"
SOURCE_HAN = "SourceHanSerifSC-Heavy.otf"
DOWNLOADS = {
    NOTO: (
        "https://raw.githubusercontent.com/google/fonts/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf",
        "050080d9255a86808f2945bffac582b31ef32bc36411ce29563b4961670c66f9",
    ),
    SOURCE_HAN: (
        "https://raw.githubusercontent.com/adobe-fonts/source-han-serif/2.003R/OTF/SimplifiedChinese/SourceHanSerifSC-Heavy.otf",
        "d033af54f96530476faed924ab5d5e9e6ef0833495670fd57bab9a7758398048",
    ),
}


def install_fonts():
    FONT_DIR.mkdir(exist_ok=True)
    for name, (url, digest) in DOWNLOADS.items():
        path = FONT_DIR / name
        if path.exists() and sha256(path.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(url, timeout=30) as response:
            data = response.read(32 * 1024 * 1024)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"字体 SHA-256 校验失败：{name}")
        temp = path.with_name(f"{name}.{os.getpid()}.tmp")
        try:
            temp.write_bytes(data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


@lru_cache(maxsize=256)
def font(size, chinese=False, bold=False):
    if not chinese:
        candidates = [FONT_DIR / ("georgiab.ttf" if bold else "georgia.ttf")]
        if os.name == "nt":
            candidates.append(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / candidates[0].name)
        else:
            name = "Georgia Bold.ttf" if bold else "Georgia.ttf"
            candidates.append(Path("/System/Library/Fonts/Supplemental") / name)
        for path in candidates:
            if path.is_file():
                return ImageFont.truetype(path, size)
    path = FONT_DIR / (SOURCE_HAN if chinese and bold else NOTO)
    if not path.is_file():
        raise FileNotFoundError("请先运行 python dashboard.py fonts 安装字体")
    face = ImageFont.truetype(path, size)
    if path.name == NOTO:
        face.set_variation_by_axes([700 if bold else 400])
    return face
