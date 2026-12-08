#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""image_prompt.py — 从工单批次生成 ImageGen 提示词 + 逐格标签（contact sheet 核对用）。

用法：
  python3 tools/image_prompt.py /tmp/jle-work-A.json --out /tmp/jle-prompts-A
产出 /tmp/jle-prompts-A/batch-000.prompt.txt、batch-000.labels.json …
提示词要求 3×3 九宫格、每格一景、禁止任何文字/数字/水印，风格沿用已落地图的水彩旧书细线风。
"""
import os, sys, json, argparse

STYLE = (
    "ART STYLE (strict, consistent across all nine cells): Warm Vintage Line-and-Wash — "
    "delicate fine ink outlines, soft watercolor washes, warm vintage storybook paper texture, "
    "quiet gentle characters, warm everyday life atmosphere, plenty of negative space, "
    "no dense hatching, bright but not harsh colors, suitable for ages 3-9. "
    "Keep the same character designs and palette in every cell."
)
HEAD = (
    "Create ONE image that is a clean 3x3 grid of nine separate, equally-sized square illustrations, "
    "arranged in reading order (top-left to bottom-right, row by row). "
    "All nine cells must be filled, each cell a complete standalone scene, "
    "with no gaps, no dividers, no borders, no numbers, no captions, no speech bubbles, "
    "and NO text or letters anywhere in the image.\n\n"
    "Each cell illustrates exactly one of these nine short English lines for a young child:\n"
)
TAIL = (
    "\n\nPOSITION MAP (mandatory — each cell MUST show exactly its listed item):\n"
    "  top-left=1 | top-center=2 | top-right=3\n"
    "  middle-left=4 | middle-center=5 | middle-right=6\n"
    "  bottom-left=7 | bottom-center=8 | bottom-right=9\n\n"
    "CRITICAL REQUIREMENTS:\n"
    "- Exactly 9 distinct scenes, one per cell, in the exact POSITION MAP order above.\n"
    "- Do NOT swap, shift, repeat or merge items. Item 5 must be cell 5, item 6 cell 6, etc.\n"
    "- NO text, NO letters, NO numbers, NO labels, NO watermarks anywhere.\n"
    "- Draw the action/meaning so a child can understand the line without reading.\n"
    "- " + STYLE + "\n"
)


def build_prompt(items):
    lines = []
    for i, it in enumerate(items):
        t = it.get('text', '')
        zh = it.get('zh', '')
        sc = it.get('scene', '')
        line = '%d. "%s"' % (i + 1, t)
        if zh:
            line += ' (%s)' % zh
        if sc:
            line += ' [%s]' % sc
        lines.append(line)
    return HEAD + '\n'.join(lines) + TAIL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('worklist')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    d = json.load(open(a.worklist, encoding='utf-8'))
    os.makedirs(a.out, exist_ok=True)
    for i, b in enumerate(d['batches']):
        items = b['items']
        open(os.path.join(a.out, 'batch-%03d.prompt.txt' % i), 'w', encoding='utf-8').write(build_prompt(items))
        labels = ['%d %s' % (k + 1, x.get('text', '')) for k, x in enumerate(items)]
        json.dump(labels, open(os.path.join(a.out, 'batch-%03d.labels.json' % i), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        json.dump(items, open(os.path.join(a.out, 'batch-%03d.items.json' % i), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    print('生成 %d 组提示词到 %s' % (len(d['batches']), a.out))


if __name__ == '__main__':
    main()
