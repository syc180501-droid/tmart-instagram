"""
같은 사진이 이미 올라갔거나 대기 중인지 확인
사용법: python tools/check_duplicate.py 새사진 [새사진2 ...]
배경색·크기·여백이 달라도 옷 모양이 같으면 같은 사진으로 봅니다.
"""
import sys
from pathlib import Path
import numpy as np, cv2

sys.path.insert(0, str(Path(__file__).parent))
from prepare_image import recolor, fit_center  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WHITE = np.array([255, 255, 255], float)
SAME = 10      # 이 차이 이하면 같은 사진
SIMILAR = 22   # 이 차이 이하면 비슷한 사진 (확인 필요)


def fingerprint(path):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    img, mask = recolor(img, WHITE)
    img = fit_center(img, mask, WHITE)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (17, 16), interpolation=cv2.INTER_AREA)
    return (g[:, 1:] > g[:, :-1]).flatten()


def main():
    olds = []
    for base in ("posts", "queue"):
        for p in sorted((ROOT / base).glob("*/*.jpg")):
            olds.append((p, fingerprint(p)))
    for new in sys.argv[1:]:
        f = fingerprint(new)
        best = sorted(((int((f != h).sum()), p) for p, h in olds), key=lambda x: x[0])[:1]
        if best and best[0][0] <= SAME:
            print(f"SAME|{new}|{best[0][1].relative_to(ROOT)}|{best[0][0]}")
        elif best and best[0][0] <= SIMILAR:
            print(f"SIMILAR|{new}|{best[0][1].relative_to(ROOT)}|{best[0][0]}")
        else:
            print(f"NEW|{new}|{best[0][1].relative_to(ROOT) if best else '-'}|{best[0][0] if best else '-'}")


if __name__ == "__main__":
    main()
