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
FILL = 0.87   # 옷이 차지하는 비율 (긴 쪽 기준, 위아래 여백 약 6.5%씩)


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
    out = (img * (1 - m) + (new_bgr * ratio).clip(0, 255) * m).astype(np.uint8)
    return out, m[..., 0]


def fit_center(img, bg_mask, new_bgr):
    """옷 영역만 잘라서 1080 캔버스 가운데에 FILL 비율로 배치"""
    ys, xs = np.where(bg_mask < 0.5)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = img[y0:y1, x0:x1]
    ch, cw = crop.shape[:2]
    scale = min(SIZE * FILL / ch, SIZE * FILL / cw)
    nh, nw = round(ch * scale), round(cw * scale)
    crop = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    canvas = np.full((SIZE, SIZE, 3), new_bgr, np.uint8)
    oy, ox = (SIZE - nh) // 2, (SIZE - nw) // 2
    canvas[oy:oy+nh, ox:ox+nw] = crop
    return canvas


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
    new = hex_to_bgr(color)
    img, bg_mask = recolor(img, new)
    area = 1 - float(bg_mask.mean())
    img = fit_center(img, bg_mask, new)
    cv2.imwrite(dst, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    PALETTE.write_text(json.dumps(pal, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"배경색 {color} 적용 (원본에서 옷 영역 {area*100:.0f}%), 다음 색: {pal['colors'][pal['next_index']]}")


if __name__ == "__main__":
    main()
