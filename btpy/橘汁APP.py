# 橘汁APP 標準版爬虫（requests.Session()）
import base64
import html
import json
import random
import re
import time
import urllib.parse
import uuid
import requests

from base.spider import Spider

TIMEOUT_S = 8.0

_AES_SBOX = (
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
)
_AES_INV_SBOX = tuple(sorted(range(256), key=lambda i: _AES_SBOX[i]))
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36, 0x6c, 0xd8, 0xab, 0x4d)


def _aes_xtime(a):
    return (((a << 1) ^ 0x1b) & 0xff) if (a & 0x80) else ((a << 1) & 0xff)


def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a = _aes_xtime(a)
        b >>= 1
    return p


_AES_M02 = tuple(_aes_gmul(i, 0x02) for i in range(256))
_AES_M03 = tuple(_aes_gmul(i, 0x03) for i in range(256))
_AES_M09 = tuple(_aes_gmul(i, 0x09) for i in range(256))
_AES_M0B = tuple(_aes_gmul(i, 0x0b) for i in range(256))
_AES_M0D = tuple(_aes_gmul(i, 0x0d) for i in range(256))
_AES_M0E = tuple(_aes_gmul(i, 0x0e) for i in range(256))


def _aes_expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    ek = list(key)
    for i in range(nk, 4 * (nr + 1)):
        t = ek[-4:]
        if i % nk == 0:
            t = [_AES_SBOX[b] for b in (t[1:] + t[:1])]
            t[0] ^= _AES_RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [_AES_SBOX[b] for b in t]
        ek += [t[j] ^ ek[(i - nk) * 4 + j] for j in range(4)]
    return [ek[i * 16:(i + 1) * 16] for i in range(nr + 1)]


def _aes_shift_rows(s):
    return [s[0], s[5], s[10], s[15], s[4], s[9], s[14], s[3], s[8], s[13], s[2], s[7], s[12], s[1], s[6], s[11]]


def _aes_inv_shift_rows(s):
    return [s[0], s[13], s[10], s[7], s[4], s[1], s[14], s[11], s[8], s[5], s[2], s[15], s[12], s[9], s[6], s[3]]


def _aes_encrypt_block(blk, rk):
    nr = len(rk) - 1
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, nr):
        s = _aes_shift_rows([_AES_SBOX[b] for b in s])
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
            o[c * 4:c * 4 + 4] = [
                _AES_M02[a0] ^ _AES_M03[a1] ^ a2 ^ a3,
                a0 ^ _AES_M02[a1] ^ _AES_M03[a2] ^ a3,
                a0 ^ a1 ^ _AES_M02[a2] ^ _AES_M03[a3],
                _AES_M03[a0] ^ a1 ^ a2 ^ _AES_M02[a3],
            ]
        s = [a ^ b for a, b in zip(o, rk[r])]
    s = _aes_shift_rows([_AES_SBOX[b] for b in s])
    return bytes(a ^ b for a, b in zip(s, rk[nr]))


def _aes_decrypt_block(blk, rk):
    nr = len(rk) - 1
    s = [a ^ b for a, b in zip(blk, rk[nr])]
    for r in range(nr - 1, 0, -1):
        s = [a ^ b for a, b in zip(_aes_inv_shift_rows([_AES_INV_SBOX[b] for b in s]), rk[r])]
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
            o[c * 4:c * 4 + 4] = [
                _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3],
                _AES_M09[a0] ^ _AES_M0E[a1] ^ _AES_M0B[a2] ^ _AES_M0D[a3],
                _AES_M0D[a0] ^ _AES_M09[a1] ^ _AES_M0E[a2] ^ _AES_M0B[a3],
                _AES_M0B[a0] ^ _AES_M0D[a1] ^ _AES_M09[a2] ^ _AES_M0E[a3],
            ]
        s = o
    s = _aes_inv_shift_rows([_AES_INV_SBOX[b] for b in s])
    return bytes(a ^ b for a, b in zip(s, rk[0]))


def _pkcs7_pad(data):
    pad = 16 - (len(data) % 16)
    return data + bytes([pad]) * pad


def _pkcs7_unpad(data):
    if not data:
        return b""
    pad = data[-1]
    return data[:-pad] if (1 <= pad <= 16 and data[-pad:] == bytes([pad]) * pad) else data


def aes_ecb_encrypt(data, key):
    rk = _aes_expand_key(key)
    data = _pkcs7_pad(data)
    return b"".join(_aes_encrypt_block(data[i:i + 16], rk) for i in range(0, len(data), 16))


def aes_ecb_decrypt(data, key):
    rk = _aes_expand_key(key)
    return _pkcs7_unpad(b"".join(_aes_decrypt_block(data[i:i + 16], rk) for i in range(0, len(data), 16)))


def aes_cbc_encrypt(data, key, iv):
    rk = _aes_expand_key(key)
    data = _pkcs7_pad(data)
    out, prev = bytearray(), bytes(iv)
    for i in range(0, len(data), 16):
        enc = _aes_encrypt_block(bytes(a ^ b for a, b in zip(data[i:i + 16], prev)), rk)
        out += enc
        prev = enc
    return bytes(out)


def rsa_pkcs1_v15_encrypt(msg, n, e, klen=None):
    k = klen or (n.bit_length() + 7) // 8
    if len(msg) > k - 11:
        raise ValueError("message too long for RSA key")
    ps = bytes(random.randrange(1, 256) for _ in range(k - len(msg) - 3))
    em = b"\x00\x02" + ps + b"\x00" + msg
    return pow(int.from_bytes(em, "big"), e, n).to_bytes(k, "big")


def _der_read(data, pos):
    tag, ln = data[pos], data[pos + 1]
    pos += 2
    if ln & 0x80:
        cnt = ln & 0x7f
        ln = int.from_bytes(data[pos:pos + cnt], "big")
        pos += cnt
    return tag, ln, pos


def _spki_to_ne(der):
    _, _, pos = _der_read(der, 0)
    _, ln, pos = _der_read(der, pos)
    pos += ln
    _, _, pos = _der_read(der, pos)
    pos += 1
    _, _, pos = _der_read(der, pos)
    _, ln, pos = _der_read(der, pos)
    n = int.from_bytes(der[pos:pos + ln], "big")
    pos += ln
    _, ln, pos = _der_read(der, pos)
    e = int.from_bytes(der[pos:pos + ln], "big")
    return n, e


CONFIG = {
    "host": "http://202.189.6.51:18004",
    "fallbackHosts": ["http://103.36.167.27:18004"],
    "site": "https://123-1349250429.cos.ap-shanghai.myqcloud.com/app.txt",
    "version": "3.0.2.3",
    "pkg": "com.mxj.wylcjbxyx",
    "publicKey": "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpWQ5uOy9PR0QTrsioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB",
    "dataKey": "OW1WBLFZCLJ0WTNJCDMYEGXWYVP3PT0=",
    "dataIv": "OC1A06E197EF10CF3F6058CA7A803B5E",
    "decrypt": "1",
    "appName": "橘汁",
    "token": "",
}

CATEGORIES = [
    {"type_id": "20", "type_name": "电影"},
    {"type_id": "21", "type_name": "剧集"},
    {"type_id": "22", "type_name": "综艺"},
    {"type_id": "23", "type_name": "动漫"},
    {"type_id": "24", "type_name": "短剧"},
    {"type_id": "25", "type_name": "直播"},
    {"type_id": "26", "type_name": "漫剧"},
]

RECT_PORTRAIT = 0.71
RECT_LANDSCAPE = 1.78

_FILTERS_MOVIE = [
    {"key": "class", "name": "类型", "value": [{"n": x, "v": x} for x in ["喜剧", "爱情", "恐怖", "动作", "科幻", "剧情", "战争", "警匪", "犯罪", "动画", "奇幻", "武侠", "冒险", "枪战", "悬疑", "惊悚", "经典", "青春", "文艺", "微电影", "古装", "历史", "运动", "农村", "儿童", "网络电影"]]},
    {"key": "area", "name": "地区", "value": [{"n": x, "v": x} for x in ["越南", "大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国", "德国", "泰国", "印度", "意大利", "西班牙", "加拿大", "其他"]]},
    {"key": "lang", "name": "语言", "value": [{"n": x, "v": x} for x in ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "法语", "德语", "其它"]]},
    {"key": "year", "name": "年份", "value": [{"n": str(y), "v": str(y)} for y in range(2026, 2009, -1)]},
]
_FILTERS_SERIES = [
    {"key": "class", "name": "类型", "value": [{"n": x, "v": x} for x in ["古装", "战争", "青春偶像", "喜剧", "家庭", "犯罪", "动作", "奇幻", "剧情", "历史", "经典", "乡村", "情景", "商战", "网剧", "其他"]]},
    {"key": "area", "name": "地区", "value": [{"n": x, "v": x} for x in ["越南", "内地", "韩国", "香港", "台湾", "日本", "美国", "泰国", "英国", "新加坡", "其他"]]},
    {"key": "lang", "name": "语言", "value": [{"n": x, "v": x} for x in ["国语", "英语", "粤语", "闽南语", "韩语", "日语", "其它"]]},
    {"key": "year", "name": "年份", "value": [{"n": str(y), "v": str(y)} for y in range(2026, 2009, -1)]},
]
FILTERS = {c["type_id"]: (_FILTERS_MOVIE if c["type_id"] == "20" else _FILTERS_SERIES) for c in CATEGORIES}


class Spider(Spider):
    def __init__(self):
        super(Spider, self).__init__()
        self.session = requests.Session()
        self.cfg = dict(CONFIG)
        self.host = ""
        self.token = ""
        self.public_key = CONFIG["publicKey"]
        self.dynamic_key = ""
        self.data_key = CONFIG["dataKey"]
        self.data_iv = CONFIG["dataIv"]
        self.common_key = "ed5fdsgucxumegqa"
        self._rsa_n = 0
        self._rsa_e = 65537
        self._dyn_n = 0
        self._dyn_e = 65537
        self._search_main_dead = 0.0

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass
        return None

    def init(self, extend=""):
        self.cfg = dict(CONFIG)
        if isinstance(extend, dict):
            self.cfg.update(extend)
        elif isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("http"):
                self.cfg["host"] = s.rstrip("/")
            else:
                try:
                    d = json.loads(s)
                    if isinstance(d, dict):
                        self.cfg.update(d)
                except Exception:
                    pass
        self.token = str(self.cfg.get("token") or "").strip()
        self.public_key = str(self.cfg.get("publicKey") or "")
        self.dynamic_key = ""
        self.data_key = str(self.cfg.get("dataKey") or "")
        self.data_iv = str(self.cfg.get("dataIv") or "")
        self._rsa_n = self._dyn_n = 0
        self._rsa_e = self._dyn_e = 65537
        self._search_main_dead = 0.0
        try:
            self._rsa_n, self._rsa_e = _spki_to_ne(base64.b64decode(self.public_key))
        except Exception:
            pass

        candidates = []
        for h in [self.cfg.get("host")] + list(self.cfg.get("fallbackHosts") or []):
            h = str(h or "").strip().rstrip("/")
            if h and h not in candidates:
                candidates.append(h)
        site = str(self.cfg.get("site") or "").strip()
        if site:
            try:
                resp = self.session.get(site, timeout=5.0)
                if resp.status_code == 200:
                    domain = str((resp.json() or {}).get("domain") or "").strip().rstrip("/")
                    if domain and domain not in candidates:
                        candidates.append(domain)
            except Exception:
                pass

        for cand in candidates:
            self.host = cand
            try:
                self._load_dynamic_key()
            except Exception:
                self.dynamic_key = ""
                self._dyn_n = 0
            if self.dynamic_key:
                return None

        for cand in candidates:
            try:
                resp = self.session.get(cand + "/api/v3/drama/getCategory?orderBy=type_id", timeout=TIMEOUT_S)
                if 200 <= resp.status_code < 300 and resp.text.replace(" ", "").startswith('{"code":200'):
                    self.host = cand
                    return None
            except Exception:
                continue
        if candidates:
            self.host = candidates[0]
        return None

    def isVideoFormat(self, url):
        return bool(re.search(r"(?i)\.(?:mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(?:\?.*)?$", str(url)))

    def manualVideoCheck(self):
        return False

    @staticmethod
    def _varint(value):
        value = int(value)
        out = bytearray()
        while value > 0x7f:
            out.append((value & 0x7f) | 0x80)
            value >>= 7
        out.append(value)
        return bytes(out)

    @classmethod
    def _pb_int(cls, field, value):
        return cls._varint(field << 3) + cls._varint(value)

    @classmethod
    def _pb_bytes(cls, field, value):
        if isinstance(value, str):
            value = value.encode("utf-8")
        return cls._varint((field << 3) | 2) + cls._varint(len(value)) + value

    @staticmethod
    def _read_varint(data, pos):
        value = shift = 0
        while pos < len(data):
            b = data[pos]
            pos += 1
            value |= (b & 0x7f) << shift
            if not b & 0x80:
                return value, pos
            shift += 7
        raise ValueError("truncated protobuf varint")

    @classmethod
    def _pb_parse(cls, data):
        fields, pos = {}, 0
        while pos < len(data):
            key, pos = cls._read_varint(data, pos)
            field, wire = key >> 3, key & 7
            if wire == 0:
                val, pos = cls._read_varint(data, pos)
            elif wire == 1:
                val, pos = data[pos:pos + 8], pos + 8
            elif wire == 2:
                sz, pos = cls._read_varint(data, pos)
                val, pos = data[pos:pos + sz], pos + sz
            elif wire == 5:
                val, pos = data[pos:pos + 4], pos + 4
            else:
                raise ValueError(f"unsupported protobuf wire type: {wire}")
            fields.setdefault(field, []).append(val)
        return fields

    @staticmethod
    def _first(fields, number, default=b""):
        vals = fields.get(number)
        return vals[0] if vals else default

    @staticmethod
    def _text(value):
        return value.decode("utf-8", "ignore") if isinstance(value, bytes) else str(value or "")

    @staticmethod
    def _random(length):
        chars = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        return "".join(random.choice(chars) for _ in range(max(0, length - 1))) + "="

    def _device(self):
        uid = uuid.uuid4().hex.upper()
        version = str(self.cfg.get("version") or "")
        return {
            "country": "CN", "vName": version, "cpuId": "MT6893Z%2FCZA", "young": 0,
            "facturer": "Xiaomi", "pkg": self.cfg.get("pkg", ""), "uuid": uid,
            "resolution": "1080x2272", "mac": "02%3A00%3A00%3A00%3A00%3A00", "abid": "397",
            "model": "M2012K11AC", "plat": "android", "udid": uid, "dpi": "440", "net": "1",
            "lang": "zh", "brand": "Xiaomi", "density": "2.75", "appName": self.cfg.get("appName", "橘汁"),
            "cpu": "arm64-v8a", "chid": "10000", "carrier": "%E8%81%94%E9%80%9A",
            "_vOsCode": 30, "vOs": "11", "v": 1, "tenantId": "",
            "vApp": version.replace(".", ""), "device": 0, "androidID": uid.lower()[:16],
        }

    def _public_headers(self, protobuf=True):
        n, e = (self._dyn_n, self._dyn_e) if (self.dynamic_key and self._dyn_n) else (self._rsa_n, self._rsa_e)
        device = self._device()
        ts = int(time.time() * 1000)
        rnd = self._random(16)
        device["sig"] = base64.b64encode(rsa_pkcs1_v15_encrypt((str(ts) + rnd + (device.get("vApp") or "3019")).encode("utf-8"), n, e)).decode("utf-8")
        device["random_str"] = rnd
        device["timestamp"] = ts
        sig23 = base64.b64encode(aes_ecb_encrypt((str(ts) + rnd).encode("utf-8"), self.data_iv.encode("utf-8"))).decode("utf-8")
        device["sig2"], device["sig3"] = sig23[:8], sig23[8:]
        key_b = self.common_key.encode("utf-8")
        params = aes_cbc_encrypt(json.dumps(device, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), key_b, key_b).hex()
        h = {
            "User-Agent": "okhttp/3.12.1",
            "Accept": "application/x-protobuf" if protobuf else "application/json",
            "Content-Type": "application/x-protobuf" if protobuf else "application/json; charset=utf-8",
            "publicParams": json.dumps({"paramsData": params}, ensure_ascii=False, separators=(",", ":")),
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def _secure_body(self, params):
        ts = int(time.time() * 1000)
        rnd8, fake20 = self._random(8), self._random(20)
        query = "&".join(f"{k}={v}" for k, v in params.items() if v is not None and str(v) != "")
        enc = rnd8 + base64.b64encode(aes_ecb_encrypt((query + str(ts)).encode("utf-8"), self.data_key.encode("utf-8"))).decode("utf-8")
        return b"".join([self._pb_bytes(1, enc[:20]), self._pb_bytes(2, enc[20:]), self._pb_bytes(3, fake20), self._pb_int(4, ts), self._pb_bytes(5, rnd8)])

    def _post(self, path, body):
        if not self.host:
            raise RuntimeError("no host")
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.post(self.host + path, data=bytes(body), headers=self._public_headers(True), timeout=TIMEOUT_S)
                if 200 <= resp.status_code < 300:
                    return resp.content or b""
                last_err = f"HTTP {resp.status_code}"
            except Exception as ex:
                last_err = str(ex)
        raise RuntimeError(last_err or "post failed")

    def _get_json(self, path):
        if not self.host:
            raise RuntimeError("no host")
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.session.get(self.host + path, headers=self._public_headers(False), timeout=TIMEOUT_S)
                if 200 <= resp.status_code < 300:
                    return resp.json() if resp.text else {}
                last_err = f"HTTP {resp.status_code}"
            except Exception as ex:
                last_err = str(ex)
        raise RuntimeError(last_err or "get json failed")

    def _api_data(self, raw):
        return self._first(self._pb_parse(raw), 3, b"")

    def _load_dynamic_key(self):
        ts = int(time.time() * 1000)
        rnd = self._random(16)
        sign = base64.b64encode(rsa_pkcs1_v15_encrypt((str(ts) + rnd).encode("utf-8"), self._rsa_n, self._rsa_e)).decode("utf-8")
        body = b"".join([self._pb_int(1, ts), self._pb_bytes(2, sign), self._pb_bytes(3, self._random(16)), self._pb_bytes(4, rnd), self._pb_bytes(5, self._random(16))])
        f = self._pb_parse(self._api_data(self._post("/api/v5/find/app/zone", body)))
        key = "".join(self._text(self._first(f, n)) for n in (2, 3, 4, 5))
        self.dynamic_key = key
        self._dyn_n, self._dyn_e = (0, 65537)
        if key:
            self._dyn_n, self._dyn_e = _spki_to_ne(base64.b64decode(key))

    def _parse_cover(self, raw):
        f = self._pb_parse(raw)
        return {"path": self._text(self._first(f, 1)), "thumb": self._text(self._first(f, 2))}

    def _parse_drama(self, raw):
        f = self._pb_parse(raw)
        vid, name = str(self._first(f, 3, 0)), self._text(self._first(f, 5))
        if not vid and not name:
            return None
        cover = self._parse_cover(self._first(f, 2, b"")) if self._first(f, 2, b"") else {}
        thumb, path = html.unescape(cover.get("thumb") or ""), html.unescape(cover.get("path") or "")
        return {"vod_id": vid, "vod_name": name, "vod_pic": thumb or path, "vod_remarks": self._text(self._first(f, 13)), "vod_year": str(self._first(f, 14, "")), "vod_area": self._text(self._first(f, 1)), "style": {"type": "rect", "ratio": RECT_LANDSCAPE if (thumb and path and thumb != path) else RECT_PORTRAIT}}

    def _parse_drama_page(self, raw):
        page = self._pb_parse(self._api_data(raw))
        return [v for m in page.get(1, []) if (v := self._parse_drama(m))]

    def homeContent(self, filter):
        return {"class": list(CATEGORIES), **({"filters": FILTERS} if filter else {})}

    def homeVideoContent(self):
        videos = []
        try:
            raw_data = (self._get_json("/api/ex/v3/security/tag/list") or {}).get("data", "")
            arr = raw_data if isinstance(raw_data, list) else ([raw_data] if isinstance(raw_data, dict) else [])
            if not arr and str(self.cfg.get("decrypt", "1")) != "0" and raw_data:
                s = str(raw_data)
                for fn in (
                    lambda: json.loads(s),
                    lambda: json.loads(aes_ecb_decrypt(base64.b64decode(s), self.data_key.encode("utf-8")).decode("utf-8", "ignore")),
                    lambda: json.loads(aes_ecb_decrypt(base64.b64decode(aes_ecb_decrypt(base64.b64decode(s), self.data_key.encode("utf-8"))), self.data_iv.encode("utf-8")).decode("utf-8", "ignore")),
                ):
                    try:
                        parsed = fn()
                        if isinstance(parsed, (list, dict)):
                            arr = [parsed] if isinstance(parsed, dict) else parsed
                            break
                    except Exception:
                        pass
            for blk in arr or []:
                if not isinstance(blk, dict):
                    continue
                vods = list(blk.get("vodList") or [])
                for sec in blk.get("sections") or []:
                    if isinstance(sec, dict):
                        vods.extend(sec.get("vodList") or [])
                for vod in vods:
                    if isinstance(vod, dict):
                        cov = vod.get("coverImage") or vod.get("cover") or {}
                        pic = html.unescape(cov.get("path") or cov.get("thumb") or cov.get("url") or "") if isinstance(cov, dict) else ""
                        videos.append({"vod_id": str(vod.get("id") or vod.get("vod_id") or ""), "vod_name": str(vod.get("name") or vod.get("vod_name") or ""), "vod_pic": pic, "vod_remarks": str(vod.get("remark") or vod.get("vod_remarks") or ""), "style": {"type": "rect", "ratio": RECT_PORTRAIT}})
            if videos:
                return {"list": videos}
        except Exception:
            pass
        fallback = self.categoryContent(CATEGORIES[0]["type_id"], "1", False, {}).get("list", [])
        return {"list": fallback}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        ext = extend or {}
        params = {"pagesize": "21", "typeId1": str(tid), "page": str(page), "vodOrderBy": ext.get("extend_sort", "最新"), "vodArea": ext.get("area", ""), "vodLang": ext.get("lang", ""), "vodClass": ext.get("class", ""), "vodYear": ext.get("year", "")}
        try:
            videos = self._parse_drama_page(self._post("/api/proto/v5/drama/list", self._secure_body(params)))
            return {"list": videos, "page": page, "pagecount": page + (1 if len(videos) >= 21 else 0), "limit": 21, "total": 0}
        except Exception as e:
            return {"list": [], "page": page, "pagecount": 1, "limit": 21, "total": 0, "error": str(e)}

    def _detail(self, vid):
        f = self._pb_parse(self._api_data(self._post("/api/proto/v5/drama/getDetail", self._secure_body({"id": vid}))))
        name = self._text(self._first(f, 9))
        cov = self._parse_cover(self._first(f, 2, b"")) if self._first(f, 2, b"") else {}
        pic = html.unescape(cov.get("path") or cov.get("thumb") or "")
        sources = {}
        for item in f.get(29, []):
            vf = self._pb_parse(item)
            src_cn, path = self._text(self._first(vf, 10)) or "橘汁", self._text(self._first(vf, 4))
            token = path if self.isVideoFormat(path) else base64.b64encode(json.dumps({"vodPlayFrom": self._text(self._first(vf, 9)), "playUrl": path}, ensure_ascii=False, separators=(",", ":")).encode()).decode()
            sources.setdefault(src_cn, []).append((self._text(self._first(vf, 2)) or "播放") + "$" + token)
        if not name and not sources:
            raise RuntimeError("详情为空")
        synopsis = "\n".join(ln for ln in re.sub(r"<[^>]*>", "", html.unescape(self._text(self._first(f, 6)))).splitlines() if ln.strip() and "导演" not in ln).strip()
        type_name = next((c["type_name"] for c in CATEGORIES if c["type_id"] == str(self._first(f, 15, ""))), "")
        content = f"🦋 蝴蝶影视交流群: @tvshare23\n当前主站: {self.host}\n" + ("━" * 28) + "\n" + (synopsis or f"标题：{name}\n分类：{type_name}\n片源：{'、'.join(sources.keys())}\n编号：{vid}")
        actors = self._text(self._first(f, 25))
        remarks = self._text(self._first(f, 26))
        return {"vod_id": vid, "vod_name": name, "vod_pic": pic, "vod_bg": pic, "vod_background": pic, "vod_banner": pic, "vod_actor": f"{actors}，🦋 TG群: @tvshare23" if actors else "🦋 TG群: @tvshare23", "vod_director": "🦋 蝴蝶影视", "vod_area": self._text(self._first(f, 1)), "vod_year": str(self._first(f, 18, "")), "vod_remarks": f"蝴蝶影视 | {remarks}" if remarks else "蝴蝶影视", "vod_content": content, "vod_play_from": "$$$".join(sources.keys()), "vod_play_url": "$$$".join("#".join(v) for v in sources.values()), "style": {"type": "rect", "ratio": RECT_PORTRAIT}}

    def detailContent(self, ids):
        vods = []
        for vid in (ids or []):
            try:
                vods.append(self._detail(str(vid)))
            except Exception as ex:
                return {"list": [], "msg": str(ex)}
        return {"list": vods}

    def _search_via_debug(self, key, pg="1"):
        url = f"/api/v3/debug/drama/search?searchKeys={urllib.parse.quote(str(key))}&page={pg or '1'}&pagesize=21"
        items = ((self._get_json(url) or {}).get("data") or {}).get("list") or []
        out = []
        for it in items:
            if not isinstance(it, dict) or it.get("id") is None or not it.get("name"):
                continue
            cov = it.get("coverImage") or {}
            thumb, path = html.unescape(cov.get("thumbnailPath") or ""), html.unescape(cov.get("path") or "")
            out.append({"vod_id": str(it["id"]), "vod_name": str(it["name"]), "vod_pic": thumb or path, "vod_remarks": str(it.get("remark") or ""), "vod_area": str(it.get("area") or ""), "vod_year": str(it.get("year") or ""), "style": {"type": "rect", "ratio": RECT_LANDSCAPE if (thumb and path and thumb != path) else RECT_PORTRAIT}})
        return out

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        if time.time() - self._search_main_dead > 600:
            try:
                lst = self._parse_drama_page(self._post("/api/proto/v5/drama/search", self._secure_body({"searchKeys": key, "page": str(pg), "pagesize": "21"})))
                if lst:
                    return {"list": lst, "page": page, "pagecount": page + (1 if len(lst) >= 21 else 0), "limit": 21, "total": 0}
                self._search_main_dead = time.time()
            except Exception:
                self._search_main_dead = time.time()
        try:
            lst = self._search_via_debug(key, pg)
            return {"list": lst, "page": page, "pagecount": page + (1 if len(lst) >= 21 else 0), "limit": 21, "total": 0}
        except Exception as e:
            return {"list": [], "page": page, "pagecount": 1, "limit": 21, "total": 0, "error": str(e)}

    def playerContent(self, flag, id, vipFlags):
        try:
            if self.isVideoFormat(id):
                return {"parse": 0, "url": id, "header": {}}
            params = json.loads(base64.b64decode(id).decode("utf-8"))
            f = self._pb_parse(self._api_data(self._post("/api/proto/v5/videoUsableUrl", self._secure_body(params))))
            headers = {self._text(self._first(ef, 1)): self._text(self._first(ef, 2)) for entry in f.get(6, []) if (ef := self._pb_parse(entry)) and self._text(self._first(ef, 1))}
            url = self._text(self._first(f, 1))
            if not url.startswith("http"):
                return {"parse": 0, "url": "", "header": {}, "msg": "该线路为源站内部 ID，无法直接播放，请切换其他线路"}
            return {"parse": 0, "url": url, "header": headers}
        except Exception as e:
            return {"parse": 1, "url": id, "header": {}, "error": str(e)}

