# 123AV 標準版爬虫（requests.Session() - 播放穩定度優化版）
import base64
import json
import re
from urllib.parse import quote, unquote, urljoin, urlsplit
import requests

from base.spider import Spider

SITE_NAME = "123AV"
DEFAULT_HOST = "https://123av.com"
NAV_URLS = ["https://x99dh.net", "https://x99dh.lat"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
LINE_NAME = "🦋 蝴蝶专线"
RELATED_NAME = "相关推荐"
PAGE_SIZE = 12
PIC_RATIO = 1.78
TIMEOUT_S = 6.0
PLAY_TIMEOUT_S = 4.5

COMMON_FILTERS = [
    {
        "key": "type",
        "name": "类型",
        "init": "",
        "value": [
            {"n": "全部", "v": ""},
            {"n": "有码", "v": "censored"},
            {"n": "无码", "v": "uncensored"},
            {"n": "无码泄露", "v": "uncensored-leaked"},
        ],
    },
    {
        "key": "year",
        "name": "年份",
        "init": "",
        "value": [{"n": "全部", "v": ""}] + [{"n": str(2026 - i), "v": str(2026 - i)} for i in range(19)],
    },
    {
        "key": "actress",
        "name": "女演员",
        "init": "",
        "value": [
            {"n": "全部", "v": ""},
            {"n": "单人", "v": "single"},
            {"n": "多人", "v": "multiple"},
        ],
    },
]

ACTRESS_OPTIONS = [
    ("yui-hatano", "Yui Hatano"), ("shinoda-yu", "Hibiki Ohtsuki"), ("hibiki-ohtsuki", "Hamazaki Mao"),
    ("hamazaki-mao", "Kana Morisawa (Kanako Iioka)"), ("kana-morisawa-kanako-iioka", "Ichika Matsumoto"),
    ("ichika-matsumoto", "Hasumi Claire"), ("hasumi-claire", "Niimura Akari"), ("niimura-akari", "Aika"),
    ("aika", "Mizuki Yayoi"), ("mizuki-yayoi-1", "Kobayakawa Reiko"), ("kobayakawa-reiko", "Waka Misono"),
    ("waka-misono", "Aki Sasaki"), ("aki-sasaki", "Asahi Mizuno"), ("asahi-mizuno", "Julia"),
    ("julia", "Kinoshita Himari (Hanazawa Himari)"), ("kinoshita-himari-hanazawa-himari", "Mitsuki Nagisa"),
    ("mitsuki-nagisa", "Yuu Kawakami (Shizuku Morino)"), ("yuu-kawakami-shizuku-morino", "Yumi Kazama"),
    ("yumi-kazama", "Alice Otsu"), ("alice-otsu", "Akari Mitani"), ("akari-mitani", "Minazuki Hikaru"),
    ("minazuki-hikaru", "Ayumi Shinoda"), ("ayumi-shinoda", "Kimishima Mio"),
]

GENRE_OPTIONS = [
    ("solowork", "Solowork"), ("creampie", "中出"), ("big-tits", "大胸部"), ("married-womanhousewife", "已婚女性/家庭主妇"),
    ("amateur", "业余"), ("high-vision", "高视力"), ("e22f5b4c15", "口交"), ("beautiful-girl", "美丽的女孩"),
    ("beautiful-breasts", "美丽的乳房"), ("slender", "苗条"), ("gonzo", "哈梅哈"), ("slut", "荡妇"),
    ("threesome-foursome", "3P/4P"), ("squirting", "喷出"), ("digimo", "数字的"), ("cuckold-cuckolded-ntr", "NTR"),
    ("exclusive", "独家的"), ("over-4-hours", "4小时或以上"), ("paizuri", "乳交"), ("cowgirl", "女牛仔"),
    ("cosplay", "角色扮演"), ("incest", "乱伦"), ("anal", "肛门"), ("lesbian", "女同性恋"), ("4k", "4K拍摄"),
]

MAKER_OPTIONS = [
    ("s-cute", "S-CUTE"), ("fc2", "FC2"), ("heyzo", "HEYZO"), ("1pondo", "1pondo"),
    ("caribbeancom", "Caribbeancom"), ("10musume", "10musume"), ("pacopacomama", "Pacopacomama"),
    ("tokyo-hot", "Tokyo Hot"), ("xxx-av", "XXX-AV"), ("moodys", "Moody's"), ("sod-create", "Sod Create"),
    ("madonna", "Madonna"), ("prestige", "Prestige"), ("s1-number-one-style", "S1"), ("faleno", "Faleno"),
]

CATEGORIES = [
    ("cn/hot", "🔥 热门"), ("cn/new", "✨ 最新"), ("cn/recent", "🕒 最近"),
    ("cn/censored", "🎯 有码"), ("cn/uncensored", "💎 无码"), ("cn/uncensored-leaked", "⚠️ 无码泄露"),
    ("cn/all?sort=today", "📈 今日趋势"), ("cn/all?sort=week", "📊 本周趋势"), ("cn/all?sort=month", "📉 本月趋势"),
    ("filter@@actress", "💃 女演员专区"), ("filter@@genre", "🏷️ 类别专区"), ("filter@@maker", "🏢 制作商专区"),
    ("cn/series", "🎬 系列专栏"), ("cn/makers/s-cute", "S-CUTE"), ("cn/makers/fc2", "FC2"),
    ("cn/makers/heyzo", "HEYZO"), ("cn/makers/1pondo", "1pondo"), ("cn/makers/caribbeancom", "Caribbeancom"),
]

TITLE_RE = re.compile(r"<(?:h3|h4|div|a)[^>]*class=[\"'][^\"']*title[^\"']*[\"'][^>]*>([\s\S]*?)</", re.I)
NEXT_A_RE = re.compile(r"</a>\s*<a[^>]+href=[\"']/cn/v/[^\"']+[\"'][^>]*>([\s\S]*?)</a>", re.I)
LINK_RE = re.compile(r"href=[\"'](/cn/v/[^\"']+)[\"']", re.I)
IMG_RE = re.compile(r"<img[^>]+src=[\"'](https?://[^\"']+)[\"']", re.I)
DUR_RE = re.compile(r"class=\"card__dur\">([\s\S]*?)</span>", re.I)
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
POSTER_PARAM_RE = re.compile(r"poster=([^\s&\"']+)")
POSTER_COVER_RE = re.compile(r"url\([\"']?(https?://[^\"')]+cover\.[^\"')]+)[\"']?\)", re.I)
PLAYER_RE = re.compile(r"x-data=\"player\(JSON\.parse\('([\s\S]*?)'\)")
QUOTED_STREAM_RE = re.compile(r"[\"'](https?:\\?/\\?/[^\"']*(?:javplayer|player|embed|\.m3u8)[^\"']*)[\"']")
YEAR_RE = re.compile(r"\b20[12][0-9]\b")
CHIP_RE = re.compile(r"<a[^>]+class=[\"']chip[\"'][^>]+href=[\"']/cn/genres/[^\"']+[\"'][^>]*>([\s\S]*?)</a>", re.I)
VSIDE_RE = re.compile(r"<a[^>]+class=[\"']vside[\"'][^>]+href=[\"'](/cn/v/[^\"']+)[\"'][^>]*>([\s\S]*?)</a>", re.I)
VSIDE_TITLE_RE = re.compile(r"class=\"vside__title\">([\s\S]*?)</span>", re.I)
M3U8_QUOTED_RE = re.compile(r"[\"'](https?://[^\"']+\.m3u8[^\"']*)[\"']", re.I)
MP4_QUOTED_RE = re.compile(r"[\"'](https?://[^\"']+\.mp4[^\"']*)[\"']", re.I)
EMBED_ID_RE = re.compile(r"^(https?://[^/]+)/e/([a-zA-Z0-9_]+)", re.I)
DIRECT_MEDIA_RE = re.compile(r"\.(m3u8|mp4|flv|mpd)(\?|$)", re.I)
B64_RE = re.compile(r"[\"']([A-Za-z0-9+/=]{100,})[\"']")
ORIGIN_RE = re.compile(r"^(https?://[^/]+)", re.I)


def _unescape_html(s):
    s = str(s or "")
    for k, v in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#039;", "'"), ("&nbsp;", " ")):
        s = s.replace(k, v)
    return s


def _strip_tags(s):
    return re.sub(r"<[^>]+>", "", str(s or ""))


def _clean_stream_url(u):
    return str(u or "").replace("\\/", "/").replace("\\", "")


def _sanitize_ep_name(name):
    return re.sub(r"\s+", " ", str(name or "").replace("$", "_").replace("#", "_")).strip()


def _fold(value):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", str(value or ""))).strip()


def _media_format(url):
    path = urlsplit(str(url or "")).path.lower()
    if path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mpd", ".mkv", ".avi", ".mov", ".m4v")):
        return None
    return "hls"


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteName = SITE_NAME
        self.siteUrl = DEFAULT_HOST
        self.token = ""
        self._custom_host = False
        self._discovered = False

    def init(self, extend=""):
        self.siteUrl = DEFAULT_HOST
        self.token = ""
        self._custom_host = False
        self._discovered = False
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "").strip()
            self.token = str(extend.get("token") or "").strip()
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        custom = str(data.get("host") or "").strip()
                        self.token = str(data.get("token") or "").strip()
                except Exception:
                    custom = ""
            else:
                custom = text
        if custom.startswith("http"):
            self.siteUrl = custom.rstrip("/")
            self._custom_host = True
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": cname} for cid, cname in CATEGORIES]
        result = {"class": classes}
        if filter:
            filters = {}
            for cid, _cname in CATEGORIES:
                if cid == "filter@@actress":
                    filters[cid] = [self._slug_row("选择女优", "全部女演员", ACTRESS_OPTIONS)] + COMMON_FILTERS
                elif cid == "filter@@genre":
                    filters[cid] = [self._slug_row("选择题材", "全部题材", GENRE_OPTIONS)] + COMMON_FILTERS
                elif cid == "filter@@maker":
                    filters[cid] = [self._slug_row("选择制作商", "全部制作商", MAKER_OPTIONS)] + COMMON_FILTERS
                else:
                    filters[cid] = COMMON_FILTERS
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        fetched = self._fetch("/cn/new")
        if not (200 <= fetched["status"] < 300):
            raise RuntimeError("http " + str(fetched["status"]))
        return {"list": self._parse_cards(fetched["text"])[:18]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        extend = extend if isinstance(extend, dict) else {}
        tid = str(tid or "cn/new").strip("/")
        query_parts = []
        if page > 1:
            query_parts.append("page=" + str(page))
        if tid == "filter@@actress":
            slug = str(extend.get("slug") or "").strip()
            target = "/cn/actresses/" + quote(slug, safe="") if slug else "/cn/new"
        elif tid == "filter@@genre":
            slug = str(extend.get("slug") or "").strip()
            target = "/cn/genres/" + quote(slug, safe="") if slug else "/cn/new"
        elif tid == "filter@@maker":
            slug = str(extend.get("slug") or "").strip()
            target = "/cn/makers/" + quote(slug, safe="") if slug else "/cn/new"
        elif "?" in tid:
            parts = tid.split("?")
            target = "/" + parts[0]
            query_parts.append(parts[1])
        else:
            target = "/" + tid
        for key in ("type", "year", "actress"):
            val = extend.get(key)
            if val:
                query_parts.append(key + "=" + quote(str(val), safe=""))
        if query_parts:
            target += ("&" if "?" in target else "?") + "&".join(query_parts)
        fetched = self._fetch(target)
        if not (200 <= fetched["status"] < 300):
            raise RuntimeError("http " + str(fetched["status"]))
        return self._page_form(self._parse_cards(fetched["text"]), page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_form([], page)
        target = "/cn/search?keyword=" + quote(keyword, safe="") + "&page=" + str(page)
        fetched = self._fetch(target)
        if not (200 <= fetched["status"] < 300):
            raise RuntimeError("http " + str(fetched["status"]))
        return self._page_form(self._parse_cards(fetched["text"]), page)

    def _format_pic(self, url, referer):
        if not url:
            return ""
        ref = referer or (self.siteUrl + "/cn")
        return "%s@Referer=%s&User-Agent=%s" % (url, quote(ref, safe=""), quote(UA, safe=""))

    def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        if not raw_id:
            raise ValueError("未找到该视频")
        path = raw_id if raw_id.startswith("http") else "/" + raw_id.lstrip("/")
        fetched = self._fetch(path, allow_404=True)
        html = fetched["text"]
        if fetched["status"] == 404:
            raise ValueError("未找到该视频")
        h1 = H1_RE.search(html or "")
        if not html or not h1:
            raise RuntimeError("接口异常：详情页缺少标题")
        host_used = fetched["host"]
        final_url = fetched["final_url"] or (host_used + path)
        vod_name = _strip_tags(h1.group(1)).strip()
        vod_pic = ""
        pm = POSTER_PARAM_RE.search(html)
        if pm:
            try:
                vod_pic = unquote(pm.group(1))
            except Exception:
                vod_pic = pm.group(1)
        if not vod_pic:
            pm2 = POSTER_COVER_RE.search(html)
            if pm2:
                vod_pic = pm2.group(1).strip()
        clean = re.match(r"^https?://[^\s\"'\\]+", vod_pic)
        if clean:
            vod_pic = clean.group(0)
        formatted_pic = self._format_pic(vod_pic, final_url)
        episodes = self._detail_episodes(html)
        if episodes:
            main_eps = "#".join(
                _sanitize_ep_name(ep["name"]) + "$" + json.dumps({"playUrl": ep["url"]}, ensure_ascii=False)
                for ep in episodes
            )
        else:
            main_eps = "正片$" + json.dumps({"pageUrl": final_url}, ensure_ascii=False)
        related = self._parse_related(html, raw_id)
        play_from = LINE_NAME
        play_url = main_eps
        if related:
            play_from = LINE_NAME + "$$$" + RELATED_NAME
            play_url = main_eps + "$$$" + "#".join(
                _sanitize_ep_name(item["title"]) + "$rel:" + item["id"] for item in related
            )
        ym = YEAR_RE.search(html)
        dm = DUR_RE.search(html)
        dur = dm.group(1).strip() if dm else ""
        genres = []
        for gm in CHIP_RE.finditer(html):
            gn = _strip_tags(gm.group(1)).strip()
            if gn and gn not in genres:
                genres.append(gn)
        code = raw_id.split("/")[-1].upper()
        content = self._summary(vod_name, genres, code, related)
        vod = {
            "vod_id": raw_id,
            "vod_name": _unescape_html(vod_name),
            "vod_pic": formatted_pic,
            "vod_bg": formatted_pic,
            "vod_background": formatted_pic,
            "vod_banner": formatted_pic,
            "vod_year": ym.group(0) if ym else "",
            "vod_remarks": ("蝴蝶影视 · " + dur) if (dur and dur != "0:00") else "蝴蝶影视",
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _stream_result(self, stream_url, referer):
        origin_m = ORIGIN_RE.match(referer or "")
        headers = {"User-Agent": UA, "Referer": referer}
        if origin_m:
            headers["Origin"] = origin_m.group(1)
        result = {"parse": 0, "url": stream_url, "header": headers}
        fmt = _media_format(stream_url)
        if fmt:
            result["format"] = fmt
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "")
        if raw.startswith("rel:"):
            return self._resolve_related(raw[4:])
        play_url = page_url = ""
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                play_url = str(data.get("playUrl") or "")
                page_url = str(data.get("pageUrl") or "")
        except Exception:
            play_url = raw
        raw_url = _clean_stream_url(play_url or page_url)
        if not raw_url:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        ref_main = self.siteUrl + "/cn"
        if DIRECT_MEDIA_RE.search(raw_url) or "index.png" in raw_url:
            return self._stream_result(raw_url, ref_main)
        if "javplayer.cc" in raw_url or "/e/" in raw_url:
            try:
                fetched = self._fetch(raw_url, referer=ref_main, timeout=PLAY_TIMEOUT_S, allow_discover=False)
            except Exception:
                return {"parse": 1, "url": raw_url, "header": {"User-Agent": UA, "Referer": ref_main}}
            inner = fetched["text"] or ""
            m3 = M3U8_QUOTED_RE.search(inner)
            if m3:
                return self._stream_result(m3.group(1).replace("\\/", "/"), raw_url)
            for mm in MP4_QUOTED_RE.finditer(inner):
                u = mm.group(1)
                if not re.search(r"sample|preview|trailer", u, re.I):
                    return self._stream_result(u.replace("\\/", "/"), raw_url)
            em = EMBED_ID_RE.match(raw_url)
            if em:
                try:
                    q = (raw_url[raw_url.index("?"):] + "&") if "?" in raw_url else "?"
                    api = self._fetch(em.group(1) + "/stream" + q + "id=" + em.group(2), referer=raw_url, timeout=PLAY_TIMEOUT_S, allow_discover=False)
                    data = json.loads(api["text"] or "{}")
                    stream = str(((data.get("media") or {}).get("stream") or "")).replace("\\/", "/") if isinstance(data, dict) else ""
                    if stream:
                        return self._stream_result(stream, raw_url)
                except Exception:
                    return {"parse": 1, "url": raw_url, "header": {"User-Agent": UA, "Referer": ref_main}}
            return {"parse": 1, "url": raw_url, "header": {"User-Agent": UA, "Referer": ref_main}}
        return {"parse": 1, "url": raw_url, "header": {"User-Agent": UA, "Referer": ref_main}}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _slug_row(self, name, default_label, pairs):
        values = [{"n": default_label, "v": ""}] + [{"n": n, "v": v} for v, n in pairs]
        return {"key": "slug", "name": name, "init": "", "value": values}

    def _page_form(self, items, page):
        return {
            "list": items,
            "page": page,
            "pagecount": (page + 1) if items else 1,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _summary(self, vod_name, genres, code, related):
        parts = [f"标题：{_fold(vod_name)}"]
        if genres:
            parts.append("分类：" + "、".join(_fold(g) for g in genres))
        parts.extend([f"片源：{LINE_NAME}", f"编号：{_fold(code)}"])
        if related:
            parts.append("相关推荐：" + "、".join(_fold(item["title"]) for item in related[:6]))
        lines = [f"🦋 蝴蝶影视交流群: @tvshare23", f"当前主站: {self.siteUrl}", "━" * 28, " · ".join(parts)]
        return "\n".join(lines)

    def _parse_cards(self, html):
        if not html:
            return []
        s = str(html)
        for kw in ("</header>", "</nav>", "<main", 'class="content"', 'class="grid"'):
            p = s.find(kw)
            if p != -1:
                s = s[p:]
                break
        chunks = s.split('class="card"')
        if len(chunks) <= 1:
            chunks = s.split('class="card ')
        items, seen = [], set()
        page_ref = self.siteUrl + "/cn"
        for chunk in chunks[1:]:
            lm = LINK_RE.search(chunk)
            if not lm:
                continue
            vid = lm.group(1).strip()
            if vid in seen:
                continue
            seen.add(vid)
            tm = TITLE_RE.search(chunk)
            name = _strip_tags(tm.group(1)).strip() if tm else ""
            if not name or name == "观看":
                nm = NEXT_A_RE.search(chunk)
                if nm:
                    name = _strip_tags(nm.group(1)).strip()
            if not name or name == "观看":
                name = vid.split("/")[-1].upper()
            picm = IMG_RE.search(chunk)
            pic = self._format_pic(picm.group(1).strip(), page_ref) if picm else ""
            dm = DUR_RE.search(chunk)
            dur = dm.group(1).strip() if dm else ""
            items.append({
                "vod_id": vid,
                "vod_name": _unescape_html(name),
                "vod_pic": pic,
                "vod_remarks": ("蝴蝶影视 · " + dur) if (dur and dur != "0:00") else "蝴蝶影视",
                "style": {"type": "rect", "ratio": PIC_RATIO},
            })
        return items

    def _detail_episodes(self, html):
        episodes = []
        pj = PLAYER_RE.search(html)
        if pj:
            try:
                raw = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), pj.group(1))
                raw = raw.replace("\\/", "/").replace("\\'", "'")
                eps = json.loads(raw)
                if isinstance(eps, list):
                    for ep in eps:
                        if isinstance(ep, dict):
                            ep_url = _clean_stream_url(str(ep.get("url") or "").strip())
                            if ep_url:
                                episodes.append({"name": _sanitize_ep_name(ep.get("name") or "正片") or "正片", "url": ep_url})
            except Exception:
                episodes = []
        if not episodes:
            for i, mm in enumerate(QUOTED_STREAM_RE.finditer(html)):
                u = _clean_stream_url(mm.group(1))
                if u:
                    episodes.append({"name": f"线路 {i + 1}", "url": u})
        return episodes

    def _parse_related(self, html, self_id):
        items, seen = [], set()
        for vm in VSIDE_RE.finditer(html):
            vid = vm.group(1).strip()
            if vid == self_id or vid in seen:
                continue
            seen.add(vid)
            tm = VSIDE_TITLE_RE.search(vm.group(2))
            title = _strip_tags(tm.group(1)).strip() if tm else vid.split("/")[-1].upper()
            items.append({"id": vid, "title": _unescape_html(title)})
        return items

    def _resolve_related(self, vid):
        path = "/" + str(vid).lstrip("/")
        fetched = self._fetch(path, allow_404=True)
        if fetched["status"] == 404:
            return {"parse": 0, "url": "", "msg": "未找到该视频"}
        episodes = self._detail_episodes(fetched["text"] or "")
        if episodes:
            return self.playerContent(RELATED_NAME, json.dumps({"playUrl": episodes[0]["url"]}, ensure_ascii=False), [])
        return {"parse": 1, "url": fetched["final_url"] or (self.siteUrl + path), "header": {"User-Agent": UA, "Referer": self.siteUrl + "/cn"}}

    def _fetch_once(self, target, referer, host, timeout=TIMEOUT_S):
        url = ("https:" + target) if str(target).startswith("//") else (host + target if str(target).startswith("/") else str(target))
        headers = {
            "User-Agent": UA,
            "Referer": referer or (host + "/cn"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if self.token:
            headers["Authorization"] = self.token
        current = url
        for _step in range(31):
            resp = self.session.get(current, headers=headers, timeout=timeout, allow_redirects=False)
            code = int(resp.status_code)
            if code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("Location") or resp.headers.get("location") or ""
                if not loc:
                    raise RuntimeError(f"重定向缺少 Location（http {code}）")
                current = urljoin(current, loc)
                continue
            return {"text": resp.text or "", "status": code, "final_url": current}
        raise RuntimeError("重定向次数过多")

    def _fetch(self, target, referer="", allow_404=False, timeout=TIMEOUT_S, allow_discover=True):
        host = self.siteUrl
        last_error = primary_404 = None
        try:
            res = self._fetch_once(target, referer, host, timeout=timeout)
            if 200 <= res["status"] < 300:
                res["host"] = host
                return res
            if res["status"] == 404 and allow_404:
                primary_404 = res
                last_error = RuntimeError("http 404")
            else:
                raise RuntimeError("http " + str(res["status"]))
        except Exception as e:
            last_error = e
        if not allow_discover or self._custom_host:
            if primary_404 is not None:
                primary_404["host"] = host
                return primary_404
            raise RuntimeError("请求失败: " + str(last_error))
        winner = self._pick_fastest_host()
        if winner and winner != host:
            self.siteUrl = winner
            res = self._fetch_once(target, referer, winner, timeout=timeout)
            if 200 <= res["status"] < 300 or (res["status"] == 404 and allow_404):
                res["host"] = winner
                return res
            raise RuntimeError("http " + str(res["status"]))
        if winner == host and primary_404 is not None:
            primary_404["host"] = host
            return primary_404
        raise RuntimeError("请求失败: " + str(last_error))

    def _extract_nav_hosts(self, html_text):
        for m in B64_RE.finditer(str(html_text or "")):
            try:
                unquoted = unquote(base64.b64decode(m.group(1)).decode("utf-8"))
                if SITE_NAME.lower() in unquoted.lower():
                    site_list = json.loads(unquoted)
                    if isinstance(site_list, list):
                        for item in site_list:
                            if isinstance(item, dict) and SITE_NAME.lower() in (str(item.get("name") or "") + str(item.get("desc") or "")).lower():
                                hosts = []
                                for u in ([item.get("url")] + [x.get("url") for x in (item.get("urls") or []) if isinstance(x, dict)]):
                                    om = ORIGIN_RE.match(str(u or ""))
                                    if om and om.group(1) not in hosts:
                                        hosts.append(om.group(1))
                                if hosts:
                                    return hosts
            except Exception:
                continue
        return None

    def _pick_fastest_host(self):
        candidates = [DEFAULT_HOST]
        for nav in NAV_URLS:
            try:
                resp = self.session.get(nav, headers={"User-Agent": UA}, timeout=TIMEOUT_S)
                for h in (self._extract_nav_hosts(resp.text) or []):
                    if h not in candidates:
                        candidates.insert(0, h)
            except Exception:
                continue
        for cand in candidates[:10]:
            try:
                resp = self.session.get(cand + "/cn", headers={"User-Agent": UA, "Referer": cand + "/"}, timeout=TIMEOUT_S)
                if 200 <= resp.status_code < 400 and len(resp.text or "") > 200:
                    self._discovered = True
                    return cand
            except Exception:
                continue
        return None

