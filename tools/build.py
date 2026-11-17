"""ICLO 공유 페이지(index.html) 생성.

data/notices.json의 공고를 읽어 tools/template.html에 넣고 저장소 루트의 index.html을 만든다.
마감일이 지난 공고는 자동으로 빠지고, D-day·순위·캘린더는 실행한 날(한국 시간) 기준으로 다시 계산한다.
사용: python3 tools/build.py            (오늘 기준)
      python3 tools/build.py 2026-11-23 (특정 날짜 기준 미리 보기)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
TODAY = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.now(KST).date()
W = "월화수목금토일"
STARS = {"상": "★★★", "중": "★★☆", "하": "★☆☆"}

_db = json.loads((Path(__file__).parent.parent / "data" / "notices.json").read_text(encoding="utf-8"))
NOTICES = _db["notices"]
_v = date.fromisoformat(_db["updated"])
VERIFIED = f"{_v:%Y/%m/%d}"


def fmt(d):
    return f"{d:%Y/%m/%d}({W[d.weekday()]})" if d else "상시"


def ddl(d):
    if d is None:
        return "상시"
    n = (d - TODAY).days
    return "D-DAY" if n == 0 else (f"D-{n}" if n > 0 else "마감")


from urllib.parse import urlencode
from datetime import timedelta


def gcal(title, dl, url, why, todo):
    if not dl:
        return ""
    q = {"action": "TEMPLATE", "text": f"[마감] {title}",
         "dates": f"{dl:%Y%m%d}/{(dl + timedelta(days=1)):%Y%m%d}",
         "details": f"원문: {url}\n왜 맞나: {why}\n바로 할 일: {todo}\n(Funding-Up Radar ICLO)"}
    return "https://calendar.google.com/calendar/render?" + urlencode(q)


rows = []
for n in NOTICES:
    i, t, src, typ, summ = n["id"], n["title"], n["org"], n["type"], n["summary"]
    amt, cond, lvl, el, url, why, todo = n["amount"], n["condition"], n["fit"], n["eligibility"], n["url"], n["why"], n["todo"]
    dl = date.fromisoformat(n["deadline"]) if n.get("deadline") else None
    if dl and dl < TODAY:
        continue  # 마감 지난 공고는 자동 제외
    days = (dl - TODAY).days if dl else None
    rows.append({"id": i, "rank": 0, "title": t, "src": src, "type": typ, "targets": ["ICLO"], "summary": summ,
                 "amount": amt, "cond": cond, "deadline": fmt(dl), "dday": ddl(dl), "days": days,
                 "stars": STARS[lvl], "level": lvl, "elig": el, "url": url, "new": True,
                 "urgent": days is not None and days <= 7,
                 "notes": [{"pid": "ICLO", "why": why, "todo": todo}], "_dl": dl.isoformat() if dl else "9999-12-31",
                 "gcal": gcal(t, dl, url, why, todo)})

LR = {"상": 3, "중": 2, "하": 1}
ER = {"충족": 2, "확인 필요": 1, "미충족": 0}
rows.sort(key=lambda r: (-LR[r["level"]], -ER[r["elig"]], r["_dl"]))
for k, r in enumerate(rows, 1):
    r["rank"] = k
urgent = [r for r in rows if r["urgent"]]
others = [r for r in rows if not r["urgent"]]
data = {
    "today": fmt(TODAY),
    "summary": f"{TODAY:%Y/%m/%d} 기준 접수 중인 ICLO 관련 공고 {len(rows)}건 (★★★ {sum(r['level']=='상' for r in rows)}건, 7일 내 마감 {len(urgent)}건)",
    "counts": {"total": len(rows), "top": sum(r["level"] == "상" for r in rows),
               "ok": sum(r["elig"] == "충족" for r in rows), "urgent": len(urgent)},
    "tabs": {"new": rows, "urgent": urgent, "others": others},
    "all": rows, "byid": {r["id"]: r for r in rows}, "pipeline": [],
    "events": [{"id": r["id"], "date": r["_dl"], "kind": "마감", "pid": "ICLO", "title": r["title"], "url": r["url"], "gcal": r["gcal"], "dl": r["deadline"]}
               for r in rows if r["_dl"] != "9999-12-31"],
    "month": {"y": TODAY.year, "m": TODAY.month, "d": TODAY.day},
}

here = Path(__file__).parent
tpl = (here / "template.html").read_text(encoding="utf-8")
rep = [
    ("<title>Funding-Up Radar</title>", "<title>Funding-Up Radar ICLO</title>"),
    ("<b>Funding-Up Radar</b><span>펀딩업 레이더는 ICLO·KURIO에 맞는 정부 지원사업과 민간 투자·액셀러레이팅 공고를 매일 아침 체크하여 보여주는 브리핑 앱입니다.</span>",
     "<b>Funding-Up Radar · ICLO</b><span>ICLO(덴탈 AI)에 맞는 정부 지원사업, 제주·서울 지역 공고, 해외 전시·IR, 민간 액셀러레이팅 공고를 골라 정리한 사내 공유용 브리핑입니다. 매주 월요일 오전 9시에 업데이트 됩니다.</span>"),
    ('<a href="#pipeline">지원 파이프라인</a>', ""),
]
for a, b in rep:
    assert a in tpl, a[:50]
    tpl = tpl.replace(a, b)
import re
tpl = re.sub(r'<p class="notice">.*?</p>',
             '<p class="notice">' + VERIFIED + ' 기준으로 공고 원문에서 직접 확인한 실제 공고입니다. 마감일·조건은 바뀔 수 있으니 신청 전 원문을 꼭 확인해 주세요. 원문에서 확인하지 못한 값은 [확인 필요]로 표시했습니다. Keep·Drop 선택은 보는 사람의 브라우저에만 저장됩니다.</p>',
             tpl, flags=re.S)
tpl = re.sub(r"<footer>.*?</footer>",
             "<footer>Funding-Up Radar · ICLO 사내 공유용 · 정리 ICLO CMO 최혜윤 · 우선순위: 적합도 → 자격 충족 → 마감 빠른 순 · 적합도 상 ★★★ / 중 ★★☆ / 하 ★☆☆ · 자격은 공고 조건과 ICLO 기업 정보(2020년 3월 설립, 벤처기업, 기업부설연구소, TIPS)를 대조한 결과</footer>",
             tpl, flags=re.S)
kp_old = '''<div class="kpis"><div class="kpi"><div class="l">오늘 볼 만한 공고</div><div class="v">${c.total}</div></div>
    <div class="kpi"><div class="l">ICLO</div><div class="v">${c.ICLO}</div></div><div class="kpi"><div class="l">KURIO</div><div class="v">${c.KURIO}</div></div>
    <div class="kpi"><div class="l">마감 임박 (7일, ★★★)</div><div class="v">${c.urgent}</div></div></div>'''
kp_new = '''<div class="kpis"><div class="kpi"><div class="l">접수 중인 공고</div><div class="v">${c.total}</div></div>
    <div class="kpi"><div class="l">적합도 ★★★</div><div class="v">${c.top}</div></div><div class="kpi"><div class="l">자격 충족</div><div class="v">${c.ok}</div></div>
    <div class="kpi"><div class="l">7일 내 마감</div><div class="v">${c.urgent}</div></div></div>'''
assert kp_old in tpl
tpl = tpl.replace(kp_old, kp_new)
tpl = tpl.replace('const tabs = [["new", "신규"], ["urgent", "마감 임박"], ["others", "그 외 진행 중"], ["drop", "🗑️ Drop"]];',
                  'const tabs = [["new", "전체"], ["urgent", "7일 내 마감"], ["others", "그 외"], ["drop", "🗑️ Drop"]];')
tpl = tpl.replace("const LS = \"grantradar-demo-kd\";", "const LS = \"fundingup-iclo-kd\";")
tpl = tpl.replace('${r.new ? \'<span class="b blue">NEW</span>\' : ""}', "")
cal_rep = [
    ('<p class="sub">일정을 누르면 공고 상세가 열려요. 앱에서는 .ics로 구글 캘린더에 넣을 수 있어요.</p>',
     '<p class="sub">일정을 누르면 공고 상세가 열려요. 아래 목록에서 마감일을 내 구글 캘린더에 바로 추가할 수 있어요.</p>'),
    ('<span class="b ICLO">ICLO 마감</span><span class="b KURIO">KURIO 마감</span><span class="b">⏳ 내부 마감</span></div>',
     '<span class="b ICLO">ICLO 마감</span></div>'),
    ('<div class="cal">${"월화수목금토일".split("").map((w) => `<div class="h">${w}</div>`).join("")}${cells}</div>`;',
     '<div class="cal">${"월화수목금토일".split("").map((w) => `<div class="h">${w}</div>`).join("")}${cells}</div>'
     '<h2 class="gch">📅 구글 캘린더에 추가</h2><p class="sub">버튼을 누르면 구글 캘린더 일정 추가 화면이 새 탭으로 열려요. 저장만 누르면 마감일이 하루 종일 일정으로 들어가요(원문 링크·바로 할 일 포함).</p>'
     '<div class="gcl">${[...D.events].sort((a, b) => a.date.localeCompare(b.date)).map((e) => `<div class="gci"><span class="gcd">${esc(e.dl)}</span><span class="gct">${esc(e.title)}</span><a class="gcb" href="${esc(e.gcal)}" target="_blank" rel="noopener">구글 캘린더에 추가</a></div>`).join("")}</div>`;'),
    ('<a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">원문 보기</a>',
     '<a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">원문 보기</a>${r.gcal ? `<a class="link" href="${esc(r.gcal)}" target="_blank" rel="noopener">📅 캘린더 추가</a>` : ""}'),
    ('.dropped{', '.gch{font-size:1.3rem;margin:36px 0 6px}.gcl{display:grid;gap:12px}.gci{display:flex;flex-wrap:wrap;align-items:center;gap:12px 18px;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 18px}.gcd{font-weight:700;min-width:9em;font-variant-numeric:tabular-nums}.gct{flex:1;min-width:0}.gcb{font-weight:600;text-decoration:none;color:#fff;background:var(--accent);border-radius:999px;padding:7px 18px;white-space:nowrap}.gcb:focus-visible{outline:2px solid var(--accent);outline-offset:2px}\n.dropped{'),
]
cal_rep.append(("<style>", "<style>\n/* 화면 크기 75% (데스크톱). 휴대폰은 원래 크기 유지 */\n@media (min-width:901px){html{zoom:.75}}\n"))
for a, b in cal_rep:
    assert a in tpl, a[:60]
    tpl = tpl.replace(a, b)
tpl = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False))
out = here.parent / "index.html"
out.write_text(tpl, encoding="utf-8")
print(out, len(rows))
