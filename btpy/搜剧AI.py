# -*- coding: utf-8 -*-
# 搜剧AI 通用爬虫（兼容 FongMi 与 OK影视标准版）
import os
import re
import json
import gzip
import zlib
import sys
import time
import hmac
import hashlib
import urllib.parse
from urllib.parse import quote, urlsplit

sys.path.append('..')
import requests
from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 20
EPISODE_LIMIT = 100
COUNT_RE = re.compile(r"共\s*\d+\s*(集|首|部|个|条|话|片段)|已为您解析汇聚|解析汇聚")
MEDIA_SUFFIXES = (".m3u8", ".mp4", ".flv", ".ts")


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    SECRET = "f39d73aa7a6426203cdee1ef17b31d3b7ea8c23f4c59c62a3a8aa0f39ee5e79d"
    CLASSES = [
        ("latest", "最新上架"),
        ("trending", "大家都在看"),
        ("tv_domestic", "国产新剧"),
        ("tv_korean", "韩剧在追"),
        ("tv_japanese", "日剧上新"),
        ("tv_american", "美剧续看"),
        ("movie_high_score", "高分电影"),
        ("movie_hot", "电影热播"),
        ("movie_nowplaying", "院线热映")
    ]
    SORT_VALUES = ["latest", "trending"]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "搜剧AI"
        self.siteUrl = "https://ai.baipiaozhe.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.70
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        self.options = {}
        self.anonId = ""
        self.authed = False
        self._session = requests.Session()

    def getName(self):
        return self.siteName

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _qs_encode(self, v):
        return quote(str(v), safe="").replace("%20", "+")

    def _build_query(self, pairs):
        parts = []
        for k, v in pairs:
            parts.append(self._qs_encode(k) + "=" + self._qs_encode(v))
        return "&".join(parts)

    def _sign_headers(self, method, full_path):
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        msg = method + "\n" + full_path + "\n" + ts + "\n" + nonce
        sig = hmac.new(self.SECRET.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
        return {
            "x-ai-movie-timestamp": ts,
            "x-ai-movie-nonce": nonce,
            "x-ai-movie-signature": sig
        }

    def _headers(self, method, full_path):
        h = {
            "User-Agent": self.ua,
            "Referer": self.siteUrl + "/",
            "Accept": "application/json",
            "x-ai-movie-client-name": "web",
            "x-ai-movie-client-version": "1",
            "x-ai-movie-protocol-version": "1"
        }
        h.update(self._sign_headers(method, full_path))
        return h

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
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
        return raw.decode("utf-8", errors="ignore")

    def _req_once(self, url, method, h, body=None, timeout_ms=TIMEOUT_MS):
        timeout_sec = max(1, int(timeout_ms / 1000)) if timeout_ms else 8
        if hasattr(self, "net") and hasattr(self.net, "req"):
            options = {
                "method": method,
                "headers": dict(h),
                "timeout": timeout_ms,
                "buffer": 3,
                "cookie": True
            }
            if body is not None:
                options["postType"] = "json"
                options["data"] = body
            resp = self.net.req(url, options)
            if isinstance(resp, dict):
                return resp
        if method.upper() == "POST":
            r = self._session.post(url, headers=h, json=body, timeout=timeout_sec)
        else:
            r = self._session.get(url, headers=h, timeout=timeout_sec)
        return {"code": r.status_code, "content": r.content, "headers": r.headers, "error": ""}

    def _request(self, method, full_path, body=None):
        h = self._headers(method, full_path)
        try:
            resp = self._req_once(self.siteUrl + full_path, method, h, body=body, timeout_ms=TIMEOUT_MS)
        except Exception:
            return 0, ""
        if resp.get("error"):
            return 0, ""
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return code, ""
        return code, self._decode_body(resp)

    def _ensure_auth(self):
        if self.authed:
            return
        if not self.anonId:
            self.anonId = os.urandom(16).hex()
        code, _ = self._request("POST", "/v1/users/anonymous", {"anonymous_id": self.anonId})
        if code in (200, 201):
            self.authed = True

    def _api_get(self, full_path):
        self._ensure_auth()
        code, text = self._request("GET", full_path)
        if code == 401:
            self.authed = False
            self._ensure_auth()
            code, text = self._request("GET", full_path)
        if code < 200 or code >= 300 or not text:
            return None
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return None

    def _clean(self, value):
        if value is None:
            return ""
        text = re.sub(r"<[^>]+>", "", str(value))
        text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&amp;", "&")
        text = text.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _card(self, card):
        if not isinstance(card, dict):
            return None
        cid = str(card.get("id") or card.get("export_id") or "")
        title = str(card.get("title") or card.get("normalized_title") or "").strip()
        if not cid or not title:
            return None
        remark = str(card.get("remarks") or "")
        if not remark and card.get("year"):
            remark = str(card.get("year"))
        return {
            "vod_id": cid,
            "vod_name": title,
            "vod_pic": str(card.get("poster_url") or card.get("backdrop_url") or ""),
            "vod_remarks": format_remarks(self.brandName, remark),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }

    def _cards(self, data):
        out = []
        if isinstance(data, dict) and isinstance(data.get("cards"), list):
            for card in data["cards"]:
                item = self._card(card)
                if item:
                    out.append(item)
        return out

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _page_result(self, data, page):
        cards = self._cards(data)
        if not cards:
            return self._empty(page)
        total = 0
        has_more = False
        if isinstance(data, dict) and isinstance(data.get("pagination"), dict):
            pag = data["pagination"]
            try:
                total = int(pag.get("total") or 0)
            except Exception:
                total = 0
            has_more = bool(pag.get("has_more"))
        if total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < page:
                pagecount = page
        elif has_more:
            pagecount = page + 1
        else:
            pagecount = page
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _catalog(self, page, extra_pairs):
        pairs = [("page", str(page)), ("limit", str(PAGE_SIZE))]
        pairs.extend(extra_pairs)
        qs = self._build_query(pairs)
        return self._api_get("/v1/browse/catalog?" + qs)

    def homeContent(self, filter):
        classes = []
        for cid, name in self.CLASSES:
            classes.append({"type_id": cid, "type_name": name})
        result = {"class": classes}
        if filter:
            sort_row = {
                "key": "sort",
                "name": "排序",
                "init": "",
                "value": [
                    {"n": "默认", "v": ""},
                    {"n": "最新", "v": "latest"},
                    {"n": "热门", "v": "trending"}
                ]
            }
            filters = {}
            for cid, name in self.CLASSES:
                filters[cid] = [dict(sort_row)]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        data = self._api_get("/v1/feed/home")
        items = []
        if isinstance(data, dict):
            sections = data.get("sections") or []
            if sections and isinstance(sections[0], dict):
                for card in (sections[0].get("cards") or [])[:20]:
                    item = self._card(card)
                    if item:
                        items.append(item)
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "")
        known = False
        for cid, name in self.CLASSES:
            if cid == tid:
                known = True
                break
        if not known:
            return self._empty(page)
        sort = ""
        if isinstance(extend, dict):
            sort = str(extend.get("sort") or "")
        if sort not in self.SORT_VALUES:
            sort = ""
        extra = []
        if sort:
            extra.append(("sort", sort))
        elif tid == "latest":
            extra.append(("sort", "latest"))
        elif tid == "trending":
            extra.append(("sort", "trending"))
        else:
            extra.append(("hot_list_key", tid))
        data = self._catalog(page, extra)
        return self._page_result(data, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        qs = self._build_query([("q", keyword), ("page", str(page)), ("limit", str(PAGE_SIZE))])
        data = self._api_get("/v1/browse/catalog?" + qs)
        return self._page_result(data, page)

    def _fetch_episodes(self, av_id, first_batch):
        episodes = []
        total = 0
        has_more = False
        if isinstance(first_batch, dict) and isinstance(first_batch.get("episodes"), list):
            episodes = list(first_batch["episodes"])
            pag = first_batch.get("episode_pagination") or {}
            total = pag.get("total_count") or len(episodes)
            has_more = bool(pag.get("has_more"))
        else:
            first = self._api_get("/v1/catalog/" + av_id + "/episodes?offset=0&limit=" + str(EPISODE_LIMIT))
            if not isinstance(first, dict):
                return episodes
            episodes = list(first.get("episodes") or [])
            pag = first.get("episode_pagination") or {}
            total = pag.get("total_count") or len(episodes)
            has_more = bool(pag.get("has_more"))
        offset = len(episodes)
        while has_more and offset < total and offset < 2000:
            page_data = self._api_get("/v1/catalog/" + av_id + "/episodes?offset=" + str(offset) + "&limit=" + str(EPISODE_LIMIT))
            if not isinstance(page_data, dict):
                break
            eps = page_data.get("episodes") or []
            if not eps:
                break
            episodes.extend(eps)
            pag = page_data.get("episode_pagination") or {}
            has_more = bool(pag.get("has_more"))
            total = pag.get("total_count") or total
            offset = len(episodes)
        return episodes

    def _discover_lines(self, token):
        data = self._api_get("/v1/playback/resolve/" + token)
        lines = []
        if isinstance(data, dict):
            for lo in data.get("line_options") or []:
                if not isinstance(lo, dict):
                    continue
                url = str(lo.get("url") or "")
                if lo.get("resolve_mode") == "direct" and lo.get("url_kind") == "m3u8" and url.startswith("http"):
                    lines.append({
                        "providerId": str(lo.get("provider_id") or ""),
                        "name": str(lo.get("provider_name") or lo.get("display_label") or lo.get("label") or "")
                    })
        lines.sort(key=lambda x: x["name"])
        return lines

    def _episode_name(self, ep, index):
        name = ""
        if ep.get("title"):
            name = str(ep["title"])
        elif ep.get("key"):
            name = str(ep["key"])
        elif ep.get("number"):
            name = "第%s集" % ep["number"]
        else:
            name = "第%s集" % (index + 1)
        name = re.sub(r"\s+", " ", name).replace("$", "").replace("#", "").strip()
        if not name:
            name = "第%s集" % (index + 1)
        return name

    def _brand_block(self):
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            "━" * 28
        ]

    def _is_banned(self, text):
        if "导演" in text:
            return True
        return COUNT_RE.search(text) is not None

    def _clean_intro(self, raw):
        kept = []
        for line in str(raw or "").splitlines():
            text = self._clean(line)
            if not text:
                continue
            if self._is_banned(text):
                continue
            kept.append(text)
        joined = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if not joined:
            return ""
        if self._is_banned(joined):
            return ""
        return joined

    def _structured_body(self, title, cat_name, line_name, av_id):
        fields = [
            ("标题", title),
            ("分类", cat_name),
            ("片源", line_name),
            ("编号", av_id)
        ]
        parts = []
        for label, value in fields:
            clean_value = re.sub(r"\s+", " ", str(value or "")).strip()
            clean_value = clean_value.replace("导演", "导·演")
            if clean_value:
                parts.append("%s：%s" % (label, clean_value))
        body = " · ".join(parts)
        while body and self._is_banned(body):
            parts = parts[:-1]
            body = " · ".join(parts)
        return body

    def _detail(self, video_id):
        av_id = str(video_id or "")
        if not av_id:
            raise ValueError("empty video id")
        data = self._api_get("/v1/catalog/" + av_id)
        title = ""
        summary = ""
        poster = ""
        year = ""
        cat_name = ""
        remarks = ""
        area = ""
        actors = []
        episodes = []
        if isinstance(data, dict):
            title = str(data.get("title") or "")
            summary = str(data.get("description") or "")
            poster = str(data.get("poster_url") or "")
            year = str(data.get("year") or "")
            remarks = str(data.get("remarks") or data.get("episode_progress_text") or "")
            area = self._clean(data.get("area") or "")
            genres = data.get("genres") or []
            if isinstance(genres, list) and genres:
                cat_name = self._clean(genres[0])
            raw_actors = data.get("actors") or []
            if isinstance(raw_actors, list):
                for actor in raw_actors:
                    clean_actor = self._clean(actor)
                    if clean_actor and clean_actor not in actors:
                        actors.append(clean_actor)
            episodes = self._fetch_episodes(av_id, data)
        else:
            ep_data = self._api_get("/v1/catalog/" + av_id + "/episodes?offset=0&limit=" + str(EPISODE_LIMIT))
            if isinstance(ep_data, dict):
                title = str(ep_data.get("title") or "")
                episodes = self._fetch_episodes(av_id, ep_data)
        if not episodes:
            raise ValueError("未找到该视频或暂无播放线路")
        if not title:
            title = av_id
        lines = []
        first_token = str(episodes[0].get("token") or "")
        if first_token:
            lines = self._discover_lines(first_token)
        if not lines:
            lines = [{"providerId": "", "name": ""}]
        play_from = []
        play_url = []
        for line in lines:
            parts = []
            for ei, ep in enumerate(episodes):
                token = str(ep.get("token") or "")
                if not token:
                    continue
                value = json.dumps({"t": token, "p": line["providerId"]}, separators=(",", ":"))
                parts.append("%s$%s" % (self._episode_name(ep, ei), value))
            if parts:
                provider_name = self._clean(line["name"])
                if provider_name:
                    play_from.append("%s·%s" % (self.lineName, provider_name))
                else:
                    play_from.append(self.lineName)
                play_url.append("#".join(parts))
        if not play_from:
            raise ValueError("未找到该视频或暂无播放线路")
        content_lines = self._brand_block()
        body = self._clean_intro(summary)
        if not body:
            body = self._structured_body(title, cat_name if cat_name else "影视", play_from[0], av_id)
        if body:
            content_lines.append(body)
        actor_parts = [self.brandActor]
        vod = {
            "vod_id": av_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_year": year,
            "vod_actor": "、".join(actor_parts),
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, remarks),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
            "type_name": cat_name if cat_name else "影视"
        }
        if area:
            vod["vod_area"] = area
        if cat_name:
            vod["vod_tag"] = cat_name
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

    def _direct_result(self, url, url_kind):
        result = {
            "parse": 0,
            "url": url,
            "header": {"User-Agent": self.ua}
        }
        path = urlsplit(url).path.lower()
        if not path.endswith(MEDIA_SUFFIXES) and url_kind == "m3u8":
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        token = ""
        provider_id = ""
        text = str(id or "")
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                token = str(parsed.get("t") or "")
                provider_id = str(parsed.get("p") or "")
        except Exception:
            token = ""
        if not token:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        data = self._api_get("/v1/playback/resolve/" + token)
        options = []
        if isinstance(data, dict):
            options = data.get("line_options") or []
        picked_url = ""
        picked_kind = ""
        if provider_id:
            for lo in options:
                if not isinstance(lo, dict):
                    continue
                url = str(lo.get("url") or "")
                same_provider = str(lo.get("provider_id") or "") == provider_id
                if lo.get("resolve_mode") == "direct" and lo.get("url_kind") == "m3u8" and same_provider and url.startswith("http"):
                    picked_url = url
                    picked_kind = "m3u8"
                    break
        if not picked_url:
            for lo in options:
                if not isinstance(lo, dict):
                    continue
                url = str(lo.get("url") or "")
                if lo.get("resolve_mode") == "direct" and lo.get("url_kind") == "m3u8" and url.startswith("http"):
                    picked_url = url
                    picked_kind = "m3u8"
                    break
        if not picked_url:
            for lo in options:
                if not isinstance(lo, dict):
                    continue
                url = str(lo.get("url") or "")
                if lo.get("resolve_mode") == "direct" and url.startswith("http"):
                    picked_url = url
                    picked_kind = str(lo.get("url_kind") or "")
                    break
        if picked_url:
            return self._direct_result(picked_url, picked_kind)
        return {
            "parse": 1,
            "playUrl": "",
            "url": self.siteUrl + "/player/" + token,
            "header": {"User-Agent": self.ua, "Referer": self.siteUrl + "/"}
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
