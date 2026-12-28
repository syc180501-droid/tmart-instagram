"""
posts/ 폴더에 새로 올라온 게시물을 인스타그램에 자동으로 올리는 스크립트.

게시물 폴더 하나 = 인스타 글 하나
  posts/2026-12-21-신상품/
    1.jpg, 2.jpg ...   (JPEG, 8MB 이하, 여러 장이면 순서대로 캐러셀)
    caption.txt        (인스타 본문 + 해시태그)

queue/ 폴더(예약 대기열)는 평일 오후 5시에 이름 순서대로 1개씩 게시합니다.
    post_at.txt        (선택) 특정 날짜 "2026-12-24" — 그날이 될 때까지 대기

이미 올린 폴더는 posted.json 에 기록해서 두 번 올리지 않습니다.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"   # 바로 게시
QUEUE_DIR = ROOT / "queue"   # 평일 오후 5시에 1개씩 게시
POSTED_FILE = ROOT / "posted.json"

API_HOST = os.environ.get("IG_API_HOST") or "graph.facebook.com"
API_VERSION = os.environ.get("IG_API_VERSION") or "v27.0"
IG_USER_ID = os.environ["IG_USER_ID"]
TOKEN = os.environ["IG_ACCESS_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]          # 예: syc180501-droid/tmart-instagram
SHA = os.environ["GITHUB_SHA"]                  # 방금 올린 커밋 (사진 주소 고정용)
DRY_RUN = os.environ.get("DRY_RUN") == "1"


def api(method, path, params=None):
    params = dict(params or {})
    params["access_token"] = TOKEN
    url = f"https://{API_HOST}/{API_VERSION}/{path}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"인스타 API 오류 ({e.code}): {e.read().decode(errors='ignore')}")


def wait_ready(container_id):
    for _ in range(30):
        status = api("GET", container_id, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status == "ERROR":
            raise RuntimeError(f"사진 처리 실패: {container_id}")
        time.sleep(5)
    raise RuntimeError("사진 처리가 너무 오래 걸립니다")


def image_url(path):
    rel = path.relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{urllib.parse.quote(rel)}"


def publish(folder):
    images = sorted(
        [p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg")],
        key=lambda p: p.name,
    )
    caption_file = folder / "caption.txt"
    if not images:
        raise RuntimeError(f"{folder.name}: JPEG 사진이 없습니다")
    if len(images) > 10:
        raise RuntimeError(f"{folder.name}: 사진은 최대 10장까지 가능합니다")
    for img in images:
        if img.stat().st_size > 8 * 1024 * 1024:
            raise RuntimeError(f"{img.name}: 8MB를 넘습니다")
    caption = caption_file.read_text(encoding="utf-8").strip() if caption_file.exists() else ""

    print(f"▶ {folder.name}: 사진 {len(images)}장")
    if DRY_RUN:
        for img in images:
            print("   ", image_url(img))
        return "dry-run"

    if len(images) == 1:
        c = api("POST", f"{IG_USER_ID}/media", {"image_url": image_url(images[0]), "caption": caption})
        container = c["id"]
    else:
        children = []
        for img in images:
            c = api("POST", f"{IG_USER_ID}/media", {"image_url": image_url(img), "is_carousel_item": "true"})
            wait_ready(c["id"])
            children.append(c["id"])
        c = api("POST", f"{IG_USER_ID}/media", {
            "media_type": "CAROUSEL", "children": ",".join(children), "caption": caption,
        })
        container = c["id"]

    wait_ready(container)
    result = api("POST", f"{IG_USER_ID}/media_publish", {"creation_id": container})
    print(f"   ✅ 게시 완료 (media id {result['id']})")
    return result["id"]


def main():
    if os.environ.get("CHECK_ONLY") == "1":
        info = api("GET", IG_USER_ID, {"fields": "username"})
        print(f"✅ 연결 확인: @{info.get('username')} 계정에 올릴 준비가 됐습니다.")
        return
    posted = json.loads(POSTED_FILE.read_text(encoding="utf-8")) if POSTED_FILE.exists() else {}
    now = datetime.now(KST)
    scheduled_run = os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("QUEUE_RUN") == "1"
    today = now.strftime("%Y-%m-%d")

    def pending(base):
        return [p for p in sorted(base.iterdir()) if p.is_dir() and p.name not in posted] if base.exists() else []

    if scheduled_run:
        # 평일 오후 5시 실행: 대기열(queue/)에서 순서대로 딱 1개만 게시
        # (GitHub 타이머가 늦을 수 있어 여러 번 실행 → 오늘 이미 올렸으면 건너뜀)
        # GitHub 타이머가 몇 시간씩 늦게 돌 때가 있음 → 오후 4시 반~7시 사이에만 게시
        if not ("16:30" <= now.strftime("%H:%M") <= "19:00") and os.environ.get("QUEUE_RUN") != "1":
            print(f"지금은 {now:%H:%M} — 게시 시간대(16:30~19:00)가 아니라 건너뜁니다.")
            return
        if any(v.get("date") == today for v in posted.values()):
            print("오늘은 이미 게시물을 올렸습니다 (하루 1개).")
            return
        new = []
        for f in pending(QUEUE_DIR):
            when_file = f / "post_at.txt"
            if when_file.exists():
                when = datetime.strptime(when_file.read_text(encoding="utf-8").strip()[:10], "%Y-%m-%d").date()
                if when > now.date():
                    continue  # 특정 날짜로 지정된 글은 그날까지 대기
            new = [f]
            break
        left = len(pending(QUEUE_DIR)) - len(new)
        print(f"📋 대기열 남은 게시물: {left}개")
    else:
        # 바로 올리기: posts/ 폴더의 새 글 전부
        new = pending(POSTS_DIR)
    if not new:
        print("새로 올릴 게시물이 없습니다.")
        return
    failed = False
    errors = []
    for folder in new:
        try:
            media_id = publish(folder)
            if not DRY_RUN:
                posted[folder.name] = {"media_id": media_id, "posted_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
                                       "date": today, "queue": scheduled_run}
                POSTED_FILE.write_text(json.dumps(posted, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            failed = True
            print(f"   ❌ {e}")
            errors.append(f"{datetime.now(KST):%Y-%m-%d %H:%M} {folder.name}: {e}")
    (ROOT / "last_error.txt").write_text("\n".join(errors) if errors else "", encoding="utf-8")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
