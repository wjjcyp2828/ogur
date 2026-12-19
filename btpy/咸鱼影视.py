import json
import re
import urllib.parse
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
PAGE_SIZE = 21


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return ("%s | %s" % (brand, clean_meta)) if clean_meta else brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "咸鱼影视"
        self.siteUrl = "https://www.jxw888.cn"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.67
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        self.options = {}
        self._session = requests.Session()
        self.tops = [
            {"type_id": "1", "type_name": "电影片"},
            {"type_id": "2", "type_name": "连续剧"},
            {"type_id": "3", "type_name": "综艺片"},
            {"type_id": "4", "type_name": "动漫片"},
            {"type_id": "35", "type_name": "电影解说"},
            {"type_id": "36", "type_name": "体育"},
            {"type_id": "46", "type_name": "短剧"},
        ]
        self.subMap = {
            "1": [("6", "动作片"), ("7", "喜剧片"), ("8", "爱情片"), ("9", "科幻片"), ("10", "恐怖片"), ("11", "剧情片"), ("12", "战争片"), ("20", "记录片"), ("45", "预告片")],
            "2": [("13", "国产剧"), ("14", "香港剧"), ("15", "韩国剧"), ("16", "欧美剧"), ("21", "台湾剧"), ("22", "日本剧"), ("23", "海外剧"), ("24", "泰国剧")],
            "3": [("25", "大陆综艺"), ("26", "港台综艺"), ("27", "日韩综艺"), ("28", "欧美综艺")],
            "4": [("29", "国产动漫"), ("30", "日韩动漫"), ("31", "欧美动漫"), ("32", "港台动漫"), ("33", "海外动漫")],
            "36": [("37", "足球"), ("38", "篮球"), ("39", "网球"), ("40", "斯诺克")],
        }
        self.allYears = ["2028", "2027", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2009", "2008", "2007", "2006", "2005", "2003", "2002", "2000", "1998", "1996", "1995", "1989", "1978", "1973", "1942"]
        self.allAreas = ["中国大陆", "中国香港", "中国台湾", "美国", "日本", "韩国", "英国", "法国", "德国", "俄罗斯", "印度", "泰国", "加拿大", "澳大利亚", "意大利", "西班牙", "巴西", "新加坡"]
        self.areaYearTids = ("1", "2", "3", "4", "35", "46")
        self.cardRe = re.compile(r'<a class="card" href="/detail/(\d+)\.html">[\s\S]*?<img[^>]+src="([^"]+)"(?:[\s\S]*?<b>([^<]*)</b>)?[\s\S]*?<div class="nm">(.*?)</div>[\s\S]*?<div class="rm">(.*?)</div>')
        self.relRe = re.compile(r'<a class="relcard" href="/detail/(\d+)\.html"[^>]*>[\s\S]*?<div class="t">(.*?)</div>')
        self.countRe = re.compile(r"共\s*\d+\s*[集部首个话期]")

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

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return ""
        full = str(target_url)
        if full.startswith("//"):
            full = "https:" + full
        elif not full.startswith("http"):
            full = self.siteUrl + "/" + full.lstrip("/")
        headers = {"User-Agent": self._ua, "Referer": referer or (self.siteUrl + "/"), "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
        for _ in range(2):
            try:
                resp = self._session.get(full, headers=headers, timeout=TIMEOUT_SEC, verify=False)
                if 200 <= resp.status_code < 300:
                    resp.encoding = resp.apparent_encoding or "utf-8"
                    return resp.text or ""
            except Exception:
                continue
        return ""

    def _decode_entities(self, value):
        if not value:
            return ""
        text = str(value)
        for k, v in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&nbsp;", " "), ("&amp;", "&")):
            text = text.replace(k, v)
        return text

    def _strip(self, value):
        return re.sub(r"\s+", " ", self._decode_entities(re.sub(r"<[^>]*>", "", str(value or "")))).strip()

    def _decode_pic(self, src):
        if not src:
            return ""
        url = self._decode_entities(str(src)).strip()
        if "pic.php?" in url:
            matched = re.search(r"[?&]u=([^&]+)", url)
            if matched and matched.group(1):
                url = urllib.parse.unquote(matched.group(1))
            else:
                return ""
        return ("https:" + url) if url.startswith("//") else (self.siteUrl + url if url.startswith("/") else url)

    def _extract_vod(self, html_text):
        if not html_text:
            return None
        key = "const VOD ="
        start = html_text.find(key)
        if start < 0:
            return None
        brace = html_text.find("{", start + len(key))
        if brace < 0:
            return None
        depth = pos = 0
        in_str = esc = False
        pos = brace
        while pos < len(html_text):
            ch = html_text[pos]
            if in_str:
                esc = False if esc else (ch == "\\")
                if not esc and ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(html_text[brace:pos + 1])
                        except Exception:
                            return None
            pos += 1
        return None

    def _parse_cards(self, html_text):
        cards, seen = [], {}
        for m in self.cardRe.finditer(str(html_text or "")):
            vid = m.group(1)
            name = self._strip(m.group(4))
            if not vid or vid in seen or not name:
                continue
            status = self._decode_entities(m.group(3) or "").strip()
            remark = self._strip(m.group(5))
            meta = (remark + " · " + status) if (remark and status) else (status or remark)
            seen[vid] = True
            cards.append({"vod_id": "vod/" + vid, "vod_name": name, "vod_pic": self._decode_pic(m.group(2)), "vod_remarks": format_remarks(self.brandName, meta), "style": {"type": "rect", "ratio": self.posterRatio}})
        return cards

    def _clean_ep_name(self, name):
        text = str(name or "").replace("$", "").replace("#", "").strip()
        return text or "正片"

    def _parse_related(self, html_text, self_vid):
        related, seen = [], {}
        for m in self.relRe.finditer(str(html_text or "")):
            rid = m.group(1)
            title = self._clean_ep_name(self._strip(m.group(2)))
            if not rid or rid in seen or not title:
                continue
            seen[rid] = True
            related.append({"id": rid, "title": title, "playUrl": self.siteUrl + "/detail/" + rid + "-1-0.html"})
        return related

    def _primary_line_index(self, lines):
        best = best_count = 0
        for i, line in enumerate(lines):
            c = len(line.get("eps") or [])
            if c > best_count:
                best_count, best = c, i
        return best

    def _line_eps(self, vid, line_idx, line):
        episodes = line.get("eps") or []
        single = len(episodes) <= 1
        return [((self._clean_ep_name(ep.get("t")) if single else f"第{i + 1}集") + f"$play:{vid}:{line_idx}:{i + 1}") for i, ep in enumerate(episodes)]

    def _build_sources(self, vid, lines, related):
        sources = []
        if lines:
            primary = self._primary_line_index(lines)
            for pos, line_idx in enumerate([primary] + [i for i in range(len(lines)) if i != primary]):
                eps = self._line_eps(vid, line_idx, lines[line_idx])
                if eps:
                    sources.append((self.lineName if pos == 0 else f"线路{pos + 1}", eps))
        if related:
            rep = [item["title"].replace("$", "").replace("#", "").strip() + "$" + item["playUrl"] for item in related if item["title"].replace("$", "").replace("#", "").strip()]
            if rep:
                sources.append(("相关推荐", rep))
        return sources

    def _filters_for(self, tid):
        rows = []
        if tid in self.subMap:
            rows.append({"key": "sub", "name": "子分类", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in self.subMap[tid]]})
        if tid in self.areaYearTids:
            rows.append({"key": "area", "name": "地区", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in self.allAreas]})
            rows.append({"key": "y", "name": "年份", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in self.allYears]})
        return rows

    def _page_num(self, pg):
        try:
            page = int(pg)
            return page if page >= 1 else 1
        except Exception:
            return 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _list_result(self, items, page):
        return {"list": items, "page": page, "pagecount": page + 1, "limit": PAGE_SIZE, "total": 0} if items else self._empty(page)

    def _has_count_copy(self, text):
        return bool(self.countRe.search(str(text or ""))) or ("解析汇聚" in str(text or ""))

    def _fold_field(self, value):
        return self._strip(value).replace("导演", "导·演")

    def _clean_intro(self, raw):
        if not raw:
            return ""
        text = self._decode_entities(re.sub(r"<[^>]*>", "", re.sub(r"(?i)<br\s*/?>|</p\s*>", "\n", str(raw))))
        kept = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n") if re.sub(r"\s+", " ", l).strip() and "导演" not in l and not self._has_count_copy(l)]
        body = re.sub(r"\s+", " ", " ".join(kept)).strip()
        return "" if (body in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介") or self._has_count_copy(body)) else body.replace("导演", "导·演")

    def _structured_body(self, name, type_name, play_froms, vid, related):
        parts = ["标题：" + self._fold_field(name)] if self._fold_field(name) else []
        if self._fold_field(type_name):
            parts.append("分类：" + self._fold_field(type_name))
        parts.append("片源：" + self._fold_field("、".join(play_froms) if play_froms else "蝴蝶专线"))
        parts.append("编号：" + self._fold_field(vid))
        names = [self._fold_field(i["title"]) for i in related[:6] if self._fold_field(i["title"]) and not self._has_count_copy(i["title"])]
        if names:
            parts.append("相关推荐：" + "、".join(names))
        return " · ".join(p.replace("导演", "导·演") for p in parts if not self._has_count_copy(p))

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def homeContent(self, filter):
        classes = [{"type_id": "latest", "type_name": "最新更新"}] + [dict(item) for item in self.tops]
        result = {"class": classes}
        if filter:
            result["filters"] = {item["type_id"]: rows for item in self.tops for rows in (self._filters_for(item["type_id"]),) if rows}
        return result

    def homeVideoContent(self):
        return {"list": self._parse_cards(self._fetch(self.siteUrl + "/?pg=1"))}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        ext = extend if isinstance(extend, dict) else {}
        sub = str(ext.get("sub") or "").strip()
        real_tid = sub if (sub and sub != "全部") else str(tid or "latest")
        year = "" if ext.get("y") in (None, "", "全部") else str(ext["y"]).strip()
        area = "" if ext.get("area") in (None, "", "全部") else str(ext["area"]).strip()
        if real_tid == "latest":
            url = f"{self.siteUrl}/?pg={page}"
        else:
            qs = "&".join(([f"y={quote(year, safe='')}"] if year else []) + ([f"area={quote(area, safe='')}"] if area else []))
            url = f"{self.siteUrl}/list/{real_tid}.html" if (page == 1 and not qs) else f"{self.siteUrl}/list/{real_tid}-{page}.html" + (f"?{qs}" if qs else "")
        return self._list_result(self._parse_cards(self._fetch(url)), page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword or page > 1:
            return self._empty(page)
        return self._list_result(self._parse_cards(self._fetch(self.siteUrl + "/?wd=" + quote(keyword, safe=""))), page)

    def _detail(self, video_id):
        vid = str(video_id or "")
        if vid.startswith("vod/"):
            vid = vid[4:]
        vid = vid.strip()
        if not vid:
            raise ValueError("empty video id")
        detail_url = f"{self.siteUrl}/detail/{vid}.html"
        dhtml = self._fetch(detail_url)
        if not dhtml:
            raise RuntimeError("详情页加载失败，请稍后重试")
        related = self._parse_related(dhtml, vid)
        phtml = self._fetch(f"{self.siteUrl}/detail/{vid}-1-0.html", detail_url)
        vod = self._extract_vod(phtml) if phtml else None
        name = pic = remarks = desc = type_name = year = score = ""
        if vod:
            name, pic, remarks, desc = self._strip(vod.get("name") or ""), str(vod.get("pic") or ""), self._strip(vod.get("remarks") or ""), str(vod.get("content") or "")
            type_name = self._strip(vod.get("type_name") or vod.get("class") or "")
            year = str(vod["year"]) if vod.get("year") else ""
            if vod.get("score") is not None:
                try:
                    if 0 <= float(str(vod["score"])) <= 10:
                        score = str(vod["score"])
                except Exception:
                    pass
            sources = self._build_sources(vid, vod.get("lines") or [], related)
        else:
            hm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", dhtml)
            name = self._strip(hm.group(1)) if hm else ""
            mm = re.search(r'<meta name="description" content="([^"]*)"', dhtml)
            if mm:
                full = self._decode_entities(mm.group(1))
                desc = full[full.find("剧情简介：") + 5:].strip() if "剧情简介：" in full else ""
            episodes = [f"第{int(m.group(1))}集$play:{vid}:0:{int(m.group(1))}" for m in re.finditer(r"/detail/" + re.escape(vid) + r"-(\d+)-0\.html", dhtml)]
            sources = ([(self.lineName, episodes)] if episodes else []) + ([("相关推荐", [i["title"].replace("$", "").replace("#", "").strip() + "$" + i["playUrl"] for i in related if i["title"].strip()])] if related else [])
        if not pic:
            im = re.search(r'<img[^>]+src="([^"]+)"', dhtml)
            pic = self._decode_pic(im.group(1)) if im else ""
        if not sources:
            raise ValueError("未找到该视频或暂无可播放线路")
        name = name or vid
        froms = [n for n, _ in sources]
        play_froms = [n for n in froms if n != "相关推荐"]
        play_urls = ["#".join(eps) for _, eps in sources]
        body = self._clean_intro(desc) or self._structured_body(name, type_name, play_froms, vid, related)
        vod_out = {
            "vod_id": "vod/" + vid, "vod_name": name, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "vod_actor": self.brandActor, "vod_director": self.brandDirector, "vod_remarks": format_remarks(self.brandName, remarks),
            "vod_content": "\n".join(self._brand_block() + ([body] if body else [])),
            "vod_play_from": "$$$".join(froms), "vod_play_url": "$$$".join(play_urls), "style": {"type": "rect", "ratio": self.posterRatio},
        }
        if year:
            vod_out["vod_year"] = year
        if type_name:
            vod_out["vod_class"] = type_name
        if score:
            vod_out["vod_score"] = score
        return {"list": [vod_out]}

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

    def _resolve_play_page(self, play_url):
        vod = self._extract_vod(self._fetch(play_url, self.siteUrl + "/"))
        if not vod or not (vod.get("lines") or []):
            return ""
        eps = (vod["lines"][self._primary_line_index(vod["lines"])].get("eps") or [])
        return str(eps[0].get("u") or "") if eps else ""

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        headers = {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}
        url = play_url = ""
        if value.startswith("play:"):
            parts = value.split(":")
            if len(parts) != 4:
                return {"parse": 0, "url": "", "msg": "播放参数无效"}
            vid, line_idx, ep_no = parts[1], int(parts[2] or 0), max(1, int(parts[3] or 1))
            play_url = f"{self.siteUrl}/detail/{vid}-{ep_no}-{line_idx}.html"
            vod = self._extract_vod(self._fetch(play_url, f"{self.siteUrl}/detail/{vid}.html"))
            if vod:
                lines = vod.get("lines") or []
                if 0 <= line_idx < len(lines):
                    episodes = lines[line_idx].get("eps") or []
                    if 1 <= ep_no <= len(episodes):
                        url = str(episodes[ep_no - 1].get("u") or "")
        elif value.startswith("http"):
            play_url = value if "/detail/" in value else ""
            url = self._resolve_play_page(value) if play_url else value
        else:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        if url:
            url = ("https:" + url) if url.startswith("//") else (self.siteUrl + url if url.startswith("/") else url)
            path = urlsplit(url).path.lower()
            if ".m3u8" in url.lower() or path.endswith((".mp4", ".flv", ".mkv", ".mpd", ".ts")):
                return {"parse": 0, "url": url, "header": headers}
            if ".html" in path:
                return {"parse": 1, "playUrl": "", "url": url, "header": headers}
            return {"parse": 0, "url": url, "header": headers, "format": "hls"}
        return {"parse": 1, "playUrl": "", "url": play_url, "header": headers} if play_url else {"parse": 0, "url": "", "msg": "播放参数无效"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]
