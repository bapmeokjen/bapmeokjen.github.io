"""밥먹젠 지도 데이터 갱신: 네이버 블로그 글 목록에서 조회수·별점·위치를 갱신하고 새 글을 추가합니다."""
import json, os, re, sys, math, time, html, datetime, urllib.parse, urllib.request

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

def is_notice(title):
    """공지·사이트 소개 글은 맛집이 아니므로 빼 둡니다."""
    return "공지" in title or "지도" in title

def is_jeju(title):
    if is_notice(title):
        return False
    return bool(re.match(r"\W*(제주|서귀포)", title)) or "밥먹젠" in title

def new_item(p):
    """새 글은 제목에서 이름과 소개를 뽑아 임시로 넣습니다."""
    t = re.sub(r"^\W+", "", p["title"])
    head, _, tail = t.partition(",")
    name = re.sub(r"^(제주시|제주|서귀포)\s+\S+동\s+|^(제주시|제주|서귀포)\s+", "", head).strip() or head
    if " 맛집 " in name:  # "제주신화월드 맛집 성화정" → "성화정"
        name = name.split(" 맛집 ", 1)[1].strip()
    return {"n": name, "a": "제주시", "c": "기타", "t": tail.strip() or t, "v": p["views"],
            "d": norm_date(p["date"]), "posts": [p["logNo"]], "new": True}

POST = "https://blog.naver.com/PostView.naver?blogId={b}&logNo={n}&redirect=Dlog&widgetTypeCall=true&directAccess=false"

def read_post(log_no):
    """글 본문에서 '전체 평점'과 첨부한 장소(이름, 주소, 좌표)를 찾습니다."""
    req = urllib.request.Request(POST.format(b=BLOG, n=log_no), headers={
        "User-Agent": "Mozilla/5.0", "Referer": f"https://blog.naver.com/{BLOG}"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    return parse_post(raw)

def one_line(raw):
    """글에 적은 '한줄평: …'을 찾습니다. 줄을 바꿔 썼으면 문장이 끝날 때까지 이어 붙입니다."""
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(?i)</(?:p|div|li|h\d|td|blockquote)>|<br\s*/?>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[\u200b-\u200d\ufeff]", "", s)
    lines = [re.sub(r"\s+", " ", l).strip() for l in s.split("\n")]  # 빈 줄은 문단이 끝났다는 표시로 남김
    clean = lambda t: t.strip(" >\"'“”‘’")
    done = lambda t: bool(re.search(r"[.!?…~]$", clean(t)))
    label = re.compile(r"^[^0-9A-Za-z가-힣]*(?:밥먹젠(?:의)?\s*)?한\s?줄\s?(?:총평|평)\s*(?:[:：]\s*(.*)|$)")
    other = re.compile(r"^[^0-9A-Za-z가-힣\s>\"'“”‘’(\[]|[★☆]|평점|^\S{1,8}\s*[:：]")  # 소제목·별점·다른 항목
    for i, l in enumerate(lines):
        m = label.match(l)
        if not m:
            continue
        q, j = clean(m.group(1) or ""), i + 1
        q = clean(re.split(r"\s*(?:전체\s*)?평점\s*[:：]", q)[0])
        if not q:
            while j < len(lines) and not lines[j]:
                j += 1
            if j >= len(lines) or other.search(lines[j]):
                continue
            q, j = clean(lines[j]), j + 1
        if "★" in q or "☆" in q or len(q) < 2:
            continue
        full = q
        while not done(full) and j < len(lines) and lines[j] and not other.search(lines[j]) and len(full) < 160:
            full, j = full + " " + clean(lines[j]), j + 1
        if done(full) and len(full) <= 160:
            return full
        if len(q) <= 160:
            return q
    return ""

def parse_post(raw):
    out = {}
    q = one_line(raw)
    if q:
        out["q"] = q
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text)
    m = re.search(r"(?:전체\s*)?평점\s*[:：]?\s*\D{0,8}?(\d(?:\.\d{1,2})?)\s*/\s*5", text)
    if m:
        out["r"] = float(m.group(1))
    for blob in re.findall(r"data-linkdata=(?:'|\")(\{.*?\})(?:'|\")", raw):
        try:
            d = json.loads(html.unescape(blob))
        except Exception:
            continue
        lat, lng = d.get("latitude") or d.get("lat"), d.get("longitude") or d.get("lng")
        if lat and lng:
            out.update(lat=float(lat), lng=float(lng), addr=d.get("address", ""),
                       pname=d.get("name", ""), src="naver")
            break
    return out

def read_posts(items):
    """별점이 없는 글과 최근 2주 글은 매일, 모든 글은 일요일과 직접 실행할 때 다시 읽어 수정된 별점을 반영합니다."""
    n = 0
    sunday = datetime.datetime.now(KST).weekday() == 6 or os.environ.get("FULL") == "1"  # 직접 실행하면 전체 다시 읽기
    recent = (datetime.datetime.now(KST) - datetime.timedelta(days=14)).strftime("%Y.%m.%d")
    for it in items:
        if "r" in it and not sunday and it.get("d", "") < recent:
            continue
        got = {}
        for log_no in it["posts"]:
            try:
                got = read_post(log_no)
            except Exception as e:
                print("글 읽기 실패:", it["n"], e)
                continue
            if got:
                break
            time.sleep(0.5)
        if got.get("q"):
            it["q"] = got["q"]
        elif "r" in got:  # 글은 제대로 읽었는데 한줄평이 없으면 지움
            it.pop("q", None)
        if "r" in got:
            if it.get("r") != got["r"]:
                n += 1
            it["r"] = got["r"]; it.pop("nor", None)
        else:
            it["nor"] = True
        if "lat" in got and it.get("src") != "naver":
            for k in ("lat", "lng", "addr", "src"):
                it[k] = got[k]
            it.pop("geo", None)
        time.sleep(0.5)
    return n

IMG_DIR = "img"

def first_photo(raw):
    """글 본문의 첫 사진 주소를 찾습니다 (스티커·지도 제외, 본문 사진은 postfiles·blogfiles 서버)."""
    cands = []
    for m in re.finditer(r'(?:data-lazy-src|data-src|src|content|href)=["\'](https?://(?:postfiles|blogfiles|mblogthumb-phinf)\.pstatic\.net/[^"\'\s]+)', raw):
        u = html.unescape(m.group(1)).split("?")[0]
        if re.search(r"\.gif$", u, re.I) or u in cands:
            continue
        cands.append(u)
    cands.sort(key=lambda u: 0 if re.search(r"\.(jpe?g|png|webp|heic)$", u, re.I) else 1)  # 확장자 있는 사진 먼저
    out = []
    for u in cands[:5]:
        out += [u + "?type=w773", u + "?type=w966", u]
    m = re.search(r'property="og:image"\s+content="([^"]+)"', raw)
    if m and "blogpfthumb" not in m.group(1):  # 블로그 프로필 사진은 쓰지 않음
        out.append(html.unescape(m.group(1)))
    return out

def save_photos(items, limit=40):
    """후기 글의 대표 사진을 img/글번호.jpg 로 저장합니다. 이미 있으면 건너뜁니다."""
    os.makedirs(IMG_DIR, exist_ok=True)
    n = 0
    for it in items:
        no = it["posts"][0]
        path = os.path.join(IMG_DIR, no + ".jpg")
        if os.path.exists(path):
            it["img"] = 1
            continue
        if n >= limit:
            break
        try:
            req = urllib.request.Request(POST.format(b=BLOG, n=no), headers={
                "User-Agent": "Mozilla/5.0", "Referer": f"https://blog.naver.com/{BLOG}"})
            raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            urls = first_photo(raw)
            if not urls:
                print("사진 못 찾음:", it["n"], no)
                continue
            data = None
            for url in urls:
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://blog.naver.com/"})
                    data = urllib.request.urlopen(req, timeout=30).read()
                    if len(data) >= 2000:
                        break
                except Exception as e:
                    print("사진 주소 실패:", it["n"], url[:90], e)
                data = None
            if not data:
                continue
            open(path, "wb").write(data)
            it["img"] = 1; n += 1
        except Exception as e:
            print("사진 저장 실패:", it["n"], e)
        time.sleep(0.5)
    return n

# 이름만으로 잘 안 찾아지는 곳의 검색어
QUERY = {"THE 88 그랜드하얏트": "그랜드하얏트 제주", "스타벅스 그랜드조선제주": "스타벅스 그랜드조선제주점",
         "신화월드 비어가든": "제주신화월드", "본가 프리미엄 더본호텔점": "더본호텔 제주",
         "빽다방 빵연구소 호텔더본점": "더본호텔 제주", "봉순이네흑돼지 신화월드본점": "봉순이네흑돼지"}

def geocode(items):
    """카카오 장소 검색으로 정확한 좌표를 찾습니다. 키가 없으면 건너뜁니다."""
    key = os.environ.get("KAKAO_REST_KEY")
    if not key:
        return 0
    found = 0
    for it in items:
        if "lat" in it or it.get("geo") == "miss":
            continue
        q = re.sub(r"\(.*?\)", "", it["n"]).strip()
        first = q.split()[0]
        tries = [QUERY.get(it["n"], q), re.sub(r"제주(\S+점)", r"제주 \1", q),
                 f"{first} {it['a'].split()[0]}", first]
        docs = []
        for i, t in enumerate(dict.fromkeys(tries)):
            url = ("https://dapi.kakao.com/v2/local/search/keyword.json?size=1&rect=126.1,33.1,127.0,33.6&query="
                   + urllib.parse.quote(t))
            try:
                req = urllib.request.Request(url, headers={"Authorization": "KakaoAK " + key})
                docs = json.load(urllib.request.urlopen(req, timeout=20)).get("documents", [])
            except Exception as e:
                print("위치 검색 실패:", t, e)
                docs = []
            # 짧은 검색어로 찾은 결과는 가게 이름이 맞을 때만 씁니다
            if docs and t == first and first.lower() not in docs[0].get("place_name", "").lower():
                docs = []
            if docs:
                break
        if docs:
            d = docs[0]
            it.update(lat=float(d["y"]), lng=float(d["x"]),
                      addr=d.get("road_address_name") or d.get("address_name", ""), place=d.get("place_url", ""))
            found += 1
        else:
            it["geo"] = "miss"
            print("위치를 찾지 못함:", q)
    return found

# 제목·소개에 들어간 낱말로 음식 종류를 추정합니다 (앞에 있을수록 우선)
CAT_WORDS = [("아시아·중식", "중식 중국 짬뽕 짜장 탕수육 마라 쌀국수 팟타이 베트남 태국 인도 커리"),
             ("일식", "스시 초밥 오마카세 라멘 우동 돈카츠 이자카야 일식 사시미"),
             ("카페·빵", "카페 커피 베이커리 빵 디저트 케이크 파티세리"),
             ("뷔페", "뷔페"), ("술집", "술집 포차 펍 와인바 하이볼 맥주"),
             ("고기", "흑돼지 고기 갈비 삼겹 오겹 숯불 한우 소고기 돼지 양고기 정육"),
             ("해산물", "회 횟집 해산물 해물 고등어 갈치 전복 방어 물회 자리돔 조개"),
             ("국수·면", "국수 냉면 칼국수 면 우동"),
             ("양식·브런치", "브런치 파스타 피자 스테이크 버거 양식 이탈리안"),
             ("패스트푸드", "맥도날드 버거킹 KFC 롯데리아 맘스터치")]


def guess_cat(text):
    for cat, words in CAT_WORDS:
        if any(w in text for w in words.split()):
            return cat
    return "한식"


def area_table():
    try:
        src = open("index.html", encoding="utf-8").read()
        return {m[0]: (float(m[1]), float(m[2])) for m in re.findall(r"'([^']+)':\[([\d.]+),([\d.]+),'([^']+)'\]", src)}
    except Exception:
        return {}


def auto_fill(items):
    """새 글은 위치(가장 가까운 동네)와 제목 낱말로 지역·종류를 자동으로 채웁니다."""
    A = area_table()
    n = 0
    for it in items:
        if not it.get("new"):
            continue
        if it.get("lat") and A and it.get("a") == "제주시":
            it["a"] = min(A, key=lambda k: (A[k][0] - it["lat"]) ** 2 + ((A[k][1] - it["lng"]) * 0.84) ** 2)
            n += 1
        if it.get("c") == "기타":
            it["c"] = guess_cat(it["n"] + " " + it.get("t", ""))
    return n


def sync_count(n):
    """검색·공유 미리보기 문구(meta)의 맛집 수를 실제 개수로 맞춥니다."""
    try:
        h = open("index.html", encoding="utf-8").read()
        new = re.sub(r'(<meta [^>]*content="[^"]*?맛집 )\d+(곳)', lambda m: f"{m.group(1)}{n}{m.group(2)}", h)
        if new != h:
            open("index.html", "w", encoding="utf-8").write(new)
    except Exception as e:
        print("맛집 수 반영 실패:", e)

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
    rated = 0 if files else read_posts(data["items"])
    located = geocode(data["items"])
    auto_fill(data["items"])
    photos = 0 if files else save_photos(data["items"])
    data["updated"] = datetime.datetime.now(KST).strftime("%Y.%m.%d %H:%M")
    json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sync_count(len(data["items"]))
    print(f"글 {len(posts)}개 확인, 새 맛집 {added}곳 추가, 위치 {located}곳 확인, 별점 {rated}곳 확인, 사진 {photos}장 저장")

if __name__ == "__main__":
    main(sys.argv[1:] or None)
