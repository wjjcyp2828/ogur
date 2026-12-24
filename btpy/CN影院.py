# CN影院 標準版爬虫（requests.Session()）
import re
import json
import html as html_lib
import urllib.parse
import requests

from base.spider import Spider

TIMEOUT_S = 8.0
PAGE_SIZE = 10
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

CATS = [
    ("1", "电影"), ("2", "电视剧"), ("3", "综艺"), ("4", "动漫"), ("39", "短剧"),
]

SUBTYPES = {
    "1": [("6", "剧情片"), ("7", "动作片"), ("9", "喜剧片"), ("11", "恐怖片"), ("20", "爱情片"), ("21", "科幻片"), ("22", "动画片"), ("23", "战争片")],
    "2": [("13", "国产剧"), ("14", "欧美剧"), ("15", "日本剧"), ("16", "韩国剧"), ("24", "海外剧")],
    "3": [("25", "大陆综艺"), ("26", "欧美综艺"), ("27", "日韩综艺")],
    "4": [("28", "国产动漫"), ("29", "日韩动漫"), ("30", "欧美动漫"), ("31", "海外动漫")],
    "39": [("47", "穿越短剧"), ("44", "神豪短剧"), ("45", "重生短剧"), ("46", "复仇短剧")],
}

AREAS = ["中国大陆", "香港", "台湾", "美国", "日本", "韩国", "英国", "法国", "泰国", "印度", "加拿大", "德国", "澳大利亚", "其它"]
YEARS = ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010"]
LANGS = ["国语", "普通话", "汉语普通话", "粤语", "英语", "日语", "韩语", "其它"]
MOVIE_CLASS = {"6": "剧情", "7": "动作", "9": "喜剧", "11": "恐怖", "20": "爱情", "21": "科幻", "22": "动画", "23": "战争"}


class NotFoundError(Exception):
    pass


def clean_text(s):
    t = html_lib.unescape(str(s or ""))
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def is_clean_text(s):
    t = str(s or "")
    return bool(t) and "导演" not in t and "導演" not in t


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = "https://www.csxyy.com"
        self.token = ""
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.siteUrl = host
        self.token = str(self.options.get("token") or "").strip()
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        try:
            self.session.close()
        except Exception:
            pass
        return None

    def _headers(self, referer=""):
        h = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Connection": "keep-alive",
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch(self, target_url, referer=""):
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        last_err = ""
        for _ in range(2):
            try:
                resp = self.session.get(target_url, headers=self._headers(referer), timeout=TIMEOUT_S)
                code = int(resp.status_code)
                err = "" if 200 <= code < 300 else "HTTP %s" % code
                return {"code": code, "text": resp.text or "", "err": err}
            except Exception as e:
                last_err = str(e)
        return {"code": -1, "text": "", "err": last_err}

    def _fetch_text(self, url, referer=""):
        res = self._fetch(url, referer)
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("请求暂时不可用（HTTP %s）" % code)
        return res.get("text", "")

    def _full_url(self, url):
        s = str(url or "").strip()
        if not s:
            return ""
        if s.startswith("//"):
            return "https:" + s
        if s.startswith(("http://", "https://")):
            return s
        return urllib.parse.urljoin(self.siteUrl + "/", s)

    def _format_pic(self, url):
        u = self._full_url(url)
        if not u:
            return ""
        return "%s@Referer=%s&User-Agent=%s" % (
            u,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(UA, safe=""),
        )

    def _parse_cards(self, html_text):
        items, seen = [], set()
        for m in re.finditer(r'<a([^>]*href="/movie/(\d+)"[^>]*)>([\s\S]*?)</a>', html_text or ""):
            attrs, vid, block = m.group(1), m.group(2), m.group(3)
            if "public-list-exp" not in attrs or vid in seen:
                continue
            tm = re.search(r'title="([^"]*)"', attrs)
            title = clean_text(tm.group(1)) if tm else ""
            if not title:
                am = re.search(r'alt="([^"]*)"', block)
                if am:
                    title = clean_text(am.group(1))
                    if title.endswith("封面图"):
                        title = title[:-3]
            if not title:
                continue
            pm = re.search(r'data-src="([^"]+)"', block)
            poster = self._format_pic(pm.group(1)) if pm else ""
            if not poster:
                continue
            nm = re.search(r'<span class="public-list-prb[^>]*>([\s\S]*?)</span>', block)
            remarks = clean_text(nm.group(1)) if nm else ""
            seen.add(vid)
            items.append({"vod_id": vid, "vod_name": title, "vod_pic": poster, "vod_remarks": remarks})
        return items

    def _ajax_items(self, lst):
        items, seen = [], set()
        for x in lst or []:
            if not isinstance(x, dict):
                continue
            vid = str(x.get("vod_id") or "").strip()
            title = clean_text(str(x.get("vod_name") or ""))
            raw_pic = str(x.get("vod_pic") or "").strip()
            poster = self._format_pic(raw_pic) if len(raw_pic) > 8 else ""
            if not vid or not title or not poster or vid in seen:
                continue
            remarks = clean_text(str(x.get("vod_remarks") or "")) or " ".join(
                b for b in [clean_text(str(x.get("vod_year") or "")), clean_text(str(x.get("vod_area") or ""))] if b
            )
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": poster,
                "vod_remarks": remarks,
                "vod_year": str(x.get("vod_year") or ""),
                "vod_area": str(x.get("vod_area") or ""),
            })
        return items

    def _filters(self):
        def opts(values):
            return [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in values]
        return {
            tid: [
                {"key": "type", "name": "分类", "value": [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in SUBTYPES[tid]]},
                {"key": "area", "name": "地区", "value": opts(AREAS)},
                {"key": "year", "name": "年份", "value": opts(YEARS)},
                {"key": "lang", "name": "语言", "value": opts(LANGS)},
                {"key": "by", "name": "排序", "value": [{"n": "最新", "v": ""}, {"n": "最热", "v": "hits"}, {"n": "评分", "v": "score"}]},
            ]
            for tid, _name in CATS
        }

    def homeContent(self, filter):
        result = {"class": [{"type_id": tid, "type_name": name} for tid, name in CATS]}
        if filter:
            result["filters"] = self._filters()
        return result

    def homeVideoContent(self):
        return {"list": self._parse_cards(self._fetch_text(self.siteUrl + "/"))}

    def _extend_dict(self, extend):
        if isinstance(extend, dict):
            return extend
        if extend:
            try:
                parsed = json.loads(extend)
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}

    def _search_page(self, segments, page):
        url = self.siteUrl + "/search/" + "/".join(segments) + (f"/page/{page}" if page > 1 else "")
        text = self._fetch_text(url)
        items = self._parse_cards(text)
        m = re.search(r"共(\d+)条数据,当前\d+/(\d+)页", text)
        if m:
            total, pagecount = int(m.group(1)), int(m.group(2))
            if page > pagecount:
                items = []
        elif page == 1:
            total, pagecount = len(items), 1
        else:
            total, pagecount, items = 0, 1, []
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        tid = str(tid or "").strip()
        if tid not in SUBTYPES:
            raise RuntimeError("Unknown category")
        ext = self._extend_dict(extend)
        wanted = str(ext.get("type") or "").strip()
        area = str(ext.get("area") or "").strip()
        year = str(ext.get("year") or "").strip()
        lang = str(ext.get("lang") or "").strip()
        by = str(ext.get("by") or "").strip()
        if area or year or lang or by:
            segments = []
            if tid == "1" and wanted in MOVIE_CLASS:
                segments.append("class/" + urllib.parse.quote(MOVIE_CLASS[wanted]))
            if area:
                segments.append("area/" + urllib.parse.quote(area))
            if year:
                segments.append("year/" + urllib.parse.quote(year))
            if lang:
                segments.append("lang/" + urllib.parse.quote(lang))
            if by:
                segments.append("by/" + urllib.parse.quote(by))
            return self._search_page(segments, page)
        use_tid = wanted if (wanted and any(v == wanted for v, _n in SUBTYPES[tid])) else tid
        url = "%s/index.php/ajax/data?mid=1&tid=%s&page=%s&limit=10" % (self.siteUrl, use_tid, page)
        data = json.loads(self._fetch_text(url))
        if not isinstance(data, dict) or int(data.get("code") or 0) != 1:
            raise RuntimeError("列表数据异常")
        pagecount = int(data.get("pagecount") or 0)
        total = int(data.get("total") or 0)
        items = self._ajax_items(data.get("list"))
        if pagecount > 0 and page > pagecount:
            items = []
        return {"list": items, "page": page, "pagecount": pagecount if pagecount > 0 else 1, "limit": PAGE_SIZE, "total": total}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        url = (
            self.siteUrl + "/search/wd/" + urllib.parse.quote(keyword)
            if page == 1
            else self.siteUrl + "/search/page/" + str(page) + "/wd/" + urllib.parse.quote(keyword)
        )
        text = self._fetch_text(url)
        items = self._parse_cards(text)
        m = re.search(r"共(\d+)条数据,当前\d+/(\d+)页", text)
        if m:
            total, pagecount = int(m.group(1)), int(m.group(2))
            if page > pagecount:
                items = []
        elif page == 1:
            total, pagecount = len(items), 1
        else:
            total, pagecount, items = 0, 1, []
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.siteUrl, "━" * 28]

    def _meta_li(self, html_text, label):
        m = re.search(r"<li[^>]*><em class=\"cor4\">" + label + r"：</em>([\s\S]*?)</li>", html_text or "")
        return clean_text(m.group(1)) if m else ""

    def _parse_sources(self, html_text, vid):
        tabs = []
        tab_idx = html_text.find("anthology-tab")
        tab_end = html_text.find("anthology-list", tab_idx) if tab_idx != -1 else -1
        tab_slice = html_text[tab_idx:tab_end] if (tab_idx != -1 and tab_end != -1) else (html_text[tab_idx:tab_idx + 3000] if tab_idx != -1 else "")
        for tm in re.finditer(r'<a class="swiper-slide">([\s\S]*?)</a>', tab_slice):
            text = clean_text(tm.group(1))
            oi, ci = text.find("【"), text.find("】")
            name = text[oi + 1:ci] if (oi != -1 and ci > oi) else (re.sub(r"[0-9]+$", "", text).strip() if "badge" in tm.group(1) else text)
            if name:
                tabs.append(name)
        boxes = []
        for bm in re.finditer(r'<div class="anthology-list-box[^"]*">([\s\S]*?)</ul>', html_text):
            episodes = [
                (clean_text(em.group(4)) or ("第" + em.group(3) + "集"), "%s-%s-%s" % (vid, em.group(1), em.group(3)))
                for em in re.finditer(r'data-play-sid="(\d+)"[^>]*href="/movie-play/(\d+)-(\d+)"[^>]*>([^<]*)<', bm.group(1))
            ]
            if episodes:
                boxes.append(episodes)
        return [(tabs[i] if i < len(tabs) else ("线路" + str(i + 1)), eps) for i, eps in enumerate(boxes)]

    def _parse_related(self, html_text, self_vid):
        idx = html_text.find("相关影片")
        if idx == -1:
            return []
        end_idx = html_text.find('<div class="info-parameter', idx)
        if end_idx == -1:
            end_idx = html_text.find("<footer", idx)
        slice_text = html_text[idx:end_idx] if end_idx != -1 else html_text[idx:]
        return [(c["vod_name"], c["vod_id"]) for c in self._parse_cards(slice_text) if c["vod_id"] != self_vid]

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise NotFoundError("未找到该影片")
        res = self._fetch(self.siteUrl + "/movie/" + vid)
        status, text = res.get("code", 0), res.get("text", "")
        if status == -1:
            raise RuntimeError("详情请求失败：" + str(res.get("err") or "网络错误"))
        if status == 404:
            raise NotFoundError("未找到该影片")
        if not 200 <= status < 300:
            raise RuntimeError("详情暂时不可用（HTTP %s）" % status)
        h1m = re.search(r"<h1[^>]*>([^<]*)</h1>", text)
        title = clean_text(h1m.group(1)) if h1m else ""
        sources = self._parse_sources(text, vid)
        if not title and not sources:
            raise NotFoundError("未找到该影片")
        if not title:
            tm = re.search(r"<title>([^<]*)</title>", text)
            if tm:
                raw = clean_text(tm.group(1))
                ob, cb = raw.find("《"), raw.find("》")
                title = raw[ob + 1:cb] if (ob != -1 and cb > ob) else vid
        pm = re.search(r'data-src="([^"]+)"', text)
        poster = self._format_pic(pm.group(1)) if pm else ""
        year = self._meta_li(text, "年份")
        area = self._meta_li(text, "地区")
        type_text = self._meta_li(text, "类型")
        lang = self._meta_li(text, "语言")
        status_text = self._meta_li(text, "状态")
        synopsis = self._meta_li(text, "简介")
        if not synopsis:
            dm = re.search(r'<meta name="description"[^>]*content="([^"]*)"', text)
            if dm:
                synopsis = clean_text(dm.group(1))
        actors = list(dict.fromkeys(clean_text(am.group(1)) for am in re.finditer(r'<a[^>]*href="/search/actor/[^"]*"[^>]*>([^<]+)</a>', text) if clean_text(am.group(1))))
        related = self._parse_related(text, vid)
        lines = self._brand_block()
        body = clean_text(synopsis)
        if not is_clean_text(body):
            parts = [p for p in [f"标题：{title}" if is_clean_text(title) else "", f"分类：{type_text}" if (type_text and is_clean_text(type_text)) else "", f"片源：{sources[0][0]}" if (sources and is_clean_text(sources[0][0])) else "", f"编号：{vid}"] if p]
            body = " · ".join(parts)
            rel_names = [n for n, _i in related if is_clean_text(n)][:6]
            if rel_names and "导演" not in "、".join(rel_names):
                body += " · 相关推荐：" + "、".join(rel_names)
        if body:
            lines.append(body)
        if sources and related:
            rel_eps = [(name, "rel-" + rid) for name, rid in related]
            if len(sources[0][1]) == 1:
                sources[0] = (sources[0][0], [(title, sources[0][1][0][1])] + rel_eps)
            else:
                sources.append(("相关推荐", rel_eps))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_year": year,
            "vod_area": area,
            "vod_lang": lang,
            "vod_actor": ",".join(actors + [self.brandActor]),
            "vod_director": self.brandDirector,
            "vod_remarks": status_text,
            "vod_content": "\n".join(lines),
            "vod_play_from": "$$$".join(n for n, _ in sources),
            "vod_play_url": "$$$".join("#".join("%s$%s" % (en, ei) for en, ei in eps) for _, eps in sources),
        }
        if type_text:
            vod["vod_class"] = type_text
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            try:
                vods.append(self._detail(video_id))
            except NotFoundError:
                return {"list": []} if len(ids) == 1 else {"list": [], "msg": "未找到该影片"}
            except Exception as e:
                return {"list": [], "msg": str(e)}
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags):
        pid = str(id or "").strip()
        if pid.startswith("rel-"):
            vod = self._detail(pid[4:])
            first_ep = ((vod.get("vod_play_url") or "").split("$$$")[0]).split("#")[0]
            if "$" not in first_ep:
                raise RuntimeError("未找到可播放线路")
            pid = first_ep.split("$", 1)[1]
        m = re.match(r"^(\d+)-(\d+)-(\d+)$", pid)
        if not m:
            raise RuntimeError("未找到可播放线路")
        vid, sid, nid = m.group(1), m.group(2), m.group(3)
        play_url = "%s/movie-play/%s-%s-%s" % (self.siteUrl, vid, sid, nid)
        text = self._fetch_text(play_url, self.siteUrl + "/movie/" + vid)
        um = re.search(r'player_aaaa=[\s\S]*?"url":"((?:\\.|[^"\\])*)"', text)
        if not um or not um.group(1):
            raise RuntimeError("未获取到有效播放地址")
        video_url = um.group(1).replace("\\/", "/")
        return {
            "parse": 0,
            "url": video_url,
            "header": {"User-Agent": UA, "Referer": play_url},
        }
