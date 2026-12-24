# 西瓜影视 標準版爬虫（requests.Session()）
import re
import json
import urllib.parse
import requests

from base.spider import Spider

TIMEOUT_S = 8.0
PAGE_SIZE = 20
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CATS = [
    ("movie", "电影"), ("drama", "电视剧"), ("anime", "动漫"), ("variety", "综艺"),
    ("cn-drama", "国产剧"), ("us-drama", "美剧"), ("jp-drama", "日剧"),
    ("kr-drama", "韩剧"), ("th-drama", "泰剧"), ("latest", "最近更新"), ("hot", "热门"),
]

SOURCES = [
    ("bfzy.tv", "https://bfzyapi.com/api.php/provide/vod"),
    ("jszyapi.com", "https://jszyapi.com/api.php/provide/vod"),
    ("360zy.com", "https://360zy.com/api.php/provide/vod"),
    ("wujinzy.com", "https://wujinzy.com/api.php/provide/vod"),
    ("www.moduzy.net", "https://www.moduzy.net/api.php/provide/vod"),
]

PRIMARY_SOURCES = 3

SOURCE_NAMES = {
    "bfzy.tv": "暴风资源",
    "jszyapi.com": "极速资源",
    "wujinzy.com": "无尽资源",
    "360zy.com": "360资源",
    "www.moduzy.net": "魔都资源",
}

LEAF = {
    "movie": {"bfzy.tv": "21", "jszyapi.com": "10", "360zy.com": "7", "wujinzy.com": "7", "www.moduzy.net": "11"},
    "drama": {"bfzy.tv": "31", "jszyapi.com": "3", "360zy.com": "14", "wujinzy.com": "14", "www.moduzy.net": "26"},
    "anime": {"bfzy.tv": "40", "jszyapi.com": "25", "360zy.com": "39", "wujinzy.com": "31", "www.moduzy.net": "1"},
    "variety": {"bfzy.tv": "46", "jszyapi.com": "32", "360zy.com": "35", "wujinzy.com": "26", "www.moduzy.net": "34"},
    "cn-drama": {"bfzy.tv": "31", "jszyapi.com": "20", "wujinzy.com": "13", "360zy.com": "13", "www.moduzy.net": "26"},
    "us-drama": {"bfzy.tv": "32", "jszyapi.com": "3", "wujinzy.com": "16", "360zy.com": "16", "www.moduzy.net": "29"},
    "jp-drama": {"bfzy.tv": "36", "jszyapi.com": "6", "wujinzy.com": "23", "360zy.com": "31", "www.moduzy.net": "31"},
    "kr-drama": {"bfzy.tv": "34", "jszyapi.com": "5", "wujinzy.com": "22", "360zy.com": "15", "www.moduzy.net": "28"},
    "th-drama": {"bfzy.tv": "38", "jszyapi.com": "7", "wujinzy.com": "37", "360zy.com": "33", "www.moduzy.net": "33"},
}

BY_OPTS = [("", "最新上线"), ("hits", "人气热度"), ("score", "口碑评分")]
AREAS = ["大陆", "香港", "台湾", "美国", "日本", "韩国", "泰国", "英国", "欧美"]
YEARS = ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018"]

BRAND_REMARKS = "蝴蝶影视"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"


def format_remarks(*parts):
    out = [str(p).strip() for p in parts if p and str(p).strip()]
    if not out:
        return BRAND_REMARKS
    if BRAND_REMARKS not in out[0]:
        out.insert(0, BRAND_REMARKS)
    return " | ".join(out)


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = "https://www.kanmovie.com.cn"
        self.siteName = "西瓜影视"
        self._ua = DESKTOP_UA
        self.token = ""
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.options = parsed
            except Exception:
                self.options = {}
        host = str(self.options.get("host", "")).strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.siteUrl = host
        self.token = str(self.options.get("token", "")).strip()
        return None

    def _headers(self, referer=""):
        h = {
            "User-Agent": self._ua,
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        if referer:
            h["Referer"] = referer
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch(self, url, referer="", timeout_s=None):
        target_url = str(url or "")
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.get(
                    target_url,
                    headers=self._headers(referer),
                    timeout=timeout_s or TIMEOUT_S,
                )
                code = int(resp.status_code)
                if code in (451, 403, 429) and attempt == 0:
                    continue
                return {"code": code, "text": resp.text or "", "err": "" if 200 <= code < 300 else "HTTP %s" % code}
            except Exception as e:
                last_err = str(e)
        return {"code": -1, "text": "", "err": last_err}

    def _api_proxy(self, target):
        return self.siteUrl + "/api-proxy?url=" + urllib.parse.quote(str(target), safe="")

    def _image_url(self, pic):
        raw = str(pic or "").strip()
        if not raw:
            return ""
        if "#" in raw:
            raw = raw.split("#", 1)[0]
        if raw.startswith(("/api/image", "/")):
            url = self.siteUrl + raw
        elif raw.startswith(("http://", "https://")):
            url = self.siteUrl + "/api/image?url=" + urllib.parse.quote(raw, safe="") + "&w=480"
        else:
            url = self.siteUrl + "/" + raw
        return "%s@Referer=%s&User-Agent=%s" % (
            url,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self._ua, safe=""),
        )

    def _page_result(self, items, page, pagecount=None, total=None):
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        pc = pagecount or (page + 1 if len(items) >= PAGE_SIZE else page)
        result = {"list": items, "page": page, "pagecount": pc, "limit": PAGE_SIZE}
        if total:
            result["total"] = total
        return result

    def _videolist(self, api, params, page):
        query = dict(params, ac="videolist", pg=str(page))
        target = api + "?" + urllib.parse.urlencode(query)
        res = self._fetch(self._api_proxy(target), referer=self.siteUrl + "/")
        if res.get("code", 0) != 200:
            raise RuntimeError("列表请求失败")
        data = json.loads(res.get("text", ""))
        if not isinstance(data, dict) or data.get("code") != 1:
            return [], 0, 0
        return data.get("list") or [], int(data.get("total") or 0), int(data.get("pagecount") or 0)

    def _run_jobs(self, jobs, page):
        results = []
        for skey, api, params in jobs:
            try:
                items, total, pc = self._videolist(api, params, page)
                results.append((skey, items, total, pc, True))
            except Exception:
                results.append((skey, [], 0, 0, False))
        return results

    def _sort_key(self, item, by):
        if by == "hits":
            try:
                return float(item.get("vod_hits") or 0)
            except Exception:
                return 0.0
        if by == "score":
            try:
                return float(item.get("vod_score") or 0)
            except Exception:
                return 0.0
        return str(item.get("vod_time") or "")

    def _card_from_video(self, item, source_key=""):
        if not isinstance(item, dict):
            return None
        api_id = str(item.get("apiId") or "").strip()
        if not api_id:
            vod_id = str(item.get("vod_id") or "").strip()
            if not vod_id:
                return None
            api_id = (source_key + "~" + vod_id) if source_key else vod_id
        title = str(item.get("name") or item.get("vod_name") or "").strip()
        if not title or "[广告" in title or "[廣告" in title:
            return None
        pic = str(item.get("pic") or item.get("vod_pic") or "").strip()
        remarks = str(item.get("remarks") or item.get("vod_remarks") or "").strip()
        return {
            "vod_id": api_id,
            "vod_name": title,
            "vod_pic": self._image_url(pic),
            "vod_remarks": format_remarks(BRAND_REMARKS, remarks),
            "vod_year": str(item.get("year") or item.get("vod_year") or ""),
            "vod_area": str(item.get("area") or item.get("vod_area") or ""),
            "vod_class": str(item.get("typeName") or item.get("type_name") or ""),
            "style": {"type": "rect", "ratio": 0.75},
        }

    def _filter_rows(self):
        return [
            {"key": "by", "name": "排序", "init": "", "value": [{"n": n, "v": v} for v, n in BY_OPTS]},
            {"key": "area", "name": "地区", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": a, "v": a} for a in AREAS]},
            {"key": "year", "name": "年份", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": y, "v": y} for y in YEARS]},
        ]

    def homeContent(self, filter):
        result = {"class": [{"type_id": cid, "type_name": name} for cid, name in CATS]}
        if filter:
            result["filters"] = {cid: self._filter_rows() for cid, _name in CATS}
        return result

    def homeVideoContent(self):
        res = self._fetch(self.siteUrl + "/api/home", referer=self.siteUrl + "/")
        if res.get("code", 0) < 200 or res.get("code", 0) >= 300:
            raise RuntimeError("首页暂时不可用")
        videos = json.loads(res.get("text", "")).get("videos") or []
        cards = [c for item in videos if (c := self._card_from_video(item))][:PAGE_SIZE]
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        tid = str(tid or "movie")
        if tid not in [cid for cid, _ in CATS]:
            tid = "movie"
        area, year, by = str(ext.get("area") or ""), str(ext.get("year") or ""), str(ext.get("by") or "")
        leaf_map = None
        if tid == "latest" and not by:
            by = "time"
        elif tid == "hot" and not by:
            by = "hits"
        else:
            leaf_map = LEAF.get(tid, {})
        merged, seen_ids, pagecount, any_ok = [], set(), 0, False
        for group in (SOURCES[:PRIMARY_SOURCES], SOURCES[PRIMARY_SOURCES:]):
            if len(merged) >= PAGE_SIZE:
                break
            jobs = []
            for skey, api in group:
                params = {}
                if leaf_map and leaf_map.get(skey):
                    params["t"] = leaf_map[skey]
                if area:
                    params["area"] = area
                if year:
                    params["year"] = year
                if by:
                    params["by"] = by
                jobs.append((skey, api, params))
            for skey, items, _total, pc, ok in self._run_jobs(jobs, page):
                any_ok = any_ok or ok
                pagecount = max(pagecount, pc or 0)
                for item in items:
                    card = self._card_from_video(item, skey)
                    if card and card["vod_id"] not in seen_ids:
                        seen_ids.add(card["vod_id"])
                        merged.append((item, card))
        if not any_ok:
            raise RuntimeError("列表请求失败")
        merged.sort(key=lambda pair: self._sort_key(pair[0], by), reverse=True)
        cards = [card for _item, card in merged[:PAGE_SIZE]]
        return self._page_result(cards, page, pagecount=pagecount or (page + 1 if len(cards) >= PAGE_SIZE else page))

    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page)
        lowered = keyword.lower()
        merged, seen_ids, pagecount, any_ok = [], set(), 0, False
        for group_idx, group in enumerate((SOURCES[:PRIMARY_SOURCES], SOURCES[PRIMARY_SOURCES:])):
            if len(merged) >= PAGE_SIZE or (group_idx > 0 and len(merged) >= 5):
                break
            jobs = [(skey, api, {"wd": keyword}) for skey, api in group]
            for skey, items, _total, pc, ok in self._run_jobs(jobs, page):
                any_ok = any_ok or ok
                pagecount = max(pagecount, pc or 0)
                for item in items:
                    if lowered not in str(item.get("vod_name") or item.get("name") or "").lower():
                        continue
                    card = self._card_from_video(item, skey)
                    if card and card["vod_id"] not in seen_ids:
                        seen_ids.add(card["vod_id"])
                        merged.append(card)
        if not any_ok:
            raise RuntimeError("搜索请求失败")
        cards = merged[:PAGE_SIZE]
        return self._page_result(cards, page, pagecount=pagecount or (page + 1 if len(cards) >= PAGE_SIZE else page))

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            home_videos = self._home_videos()
            responses = [self._detail(vid, home_videos) for vid in ids]
            return {"list": [item for r in responses for item in r["list"]]}
        except Exception as e:
            return {"list": [], "msg": str(e)}

    def _home_videos(self):
        res = self._fetch(self.siteUrl + "/api/home", referer=self.siteUrl + "/")
        if 200 <= res.get("code", 0) < 300:
            try:
                videos = json.loads(res.get("text", "")).get("videos")
                return videos if isinstance(videos, list) else []
            except Exception:
                pass
        return []

    def _upstream_detail(self, source_key, vod_id):
        api = dict(SOURCES).get(source_key, "")
        if not api:
            return None
        target = api + "?ac=detail&ids=" + urllib.parse.quote(str(vod_id), safe="")
        res = self._fetch(self._api_proxy(target), referer=self.siteUrl + "/")
        if res.get("code", 0) != 200:
            return None
        try:
            data = json.loads(res.get("text", ""))
            items = data.get("list") or []
            return items[0] if (data.get("code") == 1 and items and isinstance(items[0], dict)) else None
        except Exception:
            return None

    def _video_for_id(self, vid):
        try:
            res = self._fetch(self.siteUrl + "/api/detail-snapshot?id=" + urllib.parse.quote(str(vid), safe=""), referer=self.siteUrl + "/")
            if 200 <= res.get("code", 0) < 300:
                video = json.loads(res.get("text", "")).get("video")
                if isinstance(video, dict) and video.get("name"):
                    return video
        except Exception:
            pass
        source_key, _sep, vod_id = vid.partition("~")
        up = self._upstream_detail(source_key, vod_id)
        if not up or not up.get("vod_name"):
            raise ValueError("未找到该影片")
        content = str(up.get("vod_content") or "").strip()
        return {
            "apiId": vid,
            "sourceKey": source_key,
            "sourceName": SOURCE_NAMES.get(source_key, source_key),
            "vodId": str(up.get("vod_id") or ""),
            "name": str(up.get("vod_name") or "").strip(),
            "pic": str(up.get("vod_pic") or ""),
            "remarks": str(up.get("vod_remarks") or ""),
            "area": str(up.get("vod_area") or ""),
            "year": str(up.get("vod_year") or ""),
            "typeName": str(up.get("type_name") or ""),
            "class": str(up.get("vod_class") or ""),
            "actor": str(up.get("vod_actor") or ""),
            "content": "" if content in ("暂无简介", "暂无介绍", "无") else content,
            "playFrom": str(up.get("vod_play_from") or ""),
            "playUrl": str(up.get("vod_play_url") or ""),
        }

    def _lines(self, name):
        res = self._fetch(self.siteUrl + "/api/detail-lines?name=" + urllib.parse.quote(str(name), safe=""), referer=self.siteUrl + "/")
        if 200 <= res.get("code", 0) < 300:
            try:
                items = json.loads(res.get("text", "")).get("items")
                return items if isinstance(items, list) else []
            except Exception:
                pass
        return []

    def _split_lines(self, play_from, play_url):
        froms = (play_from or "").split("$$$")
        urls = (play_url or "").split("$$$")
        out = []
        for idx, from_name in enumerate(froms):
            if idx >= len(urls):
                break
            eps = [(p.partition("$")[0].strip(), p.partition("$")[2].strip()) for p in urls[idx].split("#") if "$" in p and p.partition("$")[0].strip() and p.partition("$")[2].strip()]
            if eps:
                out.append((from_name.strip(), eps))
        return out

    def _collect_lines(self, lines, seen, parsed, src_key, src_vod, prefix):
        for from_name, eps in parsed:
            key = (src_key, src_vod, from_name)
            if key not in seen:
                seen.add(key)
                lines.append(((prefix + " · " + from_name) if prefix else from_name, eps))

    def _detail(self, api_id, home_videos):
        vid = str(api_id or "").strip()
        if not vid:
            raise ValueError("未找到该影片")
        video = self._video_for_id(vid)
        title = str(video.get("name") or "").strip()
        type_name = str(video.get("typeName") or "").strip()
        video_year = str(video.get("year") or "")
        lines, seen = [], set()
        for item in self._lines(title):
            if not isinstance(item, dict) or (item.get("year") and video_year and str(item.get("year")) != video_year):
                continue
            parsed_item = self._split_lines(item.get("playFrom"), item.get("playUrl"))
            if parsed_item:
                self._collect_lines(lines, seen, parsed_item, str(item.get("sourceKey") or ""), str(item.get("vodId") or ""), str(item.get("sourceName") or "").strip())
        self._collect_lines(lines, seen, self._split_lines(video.get("playFrom"), video.get("playUrl")), str(video.get("sourceKey") or ""), str(video.get("vodId") or ""), "")
        play_from_parts = [("蝴蝶专线" if idx == 0 else disp) for idx, (disp, _eps) in enumerate(lines)]
        play_url_parts = ["#".join(en + "$" + eu for en, eu in eps) for _disp, eps in lines]
        related = [c for c in (home_videos or []) if isinstance(c, dict) and str(c.get("typeName") or "") == type_name and str(c.get("apiId") or "") != str(video.get("apiId") or "") and str(c.get("name") or "") != title][:8]
        if related:
            play_from_parts.append("相关推荐")
            play_url_parts.append("#".join(str(c.get("apiId") or "") + "@@@" + str(c.get("name") or "") for c in related))
        if not play_url_parts:
            raise RuntimeError("该影片暂无播放线路")
        pic_url = self._image_url(str(video.get("pic") or "").strip())
        actor_raw = str(video.get("actor") or "").strip()
        summary = str(video.get("content") or "").strip()[:600]
        if "导演" in summary:
            summary = ""
        body = summary or "\n".join([title] + ([f"分类：{type_name}"] if type_name else []) + [f"片源：{self.siteUrl}", f"编号：{vid}"] + [str(c.get("name") or "") for c in related[:6]])
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic_url,
            "vod_bg": pic_url,
            "vod_background": pic_url,
            "vod_banner": pic_url,
            "vod_year": video_year,
            "vod_area": str(video.get("area") or ""),
            "vod_actor": (actor_raw + " " + BRAND_ACTOR) if actor_raw else BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks(BRAND_REMARKS, str(video.get("remarks") or "").strip()),
            "vod_content": "\n".join(["🦋 蝴蝶影视官方交流群：@tvshare23", "当前主站：" + self.siteUrl, "━" * 28, "━" * 7, body]),
            "vod_play_from": "$$$".join(play_from_parts),
            "vod_play_url": "$$$".join(play_url_parts),
        }
        if type_name:
            vod["vod_class"] = type_name
        return {"list": [vod]}

    def _extract_media(self, text, page_url):
        body = text or ""
        m = re.search(r"const\s+vid\s*=\s*['\"]([^'\"]+)['\"]", body) or re.search(r"['\"](https?://[^'\"\s<>]+\.(?:m3u8|mp4)[^'\"\s<>]*)['\"]", body)
        if m:
            return m.group(1).strip()
        m = re.search(r"['\"](/[^'\"\s<>]+\.(?:m3u8|mp4)[^'\"\s<>]*)['\"]", body)
        if m:
            parts = page_url.split("/", 3)
            return ((parts[0] + "//" + parts[2]) if len(parts) > 2 else "") + m.group(1).strip()
        return ""

    def _resolve_playpage(self, url):
        for fetch_url, t in ((self._api_proxy(url), None), (url, 5.0)):
            try:
                res = self._fetch(fetch_url, referer=self.siteUrl + "/", timeout_s=t)
                if res.get("code", 0) == 200:
                    media = self._extract_media(res.get("text", ""), url)
                    if media:
                        return self._resolve_media(media)
            except Exception:
                continue
        return {"parse": 1, "url": url}

    def _resolve_media(self, url):
        target = str(url or "").strip()
        if not target:
            return {"parse": 0, "url": "", "msg": "未找到播放地址"}
        if self.isVideoFormat(target):
            res = {
                "parse": 0,
                "url": target,
                "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl},
            }
            if not any(ext in target.lower() for ext in (".m3u8", ".mp4", ".mkv", ".avi", ".flv", ".mov", ".ts")):
                res["format"] = "hls"
            return res
        return self._resolve_playpage(target)

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "url": "", "msg": "选集编号无效"}
        if "@@@" in raw:
            try:
                video = self._video_for_id(raw.split("@@@", 1)[0].strip())
                parsed = self._split_lines(video.get("playFrom"), video.get("playUrl"))
                if parsed and parsed[0][1]:
                    return self._resolve_media(parsed[0][1][0][1])
            except Exception:
                pass
            return {"parse": 0, "url": "", "msg": "相关影片暂无播放地址"}
        if raw.startswith(("http://", "https://")):
            return self._resolve_media(raw)
        return {"parse": 0, "url": "", "msg": "选集地址无效"}

    def proxy(self, params):
        return [404, "text/plain", b"not found"]

    def isVideoFormat(self, url):
        lower = str(url or "").lower()
        return any(ext in lower for ext in (".m3u8", ".mp4", ".mkv", ".avi", ".flv", ".mov", ".ts"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url):
        return {"list": []}

    def destroy(self):
        self.options = {}
        try:
            self.session.close()
        except Exception:
            pass
        return None
