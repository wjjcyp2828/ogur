# -*- coding: utf-8 -*-
# 大米星球 通用爬虫（兼容 FongMi 与 OK影视标准版）
import re
import json
import base64
import gzip
import zlib
import sys
import time
import urllib.parse
from urllib.parse import quote, urlsplit

sys.path.append('..')
import requests
from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 40
SEARCH_PAGE_SIZE = 16


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "大米星球"
        self.siteUrl = "https://dmxq22.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.71
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
        self.options = {}
        self.badPicKeywords = [
            "loading",
            "load.gif",
            "icon.png",
            "frosted.png",
            "colour-bg",
            "logo"
        ]
        self.badSslDomains = [
            "rrcdnbf2.com",
            "rrcdnbf4.com",
            "ifznedy1.com",
            "m3u8.tv",
            "dmxq"
        ]
        self.commonBy = [
            ("", "全部排序"),
            ("time", "时间排序"),
            ("hits", "人气排序"),
            ("score", "评分排序")
        ]
        self.areaValues = [
            "",
            "大陆",
            "香港",
            "台湾",
            "美国",
            "日本",
            "韩国",
            "英国",
            "法国",
            "德国",
            "印度",
            "泰国",
            "丹麦",
            "瑞典",
            "巴西",
            "加拿大",
            "俄罗斯",
            "意大利",
            "比利时",
            "爱尔兰",
            "西班牙",
            "澳大利亚"
        ]
        self.langValues = [
            "",
            "国语",
            "英语",
            "粤语",
            "日语",
            "韩语",
            "法语",
            "德语",
            "泰语",
            "俄语",
            "闽南语",
            "丹麦语",
            "波兰语",
            "瑞典语",
            "印地语",
            "挪威语",
            "意大利语",
            "西班牙语"
        ]
        self.yearValues = [
            "",
            "2026",
            "2025",
            "2024",
            "2023",
            "2022",
            "2021",
            "2020",
            "2019",
            "2018",
            "2017",
            "2016",
            "2015",
            "2014",
            "2013",
            "2012",
            "2011",
            "2010",
            "2009",
            "2008",
            "2007",
            "2006",
            "2005",
            "2004",
            "2003",
            "2002",
            "2001",
            "2000",
            "90年代",
            "80年代",
            "70年代",
            "更早"
        ]
        self.movieClasses = [
            "",
            "Netflix",
            "动作",
            "喜剧",
            "爱情",
            "科幻",
            "剧情",
            "悬疑",
            "恐怖",
            "惊悚",
            "犯罪",
            "冒险",
            "战争",
            "奇幻",
            "动画",
            "古装",
            "武侠",
            "家庭",
            "纪录",
            "传记",
            "历史"
        ]
        self.tvClasses = [
            "",
            "Netflix",
            "短剧",
            "都市",
            "言情",
            "古装",
            "武侠",
            "悬疑",
            "罪案",
            "科幻",
            "仙侠",
            "穿越",
            "动作",
            "喜剧",
            "家庭",
            "战争",
            "谍战",
            "历史"
        ]
        self.classes = [
            {"type_id": "today", "type_name": "今日更新"},
            {"type_id": "netflix", "type_name": "Netflix"},
            {"type_id": "20", "type_name": "电影"},
            {"type_id": "21", "type_name": "电视剧"},
            {"type_id": "22", "type_name": "动漫"},
            {"type_id": "23", "type_name": "综艺"},
            {"type_id": "36", "type_name": "短剧"},
            {"type_id": "35", "type_name": "福利"}
        ]
        self.cardRe = re.compile(
            r'<a[^>]+href=["\'][^"\']*voddetail/(\d+)\.html["\'][^>]*>([\s\S]*?<img[\s\S]*?)</a>',
            re.I
        )
        self.epRe = re.compile(
            r'<a[^>]+href=["\'][^"\']*vodplay/(\d+-\d+-\d+)\.html["\'][^>]*>([\s\S]*?)</a>',
            re.I
        )
        self.countRe = re.compile(r"共\s*\d+\s*(集|首|部|个|条|话|片段)")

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

    def _sleep_ms(self, ms):
        if hasattr(self, "net") and hasattr(self.net, "sleep"):
            try:
                self.net.sleep(ms)
                return
            except Exception:
                pass
        time.sleep(max(0.05, ms / 1000.0))

    def _headers(self):
        return {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate"
        }

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                return None
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    return None
        try:
            return raw.decode("utf-8")
        except Exception:
            return raw.decode("utf-8", errors="ignore")

    def _req_raw(self, url, headers, timeout_ms=TIMEOUT_MS):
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

    def _req_once(self, url):
        try:
            resp = self._req_raw(url, self._headers(), TIMEOUT_MS)
        except Exception:
            return None
        if not isinstance(resp, dict) or resp.get("error"):
            return None
        if not 200 <= resp.get("code", 0) < 300:
            return None
        return self._decode_body(resp)

    def _fetch(self, url):
        if not url:
            return ""
        for attempt in range(2):
            text = self._req_once(url)
            if text:
                return text
            if attempt == 0:
                self._sleep_ms(500)
        if url.startswith("https://"):
            text = self._req_once("http://" + url[8:])
            if text:
                return text
        return ""

    def _decode_entities(self, value):
        text = str(value or "")
        text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
        text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
        return text

    def _strip(self, s):
        if not s:
            return ""
        return self._decode_entities(re.sub(r"<[^>]+>", "", str(s))).strip()

    def _fold(self, s):
        return re.sub(r"\s+", " ", str(s or "")).strip()

    def _decode_unicode_url(self, s):
        if not s:
            return ""
        clean = str(s).replace("\\/", "/").strip()
        decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), clean)
        try:
            return urllib.parse.quote(urllib.parse.unquote(decoded), safe=";/?:@&=+$,-_.!~*'()#")
        except Exception:
            return decoded

    def _clean_img(self, raw_url):
        if not raw_url:
            return ""
        raw = str(raw_url).strip().replace("&amp;", "&")
        if "baidu.com" in raw:
            sm = re.search(r"src=([^&]+)", raw)
            if sm:
                try:
                    real = urllib.parse.unquote(sm.group(1))
                except Exception:
                    real = sm.group(1)
                if not real.startswith("http"):
                    real = "https://" + real.lstrip("/")
                return "https://gimg0.baidu.com/gimg/app=2001&n=0&g=0n&fmt=jpeg&src=" + urllib.parse.quote(real, safe="")
            return raw
        if raw.startswith("//"):
            full = "https:" + raw
        elif raw.startswith("/"):
            full = self.siteUrl + raw
        else:
            full = raw
        if not full.startswith("http"):
            full = "https://" + full
        return "https://gimg0.baidu.com/gimg/app=2001&n=0&g=0n&fmt=jpeg&src=" + urllib.parse.quote(full, safe="")

    def _parse_cards(self, html_text):
        items = []
        seen = set()
        for m in self.cardRe.finditer(str(html_text or "")):
            vid, chunk = m.group(1).strip(), m.group(0)
            if not vid or vid in seen:
                continue
            title = ""
            tm = re.search(r'title=["\']([^"\']+)["\']', chunk, re.I)
            if tm and tm.group(1).strip() != "大米星球":
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'<img[^>]+alt=["\']([^"\']+)["\']', chunk, re.I)
                if am and am.group(1).strip() != "大米星球":
                    title = am.group(1).strip()
            title = self._decode_entities(title).strip()
            if not title or title == "大米星球":
                continue
            pic = ""
            pm = re.search(r'data-original=["\']([^"\']+)["\']', chunk, re.I)
            if not pm:
                pm = re.search(r'data-src=["\']([^"\']+)["\']', chunk, re.I)
            if not pm:
                pm = re.search(r'src=["\']([^"\']+)["\']', chunk, re.I)
            if pm:
                p = pm.group(1).strip()
                if not any(k in p.lower() for k in self.badPicKeywords):
                    pic = self._clean_img(p)
            meta = ""
            sm = re.search(r"<span[^>]*>([\s\S]*?)</span>", chunk, re.I)
            if sm:
                meta = self._strip(sm.group(1))
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": format_remarks(self.brandName, meta),
                "style": {"type": "rect", "ratio": self.posterRatio}
            })
        return items

    def _filter_rows(self, class_opts):
        def opts(values):
            return [{"n": (v if v else "全部"), "v": v} for v in values]
        return [
            {"key": "class", "name": "类型", "init": "", "value": opts(class_opts)},
            {"key": "area", "name": "地区", "init": "", "value": opts(self.areaValues)},
            {"key": "lang", "name": "语言", "init": "", "value": opts(self.langValues)},
            {"key": "year", "name": "年份", "init": "", "value": opts(self.yearValues)},
            {"key": "by", "name": "排序", "init": "", "value": [{"n": n, "v": v} for v, n in self.commonBy]}
        ]

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page, page_size=PAGE_SIZE):
        return {"list": [], "page": page, "pagecount": 1, "limit": page_size, "total": 0}

    def _max_page(self, html_text):
        nums = [int(x) for x in re.findall(r'href="[^"]*?---(\d+)---[^"]*"[^>]*class="page-link', html_text or "")]
        if not nums:
            nums = [int(x) for x in re.findall(r"---(\d+)---", html_text or "")]
        return max(nums) if nums else 0

    def _list_result(self, html_text, page, page_size=PAGE_SIZE):
        cards = self._parse_cards(html_text)
        if not cards:
            return self._empty(page, page_size)
        max_page = self._max_page(html_text)
        pagecount = max_page if max_page >= page else page
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": page_size, "total": 0}

    def _valid(self, value, allowed):
        text = str(value or "")
        if text and text in allowed:
            return text
        return ""

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            result["filters"] = {
                "20": self._filter_rows(self.movieClasses),
                "21": self._filter_rows(self.tvClasses)
            }
        return result

    def homeVideoContent(self):
        html_text = self._fetch(self.siteUrl + "/vodshow/20--------1---.html")
        return {"list": self._parse_cards(html_text)}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "20")
        known = False
        for item in self.classes:
            if item["type_id"] == cid:
                known = True
                break
        if not known:
            return self._empty(page)
        if cid == "today":
            if page > 1:
                return self._empty(page)
            html_text = self._fetch(self.siteUrl + "/label/week.html")
            return self._list_result(html_text, page)
        if cid == "netflix":
            url = self.siteUrl + "/vodshow/20---Netflix-----" + str(page) + "---.html"
            html_text = self._fetch(url)
            return self._list_result(html_text, page)
        ext = extend if isinstance(extend, dict) else {}
        class_opts = self.movieClasses if cid == "20" else self.tvClasses
        c_by = self._valid(ext.get("by"), [v for v, n in self.commonBy])
        c_class = self._valid(ext.get("class"), class_opts)
        c_area = self._valid(ext.get("area"), self.areaValues)
        c_lang = self._valid(ext.get("lang"), self.langValues)
        c_year = self._valid(ext.get("year"), self.yearValues)
        url = "%s/vodshow/%s-%s-%s-%s-%s----%s---%s.html" % (
            self.siteUrl,
            cid,
            quote(c_area, safe=""),
            c_by,
            quote(c_class, safe=""),
            quote(c_lang, safe=""),
            page,
            quote(c_year, safe="")
        )
        html_text = self._fetch(url)
        return self._list_result(html_text, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page, SEARCH_PAGE_SIZE)
        url = self.siteUrl + "/vodsearch/" + quote(keyword, safe="") + "----------" + str(page) + "---.html"
        html_text = self._fetch(url)
        return self._list_result(html_text, page, SEARCH_PAGE_SIZE)

    def _banned(self, text):
        if not text:
            return False
        if "解析汇聚" in text:
            return True
        return bool(self.countRe.search(text))

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_body(self, desc_lines, title, cat_name, vid, related_names):
        kept = []
        for line in desc_lines:
            text = str(line or "").strip()
            if not text:
                continue
            if "导演" in text:
                continue
            if self._banned(text):
                continue
            kept.append(text)
        folded = self._fold(" ".join(kept))
        if folded and "导演" not in folded and not self._banned(folded):
            return folded
        parts = []
        clean_title = self._fold(title).replace("导演", "导·演")
        if clean_title:
            parts.append("标题：%s" % clean_title)
        clean_cat = self._fold(cat_name).replace("导演", "导·演")
        if clean_cat:
            parts.append("分类：%s" % clean_cat)
        parts.append("片源：%s" % self.lineName)
        parts.append("编号：%s" % vid)
        if related_names:
            names = []
            for name in related_names[:6]:
                clean_name = self._fold(name).replace("导演", "导·演")
                if clean_name:
                    names.append(clean_name)
            if names:
                parts.append("相关推荐：%s" % "、".join(names))
        joined = " · ".join(parts)
        if "导演" in joined or self._banned(joined):
            kept_parts = []
            for part in parts:
                if "导演" in part:
                    continue
                if self._banned(part):
                    continue
                kept_parts.append(part)
            joined = " · ".join(kept_parts)
        return joined

    def _detail(self, video_id):
        vid = re.sub(r"\D", "", str(video_id or ""))
        if not vid:
            raise ValueError("empty video id")
        detail_url = self.siteUrl + "/voddetail/" + vid + ".html"
        html_text = self._fetch(detail_url)
        if not html_text:
            raise RuntimeError("详情请求失败")
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text, re.I)
        vod_name = self._strip(h1.group(1)) if h1 else ""
        if not vod_name:
            raise ValueError("未找到该视频")
        vod_pic = ""
        pic_block = re.search(r'module-info-poster[\s\S]*?<img([^>]+)>', html_text, re.I)
        if pic_block:
            attrs = pic_block.group(1)
            pm = re.search(r'src=["\']([^"\']+)["\']', attrs, re.I)
            if pm:
                vod_pic = self._clean_img(pm.group(1).strip())
            if not vod_pic:
                pm = re.search(r'data-original=["\']([^"\']+)["\']', attrs, re.I)
                if pm:
                    vod_pic = self._clean_img(pm.group(1).strip())
        if not vod_pic:
            hm = re.search(r'mac_history_set[^>]*data-pic=["\']([^"\']+)["\']', html_text, re.I)
            if hm:
                vod_pic = self._clean_img(hm.group(1).strip())
        if not vod_pic:
            pm = re.search(r'class=["\'][^"\']*detail-pic["\'][\s\S]*?<img[^>]+src=["\']([^"\']+)["\']', html_text, re.I)
            if not pm:
                pm = re.search(r'<img[^>]+class=["\'][^"\']*lazy[^"\']*["\'][^>]+data-original=["\']([^"\']+)["\']', html_text, re.I)
            if pm:
                vod_pic = self._clean_img(pm.group(1).strip())
        desc_lines = []
        dm = re.search(r'module-info-introduction-content[^>]*>([\s\S]*?)</div>', html_text, re.I)
        if dm:
            block = re.sub(r"</p\s*>", "\n", dm.group(1), flags=re.I)
            block = re.sub(r"<br[^>]*>", "\n", block, flags=re.I)
            block = re.sub(r"<[^>]+>", "", block)
            block = self._decode_entities(block)
            desc_lines = [x.strip() for x in block.split("\n") if x.strip()]
        if not desc_lines:
            mm = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', html_text, re.I)
            if not mm:
                mm = re.search(r'<meta[^>]+content="([^"]*)"[^>]+name="description"', html_text, re.I)
            if mm and mm.group(1):
                meta_desc = self._decode_entities(mm.group(1))
                meta_desc = re.sub(r"^[^：:]*剧情\s*[:：]", "", meta_desc).strip()
                if meta_desc:
                    desc_lines = [meta_desc]
        cat_name = ""
        year = ""
        area = ""
        class_names = []
        tag_block = re.search(r'module-info-tag">([\s\S]*?)</div>\s*<div class="module-mobile-play">', html_text, re.I)
        tag_html = tag_block.group(1) if tag_block else ""
        if tag_html:
            ym = re.search(r'title="(\d{4})"', tag_html)
            if ym:
                year = ym.group(1)
            for lm in re.finditer(r'href="/vodshow/(\d+)-([^"]*)"', tag_html):
                seg = lm.group(2)
                first = seg.split("-")[0] if seg else ""
                if first and not area:
                    area = urllib.parse.unquote(first)
            for lm in re.finditer(r'href="/vodshow/(\d+)---([^"-]+)-', tag_html):
                cname = urllib.parse.unquote(lm.group(2)).strip()
                if cname and cname not in class_names:
                    class_names.append(cname)
            for lm in re.finditer(r'href="/vodshow/(\d+)-', tag_html):
                for item in self.classes:
                    if item["type_id"] == lm.group(1):
                        cat_name = item["type_name"]
                        break
                if cat_name:
                    break
        actors = []
        a_start = html_text.find("主演：")
        if a_start != -1:
            a_end = html_text.find("更新：", a_start)
            if a_end == -1:
                a_end = html_text.find("备注：", a_start)
            a_seg = html_text[a_start:a_end] if a_end != -1 else html_text[a_start:a_start + 2000]
            a_text = self._strip(a_seg.replace("主演：", ""))
            for name in a_text.split("/"):
                clean_name = name.strip()
                if clean_name and clean_name != "内详":
                    actors.append(clean_name)
        actors.append(self.brandActor)
        remark = ""
        rk = html_text.find("备注：")
        if rk != -1:
            r_seg = html_text[rk:rk + 600]
            r_text = self._strip(r_seg.replace("备注：", ""))
            r_text = re.split(r"豆瓣|更新", r_text)[0].strip()
            remark = r_text[:40]
        tab_names = []
        for x in re.findall(r'<div[^>]+class=["\'][^"\']*module-tab-item[^"\']*["\'][^>]*>[\s\S]*?<span>([\s\S]*?)</span>', html_text, re.I):
            tab_names.append(self._strip(x))
        if not tab_names:
            for x in re.findall(r'<a[^>]+data-toggle=["\']tab["\'][^>]*>([\s\S]*?)</a>', html_text, re.I):
                tab_names.append(self._strip(x))
        play_lists = re.findall(r'<div[^>]+class=["\'][^"\']*module-play-list[^"\']*["\']>([\s\S]*?)</div>', html_text, re.I)
        if not play_lists:
            play_lists = re.findall(r'<ul[^>]+class=["\'][^"\']*playlist[^"\']*["\']>([\s\S]*?)</ul>', html_text, re.I)
        collected = []
        for i, plist in enumerate(play_lists):
            tab = tab_names[i] if i < len(tab_names) else ""
            eps = []
            for em in self.epRe.finditer(plist):
                play_id = em.group(1).strip()
                ep_name = self._strip(em.group(2)) or ("第 " + str(len(eps) + 1) + " 集")
                ep_name = ep_name.replace("$", "").replace("#", "").strip()
                if not ep_name:
                    ep_name = "第 " + str(len(eps) + 1) + " 集"
                val = json.dumps({"playId": play_id}, ensure_ascii=False)
                eps.append(ep_name + "$" + val)
            if eps:
                collected.append((tab, eps))
        froms = []
        play_urls = []
        if not collected:
            froms = [self.lineName]
            play_urls = ["正片$" + json.dumps({"playId": vid + "-1-1"}, ensure_ascii=False)]
        else:
            for i, pair in enumerate(collected):
                tab, eps = pair
                if len(collected) == 1:
                    line_name = self.lineName
                elif tab:
                    line_name = "%s·%s" % (self.lineName, tab)
                else:
                    line_name = "%s·%s" % (self.lineName, i + 1)
                froms.append(line_name)
                play_urls.append("#".join(eps))
        related = []
        seen_rel = set()
        r_start = html_text.find("相关推荐")
        if r_start != -1:
            r_seg = html_text[r_start:r_start + 20000]
            for rm in self.cardRe.finditer(r_seg):
                rvid = rm.group(1).strip()
                if not rvid or rvid == vid or rvid in seen_rel:
                    continue
                chunk = rm.group(0)
                rtitle = ""
                tm = re.search(r'title=["\']([^"\']+)["\']', chunk, re.I)
                if tm:
                    rtitle = tm.group(1).strip()
                if not rtitle:
                    am = re.search(r'<img[^>]+alt=["\']([^"\']+)["\']', chunk, re.I)
                    if am:
                        rtitle = am.group(1).strip()
                rtitle = self._decode_entities(rtitle).strip()
                if not rtitle or rtitle == "大米星球":
                    continue
                seen_rel.add(rvid)
                related.append((rvid, rtitle))
        if related:
            rel_eps = []
            for rvid, rtitle in related:
                clean_title = rtitle.replace("$", "").replace("#", "").strip()
                rel_eps.append("%s$%s" % (clean_title, json.dumps({"playId": rvid + "-1-1"}, ensure_ascii=False)))
            froms.append("相关推荐")
            play_urls.append("#".join(rel_eps))
        related_names = [rtitle for rvid, rtitle in related]
        content_lines = self._brand_block()
        body = self._summary_body(desc_lines, vod_name, cat_name, vid, related_names)
        if body:
            content_lines.append(body)
        vod = {
            "vod_id": vid,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_actor": "、".join(actors),
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, remark),
            "vod_content": "\n".join(content_lines),
            "vod_class": cat_name if cat_name else "影视专区",
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(play_urls),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }
        if cat_name:
            vod["type_name"] = cat_name
        if year:
            vod["vod_year"] = year
        if area:
            vod["vod_area"] = area
        if class_names:
            vod["vod_tag"] = "/".join(class_names)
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
        play_id = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_id = str(data.get("playId") or "").strip()
        except Exception:
            pass
        if not play_id:
            play_id = str(id or "").strip()
        if not re.match(r"^\d+-\d+-\d+$", play_id):
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        play_page = self.siteUrl + "/vodplay/" + play_id + ".html"
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/"
        }
        html_text = self._fetch(play_page)
        real_url = ""
        um = re.search(r'var\s+player_aaaa\s*=\s*\{[\s\S]*?["\']url["\']\s*:\s*["\']([^"\']*)["\']', html_text, re.I)
        if um and um.group(1):
            real_url = self._decode_unicode_url(um.group(1))
            em = re.search(r'["\']encrypt["\']\s*:\s*(\d+)', html_text, re.I)
            if em:
                enc = em.group(1)
                if enc == "1":
                    try:
                        real_url = urllib.parse.unquote(real_url)
                    except Exception:
                        pass
                elif enc == "2":
                    try:
                        real_url = self._decode_unicode_url(base64.b64decode(real_url).decode("utf-8", "replace"))
                    except Exception:
                        pass
        else:
            jm = re.search(r"var\s+player_aaaa\s*=\s*(\{[\s\S]*?\});", html_text, re.I)
            if jm:
                try:
                    pdata = json.loads(jm.group(1))
                    if isinstance(pdata, dict) and pdata.get("url"):
                        real_url = self._decode_unicode_url(str(pdata["url"]))
                except Exception:
                    pass
        if real_url:
            path = urlsplit(real_url).path.lower()
            if path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
                lower = real_url.lower()
                if any(d in lower for d in self.badSslDomains) and real_url.startswith("https://"):
                    real_url = "http://" + real_url[8:]
                return {"parse": 0, "url": real_url, "header": headers}
            if real_url.startswith("http") and not path.endswith((".html", ".htm")):
                lower = real_url.lower()
                if any(d in lower for d in self.badSslDomains) and real_url.startswith("https://"):
                    real_url = "http://" + real_url[8:]
                return {"parse": 0, "url": real_url, "header": headers, "format": "hls"}
            return {"parse": 1, "playUrl": "", "url": real_url, "header": headers}
        return {"parse": 1, "playUrl": "", "url": play_page, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
