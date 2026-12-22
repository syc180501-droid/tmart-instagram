"""
사진 준비: 1080x1080 정사각형 + 배경색 교체 + JPEG 저장
사용법: python tools/prepare_image.py 원본 결과.jpg [색상코드]
색상코드를 안 주면 palette.json 로테이션 순서대로 쓰고 다음 색으로 넘깁니다.
"""
import json, sys
from pathlib import Path
import numpy as np, cv2

PALETTE = Path(__file__).with_name("palette.json")
SIZE = 1080


def hex_to_bgr(h):
    h = h.lstrip("#")
    return np.array([int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)], float)


def recolor(img, new_bgr, tol=18):
    h, w = img.shape[:2]
    bg = np.array([img[2, 2], img[2, w-3], img[h-3, 2], img[h-3, w-3]], float).mean(0)
    mask = np.zeros((h + 2, w + 2), np.uint8)
    for x, y in [(0, 0), (w-1, 0), (0, h-1), (w-1, h-1)]:
        cv2.floodFill(img.copy(), mask, (x, y), 0, (tol,)*3, (tol,)*3,
                      cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8) | 8)
    m = cv2.GaussianBlur(mask[1:-1, 1:-1].astype(np.float32) / 255, (3, 3), 0)[..., None]
    ratio = (img.astype(float).mean(2, keepdims=True) / max(bg.mean(), 1)).clip(0, 1.2)
    return (img * (1 - m) + (new_bgr * ratio).clip(0, 255) * m).astype(np.uint8), float(m.mean())


def to_square(img):
    h, w = img.shape[:2]
    if h == w:
        return cv2.resize(img, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    s = max(h, w)
    bg = np.array([img[2, 2], img[2, w-3], img[h-3, 2], img[h-3, w-3]], float).mean(0)
    canvas = np.full((s, s, 3), bg, np.uint8)
    canvas[(s-h)//2:(s-h)//2+h, (s-w)//2:(s-w)//2+w] = img
    return cv2.resize(canvas, (SIZE, SIZE), interpolation=cv2.INTER_AREA)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    pal = json.loads(PALETTE.read_text(encoding="utf-8"))
    if len(sys.argv) > 3:
        color = "#" + sys.argv[3].lstrip("#").upper()
        if color in pal["colors"]:
            pal["next_index"] = (pal["colors"].index(color) + 1) % len(pal["colors"])
    else:
        color = pal["colors"][pal["next_index"]]
        pal["next_index"] = (pal["next_index"] + 1) % len(pal["colors"])
    img = cv2.imread(src, cv2.IMREAD_COLOR)
    img = to_square(img)
    img, area = recolor(img, hex_to_bgr(color))
    cv2.imwrite(dst, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    PALETTE.write_text(json.dumps(pal, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"배경색 {color} 적용 (배경 {area*100:.0f}%), 다음 색: {pal['colors'][pal['next_index']]}")


if __name__ == "__main__":
    main()
