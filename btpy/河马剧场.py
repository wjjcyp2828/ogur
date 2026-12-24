# 河马剧场 FongMi 爬虫 v1.1.0（Rocky，2026-12-02） - requests.Session 原生改写版
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
import urllib.parse
import uuid
import zlib
from urllib.parse import urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 15
SEARCH_PAGE_SIZE = 10
COUNT_COPY_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)")


def format_remarks(brand, meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "河马剧场"
        self.siteUrl = "https://www.kuaikaw.cn"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶河马专线"
        self.posterRatio = 0.75
        self.pageSize = PAGE_SIZE
        self.uaApp = "okhttp/4.12.0"
        self.uaWeb = (
            "Mozilla/5.0 (Linux; Android 14; 23127PN0CC) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"
        )
        self.portal = "https://freevideo.zqqds.cn/free-video-portal/portal/"
        self.channel = "HMJC1000004"
        self.signKey = "1pQ86jdDNQR584CmGICPnfdzydOLfU/EebtAKkZ5jkE="
        self.options = {}
        self.tmpid = ""
        self.utdid = ""
        self.install = 0
        self.uid = ""
        self._session = requests.Session()
        self.classes = [
            {"type_id": "all", "type_name": "全部"},
            {"type_id": "t1170", "type_name": "青春"},
            {"type_id": "t1165", "type_name": "女帝"},
            {"type_id": "t839", "type_name": "民国"},
            {"type_id": "t589-1175", "type_name": "萌宝"},
            {"type_id": "t442", "type_name": "超能"},
            {"type_id": "t462", "type_name": "甜宠"},
            {"type_id": "t1705-1712", "type_name": "种田"},
            {"type_id": "t585", "type_name": "豪门恩怨"},
            {"type_id": "t1162", "type_name": "求生"},
            {"type_id": "t1646-1650", "type_name": "2D漫"},
            {"type_id": "t1701-1715", "type_name": "乡村"},
            {"type_id": "t1166", "type_name": "反派"},
            {"type_id": "t1125", "type_name": "寻亲"},
            {"type_id": "t1144-1172", "type_name": "读心术"},
            {"type_id": "t1427", "type_name": "律政"},
            {"type_id": "t1713", "type_name": "灵异"},
            {"type_id": "t1700", "type_name": "宫女"},
            {"type_id": "t943", "type_name": "职场商战"},
            {"type_id": "t1102", "type_name": "古装仙侠"},
            {"type_id": "t840-1101", "type_name": "权谋"},
            {"type_id": "t1716", "type_name": "追夫火葬场"},
            {"type_id": "t1185", "type_name": "青梅竹马"},
            {"type_id": "t1696-1697", "type_name": "仿真人动态漫"},
            {"type_id": "t1094", "type_name": "神话"},
            {"type_id": "t1297", "type_name": "女高手下山"},
            {"type_id": "t1160", "type_name": "竞赛"},
            {"type_id": "t717", "type_name": "欢喜冤家"},
            {"type_id": "t716-722", "type_name": "年代剧"},
            {"type_id": "t1710", "type_name": "赘婿"},
            {"type_id": "t1707", "type_name": "偷听心声"},
            {"type_id": "t1711", "type_name": "废柴"},
            {"type_id": "t917", "type_name": "喜剧"},
            {"type_id": "t1698", "type_name": "公主"},
            {"type_id": "t1179", "type_name": "古穿今"},
            {"type_id": "t1702-1714", "type_name": "末世"},
            {"type_id": "t835", "type_name": "亲情剧"},
            {"type_id": "t918-1149", "type_name": "致富"},
            {"type_id": "t721", "type_name": "奇幻脑洞"},
            {"type_id": "t1153-1173", "type_name": "战神"},
            {"type_id": "t476", "type_name": "强者回归"},
            {"type_id": "t1159-1706", "type_name": "系统"},
            {"type_id": "t1076-1100", "type_name": "励志"},
            {"type_id": "t715", "type_name": "现代奇幻"},
            {"type_id": "t416-1708", "type_name": "复仇"},
            {"type_id": "t1174", "type_name": "毒士"},
            {"type_id": "t1293", "type_name": "追妻火葬场"},
            {"type_id": "t719", "type_name": "马甲"},
            {"type_id": "t1148", "type_name": "王妃"},
            {"type_id": "t837", "type_name": "亲情"},
            {"type_id": "t472", "type_name": "小人物"},
            {"type_id": "t1074", "type_name": "无敌"},
            {"type_id": "t1156", "type_name": "职场"},
            {"type_id": "t1167", "type_name": "弃少"},
            {"type_id": "t1292", "type_name": "世情"},
            {"type_id": "t1154", "type_name": "功夫"},
            {"type_id": "t1183", "type_name": "破镜重圆"},
            {"type_id": "t1699", "type_name": "皇后"},
            {"type_id": "t445-470", "type_name": "悬疑"},
            {"type_id": "t444", "type_name": "古装"},
            {"type_id": "t1694-1695", "type_name": "小说漫"},
            {"type_id": "t1298", "type_name": "玄学"},
            {"type_id": "t720", "type_name": "玄幻仙侠"},
            {"type_id": "t1155-1169", "type_name": "轻松"},
            {"type_id": "t1181", "type_name": "包租公"},
            {"type_id": "t1301", "type_name": "庶女"},
            {"type_id": "t1098", "type_name": "戏曲歌舞"},
            {"type_id": "t417-464", "type_name": "逆袭"},
            {"type_id": "t590", "type_name": "民国剧"},
            {"type_id": "t1176", "type_name": "迪化"},
            {"type_id": "t1099", "type_name": "战争"},
            {"type_id": "t1157-1168", "type_name": "替身"},
            {"type_id": "t1302", "type_name": "原配"},
            {"type_id": "t1171", "type_name": "神眼"},
            {"type_id": "t1115-1589", "type_name": "漫剧"},
            {"type_id": "t1073", "type_name": "长生"},
            {"type_id": "t438", "type_name": "神医"},
            {"type_id": "t1184", "type_name": "暗恋"},
            {"type_id": "t1296", "type_name": "换亲"},
            {"type_id": "t463", "type_name": "女性成长"},
            {"type_id": "t1093", "type_name": "抗战谍战"},
            {"type_id": "t1092-1097", "type_name": "电视剧"},
            {"type_id": "t718", "type_name": "穿越时空"},
            {"type_id": "t1124", "type_name": "修仙"},
            {"type_id": "t713", "type_name": "闪婚"},
            {"type_id": "t474", "type_name": "高手下山"},
            {"type_id": "t1182", "type_name": "真假千金"},
            {"type_id": "t1239", "type_name": "中年婚恋"},
            {"type_id": "t1129", "type_name": "都市"},
            {"type_id": "t1303", "type_name": "空间"},
            {"type_id": "t1128", "type_name": "体育"},
            {"type_id": "t1300", "type_name": "嫡女"},
            {"type_id": "t1150", "type_name": "错认"},
            {"type_id": "t1158", "type_name": "鉴宝"},
            {"type_id": "t1164", "type_name": "厨神"},
            {"type_id": "t714-1126", "type_name": "家庭"},
            {"type_id": "t1146", "type_name": "家庭主妇"},
            {"type_id": "t1163", "type_name": "女总裁"},
            {"type_id": "t1152", "type_name": "虐渣"},
            {"type_id": "t475", "type_name": "神豪"},
        ]

    def init(self, extend=""):
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif isinstance(extend, str):
            text = extend.strip()
            if text.startswith("http"):
                options = {"host": text}
            elif text:
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                options = parsed if isinstance(parsed, dict) else {}
        self.options = options
        host = str(options.get("host") or "").strip().rstrip("/")
        if host.startswith("http"):
            self.siteUrl = host
        return None

    def _decode(self, raw, headers):
        if isinstance(raw, str):
            return raw
        data = bytes(raw or b"")
        encoding = ""
        if isinstance(headers, dict):
            for key, value in headers.items():
                if str(key).lower() == "content-encoding":
                    encoding = str(value or "").lower()
                    break
        if data[:2] == b"\x1f\x8b" or "gzip" in encoding:
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        elif "deflate" in encoding:
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return data.decode("utf-8", "ignore")

    def _request(self, url, headers=None, data=None):
        merged = {"Accept-Encoding": "gzip, deflate"}
        if headers:
            merged.update(headers)
        try:
            if data is not None:
                body = data.encode("utf-8") if isinstance(data, str) else data
                resp = self._session.post(
                    url,
                    headers=merged,
                    data=body,
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
            else:
                resp = self._session.get(
                    url,
                    headers=merged,
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
        except Exception:
            return 0, ""
        code = int(resp.status_code or 0)
        if code >= 400:
            return code, ""
        return code, self._decode(resp.content, resp.headers)

    def _pic(self, url):
        u = str(url or "").strip()
        if not re.match(r"^https?://[^\s]+$", u):
            return ""
        return "%s@Referer=%s@User-Agent=%s" % (
            u,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self.uaWeb, safe=""),
        )

    def _clean(self, text):
        if not text:
            return ""
        value = str(text)
        value = re.sub(r"<[^>]+>", " ", value)
        value = value.replace("&nbsp;", " ")
        value = value.replace("&amp;", "&")
        value = value.replace("&quot;", '"')
        value = value.replace("&#39;", "'")
        value = value.replace("&lt;", "<")
        value = value.replace("&gt;", ">")
        return re.sub(r"\s+", " ", value).strip()

    def _count_copy(self, text):
        value = str(text or "")
        return "解析汇聚" in value or bool(COUNT_COPY_RE.search(value))

    def _banned(self, text):
        value = str(text or "")
        return "导演" in value or self._count_copy(value)

    def _clean_desc(self, raw):
        if not raw:
            return ""
        text = str(raw)
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
        kept = []
        for line in text.splitlines():
            clean_line = self._clean(line)
            if not clean_line or self._banned(clean_line):
                continue
            kept.append(clean_line)
        joined = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if not joined or self._banned(joined):
            return ""
        if joined in ("暂无剧情简介", "暂无简介", "无简介", "暂无"):
            return ""
        return joined

    def _summary_field(self, value):
        return self._clean(value).replace("导演", "导·演")

    def _structured_body(self, parts):
        cleaned = []
        for part in parts:
            field = self._summary_field(part)
            if not field or self._count_copy(field):
                continue
            cleaned.append(field)
        while cleaned:
            line = " · ".join(cleaned)
            if not self._banned(line):
                return line
            cleaned.pop()
        return ""

    def _brand_block(self):
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            "━" * 28,
        ]

    def _summary(self, desc, parts):
        lines = self._brand_block()
        body = self._clean_desc(desc) or self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _web_post(self, num, obj):
        if not self.tmpid:
            self.tmpid = "hm" + os.urandom(8).hex()
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        headers = {
            "Content-Type": "application/json",
            "pname": "www.kuaikaw.cn",
            "tmpid": self.tmpid,
            "User-Agent": self.uaWeb,
        }
        for _ in range(2):
            code, text = self._request(self.siteUrl + "/seo/video/" + str(num), headers=headers, data=body)
            if code == 200 and text.strip():
                try:
                    value = json.loads(text)
                except Exception:
                    continue
                if isinstance(value, dict):
                    if value.get("retCode") != 0:
                        raise ValueError("hema web retCode %s" % value.get("retCode"))
                    data = value.get("data")
                    return data if isinstance(data, dict) else {}
        raise ValueError("hema web empty response")

    def _browse_page(self, ids_path, page):
        url = self.siteUrl + "/browse/" + ids_path + "/" + str(page)
        code, text = self._request(url, headers={"User-Agent": self.uaWeb})
        if code == 404:
            return [], 0
        if code < 200 or code >= 300 or not text:
            raise ValueError("hema browse http %s" % code)
        marker = 'id="__NEXT_DATA__"'
        i = text.find(marker)
        if i < 0:
            raise ValueError("hema browse shape")
        j = text.find(">", i)
        k = text.find("</script>", j)
        if j < 0 or k < 0:
            raise ValueError("hema browse shape")
        try:
            data = json.loads(text[j + 1:k])
        except Exception:
            raise ValueError("hema browse shape")
        pp = ((data.get("props") or {}).get("pageProps") or {}) if isinstance(data, dict) else {}
        books = pp.get("bookList") if isinstance(pp.get("bookList"), list) else []
        try:
            pages = int(pp.get("pages") or 0)
        except Exception:
            pages = 0
        return books, pages

    def _book_item(self, book):
        if not isinstance(book, dict):
            return None
        bid = str(book.get("bookId") or "")
        if not bid:
            return None
        parts = []
        if book.get("statusDesc"):
            parts.append(str(book["statusDesc"]))
        try:
            count = int(book.get("totalChapterNum") or 0)
        except Exception:
            count = 0
        if count > 0:
            parts.append("全%s集" % count)
        return {
            "vod_id": bid,
            "vod_name": str(book.get("bookName") or bid),
            "vod_pic": self._pic(book.get("coverWap") or ""),
            "vod_remarks": format_remarks(self.brandName, " · ".join(parts) if parts else "正片"),
            "style": {"type": "rect", "ratio": self.posterRatio},
        }

    def _book_items(self, lst):
        out = []
        for book in (lst if isinstance(lst, list) else []):
            item = self._book_item(book)
            if item:
                out.append(item)
        return out

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _page_result(self, items, page, pagecount, total, page_size):
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": page_size, "total": 0}
        return {"list": items, "page": page, "pagecount": pagecount, "limit": page_size, "total": total}

    def homeContent(self, filter):
        return {"class": [dict(item) for item in self.classes]}

    def homeVideoContent(self):
        try:
            data = self._web_post(6001, {"sourceType": 1, "index": 1})
            return {"list": self._book_items(data.get("bookList"))}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "all")
        try:
            if cid.startswith("t"):
                books, pages = self._browse_page(cid[1:], page)
                items = self._book_items(books)
                if not items:
                    return self._page_result([], page, 1, 0, self.pageSize)
                return self._page_result(items, page, pages if pages > 0 else page + 1, 0, self.pageSize)
            data = self._web_post(6001, {"sourceType": 1, "index": page})
            items = self._book_items(data.get("bookList"))
            if not items:
                return self._page_result([], page, 1, 0, self.pageSize)
            try:
                total_size = int(data.get("totalSize") or 0)
            except Exception:
                total_size = 0
            if total_size > 0:
                return self._page_result(items, page, -(-total_size // self.pageSize), total_size, self.pageSize)
            return self._page_result(items, page, page + 1 if len(items) >= self.pageSize else page, 0, self.pageSize)
        except Exception:
            return self._page_result([], page, 1, 0, self.pageSize)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page, 1, 0, SEARCH_PAGE_SIZE)
        try:
            data = self._web_post(6007, {"sourceType": 1, "keyword": keyword, "index": page})
        except Exception:
            return self._page_result([], page, 1, 0, SEARCH_PAGE_SIZE)
        items = self._book_items(data.get("bookList"))
        if not items:
            return self._page_result([], page, 1, 0, SEARCH_PAGE_SIZE)
        try:
            total_size = int(data.get("totalSize") or 0)
        except Exception:
            total_size = 0
        if total_size > 0:
            return self._page_result(items, page, -(-total_size // SEARCH_PAGE_SIZE), total_size, SEARCH_PAGE_SIZE)
        return self._page_result(items, page, page + 1 if len(items) >= SEARCH_PAGE_SIZE else page, 0, SEARCH_PAGE_SIZE)

    def _portal_raw(self, num, obj):
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        head = {
            "freeflow": 0, "version": "3.14.0", "pname": "com.dz.hmjc",
            "channelCode": self.channel, "utdidTmp": self.utdid, "token": "",
            "utdid": self.utdid, "os": "android", "osv": 34, "brand": "Xiaomi",
            "model": "23127PN0CC", "manu": "Xiaomi", "userId": self.uid,
            "launch": "", "mchid": self.channel, "nchid": self.channel,
            "session1": "", "session2": "", "startScene": "", "recSwitch": False,
            "ds": 0, "installTime": self.install, "p": 67, "nonce": nonce,
            "timeZone": "Asia/Shanghai", "timestamp": ts,
        }
        sign_input = (ts + "\n" + nonce + "\n" + body).encode("utf-8")
        sign = base64.b64encode(
            hmac.new(self.signKey.encode("utf-8"), sign_input, hashlib.sha256).digest()
        ).decode("utf-8")
        headers = {
            "alg": "HG45LKBS",
            "sign": sign,
            "datas": json.dumps(head, ensure_ascii=False, separators=(",", ":")),
            "wetruwtty": "mhdfiheowjfcslkjfwojo636",
            "X-Request-ID": str(uuid.uuid4()),
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": self.uaApp,
        }
        code, text = self._request(self.portal + str(num), headers=headers, data=body)
        if code < 200 or code >= 300:
            raise ValueError("hema portal http %s" % code)
        if not text.strip():
            raise ValueError("hema portal empty")
        try:
            return json.loads(text)
        except Exception:
            raise ValueError("hema portal bad json")

    def _load_identity(self, force_new):
        if not self.utdid:
            self.utdid = base64.b64encode(os.urandom(18)).decode("utf-8")
        if not self.install:
            self.install = int(time.time() * 1000) - 86400000
        if force_new:
            self.uid = ""
        if not self.uid:
            resp = self._portal_raw(1103, {
                "oaid": "", "requestType": 0, "activeType": 1, "isFirstLaunch": True,
                "showPreference": 0, "todayLaunchNums": 1, "launchTime": int(time.time() * 1000),
                "scDistinctId": "", "deviceType": "Android", "systemVersion": "14",
                "excludeSplashAd": 1,
            })
            uid = ""
            if isinstance(resp, dict):
                uid = str(resp.get("userId") or (resp.get("data") or {}).get("userId") or "")
            if not isinstance(resp, dict) or resp.get("code") != 0 or not uid:
                raise ValueError("hema identity failed")
            self.uid = uid

    def _portal(self, num, obj):
        self._load_identity(False)
        resp = self._portal_raw(num, obj)
        if not isinstance(resp, dict) or resp.get("code") != 0:
            self._load_identity(True)
            resp = self._portal_raw(num, obj)
        if not isinstance(resp, dict) or resp.get("code") != 0:
            raise ValueError("hema portal rejected %s" % (resp.get("code") if isinstance(resp, dict) else None))
        return resp

    def _detail(self, video_id):
        bid = str(video_id or "")
        if not bid:
            raise ValueError("empty video id")
        resp = self._portal(1131, {"bookId": bid})
        data = resp.get("data") or {}
        info = data.get("videoInfo") or {}
        raw_chapters = list(data.get("chapterList") or [])

        def chapter_index(chapter):
            try:
                return int((chapter or {}).get("chapterIndex") or 0)
            except Exception:
                return 0

        raw_chapters.sort(key=chapter_index)
        parts = []
        for chapter in raw_chapters:
            if not isinstance(chapter, dict) or not chapter.get("chapterId"):
                continue
            idx = chapter_index(chapter) or (len(parts) + 1)
            name = str(chapter.get("chapterName") or ("第%s集" % idx)).replace("$", "").replace("#", "")
            value = json.dumps({"bid": bid, "cid": str(chapter["chapterId"])}, separators=(",", ":"))
            parts.append("%s$%s" % (name, value))
        if not parts:
            raise ValueError("未找到该视频")
        try:
            total = int(info.get("updateNum") or 0) or len(parts)
        except Exception:
            total = len(parts)
        name = str(info.get("bookName") or bid)
        intro = str(info.get("introduction") or "")
        tag_names = []
        for tag in (info.get("bookTags") if isinstance(info.get("bookTags"), list) else []):
            tag_name = self._clean(tag.get("name") or tag.get("tagName") or "" if isinstance(tag, dict) else (tag or ""))
            if tag_name and tag_name not in tag_names:
                tag_names.append(tag_name)
        category_name = "、".join(tag_names[:3]) if tag_names else "短剧"
        poster = str(info.get("coverWap") or info.get("coverCutWap") or "")
        vod = {
            "vod_id": bid,
            "vod_name": name,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, "全%s集" % total),
            "vod_content": self._summary(intro, [
                "标题：%s" % name,
                "分类：%s" % category_name,
                "片源：%s" % self.lineName,
                "编号：%s" % bid,
            ]),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(parts),
            "type_name": "短剧",
            "style": {"type": "rect", "ratio": self.posterRatio},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _format_for(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return "" if path.endswith((".m3u8", ".mp4", ".flv", ".ts")) else "hls"

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        bid = cid = ""
        try:
            parsed = json.loads(str(id or ""))
            if isinstance(parsed, dict):
                bid = str(parsed.get("bid") or "")
                cid = str(parsed.get("cid") or "")
        except Exception:
            pass
        if not bid or not cid:
            return {"parse": 0, "url": ""}
        try:
            resp = self._portal(1139, {
                "alg": "HG45LKBS", "bookId": bid, "chapterIds": [cid],
                "unClockType": "load", "chapterId": cid, "tierPlaySource": "",
                "resolutionRate": "720P", "preview": 0, "commentType": 2,
                "topComments": 0, "continuousAd": 0,
            })
        except Exception:
            return {"parse": 0, "url": ""}
        data = resp.get("data") or {}
        infos = data.get("chapterInfo") or []
        info = infos[0] if infos and isinstance(infos[0], dict) else {}
        content = info.get("content") or {}
        cands = []
        for cand in [content.get("mp4Url")] + (content.get("mp4SwitchUrl") if isinstance(content.get("mp4SwitchUrl"), list) else []):
            if isinstance(cand, str) and cand and cand not in cands:
                cands.append(cand)
        if not cands:
            return {"parse": 0, "url": ""}
        url = next((c for c in cands if ".720p." in c), "") or next((c for c in cands if "720p" in c), "") or cands[0]
        result = {"parse": 0, "url": url, "header": {"User-Agent": self.uaWeb}}
        media_format = self._format_for(url)
        if media_format:
            result["format"] = media_format
        return result

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass
        return None
