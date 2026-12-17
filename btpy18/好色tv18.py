# 好色TV 標準版爬虫（requests.Session()）
import base64
import gzip
import html
import json
import re
import urllib.parse
import zlib
import requests

from base.spider import Spider

BRAND = "蝴蝶影视"
TG = "🦋 TG群: @tvshare23"
DIRECTOR = "🦋 蝴蝶影视"
PLAY_FROM = "蝴蝶专线"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_SEC = 8
RECT = 0.56
TARGET_SITE_NAME = "好色TV"
NAV_URLS = [
    "https://x99dh.net",
    "https://x99dh.lat",
]
DEFAULT_HOST = "https://pb365.top"
ENTRY_PATH = "/enter"

CLASSES = [
    ("list", "最新"),
    ("top7_list", "周榜"),
    ("top_list", "月榜"),
    ("5min_list", "5分钟"),
    ("long_list", "10分钟"),
]

CARD_RE = re.compile(r'<div[^>]*class=["\'][^"\']*col-(?:xs|md)-\d+[^"\']*["\'][^>]*>([\s\S]*?</div>\s*</div>\s*</div>)', re.I)
HREF_RE = re.compile(r'href=["\'](?:https?://[^/]+)?(/video-\d+\.htm|video-\d+\.htm)["\']', re.I)
TITLE_ATTR_RE = re.compile(r'title=["\']([^"\']+)["\']', re.I)
TITLE_DIV_RE = re.compile(r'<div[^>]*class=["\'][^"\']*title[^"\']*["\'][^>]*>[\s\S]*?<a[^>]*>(.*?)</a>', re.I)
BG_IMG_RE = re.compile(r'background-image:\s*url\(["\']?([^"\'\)]+)["\']?\)', re.I)
IMG_SRC_RE = re.compile(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', re.I)
DURATION_RE = re.compile(r'<var[^>]*class=["\'][^"\']*duration[^"\']*["\'][^>]*>(.*?)</var>', re.I | re.S)
TAG_RE = re.compile(r'<[^>]+>')
VID_RE = re.compile(r'video-(\d+)\.htm')
PAGE_TITLE_RE = re.compile(r'<title>(.*?)</title>', re.I | re.S)
POSTER_ATTR_RE = re.compile(r'poster=["\']([^"\']+)["\']', re.I)
POSTER_URL_RE = re.compile(r'poster_url=([^&"\'\s]+)', re.I)
OG_IMAGE_RE = re.compile(r'property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']', re.I)
DESC_RE = re.compile(r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']+)["\']', re.I)
VIDEO_URL_RE = re.compile(r'[?&]video_url=([^&"\'\s]+)', re.I)
M3U8_RE = re.compile(r'["\'](https?:[^"\']+\.m3u8[^"\']*)["\']', re.I)
B64_RE = re.compile(r'["\']([A-Za-z0-9+/=]{100,})["\']')


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "").strip()).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.session.verify = False
        self.targetSiteName = TARGET_SITE_NAME
        self.navUrls = list(NAV_URLS)
        self.defaultHost = DEFAULT_HOST
        self.siteUrl = self.defaultHost
        self.customHost = ""
        self.token = ""
        self.entryPath = ENTRY_PATH
        self._ua = UA
        self._cached_host = ""
        self.options = {}

    def init(self, extend=""):
        self.options = {}
        self.customHost = ""
        self.token = ""
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            s = str(extend).strip()
            if s.startswith("http"):
                self.customHost = s.rstrip("/")
            else:
                try:
                    parsed = json.loads(s)
                    if isinstance(parsed, dict):
                        self.options = parsed
                except Exception:
                    self.options = {}
        if isinstance(self.options, dict):
            h = str(self.options.get("host") or "").strip().rstrip("/")
            if h.startswith("http"):
                self.customHost = h
            self.token = str(self.options.get("token") or "").strip()
        if self.customHost:
            self.siteUrl = self.customHost
        else:
            self._refresh_site_url_from_nav()
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self.session.close()
        except Exception:
            pass

    def _decompress(self, raw, enc=""):
        if not raw:
            return b""
        enc = str(enc or "").lower()
        if raw.startswith(b"\x1f\x8b") or "gzip" in enc:
            try:
                return gzip.decompress(raw)
            except Exception:
                pass
        elif "deflate" in enc:
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return raw

    def _decode_text(self, raw, enc=""):
        decomp = self._decompress(raw, enc)
        try:
            return decomp.decode("utf-8")
        except Exception:
            return decomp.decode("latin1", errors="ignore")

    def _req_get(self, url, headers):
        resp = self.session.get(url, headers=headers, timeout=TIMEOUT_SEC, allow_redirects=True)
        raw = resp.content or b""
        enc = resp.headers.get("Content-Encoding", "")
        return resp.status_code, self._decode_text(raw, enc), resp.url

    def _refresh_site_url_from_nav(self):
        if self.customHost:
            self.siteUrl = self.customHost
            return True
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        if self.token:
            headers["Authorization"] = self.token
        for nav in self.navUrls:
            try:
                code, html_text, _ = self._req_get(nav, headers)
            except Exception:
                continue
            if code < 200 or code >= 400 or not html_text:
                continue
            for b in B64_RE.findall(html_text):
                try:
                    dec = base64.b64decode(b).decode("utf-8", errors="ignore")
                    unq = urllib.parse.unquote(dec)
                    if "[" in unq and "{" in unq and (self.targetSiteName in unq or "好色" in unq):
                        site_list = json.loads(unq)
                        if isinstance(site_list, list):
                            for item in site_list:
                                item_name = str(item.get("name", "")).strip()
                                if item_name == self.targetSiteName or "好色" in item_name:
                                    direct_target_url = str(item.get("url", "")).strip()
                                    if direct_target_url:
                                        parsed = urllib.parse.urlparse(direct_target_url)
                                        base_host = "%s://%s" % (parsed.scheme, parsed.netloc)
                                        self.siteUrl = base_host
                                        self._cached_host = base_host
                                        return True
                except Exception:
                    continue
        if self._cached_host and self._cached_host.startswith("http"):
            self.siteUrl = self._cached_host.strip().rstrip("/")
            return True
        self.siteUrl = self.defaultHost
        return False

    def _fetch(self, target_url, referer="", check_host=True):
        if not target_url:
            return {"code": 0, "text": "", "err": "", "final_url": ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + self.entryPath),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if self.token:
            headers["Authorization"] = self.token
        last_err = ""
        for attempt in range(2):
            try:
                code, text, final_url = self._req_get(target_url, headers)
            except Exception as e:
                last_err = str(e)
                if check_host and not self.customHost and attempt == 0:
                    old_host = urllib.parse.urlparse(self.siteUrl).netloc
                    self._cached_host = ""
                    if self._refresh_site_url_from_nav():
                        new_host = urllib.parse.urlparse(self.siteUrl).netloc
                        target_url = target_url.replace(old_host, new_host)
                        continue
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "err": last_err, "final_url": target_url}
            if code in (404, 451, 500, 502, 503) and check_host and not self.customHost and attempt == 0:
                old_host = urllib.parse.urlparse(self.siteUrl).netloc
                self._cached_host = ""
                if self._refresh_site_url_from_nav():
                    new_host = urllib.parse.urlparse(self.siteUrl).netloc
                    target_url = target_url.replace(old_host, new_host)
                    continue
            if code in (451, 403, 429) and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            err = "" if 200 <= code < 300 else ("HTTP %s" % code)
            return {"code": code, "text": text, "err": err, "final_url": final_url}
        return {"code": -1, "text": "", "err": last_err, "final_url": target_url}

    def _poster_url(self, raw_pic):
        pic = str(raw_pic or "").strip()
        if not pic:
            return ""
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = self.siteUrl + pic
        ref = self.siteUrl + "/"
        return "%s@Referer=%s&User-Agent=%s" % (
            pic,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(self._ua, safe=""),
        )

    def _parse_cards(self, html_text):
        vod_list = []
        card_blocks = CARD_RE.findall(html_text or "")
        seen_ids = set()
        for inner_html in card_blocks:
            m_href = HREF_RE.search(inner_html)
            if not m_href:
                continue
            href = m_href.group(1)
            if not href.startswith("/"):
                href = "/" + href
            v_id_match = VID_RE.search(href)
            vod_id = v_id_match.group(1) if v_id_match else href
            if vod_id in seen_ids:
                continue
            seen_ids.add(vod_id)
            t_match = TITLE_ATTR_RE.search(inner_html) or TITLE_DIV_RE.search(inner_html)
            raw_title = ""
            if t_match:
                raw_title = html.unescape(TAG_RE.sub("", t_match.group(1)).strip())
            img_match = BG_IMG_RE.search(inner_html) or IMG_SRC_RE.search(inner_html)
            vod_pic = self._poster_url(img_match.group(1) if img_match else "")
            duration_match = DURATION_RE.search(inner_html)
            raw_duration = TAG_RE.sub("", duration_match.group(1)).strip() if duration_match else ""
            if raw_title:
                vod_list.append({
                    "vod_id": href,
                    "vod_name": raw_title,
                    "vod_pic": vod_pic,
                    "vod_actor": TG,
                    "vod_remarks": format_remarks(BRAND, raw_duration),
                    "style": {"type": "rect", "ratio": RECT},
                })
        return vod_list

    def _related_names(self, html_text, self_vid):
        names = []
        seen = set()
        for inner_html in CARD_RE.findall(html_text or ""):
            m_href = HREF_RE.search(inner_html)
            if not m_href:
                continue
            href = m_href.group(1)
            v_id_match = VID_RE.search(href)
            vid = v_id_match.group(1) if v_id_match else ""
            if not vid or vid == self_vid or vid in seen:
                continue
            t_match = TITLE_ATTR_RE.search(inner_html) or TITLE_DIV_RE.search(inner_html)
            if not t_match:
                continue
            title = html.unescape(TAG_RE.sub("", t_match.group(1)).strip())
            if not title:
                continue
            seen.add(vid)
            names.append(title)
            if len(names) >= 6:
                break
        return names

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name in CLASSES]
        result = {"class": classes}
        if filter:
            filters = {}
            for tid, _name in CLASSES:
                filters[tid] = [
                    {
                        "key": "sort",
                        "name": "排序",
                        "init": "",
                        "value": [
                            {"n": "全部/默认", "v": ""},
                            {"n": "最新", "v": "new"},
                            {"n": "最热", "v": "hot"},
                        ],
                    }
                ]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        sort_val = extend.get("sort", "") if isinstance(extend, dict) else ""
        if sort_val:
            req_path = "/%s-%d.htm?sort=%s" % (tid, page, sort_val)
        else:
            req_path = "/%s-%d.htm" % (tid, page)
        res = self._fetch(req_path)
        html_text = res.get("text", "")
        vod_list = self._parse_cards(html_text)
        page_count = page
        max_page_matches = re.findall(r'%s-(\d+)\.htm' % tid, html_text)
        if max_page_matches:
            found_pages = [int(p) for p in max_page_matches]
            page_count = max(max(found_pages), page + 1)
        elif len(vod_list) >= 12:
            page_count = page + 1
        return {
            "list": vod_list,
            "page": page,
            "pagecount": page_count,
            "limit": len(vod_list) if vod_list else 20,
            "total": 0,
        }

    def _detail(self, video_id):
        vod_id = str(video_id)
        target_path = vod_id.strip() if vod_id.startswith("/") else ("/video-%s.htm" % vod_id)
        res = self._fetch(target_path)
        code = res.get("code", 0)
        html_text = res.get("text", "")
        if not 200 <= code < 300 or not html_text:
            return {"list": [], "msg": "找不到该影片"}
        title_m = PAGE_TITLE_RE.search(html_text)
        vod_name = html.unescape(title_m.group(1).split("-")[0].strip()) if title_m else "正片"
        pic_m = POSTER_ATTR_RE.search(html_text)
        vod_pic = pic_m.group(1).strip() if pic_m else ""
        if not vod_pic:
            poster_url_m = POSTER_URL_RE.search(html_text)
            if poster_url_m:
                vod_pic = urllib.parse.unquote(poster_url_m.group(1)).strip()
        if not vod_pic:
            pic_m = OG_IMAGE_RE.search(html_text)
            vod_pic = pic_m.group(1).strip() if pic_m else ""
        if not vod_pic:
            return {"list": [], "msg": "找不到该影片"}
        vod_pic = self._poster_url(vod_pic)
        desc_m = DESC_RE.search(html_text)
        raw_desc = html.unescape(desc_m.group(1).strip()) if desc_m else ""
        vid_match = VID_RE.search(target_path)
        vid = vid_match.group(1) if vid_match else vod_id
        brand_lines = [
            "🦋 蝴蝶影视官方交流群：@tvshare23",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        if raw_desc:
            vod_content = "\n".join(brand_lines) + "\n" + raw_desc
        else:
            related = self._related_names(html_text, vid)
            content_lines = [
                "标题：" + vod_name,
                "分类：成人视频",
                "片源：" + PLAY_FROM,
                "编号：" + vid,
                "相关推荐：" + "、".join(related),
            ]
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(content_lines)
        vod = {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "type_name": "成人视频",
            "vod_year": "2026",
            "vod_area": "国产",
            "vod_actor": TG,
            "vod_director": DIRECTOR,
            "vod_remarks": format_remarks(BRAND, "成人视频"),
            "vod_content": vod_content,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "正片$%s" % target_path,
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "找不到该影片"}
        merged = [item for response in responses for item in response["list"]]
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        target_path = str(id or "").strip()
        if not target_path:
            return {"parse": 0, "msg": "缺少播放标识"}
        res = self._fetch(target_path)
        html_text = res.get("text", "")
        play_stream_url = ""
        m_vurl = VIDEO_URL_RE.search(html_text)
        if m_vurl:
            play_stream_url = urllib.parse.unquote(m_vurl.group(1))
        if not play_stream_url:
            all_m3u8 = M3U8_RE.findall(html_text)
            for u in all_m3u8:
                if "video_url=" in u:
                    sub_m = VIDEO_URL_RE.search(u)
                    if sub_m:
                        play_stream_url = urllib.parse.unquote(sub_m.group(1))
                        break
                elif "/jmpres/" in u:
                    play_stream_url = u
                    break
            if not play_stream_url and all_m3u8:
                play_stream_url = all_m3u8[0]
        if not play_stream_url:
            return {"parse": 0, "msg": "未找到播放地址"}
        result = {
            "parse": 0,
            "playUrl": "",
            "url": play_stream_url,
            "header": {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/",
            },
        }
        if ".m3u8" not in play_stream_url.lower():
            result["format"] = "hls"
        return result

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if not key or not str(key).strip():
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        encoded_key = urllib.parse.quote(str(key).strip())
        req_path = "/search.htm?keyword=%s&page=%d" % (encoded_key, page)
        res = self._fetch(req_path)
        html_text = res.get("text", "")
        vod_list = self._parse_cards(html_text)
        return {
            "list": vod_list,
            "page": page,
            "pagecount": page + 1 if len(vod_list) >= 12 else page,
            "limit": len(vod_list) if vod_list else 20,
            "total": 0,
        }

    def action(self, action):
        if action == "toast":
            return {"msg": "当前有效发布域: %s" % self.siteUrl}
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured", {}]
