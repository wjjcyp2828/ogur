# 花都影视 標準版蜘蛛（requests.Session()）
import base64
import gzip
import html
import json
import re
import urllib.parse
import requests

from base.spider import Spider

TIMEOUT_SEC = 8
_SITE_URL = "https://hd28.huadutx.com"
_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
_ASPECT = 1.49
_BRAND = "蝴蝶影视"
_GROUP = "🦋 TG群: @tvshare23"
_DIRECTOR = "🦋 蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_RELATED = "相关推荐"

_SHOW_CLASSES = [
    (1, "最新中文字幕"),
    (2, "最新无字幕"),
    (3, "最新国产"),
    (4, "最新欧美"),
    (5, "最新动漫"),
    (6, "最新中字有码"),
    (7, "最新骑兵有码"),
    (8, "最新中字无码"),
    (9, "最新步兵无码"),
    (10, "最新国产精品"),
    (11, "最新国产传媒"),
    (12, "最新欧美中字"),
    (13, "最新糖心Vlog"),
    (14, "最新中字里番"),
    (15, "最新3D动漫"),
    (16, "最新AI短剧"),
]

_SHOW_PINYIN = {
    1: "zhongwenzimu",
    2: "wuzimu",
    3: "guochan",
    4: "oumei",
    5: "dongman",
    6: "zhongziyouma",
    7: "qibingyouma",
    8: "zhongziwuma",
    9: "bubingwuma",
    10: "guochanjingpin",
    11: "guochanchuanmei",
    12: "oumeizhongzi",
    13: "tangxinVlog",
    14: "zhongzilifan",
    15: "3Ddongman",
    16: "AIduanju",
}


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "").strip()).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _clean_text(s, limit=0):
    if s is None:
        return ""
    t = re.sub(r"[\s\u00a0]+", " ", html.unescape(str(s))).strip()
    return t[:limit] if limit > 0 else t


def _format_poster(pic, host):
    if not pic:
        return ""
    ref = host.rstrip("/") + "/"
    return "%s@Referer=%s&User-Agent=%s" % (
        pic,
        urllib.parse.quote(ref, safe=""),
        urllib.parse.quote(_UA, safe=""),
    )


def _parse_cards(html_text, host):
    text = html.unescape(html_text)
    items = []
    seen = {}
    anchor_re = re.compile(r'<a[^>]*href="/voddetail(\d+)\.html"[^>]*>([\s\S]*?)</a>')
    for m in anchor_re.finditer(text):
        vid = m.group(1)
        if vid in seen:
            continue
        chunk = m.group(0)
        if "data-original=" not in chunk:
            continue
        pm = re.search(r'data-original="([^"]+)"', chunk)
        pic = pm.group(1) if pm else ""
        if not pic or not pic.startswith("http"):
            continue
        tm = re.search(r'alt="([^"]*)"', chunk) or re.search(r'title="([^"]*)"', chunk)
        title = _clean_text(tm.group(1), 240) if tm else vid
        dm = re.search(r'pic-tag-b[^>]*>([^<]*)<', chunk)
        dur = _clean_text(dm.group(1), 32) if dm else ""
        gm = re.search(r'pic-tag-t[^>]*>([^<]*)<', chunk)
        tag = _clean_text(gm.group(1), 32) if gm else ""
        remarks = format_remarks(_BRAND, dur or tag)
        items.append({
            "vod_id": "vod/" + vid,
            "vod_name": title or vid,
            "vod_pic": _format_poster(pic, host),
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": _ASPECT},
            "vod_tag": "video",
        })
        seen[vid] = True
    return items


def _parse_last_page(html_text):
    vals = [int(x) for x in re.findall(r'/vodshow/[a-zA-Z0-9]+--------(\d+)---\.html', html_text)]
    vals = [v for v in vals if v > 0]
    return max(vals) if vals else 0


def _parse_search_last_page(html_text):
    vals = [int(x) for x in re.findall(r'/vodsearch/[^"]*----------(\d+)---\.html', html_text)]
    vals = [v for v in vals if v > 0]
    return max(vals) if vals else 0


def _detail_field_raw(text, label):
    key = '<strong class="label-width">' + label + '：</strong>'
    i = text.find(key)
    if i < 0:
        return ""
    open_tag = '<span class="detail-content">'
    s = text.find(open_tag, i)
    if s < 0:
        return ""
    s += len(open_tag)
    e = text.find("</span>", s)
    return text[s:e] if e >= 0 else ""


def _detail_field(text, label):
    raw = re.sub(r"<[^>]+>", "", _detail_field_raw(text, label))
    return _clean_text(raw, 2000)


def _detail_tags(text):
    raw = _detail_field_raw(text, "类别")
    tags = []
    if not raw:
        return tags
    for m in re.finditer(r'<a[^>]*>([^<]*)</a>', raw):
        inner = m.group(1)
        if not inner or inner[0] in (" ", "\u00a0", "\t", "\n"):
            continue
        t = _clean_text(inner, 32)
        if t:
            tags.append(t)
    return tags


def _parse_detail(html_text, host, vid):
    text = html.unescape(html_text)
    d = {
        "vod_id": vid,
        "title": _detail_field(text, "名称"),
        "category": _detail_field(text, "分类"),
        "tags": _detail_tags(text),
        "actor": _detail_field(text, "演员"),
        "date": _detail_field(text, "日期"),
        "dur": _detail_field(text, "时长"),
    }
    d["year"] = d["date"][:4] if len(d["date"]) >= 4 else ""
    pm = re.search(r'data-original="(https://[^"]*/upload/vod/[^"]+)"', text)
    d["poster"] = pm.group(1) if pm else ""
    lm = re.search(r'href="(/vodplay/\d+-\d+-\d+\.html)"', text)
    d["play_path"] = lm.group(1) if lm else ("/vodplay/" + vid + "-1-1.html")
    i = text.find("猜你喜欢")
    d["related"] = _parse_cards(text[i:], host) if i >= 0 else []
    return d


def _build_content(detail, host, rel_names=None):
    lines = [
        "🦋 蝴蝶影视官方交流群：@tvshare23",
        "当前主站：" + host,
        "━" * 28,
        "━" * 7,
        "标题：" + detail.get("title", ""),
        "分类：" + detail.get("category", ""),
        "片源：" + host,
        "编号：" + detail.get("vod_id", ""),
    ]
    rel_names = rel_names or []
    if rel_names:
        lines.append("相关推荐：")
        for i, t in enumerate(rel_names[:6]):
            lines.append("%d. %s" % (i + 1, t))
    if detail.get("dur"):
        lines.append("时长：" + detail["dur"])
    if detail.get("tags"):
        lines.append("标签：" + "、".join(detail["tags"]))
    return "\n".join(lines)


def _decode_player(html_text):
    m = re.search(r'var player_data=(\{[^<]*\})\s*</script>', html_text)
    if not m:
        return ""
    try:
        pd = json.loads(m.group(1))
    except Exception:
        return ""
    media = pd.get("url") or ""
    if not media:
        return ""
    enc = pd.get("encrypt")
    try:
        if enc in (2, "2"):
            media = urllib.parse.unquote(base64.b64decode(media).decode("ascii"))
        elif enc in (1, "1"):
            media = urllib.parse.unquote(media)
    except Exception:
        return ""
    return media


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.session.verify = False
        self.site_url = _SITE_URL
        self.hosts = [_SITE_URL]
        self.token = ""
        self.options = {}

    def init(self, extend=""):
        try:
            data = json.loads(extend) if isinstance(extend, str) and extend.strip() else {}
        except Exception:
            data = {}
        if isinstance(data, dict):
            host = str(data.get("host") or "").strip().rstrip("/")
            if host.startswith(("http://", "https://")):
                self.site_url = host
                self.hosts = [host]
            self.token = str(data.get("token") or "").strip()
        elif isinstance(extend, str) and extend.strip().startswith(("http://", "https://")):
            h = extend.strip().rstrip("/")
            self.site_url = h
            self.hosts = [h]
        self.options = data if isinstance(data, dict) else {}
        return None

    def _http_get(self, url, referer=""):
        headers = {
            "User-Agent": _UA,
            "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if self.token:
            headers["Authorization"] = self.token
        if referer:
            headers["Referer"] = referer
        last_err = None
        for _ in range(2):
            try:
                resp = self.session.get(url, headers=headers, timeout=TIMEOUT_SEC, allow_redirects=True)
                raw = resp.content or b""
                if raw[:2] == b"\x1f\x8b":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                return {"status": resp.status_code, "data": raw, "url": resp.url}
            except Exception as e:
                last_err = e
                continue
        raise last_err

    def _http_text(self, url, referer=""):
        r = self._http_get(url, referer)
        if r["status"] != 200:
            raise ValueError("请求失败（%d）" % r["status"])
        return r["data"].decode("utf-8", "replace")

    def _fetch_or_none(self, url, referer=""):
        try:
            return self._http_text(url, referer)
        except Exception:
            return None

    def homeContent(self, filter):
        return {"class": [{"type_id": "show%d" % n, "type_name": name} for n, name in _SHOW_CLASSES]}

    def homeVideoContent(self):
        html_str = self._fetch_or_none(self.site_url + "/")
        if html_str is None:
            return {"list": []}
        cards = _parse_cards(html_str, self.site_url)
        for c in cards:
            c["vod_name"] = c["vod_name"] or c["vod_id"]
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "")
        if tid.startswith("show"):
            try:
                num = int(tid[4:])
            except Exception:
                return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
            return self._show_page(num, page)
        return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}

    def _show_page(self, num, page):
        if num < 1 or num > 16:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
        if page == 1:
            url = self.site_url + ("/vodshow/%d-----------.html" % num)
        else:
            slug = _SHOW_PINYIN.get(num)
            if not slug:
                return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
            url = self.site_url + ("/vodshow/%s--------%d---.html" % (slug, page))
        html_str = self._fetch_or_none(url)
        if html_str is None:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
        cards = _parse_cards(html_str, self.site_url)
        pagecount = _parse_last_page(html_str) or page
        if not cards or pagecount < 1:
            pagecount = page if page >= 1 else 1
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": 20, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        q = _clean_text(key or "")
        if not q:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
        eq = urllib.parse.quote(q)
        if page == 1:
            url = self.site_url + "/vodsearch/" + eq + "-------------.html"
        else:
            url = self.site_url + "/vodsearch/" + eq + "----------" + str(page) + "---.html"
        html_str = self._fetch_or_none(url)
        if html_str is None:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}
        cards = _parse_cards(html_str, self.site_url)
        pagecount = _parse_search_last_page(html_str) or page
        if not cards or pagecount < 1:
            pagecount = page if page >= 1 else 1
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": 20, "total": 0}

    def _detail(self, video_id):
        raw = str(video_id or "")
        vid = raw[4:] if raw.startswith("vod/") else raw
        if not re.match(r"^\d+$", vid):
            raise ValueError("缺少视频编号")
        url = self.site_url + "/voddetail" + vid + ".html"
        try:
            html_str = self._http_text(url)
        except Exception:
            raise ValueError("请求失败，请检查网络后重试")
        if not html_str:
            raise ValueError("视频不存在或已删除")
        detail = _parse_detail(html_str, self.site_url, vid)
        if not detail["title"]:
            raise ValueError("视频不存在或已删除")
        title = detail["title"]
        poster = detail["poster"]
        vod = {
            "vod_id": "vod/" + vid,
            "vod_name": title,
            "vod_pic": _format_poster(poster, self.site_url),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_year": detail["year"],
            "vod_remarks": format_remarks(_BRAND, detail["dur"]),
            "vod_actor": (detail["actor"] + ",🦋 TG群: @tvshare23") if detail["actor"] else _GROUP,
            "vod_director": _DIRECTOR,
            "vod_type": detail["category"],
        }
        flags = [_LINE_MAIN]
        ep_name = re.sub(r"[$#]", "", title)
        urls = ["%s$%s" % (ep_name[:120] or "正片", detail["play_path"])]
        rel_cards = detail["related"]
        if rel_cards:
            flags.append(_LINE_RELATED)
            eps = []
            for c in rel_cards:
                rid = c["vod_id"][4:] if c["vod_id"].startswith("vod/") else c["vod_id"]
                name = re.sub(r"[$#]", "", c["vod_name"] or rid)
                eps.append(("%s$/vodplay/%s-1-1.html") % (name[:120], rid))
            urls.append("#".join(eps))
        rel_names = [re.sub(r"[$#]", "", c["vod_name"] or "") for c in rel_cards[:6]]
        vod["vod_content"] = _build_content(detail, self.site_url, rel_names)
        vod["vod_play_from"] = "$$$".join(flags)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {"list": [], "msg": str(e) or "视频不存在或已删除"}
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "视频不存在或已删除"}
            responses.append(response)
        merged = [item for response in responses for item in response["list"]]
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        ep = str(id or "")
        if ep.startswith(("http://", "https://")):
            play_url = ep
        elif ep.startswith("/"):
            play_url = self.site_url + ep
        else:
            return {"parse": 0, "msg": "缺少播放地址"}
        try:
            html_str = self._http_text(play_url, self.site_url + "/")
        except Exception:
            return {"parse": 0, "msg": "请求失败"}
        media = _decode_player(html_str)
        if not media or not media.startswith("http"):
            return {"parse": 0, "msg": "未找到可播放地址"}
        header = {"Referer": play_url, "User-Agent": _UA, "Origin": self.site_url}
        result = {"parse": 0, "url": media, "header": header}
        low = media.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def destroy(self):
        self.options = {}
        try:
            self.session.close()
        except Exception:
            pass
        return None
