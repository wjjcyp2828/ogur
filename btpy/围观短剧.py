# 围观短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02） - requests.Session 原生修正版
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
import urllib.parse
import zlib
from urllib.parse import urlsplit
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
SERIES_PAGE_SIZE = 10


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "%s | %s" % (brand, clean_meta) if clean_meta else brand


_EC_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
_EC_A = _EC_P - 3
_EC_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
_EC_G = (
    0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
    0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5,
)
_EC_SPKI_PREFIX = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d030107034200")


def _ec_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _EC_P == 0:
        return None
    if p1 == p2:
        m = (3 * x1 * x1 + _EC_A) * pow(2 * y1, _EC_P - 2, _EC_P) % _EC_P
    else:
        m = (y2 - y1) * pow((x2 - x1) % _EC_P, _EC_P - 2, _EC_P) % _EC_P
    x3 = (m * m - x1 - x2) % _EC_P
    return (x3, (m * (x1 - x3) - y1) % _EC_P)


def _ec_mul(k, pt):
    result, addend = None, pt
    while k:
        if k & 1:
            result = _ec_add(result, addend)
        addend = _ec_add(addend, addend)
        k >>= 1
    return result


def _der_tlv(buf, off):
    b = buf[off + 1]
    if b < 0x80:
        return buf[off], off + 2, off + 2 + b
    n = b & 0x7f
    ln = 0
    for i in range(n):
        ln = (ln << 8) | buf[off + 2 + i]
    start = off + 2 + n
    return buf[off], start, start + ln


def _rsa_encrypt_b64(spki_der, msg):
    _t, s, _e = _der_tlv(spki_der, 0)
    _t2, _as, ae = _der_tlv(spki_der, s)
    _t3, bs, be = _der_tlv(spki_der, ae)
    pkcs1 = spki_der[bs + 1:be]
    _t4, s2, _e2 = _der_tlv(pkcs1, 0)
    _t5, ns, ne = _der_tlv(pkcs1, s2)
    _t6, es, ee = _der_tlv(pkcs1, ne)
    n_bytes = pkcs1[ns:ne].lstrip(b"\x00")
    e_bytes = pkcs1[es:ee].lstrip(b"\x00")
    n = int.from_bytes(n_bytes, "big")
    e = int.from_bytes(e_bytes, "big")
    k = len(n_bytes)
    if len(msg) > k - 11:
        raise ValueError("rsa message too long")
    ps = bytearray()
    while len(ps) < k - len(msg) - 3:
        b = os.urandom(1)[0]
        if b != 0:
            ps.append(b)
    em = b"\x00\x02" + bytes(ps) + b"\x00" + msg
    return base64.b64encode(pow(int.from_bytes(em, "big"), e, n).to_bytes(k, "big")).decode("utf-8")


class Spider(BaseSpider):
    UA_APP = "okhttp/4.12.0"
    UA_PLAY = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"
    RSA_PUB_B64 = (
        "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEArzgQcG8qE8izInIKx1lia2Qmx1tzzsdAB49oPtar2DXg8MHO/qC8vyx26JQgBHTEY2FS1FbAOd+yZpo0qq2CFqxE5Vqsj2yq/6iouDxnmMuFoaiZkyeyobeXn8nCVyqMnztSotF248lEHgaJh0q2EHZIPxHBp1uCXEoLe7qTTs4eUpJD7K0z492SNzQjsNdoZOlCkKfusRf3iXP1tn0yP8j3fkLd8hjI2ZeUA33/MgyI4qDcpUil+4q2aUxcZWEcxm16SS9A5DWmp6XociqRHikCDBaF45zpfDz3ry1/6k7ntYHRMq3YmWxsIoat0HxW0S89JAJYSuBcCoNI7uIkRwIDAQAB"
    )
    STATIC_TAGS = [
        "逆袭", "都市", "家庭", "古装", "复仇", "正能量", "爱情", "穿越", "重生", "甜宠",
        "奇幻", "虐恋", "乡村", "职场", "悬疑", "年代", "异能", "总裁", "修仙", "战神",
        "萌宝", "神豪", "宫廷", "喜剧", "青春", "科幻", "神医", "武侠", "赘婿",
    ]
    STATIC_AUDIENCES = ["男频", "女频"]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "围观短剧"
        self.siteUrl = "https://api.drama.9ddm.com"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.ua = self.UA_APP
        self.options = {}
        self.device_id = os.urandom(8).hex()
        self.rsa_b64 = self.RSA_PUB_B64
        self.rsa_refreshed = False
        self.sess = None
        self._session = requests.Session()
        self._session.headers.update({"Connection": "keep-alive"})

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
        self.sess = None
        try:
            self._session.close()
        except Exception:
            pass
        return None

    def _url(self, path):
        return self.siteUrl + "/" + str(path).lstrip("/")

    def _pic(self, url):
        u = str(url or "").strip()
        if not re.match(r"^https?://[^\s]+$", u):
            return ""
        return "%s@Referer=%s@User-Agent=%s" % (
            u,
            urllib.parse.quote(self.siteUrl + "/", safe=""),
            urllib.parse.quote(self.UA_APP, safe=""),
        )

    def _decode_body(self, raw, enc):
        data = bytes(raw or b"")
        encoding = str(enc or "").lower()
        if data.startswith(b"\x1f\x8b"):
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        elif "deflate" in encoding and data.lstrip()[:1] not in (b"{", b"["):
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return data.decode("utf-8", errors="ignore")

    def _raw(self, method, url, headers, data_bytes):
        h = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate",
        }
        h.update(headers or {})
        try:
            if method == "GET":
                resp = self._session.get(
                    url,
                    headers=h,
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
            else:
                body = bytes(data_bytes) if data_bytes else b""
                h["Content-Length"] = str(len(body))
                resp = self._session.post(
                    url,
                    headers=h,
                    data=body,
                    timeout=TIMEOUT_MS / 1000.0,
                    verify=False,
                )
        except Exception as e:
            return 0, str(e)
        code = int(resp.status_code or 0)
        enc = str((resp.headers or {}).get("Content-Encoding") or "")
        text = self._decode_body(resp.content, enc)
        if not 200 <= code < 300:
            return code, text
        return code, text

    def _refresh_rsa(self):
        if self.rsa_refreshed:
            return
        self.rsa_refreshed = True
        code, text = self._raw(
            "POST",
            self._url("drama/config/indexV2"),
            {
                "User-Agent": self.UA_APP,
                "Content-Type": "application/json; charset=utf-8",
                "X-Requested-With": "XMLHttpRequest",
            },
            b"{}",
        )
        if code != 200:
            return
        try:
            j = json.loads(text)
        except Exception:
            return
        cs = ((j.get("data") or {}).get("cs")) if isinstance(j, dict) else None
        if isinstance(cs, str) and len(cs) > 100 and cs != self.RSA_PUB_B64:
            self.rsa_b64 = cs

    def _create_session_once(self, rsa_b64):
        d = int.from_bytes(os.urandom(32), "big") or 1
        if d >= _EC_N:
            d -= _EC_N
        x, y = _ec_mul(d, _EC_G)
        spki = _EC_SPKI_PREFIX + b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
        enc = _rsa_encrypt_b64(base64.b64decode(rsa_b64), base64.b64encode(spki))
        qs = urllib.parse.urlencode({
            "encryptedClientPublicKey": enc,
            "nonce": os.urandom(16).hex(),
            "timestamp": str(int(time.time() * 0x3e8)),
            "deviceId": self.device_id,
            "deviceName": "Pixel 8",
            "osType": "1",
        })
        code, text = self._raw(
            "POST",
            self._url("drama/session/create") + "?" + qs,
            {
                "User-Agent": self.UA_APP,
                "Content-Type": "application/json; charset=utf-8",
                "X-Requested-With": "XMLHttpRequest",
            },
            b"",
        )
        if code < 200 or code >= 300:
            raise ValueError("weiguan session http %s: %s" % (code, text[:120]))
        try:
            j = json.loads(text)
        except Exception:
            raise ValueError("weiguan session bad json")
        data = (j.get("data") or {}) if isinstance(j, dict) else {}
        sid, srv = data.get("sessionId"), data.get("serverEphemeralPublicKey")
        if not sid or not srv:
            raise ValueError("weiguan session rejected %s" % (j.get("code") if isinstance(j, dict) else None))
        der = base64.b64decode(str(srv))
        tail = der[-65:]
        if len(tail) < 65 or tail[0] != 4:
            raise ValueError("weiguan server key invalid")
        sx, sy = int.from_bytes(tail[1:33], "big"), int.from_bytes(tail[33:65], "big")
        shared = _ec_mul(d, (sx, sy))
        if shared is None:
            raise ValueError("weiguan ecdh failed")
        return {
            "sid": str(sid),
            "key": base64.b64encode(shared[0].to_bytes(32, "big")).decode("utf-8"),
            "exp": time.time() + 20 * 60,
        }

    def _create_session(self):
        self._refresh_rsa()
        try:
            self.sess = self._create_session_once(self.rsa_b64)
        except Exception:
            if self.rsa_b64 != self.RSA_PUB_B64:
                self.rsa_b64 = self.RSA_PUB_B64
                self.sess = self._create_session_once(self.rsa_b64)
            else:
                raise
        return self.sess

    def _session_auth(self, force):
        if not force and self.sess and self.sess.get("exp", 0) > time.time():
            return self.sess
        return self._create_session()

    def _api(self, method, path, query=None, body_obj=None):
        for attempt in range(2):
            sess = self._session_auth(attempt > 0)
            params = {}
            for src in (query, body_obj):
                if src:
                    for k, v in src.items():
                        if v is not None:
                            params[k] = str(v)
            ts = str(int(time.time() * 0X3E8))
            nonce = os.urandom(16).hex()
            pstr = "".join(k + params[k] for k in sorted(params))
            sign = hmac.new(sess["key"].encode("utf-8"), (pstr + ts + nonce).encode("utf-8"), hashlib.sha256).hexdigest()
            headers = {
                "X-Session-Id": sess["sid"],
                "X-Sign": sign,
                "X-Timestamp": ts,
                "X-Nonce": nonce,
                "User-Agent": self.UA_APP,
                "X-Requested-With": "XMLHttpRequest",
            }
            url = self._url(path) + ("?" + urllib.parse.urlencode(query) if query else "")
            data_bytes = None
            if method == "POST":
                headers["Content-Type"] = "application/json; charset=utf-8"
                data_bytes = json.dumps(body_obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") if body_obj is not None else b""
            code, text = self._raw(method, url, headers, data_bytes)
            if code == 403 and attempt == 0:
                self.sess = None
                continue
            if code < 200 or code >= 300:
                raise ValueError("weiguan http %s: %s" % (code, text[:120]))
            if not text.strip():
                raise ValueError("weiguan empty response")
            try:
                parsed = json.loads(text)
            except Exception:
                raise ValueError("weiguan bad json")
            return parsed if isinstance(parsed, dict) else {}
        raise ValueError("weiguan request failed")

    def _clean(self, value):
        text = re.sub(r"<[^>]+>", "", str(value if value is not None else ""))
        for old, new in (("&nbsp;", " "), ("&#39;", "'"), ("&amp;", "&"), ("&quot;", '"'), ("&lt;", "<"), ("&gt;", ">")):
            text = text.replace(old, new)
        return re.sub(r"\s+", " ", text).strip()

    def _banned(self, text):
        return ("导演" in text) or ("解析汇聚" in text) or bool(re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text))

    def _clean_desc(self, value):
        kept = [self._clean(ln) for ln in re.split(r"[\r\n]+", str(value or "")) if self._clean(ln) and not self._banned(self._clean(ln))]
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if text in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介", "") or self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        return re.sub(r"\s+", " ", self._clean(value).replace("导演", "导·演")).strip()

    def _structured_body(self, parts):
        clean_parts = [self._summary_field(p) for p in parts if self._summary_field(p)]
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            kept = [p for p in clean_parts if not self._banned(p)]
            clean_parts = clean_parts[:-1] if len(kept) == len(clean_parts) else kept
        return ""

    def _brand_block(self):
        return ["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: %s" % self.siteUrl, "━" * 28]

    def _vo_item(self, vo):
        if not isinstance(vo, dict) or not vo.get("oneId"):
            return None
        one_id = str(vo["oneId"])
        parts = []
        if vo.get("channelName"):
            parts.append(str(vo["channelName"]))
        try:
            n = int(vo.get("episodeCount") or 0)
        except Exception:
            n = 0
        if n > 0:
            parts.append("全%s集" % n)
        poster = str(vo.get("vertPoster") or vo.get("horzPoster") or "")
        return {
            "vod_id": one_id,
            "vod_name": str(vo.get("title") or one_id),
            "vod_pic": self._pic(poster),
            "vod_remarks": format_remarks(self.brandName, " · ".join(parts)),
            "style": {"type": "rect", "ratio": 0.56},
        }

    def _vo_items(self, lst):
        out, seen = [], set()
        for vo in (lst if isinstance(lst, list) else []):
            item = self._vo_item(vo)
            if item and item["vod_id"] not in seen:
                seen.add(item["vod_id"])
                out.append(item)
        return out

    def homeContent(self, filter):
        classes = [
            {"type_id": "rec", "type_name": "推荐"}, {"type_id": "lib", "type_name": "片库"},
            {"type_id": "type0", "type_name": "真人剧"}, {"type_id": "type1", "type_name": "AI剧"},
            {"type_id": "rank1", "type_name": "热播榜"}, {"type_id": "rank2", "type_name": "飙升榜"},
            {"type_id": "rank3", "type_name": "新剧榜"}, {"type_id": "rank4", "type_name": "好剧榜"},
            {"type_id": "rank5", "type_name": "好看榜"}, {"type_id": "new", "type_name": "新剧"},
            {"type_id": "series", "type_name": "系列剧"},
        ]
        result = {"class": classes}
        if filter:
            aud = [{"n": "全部", "v": ""}] + [{"n": a, "v": a} for a in self.STATIC_AUDIENCES]
            sub = [{"n": "全部", "v": ""}] + [{"n": t, "v": t} for t in self.STATIC_TAGS[:29]]
            result["filters"] = {
                "lib": [
                    {"key": "audience", "name": "频道", "init": "", "value": aud},
                    {"key": "subject", "name": "题材", "init": "", "value": sub},
                ]
            }
        return result

    def homeVideoContent(self):
        try:
            r = self._api("POST", "drama/home/tab", body_obj={"page": 1, "pageSize": PAGE_SIZE})
            return {"list": self._vo_items(r.get("recommendDramaList"))}
        except Exception as e:
            return {"list": [], "msg": str(e)}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page, msg=""):
        res = {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if msg:
            res["msg"] = msg
        return res

    def _result(self, items, page, total=0, pagecount=None):
        if not items:
            return self._empty(page)
        pc = page + 1 if pagecount is None else max(page, pagecount)
        return {"list": items, "page": page, "pagecount": pc, "limit": PAGE_SIZE, "total": total}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "rec")
        ext = extend if isinstance(extend, dict) else {}
        total, pagecount = 0, None
        try:
            if cid == "lib":
                r = self._api("POST", "drama/home/searchV2", body_obj={
                    "searchWord": "", "audience": str(ext.get("audience") or ""),
                    "subject": str(ext.get("subject") or ""), "shortPlayType": "",
                    "order": "", "episodeCount": "", "page": page, "pageSize": PAGE_SIZE, "userId": "",
                })
                items = self._vo_items(r.get("data"))
            elif cid in ("type0", "type1"):
                r = self._api("POST", "drama/home/recommend/category", query={"clientInfo": self.device_id}, body_obj={
                    "page": page, "pageSize": PAGE_SIZE, "deviceId": self.device_id,
                    "userId": "", "categoryType": 0 if cid == "type0" else 1,
                })
                if r.get("code") != 200:
                    raise ValueError("weiguan rejected %s" % r.get("code"))
                items = self._vo_items(r.get("recommendDramaList"))
            elif cid.startswith("rank"):
                rt = int(cid[4:]) if cid[4:].isdigit() else 1
                r = self._api("GET", "drama/rank/list", query={"rankType": rt, "page": page, "pageSize": PAGE_SIZE})
                items = self._vo_items(r.get("data"))
            elif cid == "new":
                r = self._api("POST", "drama/pl/new/recommend/list", body_obj={"page": page, "pageSize": PAGE_SIZE})
                data = r.get("data") if isinstance(r.get("data"), dict) else {}
                items = self._vo_items(data.get("newRecommendList"))
                count = int(data.get("count") or 0) if str(data.get("count") or "").isdigit() else 0
                if count > 0:
                    total, pagecount = count, -(-count // PAGE_SIZE)
                else:
                    pagecount = page + 1 if data.get("hasMore") else page
            elif cid == "series":
                r = self._api("POST", "drama/seriesDramaPage", body_obj={
                    "deviceId": self.device_id, "userId": "", "page": page, "pageSize": SERIES_PAGE_SIZE,
                })
                data = r.get("data") if isinstance(r.get("data"), dict) else {}
                flat = [season for s in (data.get("list") or []) if isinstance(s, dict) for season in (s.get("seasons") or [])]
                items = self._vo_items(flat)
                stotal = int(data.get("total") or 0) if str(data.get("total") or "").isdigit() else 0
                if stotal > 0:
                    total, pagecount = stotal, -(-stotal // SERIES_PAGE_SIZE)
            else:
                r = self._api("POST", "drama/home/tab", body_obj={"page": page, "pageSize": PAGE_SIZE})
                items = self._vo_items(r.get("recommendDramaList"))
        except Exception as e:
            return self._empty(page, str(e))
        return self._result(items, page, total, pagecount)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        try:
            r = self._api("POST", "drama/home/searchV2", body_obj={"searchWord": keyword, "page": page, "pageSize": PAGE_SIZE})
        except Exception as e:
            return self._empty(page, str(e))
        return self._result(self._vo_items(r.get("data")), page)

    def _fetch_episodes(self, one_id, page, page_size):
        r = self._api("GET", "drama/home/shortVideoDetail", query={"oneId": one_id, "page": page, "pageSize": page_size, "userId": 0})
        if r.get("code") != 200:
            raise ValueError("weiguan rejected %s" % r.get("code"))
        return r

    def _episode_url(self, ep):
        if not isinstance(ep, dict):
            return ""
        try:
            if int(ep.get("payStatus") or 0) != 0:
                return ""
        except Exception:
            return ""
        raw = ep.get("playSetting")
        if not isinstance(raw, str) or not raw:
            return ""
        try:
            ps = json.loads(raw)
        except Exception:
            return ""
        return str(ps.get("super") or ps.get("high") or ps.get("normal") or "") if isinstance(ps, dict) else ""

    def _detail(self, video_id):
        one_id = str(video_id or "")
        if not one_id:
            raise ValueError("empty video id")
        first = self._fetch_episodes(one_id, 1, 100)
        total = int(first.get("totalEpisodeCount") or 0) if str(first.get("totalEpisodeCount") or "").isdigit() else 0
        raw_eps = list(first.get("data") or [])
        page = 1
        while total > 0 and len(raw_eps) < total and page < 30:
            page += 1
            try:
                r = self._fetch_episodes(one_id, page, 100)
            except Exception:
                break
            lst = r.get("data") if isinstance(r.get("data"), list) else []
            if not lst:
                break
            raw_eps.extend(lst)
        raw_eps.sort(key=lambda ep: int((ep or {}).get("playOrder") or 0) if str((ep or {}).get("playOrder") or "").isdigit() else 0)
        parts = []
        for ep in raw_eps:
            if not isinstance(ep, dict):
                continue
            order = int(ep.get("playOrder") or 0) if str(ep.get("playOrder") or "").isdigit() else 0
            if order and self._episode_url(ep):
                parts.append("第%s集$%s" % (order, json.dumps({"oneId": one_id, "ep": order}, separators=(",", ":"))))
        if not parts:
            raise ValueError("未找到该视频或暂无可播放线路")
        meta = ("全%s集" % total) if (total > 0 and len(parts) >= total) else (("更新至%s集" % len(parts)) if total > 0 else "")
        title = str(first.get("title") or one_id)
        poster = str(first.get("vertPoster") or "")
        lines = self._brand_block()
        body = self._clean_desc(first.get("description") or "") or self._structured_body([
            "标题：%s" % title, "分类：短剧", "片源：%s" % self.lineName, "编号：%s" % one_id,
        ])
        if body:
            lines.append(body)
        vod = {
            "vod_id": one_id,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_content": "\n".join(lines),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(parts),
            "type_name": "短剧",
        }
        year_match = re.search(r"\d{4}", str(first.get("publishDate") or ""))
        if year_match:
            vod["vod_year"] = year_match.group(0)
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
        one_id, ep_order = "", 0
        try:
            parsed = json.loads(str(id or ""))
            if isinstance(parsed, dict):
                one_id = str(parsed.get("oneId") or "")
                ep_order = int(parsed.get("ep") or 0)
        except Exception:
            pass
        if not one_id or not ep_order:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        page_size = 50
        page = max(1, -(-ep_order // page_size))
        try:
            r = self._fetch_episodes(one_id, page, page_size)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放请求失败，请稍后重试"}
        target = next((ep for ep in (r.get("data") or []) if isinstance(ep, dict) and int(ep.get("playOrder") or 0) == ep_order), None)
        if target is None:
            return {"parse": 0, "url": "", "msg": "未找到该集播放地址"}
        url = self._episode_url(target)
        if not url:
            return {"parse": 0, "url": "", "msg": "该集暂无可播放地址"}
        result = {"parse": 0, "url": url, "header": {"User-Agent": self.UA_PLAY}}
        if not urlsplit(url).path.lower().endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

