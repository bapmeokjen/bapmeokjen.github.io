"""제주 공연 정보를 KOPIS(공연예술통합전산망)에서 받아 shows.json으로 저장합니다.

KOPIS_KEY(GitHub 저장소 Secrets)가 없으면 아무것도 바꾸지 않고 끝납니다.
"""
import datetime, json, os, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

KST = datetime.timezone(datetime.timedelta(hours=9))
API = "http://www.kopis.or.kr/openApi/restful/pblprfr"
DAYS = 45  # 오늘부터 며칠 뒤까지의 공연을 볼지


def fetch(key, st, ed, page):
    q = urllib.parse.urlencode({"service": key, "stdate": st, "eddate": ed, "cpage": page,
                                "rows": 100, "signgucode": "50"})  # 50 = 제주특별자치도
    with urllib.request.urlopen(f"{API}?{q}", timeout=30) as r:
        return r.read().decode("utf-8")


def dot(s):
    return (s or "").strip().replace("-", ".")


def main():
    key = os.environ.get("KOPIS_KEY", "").strip()
    if not key:
        print("KOPIS_KEY 없음 — 공연 정보는 건너뜁니다.")
        return
    now = datetime.datetime.now(KST)
    st, ed = now.strftime("%Y%m%d"), (now + datetime.timedelta(days=DAYS)).strftime("%Y%m%d")
    items, seen = [], set()
    for page in range(1, 6):
        try:
            root = ET.fromstring(fetch(key, st, ed, page))
        except Exception as e:
            print("KOPIS 요청 실패:", e)
            if page == 1:
                return
            break
        rows = root.findall("db")
        for d in rows:
            g = lambda t: (d.findtext(t) or "").strip()
            if g("mt20id") in seen or (g("area") and "제주" not in g("area")):
                continue
            if g("prfstate") == "공연완료":
                continue
            seen.add(g("mt20id"))
            items.append({"id": g("mt20id"), "n": g("prfnm"), "v": g("fcltynm"),
                          "from": dot(g("prfpdfrom")), "to": dot(g("prfpdto")),
                          "g": g("genrenm"), "s": g("prfstate"), "img": g("poster")})
        if len(rows) < 100:
            break
    if not items and page == 1:
        print("받은 공연이 없습니다. 키나 응답을 확인하세요.")
    # 곧 시작하는 순서, 오래 하는 상시 공연은 뒤로
    items.sort(key=lambda x: (x["from"] < now.strftime("%Y.%m.%d") and x["to"] > (now + datetime.timedelta(days=30)).strftime("%Y.%m.%d"), x["from"], x["to"]))
    out = {"updated": now.strftime("%Y.%m.%d %H:%M"), "items": items}
    json.dump(out, open("shows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"제주 공연 {len(items)}건 저장")


if __name__ == "__main__":
    main()
