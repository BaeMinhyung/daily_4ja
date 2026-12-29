"""사자성어 카드 이미지와 캡션 만들기 (1080x1350, 인스타 4:5, JPEG)"""
import datetime
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-{}.ttc"
KR = 1  # ttc index: 0=JP, 1=KR
HANDLE = "@daily_4ja"
SEAL = "日日四字"
WEEK = "월화수목금토일"
BASE_TAGS = ["오늘의사자성어", "사자성어", "고사성어", "한자", "좋은글", "daily_4ja"]
SAFE_W = W - 2 * 110  # 글자가 넘으면 안 되는 폭

INK = (34, 30, 27)
SUB = (110, 98, 86)
RED = (178, 42, 36)
_fonts = {}


class Overflow(ValueError):
    """글이 너무 길어 카드에 들어가지 않을 때"""


def font(weight, size):
    key = (weight, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT.format(weight), size, index=KR)
    return _fonts[key]


def date_label(iso):
    dt = datetime.date.fromisoformat(iso)
    return dt, f"{dt.year}. {dt.month}. {dt.day}. {WEEK[dt.weekday()]}요일"


def hanji_bg(seed):
    """한지 느낌 배경. 같은 날짜면 항상 같은 무늬가 나온다."""
    rnd = random.Random(seed)
    base = Image.new("RGB", (W, H), (244, 238, 226))
    tint = Image.new("RGB", (W, H), (228, 218, 200))
    noise = Image.frombytes("L", (W, H), rnd.randbytes(W * H))
    img = Image.composite(base, tint, noise.point(lambda v: 255 if v > 50 else 200))
    d = ImageDraw.Draw(img)
    for _ in range(260):  # 한지 섬유 결
        x, y = rnd.randint(0, W), rnd.randint(0, H)
        L = rnd.randint(10, 40)
        d.line([(x, y), (x + rnd.randint(-L, L), y + rnd.randint(-L, L))],
               fill=(222, 210, 190), width=1)
    return img.filter(ImageFilter.GaussianBlur(0.6))


def center(d, y, text, f, fill, spacing=14):
    bb = d.multiline_textbbox((0, 0), text, font=f, spacing=spacing, align="center")
    if bb[2] - bb[0] > SAFE_W:
        raise Overflow(f"카드 폭을 넘는 줄이 있습니다: {text!r}")
    d.multiline_text(((W - (bb[2] - bb[0])) / 2 - bb[0], y), text, font=f, fill=fill,
                     spacing=spacing, align="center")
    return y + (bb[3] - bb[1])


def seal(img, cx, cy, size, text):
    s = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle([4, 4, size - 4, size - 4], radius=10, fill=RED + (235,))
    f = font("Bold", int(size * 0.36))
    for i, ch in enumerate(text):  # 오른쪽 열 위→아래, 왼쪽 열 위→아래
        x = size * (0.56 if i < 2 else 0.12)
        y = size * (0.10 if i % 2 == 0 else 0.50)
        d.text((x, y), ch, font=f, fill=(250, 240, 230))
    s = s.rotate(-4, resample=Image.BICUBIC)
    img.paste(s, (cx - size // 2, cy - size // 2), s)


def render(e, out_path):
    """e: 사자성어 항목(dict). 카드가 넘치면 Overflow 예외."""
    dt, label = date_label(e["date"])
    img = hanji_bg(dt.toordinal())
    d = ImageDraw.Draw(img)
    d.rectangle([48, 48, W - 48, H - 48], outline=(150, 132, 110), width=2)
    d.rectangle([60, 60, W - 60, H - 60], outline=(190, 174, 152), width=1)

    center(d, 120, "오늘의 사자성어", font("Medium", 34), RED)
    center(d, 178, label, font("Regular", 30), SUB)
    center(d, 226, e["tag"], font("Regular", 26), SUB)

    hf, cell = font("Black", 190), 220
    fh, fe = font("Medium", 34), font("Black", 40)
    x0 = (W - cell * 4) / 2
    for i, ch in enumerate(e["hanja"]):
        cx = x0 + cell * i + cell / 2
        bb = d.textbbox((0, 0), ch, font=hf)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], 330), ch, font=hf, fill=INK)
        # 훈(뜻)은 회색, 음(소리)은 붉은 굵은 글씨: "변방 " + "새"
        hun, eum = e["hun"][i][:-1], e["hun"][i][-1]
        wh, we = d.textlength(hun, font=fh), d.textlength(eum, font=fe)
        if wh + we > cell - 6:
            raise Overflow(f"훈음이 너무 깁니다: {e['hun'][i]!r}")
        x = cx - (wh + we) / 2
        d.text((x, 616), hun, font=fh, fill=SUB, anchor="ls")
        d.text((x + wh, 616), eum, font=fe, fill=RED, anchor="ls")

    center(d, 650, f"【 {e['reading']} 】 뜻풀이", font("Bold", 28), RED)
    y = center(d, 710, e["meaning"], font("Medium", 40), INK, spacing=20)
    y = center(d, y + 40, e["desc"], font("Bold", 36), RED)
    y = center(d, y + 90, e["source"], font("Regular", 27), SUB, spacing=16)
    if y > H - 200:
        raise Overflow("출전 문구가 너무 길어 하단과 겹칩니다")

    seal(img, W - 170, H - 170, 110, SEAL)
    d.text((110, H - 150), HANDLE, font=font("Regular", 24), fill=SUB)
    img.save(out_path, "JPEG", quality=92, optimize=True)  # 인스타 API는 JPEG만 받음


def caption(e):
    _, label = date_label(e["date"])
    one_line = lambda s: s.replace("\n", " ")
    hun = " · ".join(f"{h} {k}" for h, k in zip(e["hanja"], e["hun"]))
    tags = " ".join("#" + t.lstrip("#") for t in dict.fromkeys(e["tags"] + [e["hanja"]] + BASE_TAGS))
    return (
        f"📜 오늘의 사자성어 | {label}\n\n"
        f"{e['hanja']} ({e['reading']})\n"
        f"🔤 {hun}\n\n"
        f"{one_line(e['meaning'])}\n"
        f"👉 {e['desc']}\n\n"
        f"{e['story']}\n\n"
        f"📖 {one_line(e['source'])}\n\n"
        f"매일 아침 7시, 오늘에 어울리는 사자성어 한 구절 {HANDLE}\n\n"
        f"{tags}"
    )
