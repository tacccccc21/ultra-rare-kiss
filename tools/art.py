#!/usr/bin/env python3
"""カードのイラストを準備する。

img/cards/<グループid>/<メンバー名>/ にある元の絵（png / webp / jpg）を、
カード用に小さくした WebP にして img/art/ に書き出し、
どの絵を使うかの一覧 img/art/art.js を作り直す。

使い方（Pillow と OpenCV が必要: pip install pillow "opencv-python-headless<4.11"）:
    python3 tools/art.py

顔の大きさと位置をそろえる：顔検出（OpenCV の YuNet、tools/face_detection_yunet_2023mar.onnx）で顔を見つけ、
顔の幅が FACE_W、顔の中心が (0.5, FACE_Y) に来るように拡大縮小・移動する。
顔が見つからないときは、頭のてっぺんを TOP の高さにそろえるだけにする。

元の絵は変更しない。img/art/ は毎回作り直す。
"""
import json
import shutil
import unicodedata
from pathlib import Path

from PIL import Image

try:
    import cv2
    import numpy as np
except ImportError:  # OpenCV がなければ、頭の高さをそろえるだけ
    cv2 = None

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'img' / 'cards'
OUT = ROOT / 'img' / 'art'
W, H = 720, 1008  # カードと同じ 5:7。拡大表示（スマホ3倍密度）でも足りる大きさ
EXT = {'.png', '.webp', '.jpg', '.jpeg'}
TOP = 0.22       # 頭のてっぺんの位置（高さに対する割合）
MAXSHIFT = 0.17  # ずらす量の上限。これ以上上げると下の切れ目がカードに見える
FACE_W = 0.25    # 顔の幅（カードの幅に対する割合）
FACE_Y = 0.42    # 顔の中心の高さ（高さに対する割合）
SCALE = (0.9, 1.25)  # 拡大縮小の範囲。小さくしすぎるとカードの下で絵の切れ目が見える
MODEL = Path(__file__).resolve().parent / 'face_detection_yunet_2023mar.onnx'


def face(im):
    """いちばん大きい顔の (中心x, 中心y, 幅) を返す。見つからなければ None"""
    if cv2 is None or not MODEL.exists():
        return None
    bgr = cv2.cvtColor(np.array(im.convert('RGB')), cv2.COLOR_RGB2BGR)
    d = cv2.FaceDetectorYN.create(str(MODEL), '', (bgr.shape[1], bgr.shape[0]), 0.6, 0.3, 5000)
    _, fs = d.detect(bgr)
    if fs is None:
        return None
    x, y, w, h = max(fs, key=lambda r: r[2] * r[3])[:4]
    return x + w / 2, y + h / 2, w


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
                fc = face(im)
                if fc:
                    # 顔の大きさと位置をそろえる
                    cx, cy, fw = fc
                    k = max(SCALE[0], min(SCALE[1], FACE_W * W / fw))
                    big = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
                    c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    c.paste(big, (round(W * .5 - cx * k), round(H * FACE_Y - cy * k)))
                    im = c
                    print(f'  顔 幅{fw / W:.3f} → ×{k:.2f}')
                # 顔が見つからないとき：頭のてっぺん（不透明な部分の上端）が TOP の位置に来るよう上下にずらす
                bb = None if fc else im.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox()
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
