# iKanPP FongMi 爬虫 v1.0.0（Pax，2026-12-07） - requests.Session 原生改写版
import gzip
import json
import re
import urllib.parse
import zlib
import requests
import urllib3
from lxml import etree

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://www.ikanpp.com"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
TIMEOUT_MS = 0x1f40
RETRY_CODES = (429, 500, 502, 503, 504)
ASPECT = 0.67
PAGE_SIZE = 20
BAR28 = chr(9_473) * 28
BRAND_DIRECTOR = "🦋 蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"

CLASSES = [
    {"type_id": "movie", "type_name": "电影"},
    {"type_id": "tv", "type_name": "电视剧"},
    {"type_id": "anime", "type_name": "动漫"},
    {"type_id": "variety", "type_name": "综艺"},
    {"type_id": "documentary", "type_name": "纪录片"},
    {"type_id": "short", "type_name": "短剧"},
    {"type_id": "ranking", "type_name": "风云榜"},
]

GENRES = [
    ("全部", ""),
    ("动作", "action"),
    ("冒险", "adventure"),
    ("动画", "animation"),
    ("喜剧", "comedy"),
    ("古装", "costume"),
    ("犯罪", "crime"),
    ("纪录片", "documentary"),
    ("剧情", "drama"),
    ("奇幻", "fantasy"),
    ("爱情", "romance"),
    ("科幻", "scifi"),
    ("短剧", "short"),
    ("悬疑", "thriller"),
    ("综艺", "variety"),
    ("战争", "war"),
    ("武侠", "wuxia"),
]

GENRE_NAMES = {}
for _n, _v in GENRES:
    if _v:
        GENRE_NAMES[_n] = _v
        GENRE_NAMES[_v] = _v

FILTERABLE = ("movie", "tv", "anime", "variety", "documentary", "short")
TYPE_NAMES = {
    "movie": "电影",
    "tv": "电视剧",
    "anime": "动漫",
    "variety": "综艺",
    "documentary": "纪录片",
    "short": "短剧",
    "ranking": "风云榜",
}
CLEAN_TYPES = ("电影", "电视剧", "动漫", "综艺", "纪录片", "短剧", "风云榜")


def _text(value):
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<[^>]*>", " ", text)
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&nbsp;", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _clean_ep_name(name):
    cleaned = _text(name)
    cleaned = cleaned.replace("$", "").replace("#", "")
    return cleaned.strip()


def _img_mime(head):
    if not head:
        return ""
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if head[:4] == b"GIF8":
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:4] == b"RIFF" and head[8:12] == b"AVIF":
        return "image/avif"
    return ""


def _opt_list(pairs):
    return [{"n": name, "v": val} for name, val in pairs]


def _dedup_names(names):
    seen = set()
    out = []
    for name in names or []:
        name = _text(name)
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def _year4(value):
    m = re.search(r"((?:19|20)\d{2})", str(value or ""))
    return m.group(1) if m else ""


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

    def isVideoFormat(self, url):
        url = (url or "").lower()
        return any(
            suffix in url
            for suffix in (".m3u8", ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".flv", ".ts", ".webm")
        )

    def _pic(self, url, referer=""):
        full = self._abs(url)
        if not full or not full.startswith("http"):
            return ""
        ref = referer or (self.host + "/")
        return "%s@Referer=%s@User-Agent=%s" % (
            full,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(USER_AGENT, safe=""),
        )

    def _abs(self, url):
        if not url:
            return ""
        url = str(url).strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        return url

    def _html_headers(self, referer=""):
        ref = referer or (self.host + "/")
        return {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    def _api_headers(self, referer=""):
        ref = referer or (self.host + "/")
        return {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "*/*",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
        }

    def _request(self, url, headers, timeout=TIMEOUT_MS, retries=2):
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self._session.get(
                    url,
                    headers=headers,
                    timeout=timeout / 1000.0,
                    verify=False,
                )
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
                return raw
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _fetch_html(self, url, referer="", timeout=TIMEOUT_MS):
        raw = self._request(url, self._html_headers(referer), timeout=timeout)
        return raw.decode("utf-8", "ignore")

    def _fetch_json(self, url, referer="", timeout=TIMEOUT_MS):
        raw = self._request(url, self._api_headers(referer), timeout=timeout)
        try:
            data = json.loads(raw.decode("utf-8", "ignore"))
        except Exception:
            raise ValueError("bad json")
        if not isinstance(data, dict):
            raise ValueError("bad json")
        return data

    def _fetch_bytes(self, url, referer="", timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        return self._request(url, headers, timeout=timeout)

    def _to_page(self, pg):
        try:
            value = int(pg)
        except Exception:
            return 1
        return 1 if value < 1 else value

    def _ext(self, value):
        if not value:
            return {}
        if isinstance(value, dict):
            return value
        try:
            data = json.loads(value)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return {}

    def _genre_slug(self, ext):
        g = ext.get("genre") or ext.get("type") or ext.get("类型") or ""
        g = str(g).strip()
        if not g:
            return ""
        return GENRE_NAMES.get(g, g)

    def _parse_cards(self, html):
        if not html:
            return []
        try:
            tree = etree.HTML(html)
        except Exception:
            return []
        if tree is None:
            return []
        merged = {}
        order = []
        links = tree.xpath('//a[starts-with(@href, "/title/ik") or starts-with(@href, "/short/kp")]')
        for a in links:
            href = a.get("href") or ""
            if not href:
                continue
            path = href.split("#", 1)[0].split("?", 1)[0]
            parts = path.lstrip("/").split("/", 1)
            if len(parts) < 2:
                continue
            vid = parts[1]
            if not vid:
                continue
            key = vid.split("-")[0]
            if not key or not re.match(r"^(ik|kp)\d+$", key):
                continue
            name = ""
            pic = ""
            year = ""
            remarks = ""
            imgs = a.xpath(".//img")
            if imgs:
                pic = imgs[0].get("src") or ""
            h3s = a.xpath(".//h3")
            if h3s:
                name = _text("".join(h3s[0].itertext()))
            if not name and imgs:
                name = _text(imgs[0].get("alt") or "")
            if not name:
                slug = urllib.parse.unquote(vid[len(key) + 1:])
                slug = re.sub(r"-\d{4}$", "", slug)
                name = _text(slug)
            card_text = _text("".join(a.itertext()))
            ym = re.search(r"((?:19|20)\d{2})", card_text)
            if ym:
                year = ym.group(1)
            rm = re.search(r"★\s*([\d.]+)", card_text)
            if rm:
                remarks = "★" + rm.group(1)
            if year:
                remarks = (year + " " + remarks).strip()
            if key not in merged:
                merged[key] = {
                    "vod_id": vid,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remarks,
                }
                order.append(key)
            else:
                cur = merged[key]
                if pic and not cur["vod_pic"]:
                    cur["vod_pic"] = pic
                if name and (not cur["vod_name"] or len(name) > len(cur["vod_name"])):
                    cur["vod_name"] = name
                if remarks and not cur["vod_remarks"]:
                    cur["vod_remarks"] = remarks
        out = []
        for key in order:
            e = merged[key]
            if not e["vod_name"]:
                continue
            out.append({
                "vod_id": e["vod_id"],
                "vod_name": e["vod_name"],
                "vod_pic": self._pic(e["vod_pic"]),
                "vod_remarks": e["vod_remarks"],
                "style": {
                    "type": "rect",
                    "ratio": ASPECT,
                },
            })
        return out

    def _filters(self):
        row = {"key": "genre", "name": "类型", "init": "", "value": _opt_list(GENRES)}
        return {tid: [row] for tid in FILTERABLE}

    def homeContent(self, filter):
        result = {"class": CLASSES}
        if filter:
            result["filters"] = self._filters()
        return result

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        ext = self._ext(extend) or self._ext(filter)
        genre = self._genre_slug(ext)
        path = ("/genre/" + genre) if genre else ("/" + str(tid or "movie"))
        html = self._fetch_html(self.host + path)
        items = self._parse_cards(html)
        total = len(items)
        if total == 0:
            return {"page": page, "pagecount": 1, "limit": 20, "total": 0, "list": []}
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        start = (page - 1) * PAGE_SIZE
        page_items = items[start:start + PAGE_SIZE]
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": len(page_items) if page_items else 20,
            "total": total,
            "list": page_items,
        }

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        out = []
        if page == 1 and key:
            url = self.host + "/api/suggest?q=" + urllib.parse.quote(str(key)) + "&limit=20"
            data = self._fetch_json(url, referer=self.host + "/")
            items = data.get("items")
            if isinstance(items, list):
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    slug = it.get("canonicalSlug") or it.get("id") or ""
                    title = _text(it.get("title") or "")
                    if not slug or not title:
                        continue
                    rem = str(it.get("year") or "")
                    if it.get("typeLabel"):
                        rem = (rem + " " + str(it.get("typeLabel"))).strip()
                    if it.get("status"):
                        rem = (rem + " " + str(it.get("status"))).strip()
                    out.append({
                        "vod_id": str(slug),
                        "vod_name": title,
                        "vod_pic": self._pic(it.get("poster") or ""),
                        "vod_remarks": rem,
                        "style": {"type": "rect", "ratio": ASPECT},
                    })
        if not out and page == 1 and key:
            html = self._fetch_html(self.host + "/search?q=" + urllib.parse.quote(str(key)))
            out = self._parse_cards(html)
        return {
            "list": out,
            "page": page,
            "pagecount": 1,
            "limit": len(out) if out else 20,
            "total": len(out),
        }

    def _detail_key(self, vid):
        return (vid or "").strip().split("-")[0]

    def _detail_path(self, vid):
        vid = (vid or "").strip()
        return ("/short/" + vid) if vid.startswith("kp") else ("/title/" + vid)

    def _lines_from_preview(self, html):
        lines = []
        if not html:
            return lines
        for m in re.finditer(
            r'\\"sourceId\\":\\"([^"\\]+)\\",\\"sourceName\\":\\"([^"\\]*)\\",\\"adIntro\\":(true|false)(?:,\\"preferred\\":(true|false))?',
            html,
        ):
            sid, sname = m.group(1), m.group(2)
            ad = m.group(3) == "true"
            pref = m.group(4) == "true"
            tail = html[m.end():m.end() + 400]
            cm = re.search(r'\\"count\\":(\d+)', tail)
            fm = re.search(r'\\"first\\":\\"([^"\\]*)\\"', tail)
            count = int(cm.group(1)) if cm else 1
            first = (fm.group(1) if fm else "") or "正片"
            lines.append({
                "sourceId": sid,
                "sourceName": sname,
                "adIntro": ad,
                "preferred": pref,
                "count": count,
                "first": first,
            })
        seen = set()
        uniq = []
        for ln in lines:
            if ln["sourceId"] not in seen:
                seen.add(ln["sourceId"])
                uniq.append(ln)
        return uniq

    def _order_lines(self, lines):
        def rank(ln):
            ad = ln.get("adIntro")
            pref = ln.get("preferred")
            if pref and not ad:
                return 0
            if not ad:
                return 1
            return 2
        return sorted(lines, key=rank)

    def _related(self, tree, is_short):
        related = []
        if tree is None:
            return related
        if is_short:
            links = tree.xpath('//a[starts-with(@href, "/short/kp") and contains(@href, "#play")]')
        else:
            links = tree.xpath('//*[contains(@class, "below-fold-section")]//a[starts-with(@href, "/title/ik")]')
            if not links:
                links = tree.xpath('//a[starts-with(@href, "/title/ik") and .//img]')
        seen = set()
        for a in links:
            href = a.get("href") or ""
            m = re.search(r"/(?:title|short)/((?:ik|kp)\d+)", href)
            if not m:
                continue
            key = m.group(1)
            if key in seen:
                continue
            title = ""
            h3s = a.xpath(".//h3")
            if h3s:
                title = _text("".join(h3s[0].itertext()))
            if not title:
                imgs = a.xpath(".//img")
                if imgs:
                    title = _text(imgs[0].get("alt") or "")
            if not title:
                continue
            seen.add(key)
            related.append({"key": key, "title": title})
        return related

    def _json_ld(self, html):
        if not html:
            return {}
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(1))
        except Exception:
            return {}
        graph = data.get("@graph")
        if not isinstance(graph, list):
            return {}
        for node in graph:
            if isinstance(node, dict) and node.get("@type") in ("TVSeries", "Movie", "VideoObject"):
                return node
        return {}

    def _build_summary(self, title, category, line_name, vid, related, synopsis):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.host,
            BAR28,
        ]
        if synopsis:
            lines.append(synopsis)
        else:
            lines.extend(["标题：" + title, "分类：" + category, "片源：" + line_name, "编号：" + vid])
            names = [r["title"] for r in (related or [])[:6]]
            if names:
                lines.append("相关推荐：" + "、".join(names))
        return "\n".join(lines)

    def _detail_one(self, vid):
        key = self._detail_key(vid)
        if not key:
            raise ValueError("未找到该影片")
        detail_url = self.host + self._detail_path(vid)
        try:
            html = self._fetch_html(detail_url)
        except Exception as e:
            if "404" in str(e):
                raise ValueError("未找到该影片")
            raise
        if not html:
            raise ValueError("未找到该影片")
        try:
            tree = etree.HTML(html)
        except Exception:
            tree = None
        name = ""
        tm = re.search(r'<meta property="og:title" content="([^"]+)"', html)
        if tm:
            name = _text(tm.group(1)).split("|")[0].strip()
            name = re.sub(r"\s*\(?\d{4}\)?\s*在线观看.*$", "", name)
            name = re.sub(r"\s*在线观看.*$", "", name)
            name = re.sub(r"\s*-\s*高清竖屏短剧\s*$", "", name)
            name = re.sub(r"\s*[（(]\d{4}[）)]\s*全\d+集\s*$", "", name).strip()
        if not name:
            tm2 = re.search(r"<title>(.*?)</title>", html, re.S)
            if tm2:
                name = _text(tm2.group(1)).split("|")[0].strip()
                name = re.sub(r"\s*在线观看.*$", "", name)
                name = re.sub(r"\s*-\s*高清竖屏短剧\s*$", "", name).strip()
        ld = self._json_ld(html)
        year = _year4(ld.get("datePublished")) or (_year4(tm.group(1)) if tm else "")
        vtype = ""
        if tm:
            vm = re.search(r"在线观看\s*-\s*([^|]+?)\s*\|", tm.group(1))
            if vm:
                cand = _text(vm.group(1))
                vtype = "短剧" if "短剧" in cand else (cand if cand in CLEAN_TYPES else "")
        if not vtype and key.startswith("kp"):
            vtype = "短剧"
        am = re.search(r'\\"region\\":\\"([^"\\]+)\\"', html)
        area = _text(am.group(1)) if am else ""
        synopsis = ""
        if tree is not None:
            for h2 in tree.xpath('//h2[contains(text(), "剧情梗概")]'):
                ps = h2.xpath("following::p[1]")
                if ps:
                    synopsis = _text("".join(ps[0].itertext()))
                    if synopsis:
                        break
        if not synopsis:
            synopsis = _text(ld.get("description") or "")
        actors = []
        cm = re.search(r'\\"label\\":\\"主演\\",\\"value\\":\\"([^"\\]+)\\"', html)
        if cm:
            actors = _dedup_names(cm.group(1).replace(" / ", ",").split(","))
        if not actors:
            am2 = re.search(r"主演\s*[:：]\s*([^<\n]{2,120})", html)
            if am2:
                actors = _dedup_names(_text(am2.group(1)).replace(" / ", ",").split(","))
        vod_actor = "，".join(list(actors) + [BRAND_ACTOR])
        rm = re.search(r'\\"rating\\":\\"([\d.]+)\\"', html) or re.search(r"★\s*([\d.]+)", html)
        rating = rm.group(1) if rm else ""
        if "完结" in html:
            status = "完结"
        else:
            sm = re.search(r"更新至第?(\d+)集", html) or re.search(r"全(\d+)集", html)
            status = ("更新至" + sm.group(1) + "集" if "更新" in (sm.group(0) if sm else "") else ("全" + sm.group(1) + "集" if sm else ""))
        cover = backdrop = ""
        imgs = ld.get("image")
        if isinstance(imgs, list):
            for u in imgs:
                u = str(u or "")
                if not u:
                    continue
                if "/w1280/" in u:
                    backdrop = u
                elif "/w500/" in u or "/w342/" in u or "/w185/" in u or "/img/src/" in u:
                    cover = u
        elif isinstance(imgs, str) and imgs:
            cover = backdrop = imgs
        if not cover:
            pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            if pm:
                cover = backdrop = pm.group(1)
        if not backdrop:
            backdrop = cover

        lines_url = self.host + "/api/lines?title=" + urllib.parse.quote(key)
        ldata = None
        try:
            ldata = self._fetch_json(lines_url, referer=detail_url)
        except Exception:
            ldata = None
        if ldata and ldata.get("pending"):
            try:
                ldata2 = self._fetch_json(lines_url + "&wait=1", referer=detail_url)
                if ldata2 and isinstance(ldata2.get("lines"), list):
                    ldata = ldata2
            except Exception:
                pass
        lines = []
        episodes_by_line = {}
        if ldata and isinstance(ldata.get("lines"), list):
            for ln in ldata["lines"]:
                if not isinstance(ln, dict):
                    continue
                eps = []
                for ep in ln.get("episodes") or []:
                    if not isinstance(ep, dict):
                        continue
                    em = re.search(r"[?&]ep=(\d+)", ep.get("url") or "")
                    epnum = em.group(1) if em else str(len(eps) + 1)
                    eps.append((ep.get("name") or ("第" + epnum + "集"), epnum))
                episodes_by_line[ln.get("sourceId")] = eps
                lines.append({
                    "sourceId": ln.get("sourceId"),
                    "sourceName": ln.get("sourceName") or ln.get("sourceId"),
                    "adIntro": bool(ln.get("adIntro")),
                    "preferred": bool(ln.get("preferred")),
                    "count": len(eps),
                })
        if not lines:
            lines = self._lines_from_preview(html)
            for ln in lines:
                eps = [(ln["first"], "1")] if ln["count"] <= 1 else [("第%d集" % i, str(i)) for i in range(1, ln["count"] + 1)]
                episodes_by_line[ln["sourceId"]] = eps
        lines = self._order_lines(lines)
        related = self._related(tree, key.startswith("kp"))
        single = max((len(episodes_by_line.get(ln["sourceId"]) or []) for ln in lines), default=0) <= 1
        play_from = []
        play_url = []
        rel_added = False
        for ln in lines:
            sid = ln["sourceId"]
            sname = ln["sourceName"] or sid
            eps = episodes_by_line.get(sid) or []
            if not eps:
                continue
            play_from.append(sname)
            parts = [
                (_clean_ep_name(ename) or ("第" + epnum + "集")) + "$" + key + "|" + sid + "|" + epnum
                for ename, epnum in eps
            ]
            if single and not rel_added and related:
                for r in related:
                    rname = _clean_ep_name(r["title"])
                    if rname:
                        parts.append(rname + "$rel:" + r["key"])
                rel_added = True
            play_url.append("#".join(parts))
        if not single and related:
            rel_parts = [
                _clean_ep_name(r["title"]) + "$rel:" + r["key"]
                for r in related if _clean_ep_name(r["title"])
            ]
            if rel_parts:
                play_from.append("相关推荐")
                play_url.append("#".join(rel_parts))
        if not play_from:
            raise ValueError("该影片暂无可用线路")
        rem_parts = [p for p in (year, status, ("★" + rating if rating else "")) if p]
        remarks = ("蝴蝶影视 | " + " ".join(rem_parts)) if rem_parts else "蝴蝶影视"
        summary = self._build_summary(name or key, vtype, play_from[0], vid, related, synopsis)
        return {
            "vod_id": vid,
            "vod_name": name or key,
            "vod_pic": self._pic(cover, referer=detail_url),
            "vod_bg": self._abs(backdrop),
            "vod_background": self._abs(backdrop),
            "vod_banner": self._abs(backdrop),
            "vod_actor": vod_actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": remarks,
            "vod_content": summary,
            "type_name": vtype,
            "vod_type": vtype,
            "vod_year": year,
            "vod_area": area,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        items = []
        for vid in ids:
            try:
                items.append(self._detail_one(str(vid)))
            except Exception as e:
                return {"list": [], "msg": str(e)[:120] or "详情加载失败"}
        return {"list": items}

    def _lines_for_play(self, key, referer):
        url = self.host + "/api/lines?title=" + urllib.parse.quote(key)
        data = self._fetch_json(url, referer=referer)
        raw_lines = data.get("lines")
        if not isinstance(raw_lines, list):
            return []
        lines = [
            {
                "sourceId": ln["sourceId"],
                "preferred": bool(ln.get("preferred")),
                "adIntro": bool(ln.get("adIntro")),
            }
            for ln in raw_lines if isinstance(ln, dict) and ln.get("sourceId")
        ]
        return self._order_lines(lines)

    def _stream_for(self, key, line, ep, referer):
        url = (
            self.host + "/api/lines?title=" + urllib.parse.quote(key)
            + "&play=1&ws=" + urllib.parse.quote(line)
            + "&wep=" + urllib.parse.quote(str(ep))
            + "&wline=" + urllib.parse.quote(line)
        )
        data = self._fetch_json(url, referer=referer)
        st = data.get("stream") or {}
        if not isinstance(st, dict):
            return "", ""
        stream_url = str(st.get("url") or "").strip()
        kind = str(st.get("kind") or "").strip()
        if not stream_url.startswith("https://"):
            return "", ""
        return stream_url, kind

    def _resolve_related(self, vid):
        key = self._detail_key(vid)
        if not key:
            return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
        referer = self.host + self._detail_path(key + "-x")
        header = {"User-Agent": USER_AGENT, "Referer": self.host + "/"}
        try:
            ordered = self._lines_for_play(key, referer)
        except Exception:
            return {"parse": 0, "url": "", "msg": "相关视频加载失败"}
        first = (ordered[0].get("sourceId") or "") if ordered else ""
        if not first:
            return {"parse": 0, "url": "", "msg": "相关视频暂无可用线路"}
        try:
            stream_url, kind = self._stream_for(key, first, "1", referer)
        except Exception:
            return {"parse": 0, "url": "", "msg": "相关视频加载失败"}
        if not stream_url:
            return {"parse": 0, "url": "", "msg": "相关视频暂无可用线路"}
        result = {"parse": 0, "url": stream_url, "header": header}
        if kind == "hls" and ".m3u8" not in stream_url:
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if not value:
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        if value.startswith("rel:"):
            vid = value[4:].strip()
            return self._resolve_related(vid) if vid else {"parse": 0, "url": "", "msg": "相关视频编号无效"}
        parts = value.split("|")
        if len(parts) < 3:
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        key, line, ep = parts[0].strip(), parts[1].strip(), (parts[2].strip() or "1")
        if not key or not line:
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        referer = self.host + self._detail_path(key + "-x")
        header = {"User-Agent": USER_AGENT, "Referer": self.host + "/"}
        try:
            ordered = self._lines_for_play(key, referer)
        except Exception:
            ordered = []
        tries = [line]
        for ln in ordered:
            sid = ln.get("sourceId")
            if sid and sid not in tries:
                tries.append(sid)
                break
        for sid in tries:
            try:
                stream_url, kind = self._stream_for(key, sid, ep, referer)
            except Exception:
                continue
            if not stream_url:
                continue
            result = {"parse": 0, "url": stream_url, "header": header}
            if kind == "hls" and ".m3u8" not in stream_url:
                result["format"] = "hls"
            return result
        return {"parse": 0, "url": "", "msg": "暂无可用线路"}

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
        if len(raw) > 20971520:
            return [413, "text/plain", b""]
        mime = _img_mime(raw[:16])
        return [200, mime, raw] if mime else [404, "text/plain", b""]

    def action(self, action):
        return {}

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None
