# 茶杯狐 標準版爬虫（requests.Session()）
import json
import re
import urllib.parse
from urllib.parse import quote, urlsplit
import requests

from base.spider import Spider

TIMEOUT_S = 8.0
VIDEO_EXTS = (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd", ".mov", ".webm")


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return f"{brand} | {clean_meta}" if clean_meta else brand


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteName = "茶杯狐"
        self.siteUrl = "https://pcupfox.com"
        self.token = ""
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "蝴蝶专线"
        self.posterRatio = 0.67
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        self.options = {}
        self.orderValues = ["hit", "commend"]
        self.classes = [
            {"type_id": "1", "type_name": "电影"}, {"type_id": "2", "type_name": "电视剧"},
            {"type_id": "3", "type_name": "综艺"}, {"type_id": "4", "type_name": "动漫"},
            {"type_id": "5", "type_name": "动作片"}, {"type_id": "6", "type_name": "爱情片"},
            {"type_id": "7", "type_name": "科幻片"}, {"type_id": "8", "type_name": "恐怖片"},
            {"type_id": "9", "type_name": "战争片"}, {"type_id": "10", "type_name": "喜剧片"},
            {"type_id": "11", "type_name": "纪录片"}, {"type_id": "12", "type_name": "剧情片"},
            {"type_id": "13", "type_name": "大陆剧"}, {"type_id": "14", "type_name": "港台剧"},
            {"type_id": "15", "type_name": "欧美剧"}, {"type_id": "16", "type_name": "日韩剧"},
        ]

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
        self.token = str(self.options.get("token") or "").strip()
        return None

    def isVideoFormat(self, url):
        return urlsplit(str(url or "")).path.lower().endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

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
            "User-Agent": self._ua,
            "Referer": referer or (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {"code": 0, "text": "", "err": ""}
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.get(target_url, headers=self._headers(referer), timeout=TIMEOUT_S)
                code = int(resp.status_code)
                text = resp.text or ""
                if not 200 <= code < 300:
                    if code in (451, 403, 429) and attempt == 0:
                        continue
                    return {"code": code, "text": text, "err": f"HTTP {code}"}
                return {"code": code, "text": text, "err": ""}
            except Exception as e:
                last_err = str(e)
        return {"code": -1, "text": "", "err": last_err}

    def _fetch_text(self, target_url, referer=""):
        res = self._fetch(target_url, referer)
        return res.get("text", "") if 200 <= res.get("code", 0) < 300 else ""

    def _decode_entities(self, value):
        return (
            str(value or "")
            .replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
            .replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
        )

    def _abs_poster(self, raw):
        url = self._decode_entities(str(raw or "").strip())
        if not url:
            return ""
        if url.startswith("http://"):
            url = "https://" + url[7:]
        elif url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.siteUrl + url
        elif not url.startswith("http"):
            url = "https://" + url
        return "%s@Referer=%s&User-Agent=%s" % (
            url,
            quote(self.siteUrl + "/", safe=""),
            quote(self._ua, safe=""),
        )

    def _pick_poster(self, chunk):
        for pat in (r'data-src="([^"]+)"', r'data-original="([^"]+)"', r'src="([^"]+)"'):
            m = re.search(pat, chunk, re.I)
            if m and m.group(1) and "loading.png" not in m.group(1) and "load.png" not in m.group(1):
                return self._abs_poster(m.group(1))
        return ""

    def _parse_cards(self, html):
        out, seen = [], {}
        if not html:
            return out
        for m in re.finditer(r'<a[^>]*href="/movie/index(\d+)\.html"[^>]*>([\s\S]*?)</a>', html, re.I):
            vid, chunk = m.group(1), m.group(0)
            if not vid or vid in seen or "lazyload" not in chunk:
                continue
            poster = self._pick_poster(chunk)
            if not poster:
                continue
            tm = re.search(r'(?:title|alt)="([^"]+)"', chunk, re.I)
            title = self._decode_entities(tm.group(1)).strip() if (tm and tm.group(1)) else vid
            tail = html[m.end():m.end() + 1500]
            sm = re.search(r'<div class="module-item-text">([^<]*)</div>', tail, re.I) or re.search(r'<a[^>]*class="video-serial"[^>]*>([^<]*)</a>', tail, re.I)
            status = sm.group(1).strip() if sm else ""
            seen[vid] = True
            out.append({"vod_id": vid, "vod_name": title, "vod_pic": poster, "vod_remarks": format_remarks(self.brandName, status), "style": {"type": "rect", "ratio": self.posterRatio}})
        return out

    def _page_num(self, pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

    def _list_result(self, html, page, max_page):
        m = re.search(r'<span class="page-number page-current display">(\d+)</span>', html or "")
        if m and int(m.group(1)) != page:
            return self._empty(page)
        cards = self._parse_cards(html)
        if not cards:
            return self._empty(page)
        return {"list": cards, "page": page, "pagecount": max(max_page, page), "limit": len(cards), "total": 0}

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            row = {"key": "order", "name": "排序", "init": "", "value": [{"n": "时间排序", "v": ""}, {"n": "人气排序", "v": "hit"}, {"n": "评分排序", "v": "commend"}]}
            result["filters"] = {item["type_id"]: [row] for item in self.classes}
        return result

    def homeVideoContent(self):
        html = self._fetch_text(self.siteUrl + "/")
        if not html:
            return {"list": []}
        start = html.find("正在热播")
        if start != -1:
            end = html.find('<div class="module">', start)
            cards = self._parse_cards(html[start:end] if end != -1 else html[start:])
            if cards:
                return {"list": cards}
        return {"list": self._parse_cards(html)}

    def categoryContent(self, tid, pg, filter, extend):
        tid, page = str(tid or ""), self._page_num(pg)
        if not any(item["type_id"] == tid for item in self.classes):
            return self._empty(page)
        ext = extend if isinstance(extend, dict) else {}
        order = str(ext.get("order") or "")
        if order not in self.orderValues:
            order = ""
        if order:
            url = f"{self.siteUrl}/search.php?page={page}&searchtype=5&order={quote(order, safe='')}&tid={quote(tid, safe='')}"
        elif page > 1:
            url = f"{self.siteUrl}/frim/index{tid}-{page}.html"
        else:
            url = f"{self.siteUrl}/frim/index{tid}.html"
        html = self._fetch_text(url)
        if not html:
            return self._empty(page)
        pages = [int(x) for x in re.findall(rf"/frim/index{re.escape(tid)}-(\d+)\.html", html)]
        return self._list_result(html, page, max(pages) if pages else 0)

    def searchContent(self, key, quick, pg="1"):
        page, keyword = self._page_num(pg), str(key or "").strip()
        if not keyword:
            return self._empty(page)
        html = self._fetch_text(f"{self.siteUrl}/search.php?page={page}&searchword={quote(keyword, safe='')}&searchtype=")
        if not html:
            return self._empty(page)
        pages = [int(x) for x in re.findall(r"search\.php\?page=(\d+)", html)]
        return self._list_result(html, page, max(pages) if pages else 0)

    def _detail(self, video_id):
        vid = str(video_id or "")
        if not vid:
            return {"list": [], "msg": "未找到该影片"}
        res = self._fetch(f"{self.siteUrl}/movie/index{vid}.html")
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("详情页请求失败：" + (res.get("err") or "网络错误"))
        if code == 404:
            return {"list": [], "msg": "未找到该影片"}
        if not 200 <= code < 300:
            raise RuntimeError(f"详情页请求失败：HTTP {code}")
        html = res.get("text", "")
        if not html:
            raise RuntimeError("详情页返回为空")
        own_links = [(int(m.group(2)), int(m.group(3))) for m in re.finditer(r"/play/([0-9]+)-(\d+)-(\d+)\.html", html, re.I) if m.group(1) == vid]
        if not own_links:
            return {"list": [], "msg": "未找到该影片"}
        hm = re.search(r"<h1[^>]*>([^<]+)</h1>", html, re.I)
        title = hm.group(1).strip() if hm else vid
        tm = re.search(r"<title>([\s\S]*?)</title>", html, re.I)
        cm = re.search(r"_([^_]+)_茶杯狐", tm.group(1)) if tm else None
        cat_name = cm.group(1).strip() if cm else ""
        dm = re.search(r'<meta[^>]+(?:name="description"[^>]+content="([^"]*)"|content="([^"]*)"[^>]+name="description")', html, re.I)
        desc = self._decode_entities(dm.group(1) or dm.group(2)) if dm else ""
        ym = re.search(r"于(\d{4})年上映", desc)
        year = ym.group(1) if ym else ""
        si = desc.find("讲述的是")
        synopsis = desc[si + 4:].strip() if si != -1 else re.sub(r"^[^：]*剧情介绍：", "", desc).strip()
        actors = []
        a_start = html.find("主演：")
        if a_start != -1:
            a_end = html.find("更新：", a_start)
            a_seg = html[a_start:a_end] if a_end != -1 else html[a_start:a_start + 4000]
            actors = [m.group(1).strip() for m in re.finditer(r"<a[^>]*>([^<]+)</a>", a_seg, re.I) if m.group(1).strip() and m.group(1).strip() != "内详"]
        actors.append(self.brandActor)
        rk = html.find("备注：")
        rm = re.search(r'<div class="video-info-item">([^<]+)</div>', html[rk:rk + 500]) if rk != -1 else None
        remark = rm.group(1).strip() if rm else ""
        poster = ""
        for pm in re.finditer(r'<img[^>]*class="lazyload"[^>]*>', html, re.I):
            poster = self._pick_poster(pm.group(0))
            if poster:
                break
        if not poster:
            om = re.search(r'<meta[^>]+(?:property="og:image"[^>]+content="([^"]*)"|content="([^"]*)"[^>]+property="og:image")', html, re.I)
            if om:
                poster = self._abs_poster(om.group(1) or om.group(2))
        lines_map = {}
        for line_idx, ep_idx in own_links:
            lines_map.setdefault(line_idx, set()).add(ep_idx)
        play_from, play_url = [], []
        for line_idx in sorted(lines_map.keys()):
            play_from.append(self.lineName if not play_from else f"线路{line_idx + 1}")
            play_url.append("#".join(f"第{ep_idx + 1:02d}集${vid}-{line_idx}-{ep_idx}" for ep_idx in sorted(lines_map[line_idx])))
        related, seen_rel = [], {}
        r_start = html.find("猜你喜欢")
        if r_start != -1:
            r_end = html.find('<div class="module">', r_start)
            r_seg = html[r_start:r_end] if r_end != -1 else html[r_start:r_start + 13000]
            for rm2 in re.finditer(r'/movie/index(\d+)\.html"[^>]*title="([^"]*)"', r_seg, re.I):
                rvid, rtitle = rm2.group(1), self._decode_entities(rm2.group(2)).strip()
                if rvid and rvid != vid and rvid not in seen_rel:
                    seen_rel[rvid] = True
                    related.append((rvid, rtitle or rvid))
        if related:
            play_from.append("相关推荐")
            play_url.append("#".join(f"{rtitle.replace('$', '').replace('#', '').strip()}$rel:{rvid}" for rvid, rtitle in related))
        content_lines = ["🦋 蝴蝶影视官方交流群：@tvshare23", f"当前主站：{self.siteUrl}", "━" * 28, "━" * 7]
        if synopsis:
            content_lines.append(synopsis.replace("导演", ""))
        else:
            content_lines.append(f"标题：{title.replace('导演', '')}")
            if cat_name:
                content_lines.append(f"分类：{cat_name.replace('导演', '')}")
            content_lines.append(f"片源：{self.lineName}")
            content_lines.append(f"编号：{vid}")
        vod = {
            "vod_id": vid, "vod_name": title, "vod_pic": poster, "vod_bg": poster, "vod_background": poster, "vod_banner": poster,
            "vod_actor": "、".join(actors), "vod_director": self.brandDirector, "vod_remarks": format_remarks(self.brandName, remark),
            "vod_content": "\n".join(content_lines), "vod_play_from": "$$$".join(play_from), "vod_play_url": "$$$".join(play_url),
        }
        if cat_name:
            vod["type_name"] = vod["vod_tag"] = cat_name
        if year:
            vod["vod_year"] = year
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        for r in responses:
            if not r.get("list"):
                return {"list": [], "msg": r.get("msg") or "未找到该影片"}
        return {"list": [item for r in responses for item in r["list"]]}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "msg": "缺少播放标识"}
        if raw.startswith("rel:"):
            vid, line_idx, ep_idx = raw[4:], 0, 0
            if not vid.isdigit():
                return {"parse": 0, "msg": "缺少播放标识"}
        else:
            parts = raw.split("-")
            if len(parts) != 3 or not parts[0].isdigit():
                return {"parse": 0, "msg": "缺少播放标识"}
            vid, line_idx, ep_idx = parts[0], int(parts[1]), int(parts[2])
        play_url = f"{self.siteUrl}/play/{vid}-{line_idx}-{ep_idx}.html"
        detail_url = f"{self.siteUrl}/movie/index{vid}.html"
        headers = {"User-Agent": self._ua, "Referer": play_url}
        html = self._fetch_text(play_url, detail_url)
        m = re.search(r'var now="([^"]+)"', html or "")
        if not m or not m.group(1):
            return {"parse": 1, "playUrl": "", "url": play_url, "header": headers}
        url = m.group(1).strip()
        low = url.lower()
        if any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".mkv")):
            return {"parse": 0, "url": url, "header": headers}
        if url.startswith("http") and ".html" not in low:
            result = {"parse": 0, "url": url, "header": headers}
            if not urlsplit(url).path.lower().endswith(VIDEO_EXTS):
                result["format"] = "hls"
            return result
        return {"parse": 1, "playUrl": "", "url": url, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
