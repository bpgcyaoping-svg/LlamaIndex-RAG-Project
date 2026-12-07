"""把运行日志渲染成 PNG 截图（作业要求的“截图”）。

用法：
  python tools/render_screenshot.py <标题> <日志文件> <输出PNG>
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
BG = (17, 20, 26)
PANEL = (24, 28, 36)
FG = (220, 224, 232)
MUTED = (140, 150, 165)
ACCENT = (86, 182, 255)
GREEN = (126, 211, 137)
WIDTH = 1680
PAD = 48
LINE_H = 34
FONT_SIZE = 21


def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        if raw == "":
            lines.append("")
            continue
        current = ""
        for char in raw:
            if font.getlength(current + char) <= max_width:
                current += char
            else:
                lines.append(current)
                current = char
        lines.append(current)
    return lines


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: render_screenshot.py <title> <log> <out.png>")
    title, log_path, out_path = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    text = log_path.read_text(encoding="utf-8-sig", errors="replace")
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    title_font = ImageFont.truetype(FONT_PATH, 28)
    mono = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    lines = wrap(text, mono, WIDTH - PAD * 2)
    height = PAD * 2 + 70 + max(1, len(lines)) * LINE_H
    image = Image.new("RGB", (WIDTH, height), BG)
    draw = ImageDraw.Draw(image)

    # 顶部标题栏
    draw.rectangle([0, 0, WIDTH, 70], fill=PANEL)
    draw.rectangle([0, 68, WIDTH, 70], fill=ACCENT)
    draw.ellipse([24, 24, 44, 44], fill=(255, 95, 86))
    draw.ellipse([54, 24, 74, 44], fill=(255, 189, 46))
    draw.ellipse([84, 24, 104, 44], fill=(39, 201, 63))
    draw.text((PAD + 80, 20), title, font=title_font, fill=FG)

    y = 100
    for line in lines:
        color = FG
        stripped = line.strip()
        if stripped.startswith("===") or stripped.startswith("---"):
            color = ACCENT
        elif stripped.startswith("[完成]") or stripped.startswith("[保存路径]") or stripped.startswith("[索引文件]"):
            color = GREEN
        elif stripped.startswith("Warning:") or stripped.startswith("所在位置") or stripped.startswith("+"):
            color = MUTED
        draw.text((PAD, y), line, font=mono, fill=color)
        y += LINE_H

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path)
    print(f"saved {out_path} ({image.width}x{image.height})")


if __name__ == "__main__":
    main()
