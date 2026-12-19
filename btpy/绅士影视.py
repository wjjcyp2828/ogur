import json
import re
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

COUNT_PATTERN = re.compile(
    r"(共\s*\d+\s*(集|首|部|个|条|话|片段)|全\s*\d+\s*(集|部)|解析汇聚)"
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return ("%s | %s" % (brand, clean_meta)) if clean_meta else brand


class Spider(BaseSpider):
    SOURCES = [
        {"name": "非凡", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": "https://api.ffzyapi.com/api.php/provide/vod/from/ffm3u8?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://api.ffzyapi.com/api.php/provide/vod/from/ffm3u8?ac=detail&ids=[ID]"},
        {"name": "极速", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": "https://jszyapi.com/api.php/provide/vod/from/jsm3u8?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://jszyapi.com/api.php/provide/vod/from/jsm3u8?ac=detail&ids=[ID]"},
        {"name": "豪华", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": "https://hhzyapi.com/api.php/provide/vod/from/hhm3u8?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://hhzyapi.com/api.php/provide/vod/from/hhm3u8?ac=detail&ids=[ID]"},
        {"name": "速播", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": "https://subocaiji.com/api.php/provide/vod/from/subm3u8?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://subocaiji.com/api.php/provide/vod/from/subm3u8?ac=detail&ids=[ID]"},
        {"name": "天堂", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": "http://caiji.dyttzyapi.com/api.php/provide/vod/from/dyttm3u8?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "http://caiji.dyttzyapi.com/api.php/provide/vod/from/dyttm3u8?ac=detail&ids=[ID]"},
        {"name": "极影4K", "q": "4K", "kind": "parse", "parser": "175.24.181.180", "token": "JYY",
         "api": "http://101.201.171.207:802/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "http://101.201.171.207:802/api.php/provide/vod/?ac=detail&ids=[ID]"},
        {"name": "绅4K·P", "q": "4K", "kind": "parse", "parser": "jx.meilinvps.com", "token": "",
         "api": "https://cms.meilinvps.com/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://cms.meilinvps.com/api.php/provide/vod/?ac=detail&ids=[ID]"},
        {"name": "绅4K·C", "q": "4K", "kind": "parse", "parser": "123jx.vip", "token": "zijian",
         "api": "https://cms.123jx.vip/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://cms.123jx.vip/api.php/provide/vod/?ac=detail&ids=[ID]"},
        {"name": "绅2K·P", "q": "2K", "kind": "parse", "parser": "tvapp.eu.org", "token": "co",
         "api": "http://down-hk1.1ljx.com:10800/c_api/co_cj/?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "http://down-hk1.1ljx.com:10800/c_api/co_cj/?ac=detail&ids=[ID]"},
        {"name": "绅4K·E", "q": "4K", "kind": "parse", "parser": "175.24.181.180", "token": "CO4K",
         "api": "https://co4k.1ljx.com:32010/c_api/co4k_cj?ac=detail&pg=[Page]&wd=[Query]",
         "api2": "https://co4k.1ljx.com:32010/c_api/co4k_cj?ac=detail&ids=[ID]"},
        {"name": "灵虎", "q": "HD", "kind": "parse", "parser": "", "token": "",
         "api": "https://app7.555618.xyz/api.php/getappapi.index/searchList",
         "api2": ""},
    ]
    PARSERS = [
        {"name": "组豪富英", "api": "https://coffee-5c93e1f751eb.edge.tvapp.eu.org:31000/api/?key=6f8622b2-8402-43c9-ae29-0adaa292bc71&url="},
        {"name": "组4K·P", "api": "https://jx.meilinvps.com/api/?key=7dba17e4cc9b887faf7afaf9a20fd391&url="},
        {"name": "组4K·C", "api": "https://vip1.123jx.vip/api/?key=f60311e9bc7c1eac9dcaf5e336647b65&url="},
        {"name": "组C4K·E", "api": "http://175.24.181.180:5000/api/jiexi/common?Key=Dg3tqWmzSgcKGlZY2c&url="},
    ]
    RANK = {"4K": 5, "2K": 4, "1080P": 3, "720P": 2, "HD": 1, "": 0}
    TABS = [("movie", "电影"), ("tv", "电视剧"), ("va", "综艺"), ("ct", "动漫"), ("short", "短剧"), ("doc", "纪录片")]
    SUB_CLASSES = {
        "movie": ["全部", "动作片", "喜剧片", "爱情片", "科幻片", "恐怖片", "剧情片", "战争片", "惊悚片", "犯罪片", "悬疑片", "动画片"],
        "tv": ["全部", "国产剧", "香港剧", "台湾剧", "韩国剧", "日本剧", "欧美剧", "泰国剧", "海外剧"],
        "va": ["全部", "大陆综艺", "港台综艺", "日韩综艺", "欧美综艺", "真人秀", "脱口秀"],
        "ct": ["全部", "国产动漫", "日本动漫", "欧美动漫", "海外动漫", "热血", "科幻", "恋爱"],
        "short": ["全部", "微短剧", "爽剧", "古装短剧", "都市短剧", "反转短剧"],
        "doc": ["全部", "历史", "自然", "地理", "人物", "军事", "探索"],
    }
    AREAS = ["", "大陆", "香港", "台湾", "美国", "韩国", "日本", "泰国", "英国", "法国", "其它"]
    YEARS = ["", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2010-2016", "更早"]
    SORTS = [("按更新", "time"), ("按热度", "hits"), ("按评分", "score")]
    SRC_RATIO = {
        "非凡": 0.7, "极速": 0.72, "豪华": 0.72, "速播": 0.72, "天堂": 0.73,
        "极影4K": 0.56, "绅4K·P": 0.72, "绅4K·C": 0.71, "绅2K·P": 0.75, "绅4K·E": 0.75, "灵虎": 0.72,
    }
    NO_COVER = "https://dummyimage.com/600x338/222222/ffffff.png&text=NO_COVER"
    TOKEN_PARSERS = [
        ("CO4K", "175.24.181.180"),
        ("co_egg", "tvapp.eu.org"),
        ("co_", "tvapp.eu.org"),
        ("zijian", "123jx.vip"),
        ("JYY", "175.24.181.180"),
    ]
    CLASS_SNAPSHOT = {
        "非凡": {
            "subMap": {
                "电影片": "1", "连续剧": "2", "综艺片": "3", "动漫片": "4", "动作片": "6", "喜剧片": "7",
                "爱情片": "8", "科幻片": "9", "恐怖片": "10", "剧情片": "11", "战争片": "12", "国产剧": "13",
                "香港剧": "14", "韩国剧": "15", "欧美剧": "16", "记录片": "20", "台湾剧": "21", "日本剧": "22",
                "海外剧": "23", "泰国剧": "24", "大陆综艺": "25", "港台综艺": "26", "日韩综艺": "27", "欧美综艺": "28",
                "国产动漫": "29", "日韩动漫": "30", "欧美动漫": "31", "港台动漫": "32", "海外动漫": "33", "伦理片": "34", "短剧": "36",
            },
            "tabToTid": {"movie": "1", "tv": "2", "va": "3", "ct": "4", "short": "36", "doc": "20"},
            "tabToFirstSub": {"movie": "6", "tv": "13", "va": "25", "ct": "29"},
        },
        "极速": {
            "subMap": {
                "电视剧": "1", "电影": "2", "欧美剧": "3", "香港剧": "4", "韩剧": "5", "日剧": "6", "马泰剧": "7",
                "伦理片": "8", "动作片": "9", "爱情片": "10", "喜剧片": "11", "科幻片": "12", "恐怖片": "13",
                "剧情片": "14", "战争片": "15", "记录片": "16", "动漫": "17", "内地剧": "20", "动画片": "23",
                "中国动漫": "24", "日本动漫": "25", "欧美动漫": "26", "综艺": "27", "台湾剧": "28", "体育赛事": "29",
                "大陆综艺": "30", "日韩综艺": "31", "港台综艺": "32", "欧美综艺": "33", "灾难片": "34", "悬疑片": "35",
                "犯罪片": "36", "奇幻片": "37", "短剧": "38", "预告片": "39", "足球": "40", "篮球": "41", "台球": "42",
                "其他赛事": "43", "古装仙侠": "45", "现代都市": "46", "穿越年代": "47", "言情总裁": "48", "重生民国": "49",
                "反转爽剧": "50", "脑洞悬疑": "52", "擦边短剧": "53", "AI漫剧": "54",
            },
            "tabToTid": {"movie": "2", "tv": "1", "va": "27", "ct": "17", "short": "38", "doc": "16"},
            "tabToFirstSub": {"movie": "9", "tv": "3", "va": "30", "ct": "25"},
        },
        "豪华": {
            "subMap": {
                "电视剧": "1", "电影": "2", "欧美剧": "3", "香港剧": "4", "韩剧": "5", "日剧": "6", "马泰剧": "7",
                "伦理片": "8", "动作片": "9", "爱情片": "10", "喜剧片": "11", "科幻片": "12", "恐怖片": "13",
                "剧情片": "14", "战争片": "15", "记录片": "16", "动漫": "17", "内地剧": "20", "动画片": "23",
                "中国动漫": "24", "日本动漫": "25", "欧美动漫": "26", "综艺": "27", "台湾剧": "28", "大陆综艺": "30",
                "日韩综艺": "31", "港台综艺": "32", "欧美综艺": "33", "灾难片": "34", "悬疑片": "35", "犯罪片": "36",
                "奇幻片": "37", "短剧": "38", "预告片": "39", "体育赛事": "40", "足球": "41", "篮球": "42", "台球": "43",
                "其他赛事": "44", "古装仙侠": "45", "现代都市": "46", "穿越年代": "47", "言情总裁": "48", "重生民国": "49",
                "反转爽剧": "50", "脑洞悬疑": "51", "擦边短剧": "52", "AI漫剧": "53",
            },
            "tabToTid": {"movie": "2", "tv": "1", "va": "27", "ct": "17", "short": "38", "doc": "16"},
            "tabToFirstSub": {"movie": "9", "tv": "3", "va": "30", "ct": "25"},
        },
        "速播": {
            "subMap": {
                "电影": "1", "电视剧": "2", "动漫": "3", "综艺": "4", "纪录片": "5", "动作片": "6", "爱情片": "7",
                "科幻片": "8", "战争片": "9", "剧情片": "10", "恐怖片": "11", "喜剧片": "12", "动漫电影": "13",
                "大陆剧": "14", "台湾剧": "15", "韩剧": "16", "美剧": "17", "港澳剧": "18", "日剧": "20", "泰剧": "21",
                "伦理片": "22", "体育赛事": "23", "中国动漫": "24", "日本动漫": "25", "欧美动漫": "26", "短剧": "27",
                "预告片": "28", "足球": "29", "篮球": "30", "台球": "31", "其他赛事": "32", "大陆综艺": "33", "日韩综艺": "34",
                "港台综艺": "35", "欧美综艺": "36", "古装仙侠": "37", "现代都市": "38", "穿越年代": "39", "言情总裁": "40",
                "重生民国": "41", "反转爽剧": "42", "脑洞悬疑": "43", "擦边短剧": "44", "AI漫剧": "45",
            },
            "tabToTid": {"movie": "1", "tv": "2", "va": "4", "ct": "3", "short": "27", "doc": "5"},
            "tabToFirstSub": {"movie": "6", "va": "33", "ct": "25"},
        },
        "天堂": {
            "subMap": {
                "电影片": "1", "连续剧": "2", "综艺片": "3", "动漫片": "4", "动作片": "6", "喜剧片": "7", "爱情片": "8",
                "科幻片": "9", "恐怖片": "10", "剧情片": "11", "战争片": "12", "国产剧": "13", "香港剧": "14",
                "韩国剧": "15", "欧美剧": "16", "记录片": "20", "台湾剧": "21", "日本剧": "22", "海外剧": "23",
                "泰国剧": "24", "大陆综艺": "25", "港台综艺": "26", "日韩综艺": "27", "欧美综艺": "28", "国产动漫": "29",
                "日韩动漫": "30", "欧美动漫": "31", "港台动漫": "32", "海外动漫": "33", "伦理片": "34", "短剧": "36", "动画片": "37",
            },
            "tabToTid": {"movie": "1", "tv": "2", "va": "3", "ct": "4", "short": "36", "doc": "20"},
            "tabToFirstSub": {"movie": "6", "tv": "13", "va": "25", "ct": "29"},
        },
        "极影4K": {
            "subMap": {
                "01": "20", "02": "21", "03": "22", "04": "23", "测试6": "24", "测试5": "25", "测试4": "26",
                "❤️新4k综艺❤️": "27", "4k怀旧经典影片❤️": "28", "❤️4k欧美.韩.剧集": "29",
                "❤️邵氏经典4k修复臻彩": "30", "❤️新4k国外臻彩大片": "31", "❤️新4k动漫": "32",
                "❤️新4k电影": "33", "❤️新4k电视剧": "34",
            },
            "tabToTid": {},
            "tabToFirstSub": {},
        },
        "绅4K·P": {"subMap": {}, "tabToTid": {}, "tabToFirstSub": {}},
        "绅4K·C": {
            "subMap": {
                "动漫": "20", "国产剧": "21", "海外剧": "22", "纪录片": "23", "综艺": "24", "电影": "25", "漫剧": "26",
                "少儿": "27", "海外电影": "29", "番剧": "30", "短剧": "31", "真人剧": "32", "ai剧": "34", "小说": "35", "漫画": "37",
            },
            "tabToTid": {"movie": "25", "va": "24", "ct": "20", "short": "31", "doc": "23", "tv": "21"},
            "tabToFirstSub": {"tv": "21", "ct": "30"},
        },
        "绅2K·P": {
            "subMap": {"电视剧": "1", "电影": "2", "动漫": "3", "综艺": "4", "少儿": "5", "纪录片": "6", "短剧": "14", "番剧": "15"},
            "tabToTid": {"movie": "2", "tv": "1", "va": "4", "ct": "3", "short": "14", "doc": "6"},
            "tabToFirstSub": {"ct": "15"},
        },
        "绅4K·E": {
            "subMap": {
                "电视剧": "1", "电影": "2", "动漫": "3", "综艺": "4", "少儿": "5", "纪录片": "6", "4K": "7",
                "系统通知": "8", "短剧": "9", "Netflix": "10", "番剧": "11", "哔哩": "12", "动漫演员": "13",
            },
            "tabToTid": {"movie": "2", "tv": "1", "va": "4", "ct": "3", "short": "9", "doc": "6"},
            "tabToFirstSub": {"ct": "11"},
        },
    }

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "绅士影视"
        self.siteUrl = "https://api.ffzyapi.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.ua = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36"
        self.options = {}
        self.srcMap = {src["name"]: src for src in self.SOURCES}
        self._session = requests.Session()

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
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _fetch_text(self, url):
        headers = {
            "User-Agent": self.ua,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        try:
            resp = self._session.get(url, headers=headers, timeout=TIMEOUT_SEC, verify=False)
            if resp.status_code != 200:
                return ""
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text or ""
        except Exception:
            return ""

    def _fetch_json(self, url):
        for _ in range(2):
            text = self._fetch_text(url)
            if not text:
                continue
            try:
                data = json.loads(text)
                if isinstance(data, (dict, list)):
                    return data
            except Exception:
                pass
            m = re.search(r"\{[\s\S]*\}", text)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
        return None

    def _swap_origin(self, url, host):
        s = str(url or "")
        p = s.find("://")
        if p < 0:
            return s
        slash = s.find("/", p + 3)
        return host if slash < 0 else host + s[slash:]

    def _origin(self, url):
        s = str(url or "")
        p = s.find("://")
        if p < 0:
            return s
        slash = s.find("/", p + 3)
        return s if slash < 0 else s[:slash]

    def _src_api(self, src):
        return self._swap_origin(src["api"], self.siteUrl) if src["name"] == self.SOURCES[0]["name"] else src["api"]

    def _src_api2(self, src):
        if not src.get("api2"):
            return ""
        return self._swap_origin(src["api2"], self.siteUrl) if src["name"] == self.SOURCES[0]["name"] else src["api2"]

    def _fill(self, tpl, page, query, tid=""):
        u = str(tpl or "").replace("[Page]", str(page)).replace("[Query]", query or "").replace("[ID]", str(tid or ""))
        if "[Query]" not in str(tpl or "") and query:
            u += "&wd=" + query
        return u

    def _fix_pic(self, pic):
        p = str(pic or "").strip()
        return p if p else self.NO_COVER

    def _card(self, row, src):
        if not isinstance(row, dict):
            return None
        vid = row.get("vod_id")
        if vid is None or str(vid) == "":
            return None
        name = str(row.get("vod_name") or "").strip()
        if not name:
            return None
        year = str(row.get("vod_year") or "").strip()
        remarks = str(row.get("vod_remarks") or "")
        meta = (year + " " + remarks).strip()
        return {
            "vod_id": src["name"] + "@" + str(vid),
            "vod_name": name,
            "vod_pic": self._fix_pic(row.get("vod_pic") or row.get("vod_pic_thumb") or ""),
            "vod_remarks": format_remarks(self.brandName, meta),
            "style": {"type": "rect", "ratio": self.SRC_RATIO.get(src["name"], 0.72)},
        }

    def _cards(self, data, src):
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            return []
        return [c for row in data["list"] for c in (self._card(row, src),) if c]

    def _page_fields(self, data, page, cards):
        total = pagecount = 0
        if isinstance(data, dict):
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
            try:
                pagecount = int(data.get("pagecount") or 0)
            except Exception:
                pagecount = 0
        if not cards:
            return 1, 0
        if pagecount >= 1:
            return pagecount, total
        return (page + 1 if len(cards) >= PAGE_SIZE else page), total

    def homeContent(self, filter):
        classes = [{"type_id": tab_id, "type_name": tab_name} for tab_id, tab_name in self.TABS]
        result = {"class": classes}
        if filter:
            result["filters"] = {}
            for tab_id, _ in self.TABS:
                rows = [
                    {"key": "sub", "name": "剧情", "init": "", "value": [{"n": sub, "v": "" if sub == "全部" else sub} for sub in self.SUB_CLASSES.get(tab_id, ["全部"])]},
                    {"key": "site", "name": "线路", "init": "", "value": [{"n": "默认最优", "v": ""}] + [{"n": s["name"], "v": s["name"]} for s in self.SOURCES]},
                    {"key": "area", "name": "地区", "init": "", "value": [{"n": a or "全部", "v": a} for a in self.AREAS]},
                    {"key": "year", "name": "年份", "init": "", "value": [{"n": y or "全部", "v": y} for y in self.YEARS]},
                    {"key": "by", "name": "排序", "init": "time", "value": [{"n": n, "v": v} for n, v in self.SORTS]},
                ]
                result["filters"][tab_id] = rows
        return result

    def homeVideoContent(self):
        for src in self.SOURCES:
            cards = self._cards(self._fetch_json(self._fill(self._src_api(src), 1, "")), src)
            if cards:
                return {"list": cards[:20]}
        return {"list": []}

    def _page_num(self, pg):
        try:
            page = int(pg)
            return page if page >= 1 else 1
        except Exception:
            return 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _fetch_category_page(self, src, page, target_t, sub_name, filters):
        u = self._fill(self._src_api(src), page, "")
        if target_t:
            u += "&t=" + str(target_t)
        elif sub_name:
            u += "&class=" + quote(sub_name)
        for k in ("area", "year", "by"):
            if filters.get(k):
                u += f"&{k}=" + quote(str(filters[k]))
        return self._fetch_json(u)

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tab_id = str(tid or "")
        filters = extend if isinstance(extend, dict) else {}
        src = self.srcMap.get(str(filters.get("site") or ""), self.SOURCES[0])
        maps = self.CLASS_SNAPSHOT.get(src["name"]) or {"subMap": {}, "tabToTid": {}, "tabToFirstSub": {}}
        sub_map = maps.get("subMap") or {}
        sub_name = str(filters.get("sub") or "")
        real_t = ""
        if sub_name:
            real_t = sub_map.get(sub_name) or next((v for k, v in sub_map.items() if sub_name in k or k in sub_name), "")
        else:
            real_t = (maps.get("tabToTid") or {}).get(tab_id, "")
        data = self._fetch_category_page(src, page, real_t, sub_name, filters)
        cards = self._cards(data, src)
        if not cards:
            fb = (maps.get("tabToFirstSub") or {}).get(tab_id, "")
            if fb and fb != real_t:
                data = self._fetch_category_page(src, page, fb, sub_name, filters)
                cards = self._cards(data, src)
        if not cards:
            data = self._fetch_json(self._fill(self._src_api(src), page, ""))
            cards = self._cards(data, src)
        if not cards:
            return self._empty(page)
        pagecount, total = self._page_fields(data, page, cards)
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        targets = [s for s in self.SOURCES if s.get("api") and s.get("kind") == "direct"][:4]
        out, seen = [], set()
        for src in targets:
            data = self._fetch_json(self._fill(self._src_api(src), page, quote(keyword)))
            if isinstance(data, dict) and isinstance(data.get("list"), list):
                for row in data["list"]:
                    card = self._card(row, src)
                    if not card:
                        continue
                    dedupe_key = card["vod_name"] + "|" + str(row.get("vod_year") or "")
                    if dedupe_key in seen:
                        continue
                    seen.add(dedupe_key)
                    out.append(card)
        return {"list": out, "page": page, "pagecount": page + 1, "limit": PAGE_SIZE, "total": 0} if out else self._empty(page)

    def _split_groups(self, from_s, url_s):
        fs = [x.strip() for x in str(from_s or "").split("$$$")]
        us = str(url_s or "").split("$$$")
        out = [(fs[j] if j < len(fs) else "", u.strip()) for j, u in enumerate(us) if (u or "").strip()]
        return out or [("", str(url_s or ""))]

    def _is_direct(self, s):
        return urlsplit(str(s or "")).path.lower().endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv"))

    def _tier_of(self, src, note, sample):
        best = src.get("q") or "HD"
        hay = ((note or "") + " " + (sample or "") + " " + (src.get("name") or "")).upper()
        for marker, tier in (("4K", "4K"), ("2160P", "4K"), ("2K", "2K"), ("1440P", "2K"), ("1080P", "1080P"), ("720P", "720P"), ("FHD", "1080P"), ("HD", "HD")):
            if marker in hay and self.RANK.get(tier, 0) > self.RANK.get(best, 0):
                best = tier
        return best

    def _mk_lines(self, src, item, score):
        lines = []
        for note, grp in self._split_groups(item.get("vod_play_from") or "", item.get("vod_play_url") or ""):
            m = re.search(r"\$([^$#]+)", grp)
            sample = m.group(1) if m else ""
            tier = self._tier_of(src, note, sample)
            lines.append({"name": tier + "·" + src["name"], "grp": grp, "tier": tier, "direct": self._is_direct(sample), "score": score, "src_name": src["name"]})
        return lines

    def _norm_text(self, t):
        return re.sub(r"[\s\-_\u00b7:\uff1a,\uff0c.\u3002()\uff08\uff09\[\]!\uff01?\uff1f'\x22]+", "", str(t or "")).lower()

    def _score_match(self, want, got, wy, gy):
        a, b = self._norm_text(want), self._norm_text(got)
        if not a or not b:
            return -1
        if a == b:
            s = 100
        elif b.startswith(a) or a.startswith(b):
            s = 85
        elif b in a or a in b:
            s = 70
        else:
            return -1
        if wy and gy:
            try:
                dy = abs(int(str(wy)[:4]) - int(str(gy)[:4]))
                s += 8 if dy == 0 else (4 if dy <= 1 else -25)
            except Exception:
                pass
        return s

    def _cross_source(self, src, name, year):
        try:
            r = self._fetch_json(self._fill(self._src_api(src), 1, quote(name)))
            if not isinstance(r, dict) or not isinstance(r.get("list"), list) or not r["list"]:
                return None
            best, bs = None, 0
            for it in r["list"][:5]:
                sc = self._score_match(name, it.get("vod_name") or "", year, str(it.get("vod_year") or ""))
                if sc > bs:
                    bs, best = sc, it
            if not best or bs < 75:
                return None
            api2 = self._src_api2(src)
            if not api2:
                return None
            det = self._fetch_json(api2.replace("[ID]", str(best.get("vod_id"))))
            if not isinstance(det, dict) or not isinstance(det.get("list"), list) or not det["list"]:
                return None
            item0 = det["list"][0]
            return {"score": bs, "src": src, "item": item0} if item0.get("vod_play_url") else None
        except Exception:
            return None

    def _clean(self, value):
        text = re.sub(r"<[^>]+>", "", str(value if value is not None else ""))
        return re.sub(r"\s+", " ", text).strip()

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _summary_field(self, value):
        return re.sub(r"\s+", " ", str(value or "")).strip().replace("导演", "导·演")

    def _clean_intro(self, raw):
        kept = [re.sub(r"\s+", " ", l).strip() for l in str(raw or "").split("\n") if re.sub(r"\s+", " ", l).strip() and "导演" not in l and not COUNT_PATTERN.search(l)]
        body = " ".join(kept).strip()
        return "" if (not body or "导演" in body or COUNT_PATTERN.search(body)) else body

    def _structured_body(self, title, category, source_name, number, related_names):
        segments = [
            "标题：" + self._summary_field(title),
            ("分类：" + self._summary_field(category)) if category else "",
            "片源：" + self._summary_field(source_name),
            "编号：" + self._summary_field(number),
        ]
        names = [self._summary_field(n) for n in related_names[:6] if self._summary_field(n)]
        if names:
            segments.append("相关推荐：" + "、".join(names))
        kept = [s for s in segments if s and not COUNT_PATTERN.search(s)]
        body = " · ".join(kept)
        return "" if ("导演" in body or COUNT_PATTERN.search(body)) else body

    def _detail(self, video_id):
        vod_id = str(video_id or "")
        if not vod_id:
            raise ValueError("empty video id")
        src, vid = self.SOURCES[0], vod_id
        if "@" in vod_id:
            nm, rest = vod_id.split("@", 1)
            src, vid = self.srcMap.get(nm, self.SOURCES[0]), rest
        api2 = self._src_api2(src)
        if not api2:
            raise RuntimeError("该线路无详情接口")
        data = self._fetch_json(api2.replace("[ID]", vid))
        if data is None:
            raise RuntimeError("详情接口异常")
        if not isinstance(data, dict) or not isinstance(data.get("list"), list) or not data["list"]:
            raise ValueError("未找到该视频")
        main = data["list"][0]
        name, year = str(main.get("vod_name") or ""), str(main.get("vod_year") or "")
        lines = self._mk_lines(src, main, 100)
        cands = [s0 for s0 in self.SOURCES if s0["name"] != src["name"] and s0.get("api2") and s0.get("kind") == "direct"][:3]
        for cand in cands:
            got = self._cross_source(cand, name, year)
            if got:
                lines.extend(self._mk_lines(got["src"], got["item"], got["score"]))
        lines.sort(key=lambda x: (-self.RANK.get(x["tier"], 0), 0 if x["direct"] else 1, -x["score"]))
        play_from, play_url = [], []
        for line in lines[:6]:
            eps = []
            for seg in str(line["grp"] or "").split("#"):
                seg = seg.strip()
                if not seg:
                    continue
                t, u = (seg.split("$", 1) if "$" in seg else ("正片", seg))
                u = (u or "").strip().replace("#", "%23").replace("$", "%24")
                if u:
                    eps.append("%s$%s" % ((t or "").strip().replace("$", "").replace("#", "") or "正片", u))
            if eps:
                play_from.append(line["name"])
                play_url.append("#".join(eps))
        if not play_from:
            raise RuntimeError("详情无播放线路，接口异常")
        remarks = str(main.get("vod_remarks") or "")
        meta = (year + " " + remarks).strip()
        type_name = str(main.get("type_name") or "").strip() or next((t.strip() for t in re.split(r"[,，、]", str(main.get("vod_class") or "")) if t.strip()), "")
        cover = self._fix_pic(main.get("vod_pic") or "")
        content_lines = self._brand_block()
        body = self._clean_intro(self._clean(main.get("vod_content") or "")) or self._structured_body(name, type_name, src["name"], vid, [])
        if body:
            content_lines.append(body)
        vod = {
            "vod_id": vod_id, "vod_name": name, "vod_pic": cover, "vod_bg": cover,
            "vod_background": cover, "vod_banner": cover, "vod_year": year,
            "vod_actor": self.brandActor, "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(play_from), "vod_play_url": "$$$".join(play_url),
            "type_name": type_name,
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = [item for r in responses for item in r.get("list", [])]
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _parse_url(self, token_url, prefer):
        if not token_url:
            return ""
        cands = [p for p in self.PARSERS if prefer and prefer in p["api"]] + [p for p in self.PARSERS if not (prefer and prefer in p["api"])]
        for p in cands:
            txt = self._fetch_text(p["api"] + token_url)
            if not txt:
                continue
            for m in re.finditer(r'"(url|Url|URL|play_url|data)"\s*:\s*"([^"]+)"', txt):
                v = m.group(2).replace("\\/", "/")
                if re.search(r"\.(m3u8|mp4)", v, re.I):
                    return v
            m2 = re.search(r"https?://[^\"'\s<>]+?\.(m3u8|mp4)[^\"'\s<>]*", txt.replace("\\/", "/"))
            if m2:
                return m2.group(0)
        return ""

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        src_name = flag.split("·", 1)[1] if ("·" in str(flag or "")) else ""
        headers = {"User-Agent": self.ua}
        if raw:
            headers["Referer"] = self._origin(raw) + "/"
        if self._is_direct(raw):
            return self._play_result(raw, headers)
        src = self.srcMap.get(src_name)
        prefer = (src.get("parser") if src else "") or next((ph for prefix, ph in self.TOKEN_PARSERS if raw.startswith(prefix)), "")
        real = self._parse_url(raw, prefer)
        return self._play_result(real, headers) if real else {"parse": 1, "playUrl": "", "url": raw, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
