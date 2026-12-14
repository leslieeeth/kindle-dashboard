"""Render the grayscale 1072×1448 Kindle Paperwhite 4 dashboard."""
from datetime import datetime
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw
from codex_usage_stats import TZ
from fonts import font

W, H, M = 1072, 1448, 60
BLACK, INK, LINE, TRACK, WHITE = 0, 45, 190, 215, 255


def width(draw, text, face):
    return draw.textlength(text, font=face)


def fit(draw, text, size, max_width, chinese=True, bold=False):
    while size > 20:
        face = font(size, chinese, bold)
        if width(draw, text, face) <= max_width:
            return face
        size -= 1
    return font(size, chinese, bold)


def right(draw, x, y, text, face, fill=INK):
    draw.text((x - width(draw, text, face), y), text, font=face, fill=fill)


def center(draw, x, y, text, face, fill=BLACK):
    draw.text((x - width(draw, text, face) / 2, y), text, font=face, fill=fill)


def fmt_tok(value):
    if value is None:
        return "—"
    value = int(value)
    for scale, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if value >= scale:
            return f"{value / scale:.1f}{suffix}"
    return str(value)


def parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(TZ)
    except (ValueError, TypeError, AttributeError):
        return None


def freshness(data, now, max_age=900):
    stamp = parse_time(data.get("fetched_at") or data.get("generated_at"))
    return stamp is not None and 0 <= (now - stamp).total_seconds() < max_age


def countdown(value, now):
    stamp = parse_time(value)
    if stamp is None:
        return ""
    seconds = int((stamp - now).total_seconds())
    if seconds <= 0:
        return "等待额度同步"
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes = seconds // 60
    if days:
        return f"{days} 天 {hours} 小时后重置"
    if hours:
        return f"{hours} 小时 {minutes} 分后重置"
    return f"{minutes} 分钟后重置"


def window_label(minutes):
    if minutes == 10080:
        return "周额度"
    if isinstance(minutes, (int, float)) and minutes > 0:
        if minutes % 1440 == 0:
            return f"{minutes / 1440:g} 天额度"
        if minutes % 60 == 0:
            return f"{minutes / 60:g} 小时额度"
        return f"{minutes:g} 分钟额度"
    return "用量额度"


def draw_quota(draw, y, row, fresh, now, multiple_buckets=False):
    label = window_label(row.get("window_minutes"))
    if multiple_buckets:
        label = f"{row.get('name') or row.get('bucket')} · {label}"
    draw.text((M, y), label, font=fit(draw, label, 46, 740), fill=BLACK)
    percent = row.get("percent")
    valid = isinstance(percent, (int, float)) and math.isfinite(percent)
    text = f"{max(0, min(100, percent)):.0f}%" if valid else "—"
    right(draw, W-M, y-10, text, font(66, bold=True), BLACK)
    by, bh, barw = y + 64, 30, W - 2*M
    draw.rounded_rectangle((M, by, W-M, by+bh), radius=15, fill=TRACK)
    if valid and percent > 0:
        filled = max(bh, int(barw * max(0, min(100, percent)) / 100))
        draw.rounded_rectangle((M, by, M+filled, by+bh), radius=15, fill=BLACK)
    sub = countdown(row.get("resets_at"), now) if fresh else "保留上次数据"
    if sub:
        draw.text((M, by+bh+8), sub, font=font(36, True), fill=INK)


def render(quota, usage, poem, now, output, rotate=True, demo=False):
    if quota.get("provider") != "codex":
        quota = {}
    if usage.get("provider") != "codex":
        usage = {}
    img = Image.new("L", (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    center(draw, W/2, -8, now.strftime("%H:%M"), font(228))
    weekday = "一二三四五六日"[now.weekday()]
    center(draw, W/2, 234, f"{now.year} 年 {now.month} 月 {now.day} 日    星期{weekday}", font(40, True), INK)
    draw.rectangle((M, 306, W-M, 310), fill=BLACK)

    draw.text((M, 348), "Codex / Work", font=font(48, bold=True), fill=BLACK)
    fresh = freshness(quota, now)
    stamp = parse_time(quota.get("fetched_at"))
    if demo:
        status = "示例数据"
    elif fresh:
        status = f"{stamp:%H:%M} 同步"
    else:
        status = "同步中断" if stamp else "等待同步"
    right(draw, W-M, 361, status, font(36, True))

    rows = [row for row in quota.get("limits", []) if isinstance(row, dict)]
    pages = max(1, math.ceil(len(rows)/2))
    page = (int(now.timestamp()) // 60) % pages
    visible = rows[page*2:(page+1)*2]
    multiple = len({row.get("bucket") for row in rows}) > 1
    y = 430
    if visible:
        for row in visible:
            draw_quota(draw, y, row, fresh, now, multiple)
            y += 154
    else:
        draw.text((M, y+12), "暂无可用的账户额度数据", font=font(38, True), fill=INK)
        y += 154
    note = "账户共享额度" if demo else "账户共享额度 · 每 5 分钟同步"
    if pages > 1:
        note += f" · {page+1}/{pages}"
    draw.text((M, y+8), note, font=fit(draw, note, 36, W-2*M), fill=INK)
    section_y = max(690, y+66)
    draw.line((M, section_y, W-M, section_y), fill=LINE, width=2)

    y = section_y + 28
    draw.text((M, y), "今日本机用量", font=font(44, True, True), fill=BLACK)
    right(draw, W-M, y+10, "Tokens", font(36))
    today = usage.get("today") or {}
    compact = section_y >= 760
    number = fmt_tok(today.get("tokens"))
    number_font = font(108 if compact else 148)
    number_y = y + 55
    draw.text((M-4, number_y), number, font=number_font, fill=BLACK)
    number_bottom = draw.textbbox((M-4, number_y), number, font=number_font)[3]
    y = number_bottom + (22 if compact else 34)
    details = [f"输入 {fmt_tok(today.get('input_tokens'))}",
               f"输出 {fmt_tok(today.get('output_tokens'))}",
               f"缓存 {fmt_tok(today.get('cached_input_tokens'))}"]
    detail_font = font(38, True)
    widths = [width(draw, text, detail_font) for text in details]
    gap = (W-2*M-sum(widths))/2
    x = M
    for text, text_width in zip(details, widths):
        draw.text((x, y), text, font=detail_font, fill=INK)
        x += text_width + gap
    detail_bottom = max(draw.textbbox((M, y), text, font=detail_font)[3] for text in details)
    y = detail_bottom + (22 if compact else 28)
    stats = [("近 5 小时", (usage.get("current_5h") or {}).get("tokens")),
             ("近 7 天", (usage.get("current_week") or {}).get("tokens")),
             ("日均 7d", int((usage.get("current_week") or {}).get("tokens", 0)/7) if usage else None),
             ("本机累计", (usage.get("totals") or {}).get("tokens"))]
    colw = (W-2*M)/4
    for index, (label, value) in enumerate(stats):
        x = M + index*colw
        if index:
            draw.line((x, y+6, x, y+102), fill=LINE, width=1)
        draw.text((x+14, y), label, font=font(35, True), fill=INK)
        value_text = fmt_tok(value)
        draw.text((x+14, y+48), value_text, font=fit(draw, value_text, 60, colw-28, chinese=False, bold=True), fill=BLACK)

    poem_rule_y = 1224 if compact else 1184
    draw.line((M, poem_rule_y, W-M, poem_rule_y), fill=LINE, width=2)
    content = (poem.get("content") or "").strip()
    if content:
        center(draw, W/2, poem_rule_y+36, content, fit(draw, content, 46, W-2*M))
        author, origin = poem.get("author") or "", poem.get("origin") or ""
        source = f"—— {author} 《{origin}》" if origin else f"—— {author}"
        center(draw, W/2, poem_rule_y+120, source, fit(draw, source, 36, W-2*M), INK)
    if rotate:
        img = img.rotate(180)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + f".{os.getpid()}.tmp")
    try:
        img.save(temp, format="PNG")
        # Decode the candidate fully before it can become the served image.
        with Image.open(temp) as candidate:
            candidate.load()
            if candidate.format != "PNG" or candidate.size != (W, H) or candidate.mode != "L":
                raise RuntimeError("unexpected_image_format")
        # Identical bytes are the same frame, not a freshly generated one.
        if not output.exists() or temp.read_bytes() != output.read_bytes():
            os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return str(output)
