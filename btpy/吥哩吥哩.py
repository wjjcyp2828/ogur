# 吥哩吥哩 標準版爬虫（requests.Session() / UTF-8 修復）
import base64
import json
import re
from urllib.parse import quote, unquote
from lxml import etree
import requests

from base.spider import Spider

DEFAULT_HOST = "https://www.blbl.tv"
BRAND_NAME = "蝴蝶影视"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_S = 8.0
SEARCH_PAGE_SIZE = 16
CATEGORIES = [
    {"type_id": "23", "type_name": "日漫", "path": "/index.php/vod/type/id/23.html"},
    {"type_id": "2", "type_name": "国漫", "path": "/index.php/vod/type/id/2.html"},
    {"type_id": "22", "type_name": "欧美动漫", "path": "/index.php/vod/type/id/22.html"},
    {"type_id": "21", "type_name": "动漫剧场", "path": "/index.php/vod/type/id/21.html"},
    {"type_id": "label-new", "type_name": "今日更新", "path": "/index.php/label/new.html"},
]
CODE_PLAYER_BASE = {
    "dm295": "https://jx.cilicili.cc/player/?url=",
    "ACG": "https://jx.cilicili.cc/player/?url=",
    "ttdm": "https://jx.cilicili.cc/player/?url=",
    "cycp": "https://player.cycanime.com/?url=",
    "heimuer": "https://jx.dilidili.ink/player/?url=",
}
DIRECT_PLAYER_FROM = ("dyttm3u8", "lzm3u8", "ffm3u8", "1080zyk")


def _decode_utf8(raw: bytes) -> str:
    if not raw:
        return ""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    text = raw.decode("utf-8", errors="replace")
    # 若曾發生 mojibake（UTF-8 被當 latin1 編碼成字元），嘗試還原
    if "Ã" in text or "å" in text or "ç" in text or "è" in text:
        try:
            fixed = text.encode("latin-1").decode("utf-8")
            if fixed.count("\ufffd") <= text.count("\ufffd"):
                return fixed
        except Exception:
            pass
    return text


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "").replace("━", " ")).strip()


def _remarks(meta):
    t = _clean(meta)
    return f"{BRAND_NAME} | {t}" if t else BRAND_NAME


def _ep_name(value):
    return _clean(value).replace("$", "_").replace("#", "_")


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = DEFAULT_HOST
        self.token = ""
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            s = str(extend).strip()
            if s.startswith("http"):
                self.options = {"host": s}
            else:
                try:
                    p = json.loads(s)
                    self.options = p if isinstance(p, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith("http"):
            self.siteUrl = host
        self.token = str(self.options.get("token") or "").strip()
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return ".m3u8" in low or low.split("?")[0].endswith((".mp4", ".mkv", ".flv", ".ts", ".mpd"))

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
            "Accept-Encoding": "gzip, deflate",
            "Referer": referer or (self.siteUrl + "/"),
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _fetch_html(self, path, referer=""):
        url = path if path.startswith("http") else self.siteUrl + path
        last_error = None
        for _ in range(2):
            try:
                resp = self.session.get(url, headers=self._headers(referer), timeout=TIMEOUT_S, allow_redirects=True)
                if resp.status_code == 404:
                    err = RuntimeError("站方返回 404: " + url)
                    err.status = 404
                    raise err
                if not 200 <= resp.status_code < 400:
                    raise RuntimeError(f"站方请求失败 HTTP {resp.status_code}: {url}")
                return _decode_utf8(resp.content or b"")
            except Exception as err:
                if getattr(err, "status", 0) == 404:
                    raise
                last_error = err
        raise RuntimeError(f"站方请求失败: {url} ({last_error})")

    def _card(self, vod_id, title, poster, note):
        return {"vod_id": vod_id, "vod_name": title, "vod_pic": poster, "vod_remarks": _remarks(note), "style": {"type": "rect", "ratio": 0.75}}

    def _parse_poster_cards(self, html_text):
        items, raw_count, seen = [], 0, set()
        root = etree.HTML(html_text) if html_text else None
        if root is None:
            return items, raw_count
        for anchor in root.xpath('//a[contains(@class, "module-poster-item")]'):
            m = re.search(r"/vod/detail/id/(\d+)\.html", str(anchor.get("href") or ""))
            if not m:
                continue
            raw_count += 1
            vod_id = m.group(1)
            title = _clean(anchor.get("title") or "")
            if vod_id in seen or not title:
                continue
            seen.add(vod_id)
            note_nodes = anchor.xpath('.//div[contains(@class, "module-item-note")]')
            img_nodes = anchor.xpath(".//img[@data-original]")
            poster = _clean(img_nodes[0].get("data-original") or "").replace("&amp;", "&") if img_nodes else ""
            items.append(self._card(vod_id, title, poster if poster.startswith("http") else "", _clean("".join(note_nodes[0].itertext())) if note_nodes else ""))
        return items, raw_count

    def _parse_search_cards(self, html_text):
        items, raw_count, seen = [], 0, set()
        root = etree.HTML(html_text) if html_text else None
        if root is None:
            return items, raw_count
        for card in root.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " module-card-item ")][.//a[contains(concat(" ", normalize-space(@class), " "), " module-card-item-poster ")]]'):
            links = card.xpath('.//a[contains(concat(" ", normalize-space(@class), " "), " module-card-item-poster ")]')
            m = re.search(r"/vod/detail/id/(\d+)\.html", str(links[0].get("href") or "")) if links else None
            if not m:
                continue
            raw_count += 1
            vod_id = m.group(1)
            title_nodes = card.xpath('.//div[contains(concat(" ", normalize-space(@class), " "), " module-card-item-title ")]//strong')
            title = _clean("".join(title_nodes[0].itertext())) if title_nodes else ""
            if vod_id in seen or not title:
                continue
            seen.add(vod_id)
            note_nodes = card.xpath('.//div[contains(@class, "module-item-note")]')
            img_nodes = card.xpath(".//img[@data-original]")
            poster = _clean(img_nodes[0].get("data-original") or "").replace("&amp;", "&") if img_nodes else ""
            items.append(self._card(vod_id, title, poster if poster.startswith("http") else "", _clean("".join(note_nodes[0].itertext())) if note_nodes else ""))
        return items, raw_count

    def homeContent(self, filter):
        return {"class": [{"type_id": c["type_id"], "type_name": c["type_name"]} for c in CATEGORIES]}

    def homeVideoContent(self):
        items, _ = self._parse_poster_cards(self._fetch_html("/"))
        return {"list": items[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        found = next((c for c in CATEGORIES if c["type_id"] == str(tid or "").strip()), None)
        if not found:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        if page > 1:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        items, _ = self._parse_poster_cards(self._fetch_html(found["path"]))
        return {"list": items, "page": 1, "pagecount": 1, "limit": len(items), "total": len(items)}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        path = f"/index.php/vod/search/wd/{quote(kw, safe='')}/page/{page}.html" if page > 1 else f"/index.php/vod/search/wd/{quote(kw, safe='')}.html"
        try:
            html_text = self._fetch_html(path)
        except RuntimeError as err:
            if getattr(err, "status", 0) == 404 and page > 1:
                return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
            raise
        items, raw_count = self._parse_search_cards(html_text)
        if not raw_count:
            return {"list": [], "page": page, "pagecount": 1, "limit": SEARCH_PAGE_SIZE, "total": 0}
        return {"list": items, "page": page, "pagecount": page + 1 if raw_count >= SEARCH_PAGE_SIZE else page, "limit": SEARCH_PAGE_SIZE, "total": page * SEARCH_PAGE_SIZE if raw_count >= SEARCH_PAGE_SIZE else (page - 1) * SEARCH_PAGE_SIZE + len(items)}

    def _build_summary(self, real_intro, structured):
        cleaned = _clean(real_intro).replace("导演", "导·演")
        banned = lambda s: bool(re.search(r"已为您解析汇聚|专线直连|共\s*\d+\s*(集|部|首|期|个片段)|已解析汇聚", s) or re.match(r"^导演[:：]", s) or "━" in s)
        body = cleaned if (cleaned and not banned(cleaned)) else ""
        if not body:
            elems = [e for p in structured if (e := _clean(p).replace("导演", "导·演"))]
            while elems:
                joined = " · ".join(elems)
                if not banned(joined):
                    body = joined
                    break
                elems.pop()
        lines = ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.siteUrl, "━" * 28]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        if not re.match(r"^\d+$", vod_id):
            raise ValueError("detail 缺少有效 vod_id: " + vod_id)
        html_text = self._fetch_html(f"/index.php/vod/detail/id/{vod_id}.html")
        root = etree.HTML(html_text)
        if root is None:
            raise RuntimeError("站方详情数据异常（页面为空）: " + vod_id)
        t_nodes = root.xpath('//div[contains(@class, "module-info-heading")]//h1')
        title = _clean("".join(t_nodes[0].itertext())) if t_nodes else ""
        tab_names = [_clean(n.get("data-dropdown-value") or "") for n in root.xpath("//*[@data-dropdown-value]")]
        sources = []
        for panel in root.xpath('//div[contains(@class, "module-list")][contains(@class, "tab-list")]'):
            eps, seen, sid_val = [], set(), ""
            for link in panel.xpath('.//a[contains(@class, "module-play-list-link")]'):
                m = re.search(r"/vod/play/id/\d+/sid/(\d+)/nid/(\d+)\.html", str(link.get("href") or ""))
                if not m:
                    continue
                sid, nid = m.group(1), m.group(2)
                if f"{sid}-{nid}" in seen:
                    continue
                seen.add(f"{sid}-{nid}")
                sid_val = sid
                eps.append({"name": _ep_name("".join(link.itertext())) or f"第{nid}集", "value": f"{vod_id}_{sid}_{nid}"})
            if eps:
                lname = tab_names[len(sources)] if len(sources) < len(tab_names) else ""
                sources.append({"name": _ep_name(lname or f"线路{sid_val}"), "episodes": eps})
        if not title:
            raise RuntimeError("站方详情数据异常（标题缺失）: " + vod_id)
        p_nodes = root.xpath('//div[contains(@class, "module-info-poster")]//img[@data-original]')
        poster = _clean(p_nodes[0].get("data-original") or "").replace("&amp;", "&") if p_nodes else ""
        poster = poster if poster.startswith("http") else ""
        year, genres = "", []
        for n in root.xpath('//div[contains(@class, "module-info-tag-link")]//a'):
            tag = _clean("".join(n.itertext()))
            if tag and re.match(r"^\d{4}$", tag) and not year:
                year = tag
            elif tag and tag not in genres:
                genres.append(tag)
        i_nodes = root.xpath('//div[contains(@class, "module-info-introduction-content")]')
        intro = _clean("".join(i_nodes[0].itertext())) if i_nodes else ""
        info_of = lambda lbl: [_clean("".join(a.itertext())) for n in root.xpath('//span[contains(@class, "module-info-item-title")]') if _clean("".join(n.itertext())) == lbl and n.getparent() is not None for a in n.getparent().xpath('.//div[contains(@class, "module-info-item-content")]//a')]
        remark_nodes = [n.getparent().xpath('.//div[contains(@class, "module-info-item-content")]')[0] for n in root.xpath('//span[contains(@class, "module-info-item-title")]') if _clean("".join(n.itertext())) == "备注：" and n.getparent() is not None and n.getparent().xpath('.//div[contains(@class, "module-info-item-content")]')]
        remark = _clean("".join(remark_nodes[0].itertext())) if remark_nodes else ""
        rel_items, _ = self._parse_poster_cards(html_text[html_text.find("相关推荐"):]) if html_text.find("相关推荐") != -1 else ([], 0)
        rel_eps = [{"name": _ep_name(it["vod_name"]), "value": it["vod_id"]} for it in rel_items[:24] if it["vod_id"] != vod_id]
        if rel_eps:
            if sources and max(len(s["episodes"]) for s in sources) <= 1:
                sources[0]["episodes"][0]["name"] = _ep_name(title)
                sources[0]["episodes"].extend(rel_eps)
            else:
                sources.append({"name": "相关推荐", "episodes": rel_eps})
        if not sources:
            sources.append({"name": "正片", "episodes": [{"name": _ep_name(title), "value": "notice_" + vod_id}]})
        vod = {
            "vod_id": vod_id, "vod_name": title, "vod_pic": poster, "vod_bg": poster, "vod_background": poster, "vod_banner": poster,
            "vod_remarks": _remarks(remark), "vod_actor": " ".join(info_of("主演：")), "vod_director": " ".join(info_of("导演：")),
            "vod_content": self._build_summary(intro, [title] + genres + ([remark] if remark else [])),
            "vod_play_from": "$$$".join(s["name"] for s in sources),
            "vod_play_url": "$$$".join("#".join(f"{e['name']}${e['value']}" for e in s["episodes"]) for s in sources),
        }
        if genres: vod["type_name"] = genres[-1]
        if year: vod["vod_year"] = year
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            items = [item for vid in ids for item in self._detail(vid).get("list", [])]
            return {"list": items}
        except Exception as err:
            return {"list": [], "msg": str(err)}

    def _play_page(self, vod_id, sid, nid):
        html_text = self._fetch_html(f"/index.php/vod/play/id/{vod_id}/sid/{sid}/nid/{nid}.html")
        m = re.search(r"player_aaaa=(\{.*?\})</script>", html_text, re.S)
        player = json.loads(m.group(1)) if m else None
        if not player or not player.get("url"):
            raise RuntimeError("站方播放数据异常（播放地址缺失）: " + vod_id)
        play_url, enc = str(player.get("url") or ""), player.get("encrypt")
        if enc == 2:
            play_url = unquote(base64.b64decode(play_url).decode("utf-8"))
        elif enc == 1:
            play_url = unquote(play_url)
        headers = {"User-Agent": UA, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        from_code = str(player.get("from") or "")
        if base_jx := CODE_PLAYER_BASE.get(from_code):
            return {"parse": 1, "url": base_jx + quote(play_url, safe=""), "header": headers}
        if play_url.startswith("http"):
            if play_url.split("?")[0].lower().endswith((".m3u8", ".mp4", ".mkv", ".flv", ".ts", ".mpd")):
                return {"parse": 0, "url": play_url, "header": headers}
            if from_code in DIRECT_PLAYER_FROM:
                return {"parse": 0, "url": play_url + ("&" if "?" in play_url else "?") + "format=.m3u8", "header": headers}
        raise RuntimeError(f"站方线路暂不支持播放（{from_code or '未知线路'}）: {vod_id}")

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        if value.startswith("notice_"):
            return {"parse": 0, "url": "", "msg": "站方暂无播放线路，请稍后再试"}
        if m := re.match(r"^(\d+)_(\d+)_(\d+)$", value):
            return self._play_page(m.group(1), m.group(2), m.group(3))
        if re.match(r"^\d+$", value):
            vod = self._detail(value)["list"][0]
            first = vod["vod_play_url"].split("$$$")[0].split("#")[0].split("$", 1)[-1]
            if m := re.match(r"^(\d+)_(\d+)_(\d+)$", first):
                return self._play_page(m.group(1), m.group(2), m.group(3))
        raise ValueError("playerContent 缺少有效播放值: " + value)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

