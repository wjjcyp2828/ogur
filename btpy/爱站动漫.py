# 爱站动漫 標準版爬虫（requests.Session()）
import json
import re
import urllib.parse
import requests

from base.spider import Spider

TIMEOUT_S = 8.0
BRAND_NAME = "蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
LINE_NAME = "蝴蝶专线"
HOST = "https://bg.girigirilove.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
GENRES = ["剧情", "动作", "冒险", "喜剧", "爱情", "科幻", "奇幻", "恐怖", "悬疑", "战争", "日常", "机甲", "校园", "热血", "后宫", "百合", "乙女", "异世界", "魔法少女", "运动", "音乐", "职场", "萌", "爱抖露"]
MONTHS = ["一月", "四月", "七月", "十月"]
LANGS = ["国语", "日语"]


def _format_remarks(brand, meta):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return f"{brand} | {clean_meta}" if clean_meta else brand


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = HOST
        self.token = ""
        self.brandActor = BRAND_ACTOR
        self.brandDirector = BRAND_DIRECTOR
        self._ua = UA
        self.options = {}
        self.classes = [
            {"type_id": "2", "type_name": "日番"}, {"type_id": "3", "type_name": "美番"},
            {"type_id": "21", "type_name": "劇場版"}, {"type_id": "20", "type_name": "真人番劇"},
            {"type_id": "24", "type_name": "BD副音軌"},
        ]
        self.filters = self._build_filters()

    def _build_filters(self):
        return {
            c["type_id"]: [
                {"key": "month", "name": "月份", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in MONTHS]},
                {"key": "genre", "name": "类型", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in GENRES]},
                {"key": "lang", "name": "语言", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in LANGS]},
            ]
            for c in self.classes
        }

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                self.options = json.loads(extend.strip())
            except Exception:
                self.options = {}
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.siteUrl = host
        self.token = str(self.options.get("token") or "").strip()
        return None

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return ".m3u8" in low or ".mp4" in low

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self.session.close()
        except Exception:
            pass

    def _headers(self):
        h = {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Connection": "keep-alive"}
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch(self, url, params=None):
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.get(url, params=params, headers=self._headers(), timeout=TIMEOUT_S)
                code = int(resp.status_code)
                if not 200 <= code < 300:
                    if code in (451, 403, 429) and attempt == 0:
                        continue
                    raise RuntimeError(f"HTTP {code}")
                text = resp.text or ""
                if text:
                    return text
                last_err = f"HTTP {code} empty body"
            except Exception as exc:
                last_err = str(exc)
        raise RuntimeError(last_err or "fetch failed")

    def _abs(self, url):
        if not url:
            return ""
        if url.startswith("http"):
            return url
        return self.siteUrl + (url if url.startswith("/") else "/" + url)

    def _poster_url(self, raw_url):
        u = self._abs(raw_url)
        if not u:
            return ""
        return "%s@Referer=%s&User-Agent=%s" % (u, urllib.parse.quote(self.siteUrl + "/", safe=""), urllib.parse.quote(self._ua, safe=""))

    def _cards(self, html_text):
        videos, seen = [], set()
        for vid, name, pic, inner in re.findall(r'class="public-list-exp" href="/GV(\d+)/" title="([^"]*)"><img[^>]*data-src="([^"]+)"[^>]*>(.*?)</a>', html_text, re.S):
            if vid in seen:
                continue
            seen.add(vid)
            rm = re.search(r"public-list-prb[^>]*>([^<]*)<", inner)
            videos.append({"vod_id": vid, "vod_name": name, "vod_pic": self._poster_url(pic), "vod_remarks": _format_remarks(BRAND_NAME, rm.group(1).strip() if rm else ""), "style": {"type": "rect", "ratio": 0.75}})
        return videos

    def homeContent(self, filter):
        return {"class": self.classes, **({"filters": self.filters} if filter else {})}

    def homeVideoContent(self):
        return {"list": self._cards(self._fetch(self.siteUrl + "/"))[:48]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        ext = extend or {}
        segs = [str(tid), ext.get("month") or "", "", ext.get("genre") or "", ext.get("lang") or "", "", "", "", str(page), "", "", ""]
        html_text = self._fetch(self.siteUrl + "/show/" + "-".join(segs) + "/")
        videos = self._cards(html_text)
        if not videos:
            return {"list": [], "page": page, "pagecount": 1, "limit": 48, "total": 0}
        pm = re.search(r"(\d+)\s*/\s*(\d+)页", html_text)
        pagecount = max(1, int(pm.group(2))) if pm else page
        total = (page - 1) * 48 + len(videos) if (len(videos) < 48 and page == pagecount) else 0
        return {"list": videos, "page": page, "pagecount": pagecount, "limit": 48, "total": total}

    def _detail(self, video_id):
        did = str(video_id)
        html_text = self._fetch(f"{self.siteUrl}/GV{did}/")
        tm = re.search(r"<title>([^_<]+)", html_text)
        name = tm.group(1).strip() if tm else ""
        if not name:
            raise RuntimeError("detail empty: " + did)
        pm = re.search(r'class="detail-pic"><img[^>]*data-src="([^"]+)"', html_text)
        pic = self._poster_url(pm.group(1)) if pm else ""
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", " ", html_text, flags=re.S)).replace("&nbsp;", " ")).strip()
        grab = lambda p: m.group(1).strip() if (m := re.search(p, text)) else ""
        status, year = grab(r"(更新至\d+集)"), grab(r"(\d{4})\s*·")
        genre = re.sub(r"\s+", " ", grab(r"类型\s*:\s*(.*?)\s*\d{4}\s*·").replace(",", " ").replace("，", " ")).strip()
        im = re.search(r"简介\s*角色(.*?)(?:展开|角色表)", text)
        intro = re.sub(r"\s+", " ", re.sub(r"#\S+", "", im.group(1))).strip() if im else ""
        eps_by_sid, order = {}, []
        for vid2, sid, nid, label in re.findall(r'href="/playGV(\d+)-(\d+)-(\d+)/"[^>]*>([^<]*)</a>', html_text):
            if vid2 != did: continue
            if sid not in eps_by_sid:
                eps_by_sid[sid] = []
                order.append(sid)
            label = label.strip() or f"第{int(nid):02d}集"
            eps_by_sid[sid].append((int(nid), label))
        labels = re.findall(r'swiper-slide"[^>]*>\s*(?:<i[^>]*></i>)?\s*(?:&nbsp;)?\s*([^<]+?)\s*<span class="badge">(\d+)</span>', html_text)
        label_map, used = {}, set()
        for lab, cnt in labels:
            for sid in order:
                if sid not in used and len(eps_by_sid[sid]) == int(cnt):
                    label_map[sid] = lab.strip()
                    used.add(sid)
                    break
        froms, urls = [], []
        for sid in order:
            lab = label_map.get(sid) or ("线路" + sid)
            froms.append(LINE_NAME if len(order) == 1 else f"{LINE_NAME}-{lab}")
            urls.append("#".join(f"{lbl.replace('$', '').replace('#', '')}${did}-{sid}-{nid}" for nid, lbl in sorted(eps_by_sid[sid])))
        related, seen_rel = [], set()
        rel_idx = html_text.find("相关作品")
        if rel_idx >= 0:
            for rel_id, rel_title in re.findall(r'class="public-list-exp" href="/GV(\d+)/" title="([^"]*)"', html_text[rel_idx:]):
                if rel_id != did and rel_id not in seen_rel:
                    seen_rel.add(rel_id)
                    related.append((rel_id, rel_title))
        if related:
            froms.append(LINE_NAME + "-相关作品")
            urls.append("#".join(f"{self.siteUrl}/GV{rid}/@@@{rt.replace('$', '').replace('#', '')}" for rid, rt in related))
        if not froms:
            raise RuntimeError("no episodes: " + did)
        lines = ["🦋 蝴蝶影视官方交流群：@tvshare23", "当前主站：" + self.siteUrl, "━" * 28, "━" * 7]
        if intro:
            lines.append(intro)
        else:
            lines.extend([f"标题：{name}", f"分类：{genre}", f"片源：{self.siteUrl}", f"编号：{did}"] + [rt for _, rt in related[:6]])
        vod = {
            "vod_id": did, "vod_name": name, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "vod_year": year, "vod_area": "", "vod_remarks": _format_remarks(BRAND_NAME, status),
            "vod_actor": BRAND_ACTOR, "vod_director": BRAND_DIRECTOR, "vod_content": "\n".join(lines),
            "type_name": genre, "vod_play_from": "$$$".join(froms), "vod_play_url": "$$$".join(urls),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            return {"list": [item for vid in ids for item in self._detail(vid).get("list", [])]}
        except Exception as exc:
            return {"list": [], "msg": str(exc) or "detail failed"}

    def _extract_play_url(self, html_text):
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*</script>", html_text, re.S)
        if not m:
            return ""
        try:
            data = json.loads(m.group(1))
            raw, enc = data.get("url") or "", int(data.get("encrypt") or 0)
            if enc == 2:
                return urllib.parse.unquote(base64.b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8", "ignore"))
            if enc == 1:
                return urllib.parse.unquote(raw)
            return raw
        except Exception:
            return ""

    def playerContent(self, flag, id, vipFlags):
        raw_target = str(id).strip()
        header = {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}
        if "@@@" in raw_target:
            detail_url = raw_target.split("@@@", 1)[0].strip()
            try:
                dhtml = self._fetch(detail_url)
                first = next(re.finditer(r'href="/playGV(\d+)-(\d+)-(\d+)/"', dhtml), None)
                if first:
                    phtml = self._fetch(f"{self.siteUrl}/playGV{first.group(1)}-{first.group(2)}-{first.group(3)}/")
                    purl = self._extract_play_url(phtml)
                    if purl:
                        return {"parse": 0, "playUrl": "", "url": purl, "header": header}
            except Exception:
                pass
            return {"parse": 1, "playUrl": "", "url": detail_url, "header": header}
        play_page = f"{self.siteUrl}/playGV{raw_target}/"
        url = self._extract_play_url(self._fetch(play_page))
        if url and (".m3u8" in url or ".mp4" in url):
            return {"parse": 0, "playUrl": "", "url": url, "header": header}
        return {"parse": 1, "playUrl": "", "url": url or play_page, "header": header}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        if page > 1:
            return {"list": [], "page": page, "pagecount": 1, "limit": 50, "total": 0}
        data = json.loads(self._fetch(self.siteUrl + "/index.php/ajax/suggest", {"mid": 1, "wd": key, "limit": 50}))
        videos = [{"vod_id": str(item.get("id")), "vod_name": item.get("name") or "", "vod_pic": self._poster_url(item.get("pic") or ""), "vod_remarks": _format_remarks(BRAND_NAME, ""), "style": {"type": "rect", "ratio": 0.75}} for item in data.get("list") or []]
        total = data.get("total")
        return {"list": videos, "page": page, "pagecount": 1, "limit": 50, "total": total if isinstance(total, int) else len(videos)}

    def liveContent(self, url=""):
        return {"list": []}

    def proxy(self, params):
        return [404, "text/plain", b"not found"]
