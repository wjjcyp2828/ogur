# 午夜影视 標準版爬虫（requests.Session() - 播放穩定度優化版）
import html as html_lib
import json
import re
from urllib.parse import quote, unquote, urlparse
import requests

from base.spider import Spider


class Spider(Spider):
    SITE_NAME = "午夜影视"
    DEFAULT_HOST = "https://xn--5us888dtla.wuye.mom"
    PAGE_SIZE = 24
    PIC_RATIO = 0.67
    TIMEOUT_S = 6.0
    PLAY_TIMEOUT_S = 4.5
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
    ACTOR_BRAND = "🦋 TG群: @tvshare23"
    DIRECTOR_BRAND = "🦋 蝴蝶影视"
    PLAY_PREFIX = "🦋 蝴蝶专线"
    COUNT_RE = re.compile(r"共\s*[0-9０-９一二三四五六七八九十百千]+\s*(集|首|部|个|条|话|片段)")
    COUNT_TAIL_RE = re.compile(r"[0-9０-９]+\s*(集|首|部|个|条|话|片段)[^。；;]{0,24}(完结|更新至|连载|全集)")
    CATS = [
        ("4", "新电影", [("78", "动漫电影"), ("38", "动作片"), ("39", "爱情片"), ("40", "喜剧片"), ("41", "科幻片"), ("42", "恐怖片"), ("43", "剧情片"), ("44", "战争片"), ("45", "惊悚片"), ("46", "纪录片")]),
        ("5", "电视剧", [("47", "国产剧"), ("48", "香港剧"), ("49", "韩剧"), ("50", "欧美剧"), ("51", "日本剧"), ("52", "泰国剧"), ("53", "台湾剧"), ("54", "海外剧")]),
        ("9", "热短剧", [("64", "重生民国"), ("65", "穿越现代"), ("66", "反转爽剧"), ("67", "言情总裁"), ("68", "现代都市"), ("69", "古装仙侠"), ("70", "悬疑烧脑")]),
        ("7", "火动漫", [("60", "国产动漫"), ("61", "日本动漫"), ("62", "欧美动漫"), ("63", "海外动漫")]),
        ("6", "综艺片", [("55", "大陆综艺"), ("56", "日韩综艺"), ("57", "港台综艺"), ("58", "欧美综艺"), ("59", "演唱会")]),
        ("1", "国产区", [("11", "强奸迷奸"), ("12", "网曝黑料"), ("13", "国产厂牌"), ("14", "丝袜制服"), ("15", "主播网红"), ("16", "AI换脸"), ("17", "家庭乱伦"), ("18", "SM调教"), ("19", "群交多P")]),
        ("2", "日韩区", [("20", "学生萝莉"), ("21", "自拍偷拍"), ("22", "口交自慰"), ("23", "国产三级"), ("24", "素人特摄"), ("25", "无码高清"), ("26", "经典有码"), ("27", "中文字幕"), ("28", "日韩三级")]),
        ("3", "精品区", [("29", "日韩精选"), ("30", "国产精选"), ("31", "欧美精选"), ("32", "VR专区"), ("33", "厂牌经典"), ("34", "重口调教"), ("35", "人兽动物"), ("36", "激情H漫"), ("37", "异族风情")]),
        ("8", "伦理片", []),
        ("10", "体育赛事", [("71", "篮球"), ("72", "足球"), ("73", "网球"), ("74", "斯诺克"), ("75", "LPL")]),
    ]
    LI_RE = re.compile(r'<li[^>]*class=["\'][^"\']*stui-vodlist__item[^"\']*["\'][^>]*>([\s\S]*?)</li>', re.I)
    A_RE = re.compile(r'<a[^>]*class=["\'][^"\']*stui-vodlist__thumb[^"\']*["\'][\s\S]*?</a>', re.I)

    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.host = self.DEFAULT_HOST
        self.token = ""

    def init(self, extend=""):
        self.host = self.DEFAULT_HOST
        self.token = ""
        ext = self._parse_ext(extend)
        self.token = str(ext.get("token") or "").strip()
        host = str(ext.get("host") or "").strip().rstrip("/")
        if host:
            if not host.startswith(("http://", "https://")):
                host = "https://" + host
            self.host = host
        return None

    def _parse_ext(self, extend):
        if isinstance(extend, dict):
            return extend
        if isinstance(extend, str):
            text = extend.strip()
            if text.startswith("{"):
                try:
                    data = json.loads(text)
                    return data if isinstance(data, dict) else {}
                except Exception:
                    return {}
            if text.startswith(("http://", "https://")):
                return {"host": text}
        return {}

    def _headers(self):
        h = {
            "User-Agent": self.USER_AGENT,
            "Accept": self.ACCEPT,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": self.host + "/",
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _req_once(self, url, timeout=None):
        try:
            resp = self.session.get(url, headers=self._headers(), timeout=timeout or self.TIMEOUT_S)
            return int(resp.status_code), resp.text or ""
        except Exception:
            return None, ""

    def _fetch(self, url, timeout=None, allow_http_fallback=True):
        code, text = self._req_once(url, timeout=timeout)
        if code is not None and (200 <= code < 500):
            return code, text
        if code is not None and code >= 500:
            code, text = self._req_once(url, timeout=timeout)
            if code is not None and (200 <= code < 500):
                return code, text
        if allow_http_fallback and url.startswith("https://"):
            code2, text2 = self._req_once("http://" + url[len("https://"):], timeout=timeout)
            return (code2, text2) if code is None else (code, text)
        return code, text

    def _clean(self, value):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_lib.unescape(str(value or "")))).strip()

    def _strip(self, s):
        return re.sub(r"<[^>]+>", "", str(s or "")).strip()

    def _is_banned(self, text):
        value = str(text or "")
        return bool(
            "解析汇聚" in value
            or self.COUNT_RE.search(value)
            or self.COUNT_TAIL_RE.search(value)
            or (value and re.fullmatch(r"[\s━─=—\-·._*~]+", value))
        )

    def _summary(self, raw_intro, title, category, source_name, number, related_names):
        block = f"🦋 蝴蝶影视交流群: @tvshare23\n当前主站: {self.host}\n" + "━" * 28
        lines = [self._clean(line) for line in str(raw_intro or "").splitlines() if self._clean(line) and "导演" not in line and not self._is_banned(line)]
        body = " ".join(lines)[:600].strip()
        if not body or self._is_banned(body):
            segs = [x for x in (
                f"标题：{title}" if title else "",
                f"分类：{category}" if category else "",
                f"片源：{source_name}" if source_name else "",
                f"编号：{number}" if number else "",
                ("相关推荐：" + "、".join((related_names or [])[:6])) if related_names else "",
            ) if x]
            body = " · ".join(segs)
        return (block + "\n" + body) if body else block

    def _remarks(self, meta):
        text = re.sub(r"\s+", " ", str(meta or "")).strip()
        return ("蝴蝶影视 | " + text) if text else "蝴蝶影视"

    def _page_result(self, items, page):
        return {"list": items, "page": page, "pagecount": (page + 1) if items else 1, "limit": self.PAGE_SIZE, "total": 0}

    def _format_pic(self, raw):
        if not raw:
            return ""
        clean = str(raw).strip().replace("&amp;", "&")
        if clean.startswith("//"):
            url = "https:" + clean
        elif clean.startswith("/"):
            url = self.host + clean
        elif not clean.startswith("http"):
            url = self.host + "/" + clean
        else:
            url = clean
        return "%s@Referer=%s&User-Agent=%s" % (url, quote(self.host + "/", safe=""), quote(self.USER_AGENT, safe=""))

    def _parse_cards(self, html_text):
        text = str(html_text or "")
        blocks = self.LI_RE.findall(text) or self.A_RE.findall(text)
        items, seen = [], set()
        for block in blocks:
            idm = re.search(r'href=["\'][^"\']*?/voddetail/(\d+)\.html["\']', block, re.I)
            if not idm:
                continue
            vod_id = idm.group(1)
            if vod_id in seen:
                continue
            seen.add(vod_id)
            nm = re.search(r'title=["\']([^"\']+)["\']', block, re.I)
            pm = re.search(r'data-original=["\']([^"\']+)["\']', block, re.I) or re.search(r'src=["\']([^"\']+)["\']', block, re.I)
            rm = re.search(r'<span[^>]*class=["\'][^"\']*pic-text[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            items.append({
                "vod_id": vod_id,
                "vod_name": (nm.group(1).strip() if nm else "") or vod_id,
                "vod_pic": self._format_pic(pm.group(1).strip()) if pm else "",
                "vod_remarks": self._remarks(self._strip(rm.group(1)) if rm else ""),
                "style": {"type": "rect", "ratio": self.PIC_RATIO},
            })
        return items

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name} for cid, name, _ in self.CATS]
        result = {"class": classes}
        if filter:
            result["filters"] = {
                cid: [{"key": "sub", "name": "子分类", "init": "", "value": [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in subs]}]
                for cid, _, subs in self.CATS if subs
            }
        return result

    def homeVideoContent(self):
        code, text = self._fetch(self.host + "/vodshow/4-----------.html")
        if code is None or not (200 <= code < 300):
            return {"list": [], "msg": f"首页请求失败（{code or '网络异常'}）"}
        return {"list": self._parse_cards(text)}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        actual_tid = str((extend or {}).get("sub") or tid).strip()
        url = f"{self.host}/vodshow/{actual_tid}--------{page}---.html" if page > 1 else f"{self.host}/vodshow/{actual_tid}-----------.html"
        code, text = self._fetch(url)
        if code is None or not (200 <= code < 300):
            res = self._page_result([], page)
            res["msg"] = f"列表请求失败（{code or '网络异常'}）"
            return res
        return self._page_result(self._parse_cards(text), page)

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        kw = str(key or "").strip()
        if not kw:
            return self._page_result([], page)
        enc = quote(kw, safe="!~*'()")
        url = f"{self.host}/vodsearch/{enc}----------{page}---.html?wd={enc}" if page > 1 else f"{self.host}/vodsearch/-------------.html?wd={enc}"
        code, text = self._fetch(url)
        if code is None or not (200 <= code < 300):
            res = self._page_result([], page)
            res["msg"] = f"列表请求失败（{code or '网络异常'}）"
            return res
        return self._page_result(self._parse_cards(text), page)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            return {"list": [self._detail(vid) for vid in ids]}
        except Exception as exc:
            return {"list": [], "msg": str(exc)}

    def _detail(self, vid):
        item_id = str(vid or "").strip()
        if not item_id.isdigit():
            raise ValueError("未找到该视频")
        code, text = self._fetch(f"{self.host}/voddetail/{item_id}.html")
        if code == 404:
            raise ValueError("未找到该视频")
        if code is None or not (200 <= code < 300) or not text:
            raise RuntimeError(f"详情请求失败（{code or '响应为空'}）")
        nm = re.search(r'<h1[^>]*class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</h1>', text, re.I) or re.search(r"<title>(.*?)</title>", text, re.I)
        vod_name = self._strip(nm.group(1)).split("-")[0].replace("剧情介绍", "").strip() if nm else item_id
        pm = re.search(r'<div[^>]*class=["\'][^"\']*stui-content__thumb[^"\']*["\'][\s\S]*?<img[^>]*(?:data-original|src)=["\']([^"\']+)["\']', text, re.I)
        vod_pic = self._format_pic(pm.group(1)) if pm else ""
        playlist_blocks = re.findall(r'<ul[^>]*class=["\'][^"\']*(?:stui-content__playlist|playlist)[^"\']*["\'][^>]*>([\s\S]*?)</ul>', text, re.I) or re.findall(r'<ul[^>]*class=["\'][^"\']*clearfix[^"\']*["\'][^>]*>([\s\S]*?)</ul>', text, re.I)
        froms, play_urls = [], []
        for p, block in enumerate(playlist_blocks):
            eps = [
                f"{(self._strip(em.group(3)).replace('$', '').replace('#', '').strip() or f'第{i+1}集')}${em.group(2)}"
                for i, em in enumerate(re.finditer(r'<a[^>]*href=["\'][^"\']*?/vodplay/([^"\']+)\.html["\'][^>]*>([\s\S]*?)</a>', block, re.I))
            ]
            if eps:
                froms.append(f"{self.PLAY_PREFIX} {p + 1}")
                play_urls.append("#".join(eps))
        if not froms:
            raise RuntimeError("该视频暂无可播放线路")
        related_names = [c["vod_name"] for c in self._parse_cards(text) if c["vod_id"] != item_id][:6]
        return {
            "vod_id": item_id,
            "vod_name": vod_name or item_id,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_content": self._summary("", vod_name, "", self.SITE_NAME, item_id, related_names),
            "vod_actor": self.ACTOR_BRAND,
            "vod_director": self.DIRECTOR_BRAND,
            "vod_remarks": self._remarks(""),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(play_urls),
            "style": {"type": "rect", "ratio": self.PIC_RATIO},
        }

    def playerContent(self, flag, id, vipFlags):
        play_route = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_route = str(data.get("playRoute") or "").strip()
        except Exception:
            pass
        play_route = play_route or str(id or "").strip()
        play_url = f"{self.host}/vodplay/{play_route}.html"
        headers = {"User-Agent": self.USER_AGENT, "Referer": self.host + "/", "Origin": self.host}
        code, html_text = self._fetch(play_url, timeout=self.PLAY_TIMEOUT_S, allow_http_fallback=False)
        if code is None or not (200 <= code < 300):
            return {"parse": 1, "url": play_url, "header": headers}
        final_url = ""
        pm = re.search(r"player_aaaa\s*=\s*(\{[\s\S]*?\})\s*</script>", html_text, re.I)
        if pm:
            try:
                pobj = json.loads(pm.group(1))
                if pobj and pobj.get("url"):
                    raw_stream = str(pobj["url"]).strip().replace("\\/", "/")
                    final_url = raw_stream if raw_stream.startswith("http") else unquote(raw_stream)
            except Exception:
                pass
        if not final_url:
            sm = re.search(r"['\"](https?://[^'\"\s]+\.(?:m3u8|mp4)[^'\"\s]*)['\"]", html_text, re.I)
            if sm:
                final_url = sm.group(1).replace("\\/", "/")
        if final_url and final_url.startswith("http"):
            path = (urlparse(final_url).path or "").lower()
            if path.endswith(".mp4"):
                return {"parse": 0, "url": final_url, "header": headers}
            res = {"parse": 0, "url": final_url, "header": headers}
            if not path.endswith((".m3u8", ".flv", ".ts", ".mpd")):
                res["format"] = "hls"
            return res
        return {"parse": 1, "url": play_url, "header": headers}

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def liveContent(self, url=""):
        return {"list": []}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

