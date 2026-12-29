"""오늘의 사자성어를 인스타그램에 게시 (Instagram API with Instagram Login)

환경 변수
  IG_ACCESS_TOKEN  인스타그램 장기 액세스 토큰 (60일, --refresh로 연장)
  IG_USER_ID       인스타그램 사용자 ID (python -m daily4ja.post --whoami 로 확인)
  IMAGE_BASE_URL   카드 이미지가 공개된 주소 (예: https://raw.githubusercontent.com/<계정>/<저장소>/main)
  POST_DATE        (선택) 게시할 날짜 YYYY-MM-DD, 비우면 한국 시간 오늘
  WAIT_UNTIL       (선택) HH:MM, 이 시각(한국 시간)까지 기다렸다가 게시
  DRY_RUN          (선택) true 이면 실제 게시 없이 점검만

사용법
  python -m daily4ja.post              # 오늘 카드 게시
  python -m daily4ja.post --whoami     # 토큰이 어느 계정 것인지, IG_USER_ID 확인
  python -m daily4ja.post --refresh    # 토큰 연장 → new_token.txt 에 저장
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
GRAPH = "https://graph.instagram.com"
API = f"{GRAPH}/" + os.environ.get("IG_API_VERSION", "v23.0")
ROOT = Path(__file__).resolve().parent.parent


def call(method, url, params):
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        sys.exit(f"인스타그램 API 오류 {e.code} ({method} {url.replace(GRAPH, '')}): {body}")


def token():
    t = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not t:
        sys.exit("IG_ACCESS_TOKEN 이 설정되지 않았습니다.")
    return t


def whoami():
    me = call("GET", f"{API}/me", {"fields": "user_id,username,account_type", "access_token": token()})
    print(f"계정: @{me.get('username')}  유형: {me.get('account_type')}")
    print(f"IG_USER_ID = {me.get('user_id')}")


def refresh():
    r = call("GET", f"{GRAPH}/refresh_access_token",
             {"grant_type": "ig_refresh_token", "access_token": token()})
    Path("new_token.txt").write_text(r["access_token"])
    print(f"토큰을 연장했습니다. 남은 기간 약 {int(r.get('expires_in', 0)) // 86400}일")


def wait_until(hhmm):
    h, m = map(int, hhmm.split(":"))
    now = datetime.datetime.now(KST)
    sec = (now.replace(hour=h, minute=m, second=0, microsecond=0) - now).total_seconds()
    if 0 < sec < 3 * 3600:  # 일찍 시작했으면 정각까지 대기
        print(f"{hhmm}까지 {int(sec)}초 기다립니다.")
        time.sleep(sec)


def check_image(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        sys.exit(f"이미지에 접근할 수 없습니다 ({e.code}): {url}\n저장소가 공개(public)인지 확인하세요.")
    if "jpeg" not in ctype:
        sys.exit(f"이미지 형식이 JPEG가 아닙니다 ({ctype}): {url}")


def post():
    date = os.environ.get("POST_DATE") or datetime.datetime.now(KST).date().isoformat()
    dry = os.environ.get("DRY_RUN", "").lower() == "true"
    log = ROOT / "posted" / f"{date}.json"
    if log.exists() and not dry:
        print(f"{date} 는 이미 게시했습니다: {log.read_text()}")
        return

    cap_file, img_file = ROOT / "captions" / f"{date}.txt", ROOT / "cards" / f"{date}.jpg"
    if not cap_file.exists() or not img_file.exists():
        sys.exit(f"{date} 의 카드나 캡션이 없습니다. 전날 밤 생성이 실패했는지 확인하세요.")
    caption = cap_file.read_text(encoding="utf-8")

    base = os.environ.get("IMAGE_BASE_URL", "").rstrip("/")
    if not base:
        sys.exit("IMAGE_BASE_URL 이 설정되지 않았습니다.")
    image_url = f"{base}/cards/{date}.jpg"
    print(f"날짜: {date}\n이미지: {image_url}")
    if dry:
        print("[점검 모드] 실제로 게시하지 않습니다.\n--- 캡션 ---\n" + caption)
        return
    check_image(image_url)
    if os.environ.get("WAIT_UNTIL"):
        wait_until(os.environ["WAIT_UNTIL"])

    uid, tok = os.environ["IG_USER_ID"].strip(), token()
    c = call("POST", f"{API}/{uid}/media", {"image_url": image_url, "caption": caption, "access_token": tok})
    for _ in range(30):  # 인스타그램이 이미지를 가져갈 때까지 대기
        s = call("GET", f"{API}/{c['id']}", {"fields": "status_code", "access_token": tok})
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"미디어 처리 실패: {s}")
        time.sleep(5)
    else:
        sys.exit("미디어 처리가 너무 오래 걸립니다.")
    p = call("POST", f"{API}/{uid}/media_publish", {"creation_id": c["id"], "access_token": tok})
    link = call("GET", f"{API}/{p['id']}", {"fields": "permalink", "access_token": tok}).get("permalink", "")
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"date": date, "media_id": p["id"], "permalink": link,
                               "posted_at": datetime.datetime.now(KST).isoformat(timespec="seconds")},
                              ensure_ascii=False) + "\n")
    print(f"✅ 게시 완료! {link}")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    {"--whoami": whoami, "--refresh": refresh}.get(arg, post)()
