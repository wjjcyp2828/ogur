# -*- coding: utf-8 -*-
# 非凡资源 通用爬虫（兼容 FongMi 与 OK影视标准版）
import gzip
import json
import re
import sys
import zlib
from urllib.parse import quote, urlsplit

sys.path.append('..')
import requests
from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "非凡资源"
        self.siteUrl = "https://api.ffzyapi.com"
        self.apiPath = "/api.php/provide/vod/"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "蝴蝶专线"
        self.posterRatio = 0.71
        self.pageSize = 20
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
        self.options = {}
        self.years = [str(y) for y in range(2026, 1969, -1)]
        self.movieAreas = [
            "大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国", "德国",
            "泰国", "印度", "意大利", "西班牙", "加拿大", "其他"
        ]
        self.movieClasses = [
            "喜剧", "爱情", "恐怖", "动作", "科幻", "剧情", "战争", "警匪", "犯罪",
            "动画", "奇幻", "武侠", "冒险", "枪战", "悬疑", "惊悚", "青春", "古装",
            "历史", "运动", "儿童"
        ]
        self.tvClasses = [
            "古装", "战争", "青春偶像", "喜剧", "家庭", "犯罪", "动作", "奇幻",
            "剧情", "历史", "网剧"
        ]
        self.movieIds = ["6", "7", "8", "9", "10", "11", "12", "20", "34"]
        self.tvIds = ["13", "14", "15", "16", "21", "22", "23", "24", "36"]
        self.classes = [
            {"type_id": "6", "type_name": "动作片"},
            {"type_id": "7", "type_name": "喜剧片"},
            {"type_id": "8", "type_name": "爱情片"},
            {"type_id": "9", "type_name": "科幻片"},
            {"type_id": "10", "type_name": "恐怖片"},
            {"type_id": "11", "type_name": "剧情片"},
            {"type_id": "12", "type_name": "战争片"},
            {"type_id": "13", "type_name": "国产剧"},
            {"type_id": "14", "type_name": "香港剧"},
            {"type_id": "15", "type_name": "韩国剧"},
            {"type_id": "16", "type_name": "欧美剧"},
            {"type_id": "20", "type_name": "记录片"},
            {"type_id": "21", "type_name": "台湾剧"},
            {"type_id": "22", "type_name": "日本剧"},
            {"type_id": "23", "type_name": "海外剧"},
            {"type_id": "24", "type_name": "泰国剧"},
            {"type_id": "25", "type_name": "大陆综艺"},
            {"type_id": "26", "type_name": "港台综艺"},
            {"type_id": "27", "type_name": "日韩综艺"},
            {"type_id": "28", "type_name": "欧美综艺"},
            {"type_id": "29", "type_name": "国产动漫"},
            {"type_id": "30", "type_name": "日韩动漫"},
            {"type_id": "31", "type_name": "欧美动漫"},
            {"type_id": "32", "type_name": "港台动漫"},
            {"type_id": "33", "type_name": "海外动漫"},
            {"type_id": "34", "type_name": "伦理片"},
            {"type_id": "36", "type_name": "短剧"}
        ]

    def getName(self):
        return self.siteName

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
        return None

    def _req_once(self, url, headers, timeout_ms=TIMEOUT_MS):
        timeout_sec = max(1, int(timeout_ms / 1000)) if timeout_ms else 8
        if hasattr(self, "fetch"):
            try:
                r = self.fetch(url, headers=headers, timeout=timeout_sec)
                if r is not None:
                    code = int(getattr(r, "status_code", 200) or 200)
                    content = getattr(r, "content", None)
                    if content is None:
                        content = (getattr(r, "text", "") or "").encode("utf-8", "ignore")
                    return {"code": code, "content": content, "headers": getattr(r, "headers", {}) or {}, "error": ""}
            except Exception:
                pass
        if hasattr(self, "net") and hasattr(self.net, "req"):
            resp = self.net.req(url, {"headers": headers, "timeout": timeout_ms, "buffer": 3})
            if isinstance(resp, dict):
                return resp
        r = requests.get(url, headers=headers, timeout=timeout_sec)
        return {"code": r.status_code, "content": r.content, "headers": r.headers, "error": ""}

    def _fetch(self, target_url):
        if not target_url:
            return {"code": 0, "text": "", "err": ""}
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": "application/json",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        last_err = ""
        for attempt in range(2):
            try:
                resp = self._req_once(target_url, headers, timeout_ms=TIMEOUT_MS)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "err": last_err}
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "err": last_err}
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
                if not enc:
                    enc = headers_out.get("content-encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif enc == "deflate":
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
                text = raw.decode("utf-8", errors="ignore")
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                return {"code": code, "text": text, "err": "HTTP %s" % code}
            return {"code": code, "text": text, "err": ""}
        return {"code": -1, "text": "", "err": last_err}

    def _api(self, query):
        res = self._fetch(self.siteUrl + self.apiPath + query)
        if res.get("code") == -1:
            raise RuntimeError("接口请求失败：%s" % (res.get("err") or "网络错误"))
        if not 200 <= res.get("code", 0) < 300:
            raise RuntimeError("接口请求失败：HTTP %s" % res.get("code"))
        text = res.get("text", "")
        if not text:
            raise RuntimeError("接口返回为空")
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError("接口返回格式错误")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回格式错误")
        if data.get("code") is not None:
            try:
                api_code = int(data.get("code") or 0)
            except Exception:
                api_code = 0
            if api_code != 1:
                msg = self._clean(data.get("msg") or "")
                if msg:
                    raise RuntimeError("接口返回错误：%s" % msg)
                raise RuntimeError("接口返回错误：code=%s" % api_code)
        return data

    def _clean(self, value):
        if value is None:
            return ""
        text = re.sub(r"<[^>]+>", "", str(value))
        text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&amp;", "&")
        text = text.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _clean_desc(self, value):
        text = self._clean(value)
        if text in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介"):
            return ""
        return text

    def _split_list(self, value):
        out = []
        for part in str(value or "").split(","):
            item = self._clean(part)
            if item and item != "暂无":
                out.append(item)
        return out

    def _group_of(self, tid):
        if tid in self.movieIds:
            return "movie"
        if tid in self.tvIds:
            return "tv"
        return "other"

    def _valid(self, value, allowed):
        text = str(value or "")
        if text and text in allowed:
            return text
        return ""

    def _option_rows(self, values):
        rows = [{"n": "全部", "v": ""}]
        for value in values:
            rows.append({"n": value, "v": value})
        return rows

    def _filters_for(self, tid):
        rows = [{
            "key": "year",
            "name": "按年份",
            "init": "",
            "value": self._option_rows(self.years)
        }]
        group = self._group_of(tid)
        if group == "movie":
            rows.append({
                "key": "area",
                "name": "按地区",
                "init": "",
                "value": self._option_rows(self.movieAreas)
            })
            rows.append({
                "key": "class",
                "name": "按类型",
                "init": "",
                "value": self._option_rows(self.movieClasses)
            })
        elif group == "tv":
            rows.append({
                "key": "class",
                "name": "按类型",
                "init": "",
                "value": self._option_rows(self.tvClasses)
            })
        return rows

    def _card(self, item):
        if not isinstance(item, dict):
            return None
        vod_id = item.get("vod_id")
        if vod_id is None or str(vod_id) == "":
            return None
        title = self._clean(item.get("vod_name") or "")
        if not title:
            return None
        card = {
            "vod_id": str(vod_id),
            "vod_name": title,
            "vod_pic": item.get("vod_pic") if isinstance(item.get("vod_pic"), str) else "",
            "vod_remarks": format_remarks(self.brandName, self._clean(item.get("vod_remarks") or "")),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }
        year = item.get("vod_year")
        if year is not None and str(year) != "":
            card["vod_year"] = str(year)
        return card

    def _cards(self, data):
        out = []
        seen = {}
        items = data.get("list") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return out
        for item in items:
            card = self._card(item)
            if card and card["vod_id"] not in seen:
                seen[card["vod_id"]] = True
                out.append(card)
        return out

    def _empty_page(self, page):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": self.pageSize,
            "total": 0
        }

    def _page_result(self, data, page):
        cards = self._cards(data)
        pagecount = 0
        total = 0
        if isinstance(data, dict):
            try:
                pagecount = int(data.get("pagecount") or 0)
            except Exception:
                pagecount = 0
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
        if not cards:
            return {
                "list": [],
                "page": page,
                "pagecount": pagecount if pagecount >= 1 else 1,
                "limit": self.pageSize,
                "total": 0
            }
        if pagecount < 1:
            pagecount = page
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": self.pageSize,
            "total": total
        }

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            filters = {}
            for item in self.classes:
                filters[item["type_id"]] = self._filters_for(item["type_id"])
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        try:
            data = self._api("?ac=videolist&pg=1")
        except Exception:
            return {"list": []}
        return {"list": self._cards(data)}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "")
        page = self._page_num(pg)
        known = False
        for item in self.classes:
            if item["type_id"] == tid:
                known = True
                break
        if not known:
            return self._empty_page(page)
        extend = extend if isinstance(extend, dict) else {}
        group = self._group_of(tid)
        year = self._valid(extend.get("year"), self.years)
        area = ""
        cls = ""
        if group == "movie":
            area = self._valid(extend.get("area"), self.movieAreas)
            cls = self._valid(extend.get("class"), self.movieClasses)
        elif group == "tv":
            cls = self._valid(extend.get("class"), self.tvClasses)
        query = "?ac=videolist&t=%s&pg=%s" % (quote(tid, safe=""), page)
        if year:
            query += "&year=%s" % quote(year, safe="")
        if area:
            query += "&area=%s" % quote(area, safe="")
        if cls:
            query += "&class=%s" % quote(cls, safe="")
        try:
            data = self._api(query)
        except Exception:
            return self._empty_page(page)
        return self._page_result(data, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = self._clean(key or "")
        if not keyword:
            return self._empty_page(page)
        query = "?ac=videolist&wd=%s&pg=%s" % (quote(keyword, safe=""), page)
        try:
            data = self._api(query)
        except Exception:
            return self._empty_page(page)
        return self._page_result(data, page)

    def _parse_play(self, play_url, play_from):
        lines = []
        if not play_url:
            return lines
        texts = str(play_url).split("$$$")
        froms = str(play_from or "").split("$$$")
        for index, text in enumerate(texts):
            episodes = []
            for seg in text.split("#"):
                if not seg:
                    continue
                if "$" in seg:
                    name, url = seg.split("$", 1)
                else:
                    name, url = "", seg
                name = self._clean(name).replace("$", "").replace("#", "").strip()
                url = url.strip()
                if not name:
                    name = "第%s集" % (len(episodes) + 1)
                if not url.startswith("http"):
                    continue
                episodes.append((name, url))
            if not episodes:
                continue
            if not lines:
                line_name = self.lineName
            else:
                from_name = self._clean(froms[index]) if index < len(froms) else ""
                if from_name:
                    line_name = "%s·%s" % (self.lineName, from_name)
                else:
                    line_name = "%s·%s" % (self.lineName, index + 1)
            lines.append((line_name, episodes))
        return lines

    def _brand_block(self):
        return [
            "🦋 蝴蝶影视官方交流群：@tvshare23",
            "当前主站：%s" % self.siteUrl,
            "━" * 28,
            "━" * 7
        ]

    def _detail(self, video_id):
        vid = str(video_id or "")
        if not vid:
            return {"list": [], "msg": "未找到该影片"}
        data = self._api("?ac=videolist&ids=%s" % quote(vid, safe=""))
        items = data.get("list") if isinstance(data, dict) else None
        if not isinstance(items, list) or not items:
            return {"list": [], "msg": "未找到该影片"}
        item = items[0]
        if not isinstance(item, dict):
            return {"list": [], "msg": "未找到该影片"}
        title = self._clean(item.get("vod_name") or "")
        if not title:
            return {"list": [], "msg": "未找到该影片"}
        parsed = self._parse_play(item.get("vod_play_url") or "", item.get("vod_play_from") or "")
        if not parsed:
            return {"list": [], "msg": "该影片暂无播放源"}
        poster = item.get("vod_pic") if isinstance(item.get("vod_pic"), str) else ""
        remarks = self._clean(item.get("vod_remarks") or "")
        cat_name = self._clean(item.get("type_name") or "")
        desc = self._clean_desc(item.get("vod_content") or "")
        lines = self._brand_block()
        if desc:
            lines.append(desc.replace("导演", ""))
        else:
            lines.append("标题：%s" % title)
            if cat_name:
                lines.append("分类：%s" % cat_name)
            lines.append("片源：%s" % self.lineName)
            lines.append("编号：%s" % vid)
        actors = self._split_list(item.get("vod_actor") or "")
        actors.append(self.brandActor)
        play_from = []
        play_url = []
        for line_name, episodes in parsed:
            play_from.append(line_name)
            play_url.append("#".join("%s$%s" % (name, url) for name, url in episodes))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "、".join(actors),
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, remarks),
            "vod_content": "\n".join(lines),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url)
        }
        if cat_name:
            vod["type_name"] = cat_name
        year = item.get("vod_year")
        if year is not None and str(year) != "":
            vod["vod_year"] = str(year)
        area = self._clean(item.get("vod_area") or "")
        if area:
            vod["vod_area"] = area
        tag = self._clean(item.get("vod_class") or "")
        if tag:
            vod["vod_tag"] = tag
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
                return {"list": [], "msg": response.get("msg") or "未找到该影片"}
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        url = str(id or "").strip()
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/"
        }
        if not url:
            return {"parse": 0, "msg": "缺少播放标识"}
        low = url.lower()
        if ".m3u8" in low or ".mp4" in low:
            return {"parse": 0, "url": url, "header": headers}
        if url.startswith("http"):
            return {"parse": 1, "playUrl": "", "url": url, "header": headers}
        return {"parse": 0, "msg": "未找到播放地址"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
