import json
import re
import urllib.parse
import requests
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://vip.wwgz.cn:5200"
        self.ua = (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 "
            "Mobile/15E148 Safari/604.1"
        )
        self.pageSize = 30
        self._session = requests.Session()
        self.tabs = [
            ("1", "电影"),
            ("2", "连续剧"),
            ("3", "综艺"),
            ("4", "动漫"),
            ("26", "短剧"),
        ]
        self.genres = {
            "1": [("", "全部类型"), ("5", "动作片"), ("6", "喜剧片"), ("7", "爱情片"), ("8", "科幻片"), ("9", "恐怖片"), ("10", "剧情片"), ("11", "战争片"), ("16", "惊悚片"), ("17", "奇幻片")],
            "2": [("", "全部类型"), ("12", "国产剧"), ("13", "港台泰"), ("14", "日韩剧"), ("15", "欧美剧")],
            "4": [("", "全部类型"), ("18", "动漫剧")],
        }
        self.areas = [
            ("", "全部地区"), ("大陆", "大陆"), ("香港", "香港"), ("台湾", "台湾"), ("美国", "美国"),
            ("韩国", "韩国"), ("日本", "日本"), ("泰国", "泰国"), ("新加坡", "新加坡"), ("马来西亚", "马来西亚"),
            ("印度", "印度"), ("英国", "英国"), ("法国", "法国"), ("加拿大", "加拿大"), ("西班牙", "西班牙"),
            ("俄罗斯", "俄罗斯"), ("其它", "其它"),
        ]
        self.sorts = [("time", "时间"), ("hits", "人气"), ("score", "评分")]

    def init(self, extend=""):
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = str(options.get("host") or "").strip().rstrip("/")
        if host:
            self.siteUrl = host
        return None

    def _headers(self, referer=""):
        return {
            "User-Agent": self.ua,
            "Referer": referer or (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive",
        }

    def _req(self, url, options=None):
        opts = options or {}
        method = str(opts.get("method") or "GET").upper()
        headers = self._headers()
        if isinstance(opts.get("headers"), dict):
            headers.update(opts["headers"])
        timeout_raw = opts.get("timeout", 8)
        timeout_sec = (timeout_raw / 1000.0) if (isinstance(timeout_raw, (int, float)) and timeout_raw > 60) else float(timeout_raw or 8)
        data = opts.get("data")
        last_err = None
        for _ in range(2):
            try:
                resp = self._session.request(method, url, headers=headers, data=data, timeout=timeout_sec)
                return {"code": resp.status_code, "content": resp.content or b"", "headers": dict(resp.headers or {})}
            except Exception as exc:
                last_err = exc
        raise RuntimeError(str(last_err) if last_err else "网络请求失败")

    def _get_text(self, url):
        resp = self._req(url)
        code = int(resp.get("code") or 0)
        raw = resp.get("content") or b""
        text = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
        if code < 200 or code >= 300:
            raise RuntimeError("页面暂时不可用（HTTP %s）" % code)
        return text

    def _abs(self, href):
        href = str(href or "").strip()
        return urllib.parse.urljoin(self.siteUrl + "/", href) if href else ""

    def _pic(self, url):
        return self._abs(url)

    def _remarks(self, meta):
        meta = re.sub(r"\s+", " ", str(meta or "")).strip()
        return ("蝴蝶影视 | " + meta[:24]) if meta else "蝴蝶影视"

    def _card(self, vod_id, name, pic, remark):
        return {
            "vod_id": vod_id,
            "vod_name": name,
            "vod_pic": self._pic(pic),
            "vod_remarks": self._remarks(remark),
            "style": {"type": "rect", "ratio": 0.714},
        }

    def _parse_cards(self, html_text):
        root = etree.HTML(html_text or "")
        items = []
        if root is None:
            return items
        for node in root.xpath("//*[contains(@class,'globalPicList')]//li"):
            links = node.xpath(".//a[contains(@href,'vod-detail-id-')]")
            if not links:
                continue
            link = links[0]
            match = re.search(r"vod-detail-id-(\d+)", link.get("href") or "")
            if not match:
                continue
            title = (link.get("title") or "").strip()
            if not title:
                tit = node.xpath(".//*[contains(@class,'sTit')]")
                if tit:
                    title = "".join(tit[0].itertext()).strip()
            if not title:
                continue
            imgs = node.xpath(".//img")
            pic = (imgs[0].get("data-echo") or imgs[0].get("src") or "") if imgs else ""
            bottom = node.xpath(".//*[contains(@class,'sBottom')]//span")
            remark = "".join(bottom[0].itertext()).strip() if bottom else ""
            items.append(self._card(match.group(1), title, pic, remark))
        return items

    def _page_result(self, items, page):
        limit = self.pageSize
        if not items:
            return {"list": [], "page": page, "pagecount": page, "limit": limit, "total": (page - 1) * limit}
        full = len(items) >= limit
        pagecount = page + 1 if full else page
        total = pagecount * limit if full else (page - 1) * limit + len(items)
        return {"list": items, "page": page, "pagecount": pagecount, "limit": limit, "total": total}

    def _filter_rows(self, tid):
        rows = []
        if tid in self.genres:
            rows.append({"key": "genre", "name": "类型", "init": "", "value": [{"n": name, "v": value} for value, name in self.genres[tid]]})
        rows.append({"key": "area", "name": "地区", "init": "", "value": [{"n": name, "v": value} for value, name in self.areas]})
        years = [{"n": "全部年份", "v": ""}] + [{"n": str(y), "v": str(y)} for y in range(2024, 1899, -1)]
        rows.append({"key": "year", "name": "年份", "init": "", "value": years})
        rows.append({"key": "sort", "name": "排序", "init": "time", "value": [{"n": name, "v": value} for value, name in self.sorts]})
        return rows

    def homeContent(self, filter):
        result = {"class": [{"type_id": tid, "type_name": name} for tid, name in self.tabs]}
        if filter:
            result["filters"] = {tid: self._filter_rows(tid) for tid, _ in self.tabs}
        return result

    def homeVideoContent(self):
        return self.categoryContent("1", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        ext = extend if isinstance(extend, dict) else {}
        genre = str(ext.get("genre") or "")
        sort = str(ext.get("sort") or "time")
        if sort not in ("time", "hits", "score"):
            sort = "time"
        year = str(ext.get("year") or "0")
        area = str(ext.get("area") or "")
        list_id = genre if genre else str(tid)
        url = (
            self.siteUrl
            + "/vod-list-id-" + list_id
            + "-pg-" + str(page)
            + "-order--by-" + sort
            + "-class-0-year-" + year
            + "-letter--area-" + urllib.parse.quote(area)
            + "-lang-.html"
        )
        html_text = self._get_text(url)
        if "缺少文件" in html_text:
            raise RuntimeError("站方列表页暂时不可用")
        return self._page_result(self._parse_cards(html_text), page)

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        keyword = str(key or "").strip()
        empty = {"list": [], "page": page, "pagecount": page, "limit": self.pageSize, "total": 0}
        if not keyword:
            return empty
        resp = self._req(self.siteUrl + "/index.php?m=vod-search", {"method": "POST", "data": {"wd": keyword}})
        code = int(resp.get("code") or 0)
        raw = resp.get("content") or b""
        text = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
        if "缺少文件" in text and "vod_search.html" in text:
            return empty
        if code < 200 or code >= 300:
            raise RuntimeError("搜索暂时不可用（HTTP %s）" % code)
        if page > 1:
            return empty
        return self._page_result(self._parse_cards(text), page)

    def _clean_body(self, text):
        lines = []
        for raw in str(text or "").splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if not line or "导演" in line or re.search(r"共\s*\d+\s*集", line):
                continue
            lines.append(line)
        return " ".join(lines).strip()

    def _content(self, intro, structured_parts):
        head = ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.siteUrl, "━" * 28]
        body = self._clean_body(intro)
        if not body:
            parts = [re.sub(r"\s+", " ", str(p or "")).strip() for p in structured_parts]
            body = " · ".join([p for p in parts if p and "导演" not in p])
        if body:
            head.append(body)
        return "\n".join(head)

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        if not re.fullmatch(r"\d+", vod_id):
            raise RuntimeError("无效的影片编号")
        html_text = self._get_text(self.siteUrl + "/vod-detail-id-" + vod_id + ".html")
        if "系统提示" in html_text and "numList" not in html_text:
            return None
        root = etree.HTML(html_text or "")
        if root is None:
            raise RuntimeError("详情解析失败")
        title = ""
        heads = root.xpath("//h1[contains(@class,'title')]//a")
        if heads:
            title = (heads[0].get("title") or "").strip() or "".join(heads[0].itertext()).strip()
        if not title:
            return None
        genres = root.xpath("//h1[contains(@class,'type-title')]")
        genre = "".join(genres[0].itertext()).strip() if genres else ""
        media = root.xpath("//*[contains(@class,'mod-media-page')]")
        info_text = re.sub(r"\s+", " ", "".join(media[0].itertext())) if media else ""

        def pick(label):
            m = re.search(label + r"[:：]\s*(.+?)(?=\s+(?:主演|导演|状态|更新日期|年代)[:：]|\s+立即播放|$)", info_text)
            return m.group(1).strip() if m else ""

        status = pick("状态")
        actors_raw = pick("主演")
        year = pick("年代")
        actors = [n.strip() for n in re.split(r"\s+", actors_raw) if n.strip() and n.strip() != "&nbsp;"]
        intro = ""
        cons = root.xpath("//*[contains(@class,'detail-con')]")
        if cons:
            m = re.search(r"简\s*介[:：]\s*(.+?)(?=;\(function|MAC\.Hits|$)", re.sub(r"\s+", " ", "".join(cons[0].itertext())))
            if m:
                intro = m.group(1).strip()
        poster = ""
        if media:
            imgs = media[0].xpath(".//img")
            if imgs:
                poster = self._abs(imgs[0].get("src") or "")
        play_match = re.search(r"/vod-play-id-" + vod_id + r"-src-(\d+)-num-1\.html", html_text)
        if not play_match:
            raise RuntimeError("未解析到播放线路")
        play_html = self._get_text(self.siteUrl + "/vod-play-id-" + vod_id + "-src-" + play_match.group(1) + "-num-1.html")
        url_match = re.search(r"mac_url='([^']*)'", play_html)
        if not url_match:
            raise RuntimeError("未解析到播放线路")
        play_froms, play_urls = [], []
        for index, group in enumerate(url_match.group(1).split("$$$")):
            episodes = []
            for chunk in group.split("#"):
                if "$" not in chunk:
                    continue
                ep_name, ep_value = chunk.split("$", 1)
                ep_name = re.sub(r"[$#\s]+", "", ep_name).strip() or ("第" + str(len(episodes) + 1) + "集")
                ep_value = ep_value.strip()
                if ep_value:
                    episodes.append(ep_name + "$" + ep_value)
            if episodes:
                play_froms.append("蝴蝶专线" if len(url_match.group(1).split("$$$")) == 1 else ("蝴蝶专线" + str(index + 1)))
                play_urls.append("#".join(episodes))
        if not play_urls:
            raise RuntimeError("未解析到播放线路")
        structured = [s for s in [title, genre, (year + "年" if year else ""), status, ("主演：" + "、".join(actors) if actors else "")] if s]
        actor_text = ("、".join(actors) + " 🦋 TG群: @tvshare23") if actors else "🦋 TG群: @tvshare23"
        vod = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": actor_text,
            "vod_director": "🦋 蝴蝶影视",
            "vod_remarks": self._remarks(status),
            "vod_content": self._content(intro, structured),
            "vod_play_from": "$$$".join(play_froms),
            "vod_play_url": "$$$".join(play_urls),
        }
        if year:
            vod["vod_year"] = year
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            try:
                vod = self._detail(video_id)
            except Exception as exc:
                return {"list": [], "msg": str(exc)}
            if vod is None:
                return {"list": [], "msg": "未找到该影片"}
            vods.append(vod)
        return {"list": vods}

    def _media_result(self, url):
        headers = {"User-Agent": self.ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        result = {"parse": 0, "url": url, "header": headers}
        path = urllib.parse.urlparse(url).path.lower()
        if not path.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        play = str(id or "").strip()
        if not play:
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        is_media = bool(re.match(r"https?://\S+\.(m3u8|mp4)(\?|$)", play, re.I))
        last_err = None
        definitive = False
        try:
            resp = self._req(
                "https://api.nmvod.me:520/player/?url=" + urllib.parse.quote(play, safe=""),
                {
                    "headers": {
                        "User-Agent": self.ua,
                        "Referer": self.siteUrl + "/",
                        "sec-fetch-site": "cross-site",
                        "sec-fetch-mode": "navigate",
                        "sec-fetch-dest": "iframe",
                    }
                },
            )
            code = int(resp.get("code") or 0)
            raw = resp.get("content") or b""
            text = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
            if 200 <= code < 300:
                m = re.search(r"var\s+config\s*=\s*(\{[\s\S]*?\})", text)
                url_match = re.search(r'url"\s*:\s*"(.+?)"', m.group(1)) if m else None
                if url_match and re.match(r"https?://", url_match.group(1)):
                    return self._media_result(url_match.group(1))
                definitive = True
                last_err = RuntimeError("未解析到播放地址")
            else:
                last_err = RuntimeError("播放解析暂时不可用（HTTP %s）" % code)
        except Exception as exc:
            last_err = exc
        if is_media:
            return self._media_result(play)
        if definitive:
            return {"parse": 0, "url": "", "msg": "未解析到播放地址"}
        return {"parse": 0, "url": "", "msg": str(last_err) if last_err else "未解析到播放地址"}

    def proxy(self, params):
        url = str((params or {}).get("url") or "")
        if not url:
            return [404, "text/plain", b"missing url"]
        try:
            resp = self._req(url)
        except Exception as exc:
            return [502, "text/plain", str(exc).encode("utf-8")]
        code = int(resp.get("code") or 0)
        body = resp.get("content") or b""
        if code < 200 or code >= 300 or not body:
            return [502, "text/plain", b"image fetch failed"]
        mime = "image/jpeg"
        if body[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"
        elif body[:4] == b"GIF8":
            mime = "image/gif"
        elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            mime = "image/webp"
        return [200, mime, body]

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def destroy(self):
        try:
            self._session.close()
        except Exception:
            pass
        return None
