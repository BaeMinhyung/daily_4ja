"""Secrets 점검: 등록 여부, 형식, 실제 인증. 값 자체는 절대 출력하지 않는다."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ok = True


def line(mark, name, msg):
    print(f"{mark} {name}: {msg}")


def shape(v):
    """값을 드러내지 않고 흔한 실수를 찾는다."""
    issues = []
    if v != v.strip():
        issues.append("앞뒤에 공백/줄바꿈이 있음")
    if v.strip().startswith(("'", '"')) or v.strip().endswith(("'", '"')):
        issues.append("따옴표로 감싸져 있음")
    if "=" in v.strip()[:30] and v.strip().split("=")[0].isupper():
        issues.append("'이름=값' 형태로 입력됨 (값만 넣어야 함)")
    return issues


# 1) Claude API 키
v = os.environ.get("ANTHROPIC_API_KEY", "")
if not v:
    ok = False
    line("❌", "ANTHROPIC_API_KEY", "등록되지 않았거나 이름이 다릅니다 (대소문자·밑줄까지 정확히)")
else:
    issues = shape(v)
    if not v.strip().startswith("sk-ant-"):
        issues.append("'sk-ant-'로 시작하지 않음 (Claude Console의 API 키가 맞는지 확인)")
    if issues:
        ok = False
        line("❌", "ANTHROPIC_API_KEY", "; ".join(issues))
    else:
        import anthropic
        try:
            ids = [m.id for m in anthropic.Anthropic(api_key=v.strip()).models.list(limit=50)]
            model = "claude-opus-5-6"
            line("✅", "ANTHROPIC_API_KEY", f"인증 성공 (사용할 모델 {model} {'사용 가능' if model in ids else '목록에 없음 — 알려주세요'})")
        except anthropic.AuthenticationError:
            ok = False
            line("❌", "ANTHROPIC_API_KEY", "키가 올바르지 않습니다 (삭제된 키이거나 잘못 복사됨)")
        except anthropic.PermissionDeniedError as e:
            ok = False
            line("❌", "ANTHROPIC_API_KEY", f"권한 없음: {e.message}")
        except anthropic.APIError as e:
            ok = False
            line("❌", "ANTHROPIC_API_KEY", f"확인 실패: {type(e).__name__}: {e}")

# 2) 인스타그램 토큰
v = os.environ.get("IG_ACCESS_TOKEN", "")
uid = os.environ.get("IG_USER_ID", "").strip()
if not v:
    ok = False
    line("❌", "IG_ACCESS_TOKEN", "등록되지 않았거나 이름이 다릅니다")
else:
    issues = shape(v)
    if issues:
        ok = False
        line("❌", "IG_ACCESS_TOKEN", "; ".join(issues))
    else:
        q = urllib.parse.urlencode({"fields": "user_id,username,account_type", "access_token": v.strip()})
        try:
            with urllib.request.urlopen(f"https://graph.instagram.com/v23.0/me?{q}", timeout=30) as r:
                me = json.load(r)
            line("✅", "IG_ACCESS_TOKEN", f"@{me.get('username')} 계정 토큰 (유형: {me.get('account_type')})")
            real = str(me.get("user_id", ""))
            if not uid:
                ok = False
                line("❌", "IG_USER_ID", f"등록되지 않음 → 값 {real} 으로 등록하세요")
            elif uid != real:
                ok = False
                line("❌", "IG_USER_ID", f"토큰의 계정 번호와 다릅니다 → 값 {real} 으로 고치세요")
            else:
                line("✅", "IG_USER_ID", "토큰의 계정과 일치")
        except urllib.error.HTTPError as e:
            ok = False
            body = e.read().decode(errors="replace")
            try:
                msg = json.loads(body)["error"]["message"]
            except Exception:
                msg = body[:200]
            hint = ""
            if "Cannot parse access token" in msg or "Invalid OAuth" in msg:
                hint = " → 토큰이 잘못 복사됐거나, 페이스북용 토큰입니다. 'Instagram 로그인' 방식으로 만든 토큰(IG로 시작)인지 확인하세요"
            elif "expired" in msg.lower():
                hint = " → 토큰이 만료됐습니다. 새로 생성하세요"
            line("❌", "IG_ACCESS_TOKEN", f"인스타그램이 거부: {msg}{hint}")

# 3) 토큰 자동 연장용 (선택)
v = os.environ.get("GH_PAT", "")
line("✅" if v else "➖", "GH_PAT", "등록됨" if v else "아직 없음 (자동 연장용, 나중에 등록해도 됨)")

print("\n모두 정상입니다 🎉" if ok else "\n위 ❌ 항목을 고친 뒤 다시 실행하세요.")
sys.exit(0 if ok else 1)
