#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_icons.py — 由 SVG 生 PNG（PIL 若有则用；否则退回简单纯色 PNG）
"""
import os, struct, zlib, base64
ROOT = "/home/huarun/brightstart-english/img"

def write_png_solid(path, size, rgb):
    """生成简单纯色 PNG（无依赖）"""
    w = h = size
    raw = b''
    r, g, b = rgb
    for y in range(h):
        raw += b'\x00' + bytes([r, g, b]) * w
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    sig = b'\x89PNG\r\n\x1a\n'
    ihdr = chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    idat = chunk(b'IDAT', zlib.compress(raw, 6))
    iend = chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(sig + ihdr + idat + iend)

def try_pil(path_out, size):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    img = Image.new('RGB', (size, size), (14, 124, 134))
    d = ImageDraw.Draw(img)
    d.ellipse([size*0.1, size*0.1, size*0.9, size*0.9], fill=(255, 209, 102))
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(size*0.5))
    except Exception:
        font = ImageFont.load_default()
    d.text((size/2, size/2), 'B', fill=(255,255,255), anchor='mm', font=font)
    img.save(path_out, 'PNG')
    return True

if __name__ == "__main__":
    for sz in (192, 512):
        p = os.path.join(ROOT, f"icon-{sz}.png")
        if not try_pil(p, sz):
            write_png_solid(p, sz, (14, 124, 134))
        print(f"generated {p} ({os.path.getsize(p)} bytes)")
