"""제주공항 실시간 출발·도착 운항정보를 한국공항공사 API에서 받아 flights.json으로 저장합니다.

AIRPORT_KEY(공공데이터포털 '한국공항공사_실시간 항공기 운항정보 조회_GW' 일반 인증키,
GitHub 저장소 Secrets에 등록)가 없으면 아무것도 바꾸지 않고 끝납니다.
"""
import datetime, json, os, urllib.error, urllib.parse, urllib.request

KST = datetime.timezone(datetime.timedelta(hours=9))
API = "https://apis.data.go.kr/B551178/flight-status/info"
AIRPORT = "CJU"
BEFORE, AFTER = 30, 240  # 지금부터 30분 전 ~ 4시간 뒤 운항편


def fetch(key, io, line, st, ed):
    p = {"serviceKey": key, "schAirCode": AIRPORT, "schIOType": io, "schLineType": line,
         "schStTime": st, "schEdTime": ed, "type": "json", "numOfRows": 300, "pageNo": 1}
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(p)}",
                                 headers={"User-Agent": "Mozilla/5.0 (bapmeokjen.github.io)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300].replace(key, '***')}")
    try:
        j = json.loads(body)
    except ValueError:
        raise RuntimeError("JSON이 아닌 응답: " + body[:300].replace(key, "***"))
    r = j.get("response", j)
    b = r.get("body", {}) if isinstance(r, dict) else {}
    it = b.get("items") or []
    if not it:  # 비어 있으면 무슨 응답이었는지 로그로 남김 (키는 가림)
        print(f"[{io}/{line}] 빈 응답:", body[:400].replace(key, "***"))
    if isinstance(it, dict):
        it = it.get("item") or []
    if isinstance(it, dict):
        it = [it]
    return it


def pick(d, *names):
    for n in names:
        v = d.get(n)
        if v not in (None, ""):
            return str(v).strip()
    return ""


def hhmm(s):
    s = "".join(c for c in (s or "") if c.isdigit())
    return s[-4:] if len(s) >= 4 else ""


def row(d, io):
    return {
        "f": pick(d, "airFln", "flightId", "fid", "flightNo"),
        "a": pick(d, "airlineKorean", "airlineKor", "airline", "airlineNm"),
        "c": pick(d, "arrivedKor", "arrivedKorean", "arrAirportKor") if io == "O"
             else pick(d, "boardingKor", "boardingKorean", "depAirportKor"),
        "t": hhmm(pick(d, "std", "scheduleDateTime", "schTime", "planTime")),
        "e": hhmm(pick(d, "etd", "estimatedDateTime", "etdTime", "estTime")),
        "s": pick(d, "rmkKor", "remark", "rmk", "status"),
        "g": pick(d, "gate", "gatenumber"),
    }


def main():
    key = os.environ.get("AIRPORT_KEY", "").strip()
    if not key:
        print("AIRPORT_KEY 없음 — 공항 운항정보는 건너뜁니다.")
        return
    now = datetime.datetime.now(KST)
    a, b = now - datetime.timedelta(minutes=BEFORE), now + datetime.timedelta(minutes=AFTER)
    st = a.strftime("%H%M") if a.date() == now.date() else "0000"
    ed = b.strftime("%H%M") if b.date() == now.date() else "2359"
    out, shown = {}, False
    for io, name in (("O", "dep"), ("I", "arr")):
        rows = []
        for line in ("D", "I"):
            try:
                items = fetch(key, io, line, st, ed)
            except Exception as e:
                print(f"{name}/{line} 요청 실패:", e)
                continue
            if items and not shown:  # 응답 항목 이름을 로그로 남겨 둠 (필드 이름 확인용)
                print("응답 항목 이름:", sorted(items[0].keys()))
                shown = True
            rows += [row(d, io) for d in items]
        rows = [r for r in rows if r["t"] and r["f"]]
        seen, uniq = set(), []
        for r in sorted(rows, key=lambda r: (r["t"], r["f"])):
            if (r["t"], r["f"]) not in seen:
                seen.add((r["t"], r["f"]))
                uniq.append(r)
        out[name] = uniq
    if not (out.get("dep") or out.get("arr")):
        print("받은 운항편이 없어 기존 flights.json을 그대로 둡니다.")
        return
    out = {"updated": now.strftime("%Y.%m.%d %H:%M"), "date": now.strftime("%Y.%m.%d"), **out}
    json.dump(out, open("flights.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"제주공항 출발 {len(out['dep'])}편 · 도착 {len(out['arr'])}편 저장")


if __name__ == "__main__":
    main()
