# 官方聚合 標準版爬虫（requests.Session()）
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
from html import unescape
from urllib.parse import quote, unquote, urljoin, urlparse
import requests
from lxml import etree

from base.spider import Spider

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
TIMEOUT_S = 8.0
PAGE_SIZE = 30
ENTRY_ORIGIN = "https://aibox.eu.org"
RELAY_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PREFIX_TTL = 600
HEALTH_TTL = 1800
LINE_ORDER = ["aibox", "789", "wsyzy"]

CATEGORIES = [
    ["iqiyi_tv", "爱奇艺·电视剧"], ["iqiyi_movie", "爱奇艺·电影"], ["iqiyi_variety", "爱奇艺·综艺"],
    ["iqiyi_anime", "爱奇艺·动漫"], ["iqiyi_docu", "爱奇艺·纪录片"], ["iqiyi_short", "爱奇艺·短剧"],
    ["qq_tv", "腾讯·电视剧"], ["qq_movie", "腾讯·电影"], ["qq_variety", "腾讯·综艺"],
    ["qq_anime", "腾讯·动漫"], ["qq_docu", "腾讯·纪录片"],
    ["youku_tv", "优酷·电视剧"], ["youku_movie", "优酷·电影"], ["youku_variety", "优酷·综艺"],
    ["youku_anime", "优酷·动漫"], ["youku_docu", "优酷·纪录片"],
    ["mgtv_variety", "芒果·综艺"], ["mgtv_tv", "芒果·电视剧"], ["mgtv_movie", "芒果·电影"],
    ["bili_anime", "B站·番剧"], ["bili_guochuang", "B站·国创"], ["bili_tv", "B站·电视剧"],
    ["bili_movie", "B站·电影"], ["bili_docu", "B站·纪录片"], ["bili_variety", "B站·综艺"],
]
IQIYI_CHANNELS = {"iqiyi_tv": "2", "iqiyi_movie": "1", "iqiyi_variety": "6", "iqiyi_anime": "4", "iqiyi_docu": "3", "iqiyi_short": "35"}
MGTV_CHANNELS = {"mgtv_variety": "1", "mgtv_tv": "2", "mgtv_movie": "3"}
BILI_TYPES = {"bili_anime": "1", "bili_guochuang": "4", "bili_tv": "5", "bili_movie": "2", "bili_docu": "3", "bili_variety": "7"}
QQ_CHANNELS = {"qq_tv": "100113", "qq_movie": "100173", "qq_variety": "100109", "qq_anime": "100119", "qq_docu": "100105"}
YOUKU_SLUGS = {"youku_tv": "webtv", "youku_movie": "webmovie", "youku_variety": "webvariety", "youku_anime": "webcomic", "youku_docu": "webdocumentary"}
QQ_OPTIONS = {
    "qq_tv": [
        ["sort", "排序", [["最热", "75"], ["最新上架", "79"], ["高分好评", "85"]]],
        ["itype", "类型", [["类型", "-1"], ["爱情", "1"], ["都市", "2"], ["青春", "3"], ["奇幻", "4"], ["武侠", "5"], ["古装", "6"], ["科幻", "7"], ["悬疑", "14"], ["喜剧", "13"]]],
        ["ipay", "资费", [["资费", "-1"], ["免费", "1"], ["限免", "2"], ["会员", "3"]]],
        ["iarea", "地区", [["地区", "-1"], ["内地", "0"], ["中国香港", "14"], ["中国台湾", "4"], ["美国", "8"], ["韩国", "5"], ["日本", "10"]]],
        ["iyear", "年份", [["年份", "-1"], ["2026", "2026"], ["2025", "2025"], ["2024", "2"], ["2023", "3"], ["2022", "4"], ["2021", "5"]]],
    ],
    "qq_movie": [
        ["sort", "排序", [["最热", "75"], ["最新", "83"], ["高分好评", "81"]]],
        ["itype", "类型", [["类型", "-1"], ["动作", "4"], ["喜剧", "3"], ["爱情", "5"], ["科幻", "12"], ["犯罪", "6"], ["恐怖", "11"], ["悬疑", "10"]]],
        ["ipay", "免费/VIP", [["资费", "-1"], ["免费", "1"], ["会员", "8"], ["付费", "4"], ["限免", "3300"]]],
        ["iyear", "年份", [["年份", "-1"], ["2026", "2026"], ["2025", "2025"], ["2024", "2024"], ["2023", "2023"], ["2022", "2022"]]],
    ],
}


def _b64url(raw):
    return base64.b64encode(raw).decode("ascii").replace("+", "-").replace("/", "_").rstrip("=")


def _b64_decode_text(value):
    text = str(value or "").strip().replace("-", "+").replace("_", "/")
    pad = len(text) % 4
    if pad:
        text += "=" * (4 - pad)
    return base64.b64decode(text).decode("utf-8", "ignore")


def _hkdf_sha256(ikm, salt, info, length):
    prk = hmac.new(salt or bytes(32), ikm, hashlib.sha256).digest()
    out = block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


_P256_P = int("ffffffff00000001000000000000000000000000ffffffffffffffffffffffff", 16)
_P256_A = _P256_P - 3
_P256_B = int("5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b", 16)
_P256_GX = int("6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296", 16)
_P256_GY = int("4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5", 16)
_P256_N = int("ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551", 16)


def _p256_jac_double(p):
    x, y, z = p
    if z == 0 or y == 0:
        return (0, 1, 0)
    y2 = y * y % _P256_P
    s = 4 * x * y2 % _P256_P
    z2 = z * z % _P256_P
    m = 3 * (x - z2) * (x + z2) % _P256_P
    x3 = (m * m - 2 * s) % _P256_P
    y3 = (m * (s - x3) - 8 * y2 * y2) % _P256_P
    return (x3, y3, 2 * y * z % _P256_P)


def _p256_jac_add(p1, p2):
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    if z1 == 0:
        return p2
    if z2 == 0:
        return p1
    z1z1, z2z2 = z1 * z1 % _P256_P, z2 * z2 % _P256_P
    u1, u2 = x1 * z2z2 % _P256_P, x2 * z1z1 % _P256_P
    s1, s2 = y1 * z2 % _P256_P * z2z2 % _P256_P, y2 * z1 % _P256_P * z1z1 % _P256_P
    if u1 == u2:
        return (0, 1, 0) if s1 != s2 else _p256_jac_double(p1)
    h, r = (u2 - u1) % _P256_P, (s2 - s1) % _P256_P
    h2 = h * h % _P256_P
    h3 = h * h2 % _P256_P
    x3 = (r * r - h3 - 2 * u1 * h2) % _P256_P
    y3 = (r * (u1 * h2 - x3) - s1 * h3) % _P256_P
    return (x3, y3, h * z1 % _P256_P * z2 % _P256_P)


def _p256_mul(scalar, point):
    res, addend, val = (0, 1, 0), (point[0], point[1], 1), scalar
    while val:
        if val & 1:
            res = _p256_jac_add(res, addend)
        addend = _p256_jac_double(addend)
        val >>= 1
    if res[2] == 0:
        return None
    z_inv = pow(res[2], -1, _P256_P)
    z_inv2 = z_inv * z_inv % _P256_P
    return (res[0] * z_inv2 % _P256_P, res[1] * z_inv2 % _P256_P * z_inv % _P256_P)


def _gen_keypair():
    while True:
        priv = int.from_bytes(os.urandom(32), "big") % _P256_N
        if priv:
            break
    pt = _p256_mul(priv, (_P256_GX, _P256_GY))
    return (priv, pt, b"\x04" + pt[0].to_bytes(32, "big") + pt[1].to_bytes(32, "big"))


def _derive_shared(keypair, server_public):
    raw = bytes(server_public)
    if len(raw) != 65 or raw[0] != 4:
        raise ValueError("bad public key")
    pt = _p256_mul(keypair[0], (int.from_bytes(raw[1:33], "big"), int.from_bytes(raw[33:65], "big")))
    if pt is None:
        raise ValueError("shared secret failed")
    return pt[0].to_bytes(32, "big")


def _gf_mul(a, b):
    res = 0
    while b:
        if b & 1:
            res ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else (a << 1) & 0xFF
        b >>= 1
    return res


def _build_sbox():
    table = []
    for v in range(256):
        inv = 0
        if v:
            inv, base, exp = 1, v, 254
            while exp:
                if exp & 1:
                    inv = _gf_mul(inv, base)
                base = _gf_mul(base, base)
                exp >>= 1
        mixed = rot = inv
        for _ in range(4):
            rot = ((rot << 1) | (rot >> 7)) & 0xFF
            mixed ^= rot
        table.append(mixed ^ 0x63)
    return table


_SBOX = _build_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54, 108, 216, 171, 77]


def _aes_expand_key(key):
    words = [list(key[i:i + 4]) for i in range(0, len(key), 4)]
    nk = len(key) // 4
    total = 4 * (nk + 7)
    for i in range(len(words), total):
        temp = list(words[i - 1])
        if i % nk == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // nk - 1], _SBOX[temp[2]], _SBOX[temp[3]], _SBOX[temp[0]]]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        words.append([words[i - nk][p] ^ temp[p] for p in range(4)])
    return words


def _aes_encrypt_block(words, block):
    state = [block[i] ^ words[i // 4][i % 4] for i in range(16)]
    rounds = len(words) // 4 - 1
    for r in range(1, rounds + 1):
        state = [_SBOX[b] for b in state]
        state = [state[(row + 4 * ((col + row) % 4)) % 16] for col in range(4) for row in range(4)]
        if r < rounds:
            mixed = [0] * 16
            for col in range(4):
                b = 4 * col
                a0, a1, a2, a3 = state[b], state[b + 1], state[b + 2], state[b + 3]
                mixed[b] = _gf_mul(a0, 2) ^ _gf_mul(a1, 3) ^ a2 ^ a3
                mixed[b + 1] = a0 ^ _gf_mul(a1, 2) ^ _gf_mul(a2, 3) ^ a3
                mixed[b + 2] = a0 ^ a1 ^ _gf_mul(a2, 2) ^ _gf_mul(a3, 3)
                mixed[b + 3] = _gf_mul(a0, 3) ^ a1 ^ a2 ^ _gf_mul(a3, 2)
            state = mixed
        state = [state[i] ^ words[4 * r + i // 4][i % 4] for i in range(16)]
    return bytes(state)


def _ghash_mul(x, y):
    res, val = 0, y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            res ^= val
        val = (val >> 1) ^ 0xE1000000000000000000000000000000 if (val & 1) else (val >> 1)
    return res


def _pad16(data):
    rest = len(data) % 16
    return data + bytes(16 - rest) if rest else data


def _aes_gcm_decrypt(key, iv, aad, cipher_and_tag):
    if len(cipher_and_tag) < 16:
        raise ValueError("ciphertext too short")
    cipher, tag = cipher_and_tag[:-16], cipher_and_tag[-16:]
    words = _aes_expand_key(key)
    hkey = int.from_bytes(_aes_encrypt_block(words, bytes(16)), "big")
    if len(iv) == 12:
        c0 = iv + b"\x00\x00\x00\x01"
    else:
        padded = _pad16(iv)
        acc = 0
        for i in range(0, len(padded), 16):
            acc = _ghash_mul(acc ^ int.from_bytes(padded[i:i + 16], "big"), hkey)
        acc = _ghash_mul(acc ^ (len(iv) * 8), hkey)
        c0 = acc.to_bytes(16, "big")
    acc = 0
    for chunk in (_pad16(aad), _pad16(cipher)):
        for i in range(0, len(chunk), 16):
            acc = _ghash_mul(acc ^ int.from_bytes(chunk[i:i + 16], "big"), hkey)
    acc = _ghash_mul(acc ^ int.from_bytes((len(aad) * 8).to_bytes(8, "big") + (len(cipher) * 8).to_bytes(8, "big"), "big"), hkey)
    expected = bytes(acc.to_bytes(16, "big")[i] ^ _aes_encrypt_block(words, c0)[i] for i in range(16))
    if not hmac.compare_digest(expected, tag):
        raise ValueError("gcm tag mismatch")
    plain = bytearray()
    ctr = int.from_bytes(c0, "big")
    for i in range(0, len(cipher), 16):
        ctr = (ctr & ~0xFFFFFFFF) | ((ctr + 1) & 0xFFFFFFFF)
        stream = _aes_encrypt_block(words, ctr.to_bytes(16, "big"))
        chunk = cipher[i:i + 16]
        plain.extend(chunk[p] ^ stream[p] for p in range(len(chunk)))
    return bytes(plain)


def _clean(value):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", str(value or "")))).strip()


def _clean_name(value):
    return re.sub(r"\s+", " ", _clean(value).replace("$", " ").replace("#", " ")).strip()


def _https_url(url):
    text = str(url or "").strip()
    if text.startswith("//"):
        text = "https:" + text
    if text.startswith("http://"):
        text = "https://" + text[7:]
    return text


def _make_id(platform, page_url, title, poster):
    return "@@".join([platform, quote(str(page_url or ""), safe=""), quote(str(title or ""), safe=""), quote(str(poster or ""), safe="")])


def _parse_id(video_id):
    parts = str(video_id or "").split("@@")
    if len(parts) < 2:
        return None
    url = unquote(parts[1] or "")
    if not url.startswith("http"):
        return None
    return {
        "platform": parts[0],
        "url": url,
        "title": unquote(parts[2]) if len(parts) > 2 else "",
        "poster": unquote(parts[3]) if len(parts) > 3 else "",
    }


def _platform_name(platform):
    return {"iqiyi": "爱奇艺", "mgtv": "芒果TV", "bili": "B站", "youku": "优酷", "migu": "咪咕", "qq": "腾讯视频"}.get(platform) or "官方站"


def _play_lines(platform):
    lines = [("aibox", "官方线"), ("789", "789备线"), ("wsyzy", "云库备线")]
    return lines[1:] if platform == "mgtv" else lines


def _via_for_flag(flag, platform):
    for via, name in _play_lines(platform):
        if flag in (name, via):
            return via
    return "auto"


def _episode_value(ep_url, title, ep_index, ep_name):
    return "@@".join([quote(ep_url, safe=""), quote(title or "", safe=""), str(ep_index or 1), quote(ep_name or "", safe="")])


def _card(platform, page_url, title, poster, remarks):
    pic = _https_url(poster)
    if pic:
        pic = "%s@Referer=%s&User-Agent=%s" % (pic, quote(ENTRY_ORIGIN + "/", safe=""), quote(UA, safe=""))
    return {
        "vod_id": _make_id(platform, page_url, title, poster),
        "vod_name": _clean(title),
        "vod_pic": pic,
        "vod_remarks": _clean(remarks),
        "style": {"type": "rect", "ratio": 0.75},
    }


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = ENTRY_ORIGIN
        self.token = ""
        self.options = {}
        self.youku_cache = {}
        self._local_store = {}

    def init(self, extend=""):
        self.options = {}
        self.siteUrl = ENTRY_ORIGIN
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.siteUrl = text.rstrip("/")
            else:
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        self.options = parsed
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.siteUrl = host
        self.token = str(self.options.get("token") or "").strip()
        return None

    def isVideoFormat(self, url):
        return str(url or "").split("?")[0].lower().endswith((".m3u8", ".mp4", ".mpd", ".mkv", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.youku_cache = {}
        try:
            self.session.close()
        except Exception:
            pass
        return None

    def _headers(self, accept):
        h = {"User-Agent": UA, "Accept": accept, "Accept-Language": "zh-CN,zh;q=0.9"}
        if self.token:
            h["Authorization"] = self.token
        return h

    def _request(self, url, accept, method="GET", body=None, extra=None, timeout_s=TIMEOUT_S):
        headers = self._headers(accept)
        if extra:
            headers.update(extra)
        if method == "POST":
            resp = self.session.post(url, headers=headers, json=body if isinstance(body, (dict, list)) else None, data=body if not isinstance(body, (dict, list)) else None, timeout=timeout_s)
        else:
            resp = self.session.get(url, headers=headers, timeout=timeout_s)
        return resp

    def _fetch_json(self, url, method="GET", body=None, extra=None):
        resp = self._request(url, "application/json,text/plain,*/*", method, body, extra)
        if resp.status_code < 200 or resp.status_code >= 300:
            raise RuntimeError(f"请求失败 HTTP {resp.status_code}")
        data = resp.json()
        if not isinstance(data, dict):
            raise RuntimeError("响应不是 JSON: " + url)
        return data

    def _fetch_text(self, url):
        resp = self._request(url, "text/html,application/xhtml+xml,*/*")
        if resp.status_code < 200 or resp.status_code >= 300:
            raise RuntimeError(f"请求失败 HTTP {resp.status_code}")
        return resp.text or ""

    def _page_num(self, pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    def _page_result(self, items, page, raw_count, has_next, exact=0):
        if exact and exact > 0:
            return {"list": items, "page": page, "pagecount": max(1, -(-exact // PAGE_SIZE)), "limit": PAGE_SIZE, "total": exact}
        if not items:
            return {"list": [], "page": page, "pagecount": page if raw_count else 1, "limit": PAGE_SIZE, "total": 0}
        pagecount = page + 1 if (has_next or (has_next is None and raw_count >= PAGE_SIZE)) else page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": len(items)}

    def _iqiyi_category(self, channel_id, page):
        url = f"https://pcw-api.iqiyi.com/search/recommend/list?channel_id={channel_id}&data_type=1&mode=24&page_id={page}&ret_num=30"
        data = self._fetch_json(url)
        if data.get("code") != "A00000":
            raise RuntimeError(f"爱奇艺目录接口异常: {data.get('code') or '无业务码'}")
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            play_url = _https_url(row.get("playUrl") or "")
            title = _clean(row.get("name") or row.get("title") or "")
            if not play_url or not title:
                continue
            remarks = "爱奇艺"
            if row.get("latestOrder") and row.get("videoCount"):
                remarks += f" · 更新至{row.get('latestOrder')}/{row.get('videoCount')}集"
            elif row.get("focus"):
                remarks += " · " + _clean(row.get("focus"))
            items.append(_card("iqiyi", play_url, title, row.get("imageUrl") or "", remarks))
        return self._page_result(items, page, len(rows), int(payload.get("has_next") or 0) == 1)

    def _mgtv_category(self, channel_id, page):
        url = f"https://pianku.api.mgtv.com/rider/list/pcweb/v3?allowedRC=1&platform=pcweb&channelId={channel_id}&pn={page}&pc=30&hudong=1&_support=10000000"
        data = self._fetch_json(url)
        if int(data.get("code") or 0) != 200:
            raise RuntimeError(f"芒果目录接口异常: {data.get('code') or '无业务码'}")
        payload = data.get("data") or {}
        rows = payload.get("hitDocs") or []
        items = []
        for row in rows:
            row = row or {}
            if not row.get("clipId") or not row.get("playPartId"):
                continue
            play_url = f"https://www.mgtv.com/b/{row.get('clipId')}/{row.get('playPartId')}.html"
            title = _clean(row.get("title") or "")
            if not title:
                continue
            remarks = "芒果TV" + (f" · {_clean(row.get('updateInfo'))}" if row.get("updateInfo") else "")
            items.append(_card("mgtv", play_url, title, row.get("img") or row.get("imgUrlH") or "", remarks))
        return self._page_result(items, page, len(rows), bool(payload.get("hasMore")))

    def _bili_category(self, season_type, page):
        url = f"https://api.bilibili.com/pgc/season/index/result?season_type={season_type}&page={page}&pagesize=30&order=3&sort=0&st=1&type=1"
        data = self._fetch_json(url)
        if int(data.get("code", -1)) != 0:
            raise RuntimeError(f"B站目录接口异常: {data.get('message') or '无业务码'}")
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            link = _https_url(row.get("link") or "").split("?")[0]
            title = _clean(row.get("title") or "")
            if not link or not title:
                continue
            remarks = "B站" + (f" · {_clean(row.get('index_show'))}" if row.get("index_show") else "")
            items.append(_card("bili", link, title, row.get("cover") or "", remarks))
        return self._page_result(items, page, len(rows), int(payload.get("has_next") or 0) == 1, int(payload.get("total") or 0))

    def _qq_category(self, channel_id, page, extend):
        pairs = []
        seen_sort = False
        if isinstance(extend, dict):
            for key, raw in extend.items():
                value = str("" if raw is None else raw).strip()
                if value and re.match(r"^[A-Za-z0-9_]+$", str(key)) and re.match(r"^-?[A-Za-z0-9_]+$", value):
                    seen_sort = seen_sort or (key == "sort")
                    pairs.append(f"{key}={value}")
        if not seen_sort:
            pairs.insert(0, "sort=75")
        body = {
            "page_params": {"channel_id": channel_id, "filter_params": "&".join(pairs), "page_type": "operation", "page_id": "channel_list"},
            "page_context": {"_ds_cli_6970df954e7a9803_poster_offset": str((page - 1) * PAGE_SIZE), "_ds_cli_6970df954e7a9803_poster_size": str(PAGE_SIZE)},
        }
        url = "https://pbaccess.video.qq.com/trpc.multi_vector_layout.mvl_controller.MVLPageHTTPService/getMVLPage?&vversion_platform=2"
        data = self._fetch_json(url, "POST", body, {"Referer": "https://v.qq.com/", "Origin": "https://v.qq.com"})
        if int(data.get("ret", -1)) != 0 or not data.get("data"):
            raise RuntimeError(f"腾讯目录接口异常: {data.get('msg') or '无业务码'}")
        payload = data.get("data") or {}
        rows = [row for entry in ((payload.get("modules") or {}).get("normal") or {}).get("cards") or [] for row in (((entry or {}).get("children_list") or {}).get("poster_card") or {}).get("cards") or []]
        items = []
        for row in rows:
            row = row or {}
            params = row.get("params") or {}
            cid = _clean(params.get("cid") or row.get("id") or "")
            title = _clean(params.get("title") or "")
            if not cid or not title:
                continue
            first_vid = _clean(params.get("first_vid_in_set") or "")
            play_url = f"https://v.qq.com/x/cover/{cid}/{first_vid}.html" if first_vid else f"https://v.qq.com/x/cover/{cid}.html"
            note = _clean(params.get("timelong") or params.get("third_title") or "")
            items.append(_card("qq", play_url, title, params.get("new_pic_vt") or params.get("new_pic_hz") or "", "腾讯视频" + (f" · {note}" if note else "")))
        return self._page_result(items, page, len(rows), bool(payload.get("has_next_page")))

    def _collect_youku_cards(self, node, out):
        if isinstance(node, list):
            for child in node:
                self._collect_youku_cards(child, out)
        elif isinstance(node, dict):
            preview = node.get("previewInfo")
            if isinstance(preview, dict) and preview.get("videoId") and node.get("title"):
                out.append(node)
            for v in node.values():
                self._collect_youku_cards(v, out)

    def _youku_category(self, slug, page):
        cached = self.youku_cache.get(slug)
        if cached and time.time() - cached.get("at", 0) < 600:
            items = cached.get("list") or []
        else:
            html_text = self._fetch_text("https://www.youku.com/ku/" + slug)
            root = etree.HTML(html_text) if html_text else None
            script_text = next(("".join(s.itertext()) for s in (root.xpath("//script") if root is not None else []) if "window.__INITIAL_DATA__" in "".join(s.itertext())), "")
            if not script_text:
                raise RuntimeError("优酷目录页结构异常")
            idx = script_text.find("=", script_text.find("window.__INITIAL_DATA__")) + 1
            data = json.loads(script_text[idx:].strip().rstrip(";").replace("undefined", "null"))
            rows, items, seen = [], [], set()
            self._collect_youku_cards(data, rows)
            for row in rows:
                val = str(row.get("action_value") or "")
                mark_text = _clean((row.get("mark") or {}).get("text") or "")
                if not val or val in seen or mark_text in ("广告", "预告"):
                    continue
                act = row.get("action_type")
                play_url = f"https://www.youku.com/show_page/id_z{val}.html" if act == "JUMP_TO_SHOW" else (f"https://v.youku.com/v_show/id_{val}.html" if act == "JUMP_TO_VIDEO" else "")
                title = _clean(row.get("title") or "")
                if not play_url or not title:
                    continue
                seen.add(val)
                note = _clean(row.get("lbTexts") or mark_text or "")
                items.append(_card("youku", play_url, title, row.get("img") or row.get("hImg") or "", "优酷" + (f" · {note}" if note else "")))
            if not items:
                raise RuntimeError("优酷目录页未返回卡片")
            self.youku_cache[slug] = {"at": time.time(), "list": items}
        pagecount = max(1, -(-len(items) // PAGE_SIZE))
        return {"list": items[(page - 1) * PAGE_SIZE:page * PAGE_SIZE] if page <= pagecount else [], "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": len(items)}

    def homeContent(self, filter):
        result = {"class": [{"type_id": c[0], "type_name": c[1]} for c in CATEGORIES]}
        if filter:
            result["filters"] = {
                tid: [{"key": g[0], "name": g[1], "value": [{"n": o[0], "v": o[1]} for o in g[2]], "init": g[2][0][1] if g[2] else ""} for g in groups]
                for tid, groups in QQ_OPTIONS.items()
            }
        return result

    def homeVideoContent(self):
        return {"list": self._iqiyi_category("2", 1).get("list") or []}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "")
        if tid in IQIYI_CHANNELS:
            return self._iqiyi_category(IQIYI_CHANNELS[tid], page)
        if tid in MGTV_CHANNELS:
            return self._mgtv_category(MGTV_CHANNELS[tid], page)
        if tid in BILI_TYPES:
            return self._bili_category(BILI_TYPES[tid], page)
        if tid in QQ_CHANNELS:
            return self._qq_category(QQ_CHANNELS[tid], page, extend)
        if tid in YOUKU_SLUGS:
            return self._youku_category(YOUKU_SLUGS[tid], page)
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0, "msg": "未找到该分类"}

    def _get_prefix(self, force_refresh=False):
        cached = self._local_store.get("soplayer_prefix") or {}
        if not force_refresh and cached.get("prefix") and time.time() - cached.get("at", 0) < PREFIX_TTL:
            return cached["prefix"]
        resp = self.session.get(ENTRY_ORIGIN + "/?url=" + quote("https://v.qq.com/", safe=""), headers={"User-Agent": RELAY_UA}, timeout=TIMEOUT_S)
        m = re.search(r'<meta[^>]*name=["\']x-r2["\'][^>]*content=["\']([^"\']+)["\']', resp.text or "", re.I)
        if not m:
            raise RuntimeError("x-r2 meta not found")
        prefix = _b64_decode_text(m.group(1)).rstrip("/")
        if not prefix.startswith("https://"):
            raise RuntimeError("x-r2 prefix is not https")
        self._local_store["soplayer_prefix"] = {"prefix": prefix, "at": int(time.time())}
        return prefix

    def _soplayer_call(self, path, method="GET", body=None, extra_headers=None):
        prefix = self._get_prefix(False)
        kp = _gen_keypair()
        headers = {"Accept": "application/vnd.soplayer.v1;key=" + _b64url(kp[2]), "Origin": ENTRY_ORIGIN, "Referer": ENTRY_ORIGIN + "/", "User-Agent": RELAY_UA}
        if extra_headers:
            headers.update(extra_headers)
        resp = self.session.post(prefix + path, headers=headers, json=body, timeout=TIMEOUT_S) if method == "POST" else self.session.get(prefix + path, headers=headers, timeout=TIMEOUT_S)
        raw = resp.content or b""
        if len(raw) < 79:
            raise RuntimeError("upstream encrypted body too short")
        shared = _derive_shared(kp, raw[1:66])
        plain = _aes_gcm_decrypt(_hkdf_sha256(shared, b"", b"SoPlayer response v1", 32), raw[66:78], raw[0:78], raw[78:])
        if plain[:2] == b"\x1f\x8b":
            plain = gzip.decompress(plain)
        return resp.status_code, json.loads(plain.decode("utf-8", "ignore"))

    def _detail(self, video_id):
        parsed = _parse_id(video_id)
        if not parsed:
            raise ValueError("未找到该内容")
        title = parsed.get("title") or _platform_name(parsed.get("platform"))
        poster = parsed.get("poster") or ""
        page_url = parsed.get("url") or ""
        episodes = []
        try:
            code, data = self._soplayer_call("/public/episodes?url=" + quote(page_url, safe=""))
            if code == 200 and isinstance(data, dict):
                title = _clean(data.get("title")) or title
                poster = _https_url(data.get("poster_url")) or poster
                for i, row in enumerate(data.get("episodes") or []):
                    row = row or {}
                    ep_url = _https_url(row.get("url") or "")
                    if ep_url:
                        ep_name = _clean_name(row.get("label") or row.get("title") or f"第{i + 1}集") or f"第{i + 1}集"
                        episodes.append(ep_name + "$" + _episode_value(ep_url, title, len(episodes) + 1, ep_name))
        except Exception:
            pass
        if not episodes:
            episodes.append(_clean_name(title) + "$" + _episode_value(page_url, title, 1, _clean_name(title)))
        pic = _https_url(poster)
        if pic:
            pic = "%s@Referer=%s&User-Agent=%s" % (pic, quote(ENTRY_ORIGIN + "/", safe=""), quote(UA, safe=""))
        lines = _play_lines(parsed.get("platform"))
        vod = {
            "vod_id": video_id, "vod_name": title, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic,
            "type_name": _platform_name(parsed.get("platform")), "vod_remarks": _platform_name(parsed.get("platform")),
            "vod_content": "\n".join(["🦋 蝴蝶影视交流群: @tvshare23", "当前主站: " + self.siteUrl, "━" * 28, f"标题：{title}", f"编号：{page_url}"]),
            "vod_play_from": "$$$".join(name for _v, name in lines),
            "vod_play_url": "$$$".join("#".join(episodes) for _v, _name in lines),
            "style": {"type": "rect", "ratio": 0.75},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            return {"list": [item for vid in ids for item in self._detail(vid).get("list", [])]}
        except Exception as e:
            return {"list": [], "msg": str(e)}

    def searchContent(self, key, quick, pg="1"):
        keyword = _clean(key)
        page = self._page_num(pg)
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        merged, seen = [], set()
        for url, site in [
            (f"https://search.youku.com/api/search?keyword={quote(keyword, safe='')}&pg={page}", "youku"),
            (f"https://search.video.iqiyi.com/o?if=html5&key={quote(keyword, safe='')}&pageNum={page}&pageSize=20", "iqiyi"),
            (f"https://api.bilibili.com/x/web-interface/search/all/v2?keyword={quote(keyword, safe='')}&page={page}", "bili"),
        ]:
            try:
                data = self._fetch_json(url)
                if site == "youku":
                    for comp in data.get("pageComponentList") or []:
                        common = (comp or {}).get("commonData") or {}
                        purl = _https_url((((common.get("leftButtonDTO") or {}).get("action") or {}).get("value")) or "")
                        title = _clean(((common.get("titleDTO") or {}).get("displayName")) or "")
                        if purl and title and purl not in seen:
                            seen.add(purl)
                            merged.append(_card("youku", purl, title, ((common.get("posterDTO") or {}).get("vThumbUrl")) or "", _clean(common.get("sourceName") or "优酷")))
                elif site == "iqiyi":
                    for doc in ((data.get("data") or {}).get("docinfos") or []):
                        info = (doc or {}).get("albumDocInfo") or {}
                        if info.get("siteId") != "iqiyi":
                            continue
                        videos = info.get("videoinfos") or []
                        purl = _https_url((videos[0] or {}).get("itemLink") or "") if videos else ""
                        title = _clean(info.get("albumTitle") or "")
                        if purl and title and keyword in title and purl not in seen:
                            seen.add(purl)
                            merged.append(_card("iqiyi", purl, title, info.get("albumVImage") or info.get("albumHImage") or "", "爱奇艺"))
                else:
                    for grp in ((data.get("data") or {}).get("result") or []):
                        for row in (grp or {}).get("data") or []:
                            if grp.get("result_type") in ("media_bangumi", "media_ft") and row.get("season_id"):
                                purl = f"https://www.bilibili.com/bangumi/play/ss{row.get('season_id')}"
                                title = _clean(row.get("title") or "")
                            elif grp.get("result_type") == "video" and row.get("bvid"):
                                purl = f"https://www.bilibili.com/video/{row.get('bvid')}"
                                title = _clean(row.get("title") or "")
                            else:
                                continue
                            if title and keyword in title and purl not in seen:
                                seen.add(purl)
                                merged.append(_card("bili", purl, title, row.get("cover") or row.get("pic") or "", "B站"))
            except Exception:
                continue
        return {"list": merged, "page": page, "pagecount": page + 1 if len(merged) >= 20 else page, "limit": 20, "total": len(merged)}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id or "").split("@@")
        page_url = unquote(parts[0] if parts else "")
        if not page_url.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        try:
            code, data = self._soplayer_call("/public/resolve", "POST", {"page_url": page_url, "generation": 1, "line_id": 0, "reason": "initial"}, {"Content-Type": "application/json"})
            line = (data or {}).get("line") or {}
            if code == 200 and line.get("url"):
                return {"parse": 0, "url": line["url"], "header": {"User-Agent": RELAY_UA}}
        except Exception:
            pass
        return {"parse": 1, "url": page_url, "header": {"User-Agent": DESKTOP_UA}}

    def proxy(self, params):
        return [404, "text/plain", b"not found"]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}
