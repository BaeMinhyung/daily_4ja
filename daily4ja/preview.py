"""미리보기 GitHub 이슈 본문 만들기

  python -m daily4ja.preview 2027-01-10 <이미지 기본 URL>  → 본문을 출력
"""
import json
import sys
from pathlib import Path

from .card import date_label

ROOT = Path(__file__).resolve().parent.parent


def title(d):
    e = json.loads((ROOT / "data" / "entries" / f"{d}.json").read_text(encoding="utf-8"))
    _, label = date_label(d)
    return f"[미리보기] {label} {e['hanja']} ({e['reading']})"


def body(d, base_url, sha=""):
    _, label = date_label(d)
    review_p = ROOT / "data" / "review" / f"{d}.json"
    review = json.loads(review_p.read_text(encoding="utf-8")) if review_p.exists() else {}
    caption = (ROOT / "captions" / f"{d}.txt").read_text(encoding="utf-8")
    # 같은 날짜를 다시 만들면 이미지 주소가 바뀌도록 커밋 해시를 붙임 (캐시 방지)
    img = f"{base_url.rstrip('/')}/cards/{d}.jpg" + (f"?v={sha[:7]}" if sha else "")
    method = {"claude": f"🤖 Claude가 생성 ({review.get('model', '')}, {review.get('attempts', 1)}회 시도)",
              "backup_pool": "📦 AI 생성 실패 → 예비 목록에서 선택",
              "manual": "✍️ 직접 작성"}.get(review.get("method"), "")
    checks = [f"- ⚠️ {w}" for w in review.get("warnings", [])]
    if review.get("check_notes"):
        checks.append(f"- 🔎 {review['check_notes']}")
    lines = [
        f"<!-- date:{d} -->",
        f"**{label} 아침 7시**에 아래 내용이 @daily_4ja 에 자동으로 올라갑니다.",
        "",
        f"<img src=\"{img}\" width=\"420\">",
        "",
        method,
        "",
        "### 검수할 점",
        *(checks or ["- 특별한 경고 없음"]),
        "",
        "### 캡션",
        "```",
        caption,
        "```",
        "",
        "### 바꾸고 싶다면 (이 이슈에 댓글로)",
        "| 댓글 | 하는 일 |",
        "|---|---|",
        "| `/다시` | 다른 사자성어로 새로 만들기 |",
        "| `/다시 설날 분위기로` | 요청 사항을 반영해 새로 만들기 |",
        "| `/건너뛰기` | 이 날은 게시하지 않기 |",
        "| `/게시` | 건너뛰기 취소 |",
        "",
        f"글자를 직접 고치려면 [`data/entries/{d}.json`](../blob/main/data/entries/{d}.json) 을 수정하세요. 저장하면 카드가 자동으로 다시 만들어집니다.",
        "",
        "아무것도 하지 않으면 그대로 게시됩니다.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    d, base = sys.argv[1], sys.argv[2]
    sha = sys.argv[3] if len(sys.argv) > 3 else ""
    if "--title" in sys.argv:
        print(title(d))
    else:
        print(body(d, base, sha if sha != "--title" else ""))
