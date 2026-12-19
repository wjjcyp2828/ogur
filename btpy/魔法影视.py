import json
import re
import time
import urllib.parse
from urllib.parse import quote, urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_SEC = 8
PAGE_SIZE = 20
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)|解析汇聚")


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return ("%s | %s" % (brand, clean_meta)) if clean_meta else brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "魔法影视"
        self.siteUrl = "http://l98.cn"
        self.cmsApi = "https://api.wsyzy.net/api.php/provide/vod"
        self.mfSalt = "mfys-api-guard-v1"
        self.mfClient = "web"
        self.referer = "http://l98.cn/"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        self.options = {}
        self._session = requests.Session()
        self.classes = [
            ("6,7,8,9,10,11,12", "电影"),
            ("13,14,15,16,17,18,23", "电视剧"),
            ("25,26,27,28", "综艺"),
            ("29,30,31,44,45", "动漫"),
            ("39", "动画片"),
            ("54,64,65,66,67,68,69,73", "短剧"),
            ("62", "4K电影"),
            ("70", "邵氏电影"),
            ("71", "Netflix电影"),
            ("72", "Netflix剧集"),
        ]
        self.searchSources = [
            "tvbox-py://source-616fbcbf9e",
            "tvbox-py://wencai",
            "tvbox-py://source-4eb17c91b4",
            "tvbox-py://source-0ad659640c",
            "tvbox-py://source-cb4888cc81",
            "tvbox-py://source-90e25e2716",
        ]
        self.adRe = re.compile(r"(访问新站|请访问|新站|广告|公告)")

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
        return urlsplit(str(url or "")).path.lower().endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _fetch(self, url, headers=None, data=None):
        h = {"User-Agent": self._ua}
        if headers:
            h.update(headers)
        try:
            if data is not None:
                body = bytes(data) if isinstance(data, (list, bytearray)) else data
                resp = self._session.post(url, headers=h, data=body, timeout=TIMEOUT_SEC, verify=False)
            else:
                resp = self._session.get(url, headers=h, timeout=TIMEOUT_SEC, verify=False)
            if resp.status_code != 200:
                return ""
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text or ""
        except Exception:
            return ""

    def _fetch_json(self, url, headers=None, data=None):
        for _ in range(2):
            text = self._fetch(url, headers=headers, data=data)
            if text:
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                except Exception:
                    pass
        return {}

    def _mf_sign(self, method, path, ts):
        s = f"{self.mfSalt}|{str(method).upper()}|{path}|{ts}"
        h = 0x811C9DC5
        for ch in s:
            h = ((h ^ ord(ch)) * 16777619) & 4294967295
        if h == 0:
            return "0"
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"
        out = ""
        while h > 0:
            out = digits[h % 36] + out
            h //= 36
        return out

    def _api_signed(self, method, path_qs, body_obj=None):
        qpos = path_qs.find("?")
        pathname = path_qs[:qpos] if qpos >= 0 else path_qs
        ts = int(time.time() * 1000)
        headers = {
            "User-Agent": self._ua,
            "Referer": self.referer,
            "Accept": "application/json, text/plain, */*",
            "X-MF-TS": str(ts),
            "X-MF-Sign": self._mf_sign(method, pathname, ts),
            "X-MF-Client": self.mfClient,
        }
        if method == "GET":
            return self._fetch_json(self.siteUrl + path_qs, headers=headers)
        headers["Content-Type"] = "application/json"
        return self._fetch_json(self.siteUrl + path_qs, headers=headers, data=json.dumps(body_obj or {}).encode("utf-8"))

    def _cms_query(self, params):
        return self._fetch_json(self.cmsApi + "/?" + urllib.parse.urlencode(params, quote_via=quote), headers={"Referer": self.referer})

    def _pic_fix(self, u):
        s = str(u or "")
        return ("https:" + s) if s.startswith("//") else s

    def _card(self, v, api, ratio):
        if not isinstance(v, dict):
            return None
        vid = str(v.get("vod_id")) if v.get("vod_id") is not None else ""
        title = str(v.get("vod_name") or "")
        if not vid or not title:
            return None
        return {"vod_id": f"{api}|{vid}" if api else vid, "vod_name": title, "vod_pic": self._pic_fix(v.get("vod_pic") or ""), "vod_remarks": format_remarks(self.brandName, v.get("vod_remarks") or ""), "style": {"type": "rect", "ratio": ratio}}

    def _cards(self, data, api, ratio):
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            return []
        return [c for row in data["list"] for c in (self._card(row, api, ratio),) if c]

    def homeContent(self, filter):
        return {"class": [{"type_id": cid, "type_name": name} for cid, name in self.classes]}

    def homeVideoContent(self):
        return {"list": self._cards(self._cms_query({"ac": "detail", "pg": 1}), "", 0.7)}

    def _page_num(self, pg):
        try:
            page = int(pg)
            return page if page >= 1 else 1
        except Exception:
            return 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _listing(self, data, page, api, ratio):
        cards = self._cards(data, api, ratio)
        if not cards:
            return self._empty(page)
        try:
            pagecount = max(page, int(data.get("pagecount") or 0))
        except Exception:
            pagecount = page
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        return self._listing(self._cms_query({"ac": "detail", "t": str(tid or ""), "pg": page}), page, "", 0.7)

    def _search_one(self, api, kw, page):
        for _ in range(2):
            j = self._api_signed("POST", "/api/search", {"api": api, "keyword": kw, "page": page})
            data = j.get("data") if isinstance(j, dict) else None
            if isinstance(data, list) and data:
                return data
        return []

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        kw = str(key or "").strip()
        if not kw:
            return self._empty(page)
        seen, merged = set(), []
        for api in self.searchSources:
            for v in self._search_one(api, kw, page):
                if not isinstance(v, dict):
                    continue
                name = str(v.get("vod_name") or "").strip()
                raw_vid = str(v.get("vod_id")) if v.get("vod_id") is not None else ""
                if not raw_vid or not name or kw not in name or self.adRe.search(name):
                    continue
                dedupe = name + "|" + raw_vid.split("|")[-1]
                if dedupe not in seen:
                    seen.add(dedupe)
                    merged.append((0 if name == kw else 1, v, api))
        merged.sort(key=lambda x: x[0])
        items = [c for _, v, api in merged for c in (self._card(v, api, 0.71),) if c]
        return {"list": items, "page": page, "pagecount": page + 1, "limit": PAGE_SIZE, "total": 0} if items else self._empty(page)

    def _strip_html(self, text):
        t = re.sub(r"<[^>]+>", "", str(text or ""))
        for k, v in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"')):
            t = t.replace(k, v)
        return t.strip()

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _summary_field(self, value):
        return re.sub(r"\s+", " ", str(value or "")).strip().replace("导演", "导·演")

    def _clean_intro(self, raw):
        lines = [re.sub(r"\s+", " ", l).strip() for l in str(raw or "").splitlines() if re.sub(r"\s+", " ", l).strip() and "导演" not in l and not COUNT_RE.search(l)]
        body = re.sub(r"\s+", " ", " ".join(lines)).strip()
        return "" if (not body or "导演" in body or COUNT_RE.search(body)) else body

    def _structured_body(self, parts):
        body = " · ".join(self._summary_field(p) for p in parts if self._summary_field(p))
        while body and ("导演" in body or COUNT_RE.search(body)):
            segs = body.split(" · ")
            kept = [s for s in segs if "导演" not in s and not COUNT_RE.search(s)]
            if len(kept) == len(segs):
                break
            body = " · ".join(kept)
        return "" if ("导演" in body or COUNT_RE.search(body)) else body

    def _content(self, intro_raw, parts):
        body = self._clean_intro(intro_raw) or self._structured_body(parts)
        return "\n".join(self._brand_block() + ([body] if body else []))

    def _detail(self, video_id):
        raw = str(video_id or "").strip()
        if not raw:
            raise ValueError("未找到该视频")
        api, vid = (raw.split("|", 1) if "|" in raw else ("", raw))
        v = None
        if api:
            last_msg = ""
            for _ in range(2):
                if v:
                    break
                j = self._api_signed("POST", "/api/detail", {"api": api, "ids": vid})
                d = j.get("data") if isinstance(j, dict) else None
                if isinstance(d, dict) and d.get("vod_name"):
                    v = d
                elif isinstance(j, dict) and j.get("message"):
                    last_msg = str(j.get("message"))
            if not v:
                raise RuntimeError("魔法影视签名详情接口异常：%s" % (last_msg[:120] if last_msg else "无数据"))
        else:
            data = self._cms_query({"ac": "detail", "ids": vid})
            lst = data.get("list") if isinstance(data, dict) else None
            if not isinstance(lst, list):
                raise RuntimeError("魔法影视 CMS 详情接口异常")
            if not lst:
                raise ValueError("未找到该视频")
            v = lst[0]
        if not str(v.get("vod_name") or ""):
            raise RuntimeError("魔法影视详情无标题，接口异常")
        is4k = (not api) and str(v.get("type_id") or "") == "62"
        froms = str(v.get("vod_play_from") or "").split("$$$")
        groups = str(v.get("vod_play_url") or "").split("$$$")
        play_from, play_url = [], []
        for si, group in enumerate(groups):
            if not group:
                continue
            sname = froms[si] if si < len(froms) and froms[si] else f"线路{si + 1}"
            parts = []
            for ei, seg in enumerate(group.split("#")):
                if not seg:
                    continue
                ename, eurl = (seg.split("$", 1) if "$" in seg else (str(ei + 1), seg))
                if eurl:
                    ename = ename.replace("$", "").replace("#", "").strip() or str(ei + 1)
                    parts.append(f"{ename}${json.dumps({'u': eurl, 'k4': 1 if is4k else 0}, separators=(',', ':'))}")
            if parts:
                play_from.append(sname)
                play_url.append("#".join(parts))
        if not play_from:
            raise RuntimeError("魔法影视详情无播放线路，接口异常")
        syn = self._strip_html(v.get("vod_blurb") or v.get("vod_content") or "")
        cls = str(v.get("type_name") or v.get("vod_class") or "")
        parts = [f"标题：{v.get('vod_name') or ''}"] + ([f"分类：{cls}"] if cls else []) + ([f"片源：{' / '.join(f for f in froms if f)}"] if any(froms) else []) + [f"编号：{vid}"]
        poster = self._pic_fix(v.get("vod_pic") or "")
        vod = {
            "vod_id": raw, "vod_name": str(v.get("vod_name") or ""), "vod_pic": poster, "vod_bg": poster,
            "vod_background": poster, "vod_banner": poster, "vod_year": str(v.get("vod_year") or ""),
            "vod_actor": self.brandActor, "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, v.get("vod_remarks") or ""),
            "vod_content": self._content(syn, parts), "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url), "type_name": cls,
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        result = dict(responses[0])
        result["list"] = [item for r in responses for item in r.get("list", [])]
        return result

    def _probe_head(self, url):
        headers = {"User-Agent": self._ua, "Referer": self.referer, "Accept-Encoding": "identity", "Range": "bytes=0-65535"}
        try:
            resp = self._session.get(url, headers=headers, timeout=TIMEOUT_SEC, verify=False, stream=True)
            if resp.status_code not in (200, 206):
                resp.close()
                return b""
            data = resp.raw.read(65536)
            resp.close()
            return data or b""
        except Exception:
            return b""

    def _play_result(self, url, headers, proven_mp4=False):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not proven_mp4 and not path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".avi", ".mov", ".m4v", ".mpd")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        text = str(id or "")
        url = text
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    url = str(parsed.get("u") or "")
            except Exception:
                url = text
        else:
            di = url.find("$")
            if di >= 0 and "://" not in url[:di]:
                url = url[di + 1:]
        full = (self.siteUrl + url) if url.startswith("/") else url
        headers = {"User-Agent": self._ua, "Referer": self.referer}
        if not full.startswith("http"):
            return {"parse": 0, "url": full, "header": headers, "msg": "播放地址无效"}
        path = urlsplit(full).path.lower()
        if path.endswith(".m3u8") or re.search(r"\.(mp4|flv|mkv|avi|ts|mov|m4v)$", path):
            return self._play_result(full, headers)
        head = self._probe_head(full)
        if head:
            stripped = head.decode("utf-8", errors="ignore").lstrip()
            if stripped.startswith("#EXTM3U"):
                for line in stripped.split("\n"):
                    t = line.strip()
                    if t and not t.startswith("#"):
                        return self._play_result(full, headers) if (t.startswith("http") or t.startswith("/")) else {"parse": 0, "url": "", "header": headers, "msg": "播放列表分片为相对地址，无法直连"}
                return {"parse": 0, "url": "", "header": headers, "msg": "播放列表为空"}
            if b"ftyp" in head[:32]:
                token = full.rstrip("/").split("/")[-1]
                j = self._api_signed("GET", "/api/tvbox/resolve/" + token, None)
                real = str(j.get("url") or "") if isinstance(j, dict) else ""
                if real:
                    return self._play_result((self.siteUrl + real) if real.startswith("/") else real, headers)
                return self._play_result(full, headers, proven_mp4=True)
        return self._play_result(full, headers)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
