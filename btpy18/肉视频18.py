# 肉视频 標準版爬虫（requests.Session()）
import gzip
import html
import json
import re
import urllib.parse
import zlib
import requests

from base.spider import Spider

DEFAULT_HOST = "https://rouvod.xyz"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
ASPECT = 1.78
PAGE_SIZE = 24
TIMEOUT_SEC = 8
RETRY_CODES = [451, 403, 429]
BAR28 = "━" * 28

CATEGORIES = [
    "國產AV", "自拍流出", "探花", "OnlyFans", "日本", "蜜桃影像傳媒", "糖心Vlog", "天美傳媒",
    "星空無限傳媒", "精東影業", "91製片廠", "皇家華人", "起點傳媒", "果凍傳媒", "蘿莉社", "扣扣傳媒",
    "兔子先生", "杏吧傳媒", "SA國際傳媒", "HongKongDoll", "愛神傳媒", "PsychopornTW", "91茄子",
    "絕對領域傳媒", "烏托邦傳媒", "紅斯燈影像", "草莓視頻", "抖陰", "Pussy Hunter", "麻麻傳媒",
    "辣椒原創", "萝莉原创", "冠希傳媒", "微密圈傳媒", "渡邊傳媒", "天美影院", "肉肉傳媒", "西瓜影視",
    "O-STAR", "麻豆傳媒", "MD", "愛豆傳媒", "麻豆US", "MSD", "MCY", "貓爪影像", "FLIXKO",
    "麻豆導演系列", "情趣K歌房", "突襲女優家", "MDSR", "Nana_Taipei", "BunnyMiffy", "YuZuKitty",
    "applecptv", "kitty2002102", "monmon_tw", "qiobnxingcai", "Loliiiiipop99", "Carla Grace",
    "91沈先生", "探花精選400", "小寶尋花", "午夜尋花", "91貓先生", "七天探花", "91Fans", "鴨哥探花",
    "錘子探花", "韋小寶", "換妻探花", "探花精選", "mmmn753", "歌廳探花陳先生", "小馬尋花", "jimmybiiig",
    "91天堂原創", "文軒探花", "小飛探花", "偉哥尋歡", "大熊探花", "91Dr哥", "91約妹達人", "秀人網模特",
]

CATEGORY_SET = set(CATEGORIES)

CARD_RE = re.compile(r'<a[^>]*href="/v/([a-zA-Z0-9_\-]+)"[^>]*>([\s\S]*?)</a>')
IMG_RE = re.compile(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"')
QUALITY_RE = re.compile(r'bg-yellow-500[^>]*>([^<]+)<')
DURATION_RE = re.compile(r'bg-gray-500[^>]*>([^<]+)<')
PLAY_URL_RE = re.compile(r"video:\s*\{\s*url:\s*'([^']+)'")
PLAY_PIC_RE = re.compile(r"pic:\s*'([^']+)'")
HIDDEN_RE = re.compile(r'<div class="hidden">([^<]*)</div>')


def _text(raw):
    if not raw:
        return ""
    text = re.sub(r"<[^>]*>", " ", str(raw))
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _is_clean(text):
    if not text:
        return False
    return "导演" not in text and "導演" not in text


def _parse_duration(raw):
    s = str(raw or "").strip()
    mh = re.match(r"(\d+)小時(\d+)分(\d+)秒", s)
    if mh:
        total = int(mh.group(1)) * 60 + int(mh.group(2))
        ss = mh.group(3).zfill(2)
        return "%d:%s" % (total, ss)
    m = re.match(r"(\d+)分(\d+)秒", s)
    if m:
        return "%s:%s" % (m.group(1), m.group(2).zfill(2))
    m2 = re.match(r"(\d+)秒", s)
    if m2:
        return "00:" + m2.group(1).zfill(2)
    m3 = re.match(r"(\d+):(\d+)", s)
    if m3:
        return "%s:%s" % (m3.group(1), m3.group(2))
    return "HD"


def _clean_ep_name(text):
    return _text(text).replace("$", "＄").replace("#", "＃")


def _unescape_url(s):
    return str(s).replace("\\/", "/") if s else ""


def _abs_url(url, host=DEFAULT_HOST):
    u = (url or "").strip()
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return host.rstrip("/") + u
    return u


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.session.verify = False
        self.host = DEFAULT_HOST
        self.token = ""

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self.token = ""
        ext = extend
        if isinstance(ext, str) and ext.strip():
            ext_s = ext.strip()
            if ext_s.startswith("http"):
                self.host = ext_s.rstrip("/")
                return None
            try:
                ext = json.loads(ext_s)
            except Exception:
                ext = {}
        if isinstance(ext, dict):
            h = ext.get("host") or ext.get("domain") or ""
            if isinstance(h, str) and h.startswith("http"):
                self.host = h.rstrip("/")
            self.token = str(ext.get("token") or "").strip()
        return None

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        u = url.lower().split("?")[0]
        return u.endswith((".m3u8", ".mp4", ".mkv", ".ts", ".flv", ".avi", ".mov", ".webm"))

    def manualVideoCheck(self):
        return False

    def _pic(self, url):
        abs_u = _abs_url(url, self.host)
        if not abs_u:
            return ""
        ref = self.host + "/"
        return "%s@Referer=%s&User-Agent=%s" % (
            abs_u,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(USER_AGENT, safe=""),
        )

    def _fetch(self, target_url, referer="", headers_custom=None, data=None):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", "final_url": ""}
        fetch_url = _abs_url(target_url, self.host)
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": referer if referer else (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if self.token:
            headers["Authorization"] = self.token
        if headers_custom:
            headers.update(headers_custom)
        last_err = ""
        for attempt in range(2):
            try:
                if data is not None:
                    resp = self.session.post(fetch_url, data=data, headers=headers, timeout=TIMEOUT_SEC, allow_redirects=True)
                else:
                    resp = self.session.get(fetch_url, headers=headers, timeout=TIMEOUT_SEC, allow_redirects=True)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": fetch_url}
            code = resp.status_code
            raw = resp.content or b""
            if not 200 <= code < 300:
                if code in RETRY_CODES and attempt == 0:
                    continue
                text = raw.decode("utf-8", errors="ignore")
                return {"code": code, "text": text, "bytes": b"", "err": "HTTP %s" % code, "final_url": resp.url}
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
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {"code": code, "text": text, "bytes": raw, "err": "", "final_url": resp.url}
        return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": fetch_url}

    def _parse_cards(self, html_text):
        items = []
        seen = set()
        if not html_text:
            return items
        for m in CARD_RE.finditer(html_text):
            vid = m.group(1)
            block = m.group(2) or ""
            if not vid or vid in seen:
                continue
            im = IMG_RE.search(block)
            if not im or not im.group(1):
                continue
            seen.add(vid)
            cover = _abs_url(im.group(1).strip(), self.host)
            title = _text(im.group(2) or "") or "肉视频"
            quality = ""
            qm = QUALITY_RE.search(block)
            if qm and qm.group(1):
                quality = qm.group(1).strip()
            dur = _parse_duration("")
            dm = DURATION_RE.search(block)
            if dm and dm.group(1):
                dur = _parse_duration(dm.group(1))
            remarks = "蝴蝶影视"
            if quality:
                remarks += " | " + quality
            if dur and dur != "HD":
                remarks += " | " + dur
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._pic(cover),
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": ASPECT},
            })
        return items

    def _parse_related(self, html_text, self_vid):
        related = []
        seen = set()
        if not html_text:
            return related
        for m in CARD_RE.finditer(html_text):
            vid = m.group(1)
            block = m.group(2) or ""
            if not vid or vid in seen or vid == self_vid:
                continue
            if IMG_RE.search(block):
                continue
            title = _text(block)
            if not title:
                continue
            seen.add(vid)
            related.append((vid, title))
        return related

    def _extract_play(self, html_text):
        if not html_text:
            return None
        m = PLAY_URL_RE.search(html_text)
        if not m or not m.group(1):
            return None
        pm = PLAY_PIC_RE.search(html_text)
        return {
            "url": _unescape_url(m.group(1)),
            "pic": _unescape_url(pm.group(1)) if pm and pm.group(1) else "",
        }

    def _page_no(self, pg):
        try:
            pg = int(pg)
        except (TypeError, ValueError):
            pg = 1
        return pg if pg >= 1 else 1

    def homeContent(self, filter=False):
        return {"class": [{"type_id": tag, "type_name": tag} for tag in CATEGORIES]}

    def homeVideoContent(self):
        res = self._fetch(self.host + "/home")
        if res.get("code") != 200 or not res.get("text"):
            return {"list": []}
        return {"list": self._parse_cards(res.get("text", ""))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = self._page_no(pg)
        slug = str(tid or "").strip()
        if slug not in CATEGORY_SET:
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        url = "%s/t/%s?page=%d" % (self.host, urllib.parse.quote(slug, safe=""), pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        items = self._parse_cards(res.get("text", ""))
        if not items:
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        pagecount = pg + 1 if len(items) >= PAGE_SIZE else pg
        total = (pagecount - 1) * PAGE_SIZE + len(items) if pg >= pagecount else 0
        return {"list": items, "page": pg, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_no(pg)
        if not key or not str(key).strip():
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        q = urllib.parse.quote(str(key).strip(), safe="")
        url = "%s/search?q=%s&page=%d" % (self.host, q, pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        items = self._parse_cards(res.get("text", ""))
        if not items:
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        pagecount = pg + 1 if len(items) >= PAGE_SIZE else pg
        total = (pagecount - 1) * PAGE_SIZE + len(items) if pg >= pagecount else 0
        return {"list": items, "page": pg, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _parse_detail(self, html_text, vid):
        play = self._extract_play(html_text)
        if not play or not play.get("url"):
            return None
        hidden = [_text(hm.group(1)) for hm in HIDDEN_RE.finditer(html_text) if _text(hm.group(1))]
        title = hidden[0] if hidden else "肉视频"
        genres = []
        if len(hidden) > 1:
            for part in hidden[1].split(","):
                gv = _text(part)
                if gv and gv not in genres:
                    genres.append(gv)
        related = self._parse_related(html_text, vid)
        poster = _abs_url(play.get("pic") or "", self.host)
        lines = ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.host, BAR28]
        fb = []
        if _is_clean(title):
            fb.append("标题：" + title)
        clean_genres = [g for g in genres if _is_clean(g)]
        if clean_genres:
            fb.append("分类：" + "、".join(clean_genres))
        fb.append("片源：蝴蝶专线")
        fb.append("编号：" + vid)
        clean_rel = [(rv, rt) for rv, rt in related if _is_clean(rt)]
        if clean_rel:
            fb.append("相关推荐：")
            for i, (_rv, rt) in enumerate(clean_rel[:6]):
                fb.append("%d. %s" % (i + 1, rt))
        content = "\n".join(lines) + "\n" + "\n".join(fb)
        froms = ["蝴蝶专线"]
        urls = ["正片$" + self.host + "/v/" + vid]
        if related:
            froms.append("相关推荐")
            urls.append("#".join("%s$rel:%s" % (_clean_ep_name(rt), rv) for rv, rt in related))
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "🦋 TG群: @tvshare23",
            "vod_director": "🦋 蝴蝶影视",
            "vod_remarks": "蝴蝶影视",
            "vod_content": content,
            "type_name": genres[0] if genres else "",
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid or "/" in vid or any(c.isspace() for c in vid):
            raise ValueError("影片编号无效")
        url = "%s/v/%s" % (self.host, urllib.parse.quote(vid, safe=""))
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        vod = self._parse_detail(res.get("text", ""), vid)
        if vod is None:
            raise ValueError("详情解析失败")
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {"list": [], "msg": str(e) or "详情加载失败"}
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "详情加载失败"}
            responses.append(response)
        merged = [item for response in responses for item in response["list"]]
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _resolve_detail(self, target_url):
        res = self._fetch(target_url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        play = self._extract_play(res.get("text", ""))
        if not play or not play.get("url"):
            raise ValueError("无播放源")
        return play["url"]

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        if not id or not isinstance(id, str):
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        value = id.strip()
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            value = "%s/v/%s" % (self.host, urllib.parse.quote(vid, safe=""))
        if not value.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        if ".m3u8" in value.lower():
            return {
                "parse": 0,
                "url": value,
                "header": {"User-Agent": USER_AGENT, "Referer": self.host + "/", "Origin": self.host},
            }
        try:
            play_url = self._resolve_detail(value)
        except ValueError as e:
            return {"parse": 0, "url": "", "msg": str(e)}
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放解析失败"}
        result = {
            "parse": 0,
            "url": play_url,
            "header": {"User-Agent": USER_AGENT, "Referer": value, "Origin": self.host},
        }
        low = play_url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None
