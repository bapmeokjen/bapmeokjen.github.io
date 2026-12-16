"""제주 공연 정보를 KOPIS(공연예술통합전산망)에서 받아 shows.json으로 저장합니다.

KOPIS_KEY(GitHub 저장소 Secrets, 2026-12-16 등록)가 없으면 아무것도 바꾸지 않고 끝납니다.
"""
import datetime, json, os, sys, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

KST = datetime.timezone(datetime.timedelta(hours=9))
API = "http://www.kopis.or.kr/openApi/restful/pblprfr"
DAYS = 30  # 오늘부터 며칠 뒤까지 (KOPIS는 시작일부터 최대 31일까지만 조회 가능)


def fetch(key, st, ed, page, code):
    p = {"service": key, "stdate": st, "eddate": ed, "cpage": page, "rows": 100}
    if code:
        p["signgucode"] = code  # 50 = 제주특별자치도
    q = urllib.parse.urlencode(p)
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "Mozilla/5.0 (bapmeokjen.github.io)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:400].replace(key, "***")
        raise RuntimeError(f"HTTP {e.code} {body}")


def dot(s):
    return (s or "").strip().replace("-", ".")


def main():
    key = os.environ.get("KOPIS_KEY", "").strip()
    if not key:
        print("KOPIS_KEY 없음 — 공연 정보는 건너뜁니다.")
        return
    now = datetime.datetime.now(KST)
    st, ed = now.strftime("%Y%m%d"), (now + datetime.timedelta(days=DAYS)).strftime("%Y%m%d")
    items = collect(key, st, ed, "50", 5)
    if not items:  # 지역코드가 다르면 전국 목록에서 '제주'만 골라냅니다
        print("지역코드 50으로 0건 — 전국 목록에서 제주만 고릅니다.")
        items = collect(key, st, ed, "", 30)
    if items:
        save(items, now)
    else:
        print("받은 제주 공연이 없어 기존 shows.json을 그대로 둡니다.")


def collect(key, st, ed, code, pages):
    items, seen = [], set()
    for page in range(1, pages + 1):
        try:
            root = ET.fromstring(fetch(key, st, ed, page, code))
        except Exception as e:
            print("KOPIS 요청 실패:", e)
            break
        rows = root.findall("db")
        for d in rows:
            g = lambda t: (d.findtext(t) or "").strip()
            if g("mt20id") in seen or "제주" not in (g("area") + g("fcltynm")):
                continue
            if g("prfstate") == "공연완료":
                continue
            seen.add(g("mt20id"))
            items.append({"id": g("mt20id"), "n": g("prfnm"), "v": g("fcltynm"),
                          "from": dot(g("prfpdfrom")), "to": dot(g("prfpdto")),
                          "g": g("genrenm"), "s": g("prfstate"), "img": g("poster")})
        if len(rows) < 100:
            break
    return items


# 지도에 네모로 표시할 공연장 (이름, 카카오 검색어)
VENUES = [("제주아트센터", "제주아트센터"), ("서귀포예술의전당", "서귀포예술의전당")]


def geocode_venues(old):
    key = os.environ.get("KAKAO_REST_KEY", "").strip()
    prev = {v["n"]: v for v in old}
    out = []
    for name, q in VENUES:
        v = prev.get(name)
        if key and not (v and v.get("lat")):
            try:
                req = urllib.request.Request(
                    "https://dapi.kakao.com/v2/local/search/keyword.json?" + urllib.parse.urlencode(
                        {"query": q, "rect": "126.1,33.1,127.0,33.6"}),
                    headers={"Authorization": f"KakaoAK {key}"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    docs = json.load(r).get("documents", [])
                if docs:
                    d = docs[0]
                    v = {"n": name, "lat": float(d["y"]), "lng": float(d["x"]),
                         "addr": d.get("road_address_name") or d.get("address_name", ""),
                         "place": d.get("place_url", "")}
                    print("공연장 위치:", name, v["addr"])
            except Exception as e:
                print("공연장 위치 검색 실패:", name, e)
        if v:
            out.append(v)
    return out


def old_venues():
    try:
        return json.load(open("shows.json", encoding="utf-8")).get("venues", [])
    except Exception:
        return []


def save(items, now):
    # 곧 시작하는 순서, 오래 하는 상시 공연은 뒤로
    items.sort(key=lambda x: (x["from"] < now.strftime("%Y.%m.%d") and x["to"] > (now + datetime.timedelta(days=30)).strftime("%Y.%m.%d"), x["from"], x["to"]))
    out = {"updated": now.strftime("%Y.%m.%d %H:%M"), "venues": geocode_venues(old_venues()), "items": items}
    json.dump(out, open("shows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"제주 공연 {len(items)}건 저장")


if __name__ == "__main__":
    main()
