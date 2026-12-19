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
PAGE_SIZE = 24
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)")


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return ("%s | %s" % (brand, clean_meta)) if clean_meta else brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "阿福影视"
        self.siteUrl = "https://www.pbpb.tv"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.posterRatio = 0.67
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        self.options = {}
        self._session = requests.Session()
        self.years = ["", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015"]
        self.sorts = [("time", "最新"), ("hits", "最热"), ("score", "评分")]
        self.areas1 = ["", "大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国", "泰国", "印度", "西班牙", "加拿大", "俄罗斯"]
        self.areas2 = self.areas1 + ["新加坡", "其它"]
        self.areas3 = ["", "大陆", "香港", "台湾", "美国", "日本", "韩国"]
        self.filterDefs = {
            "1": ([("1", "全部"), ("5", "动作片"), ("6", "喜剧片"), ("7", "恐怖片"), ("8", "科幻片"), ("9", "爱情片"), ("10", "剧情片"), ("11", "战争片")], self.areas1),
            "2": ([("2", "全部"), ("13", "国产剧"), ("14", "港台剧"), ("15", "欧美剧"), ("16", "日韩剧"), ("17", "海外剧")], self.areas2),
            "3": ([("3", "全部"), ("21", "动画电影"), ("22", "动画剧集")], self.areas3),
            "4": ([("4", "全部"), ("23", "节目秀"), ("12", "纪录片"), ("26", "赛事")], self.areas3),
        }
        self.classes = [
            {"type_id": "featured", "type_name": "精选"},
            {"type_id": "1", "type_name": "电影"},
            {"type_id": "2", "type_name": "电视剧"},
            {"type_id": "3", "type_name": "动漫"},
            {"type_id": "4", "type_name": "综艺"},
            {"type_id": "hot", "type_name": "排行榜"},
            {"type_id": "new", "type_name": "今日更新"},
        ]
        self.liRe = re.compile(r'<li[^>]*class=["\'][^"\']*stui-vodlist__item[^"\']*["\'][^>]*>([\s\S]*?)</li>', re.I)
        self.aRe = re.compile(r'(<a[^>]+class=["\'][^"\']*stui-vodlist__thumb[^"\']*["\'][^>]*>[\s\S]*?</a>)', re.I)
        self.hrefRe = re.compile(r'href=["\']([^"\']*\/(?:html|v|play|yun)\/(\d+)[^"\']*)["\']', re.I)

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
        return urlsplit(str(url or "")).path.lower().endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _abs_url(self, path):
        text = str(path or "")
        return text if text.startswith("http") else self.siteUrl + ("" if text.startswith("/") else "/") + text

    def _request(self, path, extra_headers=None):
        url = self._abs_url(path)
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        if extra_headers:
            headers.update(extra_headers)
        for _ in range(2):
            try:
                resp = self._session.get(url, headers=headers, timeout=TIMEOUT_SEC, verify=False)
                resp.encoding = resp.apparent_encoding or "utf-8"
                text = resp.text or ""
                if 200 <= resp.status_code < 300:
                    return (resp.status_code, text)
            except Exception:
                continue
        return (0, "")

    def _fetch(self, path, extra_headers=None):
        code, text = self._request(path, extra_headers)
        return text if 200 <= code < 300 else ""

    def _strip(self, s):
        if not s:
            return ""
        t = re.sub(r"<[^>]+>", "", str(s))
        for k, v in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
            t = t.replace(k, v)
        return re.sub(r"\s+", " ", t).strip()

    def _clean_pic(self, pic):
        if not pic:
            return ""
        p = str(pic).strip()
        if "load.gif" in p:
            return ""
        if p.startswith("//"):
            p = "https:" + p
        elif p.startswith("/"):
            p = self.siteUrl + p
        return p.split("@Referer")[0].split("@User-Agent")[0].strip()

    def _parse_cards(self, html_text):
        text = str(html_text or "")
        if not text:
            return []
        blocks = self.liRe.findall(text) or self.aRe.findall(text)
        cards, seen = [], set()
        for b in blocks:
            hm = self.hrefRe.search(b)
            if not hm or hm.group(2) in seen:
                continue
            vid = hm.group(2)
            tm = re.search(r'title=["\']([^"\']+)["\']', b, re.I) or re.search(r'alt=["\']([^"\']+)["\']', b, re.I)
            title = self._strip(tm.group(1)) if tm else ""
            if not title:
                continue
            seen.add(vid)
            pm = re.search(r'(?:data-original|data-src|data-bg)=["\']([^"\']+)["\']', b, re.I) or re.search(r'src=["\']([^"\']+)["\']', b, re.I)
            pic = self._clean_pic(pm.group(1).strip()) if pm else ""
            rm = re.search(r'<span[^>]+class=["\'][^"\']*pic-text[^"\']*["\'][^>]*>([\s\S]*?)</span>', b, re.I)
            raw_remarks = self._strip(rm.group(1)) if rm else ""
            cards.append({"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": format_remarks(self.brandName, raw_remarks), "style": {"type": "rect", "ratio": self.posterRatio}})
        return cards

    def _filter_rows(self, tid):
        cls_opts, areas = self.filterDefs[tid]
        return [
            {"key": "class", "name": "类型", "init": tid, "value": [{"n": n, "v": v} for v, n in cls_opts]},
            {"key": "area", "name": "地区", "init": "", "value": [{"n": v or "全部", "v": v} for v in areas]},
            {"key": "year", "name": "年份", "init": "", "value": [{"n": y or "全部", "v": y} for y in self.years]},
            {"key": "by", "name": "排序", "init": "time", "value": [{"n": n, "v": v} for v, n in self.sorts]},
        ]

    def _category_url(self, tid, page, ext):
        t = str(tid or "1").strip()
        if t == "featured":
            return "/"
        if t == "hot":
            return "/hot.html" if page <= 1 else f"/hot-{page}.html"
        if t == "new":
            return "/new.html" if page <= 1 else f"/new-{page}.html"
        slots = [""] * 12
        slots[0] = str(ext.get("class") or "") or t
        if ext.get("area"):
            slots[1] = quote(str(ext["area"]), safe="")
        slots[2] = str(ext.get("by") or "") or "time"
        if page > 1:
            slots[8] = str(page)
        if ext.get("year"):
            slots[11] = str(ext["year"])
        return "/class/" + "-".join(slots) + ".html"

    def _page_num(self, pg):
        try:
            page = int(pg)
            return page if page >= 1 else 1
        except Exception:
            return 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _max_page(self, html_text):
        text = str(html_text or "")
        idx = text.find("stui-page")
        if idx < 0:
            return 0
        seg = text[idx:idx + 4000]
        m = re.search(r">(\d+)\s*/\s*(\d+)<", seg)
        if m:
            try:
                return int(m.group(2))
            except Exception:
                return 0
        pages = [int(x) for x in re.findall(r"-(\d+)(?:---|\.html)", seg)]
        return max(pages) if pages else 0

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            result["filters"] = {tid: self._filter_rows(tid) for tid in self.filterDefs}
        return result

    def homeVideoContent(self):
        items = self._parse_cards(self._fetch("/"))[:20]
        if not items:
            items = self._parse_cards(self._fetch(self._category_url("1", 1, {})))[:20]
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        t = str(tid or "").strip()
        if t == "featured" and page > 1:
            return self._empty(page)
        ext = extend if isinstance(extend, dict) else {}
        html_text = self._fetch(self._category_url(t, page, ext))
        items = self._parse_cards(html_text)
        if not items:
            return self._empty(page)
        if t in ("featured", "hot"):
            pagecount = 1
        else:
            max_page = self._max_page(html_text)
            if max_page and page > max_page:
                return self._empty(page)
            pagecount = max_page if max_page >= page else (page + 1 if len(items) >= PAGE_SIZE else page)
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword or page > 1:
            return self._empty(page)
        url = "/index.php/ajax/suggest?mid=1&wd=" + quote(keyword, safe="") + f"&limit={PAGE_SIZE}&page={page}"
        res_text = self._fetch(url, {"X-Requested-With": "XMLHttpRequest"})
        items, total = [], 0
        if res_text:
            try:
                data = json.loads(res_text)
                total = int(data.get("total") or 0) if isinstance(data, dict) else 0
                for item in (data.get("list") or []) if isinstance(data, dict) else []:
                    if isinstance(item, dict) and item.get("id") and item.get("name"):
                        items.append({"vod_id": str(item["id"]).strip(), "vod_name": str(item["name"]).strip(), "vod_pic": self._clean_pic(str(item.get("pic") or "")), "vod_remarks": self.brandName, "style": {"type": "rect", "ratio": self.posterRatio}})
            except Exception:
                items, total = [], 0
        return {"list": items, "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": total} if items else self._empty(page)

    def _playlist_blocks(self, html_text):
        return re.findall(r'<ul[^>]+class=["\'][^"\']*stui-content__playlist[^"\']*["\'][^>]*>([\s\S]*?)</ul>', html_text, re.I) or re.findall(r'<ul[^>]+class=["\'][^"\']*(?:playlist|play-list)[^"\']*["\'][^>]*>([\s\S]*?)</ul>', html_text, re.I)

    def _play_sources(self, html_text):
        tabs = [self._strip(m) for m in re.findall(r'<a[^>]+data-toggle=["\']tab["\'][^>]*>([\s\S]*?)</a>', html_text, re.I)]
        tabs += [self._strip(m) for m in re.findall(r'<h3[^>]*class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</h3>', html_text, re.I)]
        sources = []
        for idx, block in enumerate(self._playlist_blocks(html_text)):
            episodes = []
            for am in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', block, re.I):
                href = am.group(1).strip()
                c_name = self._strip(am.group(2)).replace("$", "_").replace("#", "_").strip()
                if href and c_name:
                    episodes.append(c_name + "$" + json.dumps({"playPath": href}, ensure_ascii=False))
            if episodes:
                line_name = ("🦋 " + tabs[idx]) if (idx < len(tabs) and tabs[idx] and any(k in tabs[idx] for k in ("线", "路", "源", "专", "播"))) else ("🦋 蝴蝶专线 " + str(idx + 1))
                sources.append((line_name, episodes))
        return sources

    def _related(self, html_text, self_id):
        idx = html_text.find("相关推荐")
        if idx < 0:
            return []
        seg = html_text[idx:idx + 30000]
        ulm = re.search(r"<ul[^>]*>([\s\S]*?)</ul>", seg, re.I)
        return [c for c in self._parse_cards(ulm.group(0) if ulm else seg) if c["vod_id"] != self_id]

    def _first_play_path(self, html_text):
        for _, eps in self._play_sources(html_text):
            if eps:
                try:
                    return str(json.loads(eps[0].split("$", 1)[1]).get("playPath") or "")
                except Exception:
                    return ""
        return ""

    def _fold(self, text):
        return re.sub(r"\s+", " ", str(text or "")).strip()

    def _banned(self, text):
        t = str(text or "")
        return bool(COUNT_RE.search(t)) or ("解析汇聚" in t)

    def _clean_intro(self, raw_fragment):
        if not raw_fragment:
            return ""
        t = re.sub(r"<br[^>]*>|</p>", "\n", str(raw_fragment), flags=re.I)
        t = self._strip(t)
        lines = [self._fold(l) for l in t.split("\n") if self._fold(l) and "导演" not in l and not self._banned(l)]
        joined = " ".join(lines)
        return "" if (not joined or "导演" in joined or self._banned(joined)) else joined

    def _sanitize_element(self, text):
        return self._fold(text).replace("导演", "导·演")

    def _structured(self, title, cls_name, source_names, vid, related_names):
        candidates = ["标题：" + title] + (["分类：" + cls_name] if cls_name else []) + ["片源：" + ("、".join(source_names) if source_names else self.siteName), "编号：" + vid]
        names = [self._sanitize_element(n) for n in related_names[:6] if self._sanitize_element(n) and not self._banned(n)]
        if names:
            candidates.append("相关推荐：" + "、".join(names))
        elements = [self._sanitize_element(c) for c in candidates if self._sanitize_element(c) and not self._banned(c)]
        joined = " · ".join(elements)
        if "导演" in joined or self._banned(joined):
            elements = [e for e in elements if "导演" not in e and not self._banned(e)]
            joined = " · ".join(elements)
        return joined

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        vid = raw_id.split("|")[0].strip() if "|" in raw_id else raw_id
        if not vid:
            raise ValueError("empty video id")
        code, html_text = self._request("/html/" + vid + ".html")
        if code == 404 or "页面不存在" in html_text:
            raise ValueError("未找到该视频")
        if not html_text or not 200 <= code < 300:
            raise RuntimeError("详情请求失败")
        tm = re.search(r'<h1[^>]*class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</h1>', html_text, re.I) or re.search(r"<title>([\s\S]*?)</title>", html_text, re.I)
        title = self._strip(tm.group(1)).split(" - ")[0].strip() if tm else ""
        if not title:
            raise RuntimeError("详情解析失败")
        pic = ""
        thumb_m = re.search(r'class=["\'][^"\']*(?:stui-content__thumb|vod-img)[^"\']*["\']', html_text, re.I)
        scope = html_text[thumb_m.start():thumb_m.start() + 3000] if thumb_m else ""
        pm = (re.search(r'<img[^>]+(?:data-original|data-src)=["\']([^"\']+)["\']', scope, re.I) if scope else None) or re.search(r'background(?:-image)?\s*:\s*url\(["\']?([^"\'\)]+)["\']?\)', html_text, re.I) or (re.search(r'<img[^>]+src=["\']([^"\']+)["\']', scope, re.I) if scope else None)
        if pm:
            pic = self._clean_pic(pm.group(1).strip())
        dm = re.search(r'<span[^>]+class=["\'][^"\']*detail-content[^"\']*["\'][^>]*>([\s\S]*?)</span>', html_text, re.I) or re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', html_text, re.I)
        raw_desc = dm.group(1) if dm else ""
        year = area = remarks = ""
        for mm2 in re.finditer(r'<p[^>]*class=["\'][^"\']*data[^"\']*["\'][^>]*>([\s\S]*?)</p>', html_text, re.I):
            clean_m = self._strip(mm2.group(1))
            if "年份" in clean_m or "年代" in clean_m:
                year = clean_m.split("：")[-1].strip()
            elif "地区" in clean_m or "地域" in clean_m:
                area = clean_m.split("：")[-1].strip()
            elif "类型" in clean_m:
                remarks = clean_m.split("：")[-1].strip()
        sources = self._play_sources(html_text)
        if not sources:
            raise RuntimeError("该视频暂无可播放线路")
        play_froms = [name for name, _ in sources]
        froms = list(play_froms)
        play_urls = ["#".join(eps) for _, eps in sources]
        related = self._related(html_text, vid)
        if related:
            rel_eps = [r["vod_name"].replace("$", "").replace("#", "").strip() + "$" + json.dumps({"related": r["vod_id"]}, ensure_ascii=False) for r in related if r["vod_name"].strip()]
            if rel_eps:
                froms.append("相关推荐")
                play_urls.append("#".join(rel_eps))
        body = self._clean_intro(raw_desc) or self._structured(title, remarks, play_froms, vid, [r["vod_name"] for r in related])
        content_lines = self._brand_block() + ([body] if body else [])
        vod = {
            "vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "vod_remarks": format_remarks(self.brandName, remarks), "vod_year": year, "vod_class": remarks, "vod_area": area,
            "vod_actor": self.brandActor, "vod_director": self.brandDirector, "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(froms), "vod_play_url": "$$$".join(play_urls), "style": {"type": "rect", "ratio": self.posterRatio},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        result = dict(responses[0])
        result["list"] = [item for r in responses for item in r.get("list", [])]
        return result

    def _unescape(self, s):
        return re.sub(r"\\/|/\\", "/", str(s))

    def playerContent(self, flag, id, vipFlags):
        play_path = related_id = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_path = str(data.get("playPath") or "").strip()
                related_id = str(data.get("related") or "").strip()
        except Exception:
            pass
        headers = {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        if related_id:
            rel_html = self._fetch("/html/" + related_id + ".html")
            play_path = self._first_play_path(rel_html) if rel_html else ""
            if not play_path:
                return {"parse": 1, "playUrl": "", "url": self.siteUrl + "/html/" + related_id + ".html", "header": headers}
        play_path = play_path or str(id or "").strip()
        if not play_path:
            return {"parse": 1, "playUrl": "", "url": self.siteUrl + "/", "header": headers}
        html_text = self._fetch(play_path)
        real_url = ""
        if html_text:
            m = re.search(r'"url"\s*:\s*"([^"]+\.(?:m3u8|mp4)[^"]*)"', html_text, re.I)
            if m:
                real_url = self._unescape(m.group(1))
            if not real_url:
                m_any = re.search(r"var\s+player_aaaa\s*=\s*(\{[\s\S]*?\});", html_text, re.I)
                if m_any:
                    try:
                        real_url = str(json.loads(m_any.group(1)).get("url") or "")
                    except Exception:
                        pass
            if not real_url:
                m_m3u8 = re.search(r"(https?://[^\s\"'$<>]+\.m3u8[^\s\"'$<>]*)", html_text, re.I)
                if m_m3u8:
                    real_url = self._unescape(m_m3u8.group(1))
        real_url = str(real_url or "").strip()
        if not real_url:
            return {"parse": 1, "playUrl": "", "url": self._abs_url(play_path), "header": headers}
        if real_url.startswith("//"):
            real_url = "https:" + real_url
        elif real_url.startswith("/"):
            real_url = self.siteUrl + real_url
        path = urlsplit(real_url).path.lower()
        if path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            return {"parse": 0, "url": real_url, "header": headers}
        if real_url.startswith("http"):
            return {"parse": 0, "url": real_url, "header": headers, "format": "hls"}
        return {"parse": 1, "playUrl": "", "url": self._abs_url(play_path), "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
