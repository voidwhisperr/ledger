#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Мережеві та ОС-хелпери. Витягнуто з game_tracker.py."""
import sys
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import http.client
import secrets


def _G():
    """Модуль game_tracker.py (живий стан застосунку)."""
    mod = sys.modules.get("game_tracker")
    if mod is not None:
        return mod
    mod = sys.modules.get("__main__")
    if mod is not None and getattr(mod, "APP_VERSION", None):
        return mod
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", "") or ""
        if f.endswith("game_tracker.py"):
            return m
    return mod



def _dpapi_protect(text):
    """Windows DPAPI: шифрує пароль під поточного користувача. None поза Windows."""
    if os.name != "nt" or not text:
        return None
    try:
        import ctypes, base64
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
        data = text.encode("utf-8")
        buf = ctypes.create_string_buffer(data)
        inb = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        outb = DATA_BLOB()
        if not ctypes.windll.crypt32.CryptProtectData(
                ctypes.byref(inb), None, None, None, None, 1, ctypes.byref(outb)):
            return None
        try:
            raw = ctypes.string_at(outb.pbData, outb.cbData)
            return base64.b64encode(raw).decode("ascii")
        finally:
            ctypes.windll.kernel32.LocalFree(outb.pbData)
    except Exception:
        return None


def _dpapi_unprotect(b64):
    if os.name != "nt" or not b64:
        return None
    try:
        import ctypes, base64
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
        raw = base64.b64decode(b64)
        buf = ctypes.create_string_buffer(raw)
        inb = DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        outb = DATA_BLOB()
        if not ctypes.windll.crypt32.CryptUnprotectData(
                ctypes.byref(inb), None, None, None, None, 1, ctypes.byref(outb)):
            return None
        try:
            return ctypes.string_at(outb.pbData, outb.cbData).decode("utf-8")
        finally:
            ctypes.windll.kernel32.LocalFree(outb.pbData)
    except Exception:
        return None


def _lan_ips():
    ips = set()
    try:
        import socket as _sock
        for info in _sock.getaddrinfo(_sock.gethostname(), None):
            ip = info[4][0]
            if "." in ip and not ip.startswith(("127.", "169.254.")):
                ips.add(ip)
    except Exception:
        pass
    try:
        import socket as _sock
        s = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return sorted(ips)



def _resolve_public_ips(host, port):
    """Резолвить host ОДИН раз і перевіряє, що ВСІ адреси публічні.

    Повертає список IP; будь-яка приватна/loopback/metadata адреса = відмова.
    Далі з'єднання йде саме на цей IP, тому DNS-rebinding між перевіркою
    та запитом вже неможливий.
    """
    try:
        infos = socket.getaddrinfo(str(host), int(port), proto=socket.IPPROTO_TCP)
    except Exception as e:
        raise OSError("DNS lookup failed: %s" % e)
    if not infos:
        raise OSError("DNS: no addresses")
    ips = []
    for info in infos:
        ip = str(info[4][0])
        if _G()._ip_is_blocked(ip):
            raise OSError("blocked address: %s" % ip)
        if ip not in ips:
            ips.append(ip)
    return ips


def _connect_any(ips, port, timeout):
    """Підключитись до будь-якої з ПЕРЕВІРЕНИХ адрес (IPv4/IPv6 fallback)."""
    last = None
    for ip in ips:
        try:
            return socket.create_connection((ip, int(port)), timeout)
        except OSError as e:
            last = e
    raise last or OSError("connect failed")


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def connect(self):
        ips = _resolve_public_ips(self.host, self.port)
        self.sock = _connect_any(ips, self.port, self.timeout)
        if self._tunnel_host:
            self._tunnel()


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        ips = _resolve_public_ips(self.host, self.port)
        sock = _connect_any(ips, self.port, self.timeout)
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
            sock = self.sock
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PinnedHTTPConnection, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PinnedHTTPSConnection, req, context=self._context)


def _pinned_handlers():
    """Handlers для build_opener: з'єднання тільки з перевіреними IP."""
    return [_PinnedHTTPHandler(), _PinnedHTTPSHandler()]

def _url_public_ok(url):
    """Чи безпечно робити HTTP-запит на цей URL (анти-SSRF).

    Дозволені лише схеми http/https, без userinfo; хост не може бути
    localhost/приватним/loopback/link-local/metadata IP (у т.ч. після DNS).
    """
    try:
        u = urllib.parse.urlsplit(str(url or "").strip())
    except Exception:
        return False
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    if u.username or u.password:
        return False
    try:
        host = u.hostname.strip().lower().rstrip(".")
    except Exception:
        return False
    if not host or host in _G()._BLOCKED_HOSTNAMES:
        return False
    if host.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        ipaddress.ip_address(host)
        return not _G()._ip_is_blocked(host)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except Exception:
        return False
    if not infos:
        return False
    return all(not _G()._ip_is_blocked(info[4][0]) for info in infos)


def _sitemap_handles(base):
    """{handle: lastmod} із sitemap_products_*.xml (1–2 запити на магазин)."""
    if not _G()._url_public_ok(base):
        raise ValueError("unsafe supplier URL")
    xml = _G()._smart_get(base.rstrip("/") + "/sitemap.xml",
                     allow_scraper=False).decode("utf-8", "replace")
    subs = re.findall(r"<loc>\s*([^<]*sitemap_products[^<]*)</loc>", xml)
    if not subs:
        subs = [base.rstrip("/") + "/sitemap_products_1.xml"]
    out = {}
    for sm in subs[:3]:
        try:
            # <loc> приходить із чужого XML — перевіряємо його окремо (SSRF)
            if not _G()._url_public_ok(sm):
                print(f"  ⚠ sitemap: пропущено небезпечний <loc> {str(sm)[:80]}",
                      flush=True)
                continue
            body = _G()._smart_get(sm, allow_scraper=False).decode("utf-8", "replace")
        except Exception:
            continue
        for m in re.finditer(r"<loc>\s*[^<]*/products/([^<]+?)\s*</loc>"
                             r"(?:\s*<lastmod>([^<]+)</lastmod>)?", body):
            out[m.group(1)] = m.group(2) or ""
    return out


def _smart_get(url, timeout=40, allow_scraper=True):
    """GET: спершу напряму (безкоштовно), інакше через ScraperAPI з ротацією ключів.

    Для новинок викликаємо з allow_scraper=False — перевірка має бути безкоштовною.
    """
    # анти-SSRF: жодних file://, localhost чи приватних IP — лише публічний http(s)
    if not _G()._url_public_ok(url):
        raise ValueError("unsafe URL: дозволено лише публічний http(s)")
    _FETCH_MAX = 10 * 1024 * 1024
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _G().UA, "Accept": "*/*"})
        with _G()._safe_opener.open(req, timeout=timeout) as r:
            return r.read(_FETCH_MAX)
    except Exception as _e:
        _msg = str(_e).lower()
        # SSRF/redirect відхилено — НЕ відправляємо URL у ScraperAPI
        if any(_x in _msg for _x in ("unsafe", "blocked address", "dns lookup failed",
                                     "private", "loopback", "link-local")):
            raise
        if not allow_scraper:
            raise
    if not _G()._scraper_allow():
        raise RuntimeError("денний ліміт ScraperAPI")
    key = _G()._scraper_key()
    if not key:
        raise RuntimeError("немає ключів з квотою")
    _G()._scraper_take()
    u = ("https://api.scraperapi.com?api_key=%s&url=%s"
         % (key, urllib.parse.quote(url, safe="")))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": _G().UA}),
                                    timeout=90) as r:
            return r.read(_FETCH_MAX)
    except Exception:
        _G()._ban_key(key, 900, "news")
        raise
