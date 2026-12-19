# FCJAV 標準版爬虫（requests.Session() - OK影視播放相容優化版）
import base64
import json
import re
from urllib.parse import quote, unquote, urlsplit
import requests

from base.spider import Spider

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
DEFAULT_HOST = "https://fcjav.com"
SITE_NAME = "FCJAV"
BRAND = "蝴蝶影视"
ACTOR_BRAND = "🦋 TG群: @tvshare23"
DIRECTOR_BRAND = "🦋 蝴蝶影视"
PLAY_FROM = "蝴蝶专线"
RELATED_LINE = "相关推荐"
TIMEOUT_S = 6.0
PLAY_TIMEOUT_S = 5.0
PAGE_SIZE = 24
PIC_RATIO = 0.70
VIDEO_EXTS = (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd")

CATEGORIES = [
    ("movies?genre=censored", "有码 (Censored)"),
    ("movies?genre=uncensored", "无码 (Uncensored)"),
    ("movies", "最新/全部"),
    ("movies?genre=amateur", "业余"),
    ("movies?genre=reducing-mosaic", "减薄马赛克"),
    ("genre/uncensored-leaked", "无码流出"),
    ("label/s1-no-1-style", "S1 NO.1"),
    ("label/madonna", "Madonna"),
    ("label/moodyz-diva", "MOODYZ"),
    ("label/sod-star", "SOD star"),
    ("label/hhh-group", "HHH Group"),
    ("label/oppai", "OPPAI"),
    ("label/glory-quest", "GLORY QUEST"),
    ("genre/amateur", "素人"),
    ("genre/anal", "肛交"),
    ("genre/av-idol", "AV女优"),
    ("genre/beautiful-girl", "美少女"),
    ("genre/big-tits", "巨乳"),
    ("genre/blowjob", "口交"),
    ("genre/cosplay", "Cosplay"),
    ("genre/creampie", "中出"),
    ("genre/cumshot", "颜射"),
    ("genre/bondage", "束缚"),
]


def _movie_filter_rows():
    return [
        {"key": "sort", "name": "排序", "init": "desc", "value": [{"n": "最新更新", "v": "desc"}, {"n": "发布日期", "v": "release"}, {"n": "最多观看", "v": "viewed"}, {"n": "最受喜欢", "v": "liked"}, {"n": "最多收藏", "v": "favorite"}, {"n": "最早更新", "v": "asc"}]},
        {"key": "quality", "name": "清晰度", "init": "all", "value": [{"n": "全部", "v": "all"}, {"n": "高清(HD)", "v": "hd"}, {"n": "普清(SD)", "v": "sd"}]},
        {"key": "year", "name": "年份", "init": "all", "value": [{"n": "全部", "v": "all"}] + [{"n": str(y), "v": str(y)} for y in range(2026, 2021, -1)]},
    ]


def unescape_html(s):
    s = str(s or "")
    for k, v in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&nbsp;", " ")):
        s = s.replace(k, v)
    s = re.sub(r"&#0?39;", "'", s)
    return re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), s)


def clean_text(s):
    return re.sub(r"\s+", " ", unescape_html(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def sanitize_ep_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


class _NotFound(Exception):
    pass


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.host = DEFAULT_HOST
        self.token = ""

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self.token = ""
        host = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or "")
            self.token = str(extend.get("token") or "").strip()
        elif extend:
            s = str(extend).strip()
            if s.startswith("http"):
                host = s
            else:
                try:
                    data = json.loads(s)
                    if isinstance(data, dict):
                        host = str(data.get("host") or "")
                        self.token = str(data.get("token") or "").strip()
                except Exception:
                    host = ""
        if host.startswith("http"):
            self.host = host.rstrip("/")
        return None

    def _format_pic(self, url, referer=""):
        if not url:
            return ""
        ref = referer or (self.host + "/")
        return "%s@Referer=%s&User-Agent=%s" % (url, quote(ref, safe=""), quote(UA, safe=""))

    def _fetch(self, target, referer=None, method="GET", data=None, extra_headers=None, timeout=TIMEOUT_S, retries=1):
        url = str(target or "")
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.host + url
        headers = {
            "User-Agent": UA,
            "Referer": referer or (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        if self.token:
            headers["Authorization"] = self.token
        if extra_headers:
            headers.update(extra_headers)
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self.session.post(url, data=data, headers=headers, timeout=timeout) if method == "POST" else self.session.get(url, headers=headers, timeout=timeout)
                code = int(resp.status_code)
                if code in (451, 429) and attempt < retries:
                    last_err = f"HTTP {code}"
                    continue
                return {"code": code, "text": resp.text or "", "err": ""}
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
        return {"code": -1, "text": "", "err": last_err}

    def _fetch_page(self, target, referer=None, method="GET", data=None, extra_headers=None, timeout=TIMEOUT_S, retries=1):
        res = self._fetch(target, referer, method, data, extra_headers, timeout=timeout, retries=retries)
        if res.get("err"):
            raise RuntimeError("请求失败：" + str(res.get("err")))
        code = res.get("code", 0)
        if code == 404:
            raise _NotFound("未找到该影片")
        if code == 403:
            raise RuntimeError("请求被站方拦截（HTTP 403），请稍后重试")
        if code < 200 or code >= 300:
            raise RuntimeError(f"请求失败：HTTP {code}")
        return res.get("text") or ""

    def _abs_url(self, u, host):
        u = str(u or "").strip().replace("\\/", "/")
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        return (host or DEFAULT_HOST) + (u if u.startswith("/") else "/" + u)

    def _origin(self, u):
        m = re.match(r"^(https?://[^/]+)", str(u or ""), re.I)
        return m.group(1) if m else ""

    def _meta_content(self, html, prop):
        for pat in (
            r"<meta[^>]+(?:property|name)=[\"']" + prop + r"[\"'][^>]+content=[\"']([^\"']*)[\"']",
            r"<meta[^>]+content=[\"']([^\"']*)[\"'][^>]+(?:property|name)=[\"']" + prop + r"[\"']",
        ):
            m = re.search(pat, html, re.I)
            if m:
                return unescape_html(m.group(1))
        return ""

    def _parse_list(self, html, host):
        items = []
        ref = host + "/"
        for block in str(html or "").split('class="ml-item"')[1:]:
            scope = block[:1500]
            lm = re.search(r"href=[\"']((?:https?://[^\"']*)?/v/[^\"']+)[\"']", scope, re.I)
            if not lm:
                continue
            vid = lm.group(1).rstrip("/").split("/v/")[-1]
            tm = re.search(r"(?:data-title|title)=[\"']([^\"']+)[\"']", scope, re.I)
            name = (clean_text(tm.group(1)) if tm else "") or vid.upper()
            pm = re.search(r"(?:data-original|data-src|data-lazy-src)\s*=\s*[\"']([^\"']+)[\"']", scope, re.I) or re.search(r"<img[^>]+src\s*=\s*[\"']([^\"']+)[\"']", scope, re.I)
            pic_raw = self._abs_url(pm.group(1), host) if pm else ""
            rm = re.search(r"class=[\"'][^\"']*(?:mli-runtimes|mli-quality)[^\"']*[\"'][^>]*>([^<]+)<", scope, re.I)
            remarks = clean_text(rm.group(1)) if rm else "高清"
            items.append({
                "vod_id": vid + "@@" + quote(pic_raw, safe=""),
                "vod_name": name,
                "vod_pic": self._format_pic(pic_raw, ref),
                "vod_remarks": f"{BRAND} | {remarks}",
                "style": {"type": "rect", "ratio": PIC_RATIO},
            })
        return items

    def _build_cat_url(self, tid, page, extend):
        clean = unquote(str(tid or "movies")).strip("/")
        if clean.startswith("movies"):
            parts = clean.split("?")
            q = {}
            if len(parts) > 1:
                for kv in parts[1].split("&"):
                    p = kv.split("=")
                    if p[0]:
                        q[p[0]] = unquote(p[1]) if len(p) > 1 else ""
            q["pg"] = str(page)
            if "type" not in q and "genre" not in q:
                q["type"] = "all"
            f = extend or {}
            if f.get("sort"):
                q["sort"] = str(f["sort"])
            if f.get("quality") and str(f["quality"]) != "all":
                q["quality"] = str(f["quality"])
            if f.get("year") and str(f["year"]) != "all":
                q["year"] = str(f["year"])
            return "/" + parts[0] + "?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in q.items())
        return "/" + clean + (f"/pg-{page}" if page > 1 else "")

    def _empty_page(self, page, msg=""):
        res = {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if msg:
            res["msg"] = msg
        return res

    def _page_form(self, items, page):
        if not items:
            return self._empty_page(page)
        return {"list": items, "page": page, "pagecount": (page + 1) if len(items) >= PAGE_SIZE else page, "limit": PAGE_SIZE, "total": 0}

    def _brand_block(self):
        return "\n".join([f"🦋 蝴蝶影视交流群: @tvshare23", f"当前主站: {self.host}", "━" * 28])

    def _build_episodes(self, html, slug):
        pairs, seen = [], set()
        for m in re.finditer(r'data-source="(\d+)"\s+data-id="(\d+)"', html):
            key = f"{m.group(1)}|{m.group(2)}"
            if key not in seen:
                seen.add(key)
                pairs.append((m.group(1), m.group(2)))
        names = [m.group(1) for m in re.finditer(r'class="switch-source[^"]*"[^>]*>[\s\S]*?</i>\s*([A-Za-z0-9]+)\s*</button>', html)]
        eps = [
            (sanitize_ep_name(names[i] if i < len(names) else f"线路{i+1}"), json.dumps({"filmId": p[0], "eid": p[1], "slug": slug}))
            for i, p in enumerate(pairs)
        ]
        f4 = [e for e in eps if e[0].upper() == "F4"]
        return f4 or eps or [("正片", json.dumps({"filmId": "", "eid": "", "slug": slug}))]

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": cname} for cid, cname in CATEGORIES]
        result = {"class": classes}
        if filter:
            result["filters"] = {cid: _movie_filter_rows() for cid, _ in CATEGORIES if cid.startswith("movies")}
        return result

    def homeVideoContent(self):
        try:
            return {"list": self._parse_list(self._fetch_page("/movies"), self.host)}
        except (RuntimeError, _NotFound) as e:
            return {"list": [], "msg": str(e)}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        try:
            html = self._fetch_page(self._build_cat_url(tid, page, extend or {}))
        except (RuntimeError, _NotFound) as e:
            return self._empty_page(page, str(e))
        return self._page_form(self._parse_list(html, self.host), page)

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        kw = str(key or "").strip()
        if not kw:
            return self._empty_page(page)
        try:
            html = self._fetch_page("/search/" + quote(kw, safe="") + (f"/pg-{page}" if page > 1 else ""))
        except (RuntimeError, _NotFound) as e:
            return self._empty_page(page, str(e))
        return self._page_form(self._parse_list(html, self.host), page)

    def _detail(self, video_id):
        raw = str(video_id or "")
        vid, ref_pic = raw.split("@@", 1) if "@@" in raw else (raw, "")
        ref_pic = unquote(ref_pic) if ref_pic else ""
        durl = vid if vid.startswith("http") else f"{self.host}/v/{vid}"
        slug = vid.rstrip("/").split("/v/")[-1]
        if not slug:
            return {"list": [], "msg": "未找到该影片"}
        try:
            html = self._fetch_page(durl)
        except _NotFound:
            return {"list": [], "msg": "未找到该影片"}
        hm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        name = clean_text(hm.group(1)) if hm else ""
        poster_raw = ref_pic if ref_pic.startswith("http") else (self._meta_content(html, "og:image") or "")
        poster = self._format_pic(poster_raw, durl)
        desc = self._meta_content(html, "description") or self._meta_content(html, "og:description") or ""
        eps = self._build_episodes(html, slug)
        related_cards = []
        pos = html.find("You May Also Like")
        if pos >= 0:
            for card in self._parse_list(html[pos:], self.host):
                cv = card["vod_id"].split("@@", 1)[0]
                if cv != slug:
                    related_cards.append((cv, card["vod_name"]))
        content_lines = [self._brand_block()]
        body = re.sub(r"\s+", " ", desc.replace("导演", "")).strip()
        content_lines.append(body or f"{name or slug} · {PLAY_FROM} · {slug}")
        play_from_parts = [PLAY_FROM]
        play_url_parts = ["#".join(f"{nm}${val}" for nm, val in eps)]
        if related_cards:
            play_from_parts.append(RELATED_LINE)
            play_url_parts.append("#".join(f"{sanitize_ep_name(t)}$rel:{v}" for v, t in related_cards))
        vod = {
            "vod_id": raw,
            "vod_name": name or vid,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": ACTOR_BRAND,
            "vod_director": DIRECTOR_BRAND,
            "vod_remarks": f"{BRAND} | 超清正片",
            "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(play_from_parts),
            "vod_play_url": "$$$".join(play_url_parts),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(vid) for vid in ids]
        except Exception as e:
            return {"list": [], "msg": str(e) or "详情加载失败"}
        merged = []
        for r in responses:
            if not r.get("list"):
                return {"list": [], "msg": r.get("msg") or "未找到该影片"}
            merged.extend(r["list"])
        return {"list": merged}

    def _decode_player_enc(self, enc, pk):
        clean = re.sub(r"[^A-Za-z0-9+/=]", "", str(enc or ""))
        clean += "=" * (-len(clean) % 4)
        raw = base64.b64decode(clean)
        key = [ord(c) & 255 for c in str(pk or "")]
        if not key:
            return ""
        return bytes(bytearray([b ^ key[i % len(key)] for i, b in enumerate(raw)])).decode("utf-8", errors="ignore")

    def _direct_result(self, url, referer, origin=""):
        path = urlsplit(url).path.lower()
        header = {"User-Agent": UA, "Referer": referer}
        eff_origin = origin or self._origin(referer)
        if eff_origin:
            header["Origin"] = eff_origin
        res = {"parse": 0, "url": url, "header": header}
        if ".m3u8" in path or not path.endswith(VIDEO_EXTS):
            res["format"] = "hls"
        return res

    def playerContent(self, flag, id, vipFlags):
        vid_id = str(id or "")
        if vid_id.startswith("rel:"):
            target = vid_id[4:]
            try:
                target_html = self._fetch_page(f"{self.host}/v/{target}", timeout=PLAY_TIMEOUT_S, retries=0)
            except Exception as e:
                return {"parse": 0, "msg": str(e)}
            eps = self._build_episodes(target_html, target)
            vid_id = eps[0][1]
        ref = {}
        if vid_id.startswith("{"):
            try:
                ref = json.loads(vid_id)
            except Exception:
                ref = {}
        slug = str(ref.get("slug") or ("" if vid_id.startswith("{") else vid_id))
        if not slug:
            return {"parse": 0, "msg": "缺少播放标识"}
        page_url = f"{self.host}/v/{slug}"
        try:
            html = self._fetch_page(page_url, referer=page_url, timeout=PLAY_TIMEOUT_S, retries=0)
        except Exception as e:
            return {"parse": 0, "msg": str(e)}
        ptm = re.search(r'__pt\s*=\s*"([^"]+)"', html)
        pkm = re.search(r'__pk\s*=\s*"([^"]+)"', html)
        film_id = str(ref.get("filmId") or "")
        eid = str(ref.get("eid") or "")
        if not film_id:
            dm = re.search(r'data-source="(\d+)"\s+data-id="(\d+)"', html)
            if dm:
                film_id = dm.group(1)
                eid = eid or dm.group(2)
        if not film_id or not eid or not ptm or not pkm:
            return {"parse": 0, "msg": "未找到播放地址"}
        body = f"episode={quote(eid, safe='')}&filmId={quote(film_id, safe='')}&pt={quote(ptm.group(1), safe='')}"
        try:
            resp_text = self._fetch_page(
                "/ajax/player",
                referer=page_url,
                method="POST",
                data=body,
                extra_headers={
                    "X-Requested-With": "XMLHttpRequest",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "Origin": self.host,
                },
                timeout=PLAY_TIMEOUT_S,
                retries=0,
            )
            j = json.loads(resp_text or "{}")
        except Exception as e:
            return {"parse": 0, "msg": str(e)}
        iframe_html = self._decode_player_enc(j["player_enc"], pkm.group(1)) if j.get("player_enc") else str(j.get("player") or "")
        sm = re.search(r'src="([^"]+)"', iframe_html)
        iframe_url = sm.group(1) if sm else ""
        if not iframe_url:
            return {"parse": 0, "msg": "未找到播放地址"}
        try:
            ih = self._fetch_page(
                iframe_url,
                referer=page_url if "f4scdn.com/e/" in iframe_url else self.host + "/",
                timeout=PLAY_TIMEOUT_S,
                retries=0,
            )
        except Exception as e:
            return {"parse": 0, "url": iframe_url, "header": {"User-Agent": UA, "Referer": page_url}, "parse": 1}
        am = re.search(r'data-api="([^"]+)"', ih)
        if am:
            api = am.group(1).replace("&amp;", "&")
            if api.startswith("/"):
                api = self._origin(iframe_url) + api
            try:
                aj = json.loads(
                    self._fetch_page(
                        api + ("&" if "?" in api else "?") + "ab=0",
                        referer=iframe_url,
                        extra_headers={"Accept": "application/json, text/javascript, */*; q=0.01", "X-Requested-With": "XMLHttpRequest"},
                        timeout=PLAY_TIMEOUT_S,
                        retries=0,
                    )
                    or "{}"
                )
                stream = str(aj.get("src") or aj.get("url") or "")
                if stream:
                    return self._direct_result(self._abs_url(stream, self._origin(iframe_url)), iframe_url, self._origin(iframe_url))
            except Exception:
                pass
        for pat in (r"var\s+urlPlay\s*=\s*['\"]([^'\"]+)['\"]", r"[\"']file[\"']\s*:\s*[\"']([^\"']+)[\"']"):
            m = re.search(pat, ih)
            if m and m.group(1):
                return self._direct_result(self._abs_url(m.group(1), self.host), page_url, self.host)
        return {"parse": 1, "url": iframe_url, "header": {"User-Agent": UA, "Referer": page_url}}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "not found", {}]

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

