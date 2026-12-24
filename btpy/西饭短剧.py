# 西饭短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02） - requests.Session 原生改写版
import gzip
import json
import re
import time
import urllib.parse
import zlib
from urllib.parse import quote, urljoin, urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 30


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "%s | %s" % (brand, clean_meta) if clean_meta else brand


class Spider(BaseSpider):
    UA = "okhttp/4.10.0"
    AREAS = [
        ("都市", "68@都市"), ("青春", "68@青春"), ("现代言情", "81@现代言情"),
        ("豪门", "81@豪门"), ("大女主", "80@大女主"), ("逆袭", "79@逆袭"),
        ("打脸虐渣", "79@打脸虐渣"), ("穿越", "81@穿越"),
    ]
    COUNT_RE = re.compile(r"共\s*\d+\s*(集|首|部|个|条|话|片段)|解析汇聚")

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "西饭短剧"
        self.siteUrl = "https://xifan-api-cn.youlishipin.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.75
        self.ua = self.UA
        self.options = {}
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

    def _pic(self, url):
        u = str(url or "").strip()
        if not re.match(r"^https?://[^\s]+$", u):
            return ""
        return "%s@Referer=%s@User-Agent=%s" % (
            u,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self.UA, safe=""),
        )

    def _decode_body(self, raw, enc):
        data = bytes(raw or b"")
        encoding = str(enc or "").lower()
        if data.startswith(b"\x1f\x8b"):
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        elif "deflate" in encoding and data.lstrip()[:1] not in (b"{", b"["):
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return data.decode("utf-8", errors="ignore")

    def _get_json(self, url):
        headers = {
            "User-Agent": self.UA,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }
        last = None
        for _ in range(2):
            try:
                resp = self._session.get(url, headers=headers, timeout=TIMEOUT_MS / 1000.0, verify=False)
            except Exception as e:
                last = e
                continue
            code = int(resp.status_code or 0)
            if code != 200:
                last = ValueError("xifan-west http %s" % code)
                continue
            enc = str((resp.headers or {}).get("Content-Encoding") or "")
            try:
                parsed = json.loads(self._decode_body(resp.content, enc))
            except Exception as e:
                last = e
                continue
            return parsed if isinstance(parsed, dict) else {}
        raise last if last else ValueError("xifan-west request failed")

    def _to_item(self, dj):
        if not isinstance(dj, dict) or dj.get("duanjuId") is None:
            return None
        did = str(dj["duanjuId"])
        source = str(dj.get("source") or "")
        return {
            "vod_id": did + "#" + source,
            "vod_name": str(dj.get("title") or did),
            "vod_pic": self._pic(dj.get("coverImageUrl") or ""),
            "vod_remarks": format_remarks(self.brandName, "推荐"),
            "style": {"type": "rect", "ratio": self.posterRatio},
        }

    def _collect(self, res):
        out, seen = [], set()
        elements = ((res.get("result") or {}).get("elements")) if isinstance(res, dict) else None
        for soup in (elements if isinstance(elements, list) else []):
            if not isinstance(soup, dict):
                continue
            for vod in (soup.get("contents") if isinstance(soup.get("contents"), list) else []):
                item = self._to_item((vod or {}).get("duanjuVo") if isinstance(vod, dict) else None)
                if item and item["vod_id"] not in seen:
                    seen.add(item["vod_id"])
                    out.append(item)
        return out

    def _has_more(self, res, items):
        result = res.get("result") if isinstance(res, dict) else None
        return result["hasMore"] if isinstance(result, dict) and isinstance(result.get("hasMore"), bool) else bool(items)

    def _list_by_area(self, area, page):
        parts = str(area or "68@都市").split("@")
        type_id = parts[0] or "68"
        type_name = parts[1] if len(parts) > 1 and parts[1] else "都市"
        offset = (page - 1) * PAGE_SIZE
        query = "&".join([
            "reqType=aggregationPage",
            "offset=" + str(offset),
            "categoryId=" + quote(type_id, safe=""),
            "quickEngineVersion=-1",
            "scene=",
            "categoryNames=" + quote(type_name, safe=""),
            "categoryVersion=1",
            "density=1.5",
            "pageID=page_theater",
            "version=2001001",
            "androidVersionCode=28",
            "requestId=" + str(int(time.time())) + "aa498144140ef297",
            "appId=drama",
            "teenMode=false",
            "userBaseMode=false",
        ])
        res = self._get_json(self.siteUrl + "/xifan/drama/portalPage?" + query)
        items = self._collect(res)
        return items, self._has_more(res, items)

    def homeContent(self, filter):
        result = {"class": [{"type_id": "xifan", "type_name": "西饭短剧"}]}
        if filter:
            result["filters"] = {"xifan": [{"key": "area", "name": "分类", "init": "68@都市", "value": [{"n": n, "v": v} for n, v in self.AREAS]}]}
        return result

    def homeVideoContent(self):
        try:
            items, _ = self._list_by_area("68@都市", 1)
            return {"list": items}
        except Exception:
            return {"list": []}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        area = str(extend["area"]) if isinstance(extend, dict) and extend.get("area") else "68@都市"
        try:
            items, has_more = self._list_by_area(area, page)
        except Exception:
            return self._empty(page)
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, "pagecount": page + 1 if has_more else page, "limit": PAGE_SIZE, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        query = "&".join([
            "keyword=" + quote(keyword, safe="") + "84",
            "pageIndex=" + str(page),
            "version=2001001",
            "androidVersionCode=28",
            "requestId=" + str(int(time.time())) + "ea3a14bc0317d76f",
            "appId=drama",
            "teenMode=false",
            "userBaseMode=false",
        ])
        try:
            res = self._get_json(self.siteUrl + "/xifan/search/getSearchList?" + query)
            items = self._collect(res)
        except Exception:
            return self._empty(page)
        for item in items:
            item["vod_name"] = item["vod_name"].replace("<tag>", "").replace("</tag>", "")
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, "pagecount": page + 1 if self._has_more(res, items) else page, "limit": PAGE_SIZE, "total": 0}

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _is_banned(self, text):
        value = str(text or "")
        return ("导演" in value) or bool(self.COUNT_RE.search(value))

    def _clean_intro(self, desc):
        text = re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>", "\n", str(desc or "")))
        if re.sub(r"\s+", " ", text).strip() in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介"):
            return ""
        kept = [re.sub(r"\s+", " ", ln).strip() for ln in re.split(r"[\r\n]+", text) if re.sub(r"\s+", " ", ln).strip() and not self._is_banned(re.sub(r"\s+", " ", ln).strip())]
        joined = re.sub(r"\s+", " ", " ".join(kept)).strip()
        return joined if (joined and not self._is_banned(joined)) else ""

    def _purify_value(self, value):
        return re.sub(r"\s+", " ", str(value or "")).strip().replace("导演", "导·演")

    def _structured_body(self, title, did, related_names):
        elements = [("标题", title), ("分类", "短剧"), ("片源", self.lineName), ("编号", did)]
        clean_names = [self._purify_value(n) for n in related_names[:6] if self._purify_value(n) and not self._is_banned(self._purify_value(n))]
        if clean_names:
            elements.append(("相关推荐", "、".join(clean_names)))
        segments = ["%s：%s" % (k, self._purify_value(v)) for k, v in elements if self._purify_value(v)]
        kept = [seg for seg in " · ".join(segments).split(" · ") if seg and not self._is_banned(seg)]
        return " · ".join(kept)

    def _related_items(self, data, did, source):
        raw = data.get("recommendDuanjuInfo") if isinstance(data, dict) else None
        rows = [raw] if isinstance(raw, dict) else ([r for r in raw if isinstance(r, dict)] if isinstance(raw, list) else [])
        out, seen = [], set()
        for row in rows:
            if row.get("duanjuId") is None:
                continue
            rid = str(row["duanjuId"])
            rsource = str(row.get("source") or "")
            key = rid + "#" + rsource
            if rid and key not in seen and not (rid == did and rsource == source):
                seen.add(key)
                out.append((rid, rsource, str(row.get("title") or rid)))
        return out

    def _detail(self, video_id):
        raw = str(video_id or "")
        did, _sep, source = raw.partition("#")
        if not did:
            raise ValueError("empty video id")
        res = self._get_json(self.siteUrl + "/xifan/drama/getDuanjuInfo?duanjuId=" + quote(did, safe="") + "&source=" + quote(source, safe=""))
        ret_raw = res.get("ret") if isinstance(res, dict) else None
        try:
            ret = int(ret_raw) if ret_raw is not None else None
        except Exception:
            ret = -1
        if ret == 0x578:
            raise ValueError("未找到该视频")
        if ret is not None and ret != 0:
            raise RuntimeError("详情接口异常：%s" % str(res.get("errmsg") or ret))
        data = res.get("result") if isinstance(res, dict) else None
        if not isinstance(data, dict):
            raise RuntimeError("详情接口异常：返回结构异常")
        title = str(data.get("title") or "")
        has_title = bool(re.sub(r"\s+", " ", title).strip())
        raw_list = data.get("episodeList") if isinstance(data.get("episodeList"), list) else []
        parts = []
        for ep in raw_list:
            if isinstance(ep, dict) and ep.get("playUrl"):
                try:
                    idx = int(ep.get("index") or 0) or (len(parts) + 1)
                except Exception:
                    idx = len(parts) + 1
                parts.append("第%s集$%s" % (idx, str(ep["playUrl"]).strip()))
        if not parts:
            raise RuntimeError("详情接口异常：暂无可播放选集") if has_title else ValueError("未找到该视频")
        try:
            total_count = int(data.get("total") or 0) or len(parts)
        except Exception:
            total_count = len(parts)
        meta = ("%s集 已完结" % total_count) if data.get("updateStatus") == "over" else ("更新至%s集" % total_count)
        related = self._related_items(data, did, source)
        body = self._clean_intro(data.get("desc") or "") or self._structured_body(title or did, did, [n for _r, _s, n in related])
        if body and self._is_banned(body):
            body = ""
        content_lines = self._brand_block() + ([body] if body else [])
        play_from, play_url = [self.lineName], ["#".join(parts)]
        if related:
            rel_parts = ["%s$rel:%s@%s" % ((rtitle.replace("$", "").replace("#", "").strip() or rid), rid, rsource) for rid, rsource, rtitle in related]
            play_from.append("相关推荐")
            play_url.append("#".join(rel_parts))
        poster = str(data.get("coverImageUrl") or "")
        vod = {
            "vod_id": raw,
            "vod_name": title or did,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
            "type_name": "短剧",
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

    def _play_result(self, url):
        headers = {"User-Agent": self.UA}
        if not url.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        path = urlsplit(url).path.lower()
        if path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            return {"parse": 0, "url": url, "header": headers}
        try:
            resp = self._session.get(url, headers=headers, timeout=TIMEOUT_MS / 1000.0, allow_redirects=False, verify=False)
        except Exception:
            return {"parse": 0, "url": url, "header": headers}
        code = int(resp.status_code or 0)
        location = str((resp.headers or {}).get("Location") or "").strip()
        if 300 <= code < 400 and location:
            final_url = urljoin(url, location)
            if final_url.startswith("http"):
                result = {"parse": 0, "url": final_url, "header": headers}
                if not urlsplit(final_url).path.lower().endswith((".m3u8", ".mp4", ".flv", ".ts")):
                    result["format"] = "hls"
                return result
        if code == 200:
            return {"parse": 0, "url": url, "header": headers, "format": "hls"}
        return {"parse": 0, "url": url, "header": headers}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if raw.startswith("rel:"):
            rid, _sep, rsource = raw[4:].rpartition("@")
            if not rid:
                return {"parse": 0, "url": "", "msg": "播放参数无效"}
            try:
                res = self._get_json(self.siteUrl + "/xifan/drama/getDuanjuInfo?duanjuId=" + quote(rid, safe="") + "&source=" + quote(rsource, safe=""))
            except Exception as e:
                return {"parse": 0, "url": "", "msg": "详情接口异常：%s" % str(e)}
            episodes = ((res.get("result") or {}).get("episodeList")) if isinstance(res, dict) else None
            play_url = next((str(ep["playUrl"]).strip() for ep in (episodes or []) if isinstance(ep, dict) and ep.get("playUrl")), "")
            if not play_url:
                return {"parse": 0, "url": "", "msg": "该视频暂无可播放选集"}
            return self._play_result(play_url)
        return self._play_result(raw)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
