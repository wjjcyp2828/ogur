# YouTube FongMi 爬虫 v1.0.8（Roman，2026-12-16） - requests.Session 原生改写版
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import threading
import time
import unicodedata
import urllib.parse
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://www.youtube.com"
QUALITY_WORKER = "https://yt-quality.yishengheqiu7679.workers.dev"
BRAND_NAME = "蝴蝶影视"
HL = "zh-CN"
GL = "US"
TV_UA = "Mozilla/5.0 (ChromiumStylePlatform) Cobalt/25.lts.30.1034943-gold (unlike Gecko), Unknown_TV_Unknown_0/Unknown (Unknown, Unknown)"
VIS_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_7_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15"
AND_UA = "com.google.android.youtube/20.10.38 (Linux; U; Android 14; Pixel 8) gzip"
VR_UA = "com.google.android.apps.youtube.vr.oculus/1.60.19 (Linux; U; Android 12; Quest 3) gzip"
IOS_UA = "com.google.ios.youtube/21.26.4 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)"
WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OAUTH_CLIENT_ID = "861556708454-d6dlm3lh05idd8npek18k6be8ba3oc68.apps.googleusercontent.com"
OAUTH_CLIENT_SECRET = "SboVhoG9s0rNafixCSGGKXAT"
OAUTH_SCOPE = "http://gdata.youtube.com https://www.googleapis.com/auth/youtube-paid-content"
AUTH_KINDS = ["VISIONOS", "ANDROID", "TVHTML5", "IOS"]
TIZEN_UA = "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebkit/538.1 (KHTML, like Gecko) SamsungBrowser/1.1 TV Safari/538.1"
EMBED_URL = "https://www.reddit.com/"
PLAYER_KINDS = ["VISIONOS", "ANDROID", "ANDROID_VR", "TV_TIZEN", "TV_SIMPLY", "MWEB", "TVHTML5", "IOS"]
HTML5_KINDS = ["TV_TIZEN", "TV_SIMPLY", "MWEB"]
VID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
STATIC_LADDER = [2160, 1440, 1080, 720, 480, 360, 240, 144]

TOPICS = [
    {"id": "music", "name": "音乐", "browseId": "FEtopics_music", "kw": "音乐", "kws": ["音乐", "歌曲", "华语音乐", "MV", "流行音乐"]},
    {"id": "gaming", "name": "游戏", "browseId": "FEtopics_gaming", "kw": "游戏", "kws": ["游戏", "游戏实况", "电竞", "游戏解说"]},
    {"id": "news", "name": "新闻", "browseId": "FEtopics_news", "kw": "新闻", "kws": ["新闻", "今日新闻", "国际新闻", "时事新闻"]},
    {"id": "hktw", "name": "港台新闻", "browseId": "", "kw": "香港新闻直播", "searchOnly": True, "liveSp": True, "liveOnly": True, "kws": ["香港新闻直播", "台湾新闻直播", "TVBS直播", "无线新闻直播", "有线新闻直播", "新闻直播"]},
    {"id": "sports", "name": "体育", "browseId": "FEtopics_sports", "kw": "体育", "kws": ["体育", "体育新闻", "足球", "篮球"]},
    {"id": "live", "name": "直播", "browseId": "FEtopics_live", "kw": "直播", "liveSp": True, "kws": ["直播", "新闻直播", "体育直播"]},
    {
        "id": "movies", "name": "电影", "browseId": "", "kw": "电影", "searchOnly": True,
        "kws": ["电影", "最新电影", "动作电影", "喜剧电影", "爱情电影", "悬疑电影", "科幻电影", "战争电影", "剧情电影"],
        "filtersDef": [{"key": "genre", "name": "类型", "options": [{"value": "", "name": "全部"}, {"value": "动作电影", "name": "动作"}, {"value": "喜剧电影", "name": "喜剧"}, {"value": "爱情电影", "name": "爱情"}, {"value": "悬疑电影", "name": "悬疑"}, {"value": "科幻电影", "name": "科幻"}, {"value": "战争电影", "name": "战争"}, {"value": "剧情电影", "name": "剧情"}]}],
    },
    {
        "id": "drama", "name": "电视剧", "browseId": "", "kw": "电视剧", "searchOnly": True,
        "kws": ["电视剧", "国产剧", "热播剧", "古装剧", "都市剧", "悬疑剧"],
        "filtersDef": [{"key": "genre", "name": "类型", "options": [{"value": "", "name": "全部"}, {"value": "古装剧", "name": "古装"}, {"value": "都市剧", "name": "都市"}, {"value": "悬疑剧", "name": "悬疑"}, {"value": "爱情剧", "name": "爱情"}, {"value": "家庭剧", "name": "家庭"}]}],
    },
    {
        "id": "shortdrama", "name": "短剧", "browseId": "", "kw": "短剧", "searchOnly": True,
        "kws": ["短剧", "短剧全集", "新剧", "霸总短剧", "逆袭短剧", "甜宠短剧", "古装短剧"],
        "filtersDef": [{"key": "genre", "name": "类型", "options": [{"value": "", "name": "全部"}, {"value": "霸总短剧", "name": "霸总"}, {"value": "逆袭短剧", "name": "逆袭"}, {"value": "甜宠短剧", "name": "甜宠"}, {"value": "古装短剧", "name": "古装"}]}],
    },
]

LOGIN_CATS = [
    {"id": "home_rec", "name": "首页推荐", "browseId": "default"},
    {"id": "subs", "name": "订阅", "browseId": "FEsubscriptions"},
    {"id": "history", "name": "历史记录", "browseId": "FEhistory"},
    {"id": "watchlater", "name": "稍后观看", "browseId": "VLWL"},
    {"id": "liked", "name": "我喜欢的", "browseId": "VLLL"},
    {"id": "playlists", "name": "我的播放列表", "browseId": "FEplaylist_aggregation"},
]

_NUM = "[0-9０-９零一二三四五六七八九十百千万亿两廿卅拾佰仟萬壹贰叁肆伍陆柒捌玖億,，]+"
_UNIT = "(个视频|个片段|章节|篇章|学时|课时|集|话|期|首|部|章|回|条|季|段|幕|篇|节|课|卷|册|讲|堂|片段|个)"
_BANNED_RES = [
    re.compile("(共|总|全|一共|合计|全部)(计|有|部|共|剧){0,2}\\s*" + _NUM + "\\s*(余|多|来)?\\s*" + _UNIT),
    re.compile(_NUM + "\\s*(余|多|来)?\\s*" + _UNIT + "\\s*(已)?\\s*(完结|全集|完整|全版|更新完|更完|未完结|未完待续|完结撒花)"),
    re.compile("(完结撒花|未完待续|全集版|完结版|完整版|无删减版|未删减版|全集|完结|完整|无删减|未删减)\\s*" + _NUM + "\\s*" + _UNIT),
    re.compile("^\\s*" + _NUM + "\\s*" + _UNIT + "\\s*$"),
    re.compile("(总)?(集|话|期|章|季|节|课|讲|堂|条|首|回|视频|课时|学时|章节)(数|总数)\\s*[:：]?\\s*" + _NUM),
    re.compile("总数\\s*[:：]?\\s*" + _NUM + "\\s*" + _UNIT),
    re.compile("(更新至|更新到|已更新|连载至|更至|更到|连载中|更新中)\\s*第?\\s*" + _NUM + "\\s*" + _UNIT),
    re.compile(_NUM + "\\s*" + _UNIT + "[^0-9A-Za-z\\u3400-\\u9fff]{0,20}(连载中|更新中|未完结|未完待续|完结撒花)"),
    re.compile(r"(all|total)\s+\d+\s+(episodes?|videos?)", re.I),
    re.compile(r"\d+\s+(episodes?|videos?)\s+(total|complete)", re.I),
    re.compile(r"^\d+\s+(episodes?|videos?)$", re.I),
]


class _HttpError(Exception):
    def __init__(self, code):
        Exception.__init__(self, "YouTube 接口请求失败（HTTP %d）" % code)
        self.code = code


class _NotFound(Exception):
    pass


def _text_of(t):
    if not t:
        return ""
    if isinstance(t, str):
        return t
    if isinstance(t, dict):
        if t.get("simpleText"):
            return str(t["simpleText"])
        if t.get("content"):
            return str(t["content"])
        runs = t.get("runs")
        if runs:
            return "".join(str(r["text"]) for r in runs if isinstance(r, dict) and r.get("text"))
    return ""


def _strip_lone_surrogates(s):
    return "".join(ch for ch in s if not (0xd800 <= ord(ch) <= 0xdfff))


def _trunc(s, n):
    s = str(s or "")
    return _strip_lone_surrogates(s[:n] if len(s) > n else s)


def _ep_name(s, fallback):
    name = re.sub(r"\s+", " ", str(s or "").replace("$", " ").replace("#", " ")).strip()
    name = _strip_lone_surrogates(name)
    return name or str(fallback or "")


def _widest_thumb(thumbs):
    if not thumbs:
        return ""
    best, best_w = "", -1
    for t in thumbs:
        if isinstance(t, dict) and t.get("url"):
            w = t.get("width") or 0
            if w >= best_w:
                best_w, best = w, str(t["url"])
    return ("https:" + best) if best.startswith("//") else best


def _thumb_ratio(thumbs):
    if not thumbs:
        return 0
    best_w, ratio = -1, 0
    for t in thumbs:
        if isinstance(t, dict) and t.get("url") and t.get("width") and t.get("height"):
            if t["width"] >= best_w:
                best_w = t["width"]
                ratio = t["width"] / t["height"]
    return round(ratio * 100) / 100 if ratio else 0


def _url_ratio(url):
    u = str(url or "")
    if "maxresdefault" in u or "hq720" in u or "mqdefault" in u:
        return 1.78
    if "hqdefault" in u or "sddefault" in u or "/default" in u:
        return 1.33
    return 0


def _fmt_duration(sec):
    try:
        sec = int(float(sec))
    except Exception:
        sec = 0
    if sec <= 0:
        return ""
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return ("%d:%02d:%02d" % (h, m, s)) if h > 0 else ("%d:%02d" % (m, s))


def _status_of(dur_text, live, channel, views):
    parts = []
    if channel:
        parts.append(str(channel))
    if live:
        parts.append("直播中")
    elif dur_text:
        parts.append(str(dur_text))
    if views:
        parts.append(str(views))
    return (BRAND_NAME + " | " + " · ".join(parts)) if parts else BRAND_NAME


def _is_banned_line(line):
    text = str(line or "")
    if "解析汇聚" in text:
        return True
    compact = re.sub(r"\s+", "", text)
    if compact and re.fullmatch(r"━+", compact):
        return True
    if len(compact) >= 3 and not any(unicodedata.category(ch).startswith(("L", "N")) for ch in compact):
        return True
    trimmed = text.strip()
    return any(pat.search(text) or pat.search(trimmed) for pat in _BANNED_RES)


def _clean_desc(desc):
    kept = [l for l in str(desc or "").split("\n") if "导演" not in l and not _is_banned_line(l)]
    return re.sub(r"\s+", " ", " ".join(kept)).strip()


def _sanitize_elem(text, fallback):
    s = _strip_lone_surrogates(re.sub(r"\s+", " ", str(text or "").replace("导演", "导·演").replace("━", "")).strip())
    if not s or _is_banned_line(s):
        fb = re.sub(r"\s+", " ", str(fallback or "").replace("导演", "导·演")).strip()
        return fb if (fb and not _is_banned_line(fb)) else "未命名"
    return s


def _search_sp(stype, sort):
    by_type = {
        "视频": ["EgIQAQ==", "CAISAhAB", "CAMSAhAB"],
        "直播": ["EgJAAQ==", "CAISAkAB", "CAMSAkAB"],
        "播放列表": ["EgIQAw==", "CAISAhAD", "CAMSAhAD"],
        "频道": ["EgIQAg==", "CAISAhAC", "CAMSAhAC"],
    }
    idx = 1 if sort == "上传日期" else (2 if sort == "观看次数" else 0)
    row = by_type.get(stype)
    if row:
        return row[idx]
    return "CAISAhAB" if sort == "上传日期" else ("CAMSAhAB" if sort == "观看次数" else "")


def _filter_search_type(items, stype):
    if stype not in ("视频", "直播", "播放列表", "频道"):
        return items
    out = []
    for it in items:
        iid = str(it.get("id") or "")
        if (stype == "播放列表" and iid.startswith("pl:")) or (stype == "频道" and iid.startswith("ch:")) or (stype == "直播" and it.get("live")) or (stype == "视频" and it.get("vid") and not it.get("live")):
            out.append(it)
    return out


def _pick_height(heights, target):
    if not target or not heights:
        return 0
    best = lowest = 0
    for h in heights:
        if h == target:
            return h
        if h < target and h > best:
            best = h
        if not lowest or h < lowest:
            lowest = h
    return best or lowest


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = DEFAULT_HOST
        self._session = requests.Session()
        self._lock = threading.Lock()
        self._cache = {}
        self._local_store = {}
        self._ext_refresh = ""
        self._search_sort = "相关性"
        self._search_type = "全部"
        self._default_quality = "自动"
        self._logout = False
        self._visitor_value = ""
        self._visitor_fetched = False
        self._visitor_cookie = ""
        self._visitor_refetched = False
        self._auth_visitor_value = ""
        self._auth_visitor_fetched = False
        self._auth_visitor_cookie = ""
        self._auth_visitor_tag = ""
        self._sts_value = None
        self._token_value = ""
        self._token_refreshed = False
        self._token_tag = ""
        self._last_player_kind = "VISIONOS"

    def _http_req(self, url, options):
        method = str((options or {}).get("method") or "GET").upper()
        headers = dict((options or {}).get("headers") or {})
        timeout = float((options or {}).get("timeout") or 8000) / 1000.0
        post_type = str((options or {}).get("postType") or "").lower()
        data = (options or {}).get("data")
        try:
            if method == "POST":
                if post_type == "json":
                    headers.setdefault("Content-Type", "application/json")
                    resp = self._session.post(url, json=data, headers=headers, timeout=timeout, verify=False)
                elif post_type == "form":
                    resp = self._session.post(url, data=data, headers=headers, timeout=timeout, verify=False)
                else:
                    resp = self._session.post(url, data=data, headers=headers, timeout=timeout, verify=False)
            else:
                resp = self._session.get(url, headers=headers, timeout=timeout, verify=False)
            resp.encoding = resp.apparent_encoding or "utf-8"
            set_cookies = resp.raw.headers.get_list("Set-Cookie") if hasattr(resp.raw, "headers") and hasattr(resp.raw.headers, "get_list") else resp.headers.get("Set-Cookie", "")
            return {
                "code": resp.status_code,
                "headers": {"Set-Cookie": set_cookies},
                "content": resp.text or "",
                "error": "",
            }
        except Exception as e:
            return {"code": 0, "headers": {}, "content": "", "error": str(e)}

    def _http_batch(self, items):
        if not items:
            return []
        workers = min(len(items), 8)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(self._http_req, it["url"], it["options"]) for it in items]
            return [f.result() for f in futs]

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    cfg = json.loads(text)
                except Exception:
                    cfg = {}
            elif text.startswith("http"):
                cfg = {"host": text}
        host = str(cfg.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        self._ext_refresh = str(cfg.get("refreshToken") or "").strip()
        sort = str(cfg.get("searchSort") or "").strip()
        if sort in ("相关性", "上传日期", "观看次数"):
            self._search_sort = sort
        stype = str(cfg.get("searchType") or "").strip()
        if stype in ("全部", "视频", "直播", "播放列表", "频道"):
            self._search_type = stype
        quality = str(cfg.get("defaultQuality") or "").strip()
        if quality:
            self._default_quality = quality
        logout_value = cfg.get("logout")
        self._logout = logout_value is True or (isinstance(logout_value, str) and logout_value.strip().lower() == "true")
        if self._logout:
            self._visitor_value = self._visitor_cookie = ""
            self._visitor_fetched = self._visitor_refetched = False
            self._auth_visitor_value = self._auth_visitor_cookie = self._auth_visitor_tag = ""
            self._auth_visitor_fetched = False
            self._sts_value = None
            self._token_value = self._token_tag = ""
            self._token_refreshed = False
            with self._lock:
                self._local_store.pop("yt:refresh", None)
                self._local_store.pop("yt:device", None)
                self._cache.clear()

    def _page_of(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _host_key(self):
        return re.sub(r"[^0-9A-Za-z]", "_", self.siteUrl)

    def _refresh_token(self):
        if self._logout:
            return ""
        with self._lock:
            stored = self._local_store.get("yt:refresh")
        return str(stored).strip() if stored else self._ext_refresh

    def _refresh_tag(self, refresh):
        return hashlib.md5(str(refresh).encode("utf-8")).hexdigest()[:10]

    def _account_tag(self):
        refresh = self._refresh_token()
        return self._refresh_tag(refresh) if refresh else "guest"

    def _is_logged_in(self):
        return bool(self._refresh_token())

    def _kv_get(self, key, ttl_ms):
        now = time.time() * 1000.0
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            exp, val = entry
            if now > exp:
                self._cache.pop(key, None)
                return None
            return val

    def _kv_set(self, key, ttl_ms, value):
        with self._lock:
            self._cache[key] = (time.time() * 1000.0 + float(ttl_ms or 0), value)

    def _kv_del(self, key):
        with self._lock:
            self._cache.pop(key, None)

    def _browse_cached(self, browse_id, use_auth=False):
        key = "yt:browse:" + self._host_key() + ":" + browse_id
        if use_auth:
            key += ":" + self._account_tag()
        cached = self._kv_get(key, 1800000)
        if cached is not None:
            return cached
        data = self._innertube("browse", {"browseId": browse_id}, "TVHTML5", use_auth)
        self._kv_set(key, 1800000, data)
        return data

    def _browse_peek(self, browse_id, use_auth=False):
        key = "yt:browse:" + self._host_key() + ":" + browse_id
        if use_auth:
            key += ":" + self._account_tag()
        return self._kv_get(key, 1800000)

    def _page_token_get(self, key, page):
        state = self._kv_get(key + ":" + self._host_key(), 1800000)
        if isinstance(state, dict):
            tok = (state.get("tokens") or {}).get(str(page))
            if tok:
                return str(tok)
        return ""

    def _page_token_set(self, key, page, token):
        full_key = key + ":" + self._host_key()
        state = self._kv_get(full_key, 1800000)
        if not isinstance(state, dict):
            state = {"tokens": {}}
        tokens = dict(state.get("tokens") or {})
        tokens[str(page)] = token
        state["tokens"] = tokens
        self._kv_set(full_key, 1800000, state)

    def _limit_get(self, key):
        val = self._kv_get("yt:lim:" + key + ":" + self._host_key(), 1800000)
        try:
            return int(val)
        except Exception:
            return 0

    def _limit_set(self, key, value):
        if value:
            self._kv_set("yt:lim:" + key + ":" + self._host_key(), 1800000, int(value))

    def _parse_set_cookie(self, resp):
        headers = (resp or {}).get("headers") or {}
        raw = None
        for k, v in headers.items():
            if str(k).lower() == "set-cookie":
                raw = v
                break
        if not raw:
            return ""
        values = raw if isinstance(raw, list) else [raw]
        pairs, order = {}, []
        for item in values:
            for part in re.split(r",\s*(?=[A-Za-z0-9_\-]+=)", str(item or "")):
                pair = part.split(";", 1)[0].strip()
                if "=" not in pair:
                    continue
                name, val = pair.split("=", 1)
                name = name.strip()
                if name and name not in pairs:
                    order.append(name)
                pairs[name] = val.strip()
        return "; ".join(n + "=" + pairs[n] for n in order)

    def _capture_cookie(self, resp, auth_key=""):
        cookie = self._parse_set_cookie(resp)
        if not cookie:
            return
        if auth_key:
            self._auth_visitor_cookie = cookie
            self._kv_set(auth_key, 21600000, cookie)
        else:
            self._visitor_cookie = cookie
            self._kv_set("yt:vcookie:" + self._host_key(), 21600000, cookie)

    def _visitor_refetch(self):
        if self._visitor_refetched:
            return self._visitor_value
        self._visitor_refetched = True
        self._visitor_fetched = False
        self._auth_visitor_fetched = False
        value = self._visitor(True)
        self._auth_visitor(True)
        return value

    def _visitor(self, force=False):
        if self._visitor_fetched:
            return self._visitor_value
        if not force and self._visitor_value:
            return self._visitor_value
        key = "yt:visitor:" + self._host_key()
        if not force:
            cached = self._kv_get(key, 21600000)
            if cached and str(cached) != "None":
                self._visitor_value = str(cached)
                cookie = self._kv_get("yt:vcookie:" + self._host_key(), 21600000)
                if cookie:
                    self._visitor_cookie = str(cookie)
                return self._visitor_value
        self._visitor_fetched = True
        try:
            try:
                value = self._fetch_visitor(self.siteUrl + "/tv", TV_UA)
            except Exception:
                value = self._fetch_visitor(self.siteUrl + "/", WEB_UA)
        except Exception:
            return self._visitor_value
        self._visitor_value = value
        self._kv_set(key, 21600000, value)
        return value

    def _auth_visitor(self, force=False):
        if not self._is_logged_in():
            return ""
        tag = self._account_tag()
        if tag != self._auth_visitor_tag:
            self._auth_visitor_tag = tag
            self._auth_visitor_value = self._auth_visitor_cookie = ""
            self._auth_visitor_fetched = False
        if self._auth_visitor_fetched:
            return self._auth_visitor_value
        if not force and self._auth_visitor_value:
            return self._auth_visitor_value
        key = "yt:avisitor:" + self._host_key() + ":" + tag
        ckey = "yt:acookie:" + self._host_key() + ":" + tag
        if not force:
            cached = self._kv_get(key, 21600000)
            if cached and str(cached) != "None":
                self._auth_visitor_value = str(cached)
                cookie = self._kv_get(ckey, 21600000)
                if cookie:
                    self._auth_visitor_cookie = str(cookie)
                return self._auth_visitor_value
        token = self._access_token()
        if not token:
            return ""
        self._auth_visitor_fetched = True
        try:
            value = self._fetch_visitor(self.siteUrl + "/tv", TV_UA, token, ckey)
        except Exception:
            return self._auth_visitor_value
        self._auth_visitor_value = value
        self._kv_set(key, 21600000, value)
        return value

    def _fetch_visitor(self, url, ua, token="", auth_key=""):
        headers = {"User-Agent": ua, "Accept-Language": "zh-CN,zh;q=0.9"}
        if token:
            headers["Authorization"] = "Bearer " + token
        resp = self._http_req(url, {"method": "GET", "headers": headers, "timeout": 8000})
        if resp.get("error"):
            raise RuntimeError(str(resp["error"]))
        code = resp.get("code") or 0
        if code and (code < 200 or code >= 300):
            raise RuntimeError("HTTP %s" % code)
        m = re.search(r'"visitorData":"([^"]+)"', str(resp.get("content") or ""))
        if not m:
            raise RuntimeError("no visitorData")
        self._capture_cookie(resp, auth_key)
        return m.group(1)

    def _access_token(self, force=False):
        refresh = self._refresh_token()
        if not refresh:
            return ""
        tag = self._refresh_tag(refresh)
        if tag != self._token_tag:
            self._token_tag = tag
            self._token_value = ""
            self._token_refreshed = False
        if force and self._token_refreshed:
            return self._token_value
        if not force and self._token_value:
            return self._token_value
        key = "yt:access:" + tag
        if not force:
            cached = self._kv_get(key, 3540000)
            if cached:
                self._token_value = str(cached)
                return self._token_value
        if force:
            self._token_refreshed = True
        body = {
            "refresh_token": refresh,
            "client_id": OAUTH_CLIENT_ID,
            "client_secret": OAUTH_CLIENT_SECRET,
            "grant_type": "refresh_token",
        }
        url = self.siteUrl + "/o/oauth2/token"
        token = ""
        for ptype in ("json", "form"):
            try:
                resp = self._http_req(url, {"method": "POST", "postType": ptype, "data": body, "headers": {"User-Agent": TV_UA}, "timeout": 8000})
                data = json.loads(str(resp.get("content") or "{}"))
                token = str(data.get("access_token") or "")
                if token:
                    break
            except Exception:
                token = ""
        if not token:
            if not force:
                self._kv_del(key)
            return self._token_value if force else ""
        self._token_value = token
        self._kv_set(key, 3540000, token)
        self._auth_visitor_fetched = False
        self._auth_visitor_value = self._auth_visitor_cookie = ""
        self._kv_del("yt:avisitor:" + self._host_key() + ":" + self._account_tag())
        self._kv_del("yt:acookie:" + self._host_key() + ":" + self._account_tag())
        return token

    def _client_ua(self, kind):
        if kind == "VISIONOS":
            return VIS_UA
        if kind == "ANDROID":
            return AND_UA
        if kind == "ANDROID_VR":
            return VR_UA
        if kind == "IOS":
            return IOS_UA
        if kind in ("TV_TIZEN", "TV_SIMPLY"):
            return TIZEN_UA
        if kind in ("MWEB", "WEB_EMBED"):
            return VIS_UA
        if kind in ("WEB", "WEB_REMIX"):
            return WEB_UA
        return TV_UA

    def _client_nv(self, kind):
        table = {
            "TVHTML5": ("TVHTML5", "7.20260901.15.00"),
            "VISIONOS": ("VISIONOS", "1.02"),
            "ANDROID": ("ANDROID", "20.10.38"),
            "ANDROID_VR": ("28", "1.60.19"),
            "TV_TIZEN": ("TVHTML5", "5.20150304"),
            "TV_SIMPLY": ("TVHTML5_SIMPLY", "1.0"),
            "MWEB": ("2", "2.20261202.00.00"),
            "IOS": ("IOS", "21.26.4"),
            "WEB": ("WEB", "2.20251201.00.00"),
            "WEB_REMIX": ("WEB_REMIX", "1.20251201.00.00"),
        }
        return table.get(kind, table["TVHTML5"])

    def _client_context(self, kind, visitor):
        if kind == "VISIONOS":
            client = {"hl": HL, "gl": GL, "clientName": "VISIONOS", "clientVersion": "1.02", "deviceMake": "Apple", "deviceModel": "RealityDevice17,1", "osName": "visionOS", "osVersion": "26.5.23O471"}
        elif kind == "ANDROID":
            client = {"hl": HL, "gl": GL, "clientName": "ANDROID", "clientVersion": "20.10.38", "deviceMake": "Google", "deviceModel": "Pixel 8", "osName": "Android", "osVersion": "14", "androidSdkVersion": 34}
        elif kind == "ANDROID_VR":
            client = {"hl": HL, "gl": GL, "clientName": "ANDROID_VR", "clientVersion": "1.60.19", "deviceMake": "Oculus", "deviceModel": "Quest 3", "osName": "Android", "osVersion": "12", "androidSdkVersion": 32}
        elif kind == "TV_TIZEN":
            client = {"hl": HL, "gl": GL, "clientName": "TVHTML5", "clientVersion": "5.20150304"}
        elif kind == "TV_SIMPLY":
            client = {"hl": HL, "gl": GL, "clientName": "TVHTML5_SIMPLY", "clientVersion": "1.0"}
        elif kind == "MWEB":
            client = {"hl": HL, "gl": GL, "clientName": "MWEB", "clientVersion": "2.20261202.00.00", "platform": "MOBILE", "userAgent": VIS_UA}
        elif kind == "IOS":
            client = {"hl": HL, "gl": GL, "clientName": "IOS", "clientVersion": "21.26.4", "deviceMake": "Apple", "deviceModel": "iPhone16,2", "osName": "iPhone", "osVersion": "18.3.2.22D82"}
        elif kind == "WEB_REMIX":
            client = {"hl": HL, "gl": GL, "clientName": "WEB_REMIX", "clientVersion": "1.20251201.00.00", "platform": "DESKTOP", "clientFormFactor": "UNKNOWN_FORM_FACTOR", "browserName": "Chrome", "browserVersion": "131.0.0.0", "utcOffsetMinutes": 480, "timeZone": "Asia/Shanghai", "originalUrl": "https://music.youtube.com/"}
        elif kind == "WEB":
            client = {"hl": HL, "gl": GL, "clientName": "WEB", "clientVersion": "2.20251201.00.00", "platform": "DESKTOP", "clientFormFactor": "UNKNOWN_FORM_FACTOR", "browserName": "Chrome", "browserVersion": "131.0.0.0", "utcOffsetMinutes": 480, "timeZone": "Asia/Shanghai", "originalUrl": "https://www.youtube.com/"}
        else:
            client = {"hl": HL, "gl": GL, "clientName": "TVHTML5", "clientVersion": "7.20260901.15.00", "tvAppInfo": {"appQuality": "TV_APP_QUALITY_FULL_ANIMATION", "zylonLeftNav": True}, "webpSupport": False, "animatedWebpSupport": True}
        if visitor:
            client["visitorData"] = visitor
        context = {"client": client}
        if kind in ("WEB", "WEB_REMIX"):
            context["request"] = {"useSsl": True, "internalExperimentFlags": [], "consistencyTokenJars": []}
            context["user"] = {"lockedSafetyMode": False}
        return context

    def _innertube_item(self, endpoint, body, kind, visitor, token, no_cookie=False):
        num, ver = self._client_nv(kind)
        payload = dict(body)
        payload["context"] = self._client_context(kind, visitor)
        headers = {
            "Content-Type": "application/json",
            "User-Agent": self._client_ua(kind),
            "X-YouTube-Client-Name": num,
            "X-YouTube-Client-Version": ver,
            "Origin": self.siteUrl,
            "Referer": self.siteUrl + "/",
        }
        if visitor:
            headers["X-Goog-Visitor-Id"] = visitor
        if not no_cookie:
            if visitor and visitor == self._auth_visitor_value and self._auth_visitor_cookie:
                headers["Cookie"] = self._auth_visitor_cookie
            elif self._visitor_cookie:
                headers["Cookie"] = self._visitor_cookie
        if token:
            headers["Authorization"] = "Bearer " + token
            headers["X-Goog-AuthUser"] = "0"
        return {
            "url": self.siteUrl + "/youtubei/v1/" + endpoint + "?prettyPrint=false",
            "options": {"method": "POST", "postType": "json", "data": payload, "headers": headers, "timeout": 8000},
        }

    def _innertube(self, endpoint, body, kind, use_auth=False):
        token = ""
        if use_auth:
            token = self._access_token()
            if not token and self._refresh_token():
                raise RuntimeError("登录令牌已失效，请在「登录账号」分类重新登录")
        visitor = self._visitor()
        auth_visitor = self._auth_visitor() if use_auth else ""
        cur_visitor = auth_visitor if (use_auth and auth_visitor) else visitor
        retried_visitor = retried_auth = retried_novisitor = novisitor = False
        while True:
            item = self._innertube_item(endpoint, body, kind, cur_visitor, token if use_auth else "", novisitor)
            resp = self._http_req(item["url"], item["options"])
            status = resp.get("code") or 0
            if resp.get("error") and not status:
                raise _HttpError(0)
            if status in (400, 403) and not retried_visitor:
                retried_visitor = True
                fresh = self._auth_visitor(True) if (use_auth and auth_visitor and cur_visitor == auth_visitor) else self._visitor(True)
                if fresh and fresh != cur_visitor:
                    time.sleep(0.6)
                    if use_auth and auth_visitor and cur_visitor == auth_visitor:
                        auth_visitor = fresh
                    else:
                        visitor = fresh
                    cur_visitor = fresh
                    continue
            if status == 400 and use_auth and not retried_novisitor and cur_visitor:
                retried_novisitor = novisitor = True
                cur_visitor = ""
                continue
            if status == 401 and use_auth and not retried_auth:
                retried_auth = True
                token = self._access_token(True)
                if token:
                    fresh = self._auth_visitor()
                    if fresh:
                        auth_visitor = cur_visitor = fresh
                        novisitor = False
                continue
            if status < 200 or status >= 300:
                raise _HttpError(status)
            content = resp.get("content")
            try:
                data = json.loads(content) if isinstance(content, str) else content
            except Exception:
                raise _HttpError(status)
            if not isinstance(data, dict):
                raise _HttpError(status)
            err = data.get("error")
            if isinstance(err, dict) and err.get("message"):
                raise RuntimeError("YouTube 接口错误：" + str(err["message"]))
            return data

    def _tile_item(self, tile):
        if not isinstance(tile, dict):
            return None
        on_tap = tile.get("onSelectCommand") or {}
        endpoint = on_tap.get("watchEndpoint") or on_tap.get("browseEndpoint") or {}
        cid = str(tile.get("contentId") or endpoint.get("videoId") or endpoint.get("browseId") or "")
        ctype = str(tile.get("contentType") or "")
        header = (tile.get("header") or {}).get("tileHeaderRenderer") or {}
        thumbs = header.get("thumbnail") or []
        if isinstance(thumbs, dict):
            thumbs = thumbs.get("thumbnails") or []
        poster, ratio = _widest_thumb(thumbs), _thumb_ratio(thumbs)
        dur, live = "", False
        for ov in header.get("thumbnailOverlays") or []:
            status = (ov or {}).get("thumbnailOverlayTimeStatusRenderer") or {}
            if status:
                if str(status.get("style") or "") == "LIVE":
                    live = True
                dur = _text_of(status.get("text"))
        meta = (tile.get("metadata") or {}).get("tileMetadataRenderer") or {}
        title = _text_of(meta.get("title")) or cid
        lines = meta.get("lines") or []
        channel = _text_of((((lines[0] or {}).get("lineRenderer", {}).get("items") or [{}])[0] or {}).get("lineItemRenderer", {}).get("text")) if lines else ""
        views = _text_of((((lines[1] or {}).get("lineRenderer", {}).get("items") or [{}])[0] or {}).get("lineItemRenderer", {}).get("text")) if len(lines) > 1 else ""
        if ctype in ("TILE_CONTENT_TYPE_PLAYLIST", "PLAYLIST"):
            if cid.startswith("VL"):
                cid = cid[2:]
            return {"id": "pl:" + cid, "title": title, "poster": poster, "ratio": ratio, "kind": "playlist", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""} if cid else None
        if ctype in ("TILE_CONTENT_TYPE_CHANNEL", "CHANNEL"):
            return {"id": "ch:" + cid, "title": title, "poster": poster, "ratio": ratio, "kind": "channel", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""} if cid.startswith("UC") else None
        if not VID_RE.match(cid):
            return None
        return {"id": cid, "title": title, "poster": poster, "ratio": ratio, "kind": "video", "vid": cid, "live": live, "short": 0, "channel": channel, "dur": dur, "views": views}

    def _lockup_item(self, lockup):
        if not isinstance(lockup, dict):
            return None
        cid = str(lockup.get("contentId") or "")
        ctype = str(lockup.get("contentType") or "")
        if ctype == "LOCKUP_CONTENT_TYPE_SHOW":
            return None
        thumb_view = (lockup.get("contentImage") or {}).get("thumbnailViewModel") or {}
        thumbs = (thumb_view.get("image") or {}).get("sources") or []
        poster, ratio = _widest_thumb(thumbs), _thumb_ratio(thumbs)
        dur, live, short = "", False, 0
        for ov in thumb_view.get("overlays") or []:
            for b in ((ov or {}).get("thumbnailBottomOverlayViewModel") or {}).get("badges") or []:
                badge = (b or {}).get("thumbnailBadgeViewModel") or {}
                if badge:
                    if str(badge.get("badgeStyle") or "") == "THUMBNAIL_OVERLAY_BADGE_STYLE_LIVE":
                        live = True
                    if badge.get("text"):
                        dur = str(badge["text"])
        lmeta = (lockup.get("metadata") or {}).get("lockupMetadataViewModel") or {}
        title = _text_of(lmeta.get("title")) or cid
        rows = ((lmeta.get("metadata") or {}).get("contentMetadataViewModel") or {}).get("metadataRows") or []
        channel = _text_of((((rows[0] or {}).get("metadataParts") or [{}])[0] or {}).get("text")) if rows else ""
        views = _text_of((((rows[1] or {}).get("metadataParts") or [{}])[0] or {}).get("text")) if len(rows) > 1 else ""
        if ctype == "LOCKUP_CONTENT_TYPE_PLAYLIST":
            return {"id": "pl:" + cid, "title": title, "poster": poster, "ratio": ratio, "kind": "playlist", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""}
        if ctype == "LOCKUP_CONTENT_TYPE_CHANNEL":
            return {"id": "ch:" + cid, "title": title, "poster": poster, "ratio": ratio, "kind": "channel", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""} if cid.startswith("UC") else None
        if ctype == "LOCKUP_CONTENT_TYPE_SHORT":
            short = 1
        if not VID_RE.match(cid):
            return None
        return {"id": cid, "title": title, "poster": poster, "ratio": ratio, "kind": "video", "vid": cid, "live": live, "short": short, "channel": channel, "dur": dur, "views": views}

    def _video_renderer_item(self, vr):
        if not isinstance(vr, dict):
            return None
        cid = str(vr.get("videoId") or "")
        if not VID_RE.match(cid):
            return None
        thumbs = (vr.get("thumbnail") or {}).get("thumbnails") or []
        live = False
        for badge in vr.get("badges") or []:
            md = (badge or {}).get("metadataBadgeRenderer") or {}
            if str(md.get("style") or "") == "BADGE_STYLE_TYPE_LIVE_NOW" or "直播" in _text_of(md.get("label")):
                live = True
        dur = _text_of(vr.get("lengthText"))
        for ov in vr.get("thumbnailOverlays") or []:
            status = (ov or {}).get("thumbnailOverlayTimeStatusRenderer") or {}
            if str(status.get("style") or "") == "LIVE":
                live = True
                dur = dur or _text_of(status.get("text"))
        channel = _text_of(vr.get("ownerText")) or _text_of(vr.get("longBylineText")) or _text_of(vr.get("shortBylineText"))
        views = _text_of(vr.get("viewCountText")) or _text_of(vr.get("shortViewCountText"))
        return {"id": cid, "title": _text_of(vr.get("title")) or cid, "poster": _widest_thumb(thumbs), "ratio": _thumb_ratio(thumbs), "kind": "video", "vid": cid, "live": live, "short": 0, "channel": channel, "dur": dur, "views": views}

    def _channel_renderer_item(self, cr):
        if not isinstance(cr, dict):
            return None
        cid = str(cr.get("channelId") or "")
        if not cid.startswith("UC"):
            return None
        thumbs = (cr.get("thumbnail") or {}).get("thumbnails") or []
        return {"id": "ch:" + cid, "title": _text_of(cr.get("title")) or cid, "poster": _widest_thumb(thumbs), "ratio": _thumb_ratio(thumbs), "kind": "channel", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""}

    def _playlist_renderer_item(self, pr):
        if not isinstance(pr, dict):
            return None
        cid = str(pr.get("playlistId") or "")
        if not cid:
            return None
        raw_thumbs = pr.get("thumbnails")
        thumbs = ((raw_thumbs[0] or {}).get("thumbnails") or []) if (isinstance(raw_thumbs, list) and raw_thumbs) else ((pr.get("thumbnail") or {}).get("thumbnails") or [])
        return {"id": "pl:" + cid, "title": _text_of(pr.get("title")) or cid, "poster": _widest_thumb(thumbs), "ratio": _thumb_ratio(thumbs), "kind": "playlist", "vid": "", "live": False, "short": 0, "channel": "", "dur": "", "views": ""}

    def _collect_items(self, node, out, seen, depth=0):
        if node is None or depth > 60:
            return
        if isinstance(node, list):
            for child in node:
                self._collect_items(child, out, seen, depth + 1)
            return
        if not isinstance(node, dict):
            return
        item = None
        for key, fn in (
            ("tileRenderer", self._tile_item),
            ("lockupViewModel", self._lockup_item),
            ("videoRenderer", self._video_renderer_item),
            ("gridVideoRenderer", self._video_renderer_item),
            ("playlistVideoRenderer", self._video_renderer_item),
            ("compactVideoRenderer", self._video_renderer_item),
            ("channelRenderer", self._channel_renderer_item),
            ("playlistRenderer", self._playlist_renderer_item),
        ):
            if key in node:
                item = fn(node.get(key))
                break
        if item and item["id"] not in seen:
            seen[item["id"]] = True
            out.append(item)
        for value in node.values():
            self._collect_items(value, out, seen, depth + 1)

    def _parse_items(self, resp):
        out, seen = [], {}
        self._collect_items(resp, out, seen)
        return out

    def _find_continuation(self, node, depth=0):
        if node is None or depth > 60:
            return ""
        if isinstance(node, list):
            for child in node:
                token = self._find_continuation(child, depth + 1)
                if token:
                    return token
            return ""
        if not isinstance(node, dict):
            return ""
        ncd = node.get("nextContinuationData")
        if isinstance(ncd, dict) and ncd.get("continuation"):
            return str(ncd["continuation"])
        cmd = node.get("continuationCommand")
        if isinstance(cmd, dict) and cmd.get("token"):
            return str(cmd["token"])
        for value in node.values():
            token = self._find_continuation(value, depth + 1)
            if token:
                return token
        return ""

    def _section_list(self, resp):
        try:
            return resp["contents"]["tvBrowseRenderer"]["content"]["tvSurfaceContentRenderer"]["content"]["sectionListRenderer"]
        except Exception:
            return None

    def _section_token(self, resp):
        section = self._section_list(resp)
        if isinstance(section, dict):
            conts = section.get("continuations") or []
            if conts:
                ncd = (conts[0] or {}).get("nextContinuationData") or {}
                if ncd.get("continuation"):
                    return str(ncd["continuation"])
        return self._find_continuation(resp)

    def _shelves_of(self, resp):
        shelves = []
        section = self._section_list(resp)
        if not isinstance(section, dict):
            return shelves
        for entry in section.get("contents") or []:
            shelf = (entry or {}).get("shelfRenderer")
            if not isinstance(shelf, dict):
                continue
            header = shelf.get("header") or shelf.get("headerRenderer") or {}
            shelf_header = header.get("shelfHeaderRenderer") or {}
            lockup = (shelf_header.get("avatarLockup") or {}).get("avatarLockupRenderer") or {}
            title = _text_of(lockup.get("title")) or _text_of((header.get("avatarLockupRenderer") or {}).get("title")) or _text_of(shelf_header.get("title"))
            items, seen = [], {}
            self._collect_items(shelf.get("content"), items, seen)
            shelves.append({"title": title, "items": items})
        return shelves

    def _card(self, item):
        ratio = item.get("ratio") or _url_ratio(item.get("poster")) or 1.78
        kind = item.get("kind")
        if kind == "playlist":
            remarks = BRAND_NAME + " | 播放列表"
        elif kind == "channel":
            remarks = BRAND_NAME + " | 频道"
        else:
            remarks = _status_of(item.get("dur"), item.get("live"), item.get("channel"), item.get("views"))
        return {"vod_id": str(item.get("id") or ""), "vod_name": str(item.get("title") or item.get("id") or ""), "vod_pic": str(item.get("poster") or ""), "vod_remarks": remarks, "style": {"type": "rect", "ratio": ratio}}

    def _cards(self, items):
        return [self._card(item) for item in items]

    def _page_result(self, page, cards, has_next, limit):
        n = len(cards)
        lim = limit or n or 20
        if n == 0:
            return {"list": [], "page": page, "pagecount": 1 if page <= 1 else page, "limit": lim, "total": 0 if page <= 1 else (page - 1) * lim}
        if has_next:
            total = (page - 1) * lim + n if n < lim else page * lim
            return {"list": cards, "page": page, "pagecount": page + 1, "limit": lim, "total": total}
        return {"list": cards, "page": page, "pagecount": page, "limit": lim, "total": (page - 1) * lim + n}

    def _cat_by_id(self, tid):
        for cat in LOGIN_CATS:
            if cat["id"] == tid:
                found = dict(cat)
                found["login"] = True
                return found
        for cat in TOPICS:
            if cat["id"] == tid:
                return dict(cat)
        return None

    def homeContent(self, filter):
        logged = self._is_logged_in()
        classes = ([{"type_id": c["id"], "type_name": c["name"]} for c in LOGIN_CATS] if logged else []) + [{"type_id": c["id"], "type_name": c["name"]} for c in TOPICS]
        classes.append({"type_id": "shorts", "type_name": "Shorts"})
        classes.append({"type_id": "login", "type_name": "🔑 账号（已登录）" if logged else "🔑 登录账号"})
        result = {"class": classes}
        if filter:
            filters = {}
            for cat in TOPICS:
                rows = [{"key": fdef["key"], "name": fdef["name"], "value": [{"n": o["name"], "v": o["value"]} for o in fdef["options"]]} for fdef in (cat.get("filtersDef") or [])]
                if cat.get("browseId"):
                    cached = self._browse_peek(cat["browseId"], False)
                    if cached is not None:
                        shelves = self._shelves_of(cached)
                        if len(shelves) > 1:
                            opts = [{"n": "全部", "v": ""}] + [{"n": s["title"], "v": str(i)} for i, s in enumerate(shelves) if s["title"]]
                            if len(opts) > 1:
                                rows.append({"key": "shelf", "name": "货架", "value": opts})
                if rows:
                    filters[cat["id"]] = rows
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        items = []
        if self._is_logged_in():
            try:
                items = self._parse_items(self._browse_cached("default", True))
            except Exception:
                items = []
            if not items:
                try:
                    items = self._parse_items(self._innertube("browse", {"browseId": "FEwhat_to_watch"}, "WEB", True))
                except Exception:
                    items = []
        if not items:
            try:
                items = self._parse_items(self._browse_cached("FEtopics_music", False))
            except Exception:
                items = []
        return {"list": self._cards(items[:24])}

    def _search_body(self, kw, sp):
        body = {"query": kw}
        if sp:
            body["params"] = sp
        return body

    def _walk_search_token(self, token_key, kw, sp, target_page):
        resp = self._innertube("search", self._search_body(kw, sp), "TVHTML5", False)
        token = self._find_continuation(resp)
        self._page_token_set(token_key, 2, token)
        page = 2
        while page < target_page and token:
            resp = self._innertube("search", {"continuation": token}, "TVHTML5", False)
            token = self._find_continuation(resp)
            self._page_token_set(token_key, page + 1, token)
            page += 1
        return token if page == target_page else ""

    def _search_chain_page(self, chain_key, kw, sp, chain_page):
        token_key = "yt:pg:cat:" + chain_key
        token = ""
        if chain_page > 1:
            token = self._page_token_get(token_key, chain_page) or self._walk_search_token(token_key, kw, sp, chain_page)
            if not token:
                return [], False
        resp = self._innertube("search", {"continuation": token} if token else self._search_body(kw, sp), "TVHTML5", False)
        next_tok = self._find_continuation(resp)
        self._page_token_set(token_key, chain_page + 1, next_tok)
        return self._parse_items(resp), bool(next_tok)

    def _search_cat_page(self, cat, page):
        sp = "EgJAAQ==" if cat.get("liveSp") else "EgIQAQ=="
        suffix = (":" + str(cat["keySuffix"])) if cat.get("keySuffix") else ""
        seen_key, rot_key = "yt:seen:cat:" + cat["id"] + suffix, "yt:rot:cat:" + cat["id"] + suffix
        kws = cat.get("kws") or [cat.get("kw") or ""]
        state = self._kv_get(rot_key, 3600000)
        use_state = isinstance(state, dict) and page > 1 and page == (state.get("lastPage") or 0) + 1
        idx, chain_page = (state.get("idx") or 0, state.get("chainPage") or 1) if use_state else (0, page)
        seen_arr = list(self._kv_get(seen_key, 3600000) or []) if use_state else []
        seen = {sid: True for sid in seen_arr}
        out, guard, next_idx, next_chain = [], 0, idx, chain_page
        while not out and guard < len(kws) + 1:
            guard += 1
            kw_idx = idx % len(kws)
            items, has_next = self._search_chain_page(cat["id"] + suffix + ":" + str(kw_idx), kws[kw_idx], sp, chain_page)
            for item in items:
                if (cat.get("liveOnly") and not item.get("live")) or item["id"] in seen:
                    continue
                seen[item["id"]] = True
                seen_arr.append(item["id"])
                out.append(item)
            if out:
                if has_next:
                    next_idx, next_chain = kw_idx, chain_page + 1
                else:
                    next_idx, next_chain = kw_idx + 1, 1
                    if next_idx >= len(kws):
                        next_idx = 0
                        seen_arr = seen_arr[-300:]
                break
            idx, chain_page = kw_idx + 1, 1
            next_idx, next_chain = idx, 1
            if idx >= len(kws):
                idx = next_idx = 0
                seen_arr = seen_arr[-300:]
                seen = {sid: True for sid in seen_arr}
        self._kv_set(seen_key, 3600000, seen_arr[-2000:])
        self._kv_set(rot_key, 3600000, {"idx": next_idx, "chainPage": next_chain, "lastPage": page})
        limit_key = "cat:" + cat["id"] + suffix
        limit = self._limit_get(limit_key)
        if out and not limit:
            limit = len(out)
            self._limit_set(limit_key, limit)
        return out, bool(out), limit

    def _next_chain_page(self, cat, page):
        state_key = "yt:next:" + cat["id"] + ":" + self._account_tag()
        state = self._kv_get(state_key, 3600000)
        if not isinstance(state, dict):
            state = {"seeds": [], "seen": []}
        seeds, seen_arr = list(state.get("seeds") or []), list(state.get("seen") or [])
        seen = {sid: True for sid in seen_arr}
        out, tries = [], 0
        while len(out) < 10 and seeds and tries < 3:
            tries += 1
            try:
                resp = self._innertube("next", {"videoId": seeds.pop(0)}, "TVHTML5", True)
            except Exception:
                continue
            for item in self._parse_items(resp):
                if item["id"] in seen:
                    continue
                seen[item["id"]] = True
                seen_arr.append(item["id"])
                out.append(item)
                if item.get("vid") and len(seeds) < 30:
                    seeds.append(item["vid"])
        self._kv_set(state_key, 3600000, {"seeds": seeds, "seen": seen_arr[-2000:]})
        limit_key = "cat:" + cat["id"]
        limit = self._limit_get(limit_key)
        if out and not limit:
            limit = len(out)
            self._limit_set(limit_key, limit)
        return out, bool(out), limit

    def _login_web_browse(self, cat):
        web_id = {"home_rec": "FEwhat_to_watch", "playlists": "FEplaylists"}.get(cat["id"], cat["browseId"])
        key = "yt:browseweb:" + self._host_key() + ":" + web_id + ":" + self._account_tag()
        try:
            web_resp = self._kv_get(key, 1800000)
            if web_resp is None:
                web_resp = self._innertube("browse", {"browseId": web_id}, "WEB", True)
                self._kv_set(key, 1800000, web_resp)
        except Exception:
            return [], ""
        web_tok = self._find_continuation(web_resp)
        return self._parse_items(web_resp), ("W:" + web_tok) if web_tok else ""

    def _walk_to_page(self, token_key, token, page, use_auth):
        walk_page = 2
        while walk_page < page and token:
            kind = "WEB" if token.startswith("W:") else "TVHTML5"
            raw_tok = token[2:] if token.startswith("W:") else token
            walk_resp = self._innertube("browse", {"continuation": raw_tok}, kind, use_auth)
            token = self._find_continuation(walk_resp)
            if token and kind == "WEB":
                token = "W:" + token
            self._page_token_set(token_key, walk_page + 1, token)
            walk_page += 1
        return token if walk_page >= page else ""

    def _topic_category(self, cat, page, filters):
        use_auth = bool(cat.get("login"))
        pg_key = "yt:pg:cat:" + cat["id"] + (":" + self._account_tag() if use_auth else "")
        shelf_sel, genre = str(filters.get("shelf") or ""), str(filters.get("genre") or "")
        if cat.get("searchOnly"):
            if genre:
                return self._search_cat_page({"id": cat["id"], "kw": genre, "kws": [genre], "liveSp": cat.get("liveSp"), "liveOnly": cat.get("liveOnly"), "keySuffix": "g:" + genre}, page)
            return self._search_cat_page(cat, page)
        if page == 1:
            resp = self._browse_cached(cat["browseId"], use_auth)
            shelves = self._shelves_of(resp)
            if shelf_sel:
                try:
                    shelf_idx = int(shelf_sel)
                except Exception:
                    shelf_idx = -1
                if 0 <= shelf_idx < len(shelves):
                    items = shelves[shelf_idx]["items"]
                    self._kv_set("yt:seen:cat:" + cat["id"] + ":shelf" + str(shelf_idx), 3600000, [i["id"] for i in items])
                    self._limit_set("cat:" + cat["id"] + ":shelf" + str(shelf_idx), len(items))
                    return items, bool(items), len(items)
                return [], False, self._limit_get("cat:" + cat["id"])
            items, token = self._parse_items(resp), self._section_token(resp)
            if token:
                self._page_token_set(pg_key, 2, token)
            if use_auth and (not items or not token):
                web_items, wtoken = self._login_web_browse(cat)
                if not items and web_items:
                    items = web_items
                if wtoken and (not token or not items):
                    self._page_token_set(pg_key, 2, wtoken)
                    token = wtoken
            if not use_auth and cat.get("kw"):
                self._kv_set("yt:seen:cat:" + cat["id"], 3600000, [i["id"] for i in items])
            if use_auth and cat["id"] in ("home_rec", "subs") and items:
                self._kv_set("yt:next:" + cat["id"] + ":" + self._account_tag(), 3600000, {"seeds": [i["vid"] for i in items if i.get("vid")][:30], "seen": [i["id"] for i in items]})
            has_next = bool(token) or (bool(items) and (use_auth or bool(cat.get("kw"))))
            self._limit_set("cat:" + cat["id"], len(items))
            return items, has_next, len(items)
        if shelf_sel:
            resp = self._browse_cached(cat["browseId"], use_auth)
            shelves = self._shelves_of(resp)
            try:
                shelf_idx = int(shelf_sel)
            except Exception:
                shelf_idx = -1
            if 0 <= shelf_idx < len(shelves) and shelves[shelf_idx]["title"]:
                return self._search_cat_page({"id": cat["id"], "kw": shelves[shelf_idx]["title"], "kws": [shelves[shelf_idx]["title"]], "liveSp": cat.get("liveSp"), "liveOnly": cat.get("liveOnly"), "keySuffix": "shelf" + str(shelf_idx)}, page - 1)
            return [], False, self._limit_get("cat:" + cat["id"])
        token = self._page_token_get(pg_key, page)
        if not token:
            resp = self._browse_cached(cat["browseId"], use_auth)
            token = self._section_token(resp)
            if token:
                self._page_token_set(pg_key, 2, token)
                token = self._walk_to_page(pg_key, token, page, use_auth)
            if not token and use_auth:
                _web_items, wtoken = self._login_web_browse(cat)
                if wtoken:
                    self._page_token_set(pg_key, 2, wtoken)
                    token = self._walk_to_page(pg_key, wtoken, page, use_auth)
        limit = self._limit_get("cat:" + cat["id"])
        if not token:
            if use_auth and cat["id"] in ("home_rec", "subs"):
                return self._next_chain_page(cat, page)
            return self._search_cat_page(cat, page - 1) if (not use_auth and cat.get("kw")) else ([], False, limit)
        kind = "WEB" if token.startswith("W:") else "TVHTML5"
        raw_tok = token[2:] if token.startswith("W:") else token
        resp = self._innertube("browse", {"continuation": raw_tok}, kind, use_auth)
        items, next_tok = self._parse_items(resp), self._find_continuation(resp)
        if next_tok:
            self._page_token_set(pg_key, page + 1, ("W:" + next_tok) if kind == "WEB" else next_tok)
        if not items and use_auth and cat["id"] not in ("home_rec", "subs"):
            if kind != "WEB":
                _web_items, wtoken = self._login_web_browse(cat)
                if wtoken:
                    self._page_token_set(pg_key, 2, wtoken)
                    wtok_page = self._walk_to_page(pg_key, wtoken, page, use_auth)
                    if wtok_page:
                        resp = self._innertube("browse", {"continuation": wtok_page[2:]}, "WEB", use_auth)
                        items, next_tok = self._parse_items(resp), self._find_continuation(resp)
                        if next_tok:
                            self._page_token_set(pg_key, page + 1, "W:" + next_tok)
            if not items:
                raise RuntimeError("「" + cat["name"] + "」第" + str(page) + "页续页响应无条目，请稍后重试")
        if not items:
            if use_auth and cat["id"] in ("home_rec", "subs"):
                return self._next_chain_page(cat, page)
            return self._search_cat_page(cat, page - 1) if (not use_auth and cat.get("kw")) else ([], False, limit)
        return items, bool(next_tok), limit

    def _shorts_scan(self, token):
        items, seen, calls, cur_token, next_tok = [], {}, 0, token, ""
        while len(items) < 12 and calls < 6:
            calls += 1
            resp = self._innertube("search", {"continuation": cur_token} if cur_token else {"query": "#shorts"}, "TVHTML5", False)
            for item in self._parse_items(resp):
                if item.get("short") and item["id"] not in seen and len(items) < 40:
                    seen[item["id"]] = True
                    items.append(item)
            next_tok = cur_token = self._find_continuation(resp)
            if not next_tok:
                break
        return items, next_tok

    def _shorts_category(self, page):
        token_key, token = "yt:pg:shorts", ""
        if page > 1:
            token = self._page_token_get(token_key, page)
            if not token:
                _items, next_tok = self._shorts_scan("")
                self._page_token_set(token_key, 2, next_tok)
                walk_page, token = 2, next_tok
                while walk_page < page and token:
                    _items, next_tok = self._shorts_scan(token)
                    self._page_token_set(token_key, walk_page + 1, next_tok)
                    token = next_tok
                    walk_page += 1
                if walk_page < page:
                    token = ""
            if not token:
                return [], False, self._limit_get("shorts")
        items, next_tok = self._shorts_scan(token)
        self._page_token_set(token_key, page + 1, next_tok)
        if not items and next_tok:
            raise RuntimeError("Shorts 列表暂时取不到条目，请稍后重试")
        limit = self._limit_get("shorts")
        if items and not limit:
            limit = len(items)
            self._limit_set("shorts", limit)
        return items, bool(next_tok), limit

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_of(pg)
        if tid == "login":
            if page > 1:
                return self._page_result(page, [], False, 1)
            self._poll_device_token()
            logged = self._is_logged_in()
            card = {"vod_id": "ytlogin", "vod_name": "YouTube 账号（已登录）" if logged else "登录 YouTube 账号", "vod_pic": "", "vod_remarks": BRAND_NAME, "style": {"type": "rect", "ratio": 1.78}}
            return self._page_result(page, [card], False, 1)
        if tid == "shorts":
            items, has_next, limit = self._shorts_category(page)
            return self._page_result(page, self._cards(items), has_next, limit)
        cat = self._cat_by_id(tid)
        if cat is None:
            raise RuntimeError("未知分类：" + str(tid))
        if cat.get("login"):
            self._poll_device_token()
            if not self._is_logged_in():
                raise RuntimeError("未登录，请先在「登录账号」分类完成登录，或在 ext 中填入 refreshToken")
        ext = extend if isinstance(extend, dict) else {}
        items, has_next, limit = self._topic_category(cat, page, {"shelf": str(ext.get("shelf") or ""), "genre": str(ext.get("genre") or "")})
        return self._page_result(page, self._cards(items), has_next, limit)

    def searchContent(self, key, quick, pg="1"):
        kw, page = str(key or "").strip(), self._page_of(pg)
        if not kw:
            return self._page_result(page, [], False, 20)
        sp = _search_sp(self._search_type, self._search_sort)
        kw_tag = hashlib.md5(kw.encode("utf-8")).hexdigest()[:10]
        token_key = "yt:pg:search:" + kw_tag + ":" + self._search_sort + ":" + self._search_type
        seen_key = "yt:seen:search:" + kw_tag + ":" + self._search_sort + ":" + self._search_type
        seen_arr, token = [], ""
        if page > 1:
            token = self._page_token_get(token_key, page)
            seen_arr = list(self._kv_get(seen_key, 1800000) or [])
            if not token:
                walk_page, walk_token = 1, ""
                while walk_page < page:
                    walk_resp = self._innertube("search", {"continuation": walk_token} if walk_token else self._search_body(kw, sp), "TVHTML5", False)
                    for item in _filter_search_type(self._parse_items(walk_resp), self._search_type):
                        if item["id"] not in seen_arr:
                            seen_arr.append(item["id"])
                    walk_token = self._find_continuation(walk_resp)
                    self._page_token_set(token_key, walk_page + 1, walk_token)
                    walk_page += 1
                    if not walk_token:
                        break
                token = walk_token if walk_page == page else ""
            if not token:
                return self._page_result(page, [], False, self._limit_get(token_key))
        seen = {sid: True for sid in seen_arr}
        items, next_tok, extra, cur_token = [], "", 0, token
        while True:
            resp = self._innertube("search", {"continuation": cur_token} if cur_token else self._search_body(kw, sp), "TVHTML5", False)
            raw, next_tok = self._parse_items(resp), self._find_continuation(resp)
            limit = self._limit_get(token_key)
            if page == 1 and extra == 0:
                limit = len(raw) or limit
                self._limit_set(token_key, limit)
            for item in _filter_search_type(raw, self._search_type):
                if item["id"] in seen:
                    continue
                seen[item["id"]] = True
                seen_arr.append(item["id"])
                items.append(item)
            self._page_token_set(token_key, page + extra + 1, next_tok)
            if items or not next_tok or extra >= 2:
                break
            cur_token = next_tok
            extra += 1
        self._kv_set(seen_key, 1800000, seen_arr[-2000:])
        return self._page_result(page, self._cards(items), bool(next_tok), self._limit_get(token_key) or len(items))

    def _summary(self, body):
        text = "🦋 蝴蝶影视交流群: @tvshare23\n当前主站: " + self.siteUrl + "\n" + ("━" * 28)
        return (text + "\n" + body) if body else text

    def _structured_body(self, elements):
        parts = [v for t, fb in elements for v in (_sanitize_elem(t, fb),) if v]
        body = " · ".join(parts)
        while body and _is_banned_line(body):
            idx = body.rfind(" · ")
            body = "" if idx < 0 else body[:idx]
        return body

    def _desc_body(self, desc):
        cleaned = _clean_desc(_trunc(_clean_desc(desc), 600))
        return cleaned if (cleaned and not _is_banned_line(cleaned)) else ""

    def _quality_line_names(self, main_name, heights):
        if heights:
            if len(heights) == 1:
                return [main_name]
            return [main_name] + [("%dp" % h) + ("" if avc else " VP9") for h, avc in heights]
        return [main_name] + [("%dp" % h) + (" VP9" if h > 1080 else "") for h in STATIC_LADDER]

    def _vod(self, vod_id, name, pic, remarks, actor, vod_class, body, line_names, eps):
        ep_text = "#".join(n + "$" + v for n, v in eps)
        return {
            "vod_id": vod_id, "vod_name": name, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "vod_remarks": remarks, "vod_actor": actor, "vod_director": "", "vod_class": vod_class,
            "vod_content": self._summary(body), "vod_play_from": "$$$".join(line_names), "vod_play_url": "$$$".join([ep_text] * len(line_names)),
        }

    def _notice_vod(self, vod_id, name, pic, remarks, body, msg, actor="", vod_class=""):
        return self._vod(vod_id, name, pic, remarks, actor, vod_class, body, ["提示"], [("提示", "notice@@" + urllib.parse.quote(msg, safe=""))])

    def _find_key(self, node, key, depth=0):
        if depth > 40:
            return None
        if isinstance(node, dict):
            if isinstance(node.get(key), dict):
                return node[key]
            for child in node.values():
                found = self._find_key(child, key, depth + 1)
                if found is not None:
                    return found
        elif isinstance(node, list):
            for child in node:
                found = self._find_key(child, key, depth + 1)
                if found is not None:
                    return found
        return None

    def _find_all(self, node, key, out=None, depth=0):
        if out is None:
            out = []
        if depth > 40:
            return out
        if isinstance(node, dict):
            if isinstance(node.get(key), dict):
                out.append(node[key])
            for child in node.values():
                self._find_all(child, key, out, depth + 1)
        elif isinstance(node, list):
            for child in node:
                self._find_all(child, key, out, depth + 1)
        return out

    def _sts_peek(self):
        if self._sts_value is not None:
            return self._sts_value
        cached = self._kv_get("yt:sts:" + self._host_key(), 43200000)
        if cached:
            try:
                self._sts_value = int(cached)
                return self._sts_value
            except Exception:
                pass
        return 20786

    def _sts(self):
        if self._sts_value is not None:
            return self._sts_value
        key = "yt:sts:" + self._host_key()
        cached = self._kv_get(key, 43200000)
        if cached:
            try:
                self._sts_value = int(cached)
                return self._sts_value
            except Exception:
                pass
        try:
            resp = self._http_req(self.siteUrl + "/iframe_api", {"method": "GET", "headers": {"User-Agent": WEB_UA}, "timeout": 8000})
            m = re.search(r"s\\?/player\\?/([A-Za-z0-9_-]+)", str(resp.get("content") or ""))
            if not m:
                raise RuntimeError("no player id")
            resp2 = self._http_req(self.siteUrl + "/s/player/" + m.group(1) + "/player_es6.vflset/en_US/base.js", {"method": "GET", "headers": {"User-Agent": WEB_UA}, "timeout": 8000})
            m2 = re.search(r"signatureTimestamp:(\d+)", str(resp2.get("content") or ""))
            if not m2:
                raise RuntimeError("no sts")
            self._sts_value = int(m2.group(1))
            self._kv_set(key, 43200000, self._sts_value)
            return self._sts_value
        except Exception:
            self._sts_value = 20786
            return 20786

    def _player_cache_key(self, vid, kind):
        return "yt:plr:" + self._host_key() + ":" + self._account_tag() + ":" + vid + ":" + kind

    def _player_body(self, vid, sts, kind=""):
        cpc = {"signatureTimestamp": sts}
        if kind in HTML5_KINDS:
            cpc["html5Preference"] = "HTML5_PREF_WANTS"
        return {"videoId": vid, "playbackContext": {"contentPlaybackContext": cpc}, "racyCheckOk": True, "contentCheckOk": True}

    def _slim_player(self, resp):
        sd = resp.get("streamingData") or {}
        return {"videoDetails": resp.get("videoDetails"), "playabilityStatus": resp.get("playabilityStatus"), "streamingData": {"hlsManifestUrl": sd.get("hlsManifestUrl"), "formats": sd.get("formats")}, "captions": resp.get("captions")}

    def _player_call(self, vid, kind):
        key = self._player_cache_key(vid, kind)
        cached = self._kv_get(key, 180000)
        if isinstance(cached, dict) and (cached.get("videoDetails") or {}).get("title"):
            return cached
        body = self._player_body(vid, self._sts(), kind)
        use_auth = kind in AUTH_KINDS and self._is_logged_in()
        try:
            resp = self._innertube("player", body, kind, use_auth)
        except _HttpError as e:
            if use_auth and e.code in (400, 401):
                resp = self._innertube("player", body, kind, False)
            else:
                raise
        slim = self._slim_player(resp)
        if (slim.get("videoDetails") or {}).get("title"):
            self._kv_set(key, 180000, slim)
        return slim

    def _progressive_pick(self, sd):
        known_heights = {18: 360, 22: 720, 37: 1080, 38: 3072, 59: 480, 78: 480}
        best_url, best_itag, best_rank = "", 0, None
        for fmt in sd.get("formats") or []:
            if not isinstance(fmt, dict) or not fmt.get("url"):
                continue
            mime = str(fmt.get("mimeType") or "")
            codecs = mime.lower()
            if "codecs=" in codecs and not any(c in codecs for c in ("mp4a", "opus", "vorbis", "aac")):
                continue
            try:
                height = int(fmt.get("height") or 0)
            except Exception:
                height = 0
            if not height:
                m = re.match(r"^(\d+)p", str(fmt.get("qualityLabel") or ""))
                if m:
                    height = int(m.group(1))
            try:
                itag = int(fmt.get("itag") or 0)
            except Exception:
                itag = 0
            if not height:
                height = known_heights.get(itag, 0)
            try:
                fps = int(fmt.get("fps") or 0)
            except Exception:
                fps = 0
            try:
                bitrate = int(fmt.get("bitrate") or 0)
            except Exception:
                bitrate = 0
            rank = (height, 1 if mime.startswith("video/mp4") else 0, fps, bitrate)
            if best_rank is None or rank > best_rank:
                best_rank, best_url, best_itag = rank, str(fmt["url"]), itag
        return best_url, best_itag, (best_rank[0] if best_rank else 0)

    def _failed_result(self, kind, http, reason):
        return {"kind": kind, "slim": None, "status": "", "reason": reason, "http": http, "master": "", "progressive": "", "progressive_itag": 0, "progressive_height": 0, "usable": False, "title": ""}

    def _classify_slim(self, kind, slim):
        ps = slim.get("playabilityStatus") or {}
        status = str(ps.get("status") or "")
        sd = slim.get("streamingData") or {}
        master = str(sd.get("hlsManifestUrl") or "")
        progressive, progressive_itag, progressive_height = self._progressive_pick(sd)
        return {"kind": kind, "slim": slim, "status": status, "reason": str(ps.get("reason") or ""), "http": 0, "master": master, "progressive": progressive, "progressive_itag": progressive_itag, "progressive_height": progressive_height, "usable": status == "OK" and bool(master or progressive), "title": str((slim.get("videoDetails") or {}).get("title") or "")}

    def _parse_wave_resp(self, spec, resp):
        kind = spec["kind"]
        if not isinstance(resp, dict):
            resp = {}
        code = resp.get("code") or 0
        if resp.get("error") and not code:
            return self._failed_result(kind, 0, str(resp["error"])) if spec["is_player"] else {"data": None, "http": 0, "reason": str(resp["error"])}
        if code < 200 or code >= 300:
            return self._failed_result(kind, code, "HTTP %s" % code) if spec["is_player"] else {"data": None, "http": code, "reason": "HTTP %s" % code}
        content = resp.get("content")
        try:
            data = json.loads(content) if isinstance(content, str) else content
        except Exception:
            data = None
        if not isinstance(data, dict):
            return self._failed_result(kind, code, "响应解析失败") if spec["is_player"] else {"data": None, "http": code, "reason": "响应解析失败"}
        err = data.get("error")
        if isinstance(err, dict) and err.get("message"):
            msg = "YouTube 接口错误：" + str(err["message"])
            return self._failed_result(kind, code, msg) if spec["is_player"] else {"data": None, "http": code, "reason": msg}
        if spec["is_player"]:
            res = self._classify_slim(kind, self._slim_player(data))
            res["http"] = code
            return res
        return {"data": data, "http": code, "reason": ""}

    def _parallel_round(self, specs):
        visitor = self._visitor()
        need_token = any(s["auth"] for s in specs)
        token = self._access_token() if need_token else ""
        auth_visitor = self._auth_visitor() if (need_token and token) else ""
        results, pending = {}, []
        for spec in specs:
            if spec["auth"] and not token and self._refresh_token():
                msg = "登录令牌已失效，请在「登录账号」分类重新登录"
                results[spec["tag"]] = self._failed_result(spec["kind"], 0, msg) if spec["is_player"] else {"data": None, "http": 0, "reason": msg}
            else:
                pending.append(spec)

        def run_wave(wspecs, wave_visitor, wave_auth_visitor, wave_token, novisitor=False):
            items = []
            for spec in wspecs:
                spec_visitor = "" if (novisitor and spec["auth"]) else (wave_auth_visitor if (spec["auth"] and wave_auth_visitor) else wave_visitor)
                items.append(self._innertube_item(spec["endpoint"], spec["body"], spec["kind"], spec_visitor, wave_token if spec["auth"] else "", novisitor and spec["auth"]))
            resps = self._http_batch(items)
            for i, spec in enumerate(wspecs):
                results[spec["tag"]] = self._parse_wave_resp(spec, resps[i] if i < len(resps) else {})

        auth_terminal, unauthed_tags, novisitor_tags = {}, set(), set()

        def note_auth_terminal(wspecs, force=False):
            for spec in wspecs:
                if spec["auth"] or force:
                    prev = results.get(spec["tag"]) or {}
                    auth_terminal[spec["tag"]] = (prev.get("http") or 0, prev.get("status") or "")

        if pending:
            run_wave(pending, visitor, auth_visitor, token)
        retry = [s for s in pending if results[s["tag"]].get("http") in (400, 403)]
        if retry:
            fresh = self._visitor(True)
            fresh_auth = self._auth_visitor(True) if need_token else ""
            if (fresh and fresh != visitor) or (fresh_auth and fresh_auth != auth_visitor):
                time.sleep(0.6)
                visitor, auth_visitor = fresh or visitor, fresh_auth or auth_visitor
                note_auth_terminal(retry)
                run_wave(retry, visitor, auth_visitor, token)
        retry = [s for s in pending if s["is_player"] and s["auth"] and results[s["tag"]].get("http") == 400]
        if retry:
            note_auth_terminal(retry)
            novisitor_tags.update(s["tag"] for s in retry)
            run_wave(retry, visitor, auth_visitor, token, novisitor=True)
        retry = [s for s in pending if s["auth"] and results[s["tag"]].get("http") == 401]
        if retry:
            token = self._access_token(True)
            if token:
                auth_visitor = self._auth_visitor() or auth_visitor
                note_auth_terminal(retry)
                run_wave(retry, visitor, auth_visitor, token)
        retry = [dict(s, auth=False) for s in pending if s["is_player"] and s["auth"] and results[s["tag"]].get("http") in (400, 401)]
        if retry:
            note_auth_terminal(retry, force=True)
            unauthed_tags.update(s["tag"] for s in retry)
            run_wave(retry, visitor, auth_visitor, "")
        for tag, term in auth_terminal.items():
            res = results.get(tag)
            if isinstance(res, dict):
                res["auth_http"], res["auth_status"] = term[0], term[1]
                res["via_unauthed"], res["via_novisitor"] = tag in unauthed_tags, tag in novisitor_tags
        return results

    def _player_specs(self, vid, kinds, sts, results, use_cache=True):
        specs, logged_in = [], self._is_logged_in()
        for kind in kinds:
            cached = self._kv_get(self._player_cache_key(vid, kind), 180000) if use_cache else None
            if isinstance(cached, dict) and (cached.get("videoDetails") or {}).get("title"):
                results[kind] = self._classify_slim(kind, cached)
            else:
                specs.append({"tag": kind, "endpoint": "player", "body": self._player_body(vid, sts, kind), "kind": kind, "auth": kind in AUTH_KINDS and logged_in, "is_player": True})
        return specs

    def _store_round_cache(self, vid, specs, wave):
        for spec in specs:
            res = wave.get(spec["tag"]) or {}
            if res.get("title"):
                self._kv_set(self._player_cache_key(vid, spec["tag"]), 180000, res["slim"])

    def _player_round(self, vid, kinds, sts, use_cache=True):
        results = {}
        specs = self._player_specs(vid, kinds, sts, results, use_cache)
        if specs:
            wave = self._parallel_round(specs)
            self._store_round_cache(vid, specs, wave)
            for spec in specs:
                results[spec["tag"]] = wave[spec["tag"]]
        return results

    def _detail_wave(self, vid, kinds):
        results = {}
        specs = [{"tag": "next", "endpoint": "next", "body": {"videoId": vid}, "kind": "TVHTML5", "auth": self._is_logged_in(), "is_player": False}]
        player_specs = self._player_specs(vid, kinds, self._sts_peek(), results)
        specs.extend(player_specs)
        wave = self._parallel_round(specs)
        self._store_round_cache(vid, player_specs, wave)
        for spec in player_specs:
            results[spec["tag"]] = wave[spec["tag"]]
        next_res = wave.get("next") or {"data": None, "http": 0, "reason": ""}
        return results, next_res.get("data"), next_res

    def _round_candidates(self, results, kinds):
        return [results[k] for k in kinds if results.get(k) and results[k].get("usable")]

    def _round_summary(self, results, kinds):
        saw_ok = saw_lr = False
        error_reason = last_reason = ""
        for kind in kinds:
            res = results.get(kind)
            if not res:
                continue
            if res.get("reason"):
                last_reason = res["reason"]
            if res.get("status") == "OK":
                saw_ok = True
            elif res.get("status") == "LOGIN_REQUIRED":
                saw_lr = True
            elif res.get("status") == "ERROR" and not error_reason:
                error_reason = res.get("reason") or "视频不存在"
        return saw_ok, saw_lr, error_reason, last_reason

    def _embed_player(self, vid):
        try:
            resp = self._http_req(self.siteUrl + "/embed/" + vid + "?html5=1", {"method": "GET", "headers": {"User-Agent": VIS_UA, "Referer": EMBED_URL}, "timeout": 8000})
            if resp.get("error") or not (200 <= (resp.get("code") or 0) < 300):
                return None
            html = str(resp.get("content") or "")
            idx = html.find("ytcfg.set(")
            if idx < 0:
                return None
            start = html.find("{", idx)
            if start < 0:
                return None
            ytcfg, _end = json.JSONDecoder().raw_decode(html[start:])
            ictx = (ytcfg or {}).get("INNERTUBE_CONTEXT") or {}
            if not isinstance(ictx, dict) or not ictx.get("client"):
                return None
            cookie = self._parse_set_cookie(resp)
            embed_cfg = ((ytcfg.get("WEB_PLAYER_CONTEXT_CONFIGS") or {}).get("WEB_PLAYER_CONTEXT_CONFIG_ID_EMBEDDED_PLAYER") or {})
            context = dict(ictx)
            third = dict(context.get("thirdParty") or {})
            third["embedUrl"] = EMBED_URL
            context["thirdParty"] = third
            cpc = {"html5Preference": "HTML5_PREF_WANTS", "signatureTimestamp": self._sts()}
            if embed_cfg.get("encryptedHostFlags"):
                cpc["encryptedHostFlags"] = embed_cfg["encryptedHostFlags"]
            body = {"context": context, "videoId": vid, "playbackContext": {"contentPlaybackContext": cpc}, "racyCheckOk": True, "contentCheckOk": True}
            headers = {"Content-Type": "application/json", "User-Agent": VIS_UA, "X-YouTube-Client-Name": "56", "X-YouTube-Client-Version": str((ictx.get("client") or {}).get("clientVersion") or "2.20261202.00.00"), "Origin": self.siteUrl, "Referer": EMBED_URL}
            if cookie:
                headers["Cookie"] = cookie
            presp = self._http_req(self.siteUrl + "/youtubei/v1/player?prettyPrint=false", {"method": "POST", "postType": "json", "data": body, "headers": headers, "timeout": 8000})
        except Exception:
            return None
        pcode = presp.get("code") or 0
        if presp.get("error"):
            return self._failed_result("WEB_EMBED", 0, str(presp["error"]))
        if pcode < 200 or pcode >= 300:
            return self._failed_result("WEB_EMBED", pcode, "HTTP %s" % pcode)
        try:
            data = json.loads(presp.get("content")) if isinstance(presp.get("content"), str) else presp.get("content")
        except Exception:
            return self._failed_result("WEB_EMBED", pcode, "响应解析失败")
        if not isinstance(data, dict):
            return self._failed_result("WEB_EMBED", pcode, "响应解析失败")
        err = data.get("error")
        if isinstance(err, dict) and err.get("message"):
            return self._failed_result("WEB_EMBED", pcode, "YouTube 接口错误：" + str(err["message"]))
        return self._classify_slim("WEB_EMBED", self._slim_player(data))

    def _diag_short(self, res):
        status, http = str(res.get("status") or ""), res.get("http") or 0
        if status == "LOGIN_REQUIRED":
            return "LR"
        if status == "OK":
            return "OK" if res.get("usable") else "OK无格式"
        if status:
            if status in ("UNPLAYABLE", "ERROR"):
                reason = " ".join(str(res.get("reason") or "").split())
                if reason:
                    return "%s(%s)" % (status, reason[:59] + "…" if len(reason) > 60 else reason)
            return status
        return ("HTTP%s" % http) if http else "失败"

    def _diag_leg(self, res, authed):
        kind, http = str(res.get("kind") or ""), res.get("http") or 0
        if authed and res.get("via_unauthed"):
            return "%s %s→未授权 %s" % (kind, res.get("auth_http") or 0, self._diag_short(res))
        if authed and res.get("via_novisitor"):
            return "%s %s→无visitor %s" % (kind, res.get("auth_http") or 0, self._diag_short(res))
        if http and http != 200:
            return "%s HTTP%s" % (kind, http)
        if authed and http == 200:
            return "%s 200/%s" % (kind, self._diag_short(res))
        return "%s %s" % (kind, self._diag_short(res))

    def _lr_diag(self, results, kinds, logged_in, embed_res, embed_attempted):
        parts = []
        auth_legs = [self._diag_leg(results[k], True) for k in kinds if results.get(k) and logged_in and k in AUTH_KINDS]
        plain_legs = [self._diag_leg(results[k], False) for k in kinds if results.get(k) and not (logged_in and k in AUTH_KINDS)]
        if auth_legs:
            parts.append("授权腿 " + "、".join(auth_legs))
        if plain_legs:
            parts.append("未授权腿 " + "、".join(plain_legs))
        if embed_attempted:
            parts.append("embed 页抓取失败" if embed_res is None else "embed " + self._diag_short(embed_res))
        return ("（诊断：" + "；".join(parts) + "）") if parts else ""

    def _next_meta(self, resp):
        if not isinstance(resp, dict):
            return None

        def unwrap_items(node):
            out = []
            if isinstance(node, list):
                for item in node:
                    out.extend(unwrap_items(item))
            elif isinstance(node, dict):
                section = node.get("itemSectionRenderer")
                if isinstance(section, dict):
                    out.extend(unwrap_items(section.get("contents") or []))
                out.append(node)
            return out

        primaries, secondaries = [], []
        watch = ((resp.get("contents") or {}).get("twoColumnWatchNextResults") or {})
        res_obj = watch.get("results") or {}
        for node in ((res_obj.get("results") or {}).get("contents"), res_obj.get("contents"), watch.get("contents")):
            for item in unwrap_items(node or []):
                if isinstance(item.get("videoPrimaryInfoRenderer"), dict):
                    primaries.append(item["videoPrimaryInfoRenderer"])
                if isinstance(item.get("videoSecondaryInfoRenderer"), dict):
                    secondaries.append(item["videoSecondaryInfoRenderer"])
        seen = {id(p) for p in primaries}
        for p in self._find_all(resp, "videoPrimaryInfoRenderer"):
            if id(p) not in seen:
                primaries.append(p)
                seen.add(id(p))
        seen = {id(s) for s in secondaries}
        for s in self._find_all(resp, "videoSecondaryInfoRenderer"):
            if id(s) not in seen:
                secondaries.append(s)
                seen.add(id(s))
        primary, title = {}, ""
        for cand in primaries:
            ct = _text_of(cand.get("title"))
            if ct:
                primary, title = cand, ct
                break
        secondary = next((c for c in secondaries if _text_of(((c.get("owner") or {}).get("videoOwnerRenderer") or {}).get("title")) or _text_of(c.get("description"))), secondaries[0] if secondaries else {})
        overlay = self._find_key(resp, "playerOverlayVideoDetailsRenderer") or {}
        title = title or _text_of(overlay.get("title"))
        if not title:
            return None
        live = bool(((primary.get("viewCount") or {}).get("videoViewCountRenderer") or {}).get("isLive"))
        for badge_item in list(primary.get("badges") or []) + list(overlay.get("badges") or []):
            badge = (badge_item or {}).get("metadataBadgeRenderer") or {}
            if "LIVE_NOW" in str(badge.get("style") or "") or str(badge.get("label") or "") in ("直播", "LIVE"):
                live = True
        author = _text_of(((secondary.get("owner") or {}).get("videoOwnerRenderer") or {}).get("title"))
        if not author and overlay:
            runs = (overlay.get("subtitle") or {}).get("runs") or []
            author = str(runs[0].get("text") or "") if (runs and isinstance(runs[0], dict)) else _text_of(overlay.get("subtitle"))
        desc = _text_of(secondary.get("description")) or _text_of(secondary.get("attributedDescription"))
        return {"title": title, "author": author, "desc": desc, "live": live}

    def _oembed_meta(self, vid):
        key = "yt:oembed:" + self._host_key() + ":" + vid
        cached = self._kv_get(key, 3600000)
        if isinstance(cached, dict):
            return None if cached.get("miss") else (cached if cached.get("title") else None)
        url = DEFAULT_HOST + "/oembed?url=" + urllib.parse.quote(DEFAULT_HOST + "/watch?v=" + vid, safe="") + "&format=json"
        try:
            resp = self._http_req(url, {"method": "GET", "headers": {"User-Agent": WEB_UA}, "timeout": 8000})
            code = resp.get("code") or 0
            if resp.get("error") or code < 200 or code >= 300:
                self._kv_set(key, 600000, {"miss": True})
                return None
            data = json.loads(resp.get("content")) if isinstance(resp.get("content"), str) else resp.get("content")
        except Exception:
            self._kv_set(key, 600000, {"miss": True})
            return None
        title = str((data or {}).get("title") or "").strip() if isinstance(data, dict) else ""
        if not title:
            self._kv_set(key, 600000, {"miss": True})
            return None
        meta = {"title": title, "author": str(data.get("author_name") or ""), "poster": str(data.get("thumbnail_url") or "")}
        self._kv_set(key, 3600000, meta)
        return meta

    def _subtitle_list(self, player):
        tracks = ((player.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {}).get("captionTracks") or []

        def order(track):
            lang = str(track.get("languageCode") or "")
            rank = 0 if lang in ("zh-Hans", "zh-CN") else (1 if lang == "zh" else (2 if lang in ("zh-Hant", "zh-TW") else (3 if lang == "en" else 9)))
            return (rank, 1 if str(track.get("kind") or "") == "asr" else 0)

        usable = [t for t in tracks if isinstance(t, dict) and t.get("baseUrl")]
        usable.sort(key=order)
        out = []
        if usable and not any(str(t.get("languageCode") or "").startswith("zh") for t in usable):
            base = str(usable[0]["baseUrl"])
            out.append({"name": "简体中文（自动翻译）", "url": base + "&fmt=vtt&tlang=zh-Hans", "format": "vtt"})
            out.append({"name": "繁體中文（自動翻譯）", "url": base + "&fmt=vtt&tlang=zh-Hant", "format": "vtt"})
        for track in usable:
            if len(out) >= 10:
                break
            name = _text_of(track.get("name")) or str(track.get("languageCode") or "") or "字幕"
            if str(track.get("kind") or "") == "asr" and "自动" not in name:
                name += "（自动）"
            out.append({"name": name, "url": str(track["baseUrl"]) + "&fmt=vtt", "format": "vtt"})
        return out

    def _master_heights(self, master_url, ua):
        try:
            resp = self._http_req(master_url, {"method": "GET", "headers": {"User-Agent": ua}, "timeout": 8000})
            text = str(resp.get("content") or "")
            if resp.get("error") or "#EXTM3U" not in text:
                return False, []
        except Exception:
            return False, []
        by_height = {}
        for line in text.split("\n"):
            if not line.startswith("#EXT-X-STREAM-INF"):
                continue
            m = re.search(r"RESOLUTION=\d+x(\d+)", line)
            if not m:
                continue
            h = int(m.group(1))
            mb = re.search(r"BANDWIDTH=(\d+)", line)
            bw = int(mb.group(1)) if mb else 0
            avc = "avc1" in line
            cur = by_height.get(h)
            if cur is None:
                by_height[h] = (bw, avc)
            elif bw > cur[0]:
                by_height[h] = (bw, avc or cur[1])
            else:
                by_height[h] = (cur[0], avc or cur[1])
        return True, [(h, by_height[h][1]) for h in sorted(by_height.keys(), reverse=True)]

    def _default_quality_target(self):
        m = re.match(r"^(\d+)p$", self._default_quality)
        if not m:
            return 0
        h = int(m.group(1))
        return h if h in (2160, 1440, 1080, 720) else 0

    def _worker_url(self, height, master_url):
        return QUALITY_WORKER + "/q?h=" + str(height) + "&m=" + urllib.parse.quote(master_url, safe="") + "&format=.m3u8"

    def _login_required_vod(self, vid, reason, meta=None):
        msg = "该视频需登录观看" + (("：" + reason) if reason else "")
        msg += "。已登录仍被 YouTube 风控拦截，请稍后重试或更换网络" if self._is_logged_in() else "。请先在「登录账号」分类完成登录后重试"
        name, pic, actor = vid, "https://i.ytimg.com/vi/" + vid + "/hq720.jpg", ""
        if isinstance(meta, dict):
            name = str(meta.get("title") or "") or name
            pic = str(meta.get("poster") or "") or pic
            actor = str(meta.get("author") or "")
        elements = [(name, vid), ("片源：自动", ""), ("编号：" + vid, ""), ("状态：需登录观看", "")] + ([(reason, "")] if reason else [])
        return self._notice_vod(vid, name, pic, BRAND_NAME + " | 需登录观看", self._structured_body(elements), msg, actor)

    def _video_detail(self, vid):
        kinds = PLAYER_KINDS
        results, next_data, _next_res = self._detail_wave(vid, kinds)
        candidates = self._round_candidates(results, kinds)
        winner = candidates[0] if candidates else None
        meta_slim, meta_kind = (winner["slim"], winner["kind"]) if winner else next(((results[k]["slim"], k) for k in kinds if results.get(k) and results[k].get("title")), (None, ""))
        vd = (meta_slim or {}).get("videoDetails") or {}
        title = str(vd.get("title") or "")
        next_meta = self._next_meta(next_data) if next_data else None
        title = title or (next_meta["title"] if next_meta else "")
        web_status = web_reason = ""
        if not title:
            try:
                web_player = self._player_call(vid, "WEB")
                web_vd = web_player.get("videoDetails") or {}
                if str(web_vd.get("title") or ""):
                    meta_slim, meta_kind, vd, title = web_player, "WEB", web_vd, str(web_vd.get("title"))
                else:
                    web_ps = web_player.get("playabilityStatus") or {}
                    web_status, web_reason = str(web_ps.get("status") or ""), str(web_ps.get("reason") or "")
            except Exception as e:
                web_reason = str(e)
        saw_ok, saw_lr, error_reason, _last_reason = self._round_summary(results, kinds)
        if web_status == "OK":
            saw_ok = True
        elif web_status == "LOGIN_REQUIRED":
            saw_lr = True
        elif web_status == "ERROR" and not error_reason:
            error_reason = web_reason or "视频不存在"
        lr_reason = first_status = first_reason = ""
        for k in kinds:
            res = results.get(k)
            if res and res.get("status"):
                if not first_status:
                    first_status, first_reason = res["status"], res.get("reason") or ""
                if res["status"] == "LOGIN_REQUIRED" and not lr_reason:
                    lr_reason = res.get("reason") or ""
        first_status, first_reason = first_status or web_status, first_reason or web_reason
        lr_reason = lr_reason or (web_reason if web_status == "LOGIN_REQUIRED" else "")
        error_decisive = bool(error_reason) and not saw_lr and not saw_ok
        oembed_meta = None
        if not title:
            if error_decisive:
                raise _NotFound("未找到该影片" + (("：" + error_reason) if error_reason else ""))
            oembed_meta = self._oembed_meta(vid)
            if oembed_meta:
                title = oembed_meta["title"]
            elif saw_lr:
                return self._login_required_vod(vid, lr_reason, oembed_meta)
            elif first_status:
                raise RuntimeError("YouTube 详情不可用：" + (first_reason or first_status))
            else:
                raise RuntimeError("YouTube 详情请求失败：" + (first_reason or "网络错误"))
        lr_degraded = saw_lr and not saw_ok and winner is None
        self._last_player_kind = meta_kind or "VISIONOS"
        if meta_slim:
            live = bool(vd.get("isLiveContent") or vd.get("isLive"))
            dur = _fmt_duration(vd.get("lengthSeconds"))
            author = str(vd.get("author") or "")
            keywords = vd.get("keywords") or []
            poster = _widest_thumb((vd.get("thumbnail") or {}).get("thumbnails") or [])
            desc = vd.get("shortDescription")
        else:
            live = bool(next_meta.get("live")) if next_meta else False
            dur = ""
            author = (next_meta.get("author", "") if next_meta else "") or ((oembed_meta or {}).get("author", ""))
            keywords = []
            poster = (oembed_meta or {}).get("poster", "")
            desc = next_meta.get("desc") if next_meta else ""
        poster = poster or ("https://i.ytimg.com/vi/" + vid + "/hq720.jpg")
        related = [i for i in self._parse_items(next_data) if i.get("vid") and i["vid"] != vid][:24] if next_data else []
        heights = None
        for cand in candidates:
            if cand["master"]:
                ok, found = self._master_heights(cand["master"], self._client_ua(cand["kind"]))
                if ok:
                    heights = found
                    break
        line_names = self._quality_line_names("自动", heights)
        eps = [(_ep_name(title, vid), vid)] + [(_ep_name(_trunc(i["title"], 36), i["vid"]), i["vid"]) for i in related]
        body = self._desc_body(desc)
        if not body:
            elements = [(title, vid), ("片源：" + line_names[0], ""), ("编号：" + vid, "")]
            if lr_degraded:
                elements.append(("状态：需登录观看", ""))
                if lr_reason:
                    elements.append((lr_reason, ""))
            if related:
                elements.append(("相关推荐：" + "、".join(_sanitize_elem(i["title"], i["vid"]) for i in related[:6]), ""))
            body = self._structured_body(elements)
        remarks = _status_of(dur, live, "", "")
        if lr_degraded:
            remarks = (BRAND_NAME + " | 需登录观看") if remarks == BRAND_NAME else (remarks + " · 需登录观看")
        return self._vod(vid, title, poster, remarks, author, ",".join(str(k) for k in keywords[:5]) if keywords else "", body, line_names, eps)

    def _collect_playlist_videos(self, node, out, depth=0):
        if depth > 14 or len(out) >= 200:
            return
        if isinstance(node, list):
            for child in node:
                self._collect_playlist_videos(child, out, depth + 1)
            return
        if not isinstance(node, dict):
            return
        for key in ("playlistPanelVideoRenderer", "playlistVideoRenderer"):
            r = node.get(key)
            if isinstance(r, dict) and r.get("videoId"):
                vid = str(r["videoId"])
                out.append({"vid": vid, "title": _text_of(r.get("title")) or vid, "poster": _widest_thumb((r.get("thumbnail") or {}).get("thumbnails") or [])})
        for value in node.values():
            self._collect_playlist_videos(value, out, depth + 1)

    def _playlist_fallback(self, plid):
        episodes, any_success, last_error = [], False, None

        def collect_from(resp):
            raw, seen, eps = [], {}, []
            self._collect_playlist_videos(resp, raw)
            for entry in raw:
                if entry["vid"] not in seen:
                    seen[entry["vid"]] = True
                    eps.append(entry)
                    if len(eps) >= 100:
                        break
            return eps

        if plid.startswith("RD"):
            rd_body = {"playlistId": plid}
            if len(plid) == 13:
                rd_body["videoId"] = plid[2:]
            try:
                any_success = True
                episodes = collect_from(self._innertube("next", rd_body, "WEB", False))
            except Exception as e:
                last_error = e
        if not episodes:
            try:
                any_success = True
                episodes = collect_from(self._innertube("browse", {"browseId": "VL" + plid}, "WEB", False))
            except _HttpError as e:
                if e.code == 404:
                    any_success = True
                last_error = e
            except Exception as e:
                last_error = e
        return episodes, any_success, last_error

    def _playlist_out(self, plid, title, episodes, poster):
        line_names = self._quality_line_names("自动", None)
        eps = [(_ep_name(_trunc(e["title"], 36), e["vid"]), e["vid"]) for e in episodes]
        body = self._structured_body([(title, plid), ("片源：" + line_names[0], ""), ("编号：" + plid, "")])
        return self._vod("pl:" + plid, title, poster, BRAND_NAME + " | 播放列表", "", "播放列表", body, line_names, eps)

    def _playlist_detail(self, plid):
        use_auth = self._is_logged_in()
        try:
            resp = self._innertube("browse", {"browseId": "VL" + plid}, "TVHTML5", use_auth)
        except Exception as tv_err:
            episodes, any_success, last_error = self._playlist_fallback(plid)
            if episodes:
                return self._playlist_out(plid, "播放列表", episodes, episodes[0]["poster"])
            if any_success or (isinstance(tv_err, _HttpError) and tv_err.code == 404):
                raise _NotFound("未找到该播放列表")
            raise last_error or tv_err
        entity = self._find_key(resp, "entityMetadataRenderer")
        title = (_text_of(entity.get("title")) if entity else "") or "播放列表"
        items = self._parse_items(resp)
        episodes = [{"vid": i["vid"], "title": i["title"], "poster": i["poster"]} for i in items if i.get("vid")]
        hops, token = 0, self._find_continuation(resp)
        while token and len(episodes) < 200 and hops < 3:
            hops += 1
            try:
                cresp = self._innertube("browse", {"continuation": token}, "TVHTML5", use_auth)
            except Exception:
                break
            for item in self._parse_items(cresp):
                if item.get("vid") and len(episodes) < 200:
                    episodes.append({"vid": item["vid"], "title": item["title"], "poster": item["poster"]})
            token = self._find_continuation(cresp)
        episodes = episodes[:200]
        poster = (items[0]["poster"] if items else "") or (episodes[0]["poster"] if episodes else "")
        if not episodes:
            feps, _any, _err = self._playlist_fallback(plid)
            if feps:
                return self._playlist_out(plid, title, feps, poster or feps[0]["poster"])
            raise _NotFound("未找到该播放列表")
        return self._playlist_out(plid, title, episodes, poster)

    def _channel_detail(self, chid):
        resp = self._innertube("browse", {"browseId": chid, "params": "EgZ2aWRlb3PyBgQKAjoA"}, "TVHTML5", self._is_logged_in())
        title = avatar = ""
        header = self._find_key(resp, "channelHeaderRenderer")
        if header:
            title = _text_of(header.get("title"))
            avatar = _widest_thumb((header.get("avatar") or {}).get("thumbnails") or [])
        if not title:
            lockup = self._find_key(resp, "avatarLockupRenderer")
            if lockup:
                title = _text_of(lockup.get("title"))
                avatar = avatar or _widest_thumb((lockup.get("avatar") or {}).get("thumbnails") or [])
        episodes = [{"vid": i["vid"], "title": i["title"], "poster": i["poster"]} for i in self._parse_items(resp) if i.get("vid")][:50]
        if not episodes and title:
            try:
                sresp = self._innertube("search", {"query": title, "params": "EgIQAQ=="}, "TVHTML5", False)
                episodes = [{"vid": i["vid"], "title": i["title"], "poster": i["poster"]} for i in self._parse_items(sresp) if i.get("vid")][:50]
            except Exception:
                episodes = []
        if not episodes:
            raise _NotFound("未找到该频道")
        name = title or "频道"
        line_names = self._quality_line_names("最新视频", None)
        eps = [(_ep_name(_trunc(e["title"], 36), e["vid"]), e["vid"]) for e in episodes]
        body = self._structured_body([(name, chid), ("片源：最新视频", ""), ("编号：" + chid, "")])
        return self._vod("ch:" + chid, name, avatar or episodes[0]["poster"], BRAND_NAME + " | 频道", name, "频道", body, line_names, eps)

    def _poll_device_token(self):
        if self._logout:
            return "none"
        with self._lock:
            dev = self._local_store.get("yt:device")
        if not isinstance(dev, dict) or not dev.get("code"):
            return "none"
        if (dev.get("exp") or 0) <= int(time.time()):
            with self._lock:
                self._local_store.pop("yt:device", None)
            return "expired"
        try:
            resp = self._http_req(self.siteUrl + "/o/oauth2/token", {"method": "POST", "postType": "json", "data": {"code": dev["code"], "client_id": OAUTH_CLIENT_ID, "client_secret": OAUTH_CLIENT_SECRET, "grant_type": "http://oauth.net/grant_type/device/1.0"}, "headers": {"User-Agent": TV_UA}, "timeout": 8000})
            data = json.loads(str(resp.get("content") or "{}"))
        except Exception:
            return "pending"
        if data.get("refresh_token"):
            refresh = str(data["refresh_token"])
            with self._lock:
                self._local_store["yt:refresh"] = refresh
                self._local_store.pop("yt:device", None)
            if data.get("access_token"):
                self._kv_set("yt:access:" + self._refresh_tag(refresh), 3540000, str(data["access_token"]))
            return "ok"
        if str(data.get("error") or "") in ("access_denied", "expired_token"):
            with self._lock:
                self._local_store.pop("yt:device", None)
            return str(data.get("error"))
        return "pending"

    def _start_device_code(self):
        with self._lock:
            device_id = self._local_store.get("yt:deviceId") or ""
            if not device_id:
                stamp = str(int(time.time() * 1000))
                device_id = "yt-" + stamp + "-" + hashlib.md5(stamp.encode("utf-8")).hexdigest()[:8]
                self._local_store["yt:deviceId"] = device_id
        resp = self._http_req(self.siteUrl + "/o/oauth2/device/code", {"method": "POST", "postType": "json", "data": {"client_id": OAUTH_CLIENT_ID, "device_id": device_id, "model_name": "ytlr::", "scope": OAUTH_SCOPE}, "headers": {"User-Agent": TV_UA}, "timeout": 8000})
        data = json.loads(str(resp.get("content") or "{}"))
        if not data.get("device_code") or not data.get("user_code"):
            raise RuntimeError("获取登录验证码失败")
        dev = {"code": str(data["device_code"]), "userCode": str(data["user_code"]), "exp": int(time.time()) + int(data.get("expires_in") or 1800)}
        with self._lock:
            self._local_store["yt:device"] = dev
        return dev

    def _login_detail(self):
        if self._logout:
            with self._lock:
                self._local_store.pop("yt:refresh", None)
                self._local_store.pop("yt:device", None)
                self._cache.clear()
            msg = "已退出登录。如需重新登录，请将 ext 中的 logout 改为 false 后重新进入本页"
            return self._notice_vod("ytlogin", "YouTube 账号（已退出）", "", BRAND_NAME + " | 已退出登录", self._structured_body([("YouTube 账号", ""), ("状态：已退出登录", "")]), msg)
        self._poll_device_token()
        if self._is_logged_in():
            access = self._access_token()
            return self._notice_vod("ytlogin", "YouTube 账号（已登录）", "", BRAND_NAME + (" | 已登录" if access else " | 令牌失效"), self._structured_body([("YouTube 账号", ""), ("状态：已登录", "")]), "已登录，可在首页使用订阅、历史记录等分类")
        with self._lock:
            dev = self._local_store.get("yt:device")
        if not isinstance(dev, dict) or (dev.get("exp") or 0) <= int(time.time()):
            dev = self._start_device_code()
        code = str(dev.get("userCode") or "")
        msg = "请在浏览器打开 google.com/device，输入验证码 " + code + " 完成授权（30 分钟内有效），授权后重新进入登录详情"
        return self._notice_vod("ytlogin", "登录 YouTube 账号 · 验证码 " + code, "", BRAND_NAME + " | 验证码 " + code + "（google.com/device）", self._structured_body([("登录 YouTube 账号", ""), ("验证码：" + code, "")]), msg)

    def _detail(self, raw_id):
        if raw_id == "ytlogin":
            return self._login_detail()
        if raw_id.startswith("pl:"):
            return self._playlist_detail(raw_id[3:])
        if raw_id.startswith("ch:"):
            return self._channel_detail(raw_id[3:])
        return self._video_detail(raw_id)

    def detailContent(self, ids):
        id_list = [ids] if isinstance(ids, str) else (list(ids) if ids else [])
        if not id_list:
            return {"list": []}
        out = []
        for raw in id_list:
            try:
                out.append(self._detail(str(raw)))
            except Exception as e:
                return {"list": [], "msg": str(e)}
        return {"list": out}

    def _play_from_candidates(self, results, kinds, target):
        candidates = self._round_candidates(results, kinds)
        for res in candidates:
            if not res["master"]:
                continue
            ua = self._client_ua(res["kind"])
            ok, heights = self._master_heights(res["master"], ua)
            if not ok:
                continue
            url = res["master"]
            if target and len(heights) > 1:
                picked = _pick_height([h for h, _avc in heights], target)
                if picked:
                    url = self._worker_url(picked, res["master"])
            result = {"parse": 0, "url": url, "header": {"User-Agent": ua}}
            subs = self._subtitle_list(res["slim"])
            if subs:
                result["subs"] = subs
            return result
        best = max((r for r in candidates if r["progressive"]), key=lambda r: r.get("progressive_height", 0), default=None)
        if best is not None:
            result = {"parse": 0, "url": best["progressive"] + ("&" if "?" in best["progressive"] else "?") + "format=.mp4", "header": {"User-Agent": self._client_ua(best["kind"])}}
            subs = self._subtitle_list(best["slim"])
            if subs:
                result["subs"] = subs
            return result
        return None

    def playerContent(self, flag, id, vipFlags):
        pid = str(id or "").strip()
        if pid.startswith("notice@@"):
            return {"parse": 0, "msg": urllib.parse.unquote(pid[len("notice@@"):])}
        if not pid or pid.startswith("pl:") or pid.startswith("ch:") or pid == "ytlogin":
            return {"parse": 0, "msg": "缺少视频 ID"}
        logged_in, kinds = self._is_logged_in(), PLAYER_KINDS
        m = re.match(r"^(\d+)p", str(flag or ""))
        target = int(m.group(1)) if m else self._default_quality_target()
        results = self._player_round(pid, kinds, self._sts())
        played = self._play_from_candidates(results, kinds, target)
        if played is not None:
            return played
        saw_ok, saw_login_required, error_reason, last_reason = self._round_summary(results, kinds)
        diag_results, embed_res, embed_attempted = results, None, False
        error_decisive = bool(error_reason) and not saw_login_required and not saw_ok
        if saw_login_required and not saw_ok and not error_decisive:
            self._visitor_refetch()
            time.sleep(1.0)
            results2 = self._player_round(pid, kinds, self._sts(), use_cache=False)
            played = self._play_from_candidates(results2, kinds, target)
            if played is not None:
                return played
            ok2, lr2, err2, last2 = self._round_summary(results2, kinds)
            saw_ok, saw_login_required = saw_ok or ok2, saw_login_required or lr2
            error_reason, last_reason = err2 or error_reason, last2 or last_reason
            diag_results, embed_attempted = results2, True
            embed_res = self._embed_player(pid)
            if embed_res is not None and embed_res.get("usable"):
                played = self._play_from_candidates({"WEB_EMBED": embed_res}, ["WEB_EMBED"], target)
                if played is not None:
                    return played
            if embed_res is not None and embed_res.get("status") == "LOGIN_REQUIRED":
                saw_login_required = True
            error_decisive = bool(error_reason) and not saw_login_required and not saw_ok
        if saw_ok:
            return {"parse": 1, "url": self.siteUrl + "/watch?v=" + urllib.parse.quote(pid, safe=""), "header": {"User-Agent": TV_UA}}
        if error_decisive:
            return {"parse": 0, "msg": "播放解析失败：" + error_reason}
        if saw_login_required:
            msg = "播放解析失败：YouTube 风控拦截（LOGIN_REQUIRED），请稍后重试或更换网络" if logged_in else "播放解析失败：YouTube 要求登录验证，请先在「登录账号」分类完成登录后重试"
            if last_reason:
                msg += "（站方返回：" + last_reason + "）"
            msg += self._lr_diag(diag_results, kinds, logged_in, embed_res, embed_attempted)
            return {"parse": 0, "msg": msg}
        return {"parse": 0, "msg": "播放解析失败：" + (last_reason or "网络错误")}

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return bool(low) and (".m3u8" in low or ".mp4" in low or ("googlevideo" in low and "videoplayback" in low))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url):
        return ""

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None
