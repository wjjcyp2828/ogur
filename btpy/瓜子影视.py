# 瓜子影视 FongMi 蜘蛛 v1.0.0（Butterfly，2026-12-04） - requests.Session 原生改写版
import json
import re
import urllib.parse
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 8000
PAGE_SIZE = 30
EP_PAGE_SIZE = 200
POSTER_RATIO = 0.71
DEFAULT_SITE_URL = "https://gz360.tv/home"
DEFAULT_SITE_ORIGIN = "https://gz360.tv"
DEFAULT_API_BASE = "https://haiwaiapi.1fc8ab0.com"
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)

CATEGORIES = [
    ("0", "全部"), ("1", "电影"), ("74", "AI漫剧"), ("2", "连续剧"),
    ("3", "综艺"), ("4", "动漫"), ("39", "短剧解说"), ("73", "电影解说"),
    ("64", "短剧"), ("70", "电竞解说"), ("71", "体育解说"), ("72", "音乐"),
]

SORT_OPTIONS = [("综合", "d_id"), ("最新", "d_addtime"), ("高分", "d_score")]

AREA_OPTIONS = [
    ("地区", "0"), ("大陆", "大陆"), ("香港", "香港"), ("台湾", "台湾"),
    ("欧美", "俄罗斯,加拿大,德国,意大利,法国,欧美,美国,英国,西班牙"),
    ("日本", "日本"), ("韩国", "韩国"), ("泰国", "泰国"),
    ("其他", "其他,印度,新加坡,马来西亚"),
]

YEAR_OPTIONS = [
    ("年份", "0"), ("2026", "2026"), ("2025", "2025"), ("2024", "2024"),
    ("2023", "2023"), ("2022", "2022"), ("2021", "2021"), ("2020", "2020"),
    ("2019", "2019"), ("2018", "2018"), ("2017", "2017"), ("2016", "2016"),
    ("10-15年", "2015,2014,2013,2012,2011,2010"),
    ("00年代", "2000,2001,2002,2003,2004,2005,2006,2007,2008,2009"),
    ("90年代", "1990,1991,1992,1993,1994,1995,1996,1997,1998,1999"),
    ("80年代", "1980,1981,1982,1983,1984,1985,1986,1987,1988,1989"),
    ("更早", "2"),
]

CLASS_OPTIONS = {
    "1": [
        ("全部", "0"), ("惊悚", "1"), ("悬疑", "2"), ("科幻", "3"), ("罪案", "4"),
        ("灾难", "5"), ("动画", "6"), ("古装", "7"), ("青春", "8"), ("恐怖", "9"),
        ("文艺", "10"), ("生活", "11"), ("历史", "12"), ("励志", "13"), ("预告片", "14"),
        ("情色", "67"), ("喜剧", "66"), ("冒险", "68"), ("纪录片", "69"), ("音乐", "70"),
        ("爱情", "71"), ("传记", "72"), ("西部", "73"), ("犯罪", "77"), ("剧情", "82"),
        ("家庭", "83"), ("动作", "84"), ("奇幻", "86"), ("战争", "87"), ("同性", "88"),
        ("预告片", "89"), ("运动", "90"), ("武侠", "93"),
    ],
    "2": [
        ("全部", "0"), ("爱情", "15"), ("都市", "16"), ("家庭", "17"), ("生活", "18"),
        ("偶像", "19"), ("喜剧", "20"), ("历史", "21"), ("古装", "22"), ("武侠", "23"),
        ("刑侦", "24"), ("战争", "25"), ("神话", "26"), ("军旅", "27"), ("谍战", "28"),
        ("商战", "29"), ("校园", "30"), ("惊悚", "76"), ("穿越", "31"), ("悬疑", "32"),
        ("犯罪", "33"), ("科幻", "34"), ("预告片", "35"), ("纪录片", "74"), ("同性", "75"),
        ("奇幻", "78"), ("冒险", "79"), ("动作", "80"), ("剧情", "81"), ("动画", "91"),
        ("西部", "92"), ("运动", "99"), ("恐怖", "100"), ("传记", "102"), ("音乐", "105"),
    ],
    "3": [
        ("全部", "0"), ("脱口秀", "36"), ("真人秀", "37"), ("选秀", "38"), ("情感", "39"),
        ("访谈", "40"), ("时尚", "41"), ("晚会", "42"), ("财经", "43"), ("益智", "44"),
        ("音乐", "45"), ("游戏", "46"), ("职场", "47"), ("美食", "48"), ("旅游", "49"),
        ("韩国真人秀", "59"),
    ],
    "4": [
        ("全部", "0"), ("冒险", "50"), ("热血", "51"), ("搞笑", "52"), ("爱情", "53"),
        ("推理", "54"), ("竞技", "55"), ("益智", "56"), ("童话", "57"), ("经典", "58"),
        ("奇幻", "60"), ("校园", "61"), ("励志", "62"), ("剧情", "63"), ("后宫", "64"),
        ("青春", "65"), ("动作", "94"), ("喜剧", "95"), ("科幻", "96"), ("悬疑", "97"),
        ("动画", "98"),
    ],
}


def format_remarks(brand, meta):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "%s | %s" % (brand, clean_meta) if clean_meta else brand


def _filter_options(pairs):
    return [{"n": name, "v": value} for name, value in pairs]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_SITE_URL
        self.siteOrigin = DEFAULT_SITE_ORIGIN
        self.apiBase = DEFAULT_API_BASE
        self.tgGroup = "https://t.me/tvshare23"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._ua = DEFAULT_UA
        self.options = {}
        self._session = requests.Session()

    def init(self, extend=""):
        self.options = {}
        self.siteUrl = DEFAULT_SITE_URL
        self.siteOrigin = DEFAULT_SITE_ORIGIN
        self.apiBase = DEFAULT_API_BASE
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
            parsed = urllib.parse.urlparse(host)
            self.siteOrigin = "%s://%s" % (parsed.scheme, parsed.netloc)
            self.siteUrl = host if parsed.path else (self.siteOrigin + "/home")
            if str(self.options.get("api") or "").strip().startswith("http"):
                self.apiBase = str(self.options["api"]).strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = url.lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd", "index.png"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass

    def _api(self, endpoint, payload):
        resp = self._session.post(
            self.apiBase + endpoint,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": self._ua,
            },
            timeout=TIMEOUT_MS / 1000.0,
            verify=False,
        )
        body = resp.json()
        if not isinstance(body, dict):
            raise RuntimeError("接口返回异常")
        if body.get("code") != 200:
            raise RuntimeError(str(body.get("msg") or body.get("code") or "接口返回异常"))
        data = body.get("data")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回异常")
        return data

    def _pic(self, url):
        raw = str(url or "").strip()
        if not raw:
            return ""
        full = urllib.parse.urljoin(self.siteOrigin + "/", raw)
        ref = self.siteOrigin + "/"
        return "%s@Referer=%s@User-Agent=%s" % (
            full,
            urllib.parse.quote(ref, safe=""),
            urllib.parse.quote(self._ua, safe=""),
        )

    def _meta_text(self, value):
        text = str(value or "").strip()
        return "" if text in ("0", "") else text

    def _type_name(self, type_id):
        wanted = str(type_id or "").strip()
        for type_id_value, type_name in CATEGORIES:
            if type_id_value == wanted:
                return type_name
        return ""

    def _card(self, item):
        vod_id = str(item.get("vod_id") or "").strip()
        vod_name = str(item.get("vod_name") or "").strip()
        meta = (
            self._meta_text(item.get("new_continue"))
            or self._meta_text(item.get("vod_continu"))
            or (f"评分 {s}" if (s := self._meta_text(item.get("vod_score"))) else "")
            or self._meta_text(item.get("vod_year"))
        )
        return {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": self._pic(item.get("vod_pic")),
            "vod_remarks": format_remarks("蝴蝶影视", meta),
            "style": {"type": "rect", "ratio": POSTER_RATIO},
        }

    def _filters(self):
        filters = {}
        for type_id, _type_name in CATEGORIES:
            rows = [
                {"key": "sort", "name": "排序", "init": "d_id", "value": _filter_options(SORT_OPTIONS)},
                {"key": "area", "name": "地区", "init": "0", "value": _filter_options(AREA_OPTIONS)},
                {"key": "year", "name": "年份", "init": "0", "value": _filter_options(YEAR_OPTIONS)},
            ]
            classes = CLASS_OPTIONS.get(type_id)
            if classes:
                rows.append({"key": "class", "name": "类型", "init": "0", "value": _filter_options(classes)})
            filters[type_id] = rows
        return filters

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": tname} for tid, tname in CATEGORIES]
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters()
        return result

    def homeVideoContent(self):
        try:
            data = self._api("/Pc/Index/CategoryList", {"phone_type": 3})
        except Exception:
            return {"list": []}
        modules = data.get("list") or []
        items = modules[0].get("list") or [] if (modules and isinstance(modules[0], dict)) else []
        cards = []
        for item in items:
            if not isinstance(item, dict):
                continue
            vod_id = str(item.get("vod_id") or "").strip()
            vod_name = str(item.get("c_name") or "").strip()
            if not vod_id or not vod_name:
                continue
            meta = self._meta_text(item.get("vod_continu"))
            if not meta:
                score = self._meta_text(item.get("vod_douban_score"))
                if score:
                    meta = "评分 " + score
            cards.append({
                "vod_id": vod_id,
                "vod_name": vod_name,
                "vod_pic": self._pic(item.get("c_pic")),
                "vod_remarks": format_remarks("蝴蝶影视", meta),
                "style": {"type": "rect", "ratio": POSTER_RATIO},
            })
            if len(cards) >= 12:
                break
        return {"list": cards}

    def _tid_int(self, tid):
        try:
            return int(str(tid).strip())
        except Exception:
            return 0

    def _apply_filters(self, payload, extend):
        sort = str(extend.get("sort") or "").strip()
        if sort in ("d_id", "d_addtime", "d_score"):
            payload["sort"] = sort
        area = str(extend.get("area") or "").strip()
        if area and area != "0":
            payload["area"] = area
        year = str(extend.get("year") or "").strip()
        if year and year != "0":
            payload["year"] = year
        cls = str(extend.get("class") or "").strip()
        if cls and cls != "0":
            payload["class"] = cls

    def _page_result(self, data, page):
        items = data.get("list") or []
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0
        cards = [self._card(item) for item in items if isinstance(item, dict)]
        if not cards:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        pagecount = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        payload = {"phone_type": 3, "tid": self._tid_int(tid), "page": page, "pageSize": PAGE_SIZE}
        if isinstance(extend, dict):
            self._apply_filters(payload, extend)
        data = self._api("/Pc/Search/GetConditionList", payload)
        return self._page_result(data, page)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        payload = {
            "phone_type": 3, "tid": 0, "area": 0, "year": 0,
            "sort": "d_id", "keywords": keyword, "page": page, "pageSize": PAGE_SIZE,
        }
        data = self._api("/Pc/Search/GetConditionList", payload)
        return self._page_result(data, page)

    def _episodes(self, vid, vod):
        episodes = []
        page = 1
        total = 0
        while True:
            data = self._api("/Pc/Resource/GetOnePlayList", {"phone_type": 3, "vod_id": vid, "page": page, "pageSize": EP_PAGE_SIZE})
            if page == 1:
                try:
                    total = int(data.get("total_vod_vurl"))
                except Exception:
                    total = 0
            urls = data.get("urls") or []
            if not urls:
                break
            for entry in urls:
                if not isinstance(entry, dict):
                    continue
                name = str(entry.get("name") or "").strip()
                vurl_id = str(entry.get("vurl_id") or "").strip()
                try:
                    sort_int = int(entry.get("sort"))
                except Exception:
                    continue
                if not name or not vurl_id or sort_int < 0:
                    continue
                clean_name = re.sub(r"[$#]", "", name).strip()
                if clean_name:
                    episodes.append("%s$%s:%s:%s" % (clean_name, vid, vurl_id, sort_int))
            if len(urls) < EP_PAGE_SIZE or (total and len(episodes) >= total) or page > 10:
                break
            page += 1
        if not episodes:
            play_url = str(vod.get("play_url") or "").strip()
            if play_url.startswith("http"):
                episodes.append("正片$%s" % play_url)
        return episodes

    def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        if not raw_id:
            raise RuntimeError("未找到该影片")
        data = self._api("/Pc/Resource/GetVodInfo", {"phone_type": 3, "vod_id": raw_id})
        vod = data.get("vodInfo") or {}
        vid = str(vod.get("vod_id") or "").strip()
        if not isinstance(vod, dict) or not vid:
            raise RuntimeError("未找到该影片")
        vod_name = str(vod.get("vod_name") or "").strip()
        pic = self._pic(vod.get("pic"))
        episodes = self._episodes(vid, vod)
        if not episodes:
            raise RuntimeError("未找到可播放剧集")
        rec_episodes, rec_titles = [], []
        for rec in data.get("recommendVod") or []:
            if not isinstance(rec, dict):
                continue
            rec_id = str(rec.get("vod_id") or "").strip()
            rec_name = re.sub(r"[$#]", "", str(rec.get("vod_name") or "").strip()).strip()
            if not rec_id or not rec_name or rec_id == vid:
                continue
            rec_episodes.append("REC@@@%s@@@%s" % (rec_id, urllib.parse.quote(rec_name)))
            rec_titles.append(rec_name)
            if len(rec_episodes) >= 6:
                break
        play_from_items = ["蝴蝶专线"]
        play_url_items = ["#".join(episodes)]
        if rec_episodes:
            play_from_items.append("猜你喜欢")
            play_url_items.append("#".join(rec_episodes))
        names = [n.strip() for n in str(vod.get("vod_actor") or "").split(",") if n.strip()]
        actor = ("，".join(names) + "，🦋 TG群: @tvshare23") if names else self.brandActor
        meta = (
            self._meta_text(vod.get("vod_continu"))
            or (f"全{t}集" if (t := self._meta_text(vod.get("vod_total"))) else "")
            or (f"评分 {s}" if (s := self._meta_text(vod.get("vod_scroe"))) else "")
        )
        intro = str(vod.get("vod_use_content") or "").strip()
        if intro:
            body = intro
        else:
            lines = [
                "标题：" + vod_name,
                "分类：" + self._type_name(vod.get("t_id")),
                "片源：" + self.siteUrl,
                "编号：" + vid,
            ]
            if rec_titles:
                lines.append("相关推荐：")
                lines.extend("%s. %s" % (idx + 1, title) for idx, title in enumerate(rec_titles))
            body = "\n".join(lines)
        brand_lines = ["🦋 蝴蝶影视官方交流群：@tvshare23", "当前主站：" + self.siteUrl, "━" * 28, "━" * 7]
        vod_content = ("\n".join(brand_lines) + "\n" + body).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return {
            "list": [{
                "vod_id": vid, "vod_name": vod_name, "vod_pic": pic, "vod_bg": pic,
                "vod_background": pic, "vod_banner": pic, "vod_actor": actor,
                "vod_director": self.brandDirector, "vod_remarks": format_remarks("蝴蝶影视", meta),
                "vod_content": vod_content, "vod_play_from": "$$$".join(play_from_items),
                "vod_play_url": "$$$".join(play_url_items),
            }]
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {"list": [], "msg": str(e) or "未找到该影片"}
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "未找到该影片"}
            responses.append(response)
        merged = [item for r in responses for item in r["list"]]
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if raw.startswith("REC@@@"):
            parts = raw.split("@@@")
            if len(parts) < 2 or not parts[1]:
                return {"parse": 0, "msg": "播放地址无效"}
            try:
                data = self._api("/Pc/Resource/GetVodInfo", {"phone_type": 3, "vod_id": parts[1]})
            except Exception as e:
                return {"parse": 0, "msg": str(e) or "播放解析失败"}
            play_url = str((data.get("vodInfo") or {}).get("play_url") or "").strip()
            if not play_url.startswith("http"):
                return {"parse": 0, "msg": "播放解析失败：未能取得直链"}
            return {"parse": 0, "url": play_url, "header": {"User-Agent": self._ua}}
        if raw.startswith("http"):
            low = raw.lower()
            if ".m3u8" in low or ".mp4" in low:
                return {"parse": 0, "url": raw, "header": {"User-Agent": self._ua}}
            return {"parse": 0, "msg": "播放地址无效"}
        parts = raw.split(":")
        if len(parts) != 3:
            return {"parse": 0, "msg": "播放地址无效"}
        vid, vurl_id = parts[0], parts[1]
        try:
            sort_int = int(parts[2])
        except Exception:
            return {"parse": 0, "msg": "播放地址无效"}
        if sort_int < 0:
            return {"parse": 0, "msg": "播放地址无效"}
        page = (max(sort_int, 1) - 1) // EP_PAGE_SIZE + 1
        try:
            data = self._api("/Pc/Resource/GetOnePlayList", {"phone_type": 3, "vod_id": vid, "page": page, "pageSize": EP_PAGE_SIZE})
        except Exception as e:
            return {"parse": 0, "msg": str(e) or "播放解析失败"}
        for entry in data.get("urls") or []:
            if isinstance(entry, dict) and str(entry.get("vurl_id") or "") == vurl_id:
                play_url = str(entry.get("url") or "").strip()
                if play_url.startswith("http"):
                    return {"parse": 0, "url": play_url, "header": {"User-Agent": self._ua}}
        return {"parse": 0, "msg": "播放解析失败：未能取得直链"}

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def proxy(self, params):
        if not isinstance(params, dict):
            return [400, "text/plain", b""]
        target = str(params.get("url") or "").strip()
        if not target.startswith("http"):
            return [400, "text/plain", b""]
        try:
            resp = self._session.get(
                target,
                headers={"User-Agent": self._ua, "Referer": self.siteOrigin + "/"},
                timeout=TIMEOUT_MS / 1000.0,
                verify=False,
            )
        except Exception:
            return [502, "text/plain", b""]
        code = int(resp.status_code or 0)
        if not 200 <= code < 300:
            return [code, "text/plain", b""]
        body = resp.content or b""
        if len(body) > 20 * 1024 * 1024:
            return [413, "text/plain", b""]
        mime = self._image_mime(body)
        if not mime:
            return [502, "text/plain", b""]
        return [200, mime, body]

    def _image_mime(self, body):
        if body[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if body[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if body[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if len(body) > 12 and body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            return "image/webp"
        return ""
