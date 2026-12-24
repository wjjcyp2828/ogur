# 百度短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02） - requests 修复版
import gzip
import hashlib
import json
import re
import time
import urllib.parse
import zlib
from urllib.parse import quote, urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)")


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "%s | %s" % (brand, clean_meta) if clean_meta else brand


class Spider(BaseSpider):
    MBD = "https://mbd.baidu.com"
    UA = (
        "Dalvik/2.1.0 (Linux; U; Android 9; 22081212C Build/PQ3B.190801.002) "
        "Talos/1.8.13 SP-engine/3.47.0 bd_dvt/1 baiduboxapp/15.21.0.10 (Baidu; P1 9)"
    )
    AREAS = [
        "新剧", "限时免费", "精选", "独播", "全部题材", "神医", "连续剧", "都市",
        "现代言情", "异能", "逆袭", "甜宠", "总裁", "萌宝", "战神", "宫斗宅斗",
        "神豪", "虐恋", "闪婚", "玄幻", "穿越重生", "年代", "家庭伦理", "古代言情",
        "武侠武打", "赘婿", "单元剧", "青春校园", "历史架空", "王妃",
    ]
    PREF = ["蓝光", "1080p", "4k", "2k", "超清", "sc", "高清", "hd", "标清", "sd"]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "百度短剧"
        self.siteUrl = "https://sv.baidu.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.75
        self.options = {}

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
        elif "deflate" in encoding and not data.lstrip()[:1] in (b"{", b"["):
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return data.decode("utf-8", errors="ignore")

    def _post(self, url, data_bytes):
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": self.UA,
            "Accept-Encoding": "gzip, deflate",
        }
        body = data_bytes.decode("utf-8") if isinstance(data_bytes, (bytes, bytearray)) else str(data_bytes or "")
        last = None
        for _ in range(2):
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    data=body.encode("utf-8"),
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
            except Exception as e:
                last = e
                continue
            code = int(resp.status_code or 0)
            if code != 200:
                last = ValueError("baidu http %s" % code)
                continue
            enc = ""
            if isinstance(resp.headers, dict):
                enc = resp.headers.get("Content-Encoding") or resp.headers.get("content-encoding") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            text = self._decode_body(resp.content, enc)
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass
            return {}
        raise last if last else ValueError("baidu request failed")

    def _post_form(self, url, form):
        return self._post(url, urllib.parse.urlencode(form).encode("utf-8"))

    def _list_by_area(self, area, page):
        area = area or "新剧"
        sub = area if area in ("新剧", "限时免费", "精选", "独播") else "新剧"
        tcsub = "" if area in ("全部", "全部题材") else area
        t = int(time.time())
        inner = {
            "extRequest": {"flow_tabid": "13"},
            "from": "feed",
            "page": "channel_video_landing",
            "pd": "feed",
            "refreshIndex": page,
            "cursor": "",
            "theme": "",
            "timestamp": t,
            "version": hashlib.md5((str(t) + "v2").encode("utf-8")).hexdigest(),
            "themes": [
                {"kind": "综合", "names": [sub]},
                {"kind": "题材", "names": [tcsub]},
            ],
        }
        res = self._post_form(
            self.MBD + "/feedapi/v1/videoserver/playlets/list?service=bdbox",
            {"data": json.dumps({"data": inner}, ensure_ascii=False)},
        )
        data = res.get("data") or {}
        items = data.get("items") or []
        has_more = data.get("hasMore")
        has_more = True if has_more is None else (str(has_more) in ("1", "true", "True"))
        out, seen = [], set()
        for it in items[:20]:
            if not isinstance(it, dict) or it.get("collId") is None:
                continue
            cid = str(it["collId"])
            if cid in seen:
                continue
            seen.add(cid)
            out.append({
                "vod_id": cid,
                "vod_name": str(it.get("title") or "未知短剧"),
                "vod_pic": self._pic(it.get("img") or ""),
                "vod_remarks": format_remarks(self.brandName, it.get("updateStatus") or "更新中"),
                "style": {"type": "rect", "ratio": self.posterRatio},
            })
        return out, has_more

    def homeContent(self, filter):
        result = {"class": [{"type_id": "baidu", "type_name": "百度短剧"}]}
        if filter:
            values = [{"n": "全部" if a == "全部题材" else a, "v": a} for a in self.AREAS]
            result["filters"] = {"baidu": [{"key": "area", "name": "分类", "init": "新剧", "value": values}]}
        return result

    def homeVideoContent(self):
        try:
            items, _ = self._list_by_area("新剧", 1)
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
        area = str(extend["area"]) if isinstance(extend, dict) and extend.get("area") else "新剧"
        try:
            items, has_more = self._list_by_area(area, page)
        except Exception:
            return self._empty(page)
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, "pagecount": page + 1 if has_more else page, "limit": PAGE_SIZE, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        return self._empty(self._page_num(pg))

    def _is_banned(self, text):
        value = str(text or "")
        return ("导演" in value) or ("解析汇聚" in value) or bool(COUNT_RE.search(value))

    def _clean_line(self, value):
        text = re.sub(r"<[^>]+>", "", str(value or ""))
        for old, new in (("&nbsp;", " "), ("&#39;", "'"), ("&amp;", "&"), ("&quot;", '"'), ("&lt;", "<"), ("&gt;", ">")):
            text = text.replace(old, new)
        return re.sub(r"\s+", " ", text).strip()

    def _real_intro(self, raw_desc):
        if not raw_desc:
            return ""
        text = str(raw_desc).replace("\r\n", "\n").replace("\r", "\n")
        kept = [self._clean_line(ln) for ln in text.split("\n") if self._clean_line(ln) and not self._is_banned(self._clean_line(ln))]
        joined = re.sub(r"\s+", " ", " ".join(kept)).strip()
        return "" if (not joined or self._is_banned(joined)) else joined

    def _structured_body(self, title, cat_name, did, related_names):
        def sanitize(value):
            return self._clean_line(value).replace("导演", "导·演")

        elements = []
        if sanitize(title):
            elements.append("标题：%s" % sanitize(title))
        if sanitize(cat_name):
            elements.append("分类：%s" % sanitize(cat_name))
        elements.append("片源：%s" % self.lineName)
        elements.append("编号：%s" % did)
        clean_related = []
        for name in related_names:
            cn = sanitize(name)
            if not cn or COUNT_RE.search(cn) or "解析汇聚" in cn:
                continue
            clean_related.append(cn)
            if len(clean_related) >= 6:
                break
        if clean_related:
            elements.append("相关推荐：%s" % "、".join(clean_related))
        elements = [item for item in elements if not self._is_banned(item)]
        while elements and self._is_banned(" · ".join(elements)):
            elements.pop()
        return " · ".join(elements)

    def _brand_block(self):
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            "━" * 28,
        ]

    def _detail(self, video_id):
        did = str(video_id or "")
        if not did:
            raise ValueError("empty video id")
        try:
            res = self._post_form(
                self.siteUrl + "/haokan/ui-video/playlet/rec/detail?log=vhk&tn=1020970b&ctn=1008350n&blur=1",
                {"playlet_id": did, "vid": "undefined"},
            )
        except Exception:
            raise RuntimeError("详情请求失败")
        if not isinstance(res, dict) or not res:
            raise RuntimeError("详情请求失败")
        status = str(res.get("status") or "")
        if status == "202000102805":
            raise ValueError("未查询到短剧信息")
        d = res.get("data") if isinstance(res.get("data"), dict) else {}
        title = self._clean_line(d.get("playlet_title") or "")
        if status not in ("0", ""):
            raise RuntimeError("详情接口异常：%s" % (res.get("msg") or status))
        if not title:
            raise RuntimeError("详情接口异常：未返回短剧信息")
        vids = [str(v) for v in (d.get("vid_list") or []) if str(v or "")]
        if not vids:
            raise RuntimeError("该视频暂无可播放线路")
        parts = [
            "第%s集$%s" % (i + 1, json.dumps({"playletId": did, "vid": v}, separators=(",", ":")))
            for i, v in enumerate(vids)
        ]
        related_names, seen_related = [], set()
        for entry in (d.get("playlet_list") if isinstance(d.get("playlet_list"), list) else []):
            if not isinstance(entry, dict):
                continue
            rid = str(entry.get("playlet_id") or "")
            rtitle = self._clean_line(entry.get("playlet_title") or "")
            if rid and rid != did and rid not in seen_related and rtitle:
                seen_related.add(rid)
                related_names.append(rtitle)
        body = self._real_intro(d.get("description") or "") or self._structured_body(
            title, self._clean_line(d.get("tag_text") or "") or "短剧", did, related_names
        )
        content_lines = self._brand_block() + ([body] if body else [])
        poster = str(d.get("playlet_poster") or "")
        vod = {
            "vod_id": did,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, "共%s集" % len(parts)),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(parts),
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

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        playlet_id = vid = ""
        try:
            parsed = json.loads(str(id or ""))
            if isinstance(parsed, dict):
                playlet_id = str(parsed.get("playletId") or "")
                vid = str(parsed.get("vid") or "")
        except Exception:
            pass
        if not playlet_id or not vid:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        inner = (
            "method=post&vid=" + vid +
            "&immersive_mode=v4_5&tplname=feed_small_video&tag=playlet_talos&tab=detail" +
            "&external_from=&is_dp_video=0&immersive_square_type=3&video_set_id=" + playlet_id +
            "&play_screen_type=1&play_volume_type=2&play_external_device_type=1"
        )
        try:
            res = self._post(
                self.siteUrl + "/appui/api?cmd=video/relate&log=vhk&tn=1020970b&ctn=1008350n&blur=1",
                ("video/relate=" + quote(inner, safe="")).encode("utf-8"),
            )
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放请求失败"}
        vd = (((res.get("video/relate") or {}).get("data") or {}).get("cur_video")) or {}
        cmap = {}
        for c in (vd.get("clarityUrl") if isinstance(vd.get("clarityUrl"), list) else []):
            if isinstance(c, dict) and c.get("title") and c.get("url"):
                cmap[str(c["title"])] = str(c["url"])
        if isinstance(vd.get("video_list"), dict):
            for k, v in vd["video_list"].items():
                if v and k not in cmap:
                    cmap[k] = str(v)
        url = next((cmap[p] for p in self.PREF if cmap.get(p)), "") or (next(iter(cmap.values()), "") if cmap else "")
        if not url:
            return {"parse": 0, "url": "", "msg": "未取到播放地址"}
        result = {"parse": 0, "url": url, "header": {"User-Agent": self.UA}}
        if not urlsplit(url).path.lower().endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

