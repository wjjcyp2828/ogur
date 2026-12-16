# -*- coding: utf-8 -*-
# GetAV 标准版爬虫 (适配 FongMi / OK影视 标准版 - 封面直连带 Referer)
import sys
import re
import json
import zlib
import html as html_mod
import urllib.parse
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.append('..')
try:
    from base.spider import Spider as SpiderBase
except ImportError:
    class SpiderBase(object):
        pass


def format_seconds(secs):
    try:
        total = int(secs)
    except Exception:
        return ""
    if total <= 0:
        return ""
    hours = total // 3600
    minutes = (total % 3600) // 60
    seconds = total % 60
    if hours > 0:
        return "%02d:%02d:%02d" % (hours, minutes, seconds)
    return "%02d:%02d" % (minutes, seconds)


def format_remarks(brand, meta):
    return (brand + " · " + meta) if meta else brand


def _movie_id_from_url(value):
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("http"):
        path = urllib.parse.urlparse(text).path
        text = path.rstrip("/").rsplit("/", 1)[-1]
    return text.strip().lower()


def _to_int(value, default):
    try:
        return int(value)
    except Exception:
        return default


def _clean_text(raw):
    if raw is None:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = html_mod.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _placeholder_url(text, width, height, is_ctrl):
    palette = [
        ("4f46e5", "7c3aed"), ("2563eb", "06b6d4"), ("059669", "10b981"),
        ("d97706", "f59e0b"), ("dc2626", "ea580c"), ("db2777", "f43f5e"),
        ("475569", "334155"), ("0891b2", "0284c7")
    ]
    label = (text or "GetAV").strip()
    if is_ctrl:
        bg, fg = "1e293b", "f8fafc"
    else:
        pair = palette[zlib.crc32(label.encode("utf-8")) % len(palette)]
        bg, fg = pair[0], pair[1]
    encoded = urllib.parse.quote(label[:12], safe="")
    return "https://dummyimage.com/%dx%d/%s/%s.png&text=%s" % (width, height, bg, fg, encoded)


class Spider(SpiderBase):
    def getName(self):
        return "GetAV"

    def init(self, extend=""):
        self.siteUrl = "https://getav.me"
        self.staticHost = "https://static.worldstatic.com"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.token = ""
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        self.options = {}
        self.session = requests.Session()

        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.options = parsed
            except Exception:
                self.options = {}

        host = str(self.options.get("host") or self.options.get("url") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.siteUrl = host
        self.token = str(self.options.get("token") or "").strip()

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    def _headers(self, referer=""):
        h = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/zh"),
            "Origin": self.siteUrl,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        return h

    def _api_json(self, path):
        if path.startswith("//"):
            url = "https:" + path
        elif path.startswith("/"):
            url = self.siteUrl + path
        else:
            url = path
        resp = self.session.get(url, headers=self._headers(), timeout=10, verify=False)
        resp.raise_for_status()
        return resp.json()

    def _static_url(self, raw):
        if not raw:
            return ""
        url = str(raw).strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.staticHost + url
        return self.staticHost + "/" + url

    def _direct_pic(self, url):
        if not url:
            return ""
        clean = str(url).strip()
        if "@Referer=" in clean or "@User-Agent=" in clean:
            return clean
        referer = self.siteUrl + "/"
        return "%s@Referer=%s@User-Agent=%s" % (clean, referer, self._ua)

    def _pagination(self, data_obj):
        pagination = data_obj.get("pagination") or {}
        total = pagination.get("total") if pagination.get("total") is not None else data_obj.get("total")
        total_pages = pagination.get("totalPages") if pagination.get("totalPages") is not None else data_obj.get("totalPages")
        return total, total_pages

    def _page_result(self, cards, pg, page_size, pagecount, total):
        page = max(1, _to_int(pg, 1))
        if not cards:
            return {"list": [], "page": page, "pagecount": 1, "limit": page_size, "total": 0}
        pagecount = max(1, _to_int(pagecount, 1))
        total = len(cards) if total is None else max(0, _to_int(total, len(cards)))
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": len(cards), "total": total}

    def _summary(self, title, type_name, vid, rec_names, desc):
        host = self.siteUrl.replace("https://", "").replace("http://", "")
        lines = [
            "🦋 蝴蝶影视官方交流群：@tvshare23",
            "当前主站：" + host,
            "━" * 28,
        ]
        if desc:
            lines.append(desc)
        else:
            lines.append("片名：" + title)
            if type_name:
                lines.append("分类：" + type_name)
            lines.append("编号：" + str(vid))
            if rec_names:
                lines.append("相关推荐：" + "、".join(rec_names[:6]))
        return "\n".join(lines)

    def _clean_ep_name(self, name):
        return _clean_text(name).replace("$", " ").replace("#", " ").strip()

    def _movie_card(self, m):
        cid = str(m.get("id", "") or "").strip().lower()
        if not cid or cid.isdigit():
            return None
        title = m.get("title") or cid.upper()
        raw_pic = m.get("localImg") or m.get("img") or ""
        pic = self._direct_pic(self._static_url(raw_pic)) if raw_pic else _placeholder_url(title, 640, 430, False)
        dur_raw = m.get("videoLength") if m.get("videoLength") is not None else m.get("durationSeconds")
        dur_str = format_seconds(dur_raw)
        remarks = format_remarks("蝴蝶影视", dur_str) if dur_str else "蝴蝶影视"
        return {
            "vod_id": cid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": 1.49},
        }

    def homeContent(self, filter):
        classes = [
            {"type_name": "🔥 最近更新", "type_id": "api@@latest"},
            {"type_name": "📈 热门影片", "type_id": "api@@hot"},
            {"type_name": "✨ 新片上市", "type_id": "api@@new-releases"},
            {"type_name": "🔞 无码影片", "type_id": "api@@uncensored"},
            {"type_name": "🈵 有码影片", "type_id": "api@@censored"},
            {"type_name": "🔤 字幕专区", "type_id": "api@@subtitle"},
            {"type_name": "💎 4K 超高清", "type_id": "api@@4k"},
            {"type_name": "📂 类型大全", "type_id": "folder@@genres"},
            {"type_name": "📂 演员大全", "type_id": "folder@@stars"},
            {"type_name": "📂 片商大全", "type_id": "folder@@studios"},
            {"type_name": "📂 番号系列", "type_id": "folder@@codes"},
        ]
        result = {"class": classes}
        if filter:
            video_filters = [
                {
                    "key": "sortBy",
                    "name": "排序",
                    "value": [
                        {"n": "最新", "v": "latest"},
                        {"n": "最热", "v": "popular"},
                        {"n": "评分", "v": "rating"},
                        {"n": "时长", "v": "duration"},
                    ],
                },
                {
                    "key": "subtitles",
                    "name": "字幕",
                    "value": [{"n": "全部", "v": ""}, {"n": "中文字幕", "v": "true"}],
                },
                {
                    "key": "resolution",
                    "name": "画质",
                    "value": [{"n": "全部", "v": ""}, {"n": "4K超高清", "v": "4k"}],
                },
            ]
            folder_sort_filters = [
                {
                    "key": "sort",
                    "name": "排序",
                    "value": [
                        {"n": "最热", "v": "popular"},
                        {"n": "名称", "v": "name"},
                        {"n": "数量", "v": "movies"},
                    ],
                }
            ]
            result["filters"] = {
                "api@@latest": video_filters,
                "api@@hot": video_filters,
                "api@@new-releases": video_filters,
                "api@@uncensored": video_filters,
                "api@@censored": video_filters,
                "api@@subtitle": video_filters,
                "api@@4k": video_filters,
                "folder@@genres": folder_sort_filters,
                "folder@@studios": folder_sort_filters,
                "folder@@codes": folder_sort_filters,
                "folder@@stars": [
                    {
                        "key": "gender",
                        "name": "性别",
                        "value": [{"n": "女优", "v": "2"}, {"n": "男优", "v": "1"}],
                    },
                    {
                        "key": "sort",
                        "name": "排序",
                        "value": [
                            {"n": "最热", "v": "popular"},
                            {"n": "最新", "v": "latest"},
                            {"n": "数量", "v": "movies"},
                            {"n": "名称", "v": "name"},
                        ],
                    },
                ],
            }
        return result

    def homeVideoContent(self):
        try:
            res = self._api_json("/api/movies?category=latest&sortBy=latest&limit=20&page=1&locale=zh")
        except Exception:
            return {"list": []}
        movies = (res.get("data") or {}).get("movies") or []
        return {"list": [c for c in (self._movie_card(m) for m in movies) if c]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, _to_int(pg, 1))
        extend = extend or {}
        tid_text = str(tid or "")
        if tid_text.startswith("folder@@"):
            f_type = tid_text.replace("folder@@", "", 1)
            if f_type == "stars":
                return self._folder_stars(page, extend)
            if f_type == "genres":
                return self._folder_items(page, extend, "genres", "genre")
            if f_type == "studios":
                return self._folder_items(page, extend, "studios", "studio")
            if f_type == "codes":
                return self._folder_items(page, extend, "codes", "code")
            return self._page_result([], page, 40, 1, 0)
        if tid_text.startswith("subfolder@@"):
            return self._subfolder(page, tid_text)
        return self._category_movies(page, tid_text, extend)

    def _folder_stars(self, page, extend):
        gender = str(extend.get("gender", "2") or "")
        sort_type = str(extend.get("sort", "popular") or "popular")
        params = {"page": str(page), "limit": "24", "sort": sort_type, "locale": "zh"}
        if gender:
            params["gender"] = gender
        try:
            res = self._api_json("/api/stars?" + urllib.parse.urlencode(params))
        except Exception:
            return self._page_result([], page, 24, 1, 0)
        data_obj = res.get("data") or {}
        stars = data_obj.get("stars") or []
        total, total_pages = self._pagination(data_obj)
        v_list = []
        for s in stars:
            s_id = str(s.get("id", "") or "").strip()
            base_name = s.get("name") or s.get("originalName") or s.get("nameJp") or ""
            if not base_name:
                continue
            count = s.get("movieCount") or s.get("movie_count") or ""
            display_name = "%s (%s部)" % (base_name, count) if count else base_name
            remarks = "蝴蝶影视 · %s部" % count if count else "蝴蝶影视"
            raw_avatar = s.get("localAvatar") or s.get("avatar") or s.get("localImg") or s.get("img") or ""
            avatar = self._direct_pic(self._static_url(raw_avatar)) if raw_avatar else _placeholder_url(base_name, 300, 300, False)
            sub_id = "subfolder@@star@@%s@@sortBy=popular@@subtitles=@@resolution=@@name=%s" % (
                s_id, urllib.parse.quote(base_name)
            )
            v_list.append({
                "vod_id": sub_id,
                "vod_name": display_name,
                "vod_pic": avatar,
                "vod_remarks": remarks,
                "vod_tag": "folder",
                "style": {"type": "oval", "ratio": 1.0},
            })
        return self._page_result(v_list, page, 24, total_pages, total)

    def _folder_items(self, page, extend, kind, sub_type):
        sort_type = str(extend.get("sort", "popular") or "popular")
        params = {"page": str(page), "limit": "100", "sort": sort_type, "locale": "zh-CN"}
        try:
            res = self._api_json("/api/" + kind + "?" + urllib.parse.urlencode(params))
        except Exception:
            return self._page_result([], page, 100, 1, 0)
        data_obj = res.get("data") or {}
        items = data_obj.get(kind) or []
        total, total_pages = self._pagination(data_obj)
        v_list = []
        for item in items:
            if kind == "codes":
                code = str(item.get("code") or item.get("name", "")).strip().upper()
                item_id, name = code, code
            else:
                item_id = str(item.get("id", "") or "")
                name = item.get("name") or item.get("originalName", "") or ""
            if not name:
                continue
            count = item.get("movieCount") or item.get("movie_count") or ""
            remarks = ("蝴蝶影视 · %s部" % count) if count else "蝴蝶影视"
            sub_id = "subfolder@@%s@@%s@@sortBy=latest@@subtitles=@@resolution=@@name=%s" % (
                sub_type, item_id, urllib.parse.quote(name)
            )
            v_list.append({
                "vod_id": sub_id,
                "vod_name": name,
                "vod_pic": _placeholder_url(name, 640, 360, False),
                "vod_remarks": remarks,
                "vod_tag": "folder",
                "style": {"type": "rect", "ratio": 1.78},
            })
        return self._page_result(v_list, page, 100, total_pages, total)

    def _subfolder(self, page, tid_text):
        parts = tid_text.split("@@")
        if len(parts) < 3:
            return self._page_result([], page, 40, 1, 0)
        sub_type, target_id = parts[1], parts[2]
        p_dict = {
            "sortBy": "popular" if sub_type == "star" else "latest",
            "subtitles": "",
            "resolution": "",
            "name": target_id,
        }
        for p in parts[3:]:
            if "=" in p:
                k, v = p.split("=", 1)
                p_dict[k] = urllib.parse.unquote(v)
        curr_sort = p_dict.get("sortBy", "latest")
        curr_sub = p_dict.get("subtitles", "")
        curr_res = p_dict.get("resolution", "")
        sub_name = p_dict.get("name", target_id)
        route_map = {"star": "/api/stars/", "genre": "/api/genres/", "studio": "/api/studios/", "code": "/api/codes/"}
        prefix = route_map.get(sub_type)
        if not prefix:
            return self._page_result([], page, 40, 1, 0)
        params = {"page": str(page), "limit": "40", "sortBy": curr_sort, "locale": "zh"}
        if curr_sub == "true":
            params["sub"] = "1"
        if curr_res == "4k":
            params["4k"] = "1"
        try:
            res = self._api_json(prefix + urllib.parse.quote(target_id, safe="") + "?" + urllib.parse.urlencode(params))
        except Exception:
            return self._page_result([], page, 40, 1, 0)
        data_obj = res.get("data") or {}
        movies = data_obj.get("movies") or []
        total, total_pages = self._pagination(data_obj)
        v_list = []
        if page == 1:
            sort_next_map = {
                "popular": ("latest", "最热", "最新"),
                "latest": ("duration", "最新", "时长"),
                "duration": ("popular", "时长", "最热"),
            }
            next_sort, cur_s_n, next_s_n = sort_next_map.get(curr_sort, ("popular", curr_sort, "最热"))
            v_list.append({
                "vod_id": "subfolder@@%s@@%s@@sortBy=%s@@subtitles=%s@@resolution=%s@@name=%s" % (
                    sub_type, target_id, next_sort, curr_sub, curr_res, urllib.parse.quote(sub_name)
                ),
                "vod_name": "🔀 排序: " + cur_s_n + " (点击切换)",
                "vod_pic": _placeholder_url("排序:" + cur_s_n, 640, 430, True),
                "vod_remarks": "切至 " + next_s_n,
                "vod_tag": "folder",
                "style": {"type": "rect", "ratio": 1.49},
            })
            next_sub = "" if curr_sub == "true" else "true"
            cur_sub_n = "中文字幕" if curr_sub == "true" else "全部版本"
            next_sub_n = "全部版本" if curr_sub == "true" else "中文字幕"
            v_list.append({
                "vod_id": "subfolder@@%s@@%s@@sortBy=%s@@subtitles=%s@@resolution=%s@@name=%s" % (
                    sub_type, target_id, curr_sort, next_sub, curr_res, urllib.parse.quote(sub_name)
                ),
                "vod_name": "🔤 字幕: " + cur_sub_n,
                "vod_pic": _placeholder_url(cur_sub_n, 640, 430, True),
                "vod_remarks": "切至 " + next_sub_n,
                "vod_tag": "folder",
                "style": {"type": "rect", "ratio": 1.49},
            })
            next_res = "" if curr_res == "4k" else "4k"
            cur_res_n = "4K超清" if curr_res == "4k" else "全部画质"
            next_res_n = "全部画质" if curr_res == "4k" else "4K超清"
            v_list.append({
                "vod_id": "subfolder@@%s@@%s@@sortBy=%s@@subtitles=%s@@resolution=%s@@name=%s" % (
                    sub_type, target_id, curr_sort, curr_sub, next_res, urllib.parse.quote(sub_name)
                ),
                "vod_name": "💎 画质: " + cur_res_n,
                "vod_pic": _placeholder_url(cur_res_n, 640, 430, True),
                "vod_remarks": "切至 " + next_res_n,
                "vod_tag": "folder",
                "style": {"type": "rect", "ratio": 1.49},
            })
        for m in movies:
            card = self._movie_card(m)
            if card:
                v_list.append(card)
        if not movies:
            total, total_pages = 0, 1
        return self._page_result(v_list, page, 40, total_pages, total)

    def _category_movies(self, page, tid_text, extend):
        cat = tid_text.replace("api@@", "", 1) if tid_text.startswith("api@@") else "latest"
        sort_val = str(extend.get("sortBy", "latest") or "latest")
        params = {"category": cat, "sortBy": sort_val, "limit": "40", "page": str(page), "locale": "zh"}
        if extend.get("subtitles") == "true":
            params["sub"] = "1"
        if extend.get("resolution") == "4k":
            params["4k"] = "1"
        try:
            res = self._api_json("/api/movies?" + urllib.parse.urlencode(params))
        except Exception:
            return self._page_result([], page, 40, 1, 0)
        data_obj = res.get("data") or {}
        movies = data_obj.get("movies") or []
        total, total_pages = self._pagination(data_obj)
        return self._page_result([c for c in (self._movie_card(m) for m in movies) if c], page, 40, total_pages, total)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        id_list = list(ids) if isinstance(ids, (list, tuple)) else [str(ids)]
        if len(id_list) == 1 and str(id_list[0] or "").startswith("subfolder@@"):
            return self.categoryContent(str(id_list[0]), 1, None, None)
        merged = []
        for vid in id_list:
            res = self._detail(vid)
            if res.get("list"):
                merged.extend(res["list"])
        return {"list": merged}

    def _detail(self, video_id):
        code = str(video_id or "").strip().lower()
        if not code:
            return {"list": []}
        try:
            res = self._api_json("/api/movies/" + urllib.parse.quote(code, safe=""))
        except Exception:
            return {"list": []}
        data = res.get("data") or {}
        if not data or not data.get("id"):
            return {"list": []}
        title = _clean_text(data.get("title")) or code.upper()
        raw_pic = data.get("localImg") or data.get("img") or ""
        pic = self._direct_pic(self._static_url(raw_pic)) if raw_pic else _placeholder_url(title, 640, 430, False)
        stars = data.get("stars") or []
        actor_names = [_clean_text(s.get("name")) for s in stars if _clean_text(s.get("name"))]
        actor_str = (", ".join(actor_names) + " " + self.brandActor) if actor_names else self.brandActor
        genres = data.get("genres") or []
        genre_names = [_clean_text(g.get("name")) for g in genres if _clean_text(g.get("name"))]
        type_str = " / ".join(genre_names) if genre_names else "情色"
        dur_raw = data.get("videoLength") if data.get("videoLength") is not None else data.get("durationSeconds")
        dur_str = format_seconds(dur_raw)
        remarks = format_remarks("蝴蝶影视", dur_str) if dur_str else "蝴蝶影视"
        desc = _clean_text(data.get("description") or data.get("plot") or "")
        related = data.get("relatedMovies") or []
        rec_names = [_clean_text(r.get("title")) for r in related if _clean_text(r.get("title"))]

        rank_map = {"raw_1080p": 4, "raw_720p": 3, "raw_480p": 2, "raw_240p": 1}
        label_map = {"raw_1080p": "正片 1080P", "raw_720p": "高清 720P", "raw_480p": "标清 480P", "raw_240p": "流畅 240P"}
        ranked = []
        for vs in (data.get("videoSources") or []):
            s_url = vs.get("url", "")
            if not s_url:
                continue
            s_type = str(vs.get("type", "") or "")
            ranked.append((rank_map.get(s_type, 0), _to_int(vs.get("priority", 0), 0), s_type, s_url))
        ranked.sort(reverse=True)

        episodes = ["%s$%s" % (self._clean_ep_name(label_map.get(st, st or "默认线路")), su) for _, _, st, su in ranked]
        if not episodes:
            if data.get("localM3u8Path4k"):
                episodes.append("超清 4K$" + self._static_url(data.get("localM3u8Path4k")))
            if data.get("localM3u8Path"):
                episodes.append("高清 1080P$" + self._static_url(data.get("localM3u8Path")))
            if data.get("localM3u8PathUc"):
                episodes.append("无码专线$" + self._static_url(data.get("localM3u8PathUc")))
        if data.get("previewVideoUrl"):
            episodes.append("精彩预告$" + self._static_url(data.get("previewVideoUrl")))
        for rec in related:
            rec_id = str(rec.get("id", "") or "").strip().lower()
            rec_name = self._clean_ep_name(rec.get("title"))
            if rec_id and rec_name:
                episodes.append("%s/zh/videos/%s@@@%s" % (self.siteUrl, rec_id, rec_name))
        if not episodes:
            return {"list": []}

        vod = {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": pic,
            "type_name": type_str,
            "vod_year": str(data.get("date", "") or "")[:4],
            "vod_area": "日本",
            "vod_remarks": remarks,
            "vod_actor": actor_str,
            "vod_director": self.brandDirector,
            "vod_content": self._summary(title, type_str, code.upper(), rec_names, desc),
            "vod_play_from": "蝴蝶专线",
            "vod_play_url": "#".join(episodes),
        }
        return {"list": [vod]}

    def _direct_play(self, url, headers):
        if not url:
            return {"parse": 0, "url": ""}
        result = {"parse": 0, "url": url, "header": headers}
        if ".m3u8" in urllib.parse.urlparse(url).path.lower():
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/zh",
            "Origin": self.siteUrl,
        }
        if not raw:
            return {"parse": 0, "url": ""}
        if "@@@" in raw:
            movie_id = _movie_id_from_url(raw.split("@@@", 1)[0].strip())
            if not movie_id:
                return {"parse": 0, "url": ""}
            detail = self._detail(movie_id)
            if not detail.get("list"):
                return {"parse": 0, "url": ""}
            first = detail["list"][0].get("vod_play_url", "").split("#", 1)[0]
            direct = first.split("$", 1)[1] if "$" in first else first
            return self._direct_play(direct, headers)
        if raw.startswith("http"):
            return self._direct_play(raw, headers)
        detail = self._detail(raw.lower())
        if not detail.get("list"):
            return {"parse": 0, "url": ""}
        first = detail["list"][0].get("vod_play_url", "").split("#", 1)[0]
        direct = first.split("$", 1)[1] if "$" in first else first
        return self._direct_play(direct, headers)

    def searchContent(self, key, quick, pg="1"):
        page = max(1, _to_int(pg, 1))
        params = {"q": str(key or "").strip(), "sortBy": "latest", "limit": "40", "page": str(page), "locale": "zh"}
        try:
            res = self._api_json("/api/search?" + urllib.parse.urlencode(params))
        except Exception:
            return self._page_result([], page, 40, 1, 0)
        data_obj = res.get("data") or {}
        movies = data_obj.get("movies") or []
        total, total_pages = self._pagination(data_obj)
        return self._page_result([c for c in (self._movie_card(m) for m in movies) if c], page, 40, total_pages, total)
