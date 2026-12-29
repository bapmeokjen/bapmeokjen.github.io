"""지역·종류별 맛집 모음 페이지(m/*.html)와 sitemap.xml을 data.json으로 만듭니다.

검색엔진이 "애월 맛집", "제주 고기 맛집" 같은 검색어로 사이트를 찾을 수 있게
정적 HTML 페이지를 만들어 둡니다. 매일 자동 갱신 때 함께 다시 만들어집니다.
지역 구분(동네 → 시내/동부/서부/서귀포)과 숙소 제휴 링크는 index.html의 표를 그대로 읽어 씁니다.
"""
import datetime, html, json, math, os, re

SITE = "https://bapmeokjen.github.io"
KST = datetime.timezone(datetime.timedelta(hours=9))
OUT = "m"
AIRPORT = (33.5066, 126.4929)

esc = lambda s: html.escape(str(s or ""), quote=True)


def read_tables():
    src = open("index.html", encoding="utf-8").read()
    area = {m[0]: m[3] for m in re.findall(r"'([^']+)':\[([\d.]+),([\d.]+),'([^']+)'\]", src)}
    stay = dict(re.findall(r"'(시내|동부|서부|서귀포)':'(https://shop\.pinit\.you/go/[^']+)'", src))
    hotel = {m[0]: (m[1], m[2]) for m in re.findall(r"'(\d{9,})':\['([^']+)','(https://shop\.pinit\.you/go/[^']+)'\]", src)}
    return area, stay, hotel


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


# 페이지 정의: (파일명, 제목 키워드, 설명, 고르는 함수)
REGION = {"시내": "제주시내", "동부": "제주 동쪽", "서부": "제주 서쪽", "서귀포": "서귀포·중문"}


def pages(items, area):
    g = lambda p: area.get(p["a"], "시내")
    P = [
        ("jeju-si", "제주시내 맛집", "연동·노형·아라·이도동 등 제주시 시내", "시내", lambda p: g(p) == "시내"),
        ("jeju-east", "제주 동쪽 맛집", "함덕·조천·삼화지구 등 제주 동쪽", "동부", lambda p: g(p) == "동부"),
        ("jeju-west", "제주 서쪽 맛집", "애월·한림·외도 등 제주 서쪽", "서부", lambda p: g(p) == "서부"),
        ("seogwipo", "서귀포·중문 맛집", "중문·안덕·서귀포 시내", "서귀포", lambda p: g(p) == "서귀포"),
        ("airport", "제주공항 근처 맛집", "제주공항 실시간 출발·도착 현황과 공항에서 차로 10분 안팎(약 4km 이내)", "시내",
         lambda p: p.get("lat") and km(*AIRPORT, p["lat"], p["lng"]) <= 4.0),
        ("ido", "이도동 맛집", "제주시 이도1·2동", "시내", lambda p: p["a"] in ("이도동", "이도이동")),
        ("ara", "아라동 맛집", "제주시 아라동·제주대 인근", "시내", lambda p: p["a"] in ("아라동", "구남동", "월평동")),
        ("nohyeong", "노형동 맛집", "제주시 노형동·신제주", "시내", lambda p: p["a"] == "노형동"),
        ("yeondong", "연동 맛집", "제주시 연동·신제주", "시내", lambda p: p["a"] in ("연동", "연북로")),
        ("jungmun", "중문·안덕 맛집", "서귀포 중문관광단지와 안덕면", "서귀포", lambda p: p["a"] in ("중문", "안덕면")),
        ("hamdeok", "함덕·조천 맛집", "함덕해수욕장과 조천읍", "동부", lambda p: p["a"] in ("함덕", "조천")),
        ("top", "제주 도민 추천 맛집", "별점 4.6 이상만 모은", None, lambda p: (p.get("r") or 0) >= 4.6),
    ]
    for cat, slug, kw in [("고기", "meat", "제주 고기 맛집"), ("해산물", "seafood", "제주 해산물 맛집"),
                          ("카페·빵", "cafe", "제주 카페·빵집"), ("한식", "korean", "제주 한식 맛집"),
                          ("양식·브런치", "brunch", "제주 양식·브런치 맛집"), ("일식", "japanese", "제주 일식 맛집"),
                          ("국수·면", "noodle", "제주 국수 맛집"), ("술집", "bar", "제주 술집")]:
        P.append((slug, kw, f"{cat} 가게만 모은", None, lambda p, c=cat: p.get("c") == c))
    out = []
    for slug, kw, desc, reg, f in P:
        L = [p for p in items if f(p)]
        if len(L) >= 3:
            L.sort(key=lambda p: (-(p.get("r") or 0), -(p.get("v") or 0)))
            out.append((slug, kw, desc, reg, L))
    return out


CSS = """:root{color-scheme:light dark;--bg:light-dark(#f6f1e7,#0f1a22);--card:light-dark(#fff,#18242d);--ink:light-dark(#1d2327,#eef2f4);--mute:light-dark(#5f6b73,#a6b3bb);--line:light-dark(#e6dccb,#2a3842);--acc:#ff7a00}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Noto Sans KR",system-ui,sans-serif}
.w{max-width:960px;margin:0 auto;padding:20px 16px 48px}a{color:inherit}
.top{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;font-size:14px}
.top a{text-decoration:none;font-weight:700}.top .home{color:var(--acc)}
h1{font-size:28px;line-height:1.25;margin:18px 0 6px}.lead{color:var(--mute);margin:0 0 12px}
.aff{font-size:13px;color:light-dark(#7a4b00,#ffd28a);background:light-dark(#fff4dc,#2a2010);border:1px solid light-dark(#f1d28c,#5a4520);border-radius:8px;padding:6px 10px;margin:0 0 16px}
.stay{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;background:var(--card);border:2px solid var(--line);border-radius:12px;padding:12px 14px;margin:0 0 18px}
.stay a{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border-radius:10px;background:var(--acc);color:#fff;font-weight:700;text-decoration:none}
ol{list-style:none;padding:0;margin:0;display:grid;gap:12px}
li{display:grid;grid-template-columns:120px minmax(0,1fr);gap:14px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px}
li img{width:120px;height:120px;object-fit:cover;border-radius:10px;background:var(--line)}
li h2{font-size:18px;margin:0;line-height:1.3}li h2 span{font-size:14px;color:#e3262f;font-weight:800;margin-left:6px}
.meta{color:var(--mute);font-size:13.5px;margin:2px 0}.t{margin:4px 0}.q{margin:6px 0 2px;font-size:17px;font-weight:700;line-height:1.45}.l{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px;font-weight:700}
.l a{color:light-dark(#a34d00,#ffb26b);text-decoration:none}
.more{margin-top:28px}.more h2{font-size:18px}.more div{display:flex;flex-wrap:wrap;gap:8px}
.more a{text-decoration:none;border:1px solid var(--line);background:var(--card);border-radius:999px;padding:6px 12px;font-size:14px}
.sec{margin-top:26px}.sec h2{font-size:20px;margin:0 0 10px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:12px}
.cd{display:flex;flex-direction:column;gap:6px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;text-decoration:none}
.cd:hover{border-color:var(--acc)}.cd b{font-size:17px}.cd b span{color:var(--acc);font-size:14px;margin-left:4px}.cd small{color:var(--mute);font-size:13px}
.cd ul{list-style:none;margin:2px 0 0;padding:0;display:grid;gap:2px;font-size:14px}.cd li{display:block;background:none;border:0;padding:0;grid-template-columns:none}
.cd li i{font-style:normal;color:#e3262f;font-weight:700;margin-right:6px}
.ad{margin:22px 0;min-height:90px}.ad:not(:has(*)){display:none}
footer{margin-top:28px;color:var(--mute);font-size:13px}
@media(max-width:520px){li{grid-template-columns:88px minmax(0,1fr)}li img{width:88px;height:88px}h1{font-size:24px}}
.fb{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0 0 18px}@media(max-width:640px){.fb{grid-template-columns:1fr}}
.fc{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px}.fc h2{font-size:17px;margin:0 0 6px}
.fr{display:grid;grid-template-columns:3em minmax(0,1fr) auto;gap:8px;align-items:center;padding:5px 0;border-top:1px solid var(--line);font-size:14.5px}
.fr .tm{font-weight:700;font-variant-numeric:tabular-nums;line-height:1.2}.fr .tm s{display:block;font-size:11.5px;font-weight:400;color:var(--mute)}
.fr .fn{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fr small{color:var(--mute);font-size:12.5px;margin-left:6px}
.fs{font-size:12px;border-radius:999px;padding:2px 8px;background:light-dark(#eef1f4,#2a2e33);color:var(--mute);white-space:nowrap}.fs.dl{background:light-dark(#fff1e2,#3a2a14);color:light-dark(#a34d00,#ffb26b);font-weight:700}.fs.cx{background:light-dark(#fde8e8,#3a1717);color:light-dark(#c0262d,#ff8a8a);font-weight:700}
.fsrc{grid-column:1/-1;color:var(--mute);font-size:12.5px;margin:-6px 0 0}.f0{color:var(--mute);font-size:14px;margin:4px 0}"""

HEAD = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="밥먹젠 제주 맛집 지도"><meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}"><meta property="og:url" content="{url}"><meta property="og:image" content="{img}">
<link rel="icon" href="/icon-192.png"><style>{css}</style>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3213937912522196" crossorigin="anonymous"></script>
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TDHS2GNZ"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());</script>
</head><body><div class="w">"""


# 공항 페이지 위쪽 실시간 출도착 표 (flights.py가 30분마다 만드는 /flights.json을 브라우저에서 읽음)
FLIGHT_BOARD = """<div class="fb" id="fb"><section class="fc"><h2>🛫 출발</h2><div id="fdep"><p class="f0">불러오는 중…</p></div></section>
<section class="fc"><h2>🛬 도착</h2><div id="farr"><p class="f0">불러오는 중…</p></div></section><p class="fsrc" id="fsrc"></p></div>
<script>(()=>{const E=s=>String(s||'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
function show(j){const t=new Date(),td=`${t.getFullYear()}.${String(t.getMonth()+1).padStart(2,'0')}.${String(t.getDate()).padStart(2,'0')}`,now=t.getHours()*60+t.getMinutes();
const mm=x=>x?+x.slice(0,2)*60+ +x.slice(2):0,fm=x=>x.slice(0,2)+':'+x.slice(2),ok=j&&j.date===td;
const cls=s=>/결항|취소/.test(s)?' cx':/지연|변경|회항/.test(s)?' dl':'';
for(const k of ['dep','arr']){const arr=k==='arr',L=ok?(j[k]||[]).filter(r=>mm(r.e||r.t)>=now-(/지연/.test(r.s)?120:20)).slice(0,8):[];
document.getElementById('f'+k).innerHTML=L.length?L.map(r=>`<div class="fr"><span class="tm">${r.e&&r.e!==r.t?fm(r.e)+`<s>${fm(r.t)}</s>`:fm(r.t)}</span><span class="fn"><b>${arr?'':'→ '}${E(r.c)}${arr?' 출발':''}</b><small>${E(r.a)} ${E(r.f)}${!arr&&r.g?' · '+E(r.g)+'번':''}</small></span><span class="fs${cls(r.s)}">${E(r.s||'예정')}</span></div>`).join('')
:`<p class="f0">${ok?'앞으로 몇 시간 안에 '+(arr?'도착':'출발')+'하는 편이 없어요.':'운영 시간(오전 6시~밤 10시 반)에 30분마다 새로 받아 옵니다.'}</p>`}
document.getElementById('fsrc').textContent=ok?`출처: 한국공항공사 · ${j.updated.slice(11)} 기준, 약 30분마다 갱신`:'출처: 한국공항공사'}
const load=()=>fetch('/flights.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(show).catch(()=>show(null));load();setInterval(load,5*60e3)})()</script>"""
CAR = "https://shop.pinit.you/go/vh78QbUFmNws"  # 렌터카 비교 (핀잇 · 제주패스)


def card(p, hotel):
    post = p["posts"][0]
    img = f'<img src="/img/{post}.jpg" alt="{esc(p["n"])}" loading="lazy" width="120" height="120">' if p.get("img") else '<img alt="" src="/icon-192.png">'
    r = f'<span>★ {p["r"]:.1f}</span>' if p.get("r") else ""
    links = [f'<a href="https://blog.naver.com/hunterz12/{post}">블로그 후기</a>',
             f'<a href="/?p={post}">지도에서 보기</a>',
             f'<a href="{esc(p["place"])}" rel="nofollow">카카오맵</a>' if p.get("place") else ""]
    if post in hotel:
        links.append(f'<a href="{hotel[post][1]}" rel="sponsored noopener" target="_blank">{esc(hotel[post][0])} 객실 보기</a>')
    return (f'<li>{img}<div><h2>{esc(p["n"])}{r}</h2><p class="meta">{esc(p["a"])} · {esc(p["c"])} · {esc(p.get("addr", ""))}</p>'
            + (f'<p class="q">“{esc(p["q"])}”</p>' if p.get("q") else "") +
            f'<p class="t">{esc(p["t"])}</p><p class="l">{"".join(links)}</p></div></li>')


def build():
    data = json.load(open("data.json", encoding="utf-8"))
    items = [p for p in data["items"] if p.get("posts")]
    area, stay, hotel = read_tables()
    P = pages(items, area)
    os.makedirs(OUT, exist_ok=True)
    today = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    nav = "".join(f'<a href="/m/{s}.html">{esc(k)} ({len(L)})</a>' for s, k, _, _, L in P)
    keep = set()
    for slug, kw, desc, reg, L in P:
        url = f"{SITE}/m/{slug}.html"
        top = ", ".join(p["n"] for p in L[:3])
        title = f"{kw} {len(L)}곳 | 제주 도민이 직접 먹고 쓴 후기 - 밥먹젠"
        mdesc = f"{desc} {kw} {len(L)}곳을 제주 도민 블로거 밥먹젠이 직접 먹고 매긴 별점순으로 정리했습니다. {top} 등."
        stay_url = stay.get(reg) if reg else None
        has_aff = bool(stay_url) or any(p["posts"][0] in hotel for p in L)
        h = HEAD.format(title=esc(title), desc=esc(mdesc), url=url, img=f"{SITE}/og.png?v=20261221", css=CSS)
        h += '<p class="top"><a class="home" href="/">← 밥먹젠 제주 맛집 지도</a><a href="/m/">지역·종류별 모아보기</a></p>'
        if slug == "airport":
            title = f"제주공항 실시간 출발·도착 현황과 공항 근처 맛집 {len(L)}곳 - 밥먹젠"
            mdesc = f"제주공항 실시간 출발·도착 운항 현황(지연·결항)과 공항에서 차로 10분 거리 제주 도민 추천 맛집 {len(L)}곳. {top} 등."
            h = HEAD.format(title=esc(title), desc=esc(mdesc), url=url, img=f"{SITE}/og.png?v=20261221", css=CSS)
            h += '<p class="top"><a class="home" href="/">← 밥먹젠 제주 맛집 지도</a><a href="/m/">지역·종류별 모아보기</a></p>'
            h += f'<h1>제주공항 실시간 출도착 · 공항 근처 맛집</h1><p class="lead">도착하자마자, 혹은 비행기 타기 전 남는 시간에 들르기 좋은 공항 근처 맛집 {len(L)}곳을 제주 도민 블로거 밥먹젠이 직접 먹고 매긴 별점 순서로 모았습니다.</p>'
            h += FLIGHT_BOARD
            has_aff = True
        else:
            h += f'<h1>{esc(kw)} {len(L)}곳</h1><p class="lead">{esc(desc)} {esc(kw)}을 제주 도민 블로거 밥먹젠이 직접 비용을 내고 먹은 뒤 매긴 별점 순서로 모았습니다. 별점은 제휴와 관계없습니다.</p>'
        if has_aff:
            h += '<p class="aff">📢 이 페이지의 숙소·렌터카·객실 보기 링크는 제휴 링크로, 이를 통해 예약하면 밥먹젠이 일정 수수료를 받습니다. 이용자의 결제 금액은 같습니다.</p>'
        if stay_url:
            h += f'<div class="stay"><span>🏨 {esc(REGION[reg])} 근처 숙소도 찾고 있다면</span><a href="{stay_url}" rel="sponsored noopener" target="_blank">숙소 보기</a></div>'
        if slug == "airport":
            h += f'<div class="stay"><span>🚗 공항에서 바로 렌터카 받아 출발한다면</span><a href="{CAR}" rel="sponsored noopener" target="_blank">렌터카 가격 비교</a></div>'
        h += "<ol>" + "".join(card(p, hotel) for p in L) + "</ol>"
        h += '<div class="ad" aria-label="광고"></div>'
        h += f'<section class="more"><h2>다른 지역·종류 맛집</h2><div>{nav}</div></section>'
        h += f'<footer>마지막 갱신 {esc(data.get("updated", today))} · <a href="/about.html">소개</a> · <a href="https://blog.naver.com/hunterz12">밥먹젠 블로그</a><br>© 2026 밥먹젠. 후기·별점·사진의 무단 복제와 재배포를 금지합니다.</footer></div><script src="/track.js?v=1" defer></script></body></html>'
        open(f"{OUT}/{slug}.html", "w", encoding="utf-8").write(h)
        keep.add(f"{slug}.html")
    # 목차 페이지
    h = HEAD.format(title="제주 맛집 지역·종류별 모아보기 - 밥먹젠", desc="제주시내, 애월, 함덕, 중문, 제주공항 근처 등 지역별·음식 종류별 제주 도민 맛집 모음.",
                    url=f"{SITE}/m/", img=f"{SITE}/og.png?v=20261221", css=CSS)
    h += '<p class="top"><a class="home" href="/">← 밥먹젠 제주 맛집 지도</a></p><h1>제주 맛집 지역·종류별 모아보기</h1>'
    h += '<p class="lead">제주 도민 블로거 밥먹젠이 직접 먹고 쓴 맛집을 지역과 음식 종류별로 묶었습니다.</p>'
    def group(title, keys):
        out = f'<section class="sec"><h2>{title}</h2><div class="cards">'
        for s, k, d, _, L in P:
            if s in keys:
                top = "".join(f'<li><i>★ {p["r"]:.1f}</i>{esc(p["n"])}</li>' for p in L[:3] if p.get("r"))
                out += f'<a class="cd" href="/m/{s}.html"><b>{esc(k)}<span>{len(L)}곳</span></b><small>{esc(d)}</small><ul>{top}</ul></a>'
        return out + "</div></section>"
    REG = {"airport", "jeju-si", "jeju-east", "jeju-west", "seogwipo", "ido", "ara", "nohyeong", "yeondong", "jungmun", "hamdeok", "top"}
    h += group("📍 지역별 맛집", REG)
    h += '<div class="ad" aria-label="광고"></div>'
    h += group("🍽 종류별 맛집", {s for s, *_ in P} - REG)
    h += f'<footer>마지막 갱신 {esc(data.get("updated", today))} · <a href="/">맛집 지도</a> · <a href="/about.html">소개</a> · <a href="https://blog.naver.com/hunterz12">밥먹젠 블로그</a></footer></div><script src="/track.js?v=1" defer></script></body></html>'
    open(f"{OUT}/index.html", "w", encoding="utf-8").write(h)
    keep.add("index.html")
    for f in os.listdir(OUT):  # 3곳 미만이 된 페이지는 지움
        if f.endswith(".html") and f not in keep:
            os.remove(f"{OUT}/{f}")
    urls = [("/", "daily", "1.0"), ("/m/", "daily", "0.8")] + [(f"/m/{s}.html", "daily", "0.7") for s, *_ in P] + \
           [("/about.html", "monthly", "0.4"), ("/privacy.html", "yearly", "0.2")]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod><changefreq>{c}</changefreq><priority>{p}</priority></url>\n" for u, c, p in urls)
    open("sitemap.xml", "w", encoding="utf-8").write(sm + "</urlset>\n")
    print(f"모음 페이지 {len(P)}개 생성")


if __name__ == "__main__":
    build()
