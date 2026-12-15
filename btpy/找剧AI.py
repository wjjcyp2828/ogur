# -*- coding: utf-8 -*-
# 找剧AI 通用爬虫（兼容 FongMi 与 OK影视标准版）

import gzip
import hashlib
import hmac
import json
import re
import sys
import time
import urllib.parse
import uuid
import zlib

sys.path.append('..')
import requests
from base.spider import Spider as BaseSpider


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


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


SITE_HOST = "https://zhaoju1.com"
SIGN_KEY = "8f18c8e472a9fefbab7108f5c447f69b48a4b5d34f662ed83163167fc10fb3b8"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 20
TIMEOUT_MS = 8000
RECT = 0.75
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
SOURCE_NAME = "官方线路"
PLAY_FROM = "蝴蝶专线"

KIND_LABELS = {
    "movie": "电影",
    "series": "电视剧",
    "anime": "动漫",
    "variety": "综艺",
    "short_drama": "短剧",
}

KINDS = [
    "series",
    "movie",
    "anime",
    "variety",
    "short_drama",
]

CATEGORIES = [
    {"type_id": "recommend", "type_name": "AI找剧"},
    {"type_id": "updates", "type_name": "最近更新"},
    {"type_id": "series", "type_name": "电视剧"},
    {"type_id": "movie", "type_name": "电影"},
    {"type_id": "anime", "type_name": "动漫"},
    {"type_id": "variety", "type_name": "综艺"},
    {"type_id": "short_drama", "type_name": "短剧"},
]

AREA_OPTS = [
    "大陆",
    "香港",
    "台湾",
    "日本",
    "韩国",
    "欧美",
    "英国",
    "泰国",
    "其它",
]

LANG_OPTS = [
    "国语",
    "粤语",
    "英语",
    "韩语",
    "日语",
    "西班牙语",
    "法语",
    "德语",
    "意大利语",
    "泰国语",
    "其它",
]

YEAR_OPTS = [
    "今年",
    "去年",
    "更早",
    "90年代",
    "80年代",
    "1980年以前",
]

GENRE_MOVIE = [
    "喜剧", "爱情", "动作", "犯罪", "科幻", "奇幻",
    "冒险", "灾难", "恐怖", "惊悚", "剧情", "战争",
    "歌舞", "经典", "悬疑", "动画", "同性", "网络电影",
]

GENRE_SERIES = [
    "偶像", "爱情", "言情", "古装", "历史", "玄幻",
    "谍战", "历险", "都市", "科幻", "军旅", "喜剧",
    "武侠", "江湖", "罪案", "青春", "家庭", "战争",
    "悬疑", "穿越", "宫廷", "神话", "商战", "警匪",
    "动作", "惊悚", "剧情", "同性", "奇幻",
]

GENRE_ANIME = [
    "热血", "格斗", "机战", "少女", "竞技", "科幻",
    "魔幻", "爆笑", "推理", "冒险", "恋爱", "校园",
    "治愈", "泡面", "穿越", "灵异", "耽美", "剧场版",
    "其它",
]

GENRE_VARIETY = [
    "真人秀", "选秀", "网综", "脱口秀", "搞笑", "竞技",
    "情感", "访谈", "演唱会", "晚会", "其它",
]

GENRE_SHORT = [
    "真人剧", "comic", "偶像", "爱情", "言情", "古装",
    "历史", "玄幻", "谍战", "都市", "历险", "科幻",
    "军旅", "喜剧", "武侠", "江湖", "罪案", "青春",
    "家庭", "战争", "悬疑", "穿越", "宫廷", "神话",
    "商战", "警匪", "动作", "惊悚", "剧情",
]

AREA_MAP = {
    "大陆": "中国大陆",
    "香港": "中国香港",
    "台湾": "中国台湾",
}


def _filter_options(keys, all_label, label_map=None):
    opts = [{"n": all_label, "v": ""}]
    for key in keys:
        label = key
        if label_map and key in label_map:
            label = label_map[key]
        opts.append({"n": label, "v": key})
    return opts


def _filter_rows(genre_keys, genre_label_map=None):
    rows = []
    rows.append({
        "key": "genre",
        "name": "分类",
        "init": "",
        "value": _filter_options(genre_keys, "全部分类", genre_label_map),
    })
    rows.append({
        "key": "area",
        "name": "地区",
        "init": "",
        "value": _filter_options(AREA_OPTS, "全部地区"),
    })
    rows.append({
        "key": "language",
        "name": "语言",
        "init": "",
        "value": _filter_options(LANG_OPTS, "全部语言"),
    })
    rows.append({
        "key": "year",
        "name": "年份",
        "init": "",
        "value": _filter_options(YEAR_OPTS, "全部年份"),
    })
    rows.append({
        "key": "sort",
        "name": "排序",
        "init": "heat_desc",
        "value": [
            {"n": "最热", "v": "heat_desc"},
            {"n": "最新", "v": "updated_desc"},
        ],
    })
    return rows


FILTERS = {
    "movie": _filter_rows(GENRE_MOVIE),
    "series": _filter_rows(GENRE_SERIES),
    "anime": _filter_rows(GENRE_ANIME),
    "variety": _filter_rows(GENRE_VARIETY),
    "short_drama": _filter_rows(GENRE_SHORT, {"comic": "漫剧"}),
}


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE_HOST
        self._ua = USER_AGENT
        self.options = {}
        self._mem_cache = {}

    def getName(self):
        return "找剧AI"

    def init(self, extend=""):
        host = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or "").strip()
        elif extend:
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    host = str(parsed.get("host") or "").strip()
            except Exception:
                host = ""
            if not host and isinstance(extend, str):
                text = extend.strip()
                if text.startswith("http"):
                    host = text
        if host and host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = url.lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def _sign_headers(self, method, path_query):
        ts = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex
        msg = method + "\n" + path_query + "\n" + ts + "\n" + nonce
        sig = hmac.new(
            SIGN_KEY.encode("utf-8"),
            msg.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "x-ai-movie-timestamp": ts,
            "x-ai-movie-nonce": nonce,
            "x-ai-movie-signature": sig,
        }

    def _req_once(self, url, method, headers, body=None, timeout_ms=TIMEOUT_MS):
        timeout_sec = max(1, int(timeout_ms / 1000)) if timeout_ms else 8
        if hasattr(self, "net") and hasattr(self.net, "req"):
            options = {
                "method": method,
                "headers": dict(headers),
                "timeout": timeout_ms,
                "buffer": 3,
            }
            if body is not None:
                options["postType"] = "json"
                options["data"] = body
            resp = self.net.req(url, options)
            if isinstance(resp, dict):
                return resp
        if method.upper() == "POST":
            r = requests.post(url, headers=headers, json=body, timeout=timeout_sec)
        else:
            r = requests.get(url, headers=headers, timeout=timeout_sec)
        return {"code": r.status_code, "content": r.content, "headers": r.headers, "error": ""}

    def _signed(self, method, path_query, body=None, cookie=""):
        url = self.siteUrl + path_query
        last_err = ""
        for attempt in range(2):
            headers = self._sign_headers(method, path_query)
            headers["Accept"] = "application/json"
            headers["User-Agent"] = self._ua
            if cookie:
                headers["Cookie"] = cookie
            if body is not None:
                headers["Content-Type"] = "application/json"
            try:
                resp = self._req_once(url, method, headers, body=body, timeout_ms=TIMEOUT_MS)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            code = resp.get("code", 0)
            if code in (451, 403, 429) and attempt == 0:
                continue
            content = resp.get("content", b"")
            if isinstance(content, str):
                raw = content.encode("utf-8")
            else:
                raw = bytes(content)
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        pass
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("utf-8", "replace")
            resp["content"] = text
            return resp
        raise RuntimeError(last_err or "请求失败")

    def _parse_json(self, resp):
        content = resp.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        if not isinstance(content, str):
            raise RuntimeError("接口返回格式无效")
        text = content.strip()
        if not text:
            raise RuntimeError("接口返回为空")
        try:
            return json.loads(text)
        except Exception:
            raise RuntimeError("接口返回不是有效 JSON")

    def _err_text(self, resp):
        try:
            d = self._parse_json(resp)
        except Exception:
            return ""
        if isinstance(d, dict):
            if d.get("message"):
                return str(d.get("message"))
            err = d.get("error")
            if isinstance(err, dict) and err.get("message"):
                return str(err.get("message"))
            if isinstance(err, str):
                return err
        return ""

    def _signed_json(self, method, path_query, body=None, cookie=""):
        resp = self._signed(method, path_query, body=body, cookie=cookie)
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            msg = self._err_text(resp)
            if msg:
                raise RuntimeError(msg)
            raise RuntimeError("HTTP %s" % code)
        return self._parse_json(resp)

    def _extract_session(self, headers):
        raw = None
        if isinstance(headers, dict):
            raw = headers.get("Set-Cookie")
            if raw is None:
                raw = headers.get("set-cookie")
        if isinstance(raw, list):
            text = "; ".join(raw)
        elif raw:
            text = str(raw)
        else:
            text = ""
        m = re.search(r"ai_movie_session=[^;]+", text)
        if m:
            return m.group(0)
        return ""

    def _local_get(self, key, default=""):
        if hasattr(self, "local") and hasattr(self.local, "get"):
            try:
                value = self.local.get(key, default)
                if value is not None:
                    return value
            except Exception:
                pass
        return self._mem_cache.get(key, default)

    def _local_set(self, key, value):
        self._mem_cache[key] = value
        if hasattr(self, "local") and hasattr(self.local, "set"):
            try:
                self.local.set(key, value)
            except Exception:
                pass

    def _local_delete(self, key):
        self._mem_cache.pop(key, None)
        if hasattr(self, "local") and hasattr(self.local, "delete"):
            try:
                self.local.delete(key)
            except Exception:
                pass

    def _ensure_session(self):
        cookie = self._local_get("zhaoju_session", "")
        if cookie:
            return cookie
        anon_id = self._local_get("zhaoju_anon_id", "")
        if not anon_id:
            anon_id = "web_" + str(uuid.uuid4())
            self._local_set("zhaoju_anon_id", anon_id)
        resp = self._signed("POST", "/v1/users/anonymous", body={"anonymous_id": anon_id})
        code = resp.get("code", 0)
        if code not in (200, 201):
            raise RuntimeError(self._err_text(resp) or ("创建匿名会话失败 HTTP %s" % code))
        cookie = self._extract_session(resp.get("headers") or {})
        if cookie:
            self._local_set("zhaoju_session", cookie)
            return cookie
        return ""

    def _clear_session(self):
        self._local_delete("zhaoju_session")

    def _encode_query(self, q):
        parts = []
        for key in q:
            parts.append(
                urllib.parse.quote(str(key), safe="")
                + "="
                + urllib.parse.quote(str(q[key]), safe="")
            )
        return "&".join(parts)

    def _path_segment(self, value):
        return urllib.parse.quote(str(value or ""), safe="-_")

    def _apply_year(self, q, year_key):
        now_year = time.localtime().tm_year
        if year_key == "今年":
            q["year"] = str(now_year)
        elif year_key == "去年":
            q["year"] = str(now_year - 1)
        elif year_key == "更早":
            q["year_lte"] = str(now_year - 2)
        elif year_key == "90年代":
            q["year_gte"] = "1990"
            q["year_lte"] = "1999"
        elif year_key == "80年代":
            q["year_gte"] = "1980"
            q["year_lte"] = "1989"
        elif year_key == "1980年以前":
            q["year_lte"] = "1979"

    def _catalog_query(self, kind, filters, page):
        q = {}
        if kind:
            q["kind"] = kind
        q["sort"] = "heat_desc"
        q["page"] = str(page)
        q["limit"] = str(PAGE_SIZE)
        filters = filters or {}
        sort = str(filters.get("sort") or "")
        if sort:
            q["sort"] = sort
        if kind:
            genre = str(filters.get("genre") or "")
            area = str(filters.get("area") or "")
            language = str(filters.get("language") or "")
            year = str(filters.get("year") or "")
            if genre:
                if kind == "short_drama" and genre == "真人剧":
                    q["exclude_genres"] = "AI漫剧"
                elif kind == "short_drama" and genre == "comic":
                    q["genre"] = "AI漫剧"
                else:
                    q["genre"] = genre
            if area:
                q["area"] = AREA_MAP.get(area, area)
            if language:
                q["language"] = language
            if year:
                self._apply_year(q, year)
        return "/v1/browse/catalog?" + self._encode_query(q)

    def _catalog(self, kind, filters, page):
        path_query = self._catalog_query(kind, filters, page)
        d = self._signed_json("GET", path_query)
        cards = d.get("cards") or []
        items = []
        for card in cards:
            item = self._card(card)
            if item:
                items.append(item)
        items = self._dedupe(items)
        pagination = d.get("pagination") or {}
        total = pagination.get("total")
        if not isinstance(total, int) or isinstance(total, bool):
            total = None
        return items, total

    def _pic(self, url):
        if not url or not str(url).startswith("http"):
            return ""
        if hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl({"type": "img", "url": str(url)})
            except Exception:
                pass
        return str(url)

    def _card(self, card):
        if not card or not card.get("id") or not card.get("title"):
            return None
        meta = str(card.get("remarks") or "")
        if not meta and card.get("year") is not None:
            meta = str(card.get("year"))
        return {
            "vod_id": str(card["id"]),
            "vod_name": str(card["title"]),
            "vod_pic": self._pic(card.get("poster_url") or ""),
            "vod_remarks": format_remarks("蝴蝶影视", meta),
            "style": {"type": "rect", "ratio": RECT},
        }

    def _dedupe(self, items):
        out = []
        seen = {}
        for item in items:
            if not item:
                continue
            vid = item.get("vod_id") or ""
            if not vid or vid in seen:
                continue
            seen[vid] = 1
            out.append(item)
        return out

    def _home_feed(self):
        d = self._signed_json("GET", "/v1/feed/home?scope=public&mode=preview&sections=3&cards=10")
        items = []
        for section in (d.get("sections") or []):
            for card in (section.get("cards") or []):
                item = self._card(card)
                if item:
                    items.append(item)
        return self._dedupe(items)

    def _page_result(self, items, page, total):
        if isinstance(total, int) and not isinstance(total, bool) and total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < 1:
                pagecount = 1
            return {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": total,
            }
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if len(items) >= PAGE_SIZE:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": len(items),
        }

    def _clean_text(self, text):
        if not text:
            return ""
        clean = str(text)
        clean = re.sub(r"<!--[\s\S]*?-->", " ", clean)
        clean = re.sub(r"<[^>]+>", " ", clean)
        clean = clean.replace("&amp;", "&")
        clean = clean.replace("&lt;", "<")
        clean = clean.replace("&gt;", ">")
        clean = clean.replace("&quot;", '"')
        clean = clean.replace("&#39;", "'")
        clean = clean.replace("&nbsp;", " ")
        clean = re.sub(r"[\r\n\t\s]+", " ", clean).strip()
        return clean

    def _synopsis(self, description, title, type_name, vid):
        lines = []
        lines.append("🦋 蝴蝶影视交流群: @tvshare23")
        lines.append("当前主站: " + self.siteUrl)
        lines.append("━" * 28)
        body = self._clean_text(description or "")
        if not body or "导演" in body or "導演" in body:
            parts = []
            if title and "导演" not in title and "導演" not in title:
                parts.append("标题：" + title)
            if type_name:
                parts.append("分类：" + type_name)
            parts.append("片源：" + SOURCE_NAME)
            parts.append("编号：" + vid)
            body = "\n".join(parts)
        lines.append(body)
        return "\n".join(lines)

    def _fetch_bytes(self, url):
        last_err = ""
        for attempt in range(2):
            headers = {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "Connection": "keep-alive",
            }
            try:
                resp = self._req_once(url, "GET", headers, timeout_ms=TIMEOUT_MS)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            code = resp.get("code", 0)
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                raise RuntimeError("HTTP %s" % code)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            raw = bytes(raw)
            if raw.startswith(b"\x1f\x8b"):
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            return raw
        raise RuntimeError(last_err or "请求失败")

    def homeContent(self, filter):
        result = {
            "class": CATEGORIES,
        }
        if filter:
            result["filters"] = FILTERS
        return result

    def homeVideoContent(self):
        try:
            items = self._home_feed()
        except Exception:
            return {"list": []}
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "")
        filters = extend if isinstance(extend, dict) else {}
        if tid == "recommend":
            if page == 1:
                items = self._home_feed()
                return {
                    "list": items,
                    "page": page,
                    "pagecount": 1,
                    "limit": PAGE_SIZE,
                    "total": len(items),
                }
            items, total = self._catalog("", filters, page)
            return self._page_result(items, page, total)
        if tid == "updates":
            items, total = self._catalog("", {"sort": "updated_desc"}, page)
            return self._page_result(items, page, total)
        if tid in KINDS:
            items, total = self._catalog(tid, filters, page)
            return self._page_result(items, page, total)
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        key = str(key or "").strip()
        if not key:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        q = {
            "q": key,
            "page": str(page),
            "limit": str(PAGE_SIZE),
        }
        path_query = "/v1/browse/catalog?" + self._encode_query(q)
        d = self._signed_json("GET", path_query)
        cards = d.get("cards") or []
        items = []
        for card in cards:
            item = self._card(card)
            if item:
                items.append(item)
        items = self._dedupe(items)
        pagination = d.get("pagination") or {}
        total = pagination.get("total")
        if not isinstance(total, int) or isinstance(total, bool):
            total = None
        return self._page_result(items, page, total)

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise RuntimeError("影片条目无效")
        d = self._signed_json("GET", "/v1/catalog/" + self._path_segment(vid))
        if not isinstance(d, dict) or not d.get("title"):
            raise RuntimeError("影片不存在或暂不可用")
        title = str(d.get("title") or "")
        kind = str(d.get("content_kind") or "")
        type_name = KIND_LABELS.get(kind, "")
        episodes = []
        for ep in (d.get("episodes") or []):
            token = ep.get("token") or ""
            if not token:
                continue
            name = str(ep.get("title") or "")
            if not name and ep.get("number") is not None:
                name = "第" + str(ep["number"]) + "集"
            if not name:
                name = "第" + str(len(episodes) + 1) + "集"
            name = name.replace("$", "").replace("#", "")
            episodes.append(name + "$" + str(token))
        if not episodes:
            raise RuntimeError("该影片暂无可播放分集")
        pic = self._pic(d.get("poster_url") or "")
        actors = []
        for actor in (d.get("actors") or []):
            if actor:
                actors.append(str(actor))
        actors.append(BRAND_ACTOR)
        vod_actor = "，".join(actors)
        remarks = str(d.get("remarks") or "")
        if not remarks and d.get("year") is not None:
            remarks = str(d.get("year"))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_actor": vod_actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks("蝴蝶影视", remarks),
            "vod_content": self._synopsis(d.get("description") or "", title, type_name, vid),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
        }
        if d.get("year") is not None and str(d.get("year")):
            vod["vod_year"] = str(d.get("year"))
        if type_name:
            vod["type_name"] = type_name
        if d.get("area"):
            vod["vod_area"] = str(d.get("area"))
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
            merged.extend(response.get("list") or [])
        return {"list": merged}

    def _resolve_line(self, ticket):
        last_err = ""
        for attempt in range(2):
            cookie = self._ensure_session()
            resp = self._signed(
                "POST",
                "/v1/playback/resolve-line?view=compact",
                body={"ticket": ticket},
                cookie=cookie,
            )
            code = resp.get("code", 0)
            if code == 401:
                self._clear_session()
                last_err = "该内容需要登录后播放（匿名会话已刷新，请重试）"
                continue
            if code not in (200, 201):
                raise RuntimeError(self._err_text(resp) or ("HTTP %s" % code))
            d = self._parse_json(resp)
            line = d.get("line") or {}
            media_url = str(line.get("url") or "")
            if not media_url:
                raise RuntimeError("未取得播放地址")
            kind = str(line.get("url_kind") or "")
            result = {
                "parse": 0,
                "url": media_url,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                },
            }
            if kind == "hls" and ".m3u8" not in media_url.lower():
                result["format"] = "hls"
            return result
        raise RuntimeError(last_err or "解析失败")

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        token = str(id or "").strip()
        if not token:
            return {
                "parse": 0,
                "url": "",
                "msg": "缺少播放单元",
            }
        try:
            d = self._signed_json(
                "GET",
                "/v1/playback/resolve/" + self._path_segment(token) + "?view=compact",
            )
        except Exception as e:
            return {
                "parse": 0,
                "url": "",
                "msg": str(e),
            }
        lines = d.get("line_options") or []
        if not lines:
            return {
                "parse": 0,
                "url": "",
                "msg": "暂无可播放线路",
            }
        ordered = sorted(
            lines,
            key=lambda ln: (
                1 if (ln or {}).get("selected") else 0,
                (ln or {}).get("preference_weight") or 0,
            ),
            reverse=True,
        )
        last_err = ""
        tried = 0
        for ln in ordered:
            if tried >= 3:
                break
            url = str((ln or {}).get("url") or "")
            if not url.startswith("resolve://"):
                continue
            ticket = url[len("resolve://"):]
            if not ticket:
                continue
            tried += 1
            try:
                return self._resolve_line(ticket)
            except Exception as e:
                last_err = str(e)
        return {
            "parse": 0,
            "url": "",
            "msg": last_err or "解析失败",
        }

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def localProxy(self, param):
        return self.proxy(param)

    def proxy(self, params):
        if not isinstance(params, dict):
            return [404, "text/plain", b""]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b""]
        try:
            raw = self._fetch_bytes(url)
        except Exception:
            return [404, "text/plain", b""]
        if len(raw) > 20971520:
            return [413, "text/plain", b""]
        mime = _img_mime(raw[:16])
        if not mime:
            return [404, "text/plain", b""]
        return [200, mime, raw]

    def destroy(self):
        self.options = {}
