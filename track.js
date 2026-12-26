/* 밥먹젠 이용 기록: 가게 선택, 필터, 바깥 링크 클릭을 GA4로 보냅니다. */
(function () {
  var W = window;
  W.dataLayer = W.dataLayer || [];
  function g() { W.dataLayer.push(arguments); }
  var me = false;
  try {
    if (/[?&]me=1\b/.test(location.search)) localStorage.setItem('bmj_me', '1');
    if (/[?&]me=0\b/.test(location.search)) localStorage.removeItem('bmj_me');
    me = localStorage.getItem('bmj_me') === '1';
  } catch (e) {}
  var page = location.pathname.replace(/\.html$/, '') || '/';
  function send(name, p) {
    p = p || {};
    p.viewer = me ? 'me' : 'guest';
    p.page_kind = page === '/' ? 'map' : (page === '/m/' ? 'm_index' : 'region');
    g('event', name, p);
  }
  W.bmjTrack = send;
  if (me) send('me_visit', {});

  function linkType(h) {
    if (/pinit\.you/.test(h)) return 'affiliate';
    if (/blog\.naver\.com|m\.blog\.naver/.test(h)) return 'blog';
    if (/map\.kakao|kakao\.com\/link|place\.map/.test(h)) return 'kakaomap';
    if (/kopis|ticket|artcenter|jejusi\.go|seogwipo\.go/.test(h)) return 'show';
    if (/^\/m\/|bapmeokjen\.github\.io\/m\//.test(h)) return 'region_page';
    if (/[?&]p=\d/.test(h)) return 'map_place';
    return /^https?:/.test(h) && h.indexOf(location.host) < 0 ? 'other_out' : 'internal';
  }
  function placeOf(a) {
    var c = a.closest('[data-name],article,li,.card,#detail');
    if (!c) return '';
    if (c.dataset && c.dataset.name) return c.dataset.name;
    var t = c.querySelector('h2,h3,strong');
    return t ? t.textContent.replace(/[★⭐][\s\d.]*$/,'').trim().slice(0, 40) : '';
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (a) {
      var h = a.getAttribute('href');
      var t = linkType(h);
      if (t === 'internal') return;
      send('bmj_link', { link_type: t, place_name: placeOf(a), link_text: (a.textContent || '').trim().slice(0, 30) });
      return;
    }
    var b = e.target.closest && e.target.closest('button[aria-pressed]');
    if (b && b.parentNode && b.parentNode.id) {
      send('bmj_filter', { filter_type: b.parentNode.id, filter_value: (b.textContent || '').trim().slice(0, 20) });
    }
  }, true);

  function hookSelect(id, type) {
    var el = document.getElementById(id);
    if (el) el.addEventListener('change', function () {
      send('bmj_filter', { filter_type: type, filter_value: String(el.value || 'all').slice(0, 20) });
    });
  }
  hookSelect('sort', 'sort');
  hookSelect('rf', 'region');
  var q = document.getElementById('q'), qt;
  if (q) q.addEventListener('input', function () {
    clearTimeout(qt);
    qt = setTimeout(function () { if (q.value.trim()) send('bmj_search', { search_term: q.value.trim().slice(0, 30) }); }, 1500);
  });

})();
