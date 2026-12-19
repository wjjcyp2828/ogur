import base64
import gzip
import json
import re
import urllib.parse
import zlib
import requests

try:
    from base.spider import Spider as SpiderBase
except Exception:
    class SpiderBase(object):
        pass

DEFAULT_HOST = "https://www.netflixgc.com"
SITE_NAME = "奈飞工厂"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
PAGE_SIZE = 40
SEARCH_PAGE_SIZE = 10
TIMEOUT_SEC = 8
POSTER_RATIO = 0.75
PLAY_FROM = "蝴蝶专线"
LIST_API = "/index.php/ds_api/vod"
BAIDU_PROXY_PREFIX = "https://image.baidu.com/search/down?url="

CATEGORIES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "连续剧"},
    {"type_id": "24", "type_name": "纪录片"},
    {"type_id": "3", "type_name": "漫剧"},
    {"type_id": "23", "type_name": "综艺"},
    {"type_id": "57", "type_name": "直播"},
]

LETTERS = ["", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "0-9"]
YEARS_FULL = ["", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2009", "2008", "2007", "2006", "2005", "2004", "2003", "2002", "2001", "2000", "1999", "1998", "1997", "1996", "1995", "1994", "1993", "1992", "1991", "1990", "其他"]
AREAS_MAIN = ["", "中国", "大陆", "香港", "台湾", "美国", "韩国", "日本", "泰国", "新加坡", "马来西亚", "印度", "英国", "法国", "瑞典", "瑞士", "乌克兰", "加拿大", "西班牙", "俄罗斯", "其它"]

FILTER_VALUES = {
    "1": {"class": ["", "喜剧", "爱情", "恐怖", "动作", "科幻", "剧情", "犯罪", "奇幻", "悬疑", "惊悚", "家庭", "冒险", "同性", "运动", "战争", "灾难", "NETFLIX", "HBO", "BBC ONE", "HULU", "APPLE TV", "FOX"], "area": AREAS_MAIN, "year": YEARS_FULL, "lang": ["", "中文", "粤语", "闽南语", "英语", "日语", "韩语", "法语", "俄语", "德语", "泰语", "瑞典语", "印度语"], "letter": LETTERS},
    "2": {"class": ["", "古装", "战争", "青春偶像", "喜剧", "爱情", "家庭", "犯罪", "动作", "奇幻", "剧情", "历史", "经典", "乡村", "情景", "商战", "恐怖", "悬疑", "惊悚", "冒险", "同性", "运动", "灾难", "NETFLIX", "HBO", "BBC ONE", "HULU", "APPLE TV", "FOX", "NBC", "其他"], "area": AREAS_MAIN, "year": YEARS_FULL[:28], "lang": ["", "中文", "国语", "粤语", "闽南语", "英语", "日语", "韩语", "法语", "俄语", "德语", "泰语", "瑞典语", "印度语", "其它"], "letter": LETTERS},
    "24": {"class": ["", "人物", "军事", "历史", "文化", "探索", "科技", "自然", "剧情", "纪录片", "NETFLIX"], "area": ["", "美国", "日本", "韩国", "英国"], "year": YEARS_FULL[:17] + ["其他"], "lang": ["", "英语", "日语", "韩语"], "letter": LETTERS},
    "3": {"class": ["", "搞笑", "热血", "催泪", "后宫", "机战", "致郁", "百合", "推理", "校园", "音乐", "社团", "装通", "战斗", "日常", "恋爱", "冒险", "魔幻", "喜剧", "动作", "奇幻", "剧情", "动画", "科幻", "NETFLIX"], "area": ["", "日本", "美国", "其他"], "year": YEARS_FULL, "lang": ["", "日语", "英语"], "letter": LETTERS},
    "23": {"class": ["", "真人秀", "搞笑", "音乐", "冒险", "爱情", "喜剧", "脱口秀", "NETFLIX"], "area": ["", "美国", "日本", "韩国"], "year": YEARS_FULL[:17] + ["其他"], "lang": ["", "英语", "日语", "韩语"], "letter": LETTERS},
    "57": {"letter": LETTERS},
}

DIM_NAMES = {"class": "类型", "area": "地区", "year": "年份", "lang": "语言", "letter": "字母"}


def _build_filters():
    filters = {}
    for tid in ("1", "2", "24", "3", "23", "57"):
        rows, dims = [], FILTER_VALUES.get(tid) or {}
        for key in ("class", "area", "year", "lang", "letter"):
            vals = dims.get(key)
            if vals:
                rows.append({"key": key, "name": DIM_NAMES[key], "init": "", "value": [{"n": ("全部" if v == "" else v), "v": v} for v in vals]})
        rows.append({"key": "by", "name": "排序", "init": "time", "value": [{"n": n, "v": v} for n, v in (("最新", "time"), ("最热", "hits"), ("评分", "score"))]})
        filters[tid] = rows
    return filters


def _clean_episode_name(name):
    return str(name or "").replace("$", "").replace("#", "").strip()


def _format_remarks(brand, meta):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return ("%s | %s" % (brand, clean_meta)) if clean_meta else brand


def _brand_content(lines, site_url):
    return "\n".join(["🦋 蝴蝶影视官方交流群：@tvshare23", "当前主站：" + site_url, "━" * 28, "━" * 7] + list(lines))


def _clean_synopsis(text):
    kept = [re.sub(r"导演[:：][^\n，。；]*", "", line) for line in str(text or "").split("\n") if "导演" not in re.sub(r"导演[:：][^\n，。；]*", "", line)]
    return "\n".join(kept).strip()


def _unwrap_poster(pic):
    url = str(pic or "").strip()
    if not url:
        return ""
    return urllib.parse.unquote(url[len(BAIDU_PROXY_PREFIX):]).strip() if url.startswith(BAIDU_PROXY_PREFIX) else url


def _strip_html(text):
    clean = re.sub(r"<[^>]+>", "", str(text or ""))
    for old, new in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        clean = clean.replace(old, new)
    return clean.strip()


def _extract_json_obj(html, marker):
    idx = html.find(marker)
    if idx < 0:
        return ""
    start = html.find("{", idx)
    if start < 0:
        return ""
    depth = in_str = esc = 0
    for i in range(start, len(html)):
        c = html[i]
        if in_str:
            esc = 0 if esc else (1 if c == "\\" else 0)
            if c == '"' and not esc:
                in_str = 0
        else:
            if c == '"':
                in_str = 1
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return html[start:i + 1]
    return ""


def _decrypt_play_url(enc):
    raw = str(enc or "").strip()
    if not raw:
        return ""
    try:
        return urllib.parse.unquote(base64.b64decode(raw).decode("utf-8")).strip()
    except Exception:
        return ""


def _empty_page(page):
    return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}


def _card(vod_id, vod_name, vod_pic, vod_remarks):
    return {"vod_id": str(vod_id), "vod_name": str(vod_name or ""), "vod_pic": _unwrap_poster(vod_pic), "vod_remarks": _format_remarks("蝴蝶影视", vod_remarks), "style": {"type": "rect", "ratio": POSTER_RATIO}}


class Spider(SpiderBase):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = SITE_NAME
        self.siteUrl = DEFAULT_HOST
        self.tgGroup = "https://t.me/tvshare23"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._ua = UA
        self.options = {}
        self.extend = ""
        self._session = requests.Session()

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        self.options = options
        host = str(options.get("host") or "").strip().rstrip("/")
        if host.startswith("http"):
            self.siteUrl = host
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _fetch(self, target_url, data=None, referer="", headers_custom=None):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", "final_url": ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if headers_custom:
            headers.update(headers_custom)
        if isinstance(data, dict):
            headers["X-Requested-With"] = "XMLHttpRequest"
        last_err = ""
        for attempt in range(3):
            try:
                if data is not None:
                    resp = self._session.post(target_url, data=data, headers=headers, timeout=TIMEOUT_SEC)
                else:
                    resp = self._session.get(target_url, headers=headers, timeout=TIMEOUT_SEC)
                code = resp.status_code
                raw = resp.content or b""
                enc = (resp.headers.get("Content-Encoding") or "").lower()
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
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                if code in (451, 403, 429) and attempt < 2:
                    last_err = f"HTTP {code}"
                    continue
                return {"code": code, "text": text, "bytes": raw if 200 <= code < 300 else b"", "err": ("" if 200 <= code < 300 else f"HTTP {code}"), "final_url": target_url}
            except Exception as e:
                last_err = str(e)
                if attempt >= 2:
                    return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}
        return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}

    def _post_list(self, tid, page, extend):
        params = {k: str(extend.get(k) or "") for k in ("class", "area", "year", "lang", "letter")}
        params["type"] = str(tid)
        params["by"] = str(extend.get("by") or "time")
        params["page"] = str(page)
        res = self._fetch(LIST_API, data=params)
        if res["code"] != 200:
            return None
        try:
            data = json.loads(res["text"])
        except Exception:
            return None
        return data if (isinstance(data, dict) and data.get("code") == 1) else None

    def _parse_api_cards(self, data):
        cards = []
        for item in data.get("list") or []:
            if not isinstance(item, dict) or item.get("vod_id") is None:
                continue
            remarks = item.get("vod_remarks") or _strip_html(item.get("vod_tag") or "")
            cards.append(_card(item.get("vod_id"), item.get("vod_name") or "", item.get("vod_pic") or "", remarks))
        return cards

    def _parse_search_cards(self, page_html):
        cards = []
        blocks = re.findall(r'<div class="vod-detail style-detail cor4 search-list">(.*?)</div>\s*</div>\s*</div>', page_html, re.S)
        for block in blocks:
            link_m = re.search(r'href="/voddetail/(\d+)\.html"', block)
            if not link_m:
                continue
            tm = re.search(r'<h3 class="slide-info-title[^>]*>(.*?)</h3>', block, re.S)
            pm = re.search(r'data-src="([^"]+)"', block)
            rm = re.search(r'<span class="slide-info-remarks cor5">(.*?)</span>', block, re.S)
            cards.append(_card(link_m.group(1), _strip_html(tm.group(1)) if tm else "", pm.group(1) if pm else "", _strip_html(rm.group(1)) if rm else ""))
        return cards

    def _parse_detail(self, page_html, vid):
        det = {"title": "", "poster": "", "score": "", "status": "", "year": "", "area": "", "category": "", "intro": "", "sources": [], "recs": [], "has_play": False}
        tm = re.search(r'<h3 class="slide-info-title[^>]*>(.*?)</h3>', page_html, re.S)
        if tm:
            det["title"] = _strip_html(tm.group(1))
        pm = re.search(r'detail-pic">.*?data-src="([^"]+)"', page_html, re.S)
        if pm:
            det["poster"] = _unwrap_poster(pm.group(1))
        sm = re.search(r'class="fraction"[^>]*>(.*?)<', page_html)
        if sm:
            det["score"] = sm.group(1).strip()
        for key, pat in (("status", r"状态：</em><span>(.*?)</span>"), ("year", r"年份：</em>([^<]+)"), ("area", r"地区：</em>([^<]+)")):
            m = re.search(pat, page_html)
            if m:
                det[key] = _strip_html(m.group(1))
        ttm = re.search(r"<title>([^<]+)</title>", page_html)
        if ttm:
            cm = re.search(r"_([^_ ]+) -", ttm.group(1))
            if cm:
                det["category"] = cm.group(1).strip()
        im = re.search(r'id="height_limit"[^>]*>([\s\S]*?)</div>', page_html, re.S)
        if im:
            det["intro"] = _strip_html(im.group(1))
        tab_names = [m.group(1).strip() for tab in re.findall(r'<a class="swiper-slide">(.*?)</a>', page_html, re.S) for m in [re.search(r"&nbsp;([^<]+)", tab)] if m]
        box_blocks = re.findall(r'<div class="anthology-list-box[^>]*>(.*?)</ul>', page_html, re.S)
        sources = []
        for idx, box in enumerate(box_blocks):
            eps = re.findall(r'href="(/vodplay/\d+-\d+-\d+\.html)">([^<]+)</a>', box)
            ep_list = [(_clean_episode_name(ep[1]) + "$" + self.siteUrl + ep[0]) for ep in eps if _clean_episode_name(ep[1])]
            if ep_list:
                sources.append((tab_names[idx] if idx < len(tab_names) and tab_names[idx] else PLAY_FROM, ep_list))
        det["sources"] = sources
        det["has_play"] = bool(sources)
        det["recs"] = [(item[0], item[1]) for item in re.findall(r'class="public-list-exp" href="/voddetail/(\d+)\.html" title="([^"]+)"', page_html) if item[0] != vid]
        return det

    def _brand_summary(self, det, vid):
        intro = _clean_synopsis(det["intro"])
        if intro:
            return _brand_content([intro], self.siteUrl)
        lines = [f"标题：{det['title']}", f"分类：{det['category']}", f"片源：{PLAY_FROM}", f"编号：{vid}", "相关推荐："]
        for i, rec in enumerate(det["recs"][:6], 1):
            lines.append(f"{i}. {rec[1]}")
        return _brand_content(lines, self.siteUrl)

    def _resolve_play(self, play_url):
        res = self._fetch(play_url, referer=self.siteUrl + "/")
        if res["code"] != 200:
            return {"parse": 0, "msg": "播放页获取失败"}
        raw = _extract_json_obj(res["text"], "var player_aaaa")
        if not raw:
            return {"parse": 0, "msg": "播放地址解析失败"}
        try:
            data = json.loads(raw)
        except Exception:
            return {"parse": 0, "msg": "播放地址解析失败"}
        enc = data.get("url") or ""
        encrypt = data.get("encrypt")
        url = (_decrypt_play_url(enc) if encrypt == 2 else (urllib.parse.unquote(str(enc or "")) if encrypt == 1 else str(enc or ""))).strip()
        if not url:
            return {"parse": 0, "msg": "播放地址为空"}
        if url.startswith("//"):
            url = "https:" + url
        if not url.startswith("http"):
            return {"parse": 0, "msg": "播放地址无效"}
        result = {"parse": 0, "url": url, "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}}
        path = url.split("?")[0].lower()
        if not any(path.endswith(s) or ".m3u8" in path for s in (".m3u8", ".mp4", ".flv", ".mkv", ".webm", ".ts", ".mpd", ".avi", ".mov")):
            result["format"] = "hls"
        return result

    def homeContent(self, filter):
        result = {"class": CATEGORIES}
        if filter:
            result["filters"] = _build_filters()
        return result

    def homeVideoContent(self):
        data = self._post_list("", 1, {})
        return {"list": self._parse_api_cards(data) if data else []}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        ext = extend if isinstance(extend, dict) else {}
        data = self._post_list(tid, page, ext)
        if not data:
            return _empty_page(page)
        return {"list": self._parse_api_cards(data), "page": page, "pagecount": max(1, int(data.get("pagecount") or 1)), "limit": PAGE_SIZE, "total": int(data.get("total") or 0)}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        res = self._fetch(f"/vodsearch/{urllib.parse.quote(keyword, safe='')}----------{page}---.html")
        if res["code"] != 200:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        cards = self._parse_search_cards(res["text"])
        if not cards:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        tip_m = re.search(r"共(\d+)条数据,当前(\d+)/(\d+)页", res["text"])
        total = int(tip_m.group(1)) if tip_m else 0
        pagecount = max(1, int(tip_m.group(3))) if tip_m else 1
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": SEARCH_PAGE_SIZE, "total": total}

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if vid.startswith("vod@"):
            vid = vid[4:]
        if "/" in vid:
            vid = vid.rstrip("/").split("/")[-1]
        if not vid.isdigit():
            return None, "未找到该影片"
        res = self._fetch(f"/voddetail/{vid}.html")
        if res["code"] != 200:
            return None, "未找到该影片"
        det = self._parse_detail(res["text"], vid)
        if not det["title"] or not det["has_play"]:
            return None, "未找到该影片"
        froms = [s[0] for s in det["sources"]]
        url_lines = ["#".join(s[1]) for s in det["sources"]]
        if froms:
            froms[0] = PLAY_FROM
        vod = {
            "vod_id": vid, "vod_name": det["title"], "vod_pic": det["poster"], "vod_bg": det["poster"],
            "vod_background": det["poster"], "vod_banner": det["poster"], "vod_year": det["year"],
            "type_name": det["category"], "vod_area": det["area"], "vod_actor": self.brandActor,
            "vod_director": self.brandDirector, "vod_remarks": _format_remarks("蝴蝶影视", det["status"] or det["score"]),
            "vod_content": self._brand_summary(det, vid), "vod_play_from": "$$$".join(froms), "vod_play_url": "$$$".join(url_lines),
        }
        return vod, ""

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            vod, msg = self._detail(video_id)
            if vod is None:
                return {"list": [], "msg": msg}
            vods.append(vod)
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "").strip()
        if not pid:
            return {"parse": 0, "msg": "播放地址无效"}
        play_url = (self.siteUrl + pid) if pid.startswith("/") else pid
        if not play_url.startswith("http"):
            return {"parse": 0, "msg": "播放地址无效"}
        return self._resolve_play(play_url)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
