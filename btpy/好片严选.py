# 好片严选 標準版爬虫（requests.Session()）
import re
import json
import urllib.parse
import requests
from lxml import etree

from base.spider import Spider

TIMEOUT_S = 8.0
PAGE_SIZE = 36
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CATS = [
    ("rank", "热榜"), ("1", "电影"), ("2", "剧集"), ("3", "综艺"),
    ("4", "动漫"), ("5", "短剧"), ("6", "纪录片"),
]

SUBS = {
    "1": [("7", "动作片"), ("8", "喜剧片"), ("9", "爱情片"), ("10", "科幻片"), ("11", "恐怖惊悚"), ("12", "剧情片"), ("13", "战争犯罪"), ("14", "奇幻冒险")],
    "2": [("15", "大陆剧"), ("16", "港台剧"), ("17", "日韩剧"), ("18", "欧美剧"), ("19", "海外剧")],
    "3": [("20", "大陆综艺"), ("21", "港台综艺"), ("22", "日韩综艺"), ("23", "欧美综艺")],
    "4": [("24", "国产动漫"), ("25", "日本动漫"), ("26", "欧美动漫")],
}

AREAS = {
    "1": ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国", "泰国"],
    "2": ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国", "泰国"],
    "3": ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国", "泰国"],
    "4": ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国"],
    "5": ["大陆", "美国", "韩国", "日本", "英国", "泰国"],
    "6": ["大陆", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国", "泰国"],
}

YEARS = {
    "1": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    "2": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    "3": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    "4": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    "5": ["2026", "2025", "2024", "2023", "2022", "2021"],
    "6": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
}

BY_OPTS = [("", "最新上线"), ("hits", "人气热度"), ("score", "口碑评分")]
RANK_OPTS = [("", "全部"), ("douban", "豆瓣口碑 TOP 36"), ("imdb", "IMDb 全球 TOP 36"), ("top250", "IMDb TOP 250"), ("live", "全站实时 TOP 20")]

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
        self.siteUrl = "https://haopianwang.com"
        self.siteName = "好片严选"
        self._ua = DESKTOP_UA
        self.token = ""
        self.brandRemarks = BRAND_REMARKS
        self.brandDirector = BRAND_DIRECTOR
        self.brandActor = BRAND_ACTOR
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

    def _full_url(self, url):
        if not url:
            return ""
        return urllib.parse.urljoin(self.siteUrl + "/", str(url).strip())

    def _pic_url(self, url):
        u = self._full_url(url)
        if not u:
            return ""
        return "%s@Referer=%s&User-Agent=%s" % (
            u,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self._ua, safe=""),
        )

    def _headers(self, referer=""):
        h = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        if referer:
            h["Referer"] = referer
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch(self, url, referer=""):
        target_url = str(url or "")
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.get(target_url, headers=self._headers(referer), timeout=TIMEOUT_S)
                code = int(resp.status_code)
                if code in (451, 403, 429) and attempt == 0:
                    continue
                err = "" if 200 <= code < 300 else "HTTP %s" % code
                return {"code": code, "text": resp.text or "", "err": err}
            except Exception as e:
                last_err = str(e)
        return {"code": -1, "text": "", "err": last_err}

    def _page_result(self, items, page, pagecount=None, total=None):
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if not pagecount:
            pagecount = page + 1 if len(items) >= PAGE_SIZE else page
        if not total:
            total = (page - 1) * PAGE_SIZE + len(items)
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _pagination(self, html_text):
        total = pagecount = 0
        text = html_text or ""
        m = re.search(r"共\s*(\d+)", text)
        if m:
            total = int(m.group(1))
        m = re.search(r"第\s*\d+\s*/\s*(\d+)\s*页", text)
        if m:
            pagecount = int(m.group(1))
        return total, pagecount

    def _card_from_node(self, node):
        anchors = node.xpath("./a[contains(@class, 'hp-card-poster')]")
        if not anchors:
            return None
        anchor = anchors[0]
        m = re.search(r"/voddetail/(\d+)\.html", anchor.get("href") or "")
        if not m:
            return None
        titles = node.xpath(".//*[contains(@class, 'hp-card-title')]/text()")
        title = (titles[0].strip() if titles else "") or (anchor.get("title") or "").strip()
        if not title or "[广告" in title or "[廣告" in title:
            return None
        img_src = fall = ""
        imgs = node.xpath(".//img[contains(@class, 'hp-card-img')]")
        if imgs:
            img_src = imgs[0].get("src") or ""
            fall = imgs[0].get("data-fallback") or ""
        pic_raw = fall or img_src
        lefts = node.xpath(".//*[contains(@class, 'hp-card-badge-left')]/text()")
        rights = node.xpath(".//*[contains(@class, 'hp-card-badge-right')]/text()")
        left = lefts[0].strip() if lefts else ""
        right = rights[0].strip() if rights else ""
        meta = f"{left} · {right}" if (left and right) else (left or right)
        return {
            "vod_id": m.group(1),
            "vod_name": title,
            "vod_pic": self._pic_url(pic_raw),
            "vod_remarks": format_remarks(BRAND_REMARKS, meta),
            "style": {"type": "rect", "ratio": 0.67},
        }

    def _parse_cards(self, root):
        if root is None:
            return []
        xpath_expr = ".//div[contains(concat(' ', normalize-space(@class), ' '), ' hp-card ')]"
        return [c for node in root.xpath(xpath_expr) if (c := self._card_from_node(node))]

    def _parse_live(self, root):
        if root is None:
            return []
        ols = root.xpath("//ol")
        if not ols:
            return []
        items = []
        for li in ols[0].xpath("./li"):
            text = "".join(li.itertext()).strip()
            links = li.xpath(".//a/@href")
            if not links:
                continue
            m = re.search(r"/voddetail/(\d+)\.html", links[0])
            if not m:
                continue
            tm = re.search(r"《([^》]+)》", text)
            title = tm.group(1).strip() if tm else ""
            if not title:
                continue
            rm = re.search(r"TOP\s*(\d+)", text)
            sm = re.search(r"豆瓣\s*([\d.]+)\s*分", text)
            bm = re.search(r"\[(.*?)\]", text)
            status = ""
            if bm:
                for p in (x.strip() for x in bm.group(1).split("·")):
                    if p in ("正片", "已完结", "抢先版") or re.match(r"第\d+集$", p) or p.startswith("更新至"):
                        status = p
                        break
            meta = " · ".join(x for x in [status, f"TOP {rm.group(1)}" if rm else "", f"豆瓣 {sm.group(1)}" if sm else ""] if x)
            items.append({
                "vod_id": m.group(1),
                "vod_name": title,
                "vod_pic": "",
                "vod_remarks": format_remarks(BRAND_REMARKS, meta),
                "style": {"type": "rect", "ratio": 0.67},
            })
        return items

    def _filter_rows(self, tid):
        if tid == "rank":
            return [{"key": "list", "name": "榜单", "init": "", "value": [{"n": n, "v": v} for v, n in RANK_OPTS]}]
        rows = []
        if SUBS.get(tid):
            rows.append({"key": "sub", "name": "子类", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in SUBS[tid]]})
        rows.append({"key": "area", "name": "地区", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": a, "v": a} for a in AREAS.get(tid, [])]})
        rows.append({"key": "year", "name": "年份", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": y, "v": y} for y in YEARS.get(tid, [])]})
        rows.append({"key": "by", "name": "排序", "init": "", "value": [{"n": n, "v": v} for v, n in BY_OPTS]})
        return rows

    def homeContent(self, filter):
        result = {"class": [{"type_id": cid, "type_name": name} for cid, name in CATS]}
        if filter:
            result["filters"] = {cid: self._filter_rows(cid) for cid, _name in CATS}
        return result

    def homeVideoContent(self):
        return {"list": self._list_vodshow("1", 1, {})["list"]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        ext = extend if isinstance(extend, dict) else {}
        tid = str(tid or "1")
        if tid == "rank":
            return self._rank_items(str(ext.get("list") or ""), page)
        return self._list_vodshow(tid, page, ext)

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page)
        url = self.siteUrl + "/vodsearch.html?wd=" + urllib.parse.quote(keyword, safe="")
        if page > 1:
            url += "&page=" + str(page)
        res = self._fetch(url)
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("搜索请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("搜索暂时不可用（HTTP %s）" % code)
        text = res.get("text", "")
        total, pagecount = self._pagination(text)
        return self._page_result(self._parse_cards(etree.HTML(text)), page, pagecount=pagecount, total=total)

    def _list_vodshow(self, tid, page, ext):
        base = str(ext.get("sub") or tid)
        url = self.siteUrl + "/vodshow/" + base
        if ext.get("area"):
            url += "/area/" + urllib.parse.quote(str(ext["area"]), safe="")
        if ext.get("year"):
            url += "/year/" + str(ext["year"])
        if ext.get("by"):
            url += "/by/" + str(ext["by"])
        if page > 1:
            url += "/page/" + str(page)
        url += ".html"
        res = self._fetch(url)
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("列表请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("列表暂时不可用（HTTP %s）" % code)
        text = res.get("text", "")
        total, pagecount = self._pagination(text)
        return self._page_result(self._parse_cards(etree.HTML(text)), page, pagecount=pagecount, total=total)

    def _rank_items(self, mode, page):
        res = self._fetch(self.siteUrl + "/label/rank.html", referer=self.siteUrl + "/")
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("榜单请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("榜单暂时不可用（HTTP %s）" % code)
        root = etree.HTML(res.get("text", ""))
        if root is None:
            return self._page_result([], page)
        if mode == "top250":
            grids = root.xpath("//*[@id='hp-top250-grid']")
            cards = self._parse_cards(grids[0]) if grids else []
            start = (page - 1) * PAGE_SIZE
            return self._page_result(cards[start:start + PAGE_SIZE], page, pagecount=7, total=len(cards))
        if mode == "live":
            items = self._parse_live(root) if page == 1 else []
            return self._page_result(items, page, pagecount=1, total=len(items))
        panel_id = "douban" if mode in ("", "douban") else "imdb"
        panels = root.xpath("//*[@data-rating-panel='%s']" % panel_id)
        cards = (self._parse_cards(panels[0]) if panels else []) if page == 1 else []
        return self._page_result(cards, page, pagecount=1, total=len(cards))

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        return {"list": [item for r in responses for item in r["list"]]}

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise ValueError("未找到该影片")
        res = self._fetch(self.siteUrl + "/voddetail/" + vid + ".html")
        code = res.get("code", 0)
        if code == 404:
            raise ValueError("未找到该影片")
        if code == -1:
            raise RuntimeError("详情请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("详情暂时不可用（HTTP %s）" % code)
        root = etree.HTML(res.get("text", ""))
        if root is None:
            raise ValueError("未找到该影片")
        titles = root.xpath("//h1[contains(@class, 'hp-detail-title')]/text()")
        title = titles[0].strip() if titles else ""
        if not title:
            raise ValueError("未找到该影片")
        pimgs = root.xpath("//*[contains(@class, 'hp-detail-poster')]//img")
        poster = (pimgs[0].get("data-fallback") or pimgs[0].get("src") or "") if pimgs else ""
        pic = self._pic_url(poster)
        year = area = sub_name = ""
        for a in root.xpath("//a[contains(@class, 'hp-detail-tag')]"):
            href = a.get("href") or ""
            text = "".join(a.itertext()).strip()
            if (ym := re.search(r"/year/(\d+)\.html", href)):
                year = ym.group(1)
            elif (am := re.search(r"/area/([^/]+)\.html", href)):
                area = urllib.parse.unquote(am.group(1))
            elif re.search(r"/vodshow/\d+\.html$", href):
                sub_name = text
        spans = root.xpath("//span[contains(@class, 'hp-detail-tag')]/text()")
        status = spans[0].strip() if spans else ""
        lines_text = re.sub(r"\s+", " ", "".join(root.xpath("//*[contains(@class, 'hp-detail-lines')]//text()"))).strip()
        am = re.search(r"主演：\s*(.*?)\s*(?:类型：|更新：|$)", lines_text)
        actors = am.group(1).strip() if am else ""
        actor = f"{actors} {self.brandActor}" if actors else self.brandActor
        raw_scores = root.xpath("//*[@data-raw-score]/@data-raw-score")
        nums = root.xpath("//*[contains(@class, 'hp-score-num')]/text()")
        score = (raw_scores[0].strip() if raw_scores and raw_scores[0].strip() else "") or (nums[0].strip() if nums else "")
        sums = root.xpath("//p[contains(@class, 'hp-summary-text')]//text()")
        summary = re.sub(r"\s+", " ", "".join(sums)).strip()[:600]
        if "导演" in summary:
            summary = ""
        raw_names = root.xpath("//button[contains(@class, 'hp-source-tab')]/@data-line-raw-name")
        groups = root.xpath("//*[contains(@class, 'hp-ep-group')]")
        play_from_parts, play_url_parts = ["蝴蝶专线"], []
        for idx, group in enumerate(groups):
            eps = []
            for btn in group.xpath(".//a[contains(@class, 'hp-ep-btn')]"):
                href = btn.get("href") or ""
                name = "".join(btn.itertext()).strip().replace("$", "").replace("#", "")
                m = re.search(r"/vodplay/([\d-]+)\.html", href)
                if m and name:
                    eps.append("%s$%s" % (name, m.group(1)))
            if not eps:
                continue
            if idx == 0:
                play_url_parts.append("#".join(eps))
            else:
                raw = (raw_names[idx] or "").strip() if idx < len(raw_names) else ""
                play_from_parts.append(raw or f"线路{idx + 1}")
                play_url_parts.append("#".join(eps))
        related = []
        for section in root.xpath("//section[contains(@class, 'hp-section')]"):
            head = "".join(section.xpath(".//*[contains(@class, 'hp-section-title')]//text()")).strip()
            if head in ("同系列与主创高分代表作", "同分类最新上线佳作"):
                for node in section.xpath(".//div[contains(concat(' ', normalize-space(@class), ' '), ' hp-card ')]"):
                    if (card := self._card_from_node(node)):
                        related.append(card)
        if related:
            play_from_parts.append("相关推荐")
            play_url_parts.append("#".join(f"/vodplay/{c['vod_id']}-1-1.html@@@{c['vod_name']}" for c in related))
        if not play_url_parts:
            raise RuntimeError("该影片暂无播放线路")
        body = summary or "\n".join([title] + ([f"分类：{sub_name}"] if sub_name else []) + [f"片源：{self.siteUrl}", f"编号：{vid}"] + [c["vod_name"] for c in related[:6]])
        vod_content = "\n".join(["🦋 蝴蝶影视官方交流群：@tvshare23", "当前主站：" + self.siteUrl, "━" * 28, "━" * 7, body])
        meta = f"{status} · 豆瓣 {score}" if (status and score) else (status or (f"豆瓣 {score}" if score else ""))
        vod = {
            "vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "vod_year": year, "vod_area": area, "vod_actor": actor, "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(BRAND_REMARKS, meta), "vod_content": vod_content,
            "vod_play_from": "$$$".join(play_from_parts), "vod_play_url": "$$$".join(play_url_parts),
        }
        if sub_name:
            vod["vod_class"] = sub_name
        return {"list": [vod]}

    def _extract_json_object(self, text, marker):
        start = text.find(marker)
        if start < 0:
            return None
        brace = text.find("{", start)
        if brace < 0:
            return None
        depth = 0
        in_string = escaped = False
        for i in range(brace, len(text)):
            ch = text[i]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[brace:i + 1]
        return None

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "url": "", "msg": "选集编号无效"}
        if "@@@" in raw:
            play_path = raw.split("@@@", 1)[0].strip()
        elif raw.startswith(("/", "http")):
            play_path = raw
        else:
            play_path = "/vodplay/" + raw + ".html"
        play_url = self._full_url(play_path)
        m = re.search(r"/vodplay/(\d+)-", play_path)
        referer = (self.siteUrl + "/voddetail/" + m.group(1) + ".html") if m else (self.siteUrl + "/")
        res = self._fetch(play_url, referer=referer)
        code = res.get("code", 0)
        if code == -1:
            return {"parse": 0, "url": "", "msg": "播放页请求失败"}
        if not 200 <= code < 300:
            return {"parse": 0, "url": "", "msg": "播放页暂时不可用（HTTP %s）" % code}
        im = re.search(r'<iframe[^>]+src="([^"]+)"', res.get("text", ""))
        if not im:
            return {"parse": 0, "url": "", "msg": "未找到播放器"}
        ec_url = self._full_url(im.group(1))
        res2 = self._fetch(ec_url, referer=play_url)
        code2 = res2.get("code", 0)
        if code2 == -1:
            return {"parse": 0, "url": "", "msg": "播放配置请求失败"}
        if not 200 <= code2 < 300:
            return {"parse": 0, "url": "", "msg": "播放配置暂时不可用（HTTP %s）" % code2}
        cfg_text = self._extract_json_object(res2.get("text", ""), "HP_PLAYER_CONFIG")
        if not cfg_text:
            return {"parse": 0, "url": "", "msg": "未找到播放配置"}
        try:
            cfg = json.loads(cfg_text)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放配置解析失败"}
        url = self._full_url(str(cfg.get("url") or "").strip())
        if not url:
            return {"parse": 0, "url": "", "msg": "未找到播放地址"}
        result = {"parse": 0, "url": url, "header": {"User-Agent": self._ua, "Referer": play_url, "Origin": self.siteUrl}}
        if ".m3u8" not in url.lower():
            result["format"] = "hls"
        return result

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

