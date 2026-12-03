#!/usr/bin/env python3
"""カードのイラストを準備する。

img/cards/<グループid>/<メンバー名>/ にある元の絵（png / webp / jpg）を、
カード用に小さくした WebP にして img/art/ に書き出し、
どの絵を使うかの一覧 img/art/art.js を作り直す。

使い方（Pillow が必要: pip install pillow）:
    python3 tools/art.py

元の絵は変更しない。img/art/ は毎回作り直す。
"""
import json
import shutil
import unicodedata
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'img' / 'cards'
OUT = ROOT / 'img' / 'art'
W, H = 720, 1008  # カードと同じ 5:7。拡大表示（スマホ3倍密度）でも足りる大きさ
EXT = {'.png', '.webp', '.jpg', '.jpeg'}
TOP = 0.22       # 頭のてっぺんの位置（高さに対する割合）
MAXSHIFT = 0.17  # ずらす量の上限。これ以上上げると下の切れ目がカードに見える


def nfc(s):
    # macOS のファイル名は濁点などが分解されている（NFD）ことがあるので、ゲーム内の表記（NFC）にそろえる
    return unicodedata.normalize('NFC', s)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    art = {}
    for g in sorted(p for p in SRC.iterdir() if p.is_dir()):
        for m in sorted(p for p in g.iterdir() if p.is_dir()):
            files = sorted(f for f in m.iterdir() if f.suffix.lower() in EXT)
            for f in files:
                im = Image.open(f).convert('RGBA')
                # 5:7 に合わせる（はみ出す分は上を残して下を切る）
                r = max(W / im.width, H / im.height)
                im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
                x = (im.width - W) // 2
                im = im.crop((x, 0, x + W, H))
                # 絵によって人物の高さがばらつくので、頭のてっぺん（不透明な部分の上端）が TOP の位置に来るよう上下にずらす
                bb = im.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox()
                if bb:
                    dy = max(-MAXSHIFT, min(MAXSHIFT, bb[1] / H - TOP))
                    c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    c.paste(im, (0, -round(dy * H)))
                    im = c
                dst = OUT / g.name / nfc(m.name) / (nfc(f.stem) + '.webp')
                dst.parent.mkdir(parents=True, exist_ok=True)
                im.save(dst, 'WEBP', quality=82, method=6)
                art.setdefault(f'{g.name}|{nfc(m.name)}', []).append(dst.relative_to(ROOT).as_posix())
                print(f'{f.relative_to(ROOT)} -> {dst.relative_to(ROOT)} ({dst.stat().st_size // 1024}KB)')
    js = '// tools/art.py が自動で作るファイル。手で書き換えない\nwindow.ART=' + json.dumps(art, ensure_ascii=False, indent=0) + ';\n'
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'art.js').write_text(js, encoding='utf-8')
    print(f'{sum(len(v) for v in art.values())}枚 / {len(art)}人 -> img/art/art.js')


if __name__ == '__main__':
    main()
