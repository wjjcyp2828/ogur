# 喜番短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02） - requests.Session 原生改写版
import gzip
import json
import re
import urllib.parse
import zlib
from urllib.parse import urlsplit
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
    UA_API = "okhttp/4.12.0"
    UA_PLAY = (
        "Mozilla/5.0 (Linux; Android 14; 23127PN0CC) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
    )
    ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,200}$")
    CATS = [
        [68, "都市", 1], [68, "青春", 1], [81, "现代言情", 1], [81, "豪门", 1],
        [80, "大女主", 1], [79, "逆袭", 1], [79, "打脸虐渣", 1], [81, "穿越", 1],
        [68, "现代", 1], [79, "强者回归", 1], [79, "亲情", 1], [79, "高手下山", 1],
        [79, "破镜重圆", 1], [79, "隐藏大佬", 1], [79, "虐恋", 1], [79, "传承觉醒", 1],
        [79, "豪门恩怨", 1], [79, "追妻", 1], [79, "反转", 1], [79, "复仇", 1],
        [79, "先婚后爱", 1], [79, "重生", 1], [79, "家庭伦理", 1], [79, "扮猪吃虎", 1],
        [80, "萌宝", 1], [80, "神医", 1], [80, "战神", 1], [80, "小人物", 1],
        [80, "赘婿", 1], [80, "龙王", 1], [80, "王妃", 1], [80, "天才", 1],
        [81, "玄幻", 1], [81, "异能", 1], [81, "架空", 1], [81, "爱情", 1],
        [82, "60集以下", 1], [82, "60~100集", 1], [82, "100集以上", 1],
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "喜番短剧"
        self.siteUrl = "https://xifan-api-cn.youlishipin.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.56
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
            urllib.parse.quote(self.UA_API, safe=""),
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

    def _api_get(self, path, params):
        all_params = dict(params or {})
        all_params["version"] = 0X1E8869
        all_params["androidVersionCode"] = 28
        url = self.siteUrl + path + "?" + urllib.parse.urlencode(all_params)
        headers = {
            "User-Agent": self.UA_API,
            "X-Requested-With": "XMLHttpRequest",
            "Accept-Encoding": "gzip, deflate",
        }
        last = None
        for _ in range(2):
            try:
                resp = self._session.get(
                    url,
                    headers=headers,
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
            except Exception as e:
                last = e
                continue
            code = int(resp.status_code or 0)
            if code < 200 or code >= 300:
                last = ValueError("xifan http %s" % code)
                continue
            enc = str((resp.headers or {}).get("Content-Encoding") or "")
            text = self._decode_body(resp.content, enc)
            if not text.strip():
                last = ValueError("xifan empty response")
                continue
            try:
                v = json.loads(text)
            except Exception:
                last = ValueError("xifan bad json")
                continue
            if not isinstance(v, dict) or v.get("ret") != 0 or not isinstance(v.get("result"), dict):
                raise ValueError("xifan rejected %s" % (v.get("ret") if isinstance(v, dict) else None))
            return v["result"]
        raise last if last else ValueError("xifan request failed")

    def _contents(self, result):
        out = []
        for e in (result.get("elements") if isinstance(result.get("elements"), list) else []):
            if isinstance(e, dict):
                for c in (e.get("contents") if isinstance(e.get("contents"), list) else []):
                    out.append(c)
        return out

    def _has_more(self, result):
        if isinstance(result, dict) and "hasMore" in result:
            return bool(result.get("hasMore"))
        elements = result.get("elements") if isinstance(result, dict) else None
        if isinstance(elements, list) and elements and isinstance(elements[0], dict):
            if "hasMore" in elements[0]:
                return bool(elements[0].get("hasMore"))
        return True

    def _plain(self, x):
        return re.sub(r"<[^>]*>", "", str(x if x is not None else "")).strip()

    def _vo_item(self, vo):
        if not isinstance(vo, dict):
            return None
        src = str(vo.get("source") or "")
        did = str(vo.get("duanjuId") or "")
        title = self._plain(vo.get("title"))
        if not self.ID_RE.match(src) or not self.ID_RE.match(did) or not title:
            return None
        try:
            total = int(vo.get("total") or 0)
        except Exception:
            total = 0
        return {
            "vod_id": src + ":" + did,
            "vod_name": title,
            "vod_pic": self._pic(vo.get("coverImageUrl") or ""),
            "vod_remarks": format_remarks(self.brandName, "全%s集" % total if total > 0 else ""),
            "style": {"type": "rect", "ratio": self.posterRatio},
        }

    def _vo_items(self, result):
        out, seen = [], set()
        for c in self._contents(result):
            item = self._vo_item((c or {}).get("duanjuVo") if isinstance(c, dict) else None)
            if item and item["vod_id"] not in seen:
                seen.add(item["vod_id"])
                out.append(item)
        return out

    def _aggregation(self, cat, page):
        r = self._api_get("/xifan/drama/portalPage", {
            "reqType": "aggregationPage",
            "offset": (page - 1) * PAGE_SIZE,
            "categoryId": cat[0],
            "categoryNames": cat[1],
            "categoryVersion": cat[2],
        })
        return self._vo_items(r), self._has_more(r)

    def homeContent(self, filter):
        return {"class": [{"type_id": "%s|%s" % (cid, name), "type_name": name} for cid, name, _v in self.CATS]}

    def homeVideoContent(self):
        try:
            items, _ = self._aggregation(self.CATS[0], 1)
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

    def _list_result(self, items, page, has_more):
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, "pagecount": page + 1 if has_more else page, "limit": PAGE_SIZE, "total": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "")
        cat = next((c for c in self.CATS if "%s|%s" % (c[0], c[1]) == cid), None)
        if cat is None and "|" in cid:
            head, _sep, name = cid.partition("|")
            try:
                idn = int(head)
            except Exception:
                idn = 0
            if idn and name:
                cat = (idn, name, 1)
        if cat is None:
            cat = self.CATS[0]
        try:
            items, has_more = self._aggregation(cat, page)
        except Exception:
            return self._empty(page)
        return self._list_result(items, page, has_more)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        try:
            r = self._api_get("/xifan/search/getSearchList", {"keyword": keyword, "pageIndex": page})
        except Exception:
            return self._empty(page)
        return self._list_result(self._vo_items(r), page, self._has_more(r))

    def _drama_info(self, src, did):
        r = self._api_get("/xifan/drama/getDuanjuInfo", {"source": src, "duanjuId": did})
        if str(r.get("source") or "") != src or str(r.get("duanjuId") or "") != did or not isinstance(r.get("episodeList"), list):
            raise ValueError("xifan info mismatch")
        return r

    def _playable(self, info):
        eps = list(info.get("episodeList") or [])
        eps.sort(key=lambda e: int((e or {}).get("index") or 0) if str((e or {}).get("index") or "").isdigit() else 0)
        out = []
        for e in eps:
            if not isinstance(e, dict):
                continue
            eid = str(e.get("episodeId") or "")
            url = str(e.get("playUrl") or "")
            if self.ID_RE.match(eid) and e.get("unlock") is True and url.startswith("https://"):
                out.append((e, eid, url))
        return out

    def _related(self, info, src, did):
        rec = info.get("recommendDuanjuInfo")
        rows = rec if isinstance(rec, list) else ([rec] if isinstance(rec, dict) else [])
        out, seen = [], set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            rsrc = str(row.get("source") or "")
            rdid = str(row.get("duanjuId") or "")
            rtitle = self._plain(row.get("title"))
            if not self.ID_RE.match(rsrc) or not self.ID_RE.match(rdid) or not rtitle:
                continue
            if rsrc == src and rdid == did:
                continue
            key = rsrc + ":" + rdid
            if key not in seen:
                seen.add(key)
                out.append((rsrc, rdid, rtitle))
                if len(out) >= 6:
                    break
        return out

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _is_count_copy(self, text):
        return ("已为您解析汇聚" in text) or ("解析汇聚" in text) or bool(re.search(r"共\s*\d+\s*[集首部]", text))

    def _clean_intro(self, value):
        kept = []
        for line in str(value or "").splitlines():
            text = re.sub(r"\s+", " ", self._plain(line)).strip()
            if text and "导演" not in text and not self._is_count_copy(text):
                kept.append(text)
        body = " ".join(kept).strip()
        return "" if self._is_count_copy(body) else body

    def _safe_field(self, value):
        return re.sub(r"\s+", " ", self._plain(value)).strip().replace("导演", "导·演")

    def _structured_body(self, title, did, related):
        parts = [
            "标题：%s" % self._safe_field(title),
            "分类：短剧",
            "片源：%s" % self._safe_field(self.lineName),
            "编号：%s" % self._safe_field(did),
        ]
        if related:
            names = [self._safe_field(rtitle) for _rsrc, _rdid, rtitle in related[:6] if self._safe_field(rtitle)]
            if names:
                parts.append("相关推荐：%s" % "、".join(names))
        while parts:
            line = " · ".join(parts)
            if not self._is_count_copy(line):
                return line
            parts = parts[:-1]
        return ""

    def _detail(self, video_id):
        raw = str(video_id or "")
        src, _sep, did = raw.partition(":")
        if not self.ID_RE.match(src or "") or not self.ID_RE.match(did or ""):
            raise ValueError("视频编号无效")
        info = self._drama_info(src, did)
        playable = self._playable(info)
        if not playable:
            raise ValueError("该视频暂无可播放集数")
        parts = []
        for i, (e, eid, _url) in enumerate(playable):
            try:
                idx = int(e.get("index") or 0) or (i + 1)
            except Exception:
                idx = i + 1
            name = (self._plain(e.get("title")) or ("第%s集" % idx)).replace("$", "").replace("#", "").strip() or ("第%s集" % idx)
            parts.append("%s$%s" % (name, json.dumps({"src": src, "did": did, "eid": eid}, separators=(",", ":"))))
        related = self._related(info, src, did)
        play_from = [self.lineName]
        play_url = ["#".join(parts)]
        if related:
            rel_parts = [
                "%s$rel:%s:%s" % ((rtitle.replace("$", "").replace("#", "").strip() or rdid), rsrc, rdid)
                for rsrc, rdid, rtitle in related
            ]
            play_from.append("相关推荐")
            play_url.append("#".join(rel_parts))
        state = "已完结" if info.get("updateStatus") == "over" else "连载中"
        title = self._plain(info.get("title")) or did
        poster = str(info.get("coverImageUrl") or "")
        actors = []
        for row in (info.get("actorList") if isinstance(info.get("actorList"), list) else []):
            if isinstance(row, dict):
                actor_name = self._plain(row.get("name"))
                if actor_name and actor_name not in actors:
                    actors.append(actor_name)
        actors.append(self.brandActor)
        lines = self._brand_block()
        body = self._clean_intro(info.get("desc")) or self._structured_body(title, did, related)
        if body:
            lines.append(body)
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "、".join(actors),
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, "%s · 全%s集" % (state, len(parts))),
            "vod_content": "\n".join(lines),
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

    def _resolve_redirect(self, url):
        try:
            resp = self._session.head(
                url,
                headers={"User-Agent": self.UA_PLAY},
                timeout=TIMEOUT_MS / 1000.0,
                allow_redirects=False,
                verify=False,
            )
        except Exception:
            return ""
        code = int(resp.status_code or 0)
        if code < 300 or code >= 400:
            return ""
        location = str((resp.headers or {}).get("Location") or "").strip()
        return urllib.parse.urljoin(url, location) if location else ""

    def _play_result(self, url):
        headers = {"User-Agent": self.UA_PLAY}
        path = urlsplit(url).path.lower()
        if path.endswith((".m3u8", ".mp4", ".mpd", ".flv", ".mkv")):
            return {"parse": 0, "url": url, "header": headers}
        final = self._resolve_redirect(url)
        if final:
            final_path = urlsplit(final).path.lower()
            if final_path.endswith((".m3u8", ".mp4", ".mpd", ".flv", ".mkv")):
                return {"parse": 0, "url": final, "header": headers}
            if final.startswith("http"):
                return {"parse": 0, "url": final, "header": headers, "format": "hls"}
        return {"parse": 0, "url": url, "header": headers}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        text = str(id or "").strip()
        if text.startswith("rel:"):
            rsrc, _sep, rdid = text[4:].partition(":")
            if not self.ID_RE.match(rsrc or "") or not self.ID_RE.match(rdid or ""):
                return {"parse": 0, "url": "", "msg": "播放参数无效"}
            try:
                rel_playable = self._playable(self._drama_info(rsrc, rdid))
            except Exception:
                return {"parse": 0, "url": "", "msg": "播放信息获取失败"}
            if not rel_playable:
                return {"parse": 0, "url": "", "msg": "推荐剧集暂无可播放集数"}
            return self._play_result(rel_playable[0][2])
        src = did = eid = ""
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                src, did, eid = str(parsed.get("src") or ""), str(parsed.get("did") or ""), str(parsed.get("eid") or "")
        except Exception:
            pass
        if not (self.ID_RE.match(src) and self.ID_RE.match(did) and self.ID_RE.match(eid)):
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        try:
            info = self._drama_info(src, did)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放信息获取失败"}
        found = next((e for e in (info.get("episodeList") or []) if isinstance(e, dict) and str(e.get("episodeId") or "") == eid), None)
        if found is None or found.get("unlock") is not True:
            return {"parse": 0, "url": "", "msg": "该集暂不可播放"}
        url = str(found.get("playUrl") or "")
        if not url.startswith("https://"):
            return {"parse": 0, "url": "", "msg": "该集暂不可播放"}
        return self._play_result(url)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
