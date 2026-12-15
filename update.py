"""밥먹젠 지도 데이터 갱신: 네이버 블로그 글 목록에서 조회수를 갱신하고 새 글을 추가합니다."""
import json, re, sys, math, datetime, urllib.parse, urllib.request

BLOG = "hunterz12"
URL = "https://blog.naver.com/PostTitleListAsync.naver?blogId={b}&currentPage={p}&categoryNo=0&countPerPage=30"
KST = datetime.timezone(datetime.timedelta(hours=9))

def fetch(page):
    req = urllib.request.Request(URL.format(b=BLOG, p=page), headers={
        "User-Agent": "Mozilla/5.0", "Referer": f"https://blog.naver.com/{BLOG}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")

def parse(text):
    """글 목록 응답에서 글 번호, 제목, 조회수, 작성일을 꺼냅니다."""
    out = []
    for m in re.finditer(r'\{[^{}]*"logNo":"(\d+)"[^{}]*\}', text):
        o = m.group(0)
        g = lambda k: (re.search(rf'"{k}":"([^"]*)"', o) or [None, ""])[1]
        out.append({"logNo": m.group(1),
                    "title": urllib.parse.unquote_plus(g("title")).replace("&quot;", '"').replace("&#39;", "'"),
                    "views": int(g("readCount").replace(",", "") or 0),  # 블로그 주인이 아니면 빈 값
                    "date": g("addDate")})
    total = re.search(r'"totalCount":"(\d+)"', text)
    return out, int(total.group(1)) if total else 0

def norm_date(s):
    m = re.match(r"(\d{4})\. (\d{1,2})\. (\d{1,2})\.", s)
    if m:
        return f"{m[1]}.{int(m[2]):02d}.{int(m[3]):02d}"
    return datetime.datetime.now(KST).strftime("%Y.%m.%d")  # "20시간 전" 같은 최근 글

def is_jeju(title):
    return bool(re.match(r"\W*(제주|서귀포)", title)) or "밥먹젠" in title

def new_item(p):
    """새 글은 제목에서 이름과 소개를 뽑아 임시로 넣습니다."""
    t = re.sub(r"^\W+", "", p["title"])
    head, _, tail = t.partition(",")
    name = re.sub(r"^(제주시|제주|서귀포)\s+\S+동\s+|^(제주시|제주|서귀포)\s+", "", head).strip() or head
    return {"n": name, "a": "제주시", "c": "기타", "t": tail.strip() or t, "v": p["views"],
            "d": norm_date(p["date"]), "posts": [p["logNo"]], "new": True}

def main(files=None):
    data = json.load(open("data.json", encoding="utf-8"))
    posts = []
    if files:  # 테스트용: 저장된 응답 파일로 실행
        for f in files:
            posts += parse(open(f, encoding="utf-8").read())[0]
    else:
        first, total = parse(fetch(1))
        posts += first
        for page in range(2, math.ceil(total / 30) + 1):
            posts += parse(fetch(page))[0]
    if not posts:
        sys.exit("글 목록을 가져오지 못했습니다.")
    by = {p["logNo"]: p for p in posts}
    known = set(data["ignore"])
    for it in data["items"]:
        known.update(it["posts"])
        vs = [by[n]["views"] for n in it["posts"] if n in by]
        if vs and all(vs):  # 조회수가 안 보이면(0) 기존 값을 그대로 둡니다
            it["v"] = sum(vs)
    added = 0
    for p in posts:
        if p["logNo"] in known:
            continue
        if is_jeju(p["title"]):
            data["items"].append(new_item(p)); added += 1
        else:
            data["ignore"].append(p["logNo"])
    data["updated"] = datetime.datetime.now(KST).strftime("%Y.%m.%d %H:%M")
    json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"글 {len(posts)}개 확인, 새 맛집 {added}곳 추가")

if __name__ == "__main__":
    main(sys.argv[1:] or None)
