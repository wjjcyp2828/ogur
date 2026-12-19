import gzip
import re
import urllib.parse
import zlib
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOST = "https://www.kkys20.com"
IMAGE_HOST = "https://vres.jzxjlj.com"
WORKER = "https://huangguo-parser.yishengheqiu7679.workers.dev"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
PAGE_SIZE = 18
HOME_SIZE = 40
TIMEOUT_SEC = 8
BRAND_NAME = "蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
PLAY_FROM = "蝴蝶专线"

TYPES = {
    "1": ["剧情", "喜剧", "动作", "爱情", "恐怖", "惊悚", "犯罪", "科幻", "悬疑", "奇幻", "冒险", "战争", "历史", "古装", "家庭", "传记", "武侠", "歌舞", "短片", "动画", "儿童", "职场"],
    "2": ["剧情", "爱情", "喜剧", "犯罪", "悬疑", "古装", "动作", "家庭", "惊悚", "奇幻", "美剧", "科幻", "历史", "战争", "韩剧", "武侠", "言情", "恐怖", "冒险", "都市", "职场"],
    "3": ["动态漫画", "剧情", "动画", "喜剧", "冒险", "动作", "奇幻", "科幻", "儿童", "搞笑", "爱情", "家庭", "短片", "热血", "益智", "悬疑", "经典", "校园", "Anime", "运动", "亲子", "青春", "恋爱", "武侠", "惊悚"],
    "4": ["纪录", "真人秀", "记录", "脱口秀", "剧情", "历史", "喜剧", "传记", "相声", "节目", "歌舞", "冒险", "运动", "Season", "犯罪", "短片", "搞笑", "晚会"],
    "6": ["王爷太子", "霸道总裁", "屌丝逆袭", "赘婿系列", "重生系列", "穿越短剧", "美女总裁", "娇妻系列", "龙王系列", "都市言情", "逆袭", "甜宠", "虐恋", "穿越", "重生", "剧情", "科幻", "武侠", "爱情", "动作", "战争", "冒险", "其它"],
}

AREAS = {
    "1": [["大陆", "中国大陆"], ["香港", "中国香港"], ["台湾", "中国台湾"], ["美国", "美国"], ["日本", "日本"], ["韩国", "韩国"], ["英国", "英国"], ["法国", "法国"], ["德国", "德国"], ["印度", "印度"], ["泰国", "泰国"], ["丹麦", "丹麦"], ["瑞典", "瑞典"], ["巴西", "巴西"], ["加拿大", "加拿大"], ["俄罗斯", "俄罗斯"], ["意大利", "意大利"], ["比利时", "比利时"], ["爱尔兰", "爱尔兰"], ["西班牙", "西班牙"], ["澳大利亚", "澳大利亚"], ["其他", "其他"]],
    "2": [["大陆", "中国大陆"], ["香港", "中国香港"], ["韩国", "韩国"], ["美国", "美国"], ["日本", "日本"], ["法国", "法国"], ["英国", "英国"], ["德国", "德国"], ["台湾", "中国台湾"], ["泰国", "泰国"], ["印度", "印度"], ["其他", "其他"]],
    "3": [["日本", "日本"], ["大陆", "中国大陆"], ["台湾", "中国台湾"], ["美国", "美国"], ["香港", "中国香港"], ["韩国", "韩国"], ["英国", "英国"], ["法国", "法国"], ["德国", "德国"], ["印度", "印度"], ["泰国", "泰国"], ["丹麦", "丹麦"], ["瑞典", "瑞典"], ["巴西", "巴西"], ["加拿大", "加拿大"], ["俄罗斯", "俄罗斯"], ["意大利", "意大利"], ["比利时", "比利时"], ["爱尔兰", "爱尔兰"], ["西班牙", "西班牙"], ["澳大利亚", "澳大利亚"], ["其他", "其他"]],
    "4": [["大陆", "中国大陆"], ["香港", "中国香港"], ["台湾", "中国台湾"], ["美国", "美国"], ["日本", "日本"], ["韩国", "韩国"], ["其他", "其他"]],
}

LANGS = ["国语", "粤语", "英语", "日语", "韩语", "法语", "其他"]
YEARS = [
    ["2026", "2026"], ["2025", "2025"], ["2024", "2024"], ["2023", "2023"],
    ["2022", "2022"], ["2021", "2021"], ["2020", "2020"], ["10年代", "2010_2019"],
    ["00年代", "2000_2009"], ["90年代", "1990_1999"], ["80年代", "1980_1989"], ["更早", "0_1979"],
]
SORTS = [["综合", "1"], ["最新", "2"], ["最热", "3"], ["评分", "4"]]
SORTS_SHORT = [["综合", "1"], ["最新", "2"], ["最热", "3"]]

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "连续剧"},
    {"type_id": "3", "type_name": "动漫"},
    {"type_id": "4", "type_name": "综艺"},
    {"type_id": "6", "type_name": "短剧"},
]
CLASS_IDS = ["1", "2", "3", "4", "6"]


def _filter_options(values):
    opts = [{"n": "全部", "v": ""}]
    for v in values:
        opts.append({"n": v, "v": v})
    return opts


def _pair_options(pairs):
    opts = [{"n": "全部", "v": ""}]
    for p in pairs:
        opts.append({"n": p[0], "v": p[1]})
    return opts


def _sort_options(pairs):
    return [{"n": p[0], "v": p[1]} for p in pairs]


def _category_filters(tid):
    filters = [{"key": "type", "name": "类型", "init": "", "value": _filter_options(TYPES.get(tid, []))}]
    if tid != "6":
        filters.extend([
            {"key": "area", "name": "地区", "init": "", "value": _pair_options(AREAS.get(tid, []))},
            {"key": "lang", "name": "语言", "init": "", "value": _filter_options(LANGS)},
            {"key": "year", "name": "年份", "init": "", "value": _pair_options(YEARS)},
        ])
    sort_pairs = SORTS_SHORT if tid == "6" else SORTS
    filters.append({"key": "sort", "name": "排序", "init": "", "value": _sort_options(sort_pairs)})
    return filters


def _pair_values(pairs):
    return [p[1] for p in pairs]


def _clean_episode_name(name):
    return str(name or "").replace("$", "＄").replace("#", "＃").strip()


def _brand_content(lines, host=HOST):
    block = [
        "🦋 蝴蝶影视官方交流群：@tvshare23",
        "当前主站：" + host,
        "━" * 28,
        "━" * 7,
    ]
    block.extend(lines)
    return "\n".join(block)


def _clean_synopsis(text):
    kept = []
    for line in str(text or "").split("\n"):
        cleaned = re.sub(r"导演[:：][^\n，。；]*", "", line)
        if "导演" in cleaned:
            continue
        kept.append(cleaned)
    return "\n".join(kept).strip()


def _strip_tags(s):
    text = re.sub(r"<[^>]*>", "", str(s or ""))
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", text).strip()


def _grab(text, pattern):
    m = re.search(pattern, text)
    return m.group(1).strip() if m else ""


def _fix_pic(pic, image_host=IMAGE_HOST):
    if not pic:
        return ""
    u = str(pic).strip()
    if not u or "logo_placeholder" in u.lower():
        return ""
    if u.startswith("//"):
        u = "https:" + u
    if u.startswith("http"):
        m = re.match(r"^https?://[^/]+(/.*)$", u)
        if m and ("vres." in u or ":51050" in u):
            return image_host + m.group(1)
        return u
    if u.startswith("/"):
        return image_host + u
    return image_host + "/" + u


def _first_real_pic(block):
    for m in re.finditer(r'data-original="([^"]+)"', block):
        if "logo_placeholder" not in m.group(1).lower():
            return m.group(1)
    return ""


def _empty_page(page):
    return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = HOST
        self.siteName = "可可追剧"
        self.extend = ""
        self._ua = UA
        self._session = requests.Session()

    def init(self, extend=""):
        self.extend = extend or ""
        if isinstance(extend, dict):
            h = str(extend.get("host") or "").strip().rstrip("/")
            if h.startswith("http"):
                self.siteUrl = h
        elif isinstance(extend, str) and extend.strip().startswith("http"):
            self.siteUrl = extend.strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        for bad in ("preview.mp4", "sample.mp4", "trailer.mp4", "native-ad"):
            if bad in low:
                return False
        return any(m in low for m in (".m3u8", ".mp4", ".flv", ".mkv", ".webm", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _decode_bytes(self, raw, enc=""):
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        enc = (enc or "").lower()
        if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
            try:
                raw = gzip.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, 31)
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

    def _fetch(self, url):
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        last_code = 0
        last_text = ""
        for attempt in range(2):
            try:
                resp = self._session.get(url, headers=headers, timeout=TIMEOUT_SEC)
                code = resp.status_code
                enc = resp.headers.get("Content-Encoding", "")
                text = self._decode_bytes(resp.content or b"", enc)
                if code == 200:
                    return {"code": 200, "text": text}
                last_code = code
                last_text = text
            except Exception:
                if attempt == 0:
                    continue
                return {"code": 0, "text": ""}
        return {"code": last_code, "text": last_text}

    def _parse_cards(self, html):
        videos = []
        seen = set()
        for m in re.finditer(r'<a href="/detail/(\d+)\.html" class="v-item">([\s\S]*?)</a>', html):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            block = m.group(2)
            title = _grab(block, r'class="v-item-title">([^<]*)')
            if not title:
                continue
            pic = _fix_pic(_first_real_pic(block))
            if not pic:
                continue
            rm = re.search(r'class="v-item-bottom">([\s\S]*?)</div>', block)
            remarks = _strip_tags(rm.group(1)) if rm else ""
            videos.append({"vid": vid, "title": title, "pic": pic, "remarks": remarks})
        return videos

    def _parse_search_cards(self, html):
        videos = []
        seen = set()
        for m in re.finditer(r'<a href="/detail/(\d+)\.html" class="search-result-item">([\s\S]*?)</a>', html):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            block = m.group(2)
            title = _grab(block, r'class="title">([^<]*)')
            if not title:
                continue
            pic = _fix_pic(_first_real_pic(block))
            if not pic:
                continue
            videos.append({"vid": vid, "title": title, "pic": pic, "remarks": ""})
        return videos

    def _to_item(self, card):
        remarks = (BRAND_NAME + " | " + card["remarks"]) if card.get("remarks") else BRAND_NAME
        return {
            "vod_id": card["vid"],
            "vod_name": card["title"],
            "vod_pic": card["pic"],
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": 0.7},
        }

    def _page_out(self, items, page):
        if not items:
            return _empty_page(page)
        pagecount = (page + 1) if len(items) >= PAGE_SIZE else page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 0}

    def homeContent(self, filter=False):
        result = {"class": CLASSES}
        if filter:
            result["filters"] = {c["type_id"]: _category_filters(c["type_id"]) for c in CLASSES}
        return result

    def homeVideoContent(self):
        res = self._fetch(self.siteUrl + "/")
        if res["code"] != 200:
            return {"list": []}
        cards = self._parse_cards(res["text"])[:HOME_SIZE]
        return {"list": [self._to_item(c) for c in cards]}

    def _valid_filter(self, value, allowed):
        return value if (value and value in allowed) else ""

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        tid = str(tid or "")
        if tid not in CLASS_IDS:
            return _empty_page(page)
        ext = extend if isinstance(extend, dict) else {}
        type_v = self._valid_filter(str(ext.get("type") or ""), TYPES.get(tid, []))
        area_v = lang_v = year_v = ""
        if tid != "6":
            area_v = self._valid_filter(str(ext.get("area") or ""), _pair_values(AREAS.get(tid, [])))
            lang_v = self._valid_filter(str(ext.get("lang") or ""), LANGS)
            year_v = self._valid_filter(str(ext.get("year") or ""), _pair_values(YEARS))
        sort_v = self._valid_filter(str(ext.get("sort") or ""), _pair_values(SORTS_SHORT if tid == "6" else SORTS)) or "3"
        segs = [tid, type_v, area_v, lang_v, year_v, sort_v, str(page)]
        enc = [urllib.parse.quote(s, safe="") if s else "" for s in segs]
        url = self.siteUrl + "/show/" + "-".join(enc) + ".html"
        res = self._fetch(url)
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_cards(res["text"])
        return self._page_out([self._to_item(c) for c in cards], page)

    def searchContent(self, key, quick=False, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        kw = str(key or "").strip()
        if not kw:
            return _empty_page(1)
        step1 = self._fetch(self.siteUrl + "/search?k=" + urllib.parse.quote(kw, safe=""))
        if step1["code"] != 200:
            return _empty_page(page)
        token = _grab(step1["text"], r'name="t"\s+value="([^"]+)"')
        if not token:
            return _empty_page(page)
        url = self.siteUrl + "/search?k=" + urllib.parse.quote(kw, safe="") + "&t=" + urllib.parse.quote(token, safe="")
        if page > 1:
            url += "&page=" + str(page)
        res = self._fetch(url)
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_search_cards(res["text"])
        return self._page_out([self._to_item(c) for c in cards], page)

    def _parse_detail(self, html, vid):
        title = ""
        title_block = _grab(html, r'<div class="detail-title">([\s\S]*?)</div>')
        if title_block:
            strongs = [s.strip() for s in re.findall(r"<strong>([^<]*)</strong>", title_block) if s.strip()]
            title = strongs[1] if len(strongs) >= 2 else (strongs[0] if strongs else "")
        pic = ""
        pic_at = html.find("detail-pic")
        if pic_at != -1:
            pic = _fix_pic(_first_real_pic(html[pic_at:pic_at + 3000]))
        dm = re.search(r'<div class="detail-desc">([\s\S]*?)</div>', html)
        desc = _strip_tags(dm.group(1)) if dm else ""
        rows = {}
        for rm in re.finditer(r'<div class="detail-info-row-side">([^<]*)</div>[\s\S]*?<div class="detail-info-row-main">([\s\S]*?)</div>', html):
            k = re.sub(r"[:：]$", "", rm.group(1)).strip()
            v = _strip_tags(rm.group(2))
            if k and v:
                rows[k] = v
        tags = [_strip_tags(tm.group(1)) for tm in re.finditer(r'class="detail-tags-item"[^>]*>([\s\S]*?)</a>', html)]
        tags = [t for t in tags if t]
        sources = [lm.group(1).strip() for lm in re.finditer(r'<span class="source-item-label">([^<]*)</span>', html) if lm.group(1).strip()]
        line_lists = []
        for em in re.finditer(r'<div class="episode-list"[^>]*>([\s\S]*?)</div>', html):
            eps = [{"name": (am.group(2).strip() or "播放"), "play": am.group(1)} for am in re.finditer(r'<a href="(/play/[^"]+)"[^>]*><span>([^<]*)</span></a>', em.group(1))]
            if eps:
                line_lists.append(eps)
        while len(sources) < len(line_lists):
            sources.append("线路" + str(len(sources) + 1))
        lines = []
        for i, eps in enumerate(line_lists):
            line_name = sources[i] if i < len(sources) else ("线路" + str(i + 1))
            if "4k" in line_name.lower():
                continue
            lines.append({"name": line_name, "episodes": eps})
        related = []
        rel_at = html.find("好片推荐")
        if rel_at != -1:
            for rc in self._parse_cards(html[rel_at:]):
                if rc["vid"] != vid:
                    related.append(rc)
        year = ""
        if rows.get("首映"):
            ym = re.search(r"((?:19|20)\d{2})", rows["首映"])
            if ym:
                year = ym.group(1)
        if not year and tags:
            ym2 = re.search(r"((?:19|20)\d{2})", tags[0])
            if ym2:
                year = ym2.group(1)
        genres = tags[2:] if len(tags) > 2 else []
        return {"title": title, "pic": pic, "desc": desc, "rows": rows, "tags": tags, "year": year, "genres": genres, "lines": lines, "related": related}

    def _brand_summary(self, det, vid, first_line_name):
        desc = _clean_synopsis(det["desc"])
        if desc:
            return _brand_content([desc], self.siteUrl)
        out = [
            "标题：" + det["title"],
            "分类：" + "/".join(det["genres"]),
            "片源：" + first_line_name,
            "编号：" + vid,
            "相关推荐：",
        ]
        for i, rel in enumerate(det["related"][:6]):
            out.append(str(i + 1) + ". " + rel["title"])
        return _brand_content(out, self.siteUrl)

    def _detail(self, video_id):
        raw = str(video_id)
        if not raw:
            return None, "缺少影片 ID"
        res = self._fetch(self.siteUrl + "/detail/" + raw + ".html")
        if res["code"] != 200:
            return None, "详情加载失败，请稍后重试"
        det = self._parse_detail(res["text"], raw)
        if not det["title"]:
            return None, "未找到该影片"
        first_line_name = det["lines"][0]["name"] if det["lines"] else ""
        single_ep = len(det["lines"]) > 0 and len(det["lines"][0]["episodes"]) == 1
        lines_out, froms = [], []
        for i, line in enumerate(det["lines"]):
            eps = []
            for j, ep in enumerate(line["episodes"]):
                ep_name = _clean_episode_name(ep["name"])
                if i == 0 and j == 0 and single_ep and det["related"]:
                    ep_name = _clean_episode_name(det["title"])
                eps.append(ep_name + "$" + ep["play"])
            if i == 0 and single_ep and det["related"]:
                for rel in det["related"]:
                    eps.append(_clean_episode_name(rel["title"]) + "$rel@@" + rel["vid"])
            lines_out.append("#".join(eps))
            froms.append(line["name"])
        if not single_ep and det["related"]:
            rel_eps = [_clean_episode_name(rel["title"]) + "$rel@@" + rel["vid"] for rel in det["related"]]
            lines_out.append("#".join(rel_eps))
            froms.append("相关推荐")
        if not lines_out:
            lines_out = ["暂无可播剧集$play@@empty"]
            froms = [PLAY_FROM]
        else:
            froms[0] = PLAY_FROM
        actors = [nm.strip() for nm in det["rows"].get("演员", "").split("/") if nm.strip()]
        actors.append(BRAND_ACTOR)
        remarks = det["rows"].get("备注", "")
        detail_remarks = (BRAND_NAME + " | " + remarks) if remarks else BRAND_NAME
        vod = {
            "vod_id": raw,
            "vod_name": det["title"],
            "vod_pic": det["pic"],
            "vod_bg": det["pic"],
            "vod_background": det["pic"],
            "vod_banner": det["pic"],
            "type_name": "/".join(det["genres"]),
            "vod_year": det["year"],
            "vod_area": det["tags"][1] if len(det["tags"]) > 1 else "",
            "vod_remarks": detail_remarks,
            "vod_actor": " / ".join(actors),
            "vod_director": BRAND_DIRECTOR,
            "vod_content": self._brand_summary(det, raw, first_line_name),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(lines_out),
            "style": {"type": "rect", "ratio": 0.7},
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

    def _resolve_play_page(self, play_path):
        res = self._fetch(self.siteUrl + play_path)
        if res["code"] != 200:
            return {"parse": 0, "msg": "播放页加载失败"}
        html = res["text"]
        url = ""
        for pat in (
            r'playSource\s*=\s*\{[^}]*?src:\s*"([^"]+)"',
            r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)',
            r'(https?://[^\s"\'<>]+\.(?:mp4|flv|mkv|webm)[^\s"\'<>]*)',
        ):
            m = re.search(pat, html)
            if m:
                url = m.group(1)
                break
        if not url:
            return {"parse": 0, "msg": "播放地址解析失败"}
        if url.startswith("//"):
            url = "https:" + url
        elif not url.startswith("http"):
            url = self.siteUrl + ("" if url.startswith("/") else "/") + url
        result = {
            "parse": 0,
            "url": url,
            "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl},
        }
        path = url.split("?")[0].lower()
        suffixes = (".m3u8", ".mp4", ".flv", ".mkv", ".webm", ".ts", ".mpd", ".avi", ".mov")
        if not any(path.endswith(s) or ".m3u8" in path for s in suffixes):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "").strip()
        if pid == "play@@empty":
            return {"parse": 0, "msg": "暂无可播剧集"}
        if pid.startswith("rel@@"):
            vid = pid[5:]
            if not vid.isdigit():
                return {"parse": 0, "msg": "播放地址无效"}
            res = self._fetch(self.siteUrl + "/detail/" + vid + ".html")
            if res["code"] != 200:
                return {"parse": 0, "msg": "未找到该影片"}
            det = self._parse_detail(res["text"], vid)
            if not det["lines"] or not det["lines"][0]["episodes"]:
                return {"parse": 0, "msg": "暂无可播剧集"}
            return self._resolve_play_page(det["lines"][0]["episodes"][0]["play"])
        if pid.startswith("/play/"):
            return self._resolve_play_page(pid)
        return {"parse": 0, "msg": "播放地址无效"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
