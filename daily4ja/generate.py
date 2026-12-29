"""내일의 사자성어를 Claude로 만들고 카드·캡션까지 생성한다.

사용법
  python -m daily4ja.generate                 # 내일(한국 시간) 것 생성 (이미 있으면 건너뜀)
  python -m daily4ja.generate 2027-01-10      # 특정 날짜
  python -m daily4ja.generate 2027-01-10 --force   # 다시 만들기 (기존 것 교체)
  python -m daily4ja.generate --render-only 2027-01-10  # 내용은 그대로 두고 카드만 다시 그림

결과
  data/entries/날짜.json   내용 (사람이 직접 고쳐도 됨)
  cards/날짜.jpg           카드 이미지
  captions/날짜.txt        캡션
  data/review/날짜.json    검수 메모 (경고, 생성 방식)
"""
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import anthropic
import hanja as hanja_lib

from . import card
from .calendar_kr import context, tomorrow_kst

ROOT = Path(__file__).resolve().parent.parent
ENTRIES = ROOT / "data" / "entries"
REVIEW = ROOT / "data" / "review"
POOL = ROOT / "data" / "backup_pool.json"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-6")
MAX_TRIES = 3

FIELDS = {
    "tag": "카드 상단 한 줄. 오늘과 이 성어를 잇는 짧은 말 (예: '대설 지나 찾아온 첫 추위', '새해 첫 출근'). 18자 이내",
    "hanja": "사자성어 한자 4글자 (정자체 번체, 예: 塞翁之馬)",
    "reading": "한글 독음 4글자 (예: 새옹지마). 성어 안에서 실제로 읽는 소리",
    "hun": "한 글자씩 훈음 4개 (예: ['변방 새','늙은이 옹','갈 지','말 마']). 한국 한자 사전의 대표 훈음을 쓰되, 음은 reading의 해당 글자와 같아야 함. 각 6자 이내",
    "meaning": "글자 그대로의 풀이. 한 줄 18자 이내, 길면 \\n으로 두 줄",
    "desc": "속뜻·교훈 한 줄. 22자 이내",
    "source": "출전 또는 유래. 최대 3줄(\\n), 한 줄 28자 이내. 확실한 원문이 있으면 '원문 한자\\n우리말 풀이\\n— 《책》 편명' 형식. 확실하지 않으면 원문을 지어내지 말고 '우리 속담에서 온 말' 같은 일반 설명으로",
    "story": "캡션용 이야기 2~3문장. 오늘의 날짜·절기·기념일과 성어를 자연스럽게 잇고, 고사가 있으면 짧게 소개. 따뜻하고 담백한 존댓말. 이모지는 0~1개",
    "tags": "해시태그 3~4개 (# 없이). 첫 번째는 독음",
    "check_notes": "사람이 검수할 때 확인하면 좋은 점 (확신이 낮은 훈음·출전 등). 없으면 빈 문자열. 카드·캡션에는 나오지 않음",
}

SCHEMA = {
    "type": "object",
    "properties": {
        **{k: {"type": "string", "description": v} for k, v in FIELDS.items() if k not in ("hun", "tags")},
        "hun": {"type": "array", "items": {"type": "string"}, "description": FIELDS["hun"]},
        "tags": {"type": "array", "items": {"type": "string"}, "description": FIELDS["tags"]},
    },
    "required": list(FIELDS),
    "additionalProperties": False,
}

SYSTEM = """당신은 인스타그램 계정 '日日四字 @daily_4ja'의 편집자입니다.
이 계정은 매일 아침 7시에 그날에 어울리는 사자성어 한 구절을 카드 이미지와 캡션으로 올립니다.

원칙
- 정확성이 가장 중요합니다. 한국의 국어사전·한자 사전에 실린, 널리 쓰이는 사자성어를 고르세요.
- 출전·원문·훈음은 확실히 아는 것만 쓰세요. 지어낸 원문이나 책 이름은 계정의 신뢰를 무너뜨립니다.
  확실하지 않으면 원문 없이 뜻과 유래를 일반적으로 설명하고, check_notes에 적으세요.
- 날짜 정보(절기·기념일·명절·요일)가 주어지면 그와 어울리는 성어를 고르세요. 특별한 날이 아니면
  계절감, 요일의 분위기(월요일의 시작, 주말의 쉼), 월초·월말 같은 흐름에서 연결점을 찾으세요.
- 부정적이거나 남을 비꼬는 성어보다, 아침에 읽고 힘이 되는 성어를 우선하세요.
- 이미 사용한 성어 목록에 있는 것은 절대 다시 쓰지 마세요.
- 카드에 들어가는 글(tag, meaning, desc, source)은 글자 수 제한을 꼭 지키세요."""

EXAMPLE = {
    "tag": "한 해를 돌아보는 12월", "hanja": "塞翁之馬", "reading": "새옹지마",
    "hun": ["변방 새", "늙은이 옹", "갈 지", "말 마"],
    "meaning": "변방에 사는 늙은이의 말(馬)", "desc": "인생의 길흉화복은 늘 바뀌어 미리 알 수 없다",
    "source": "말을 잃고, 준마를 얻고, 아들이 다치고,\n그 덕에 전쟁을 피한 변방 노인의 이야기\n— 《회남자》 인간훈",
    "story": "올해 힘들었던 일이 있었나요? 변방 노인은 말을 잃어도, 준마를 얻어도 일희일비하지 않았습니다. 지금의 불운이 훗날 어떤 복이 될지 아무도 모릅니다.",
    "tags": ["새옹지마", "회남자", "인생"], "check_notes": "",
}

HANJA_RE = re.compile(r"^[\u3400-\u9fff\uf900-\ufaff]{4}$")
HANGUL_RE = re.compile(r"^[가-힣]{4}$")


def load_entries():
    out = {}
    for p in sorted(ENTRIES.glob("*.json")):
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out


def used_hanja(exclude_date=None):
    return {e["hanja"] for d, e in load_entries().items() if d != exclude_date}


def validate(e, used):
    """(오류 목록, 경고 목록). 오류가 있으면 다시 만들어야 함."""
    errors, warnings = [], []
    if not HANJA_RE.match(e.get("hanja", "")):
        errors.append(f"hanja는 한자 정확히 4글자여야 합니다: {e.get('hanja')!r}")
    if not HANGUL_RE.match(e.get("reading", "")):
        errors.append(f"reading은 한글 정확히 4글자여야 합니다: {e.get('reading')!r}")
    hun = e.get("hun", [])
    if len(hun) != 4:
        errors.append("hun은 4개여야 합니다")
    elif HANGUL_RE.match(e.get("reading", "")):
        for i, h in enumerate(hun):
            if not h or h[-1] != e["reading"][i]:
                errors.append(f"hun[{i}] {h!r}의 마지막 글자(음)가 독음 '{e['reading'][i]}'와 다릅니다")
    if e.get("hanja") in used:
        errors.append(f"{e['hanja']}은(는) 이미 사용한 성어입니다. 다른 성어를 고르세요")
    if not 2 <= len(e.get("tags", [])) <= 6:
        errors.append("tags는 3~4개여야 합니다")
    # 카드에 실제로 그려 보고 넘치면 오류
    if not errors:
        try:
            with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
                card.render(e, f.name)
        except card.Overflow as ex:
            errors.append(f"카드에 들어가지 않습니다: {ex}. 해당 항목을 더 짧게 줄이세요")
        if len(card.caption(e)) > 2200:
            errors.append("캡션이 2200자를 넘습니다. story를 줄이세요")
    # 사전 라이브러리와 독음 대조 (다르게 읽는 글자가 있어 경고만)
    if HANJA_RE.match(e.get("hanja", "")):
        lib = hanja_lib.translate(e["hanja"], "substitution")
        if lib != e.get("reading"):
            warnings.append(f"사전 라이브러리 독음 '{lib}'와 다름 (예: 不=부/불처럼 정상일 수 있음)")
    return errors, warnings


def ask_claude(ctx, used, hint=""):
    client = anthropic.Anthropic()
    prompt = (
        "다음 날짜에 올릴 사자성어 하나를 골라 주세요.\n\n"
        f"<날짜정보>\n{json.dumps(ctx, ensure_ascii=False, indent=1)}\n</날짜정보>\n\n"
        f"<이미_사용한_성어>\n{' '.join(sorted(used)) or '(없음)'}\n</이미_사용한_성어>\n\n"
        f"<예시_형식>\n{json.dumps(EXAMPLE, ensure_ascii=False, indent=1)}\n</예시_형식>\n\n"
        "예시는 형식과 말투 참고용입니다. 예시의 성어를 그대로 쓰지 마세요."
    )
    if hint:
        prompt += f"\n\n<운영자_요청>\n{hint}\n</운영자_요청>\n운영자 요청을 반영하되, 위의 원칙과 글자 수 제한은 지켜 주세요."
    messages = [{"role": "user", "content": prompt}]
    for attempt in range(1, MAX_TRIES + 1):
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # 안전 필터가 거절하면 서버가 다른 모델로 다시 시도
        )
        if resp.stop_reason != "end_turn":
            print(f"[{attempt}] 응답을 쓸 수 없습니다: stop_reason={resp.stop_reason}")
            continue  # 같은 요청을 다시 보냄 (스키마 실패 등은 재시도로 풀리는 경우가 많음)
        text = next(b.text for b in reversed(resp.content) if b.type == "text")
        e = json.loads(text)
        e["date"] = ctx["date"]
        errors, warnings = validate(e, used)
        if not errors:
            return e, warnings, {"method": "claude", "model": resp.model, "attempts": attempt}
        print(f"[{attempt}] 검증 실패: {errors}")
        messages += [
            {"role": "assistant", "content": resp.content},
            {"role": "user", "content": "다음 문제를 고쳐서 다시 작성해 주세요:\n- " + "\n- ".join(errors)},
        ]
    return None, [], {}


def from_pool(ctx, used):
    """AI 생성이 실패했을 때 검수된 예비 목록에서 하나를 쓴다."""
    for e in json.loads(POOL.read_text(encoding="utf-8")):
        if e["hanja"] not in used:
            e = dict(e, date=ctx["date"])
            if ctx["special"]:
                e["tag"] = ctx["special"][0]
            return e
    return None


def save(e, review):
    d = e["date"]
    for sub in ("data/entries", "data/review", "cards", "captions"):
        (ROOT / sub).mkdir(parents=True, exist_ok=True)
    entry = {k: e[k] for k in ["date", "tag", "hanja", "reading", "hun", "meaning", "desc", "source", "story", "tags"]}
    (ENTRIES / f"{d}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (REVIEW / f"{d}.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    render(d)


def render(d):
    (ROOT / "cards").mkdir(exist_ok=True)
    (ROOT / "captions").mkdir(exist_ok=True)
    e = json.loads((ENTRIES / f"{d}.json").read_text(encoding="utf-8"))
    card.render(e, ROOT / "cards" / f"{d}.jpg")
    (ROOT / "captions" / f"{d}.txt").write_text(card.caption(e), encoding="utf-8")


def generate(day: datetime.date, force=False, hint=""):
    d = day.isoformat()
    if (ENTRIES / f"{d}.json").exists() and not force:
        print(f"{d}: 이미 있습니다 (다시 만들려면 --force)")
        render(d)
        return
    ctx = context(day)
    used = used_hanja(exclude_date=d)
    print(f"{d}: 날짜 정보 {ctx}")
    e, warnings, meta = None, [], {}
    try:
        e, warnings, meta = ask_claude(ctx, used, hint)
    except (anthropic.APIError, TypeError, json.JSONDecodeError, StopIteration) as ex:
        # TypeError: API 키가 설정되지 않은 경우
        print(f"Claude 호출 실패: {type(ex).__name__}: {ex}")
    if e is None:
        e = from_pool(ctx, used)
        if e is None:
            sys.exit("AI 생성도 실패했고 예비 목록도 모두 사용했습니다.")
        meta = {"method": "backup_pool"}
        warnings.append("AI 생성에 실패해 예비 목록의 성어를 사용했습니다")
    if hint:
        meta["hint"] = hint
    review = {**meta, "context": ctx, "warnings": warnings, "check_notes": e.get("check_notes", "")}
    save(e, review)
    print(f"✅ {d}: {e['hanja']} ({e['reading']}) — {meta.get('method')}")
    for w in warnings:
        print(f"  ⚠️ {w}")


def main(argv):
    force = "--force" in argv
    hint = os.environ.get("GEN_HINT", "").strip()  # 미리보기 댓글 '/다시 ...'의 요청 사항
    args = [a for a in argv if not a.startswith("--") and a]
    if "--render-only" in argv:
        for d in args:
            render(d)
            print(f"카드 다시 그림: {d}")
        return
    day = datetime.date.fromisoformat(args[0]) if args else tomorrow_kst()
    generate(day, force=force, hint=hint)


if __name__ == "__main__":
    main(sys.argv[1:])
