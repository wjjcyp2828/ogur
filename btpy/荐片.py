# 荐片 FongMi 爬虫 v1.1.0（Kavi，2026-12-03） - requests.Session 原生改写版
import gzip
import json
import re
import time
import urllib.parse
import zlib
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOST = "https://api.ztcgi.com"
FALLBACK_IMG_HOST = "https://img.jianpian.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 8000
CRUMB_PAGE_SIZE = 15
SEARCH_PAGE_SIZE = 20
BRAND_NAME = "蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
PLAY_FROM = "蝴蝶专线"
DEAD_HOSTS = ["mv.gzlcl.com"]

CATE_OPTIONS = [
    {"value": "1", "name": "剧情"},
    {"value": "2", "name": "爱情"},
    {"value": "3", "name": "动画"},
    {"value": "4", "name": "喜剧"},
    {"value": "5", "name": "战争"},
    {"value": "6", "name": "歌舞"},
    {"value": "7", "name": "古装"},
    {"value": "8", "name": "奇幻"},
    {"value": "9", "name": "冒险"},
    {"value": "10", "name": "动作"},
    {"value": "11", "name": "科幻"},
    {"value": "12", "name": "悬疑"},
    {"value": "13", "name": "犯罪"},
    {"value": "14", "name": "家庭"},
    {"value": "15", "name": "传记"},
    {"value": "16", "name": "运动"},
    {"value": "18", "name": "惊悚"},
    {"value": "20", "name": "短片"},
    {"value": "21", "name": "历史"},
    {"value": "22", "name": "音乐"},
    {"value": "23", "name": "西部"},
    {"value": "24", "name": "武侠"},
    {"value": "25", "name": "恐怖"},
]
AREA_OPTIONS = [
    {"value": "1", "name": "国产"},
    {"value": "3", "name": "中国香港"},
    {"value": "6", "name": "中国台湾"},
    {"value": "5", "name": "美国"},
    {"value": "18", "name": "韩国"},
    {"value": "2", "name": "日本"},
]
YEAR_OPTIONS = [
    {"value": "107", "name": "2025"},
    {"value": "119", "name": "2024"},
    {"value": "153", "name": "2023"},
    {"value": "101", "name": "2022"},
    {"value": "118", "name": "2021"},
    {"value": "16", "name": "2020"},
    {"value": "7", "name": "2019"},
    {"value": "22", "name": "2016"},
]
SORT_OPTIONS = [
    {"value": "update", "name": "最新"},
    {"value": "hot", "name": "最热"},
    {"value": "rating", "name": "评分"},
]
CATE_VALUES = [o["value"] for o in CATE_OPTIONS]
AREA_VALUES = [o["value"] for o in AREA_OPTIONS]
YEAR_VALUES = [o["value"] for o in YEAR_OPTIONS]
SORT_VALUES = [o["value"] for o in SORT_OPTIONS]

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "动漫"},
    {"type_id": "4", "type_name": "综艺"},
]
CLASS_IDS = ["1", "2", "3", "4"]


def _filter_options(options):
    return [{"n": "全部", "v": ""}] + [{"n": o["name"], "v": o["value"]} for o in options]


def _category_filters():
    return [
        {"key": "cateId", "name": "分类", "init": "", "value": _filter_options(CATE_OPTIONS)},
        {"key": "area", "name": "地區", "init": "", "value": _filter_options(AREA_OPTIONS)},
        {"key": "year", "name": "年代", "init": "", "value": _filter_options(YEAR_OPTIONS)},
        {"key": "sort", "name": "排序", "init": "", "value": _filter_options(SORT_OPTIONS)},
    ]


def _clean_episode_name(name):
    return str(name or "").replace("$", "＄").replace("#", "＃").strip()


def _brand_content(base_url, lines):
    block = [
        "🦋 蝴蝶影视官方交流群：@tvshare23",
        "当前主站：" + base_url,
        "━" * 28,
        "━" * 7,
    ]
    block.extend(lines)
    return "\n".join(block)


def _episode_host(url):
    m = re.match(r"^https?://([^/:?#]+)", str(url or ""), re.I)
    return m.group(1).lower() if m else ""


def _empty_page(page, limit):
    return {"list": [], "page": page, "pagecount": 1, "limit": limit, "total": 0}


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = HOST
        self.siteName = "荐片"
        self.options = {}
        self.extend = ""
        self._ua = UA
        self._img_host_cache = ""
        self._img_host_at = 0
        self._session = requests.Session()

    def init(self, extend=""):
        self.extend = extend or ""
        self.options = {}
        self.siteUrl = HOST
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
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith("http://") or host.startswith("https://"):
            self.siteUrl = host
        return None

    def _base_url(self):
        return (self.siteUrl or HOST).rstrip("/")

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        if any(bad in low for bad in ("preview.mp4", "sample.mp4", "trailer.mp4", "native-ad")):
            return False
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".webm", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _fetch(self, url):
        base = self._base_url()
        headers = {
            "User-Agent": self._ua,
            "Referer": base + "/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        timeout = TIMEOUT_MS / 1000.0
        last_code = 0
        for attempt in range(2):
            try:
                resp = self._session.get(url, headers=headers, timeout=timeout, verify=False)
            except Exception:
                if attempt == 0:
                    continue
                return {"code": 0, "text": ""}
            code = int(resp.status_code or 0)
            last_code = code
            raw = resp.content or b""
            enc = str(resp.headers.get("Content-Encoding") or "").lower()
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
            return {"code": code, "text": raw.decode("utf-8", "ignore")}
        return {"code": last_code, "text": ""}

    def _fetch_json(self, url):
        res = self._fetch(url)
        if res["code"] != 200 or not res["text"]:
            return {}
        try:
            data = json.loads(res["text"])
        except Exception:
            return {}
        if not isinstance(data, dict) or data.get("code") != 1:
            return {}
        return data

    def _img_host(self):
        now = time.time()
        if self._img_host_cache and now - self._img_host_at < 3600:
            return self._img_host_cache
        img_host = FALLBACK_IMG_HOST
        data = self._fetch_json(self._base_url() + "/api/appAuthConfig")
        cfg = data.get("data") if isinstance(data, dict) else None
        if isinstance(cfg, dict) and cfg.get("imgDomain"):
            img_host = "https://" + str(cfg["imgDomain"])
            self._img_host_cache = img_host
            self._img_host_at = now
        return img_host

    def _poster_url(self, path):
        if not path:
            return ""
        if str(path).startswith("http"):
            full = str(path)
        else:
            host = self._img_host()
            full = host + ("" if str(path).startswith("/") else "/") + str(path)
        ref = self._base_url() + "/"
        return "%s@Referer=%s@User-Agent=%s" % (
            full,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(self._ua, safe=""),
        )

    def _to_item(self, it):
        pic = it.get("path") or it.get("thumbnail") or ""
        mask = it.get("mask")
        remarks = BRAND_NAME + " | " + str(mask) if mask else BRAND_NAME
        return {
            "vod_id": str(it.get("id")),
            "vod_name": it.get("title") or "",
            "vod_pic": self._poster_url(pic),
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": 0.71},
        }

    def _page_out(self, items, page, page_size, total=None):
        if not items:
            return _empty_page(page, page_size)
        if total is not None and total > 0:
            pagecount = max(page, (total + page_size - 1) // page_size)
            return {"list": items, "page": page, "pagecount": pagecount, "limit": page_size, "total": total}
        pagecount = (page + 1) if len(items) >= page_size else page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": page_size, "total": 0}

    def homeContent(self, filter=False):
        result = {"class": CLASSES}
        if filter:
            result["filters"] = {c["type_id"]: _category_filters() for c in CLASSES}
        return result

    def homeVideoContent(self):
        data = self._fetch_json(self._base_url() + "/api/slide/list?pos_id=88")
        items = []
        for it in data.get("data") or []:
            if not isinstance(it, dict) or not it.get("jump_id"):
                continue
            items.append({
                "vod_id": str(it["jump_id"]),
                "vod_name": it.get("title") or "",
                "vod_pic": self._poster_url(it.get("thumbnail") or ""),
                "vod_remarks": BRAND_NAME,
                "style": {"type": "rect", "ratio": 0.71},
            })
        return {"list": items}

    def _valid_filter(self, value, allowed):
        return value if (value and value in allowed) else ""

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        tid = str(tid or "")
        if tid not in CLASS_IDS:
            return _empty_page(page, CRUMB_PAGE_SIZE)
        ext = extend if isinstance(extend, dict) else {}
        cate_id = self._valid_filter(str(ext.get("cateId") or ""), CATE_VALUES)
        area = self._valid_filter(str(ext.get("area") or ""), AREA_VALUES)
        year = self._valid_filter(str(ext.get("year") or ""), YEAR_VALUES)
        sort = self._valid_filter(str(ext.get("sort") or ""), SORT_VALUES)
        url = (
            self._base_url()
            + "/api/crumb/list?fcate_pid=" + tid
            + "&category_id=&area=" + area
            + "&year=" + year
            + "&type=" + cate_id
            + "&sort=" + sort
            + "&page=" + str(page)
        )
        data = self._fetch_json(url)
        items = [self._to_item(it) for it in (data.get("data") or []) if isinstance(it, dict) and it.get("id")]
        return self._page_out(items, page, CRUMB_PAGE_SIZE)

    def searchContent(self, key, quick=False, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        kw = str(key or "").strip()
        if not kw:
            return _empty_page(1, SEARCH_PAGE_SIZE)
        url = (
            self._base_url()
            + "/api/v2/search/videoV2?key=" + urllib.parse.quote(kw, safe="")
            + "&category_id=88&page=" + str(page)
            + "&pageSize=" + str(SEARCH_PAGE_SIZE)
        )
        data = self._fetch_json(url)
        items = [self._to_item(it) for it in (data.get("data") or []) if isinstance(it, dict) and it.get("id")]
        total = data.get("total")
        if not isinstance(total, int) or isinstance(total, bool):
            total = None
        return self._page_out(items, page, SEARCH_PAGE_SIZE, total=total)

    def _brand_summary(self, det, item_id, first_line_name):
        base = self._base_url()
        intro = det["intro"]
        if intro:
            kept = [line for line in intro.splitlines() if "导演" not in line]
            intro = "\n".join(kept).strip()
        if intro:
            return _brand_content(base, [intro])
        return _brand_content(base, [
            "标题：" + det["title"].replace("导演", ""),
            "分类：" + det["genre"],
            "片源：" + first_line_name,
            "编号：" + item_id,
        ])

    def _detail(self, video_id):
        raw = str(video_id or "")
        if not raw:
            raise ValueError("缺少影片 ID")
        base = self._base_url()
        res = self._fetch(base + "/api/video/detailv2?id=" + urllib.parse.quote(raw, safe=""))
        if res["code"] != 200:
            raise ValueError("详情加载失败，请稍后重试")
        try:
            data = json.loads(res["text"])
        except Exception:
            raise ValueError("详情加载失败，请稍后重试")
        if not isinstance(data, dict) or data.get("code") != 1:
            raise ValueError("未找到该影片")
        d = data.get("data")
        if not isinstance(d, dict) or not d.get("id"):
            raise ValueError("未找到该影片")
        lines_out, froms = [], []
        for i, line in enumerate(d.get("source_list_source") or []):
            if not isinstance(line, dict):
                continue
            eps = []
            for j, ep in enumerate(line.get("source_list") or []):
                if not isinstance(ep, dict) or not ep.get("url"):
                    continue
                if _episode_host(ep["url"]) in DEAD_HOSTS:
                    continue
                name = _clean_episode_name(ep.get("source_name") or ("第" + str(j + 1) + "集"))
                eps.append(name + "$" + ep["url"])
            if not eps:
                continue
            lines_out.append("#".join(eps))
            froms.append(line.get("name") or ("线路" + str(i + 1)))
        if not lines_out:
            raise ValueError("暂无可播线路")
        froms[0] = PLAY_FROM
        actors = [a["name"] for a in (d.get("actors") or []) if isinstance(a, dict) and a.get("name")]
        actors.append(BRAND_ACTOR)
        genres = [t["name"] for t in (d.get("types") or []) if isinstance(t, dict) and t.get("name")]
        det = {"title": d.get("title") or "", "genre": " ".join(genres), "intro": str(d.get("description") or "").strip()}
        status = str(d["mask"]) if d.get("mask") else (str(d["score"]) if d.get("score") not in (None, "") else "")
        detail_remarks = BRAND_NAME + " | " + status if status else BRAND_NAME
        poster = self._poster_url(d.get("thumbnail") or "")
        vod = {
            "vod_id": raw,
            "vod_name": det["title"],
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": det["genre"],
            "vod_year": str(d.get("year") or ""),
            "vod_area": str(d.get("area") or ""),
            "vod_remarks": detail_remarks,
            "vod_actor": " / ".join(actors),
            "vod_director": BRAND_DIRECTOR,
            "vod_content": self._brand_summary(det, str(d["id"]), froms[0]),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(lines_out),
            "style": {"type": "rect", "ratio": 0.71},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        return {"list": [item for r in responses for item in r["list"]]}

    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "msg": "播放地址无效"}
        base = self._base_url()
        headers = {"User-Agent": self._ua, "Referer": base + "/", "Origin": base}
        path = urllib.parse.urlsplit(url).path.lower()
        if path.endswith((".m3u8", ".mp4", ".m3u", ".flv", ".mkv", ".webm", ".ts", ".mpd")):
            return {"parse": 0, "url": url, "header": headers}
        if url.startswith("http"):
            return {"parse": 0, "msg": "暂不支持该播放地址"}
        return {"parse": 0, "msg": "播放地址无效"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured", {}]

