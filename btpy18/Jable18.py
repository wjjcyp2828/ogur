# -*- coding: utf-8 -*-
# Jable 标准版爬虫 (适配 FongMi / OK影视 标准版)
import sys
import html as html_lib
import json
import re
import time
import urllib.parse
from urllib.parse import quote, unquote, urljoin, urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
PLAY_FROM = "蝴蝶专线"


def _sanitize_synopsis(text):
    lines = []
    for line in str(text or "").splitlines():
        value = line.strip()
        if not value or "导演" in value or "已为您解析汇聚" in value:
            continue
        if re.fullmatch(r"(?:共\s*)?\d+\s*(?:集|P|张图片|话)", value):
            continue
        lines.append(value)
    return "\n".join(lines)


class Spider(BaseSpider):
    DEFAULT_HOSTS = (
        "https://jable01.net",
        "https://jable666.net",
        "https://jable.sbs",
        "https://91jable.sbs",
        "https://jable.tv",
    )

    PLAY_PREFIX = "jable-play:"
    DEFAULT_PIC = "https://jable.sbs/favicon.ico"
    COOKIE_GATE = "x-index-auth=authed"

    CATEGORY_SPECS = (
        ("latest-updates", "最近更新", "/latest-updates/"),
        ("hot", "热门影片", "/hot/"),
        ("new-release", "最新上市", "/new-release/"),
        ("chinese-subtitle", "中文字幕", "/categories/chinese-subtitle/"),
        ("roleplay", "角色剧情", "/categories/roleplay/"),
        ("uniform", "制服诱惑", "/categories/uniform/"),
        ("pantyhose", "丝袜美腿", "/categories/pantyhose/"),
        ("sex-only", "直接开啪", "/categories/sex-only/"),
        ("bdsm", "主奴调教", "/categories/bdsm/"),
        ("groupsex", "多P群交", "/categories/groupsex/"),
        ("pov", "男友视角", "/categories/pov/"),
        ("insult", "凌辱快感", "/categories/insult/"),
        ("private-cam", "盗摄偷拍", "/categories/private-cam/"),
        ("uncensored", "无码解放", "/categories/uncensored/"),
        ("lesbian", "女同欢愉", "/categories/lesbian/"),
    )
    GLOBAL_CATEGORY_IDS = frozenset({"latest-updates", "hot", "new-release"})
    SORTS = (
        ("近期最佳", "post_date_and_popularity"),
        ("最近更新", "post_date"),
        ("最多观看", "video_viewed"),
        ("最高收藏", "most_favourited"),
    )
    SORT_VALUES = frozenset(v for _, v in SORTS)

    CHALLENGE_MARKERS = (
        "just a moment",
        "/cdn-cgi/challenge-platform",
        "_cf_chl_opt",
        "cf-turnstile",
        "attention required",
    )
    CONTENT_MARKERS = (
        'class="video-img-box',
        "class='video-img-box",
        "var hlsurl",
        'id="player"',
        "list_videos_common_videos_list",
    )

    VIDEO_LINK_RE = re.compile(r"/(?:s0/)?videos/([^/?#]+)/?", re.I)
    HLS_RE = re.compile(r"\b(?:var|let|const)\s+hlsUrl\s*=\s*(['\"])(https?://.+?)\1", re.I | re.S)
    HLS_FALLBACK_RE = re.compile(r"(['\"])(https?://[^'\"]+?\.m3u8(?:\?[^'\"]*)?)\1", re.I)
    PAGE_RE = re.compile(r"/(\d+)/?(?:[?#]|$)")
    DATE_RE = re.compile(r"上市於\s*(\d{4}-\d{2}-\d{2})")
    CODE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,79}$", re.I)
    VIDEO_URL_RE = re.compile(r"\.m3u8(?:$|[?#])", re.I)

    def getName(self):
        return "Jable"

    def init(self, extend=""):
        self.host = "https://jable01.net"
        self.token = ""
        self.timeout = 8
        self.fallback_hosts = list(self.DEFAULT_HOSTS)
        self._active_host = self.host
        self.user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        self.session = requests.Session()

        config = self._parse_config(extend)
        configured_host = str(config.get("host") or config.get("url") or "").strip().rstrip("/")
        if configured_host.startswith(("http://", "https://")):
            self.host = configured_host
        self.token = str(config.get("token") or "").strip()
        self._active_host = self.host

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    def isVideoFormat(self, url):
        return bool(self.VIDEO_URL_RE.search(str(url or "")))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [404, "text/plain", b""]

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": tname} for tid, tname, _ in self.CATEGORY_SPECS]
        result = {"class": classes}
        if filter:
            filters = {}
            sort_values = [{"n": label, "v": value} for label, value in self.SORTS]
            for tid, _, _ in self.CATEGORY_SPECS:
                if tid not in self.GLOBAL_CATEGORY_IDS:
                    filters[tid] = [{"key": "sort", "name": "排序", "init": "", "value": sort_values}]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        res = self.categoryContent("latest-updates", "1", False, {})
        return {"list": res.get("list", [])}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        spec = next((s for s in self.CATEGORY_SPECS if s[0] == str(tid or "").strip()), None)
        if spec is None:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        type_id, _, base_path = spec
        path = base_path if page <= 1 else (base_path.rstrip("/") + "/%d/" % page)
        if type_id not in self.GLOBAL_CATEGORY_IDS:
            data = self._parse_config(extend)
            sort_val = str(data.get("sort") or data.get("sort_by") or "").strip()
            if sort_val in self.SORT_VALUES:
                path += "?sort_by=" + quote(sort_val, safe="")
        try:
            source, page_url = self._request_text(path)
            return self._parse_list_page(source, page, page_url)
        except Exception:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        keyword = self._clean_text(key)
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        segment = quote(re.sub(r"[\\/\s]+", "-", keyword).strip("-").lower(), safe="-._~")
        path = "/search/%s/" % segment
        if page > 1:
            path += "%d/" % page
        try:
            source, page_url = self._request_text(path)
            return self._parse_list_page(source, page, page_url)
        except Exception:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

    def _detail(self, raw_id):
        code = self._normalize_code(raw_id)
        if not code:
            return {"list": []}
        try:
            source, page_url = self._request_text("/videos/%s/" % code)
            vod, _ = self._parse_detail_page(source, code, page_url)
            return {"list": [vod]}
        except Exception:
            return {"list": []}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        id_list = list(ids) if isinstance(ids, (list, tuple)) else [str(ids)]
        merged = []
        for vid in id_list:
            res = self._detail(vid)
            if res.get("list"):
                merged.extend(res["list"])
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        if "@@@" in value:
            detail_url = value.split("@@@", 1)[0].strip()
            try:
                source, page_url = self._request_text(detail_url)
                code = self._code_from_url(detail_url)
                _, media = self._parse_detail_page(source, code, page_url)
                return self._player_result(media["url"], media["referer"])
            except Exception:
                return {"parse": 0, "url": ""}

        if value.startswith(self.PLAY_PREFIX):
            payload = value[len(self.PLAY_PREFIX):]
            if ":" in payload:
                _, raw_code = payload.split(":", 1)
                code = self._normalize_code(raw_code)
                if code:
                    try:
                        source, page_url = self._request_text("/videos/%s/" % code)
                        _, media = self._parse_detail_page(source, code, page_url)
                        return self._player_result(media["url"], media["referer"])
                    except Exception:
                        return {"parse": 0, "url": ""}

        if value.startswith(("http://", "https://")):
            return self._player_result(value, "")
        return {"parse": 0, "url": ""}

    def _headers(self):
        h = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,zh-TW;q=0.8,en;q=0.5",
            "Cookie": self.COOKIE_GATE,
        }
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        return h

    def _request_text(self, path):
        text = str(path or "").strip()
        parsed = urlsplit(text)
        if parsed.scheme and parsed.netloc:
            relative = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
            origins = ["%s://%s" % (parsed.scheme, parsed.netloc)] + self._host_candidates()
        else:
            relative = "/" + text.lstrip("/")
            origins = self._host_candidates()

        seen = set()
        last_err = None
        for origin in origins:
            if origin in seen:
                continue
            seen.add(origin)
            url = urljoin(origin.rstrip("/") + "/", relative.lstrip("/"))
            try:
                resp = self.session.get(url, headers=self._headers(), timeout=self.timeout, verify=False)
                resp.encoding = "utf-8"
                body = resp.text or ""
                if self._looks_like_challenge(resp.status_code, body, resp.headers):
                    continue
                if 200 <= resp.status_code < 300:
                    final_parsed = urlsplit(resp.url)
                    self._active_host = "%s://%s" % (final_parsed.scheme, final_parsed.netloc)
                    return body, resp.url
            except Exception as e:
                last_err = e
                continue
        raise RuntimeError(str(last_err or "all hosts failed"))

    def _host_candidates(self):
        out = []
        for h in [self._active_host] + list(self.fallback_hosts) + [self.host]:
            clean = str(h or "").strip().rstrip("/")
            if clean.startswith(("http://", "https://")) and clean not in out:
                out.append(clean)
        return out

    def _looks_like_challenge(self, status_code, source, headers):
        sample = str(source or "")[:150000].lower()
        if 200 <= int(status_code or 0) < 300 and any(m in sample for m in self.CONTENT_MARKERS):
            return False
        if any(m in sample for m in self.CHALLENGE_MARKERS):
            return True
        server = str(headers.get("Server") or "").lower()
        return int(status_code or 0) in (403, 503) and "cloudflare" in server

    def _parse_list_page(self, source, page, page_url):
        items = []
        seen = set()
        for part in str(source or "").split("video-img-box")[1:]:
            link = re.search(r'<a[^>]+href="([^"]*?/videos/([^/?#" ]+)/?)"', part)
            if not link:
                continue
            code = self._normalize_code(link.group(2))
            if not code or code in seen:
                continue
            seen.add(code)

            title = ""
            tm = re.search(r'<h6[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*>([\s\S]*?)</a>', part)
            if tm:
                title = self._clean_text(re.sub(r"<[^>]+>", "", tm.group(1)))
            if not title:
                am = re.search(r'<img[^>]+alt="([^"]*)"', part)
                if am:
                    title = self._clean_text(am.group(1))
            title = title or code.upper()

            pic = ""
            img_tag = re.search(r"<img[^>]+>", part)
            if img_tag:
                tag = img_tag.group(0)
                for attr in ("data-src", "data-original", "data-lazy-src", "src"):
                    am = re.search(attr + r'="([^"]+)"', tag)
                    if am:
                        pic = urljoin(page_url, html_lib.unescape(am.group(1)))
                        break

            duration = ""
            dm = re.search(r'<span[^>]+class="[^"]*label[^"]*"[^>]*>([^<]+)</span>', part)
            if dm:
                duration = self._clean_text(dm.group(1))

            items.append({
                "vod_id": code,
                "vod_name": title,
                "vod_pic": pic or self.DEFAULT_PIC,
                "vod_remarks": "蝴蝶影视 | " + (duration or "HLS"),
                "style": {"type": "rect", "ratio": 1.78},
            })

        pagecount = page
        for tm in re.finditer(r"<a\b[^>]*>", str(source or "")):
            tag = tm.group(0)
            if "pagination" in tag:
                hm = re.search(r'href="([^"]+)"', tag)
                if hm:
                    nm = self.PAGE_RE.search(hm.group(1))
                    if nm and nm.group(1).isdigit():
                        pagecount = max(pagecount, int(nm.group(1)))

        return {"list": items, "page": page, "pagecount": pagecount, "limit": len(items) or 24, "total": 0}

    def _parse_detail_page(self, source, code, page_url):
        text = str(source or "")
        title = self._meta_content(text, "og:title")
        if not title:
            h4 = re.search(r"<section[^>]*video-info[^>]*>[\s\S]*?<h4[^>]*>([\s\S]*?)</h4>", text)
            if h4:
                title = self._clean_text(re.sub(r"<[^>]+>", "", h4.group(1)))
        title = title or code.upper()

        pic = self._meta_content(text, "og:image")
        if not pic:
            poster = re.search(r'<video[^>]+poster="([^"]+)"', text)
            if poster:
                pic = poster.group(1)
        pic = urljoin(page_url, html_lib.unescape(pic)) if pic else self.DEFAULT_PIC

        description = self._meta_content(text, "description") or self._meta_content(text, "og:description")
        keywords = self._meta_content(text, "keywords")
        keyword_list = [self._clean_text(p) for p in re.split(r"[,，、]", keywords) if self._clean_text(p)]

        actors = []
        for block in re.finditer(r'<a\b[^>]*class="model"[^>]*>[\s\S]*?</a>', text):
            tm = re.search(r'title="([^"]+)"', block.group(0))
            if tm:
                name = self._clean_text(tm.group(1))
                if name and name not in actors:
                    actors.append(name)

        body_text = self._clean_text(re.sub(r"<[^>]+>", " ", self._section_text(text, "video-info")))
        rm = self.DATE_RE.search(body_text)
        release_date = rm.group(1) if rm else ""

        hls_url = self._extract_hls_url(text)
        referer = str(page_url or (self._active_host + "/videos/" + code + "/"))
        related = self._related_cards(text, code)

        synopsis = _sanitize_synopsis(description)
        brand_header = "🦋 蝴蝶影视官方交流群：@tvshare23\n当前主站：" + self._active_host + "\n" + ("━" * 28)
        content = brand_header + "\n" + (synopsis if synopsis else ("标题：" + title + "\n编号：" + code))

        line1_parts = ["快速播放$%sfast:%s" % (self.PLAY_PREFIX, code)]
        for rel_code, rel_title in related:
            clean_t = rel_title.replace("$", "＄").replace("#", "＃")
            rel_url = urljoin(self._active_host + "/", "videos/%s/" % rel_code)
            line1_parts.append("%s$%s@@@%s" % (clean_t, rel_url, clean_t))

        vod = {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": "蝴蝶影视 | 签名HLS",
            "vod_content": content,
            "vod_actor": ", ".join(actors + [BRAND_ACTOR]) if actors else BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_class": ", ".join(keyword_list),
            "vod_year": release_date[:4] if release_date else "",
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(line1_parts),
        }
        return vod, {"url": hls_url, "referer": referer}

    def _extract_hls_url(self, source):
        match = self.HLS_RE.search(str(source or ""))
        candidates = [match.group(2)] if match else []
        candidates.extend(m.group(2) for m in self.HLS_FALLBACK_RE.finditer(str(source or "")))
        for val in candidates:
            u = html_lib.unescape(val.strip())
            if ".m3u8" in u.lower():
                return u
        raise RuntimeError("missing_hls_url")

    def _player_result(self, media_url, referer):
        ref = referer or (self._active_host.rstrip("/") + "/")
        parsed = urlsplit(ref)
        res = {
            "parse": 0,
            "url": media_url,
            "header": {
                "User-Agent": self.user_agent,
                "Referer": ref,
                "Origin": "%s://%s" % (parsed.scheme, parsed.netloc),
            },
        }
        if ".m3u8" in str(media_url or "").lower():
            res["format"] = "hls"
        return res

    def _normalize_code(self, value):
        text = str(value or "").strip()
        if text.startswith(("http://", "https://", "/")):
            return self._code_from_url(text)
        text = unquote(text).strip().lower()
        return text if self.CODE_RE.fullmatch(text) else ""

    def _code_from_url(self, value):
        m = self.VIDEO_LINK_RE.search(str(value or ""))
        if not m:
            return ""
        code = unquote(m.group(1)).strip().lower()
        return code if self.CODE_RE.fullmatch(code) else ""

    @staticmethod
    def _meta_content(source, name):
        text = str(source or "")
        for pat in (
            r"<meta\b[^>]*(?:property|name)=[\"']" + re.escape(name) + r"[\"'][^>]*content=[\"']([^\"']*)[\"']",
            r"<meta\b[^>]*content=[\"']([^\"']*)[\"'][^>]*(?:property|name)=[\"']" + re.escape(name) + r"[\"']",
        ):
            m = re.search(pat, text, re.I)
            if m:
                return html_lib.unescape(m.group(1)).strip()
        return ""

    @staticmethod
    def _section_text(source, marker):
        m = re.search(r"<section[^>]*" + re.escape(marker) + r"[^>]*>([\s\S]*?)</section>", str(source or ""), re.I)
        return m.group(1) if m else ""

    def _related_cards(self, source, code):
        text = str(source or "")
        idx = text.find("猜你喜欢")
        if idx < 0:
            return []
        items = []
        seen = {code}
        for part in text[idx:].split("video-img-box")[1:]:
            link = re.search(r'<a[^>]+href="([^"]*?/videos/([^/?#" ]+)/?)"', part)
            if not link:
                continue
            rc = self._normalize_code(link.group(2))
            if not rc or rc in seen:
                continue
            seen.add(rc)
            tm = re.search(r'<h6[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*>([\s\S]*?)</a>', part)
            title = self._clean_text(re.sub(r"<[^>]+>", "", tm.group(1))) if tm else rc.upper()
            items.append((rc, title or rc.upper()))
        return items

    @staticmethod
    def _parse_config(extend):
        if isinstance(extend, dict):
            return dict(extend)
        text = str(extend or "").strip()
        if not text:
            return {}
        if text.startswith(("http://", "https://")):
            return {"host": text}
        try:
            val = json.loads(text)
            return val if isinstance(val, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _clean_text(value):
        return re.sub(r"\s+", " ", html_lib.unescape(str(value or ""))).strip()
