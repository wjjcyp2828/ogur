# 茶杯虎 FongMi 爬虫 v1.0.0（Pax，2026-12-06） - requests.Session 原生改写版
import gzip
import html
import json
import re
import urllib.parse
import zlib
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://cuptgr.com"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
ASPECT = 0.71
PAGE_SIZE = 24
TIMEOUT_MS = 8000
RETRY_CODES = [451, 403, 429]
BAR28 = "━" * 28
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"

TYPE_NAMES = {"1": "电影", "2": "连续剧", "3": "综艺", "4": "动漫"}
YEAR_VALUES = [str(y) for y in range(2027, 2009, -1)]

FILTER_OPTIONS = {
    "1": {
        "area": ["大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国", "德国", "泰国", "印度", "意大利", "西班牙", "加拿大", "其他"],
        "genre": ["喜剧", "爱情", "恐怖", "动作", "科幻", "剧情", "战争", "警匪", "犯罪", "动画", "奇幻", "武侠", "冒险", "枪战", "悬疑", "惊悚", "经典", "青春", "文艺", "微电影", "古装", "历史", "运动", "农村", "儿童", "网络电影"],
        "lang": ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "法语", "德语", "其它"],
    },
    "2": {
        "area": ["内地", "韩国", "香港", "台湾", "日本", "美国", "泰国", "英国", "新加坡", "其他"],
        "genre": ["古装", "战争", "青春偶像", "喜剧", "家庭", "犯罪", "动作", "奇幻", "剧情", "历史", "经典", "乡村", "情景", "商战", "网剧", "其他"],
        "lang": ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "其它"],
    },
    "3": {
        "area": ["内地", "港台", "日韩", "欧美"],
        "genre": ["选秀", "情感", "访谈", "播报", "旅游", "音乐", "美食", "纪实", "曲艺", "生活", "游戏互动", "财经", "求职"],
        "lang": ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "其它"],
    },
    "4": {
        "area": ["国产", "日本", "欧美", "其他"],
        "genre": ["情感", "科幻", "热血", "推理", "搞笑", "冒险", "萝莉", "校园", "动作", "机战", "运动", "战争", "少年", "少女", "社会", "原创", "亲子", "益智", "励志", "其他"],
        "lang": ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "其它"],
    },
}

CARD_RE = re.compile(r'<a[^>]*href="/detail/(\d+)\.html"[^>]*>\s*<div class="content-card">([\s\S]*?)</a>')
IMG_SRC_RE = re.compile(r'<img[^>]*src="([^"]+)"')
DATA_ORIG_RE = re.compile(r'data-original="([^"]+)"')
ALT_RE = re.compile(r'alt="([^"]*)"')
SCORE_RE = re.compile(r'<div class="score">([^<]*)</div>')
TAG_RE = re.compile(r'<div class="tag[^"]*">([^<]*)</div>')
RANK_RE = re.compile(r'<div class="main-item">[\s\S]*?<img src="([^"]+)"[\s\S]*?<div class="left">\s*<a href="/detail/(\d+)\.html">([^<]+)</a>[\s\S]*?<div class="fire-icon"></div>\s*(\d+)')
TAB_RE = re.compile(r'<a href="#playlist(\d+)"[^>]*class="swiper-slide-text">([^<]+)</a>')
PLAY_URL_RE = re.compile(r'player_aaaa=\{[^}]*"url":"((?:\\.|[^"\\])*)"')
TITLE_RE = re.compile(r"<title>([^<]*)</title>")
POSTER_RE = re.compile(r'<img[^>]*class="lazyload"[^>]*data-original="([^"]+)"')
CAST_RE = re.compile(r'<div class="name">主演:</div>\s*([^<]+)')
DATE_RE = re.compile(r'<div class="item-top">(\d{4})-\d{2}-\d{2}</div>\s*<div class="item-bottom">上映时间</div>')
LANG_RE = re.compile(r'<div class="item-top">([^<]+)</div>\s*<div class="item-bottom">语言</div>')
SYNOPSIS_RE = re.compile(r'<div class="wrapper_more_text">[\s\S]*?<div>([\s\S]*?)</div>')
GENRE_TAG_RE = re.compile(r'<a class="tag" href="/show/(\d+)---[^"]*">([^<]+)</a>')


def _text(raw):
    if not raw:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", str(raw)))).strip()


def _is_clean(text):
    return bool(text) and ("导演" not in text and "導演" not in text)


def _clean_ep_name(text):
    return _text(text).replace("$", "＄").replace("#", "＃")


def _img_mime(raw):
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return "image/gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _unescape_url(s):
    return str(s).replace("\\/", "/") if s else ""


def _abs_url(url):
    url = (url or "").strip()
    return ("https:" + url) if url.startswith("//") else url


def _format_remarks(meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "蝴蝶影视 | %s" % clean_meta if clean_meta else "蝴蝶影视"


def _opt_list(names):
    return [{"n": "全部", "v": ""}] + [{"n": name, "v": name} for name in names]


def _filter_rows(tid):
    spec = FILTER_OPTIONS.get(tid)
    if not spec:
        return []
    return [
        {"key": "area", "name": "地区", "init": "", "value": _opt_list(spec["area"])},
        {"key": "year", "name": "年份", "init": "", "value": _opt_list(YEAR_VALUES)},
        {"key": "genre", "name": "剧情", "init": "", "value": _opt_list(spec["genre"])},
        {"key": "lang", "name": "语言", "init": "", "value": _opt_list(spec["lang"])},
    ]


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self.proxy_url = ""
        self._session = requests.Session()

    def init(self, extend=""):
        ext = (extend or "").strip()
        if not ext:
            return
        host = ""
        if ext.startswith("{"):
            try:
                data = json.loads(ext)
                if isinstance(data, dict):
                    host = str(data.get("host") or "").strip()
            except Exception:
                host = ""
        elif ext.startswith("http"):
            host = ext
        if host:
            self.host = host.rstrip("/")

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return True

    def _abs(self, url):
        url = (url or "").strip()
        if not url:
            return ""
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return (self.host + url) if url.startswith("/") else url

    def _pic(self, url):
        full = self._abs(_unescape_url(url))
        if not full:
            return ""
        ref = self.host + "/"
        return "%s@Referer=%s@User-Agent=%s" % (
            full,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(USER_AGENT, safe=""),
        )

    def _fetch(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self._session.get(url, headers=headers, timeout=timeout / 1000.0, verify=False)
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            code = int(resp.status_code or 0)
            raw = resp.content or b""
            if code == 200:
                enc = str(resp.headers.get("Content-Encoding") or "").lower()
                if raw.startswith(b"\x1f\x8b") or "gzip" in enc:
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif "deflate" in enc:
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                return raw.decode("utf-8", "ignore")
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _fetch_bytes(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Connection": "keep-alive",
        }
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self._session.get(url, headers=headers, timeout=timeout / 1000.0, verify=False)
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            code = int(resp.status_code or 0)
            if code == 200:
                return resp.content or b""
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _to_page(self, pg):
        try:
            value = int(pg)
            return value if value >= 1 else 1
        except Exception:
            return 1

    def _page_meta(self, pg, items):
        pagecount = (pg + 1) if len(items) >= PAGE_SIZE else pg
        total = ((pagecount - 1) * PAGE_SIZE + len(items)) if pg >= pagecount else 0
        return {"page": pg, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _show_url(self, tid, area="", genre="", lang="", year="", page=1):
        segs = [
            str(tid), urllib.parse.quote(area, safe=""), "",
            urllib.parse.quote(genre, safe=""), urllib.parse.quote(lang, safe=""),
            "", "", "", "" if page == 1 else str(page), "", "",
            urllib.parse.quote(year, safe=""),
        ]
        return "%s/show/%s.html" % (self.host, "-".join(segs))

    def _search_url(self, keyword, page=1):
        url = "%s/search/%s-------------.html" % (self.host, urllib.parse.quote(keyword, safe=""))
        return (url + "?page=%d" % page) if page > 1 else url

    def _parse_cards(self, html_text):
        items = []
        for m in CARD_RE.finditer(html_text):
            vid, body = m.group(1), m.group(2)
            src = IMG_SRC_RE.search(body) or DATA_ORIG_RE.search(body)
            poster = src.group(1).strip() if src else ""
            alt = ALT_RE.search(body)
            title = _text(alt.group(1)) if alt else ""
            sc = SCORE_RE.search(body)
            score = _text(sc.group(1)) if sc else ""
            tg = TAG_RE.search(body)
            tag = _text(tg.group(1)) if tg else ""
            if not vid or not title:
                continue
            items.append({
                "vod_id": vid, "vod_name": title, "vod_pic": self._pic(poster),
                "vod_remarks": _format_remarks(tag or score),
                "style": {"type": "rect", "ratio": ASPECT},
            })
        return items

    def _parse_rank(self, html_text):
        items = []
        for m in RANK_RE.finditer(html_text):
            poster, vid, title, score = m.group(1).strip(), m.group(2), _text(m.group(3)), m.group(4).strip()
            if vid and title:
                items.append({
                    "vod_id": vid, "vod_name": title, "vod_pic": self._pic(poster),
                    "vod_remarks": _format_remarks(score + "分"),
                    "style": {"type": "rect", "ratio": ASPECT},
                })
        return items

    def _parse_sources(self, html_text, vid):
        tabs = sorted(TAB_RE.findall(html_text), key=lambda x: int(x[0]))
        lines = []
        for sid, name in tabs:
            ep_re = re.compile(r'<a[^>]*href="/play/' + re.escape(vid) + "-" + re.escape(sid) + r'-(\d+)\.html"[^>]*>([^<]*)</a>')
            episodes = []
            for em in ep_re.finditer(html_text):
                ep_name = _clean_ep_name(em.group(2)) or ("第" + em.group(1) + "集")
                episodes.append({"name": ep_name, "url": "%s/play/%s-%s-%s.html" % (self.host, vid, sid, em.group(1))})
            if episodes:
                lines.append({"sid": int(sid), "name": name.strip(), "episodes": episodes})
        return lines

    def _parse_related(self, html_text):
        idx = html_text.find("猜你喜欢")
        if idx < 0:
            return []
        related, seen = [], set()
        for m in CARD_RE.finditer(html_text[idx:]):
            vid, body = m.group(1), m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            alt = ALT_RE.search(body)
            title = _text(alt.group(1)) if alt else ""
            if vid and title:
                related.append({"vid": vid, "title": title})
        return related

    def _build_summary(self, title, category, line_name, vid, related, synopsis):
        lines = ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.host, BAR28]
        if synopsis and synopsis.strip():
            lines.append(synopsis.strip())
        else:
            lines.extend(["标题：" + title, "分类：" + category, "片源：" + line_name, "编号：" + vid])
            if related:
                names = [r["title"] for r in related[:6]]
                if names:
                    lines.append("相关推荐：" + "、".join(names))
        return "\n".join(lines)

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": TYPE_NAMES[tid]} for tid in ("1", "2", "3", "4")]
        classes.append({"type_id": "rank", "type_name": "排行榜"})
        result = {"class": classes}
        if filter:
            result["filters"] = {tid: _filter_rows(tid) for tid in ("1", "2", "3", "4")}
        return result

    def homeVideoContent(self):
        items = self._parse_cards(self._fetch(self.host + "/"))
        return {"list": items, "page": 1, "pagecount": 1, "limit": PAGE_SIZE, "total": len(items)}

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend if isinstance(extend, dict) else {}
        page = self._to_page(pg)
        tid = str(tid or "")
        if tid == "rank":
            if page > 1:
                return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
            items = self._parse_rank(self._fetch(self.host + "/label/rank.html"))
            return {"list": items, "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": len(items)}
        url = self._show_url(tid, str(extend.get("area") or ""), str(extend.get("genre") or ""), str(extend.get("lang") or ""), str(extend.get("year") or ""), page)
        items = self._parse_cards(self._fetch(url))
        meta = self._page_meta(page, items)
        meta["list"] = items
        return meta

    def searchContent(self, key, quick, pg):
        keyword = (key or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        page = self._to_page(pg)
        items = self._parse_cards(self._fetch(self._search_url(keyword, page)))
        meta = self._page_meta(page, items)
        meta["list"] = items
        return meta

    def _parse_detail(self, html_text, vid):
        if "player_name" not in html_text and "playlist1" not in html_text:
            raise ValueError("未找到该影片")
        tm = TITLE_RE.search(html_text)
        title = _text(tm.group(1)).split("详情介绍", 1)[0].strip() if tm else ""
        pm = POSTER_RE.search(html_text)
        poster = pm.group(1).strip() if pm else ""
        sc = SCORE_RE.search(html_text)
        score = _text(sc.group(1)) if sc else ""
        cm = CAST_RE.search(html_text)
        actors = [_text(n) for n in cm.group(1).split(",") if _text(n)] if cm else []
        dm = DATE_RE.search(html_text)
        year = dm.group(1).strip() if dm else ""
        lm = LANG_RE.search(html_text)
        lang = _text(lm.group(1)) if lm else ""
        sm = SYNOPSIS_RE.search(html_text)
        synopsis = _text(sm.group(1)) if sm else ""
        if synopsis and not _is_clean(synopsis):
            synopsis = ""
        gm = GENRE_TAG_RE.search(html_text)
        type_name = TYPE_NAMES.get(gm.group(1) if gm else "", "")
        lines = self._parse_sources(html_text, vid)
        if not lines:
            raise ValueError("未找到该影片")
        related = [r for r in self._parse_related(html_text) if _is_clean(r["title"])]
        main = lines[0]
        from_names, url_parts = [], []
        for line in lines:
            from_names.append(line["name"])
            eps = ["%s$%s" % (ep["name"], ep["url"]) for ep in line["episodes"]]
            if line is main and len(line["episodes"]) == 1:
                for r in related:
                    clean_title = _clean_ep_name(r["title"])
                    play_url = "%s/play/%s-1-1.html" % (self.host, r["vid"])
                    eps.append("%s$%s@@@%s" % (clean_title, play_url, clean_title))
            url_parts.append("#".join(eps))
        if len(main["episodes"]) > 1 and related:
            from_names.append("相关推荐")
            url_parts.append("#".join("%s$rel:%s" % (_clean_ep_name(r["title"]), r["vid"]) for r in related))
        return {
            "vod_id": vid, "vod_name": title, "vod_pic": self._pic(poster),
            "vod_bg": self._abs(poster), "vod_background": self._abs(poster), "vod_banner": self._abs(poster),
            "vod_actor": "，".join(actors + [BRAND_ACTOR]), "vod_director": BRAND_DIRECTOR,
            "vod_remarks": _format_remarks(score + "分" if score else ""),
            "vod_content": self._build_summary(title, type_name, main["name"], vid, related, synopsis),
            "type_name": type_name, "vod_year": year, "vod_lang": lang,
            "vod_play_from": "$$$".join(from_names), "vod_play_url": "$$$".join(url_parts),
        }

    def _detail(self, vid):
        return self._parse_detail(self._fetch("%s/detail/%s.html" % (self.host, vid)), vid)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        items = []
        for vid in ids:
            try:
                items.append(self._detail(str(vid)))
            except Exception as e:
                return {"list": [], "msg": str(e)[:120] or "详情加载失败"}
        return {"list": items}

    def _extract_play_url(self, play_url):
        vid_m = re.search(r"/play/(\d+)-\d+-\d+\.html", play_url)
        referer = ("%s/detail/%s.html" % (self.host, vid_m.group(1))) if vid_m else (self.host + "/")
        try:
            html_text = self._fetch(play_url, referer=referer)
        except Exception:
            return None
        pm = PLAY_URL_RE.search(html_text)
        raw_url = _unescape_url(pm.group(1)) if pm else ""
        if not raw_url:
            return None
        header = {"User-Agent": USER_AGENT, "Referer": play_url}
        return {"parse": 0 if ".m3u8" in raw_url.lower() else 1, "url": raw_url, "header": header}

    def _resolve_first_episode(self, vid):
        try:
            item = self._detail(str(vid))
        except Exception as e:
            return {"parse": 0, "url": "", "msg": str(e)[:120] or "详情加载失败"}
        urls = str(item.get("vod_play_url") or "").split("$$$")
        first_eps = urls[0].split("#") if (urls and urls[0]) else []
        if not first_eps:
            return {"parse": 0, "url": "", "msg": "该影片暂无可用分集"}
        first_value = first_eps[0].split("$", 1)[1] if "$" in first_eps[0] else first_eps[0]
        first_value = first_value.split("@@@", 1)[0]
        if first_value.startswith("rel:"):
            return {"parse": 0, "url": "", "msg": "播放解析失败"}
        if not first_value.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        return self._extract_play_url(first_value) or {"parse": 0, "url": "", "msg": "播放解析失败"}

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if not value:
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        if value.startswith("rel:"):
            vid = value[4:].strip()
            return self._resolve_first_episode(vid) if vid else {"parse": 0, "url": "", "msg": "相关视频编号无效"}
        if "@@@" in value:
            play_url = value.split("@@@", 1)[0].strip()
            if play_url.startswith("/"):
                play_url = self.host + play_url
            if not play_url.startswith("http"):
                return {"parse": 0, "url": "", "msg": "播放地址无效"}
            res = self._extract_play_url(play_url)
            if res:
                return res
            vid_m = re.search(r"/play/(\d+)-\d+-\d+\.html", play_url)
            return self._resolve_first_episode(vid_m.group(1)) if vid_m else {"parse": 0, "url": "", "msg": "播放解析失败"}
        if value.startswith("/"):
            value = self.host + value
        if not value.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        return self._extract_play_url(value) or {"parse": 0, "url": "", "msg": "播放解析失败"}

    def liveContent(self, url):
        return ""

    def proxy(self, params):
        if not isinstance(params, dict):
            return [404, "text/plain", b""]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b""]
        try:
            raw = self._fetch_bytes(url, referer=self.host + "/")
        except Exception:
            return [404, "text/plain", b""]
        if len(raw) > 20 * 1024 * 1024:
            return [413, "text/plain", b""]
        mime = _img_mime(raw[:16])
        return [200, mime, raw] if mime else [404, "text/plain", b""]

    def action(self, action):
        return {}
