"""날짜 정보: 요일, 24절기, 기념일, 음력 명절 (AI에게 넘겨줄 '오늘의 맥락')

절기·음력 날짜는 AI가 짐작하지 않도록 코드에서 정확히 계산한다.
"""
import datetime
import math

import ephem
from korean_lunar_calendar import KoreanLunarCalendar

WEEK = "월화수목금토일"
KST = datetime.timezone(datetime.timedelta(hours=9))

# 태양황경 15도마다 하나씩 (0도 = 춘분)
SOLAR_TERMS = [
    "춘분(春分)", "청명(淸明)", "곡우(穀雨)", "입하(立夏)", "소만(小滿)", "망종(芒種)",
    "하지(夏至)", "소서(小暑)", "대서(大暑)", "입추(立秋)", "처서(處暑)", "백로(白露)",
    "추분(秋分)", "한로(寒露)", "상강(霜降)", "입동(立冬)", "소설(小雪)", "대설(大雪)",
    "동지(冬至)", "소한(小寒)", "대한(大寒)", "입춘(立春)", "우수(雨水)", "경칩(驚蟄)",
]

FIXED_DAYS = {
    (1, 1): "새해 첫날(신정)", (2, 14): "밸런타인데이", (3, 1): "삼일절",
    (3, 8): "세계 여성의 날", (3, 22): "세계 물의 날", (4, 5): "식목일",
    (4, 22): "지구의 날", (5, 1): "근로자의 날", (5, 5): "어린이날",
    (5, 8): "어버이날", (5, 15): "스승의 날", (6, 5): "세계 환경의 날",
    (6, 6): "현충일", (6, 25): "6·25 전쟁일", (7, 17): "제헌절", (8, 15): "광복절",
    (10, 1): "국군의 날", (10, 3): "개천절", (10, 9): "한글날",
    (11, 11): "농업인의 날", (12, 10): "세계 인권의 날", (12, 24): "크리스마스 이브",
    (12, 25): "성탄절", (12, 31): "한 해의 마지막 날",
}

LUNAR_DAYS = {  # (음력 월, 일): 이름
    (1, 1): "설날", (1, 15): "정월대보름", (4, 8): "부처님오신날",
    (5, 5): "단오", (7, 7): "칠석", (7, 15): "백중", (8, 15): "추석", (9, 9): "중양절",
}


def _sun_longitude(d: ephem.Date) -> float:
    return math.degrees(ephem.Ecliptic(ephem.Sun(d), epoch=d).lon)


def solar_term_on(day: datetime.date):
    """그날(한국 시간) 절기가 들면 절기 이름, 아니면 None"""
    start = ephem.Date(datetime.datetime(day.year, day.month, day.day) - datetime.timedelta(hours=9))
    end = ephem.Date(start + 1)
    a, b = _sun_longitude(start), _sun_longitude(end)
    if b < a:
        b += 360
    k = math.floor(b / 15)
    if a < k * 15 <= b:
        return SOLAR_TERMS[k % 24]
    return None


def recent_solar_term(day: datetime.date, within=7):
    """며칠 안에 지난 절기 (예: '대설(大雪)', 2일 전)"""
    for back in range(1, within + 1):
        t = solar_term_on(day - datetime.timedelta(days=back))
        if t:
            return t, back
    return None


def lunar_date(day: datetime.date):
    c = KoreanLunarCalendar()
    c.setSolarDate(day.year, day.month, day.day)
    y, m, d = map(int, c.LunarIsoFormat().split(" ")[0].split("-"))
    return m, d, c.isIntercalation


def special_days(day: datetime.date):
    names = []
    if (day.month, day.day) in FIXED_DAYS:
        names.append(FIXED_DAYS[(day.month, day.day)])
    m, d, leap = lunar_date(day)
    if not leap:
        if (m, d) in LUNAR_DAYS:
            names.append(LUNAR_DAYS[(m, d)])
        for off, label in ((-1, "연휴 첫날"), (1, "연휴 마지막 날")):
            mm, dd, lp = lunar_date(day - datetime.timedelta(days=off))
            if not lp and (mm, dd) in ((1, 1), (8, 15)):
                names.append(f"{LUNAR_DAYS[(mm, dd)]} {label}")
    t = solar_term_on(day)
    if t:
        names.append(f"절기 {t}")
    if day.weekday() == 0:
        nth = (day.day - 1) // 7 + 1
        names.append("새해 첫 월요일" if day.month == 1 and nth == 1 else "월요일")
    return names


def context(day: datetime.date) -> dict:
    m, d, leap = lunar_date(day)
    last_day = (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
    info = {
        "date": day.isoformat(),
        "weekday": WEEK[day.weekday()] + "요일",
        "lunar": f"음력 {'윤' if leap else ''}{m}월 {d}일",
        "special": special_days(day),
        "season_note": [],
    }
    rt = recent_solar_term(day)
    if rt and not solar_term_on(day):
        info["season_note"].append(f"{rt[1]}일 전에 절기 {rt[0]}이(가) 지났음")
    for ahead in range(1, 4):
        t = solar_term_on(day + datetime.timedelta(days=ahead))
        if t:
            info["season_note"].append(f"{ahead}일 뒤가 절기 {t}")
    if day == last_day:
        info["season_note"].append("이달의 마지막 날")
    if day.day == 1:
        info["season_note"].append(f"{day.month}월의 첫날")
    return info


def tomorrow_kst() -> datetime.date:
    return datetime.datetime.now(KST).date() + datetime.timedelta(days=1)


if __name__ == "__main__":
    import json, sys
    day = datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else tomorrow_kst()
    print(json.dumps(context(day), ensure_ascii=False, indent=1))
