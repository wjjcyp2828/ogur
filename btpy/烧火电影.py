# 烧火电影 標準版爬虫（requests.Session()）
import json
import re
import urllib.parse
import requests
from lxml import etree

from base.spider import Spider


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = "https://shdy2.com"
        self.token = ""
        self.ua = (
            "Mozilla/5.0 (Linux; Android 11; Pixel 5) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/90.0.4430.91 Mobile Safari/537.36"
        )
        self.pageSize = 36
        self.timeout = 8.0
        self.tabs = [
            ("1", "电影"),
            ("2", "电视剧"),
            ("4", "动漫"),
        ]
        self.genres = {
            "1": [
                ("", "全部类型"), ("6", "喜剧"), ("7", "爱情"), ("8", "恐怖"),
                ("9", "动作"), ("10", "科幻"), ("11", "战争"), ("12", "犯罪"),
                ("13", "动画"), ("14", "奇幻"), ("15", "剧情"), ("16", "冒险"),
                ("17", "悬疑"), ("18", "惊悚"), ("19", "其它"),
            ],
            "2": [
                ("", "全部地区"), ("20", "大陆"), ("21", "TVB"), ("22", "韩剧"),
                ("23", "美剧"), ("24", "日剧"), ("25", "英剧"), ("26", "台剧"),
                ("27", "其它"),
            ],
            "4": [
                ("", "全部类型"), ("66", "国产动漫"), ("67", "日韩动漫"), ("68", "欧美动漫"),
            ],
        }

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
        self.token = str(options.get("token") or "").strip()
        return None

    def _headers(self, referer=""):
        h = {
            "User-Agent": self.ua,
            "Referer": referer or (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive",
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _req(self, url, method="GET", headers=None, data=None, json_data=None):
        hdrs = headers or self._headers()
        last_err = None
        for _ in range(2):
            try:
                if method == "POST":
                    resp = self.session.post(url, headers=hdrs, data=data, json=json_data, timeout=self.timeout)
                else:
                    resp = self.session.get(url, headers=hdrs, timeout=self.timeout)
                return resp
            except Exception as exc:
                last_err = exc
        raise RuntimeError(str(last_err) if last_err else "网络请求失败")

    def _get_text(self, url):
        resp = self._req(url)
        code = int(resp.status_code)
        if code in (404, 410):
            return None
        if code < 200 or code >= 300:
            raise RuntimeError("页面暂时不可用（HTTP %s）" % code)
        return resp.text or ""

    def _abs(self, href):
        href = str(href or "").strip()
        if not href:
            return ""
        return urllib.parse.urljoin(self.siteUrl + "/", href)

    def _pic(self, url):
        url = self._abs(url)
        if not url:
            return ""
        return "%s@Referer=%s&User-Agent=%s" % (
            url,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self.ua, safe=""),
        )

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
        nodes = root.xpath("//ul[contains(@class,'v_list')]//div[contains(@class,'v_img')]")
        for node in nodes:
            links = node.xpath(".//a")
            if not links:
                continue
            link = links[0]
            href = link.get("href") or ""
            match = re.search(r"/movie/(\d+)\.html", href)
            if not match:
                continue
            title = (link.get("title") or "").strip() or "".join(link.itertext()).strip()
            if not title:
                continue
            pic = ""
            imgs = node.xpath(".//img")
            if imgs:
                pic = imgs[0].get("data-original") or imgs[0].get("src") or ""
            remark = ""
            notes = node.xpath(".//*[contains(@class,'v_note')]")
            if notes:
                remark = "".join(notes[0].itertext()).strip()
            items.append(self._card(match.group(1), title, pic, remark))
        return items

    def _page_result(self, items, page):
        limit = self.pageSize
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": page,
                "limit": limit,
                "total": (page - 1) * limit,
            }
        full = len(items) >= limit
        pagecount = page + 1 if full else page
        total = pagecount * limit if full else (page - 1) * limit + len(items)
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def homeContent(self, filter):
        result = {"class": [{"type_id": tid, "type_name": name} for tid, name in self.tabs]}
        if filter:
            filters = {}
            for tid, _name in self.tabs:
                filters[tid] = [{
                    "key": "genre",
                    "name": "地区" if tid == "2" else "类型",
                    "init": "",
                    "value": [{"n": label, "v": value} for value, label in self.genres[tid]],
                }]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        return self.categoryContent("1", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        genre = str(ext.get("genre") or "")
        list_id = genre if genre else str(tid)
        html_text = self._get_text(self.siteUrl + "/list/" + list_id + "-" + str(page) + ".html")
        if html_text is None:
            return self._page_result([], page)
        return self._page_result(self._parse_cards(html_text), page)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        empty = {"list": [], "page": page, "pagecount": page, "limit": self.pageSize, "total": 0}
        if not keyword or page > 1:
            return empty
        html_text = self._get_text(self.siteUrl + "/s----------.html?wd=" + urllib.parse.quote(keyword))
        if html_text is None:
            return empty
        return self._page_result(self._parse_cards(html_text), page)

    def _clean_body(self, text):
        lines = []
        for raw in str(text or "").splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if not line or "导演" in line or re.search(r"共\s*\d+\s*集", line):
                continue
            lines.append(line)
        return " ".join(lines).strip()

    def _content(self, intro, structured_parts):
        head = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            "━" * 28,
        ]
        body = self._clean_body(intro)
        if not body:
            parts = [
                re.sub(r"\s+", " ", str(p or "")).strip()
                for p in structured_parts
                if p and "导演" not in str(p)
            ]
            body = " · ".join(parts)
        if body:
            head.append(body)
        return "\n".join(head)

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        if not re.fullmatch(r"\d+", vod_id):
            raise RuntimeError("无效的影片编号")
        html_text = self._get_text(self.siteUrl + "/movie/" + vod_id + ".html")
        if html_text is None:
            return None
        root = etree.HTML(html_text or "")
        if root is None:
            raise RuntimeError("详情解析失败")
        heads = root.xpath("//h1[contains(@class,'v_title')]") or root.xpath("//h1")
        title = re.sub(r"\s+", " ", "".join(heads[0].itertext())).strip() if heads else ""
        if not title:
            return None
        boxes = root.xpath("//*[contains(@class,'v_info_box')]")
        info_text = re.sub(r"\s+", " ", "".join(boxes[0].itertext())).strip() if boxes else ""
        score_match = re.match(r"([0-9.]+)分", info_text)
        score = score_match.group(1) if score_match else ""
        area = year = ""
        genres, actors = [], []
        for part in info_text.split("/"):
            part = part.strip()
            if not part:
                continue
            if re.fullmatch(r"\d{4}", part):
                year = part
            elif part.startswith(("主演:", "主演：")):
                raw = re.sub(r"^主演[:：]", "", part)
                actors.extend(n.strip() for n in re.split(r"[,，、]", raw) if n.strip())
            elif part.startswith("导演"):
                continue
            elif re.search(r"[,，]", part) and not part.endswith("分") and not genres:
                genres.extend(n.strip() for n in re.split(r"[,，、]", part) if n.strip())
            elif not area and not part.endswith("分") and "剧情介绍" not in part:
                area = part
        intro = ""
        mores = root.xpath("//*[@id='info_more']")
        if mores:
            intro = re.sub(r"^剧情介绍[:：]?\s*", "", re.sub(r"\s+", " ", "".join(mores[0].itertext())).strip())
        if not intro:
            body_text = re.sub(r"\s+", " ", "".join(root.itertext()))
            match = re.search(r"剧情介绍[:：]\s*(.+?)(?=\s+(?:同类型影片|播放源)|$)", body_text)
            if match:
                intro = match.group(1).strip()
        poster = ""
        if boxes:
            imgs = boxes[0].xpath(".//img")
            if imgs:
                poster = self._abs(imgs[0].get("data-original") or imgs[0].get("src") or "")
        if not poster:
            imgs = root.xpath("//img[contains(@class,'lazyload')]")
            if imgs:
                poster = self._abs(imgs[0].get("data-original") or imgs[0].get("src") or "")
        play_nodes = root.xpath("//*[@id='play_link']/li")
        play_froms, play_urls = [], []
        for index, node in enumerate(play_nodes):
            episodes = []
            for link in node.xpath(".//a"):
                href = link.get("href") or ""
                if not href:
                    continue
                ep_name = re.sub(r"[$#]+", "", re.sub(r"\s+", " ", "".join(link.itertext())).strip()).strip()
                episodes.append((ep_name or ("第" + str(len(episodes) + 1) + "集"), href))
            episodes.sort(key=lambda item: int(re.search(r"\d+", item[0]).group(0)) if re.search(r"\d+", item[0]) else 0)
            if not episodes:
                continue
            play_froms.append("蝴蝶专线" if len(play_nodes) == 1 else ("蝴蝶专线" + str(index + 1)))
            play_urls.append("#".join(name + "$" + href for name, href in episodes))
        if not play_urls:
            raise RuntimeError("未解析到分集")
        structured = [title]
        if genres:
            structured.append("/".join(genres))
        if year:
            structured.append(year + "年")
        if area:
            structured.append(area)
        if score:
            structured.append(score + "分")
        if actors:
            structured.append("主演：" + "、".join(actors))
        actor_text = ("、".join(actors) + " 🦋 TG群: @tvshare23") if actors else "🦋 TG群: @tvshare23"
        pic = self._pic(poster)
        vod = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_actor": actor_text,
            "vod_director": "🦋 蝴蝶影视",
            "vod_remarks": self._remarks(score + "分" if score else ""),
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

    def playerContent(self, flag, id, vipFlags):
        play = str(id or "").strip()
        if not play:
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        play_url = self._abs(play)
        try:
            html_text = self._get_text(play_url)
            if html_text is None:
                return {"parse": 0, "url": "", "msg": "播放页不存在"}
            root = etree.HTML(html_text or "")
            frames = root.xpath("//iframe") if root is not None else []
            iframe_src = frames[0].get("src") or "" if frames else ""
            if not iframe_src:
                return {"parse": 0, "url": "", "msg": "未找到播放框"}
            player_url = urllib.parse.urljoin(play_url, iframe_src)
            resp = self._req(player_url, headers=self._headers(play_url))
            if resp.status_code < 200 or resp.status_code >= 300:
                return {"parse": 0, "url": "", "msg": "播放解析页暂时不可用（HTTP %s）" % resp.status_code}
            boot_match = re.search(r"__HHJX_BOOTSTRAP__\s*=\s*(\{[\s\S]*?\})", resp.text or "")
            if not boot_match:
                return {"parse": 0, "url": "", "msg": "未找到解析引导"}
            boot = json.loads(boot_match.group(1))
            if boot.get("error"):
                return {"parse": 0, "url": "", "msg": str(boot.get("error"))}
            cipher_match = re.search(r"[?&]url=([0-9A-Fa-f]+)", player_url)
            cipher = cipher_match.group(1) if cipher_match else ""
            origin_match = re.match(r"(https?://[^/]+)", player_url)
            if not origin_match:
                return {"parse": 0, "url": "", "msg": "解析域名无效"}
            api_origin = origin_match.group(1)
            aresp = self._req(
                api_origin + "/api/parse",
                method="POST",
                headers={
                    "User-Agent": self.ua,
                    "Referer": player_url,
                    "Content-Type": "application/json",
                },
                json_data={
                    "url": boot.get("url") or cipher,
                    "t": boot.get("t"),
                    "key": boot.get("key"),
                    "client_fallback": False,
                },
            )
            try:
                data = aresp.json()
            except Exception:
                data = {}
            url = str(data.get("url") or "")
            if aresp.status_code < 200 or aresp.status_code >= 300 or not url:
                return {"parse": 0, "url": "", "msg": "播放解析失败：" + str(data.get("msg") or ("HTTP %s" % aresp.status_code))}
            if url.startswith("http://"):
                url = "https://" + url[7:]
            result = {
                "parse": 0,
                "url": url,
                "header": {"User-Agent": self.ua, "Referer": player_url, "Origin": api_origin},
            }
            if not urllib.parse.urlparse(url).path.lower().endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd")):
                result["format"] = "hls"
            return result
        except Exception as exc:
            return {"parse": 0, "url": "", "msg": str(exc)}

    def proxy(self, params):
        return [404, "text/plain", b"not found"]

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

