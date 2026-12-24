# 咕噜APP 標準版爬虫（requests.Session()）
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import zlib
import requests

from base.spider import Spider

_API_URL = "http://103.45.132.22:19987/app/bn/v2"
_FAKE_UA = "Dalvik/2.1.0 (Linux; U; Android 11; Pixel 4)"


def _gf_mul8(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return r


def _build_sboxes():
    sbox = []
    for x in range(256):
        inv = 0
        if x:
            inv, base, e = 1, x, 254
            while e:
                if e & 1:
                    inv = _gf_mul8(inv, base)
                base = _gf_mul8(base, base)
                e >>= 1
        s = inv
        for r in (1, 2, 3, 4):
            s ^= ((inv << r) | (inv >> (8 - r))) & 0xFF
        sbox.append((s ^ 0x63) & 0xFF)
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


_SBOX, _INV_SBOX = _build_sboxes()
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D)
_MUL2 = [_gf_mul8(x, 2) for x in range(256)]
_MUL3 = [_gf_mul8(x, 3) for x in range(256)]
_MUL9 = [_gf_mul8(x, 9) for x in range(256)]
_MUL11 = [_gf_mul8(x, 11) for x in range(256)]
_MUL13 = [_gf_mul8(x, 13) for x in range(256)]
_MUL14 = [_gf_mul8(x, 14) for x in range(256)]


def _aes_expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // nk - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return [[x for c in range(4) for x in w[4 * r + c]] for r in range(nr + 1)], nr


def _shift_rows(s):
    return [s[r + 4 * ((c + r) % 4)] for c in range(4) for r in range(4)]


def _inv_shift_rows(s):
    return [s[r + 4 * ((c - r) % 4)] for c in range(4) for r in range(4)]


def _mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
        out[4 * c:4 * c + 4] = [_MUL2[a0] ^ _MUL3[a1] ^ a2 ^ a3, a0 ^ _MUL2[a1] ^ _MUL3[a2] ^ a3, a0 ^ a1 ^ _MUL2[a2] ^ _MUL3[a3], _MUL3[a0] ^ a1 ^ a2 ^ _MUL2[a3]]
    return out


def _inv_mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
        out[4 * c:4 * c + 4] = [_MUL14[a0] ^ _MUL11[a1] ^ _MUL13[a2] ^ _MUL9[a3], _MUL9[a0] ^ _MUL14[a1] ^ _MUL11[a2] ^ _MUL13[a3], _MUL13[a0] ^ _MUL9[a1] ^ _MUL14[a2] ^ _MUL11[a3], _MUL11[a0] ^ _MUL13[a1] ^ _MUL9[a2] ^ _MUL14[a3]]
    return out


class _AesCipher(object):
    def __init__(self, key):
        self.rks, self.nr = _aes_expand_key(key)

    def encrypt_block(self, block):
        s = [block[i] ^ self.rks[0][i] for i in range(16)]
        for rnd in range(1, self.nr):
            s = [x ^ self.rks[rnd][i] for i, x in enumerate(_mix_columns(_shift_rows([_SBOX[b] for b in s])))]
        s = _shift_rows([_SBOX[b] for b in s])
        return bytes(s[i] ^ self.rks[self.nr][i] for i in range(16))

    def decrypt_block(self, block):
        s = [block[i] ^ self.rks[self.nr][i] for i in range(16)]
        for rnd in range(self.nr - 1, 0, -1):
            s = _inv_mix_columns([x ^ self.rks[rnd][i] for i, x in enumerate(_inv_shift_rows([_INV_SBOX[b] for b in s]))])
        s = _inv_shift_rows([_INV_SBOX[b] for b in s])
        return bytes(s[i] ^ self.rks[0][i] for i in range(16))


def _aes_cbc_encrypt(key, iv, data):
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    cipher, prev, out = _AesCipher(key), iv, bytearray()
    for i in range(0, len(data), 16):
        enc = cipher.encrypt_block(bytes(data[i + j] ^ prev[j] for j in range(16)))
        out.extend(enc)
        prev = enc
    return bytes(out)


def _aes_cbc_decrypt(key, iv, data):
    if not data or len(data) % 16:
        raise ValueError("bad cbc length")
    cipher, prev, out = _AesCipher(key), iv, bytearray()
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = cipher.decrypt_block(blk)
        out.extend(dec[j] ^ prev[j] for j in range(16))
        prev = blk
    pad = out[-1]
    if pad < 1 or pad > 16 or bytes(out[-pad:]) != bytes([pad]) * pad:
        raise ValueError("bad pkcs7 padding")
    return bytes(out[:-pad])


_GHASH_R = 0xE1000000000000000000000000000000


def _gf_mul128(x, y):
    z, v = 0, y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= v
        v = (v >> 1) ^ _GHASH_R if (v & 1) else (v >> 1)
    return z


def _ghash_tables(h_int):
    return [[_gf_mul128(n << (4 * (31 - pos)), h_int) for n in range(16)] for pos in range(32)]


def _ghash(tbl, data):
    y = 0
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        if len(blk) < 16:
            blk = blk + b"\x00" * (16 - len(blk))
        y ^= int.from_bytes(blk, "big")
        z = 0
        for pos in range(32):
            z ^= tbl[pos][(y >> (4 * (31 - pos))) & 0xF]
        y = z
    return y


def _gcm_crypt(cipher, j0, data):
    out, base, low = bytearray(), j0 - (j0 & 4294967295), j0 & 4294967295
    for idx, i in enumerate(range(0, len(data), 16), 1):
        ks = cipher.encrypt_block((base | ((low + idx) & 4294967295)).to_bytes(16, "big"))
        blk = data[i:i + 16]
        out.extend(blk[j] ^ ks[j] for j in range(len(blk)))
    return bytes(out)


def _aes_gcm_encrypt(key, nonce, data):
    cipher = _AesCipher(key)
    h_int = int.from_bytes(cipher.encrypt_block(b"\x00" * 16), "big")
    j0 = int.from_bytes(nonce + b"\x00\x00\x00\x01", "big")
    ct = _gcm_crypt(cipher, j0, data)
    len_blk = (0).to_bytes(8, "big") + (len(data) * 8).to_bytes(8, "big")
    s = _ghash(_ghash_tables(h_int), ct + b"\x00" * ((16 - len(ct) % 16) % 16) + len_blk)
    return ct + (s ^ int.from_bytes(cipher.encrypt_block(j0.to_bytes(16, "big")), "big")).to_bytes(16, "big")


def _aes_gcm_decrypt(key, nonce, data):
    if len(data) < 16:
        raise ValueError("gcm data too short")
    ct, tag = data[:-16], data[-16:]
    cipher = _AesCipher(key)
    h_int = int.from_bytes(cipher.encrypt_block(b"\x00" * 16), "big")
    j0 = int.from_bytes(nonce + b"\x00\x00\x00\x01", "big")
    len_blk = (0).to_bytes(8, "big") + (len(ct) * 8).to_bytes(8, "big")
    s = _ghash(_ghash_tables(h_int), ct + b"\x00" * ((16 - len(ct) % 16) % 16) + len_blk)
    if not hmac.compare_digest((s ^ int.from_bytes(cipher.encrypt_block(j0.to_bytes(16, "big")), "big")).to_bytes(16, "big"), tag):
        raise ValueError("gcm tag mismatch")
    return _gcm_crypt(cipher, j0, ct)


_EC_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_EC_A = _EC_P - 3
_EC_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_EC_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_EC_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def _ec_add(p1, p2):
    if p1 is None or p2 is None:
        return p2 or p1
    x1, y1, x2, y2 = p1[0], p1[1], p2[0], p2[1]
    if x1 == x2:
        if (y1 + y2) % _EC_P == 0:
            return None
        lam = (3 * x1 * x1 + _EC_A) * pow(2 * y1, _EC_P - 2, _EC_P) % _EC_P
    else:
        lam = (y2 - y1) * pow(x2 - x1, _EC_P - 2, _EC_P) % _EC_P
    x3 = (lam * lam - x1 - x2) % _EC_P
    return (x3, (lam * (x1 - x3) - y1) % _EC_P)


def _ec_mul(k, point):
    r, add = None, point
    while k:
        if k & 1:
            r = _ec_add(r, add)
        add = _ec_add(add, add)
        k >>= 1
    return r


def _norm32(v):
    b = v.to_bytes((v.bit_length() + 7) // 8, "big") if v else b""
    return b[-32:] if len(b) > 32 else (b"\x00" * (32 - len(b)) + b)


def _varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        out.append(b | 0x80 if v else b)
        if not v:
            return bytes(out)


def _pb_wvar(num, v): return _varint((num << 3) | 0) + _varint(v)
def _pb_wbytes(num, b): return _varint((num << 3) | 2) + _varint(len(b)) + b
def _pb_wstr(num, s): return _pb_wbytes(num, s.encode("utf-8"))


def _read_varint(buf, i):
    v = s = 0
    while True:
        if i >= len(buf) or s > 63:
            raise ValueError("malformed varint")
        b = buf[i]
        i += 1
        v |= (b & 0x7F) << s
        if not (b & 0x80):
            return v, i
        s += 7


def _pb_decode(buf):
    fields, i, n = [], 0, len(buf)
    while i < n:
        try:
            t, i = _read_varint(buf, i)
            num, wire = t >> 3, t & 7
            if num == 0:
                break
            if wire == 0:
                v, i = _read_varint(buf, i)
                fields.append((num, wire, v))
            elif wire == 2:
                ln, i = _read_varint(buf, i)
                if ln < 0 or ln > n - i:
                    break
                fields.append((num, wire, buf[i:i + ln]))
                i += ln
            elif wire == 1 and i + 8 <= n:
                fields.append((num, wire, buf[i:i + 8]))
                i += 8
            elif wire == 5 and i + 4 <= n:
                fields.append((num, wire, buf[i:i + 4]))
                i += 4
            else:
                break
        except (ValueError, IndexError):
            break
    return fields


def _pb_str(f): return f[2].decode("utf-8", errors="replace") if f[1] == 2 else (str(f[2]) if f[1] == 0 else "")
def _pb_bytes(f): return f[2] if f[1] == 2 else b""
def _pb_long(f): return f[2] if f[1] == 0 else 0


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return f"{brand} | {clean_meta}" if clean_meta else brand


_CLASSES = [("movie", "电影"), ("tv", "电视剧"), ("variety", "综艺"), ("anime", "动漫"), ("short", "短剧"), ("doc", "纪录片"), ("cn", "大陆剧"), ("hk", "港剧"), ("tw", "台剧"), ("us", "美剧"), ("kr", "韩剧"), ("jp", "日剧")]
_CAT_IDS = {"movie": 8, "tv": 9, "variety": 10, "anime": 11, "short": 12, "doc": 6, "cn": 34, "hk": 41, "tw": 42, "us": 35, "kr": 36, "jp": 38, "th": 39, "uk": 37, "ru": 45}
_PREFIX_NAMES = {"CO4K_": "咖啡4K", "rose_": "咖啡4K", "NBY-": "蚂蚁", "qsvip-": "熊出没", "qingshan-": "熊出没", "JP-": "旋风金牌", "xfy-": "新咕噜4K"}
_STATIC_TEMPLATES = {
    "咖啡4K": "https://co4k.1ljx.com:32010/api/?key=6db7285d-c228-4cee-918e-67a01ef7c3f8&url=",
    "蚂蚁": "https://api.nbyjson.top:7788/api/?key=8LJohkjTZHC2F9ct48&url=",
    "熊出没": "https://jf.hxx2023.cc/api?key=Uw5rZokFSAywqcLN&url=",
    "旋风金牌": "http://111.170.58.215:4470/api.php?id=",
    "咕噜金牌": "http://111.170.58.215:4470/api.php?id=",
    "新咕噜4K": "http://172.247.189.48:7788/dsxt/api.php?user=xt&key=969632c8da19b3ef8c56e5b51011d5e0&j=19227eae77225a30&url=",
    "咕噜4K": "http://172.247.189.48:7788/dsxt/api.php?user=xt&key=e1234a9df0358c6d78f20721a1b7b055&j=b8582063bca37121&url=",
}
_FLAG_NAMES = {"dyttm3u8": "电影天堂", "bfzym3u8": "暴风资源", "lzm3u8": "量子资源", "ffm3u8": "非凡资源", "qq": "腾讯视频", "qiyi": "爱奇艺", "youku": "优酷", "newxfyun": "咕噜4K", "xfyun": "咕噜4K二线", "CO4K": "咖啡4K超清", "jplink": "金牌极速", "rose": "玫瑰4K", "NBY": "蚂蚁资源", "qsvip": "旋风VIP", "qingshan": "青山资源"}
_VIDEO_EXTS = (".m3u8", ".mp4", ".flv", ".avi", ".mkv", ".ts", ".mov", ".rmvb", ".webm")
_MEDIA_SUFFIXES = _VIDEO_EXTS + (".mpd", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".wav")
_BANNED_RES = [re.compile(p) for p in (r"共\s*\d+\s*[集首部个篇]", r"已为您解析汇聚", r"解析汇聚", r"导演", r"━", r"[\r\n]")]


def _java_urlencode(s):
    out = []
    for b in s.encode("utf-8"):
        c = chr(b)
        out.append(c if ((0x30 <= b <= 0x39) or (0x41 <= b <= 0x5A) or (0x61 <= b <= 0x7A) or c in ".-*_") else ("+" if b == 0x20 else f"%{b:02X}"))
    return "".join(out)


def _m3u8_rewrite(url):
    if not url or ".m3u8" not in url:
        return url
    return re.sub(r"/720[pP]/", "/1080p/", re.sub(r"index_\d+k", "index_2000k", re.sub(r"/\d{3,4}k[bB]?/", "/2000k/", url)))


def _add_hls_format(result, url):
    path = str(url or "").split("?")[0].split("#")[0].lower()
    if not any(path.endswith(s) for s in _MEDIA_SUFFIXES):
        result["format"] = "hls"


class _GuluSession(object):
    def __init__(self, session, api_url, token=""):
        self.session = session
        self.api_url = api_url
        self.token = token
        self.client_id = secrets.token_hex(8)
        self.session_id = self.session_key = None
        self.booted = False
        self.templates = {}

    def _post_raw(self, data, headers):
        h = dict(headers)
        if self.token:
            h["Authorization"] = self.token
        resp = self.session.post(self.api_url, data=data, headers=h, timeout=8.0)
        return resp.status_code, resp.content or b""

    def handshake(self):
        try:
            priv = secrets.randbelow(_EC_N - 1) + 1
            pub_pt = _ec_mul(priv, _EC_G)
            pub65 = b"\x04" + _norm32(pub_pt[0]) + _norm32(pub_pt[1])
            hs_pb = _pb_wbytes(1, pub65) + _pb_wstr(2, "1.0.0") + _pb_wbytes(3, _pb_wvar(1, 1) + _pb_wvar(2, 1) + _pb_wvar(3, 1))
            hs_key_hex = secrets.token_hex(16)
            key, iv = hs_key_hex.encode("utf-8"), secrets.token_bytes(16)
            body = base64.b64encode(iv + _aes_cbc_encrypt(key, iv, zlib.compress(hs_pb, 5)))
            status, resp = self._post_raw(body, {"Content-Type": "application/x-protobuf", "User-Agent": _FAKE_UA, "X-Player-Page-Protection": "1", "X-Handshake-Key": hs_key_hex})
            if status != 200:
                return False
            raw = base64.b64decode(resp.decode("utf-8", errors="replace").strip())
            plain = zlib.decompress(_aes_cbc_decrypt(key, raw[:16], raw[16:]))
            sess_id, srv_pub = "", None
            for f in _pb_decode(plain):
                if f[0] == 1: sess_id = _pb_str(f)
                elif f[0] == 2: srv_pub = _pb_bytes(f)
            if not sess_id or not srv_pub or len(srv_pub) < 65:
                return False
            shared_pt = _ec_mul(priv, (int.from_bytes(srv_pub[1:33], "big"), int.from_bytes(srv_pub[33:65], "big")))
            if shared_pt is None:
                return False
            self.session_key = hmac.new(hmac.new(sess_id.encode("utf-8"), _norm32(shared_pt[0]), hashlib.sha256).digest(), b"v2-session\x01", hashlib.sha256).digest()[:32]
            self.session_id = sess_id
            return True
        except Exception:
            return False

    def boot(self):
        dev = _pb_wstr(1, "咕噜咕噜") + _pb_wstr(2, "2.3.0") + _pb_wstr(3, "com.jymqfh.xee") + _pb_wstr(4, self.client_id) + _pb_wstr(5, "230")
        fp = _pb_wstr(1, self.client_id) + _pb_wvar(2, 0) + _pb_wstr(3, "11") + _pb_wstr(4, "Pixel 4") + _pb_wstr(5, "google/redfin/redfin:11/RQ3A.211001.001") + _pb_wstr(6, "google") + _pb_wstr(7, "redfin") + _pb_wvar(8, 0) + _pb_wstr(9, "unknown") + _pb_wstr(10, "unknown") + _pb_wvar(11, 0) + _pb_wvar(12, 30)
        resp = self.call_api(1, 0, _pb_wstr(1, "v1") + _pb_wstr(2, "Android 11") + _pb_wstr(3, "gulu") + _pb_wbytes(4, dev) + _pb_wbytes(5, fp))
        self.booted = resp is not None
        if self.booted:
            self.templates = {}
            for f in _pb_decode(resp):
                if f[0] == 7 and f[1] == 2:
                    t_name = t_url = ""
                    for f2 in _pb_decode(_pb_bytes(f)):
                        if f2[0] == 2 and f2[1] == 2: t_name = _pb_str(f2)
                        elif f2[0] == 3 and f2[1] == 2: t_url = _pb_str(f2)
                    if t_name and t_url:
                        self.templates[t_name] = t_url
        return self.booted

    def ensure(self):
        if not self.booted and self.handshake():
            self.boot()

    def call_api(self, group, action, payload):
        return self.call_api_full(group, action, payload)["payload"]

    def call_api_full(self, group, action, payload):
        res = self._call_api_once(group, action, payload)
        if res["payload"] is not None or not res["transport"] or not self.booted:
            return res
        self.booted = False
        self.session_id = self.session_key = None
        if not (self.handshake() and self.boot()):
            return res
        return self._call_api_once(group, action, payload)

    def _call_api_once(self, group, action, payload):
        fail = {"payload": None, "code": None, "msg": "", "transport": True, "anomaly": False}
        if self.session_key is None:
            return fail
        try:
            ts = int(time.time() * 1000)
            inner = _pb_wvar(1, ts) + _pb_wvar(2, group) + _pb_wvar(3, action) + _pb_wstr(4, self.client_id) + _pb_wbytes(5, b"") + _pb_wbytes(6, payload) + _pb_wvar(7, ts)
            comp = zlib.compressobj(6, zlib.DEFLATED, -15)
            nonce = secrets.token_bytes(12)
            ct = _aes_gcm_encrypt(self.session_key, nonce, comp.compress(inner) + comp.flush())
            status, resp = self._post_raw(_pb_wvar(1, ts) + _pb_wbytes(2, nonce + ct), {"Content-Type": "application/x-protobuf", "User-Agent": _FAKE_UA, "X-Player-Page-Protection": "1", "X-Session-Id": self.session_id or ""})
            if status != 200:
                return fail
            blob = next((_pb_bytes(f) for f in _pb_decode(resp) if f[0] == 2 and f[1] == 2), None)
            if not blob or len(blob) < 28:
                return fail
            plain = zlib.decompressobj(-15).decompress(_aes_gcm_decrypt(self.session_key, blob[:12], blob[12:]))
            code = payload_out = None
            msg = ""
            for f in _pb_decode(plain):
                if f[0] == 2 and f[1] == 0: code = f[2]
                elif f[0] == 3 and f[1] == 2: msg = f[2].decode("utf-8", errors="replace")
                elif f[0] == 4 and f[1] == 2: payload_out = _pb_bytes(f)
            anomaly = payload_out is None and code in (None, 0)
            return {"payload": payload_out, "code": code, "msg": msg, "transport": anomaly, "anomaly": anomaly}
        except Exception:
            return fail


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.siteUrl = _API_URL
        self.siteName = "咕噜APP"
        self.token = ""
        self._session = _GuluSession(self.session, self.siteUrl)
        self.extend = ""

    def init(self, extend=""):
        self.extend = extend
        host = _API_URL
        token = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or host).strip() or host
            token = str(extend.get("token") or "").strip()
        elif isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("http"):
                host = s
            else:
                try:
                    d = json.loads(s)
                    if isinstance(d, dict):
                        host = str(d.get("host") or host).strip() or host
                        token = str(d.get("token") or "").strip()
                except Exception:
                    pass
        self.siteUrl = host
        self.token = token
        self._session = _GuluSession(self.session, self.siteUrl, self.token)
        return None

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

    def isVideoFormat(self, url):
        return bool(url) and any(ext in str(url).lower() for ext in _VIDEO_EXTS)

    def manualVideoCheck(self):
        return False

    def _clean_text(self, raw):
        return re.sub(r"\s+", " ", re.sub(r"[\r\n\t]+", " ", str(raw or ""))).strip()

    def _clean_episode_name(self, raw):
        return re.sub(r"\s+", " ", re.sub(r"[\r\n\t]+", " ", str(raw or "").replace("$", "").replace("#", ""))).strip()

    def _summary(self, name, type_name, play_from, raw_id, content_text):
        body = re.sub(r"导\s*演", "导·演", self._clean_text(content_text))
        if not body or any(p.search(body) for p in _BANNED_RES):
            parts = [p for p in [name, type_name, ("片源：" + " / ".join(play_from)) if play_from else "", "编号：" + raw_id] if p]
            body = " · ".join(parts)
        return f"🦋 蝴蝶影视交流群: @tvshare23\n当前主站: {self.siteUrl}\n" + ("━" * 28) + ("\n" + body if body else "")

    def _page_num(self, pg):
        try:
            return max(1, int(str(pg)))
        except Exception:
            return 1

    def _parse_record(self, buf):
        vod_id = year = name = pic = remarks = ""
        for f in _pb_decode(buf):
            if f[0] == 1 and f[1] == 0: vod_id = str(_pb_long(f))
            elif f[0] == 2 and f[1] == 0: year = str(_pb_long(f))
            elif f[0] == 3 and f[1] == 2: name = _pb_str(f)
            elif f[0] == 6 and f[1] == 2: pic = _pb_str(f)
            elif f[0] == 11 and f[1] == 2: remarks = _pb_str(f)
            elif f[0] == 9 and f[1] == 2 and not remarks: remarks = _pb_str(f)
        return {"vod_id": vod_id, "vod_name": self._clean_text(name), "vod_pic": pic.strip(), "vod_remarks": remarks, "vod_year": year} if (vod_id and name) else None

    def _parse_list(self, buf, cap):
        items, raw_n = [], 0
        if not buf:
            return items, raw_n
        for f in _pb_decode(buf):
            if f[1] != 2:
                continue
            entry = _pb_bytes(f)
            if len(entry) < 30:
                continue
            raw_n += 1
            if len(items) >= cap:
                continue
            inner = _pb_decode(entry)
            got66 = False
            for f2 in inner:
                if f2[0] == 66 and f2[1] == 2:
                    rec = self._parse_record(_pb_bytes(f2))
                    if rec: items.append(rec)
                    got66 = True
            if got66:
                continue
            if any(f2[0] == 2 and f2[1] == 0 for f2 in inner):
                rec = self._parse_record(entry)
                if rec: items.append(rec)
            else:
                for f2 in inner:
                    if f2[0] == 3 and f2[1] == 2 and len(_pb_bytes(f2)) > 30:
                        rec = self._parse_record(_pb_bytes(f2))
                        if rec: items.append(rec)
        return items[:cap], raw_n

    def _card(self, rec):
        card = {"vod_id": rec["vod_id"], "vod_name": rec["vod_name"], "vod_pic": rec["vod_pic"], "vod_remarks": format_remarks("蝴蝶影视", rec["vod_remarks"]), "style": {"type": "rect", "ratio": 0.71}}
        if rec["vod_year"] and rec["vod_year"] != "0":
            card["vod_year"] = rec["vod_year"]
        return card

    def homeContent(self, filter):
        result = {"class": [{"type_id": tid, "type_name": tname} for tid, tname in _CLASSES]}
        if filter:
            years = [{"n": "全部", "v": ""}] + [{"n": str(y), "v": str(y)} for y in range(2026, 2009, -1)] + [{"n": "更早", "v": "2009"}]
            sorts = [{"n": "最热", "v": "vod_hits_week"}, {"n": "最新", "v": "vod_time"}, {"n": "评分", "v": "vod_score"}]
            result["filters"] = {tid: [{"key": "year", "name": "年份", "init": "", "value": [dict(v) for v in years]}, {"key": "sort", "name": "排序", "init": "vod_hits_week", "value": [dict(v) for v in sorts]}] for tid, _ in _CLASSES}
        return result

    def homeVideoContent(self):
        self._session.ensure()
        records, _ = self._parse_list(self._session.call_api(3, 66, _pb_wvar(1, 9) + _pb_wvar(2, 1)), 24)
        return {"list": [self._card(r) for r in records]}

    def categoryContent(self, tid, pg, filter, extend):
        page, cat_id = self._page_num(pg), _CAT_IDS.get(str(tid), 9)
        payload = _pb_wvar(1, cat_id) + _pb_wvar(2, page)
        ext = extend if isinstance(extend, dict) else {}
        if ext.get("year"): payload += _pb_wstr(3, str(ext["year"]))
        if ext.get("sort"): payload += _pb_wbytes(5, _pb_wvar(1, 1) + _pb_wvar(2, 0) + _pb_wstr(3, str(ext["sort"])))
        self._session.ensure()
        records, raw_n = self._parse_list(self._session.call_api(3, 66, payload), 100)
        limit, raw_size = (5, 6) if cat_id == 6 else ((3, 5) if cat_id in (34, 41, 42, 35, 36, 38, 39, 37, 45) else (21, 22))
        n = len(records)
        pagecount = 1 if (n == 0 and page == 1) else (page + 1 if (raw_n >= raw_size or n >= limit) else page)
        total = 0 if (n == 0 and page == 1) else (page - 1) * limit + n
        return {"list": [self._card(r) for r in records], "page": page, "pagecount": pagecount, "limit": limit, "total": total}

    def detailContent(self, ids):
        if isinstance(ids, str): ids = [ids]
        if not ids: return {"list": []}
        self._session.ensure()
        items = []
        for vid in ids:
            raw_id = str(vid)
            if not raw_id.isdigit():
                return {"list": [], "msg": "Invalid ID"}
            payload = _pb_wvar(1, int(raw_id)) + _pb_wstr(4, "APP_PLATFORM_ANDROID_TV") + _pb_wvar(5, 0)
            for attempt in range(3):
                res = self._session.call_api_full(3, 62, payload)
                if res["payload"] is not None:
                    vod = self._build_vod(raw_id, res["payload"])
                    if vod:
                        items.append(vod)
                        break
                if attempt < 2:
                    time.sleep(0.5 * (2 ** attempt))
        return {"list": items}

    def _build_vod(self, raw_id, resp):
        name = area = year = pic = content_text = remarks = ""
        types, actors, directors, groups = [], [], [], []
        for f in _pb_decode(resp):
            num, wire = f[0], f[1]
            if wire == 0: continue
            if num == 5: name = _pb_str(f)
            elif num == 28: area = _pb_str(f)
            elif num == 30: year = _pb_str(f)
            elif num == 12: types.append(_pb_str(f))
            elif num == 13: pic = _pb_str(f)
            elif num == 17: actors.append(_pb_str(f))
            elif num == 18: directors.append(_pb_str(f))
            elif num == 21: content_text = _pb_str(f)
            elif num == 22: remarks = _pb_str(f)
            elif num == 75 and wire == 2:
                flag, eps = "", []
                for f2 in _pb_decode(_pb_bytes(f)):
                    if f2[0] == 1 and f2[1] == 2: flag = _pb_str(f2)
                    elif f2[0] == 2 and f2[1] == 2 and len(_pb_bytes(f2)) > 10:
                        seq = token = ep_name = ""
                        for f3 in _pb_decode(_pb_bytes(f2)):
                            if f3[0] == 1 and f3[1] == 0: seq = str(_pb_long(f3))
                            elif f3[0] == 3 and f3[1] == 2: token = _pb_str(f3)
                            elif f3[0] == 4 and f3[1] == 2: ep_name = _pb_str(f3)
                        if token: eps.append((ep_name or f"第{seq}集", token, seq))
                if eps: groups.append((flag, eps))
        clean_name = self._clean_text(name)
        type_name = "/".join(types[:4])
        play_from, play_url, used_names = [], [], set()
        for flag, eps in groups:
            kept = [(self._clean_episode_name(en) or f"第{seq}集", tok) for en, tok, seq in eps if tok.startswith("http") or any(tok.startswith(p) for p in _PREFIX_NAMES)]
            if not kept: continue
            display = _FLAG_NAMES.get(flag, flag) or "正片"
            if display in used_names: display += "2"
            used_names.add(display)
            play_from.append(display)
            play_url.append("#".join(f"{(self._clean_episode_name(clean_name) or clean) if len(kept) == 1 and clean_name else clean}${tok}" for clean, tok in kept))
        if not clean_name and not play_from:
            return None
        poster = pic.strip()
        vod = {
            "vod_id": raw_id, "vod_name": clean_name or raw_id, "vod_pic": poster, "vod_bg": poster, "vod_background": poster, "vod_banner": poster,
            "vod_actor": "、".join(self._clean_text(a) for a in actors[:12] if self._clean_text(a)),
            "vod_director": "/".join(self._clean_text(d) for d in directors if self._clean_text(d)),
            "vod_remarks": format_remarks("蝴蝶影视", remarks), "vod_content": self._summary(clean_name or raw_id, type_name, play_from, raw_id, content_text),
            "vod_play_from": "$$$".join(play_from), "vod_play_url": "$$$".join(play_url),
        }
        if type_name: vod["type_name"] = type_name
        if year: vod["vod_year"] = year
        if area: vod["vod_area"] = self._clean_text(area)
        return vod

    def playerContent(self, flag, id, vipFlags):
        token = str(id or "")
        if not token:
            return {"parse": 0, "msg": "Empty ID"}
        header = {"User-Agent": _FAKE_UA}
        if token.startswith("http"):
            parse = 0 if (".m3u8" in token or "m.php" in token) else 1
            res = {"parse": parse, "url": _m3u8_rewrite(token), "header": header}
            if parse == 0: _add_hls_format(res, res["url"])
            return res
        prefix = next((p for p in _PREFIX_NAMES if token.startswith(p)), None)
        if prefix is None:
            return {"parse": 0, "msg": "Unknown Prefix"}
        vendor = _PREFIX_NAMES[prefix]
        self._session.ensure()
        template = self._session.templates.get(vendor) or _STATIC_TEMPLATES.get(vendor)
        if not template:
            return {"parse": 0, "msg": "Missing API Template"}
        target = template + _java_urlencode(token)
        for attempt in range(2):
            try:
                resp = self.session.get(target, headers=header, timeout=8.0)
                if resp.status_code == 200:
                    text = resp.text or ""
                    play_url = ""
                    try:
                        obj = json.loads(text)
                        if isinstance(obj, dict) and str(obj.get("code", "200")) == "200":
                            play_url = str(obj.get("url") or "").strip()
                    except Exception:
                        m = re.search(r'"url"\s*:\s*"([^"]+)"', text)
                        if m: play_url = m.group(1)
                    if play_url:
                        res = {"parse": 0, "url": _m3u8_rewrite(play_url.replace("\\/", "/")), "header": header}
                        _add_hls_format(res, res["url"])
                        return res
            except Exception:
                pass
            if attempt < 1:
                time.sleep(0.6)
        return {"parse": 0, "msg": "Parse Failed"}

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        payload = _pb_wstr(1, str(key)) + _pb_wvar(2, page) + _pb_wbytes(5, _pb_wvar(1, 1) + _pb_wvar(2, 0) + _pb_wstr(3, "vod_hits_week"))
        self._session.ensure()
        resp = None
        for attempt in range(3):
            resp = self._session.call_api(3, 61, payload)
            if resp is not None and len(resp) > 200:
                break
            if attempt < 2:
                time.sleep(0.5 * (2 ** attempt))
        records, raw_n = self._parse_list(resp, 100) if resp else ([], 0)
        n = len(records)
        return {"list": [self._card(r) for r in records], "page": page, "pagecount": page + 1 if (raw_n >= 30 or n >= 30) else page, "limit": 30, "total": (page - 1) * 30 + n}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain", b"", {}]
