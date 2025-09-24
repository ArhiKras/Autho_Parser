"""
Proxy provider with rotation support.

Reads list from environment variable PROXIES (comma/semicolon/space separated),
supports credentials in URL form (e.g. http://user:pass@host:port).
"""

from __future__ import annotations

import itertools
import os
from dataclasses import dataclass
from typing import Dict, Iterable, Iterator, List, Optional, Tuple
from urllib.parse import urlparse


@dataclass
class Proxy:
    server: str  # e.g. http://host:port
    username: Optional[str]
    password: Optional[str]

    def to_playwright(self) -> Dict[str, str]:
        data: Dict[str, str] = {"server": self.server}
        if self.username:
            data["username"] = self.username
        if self.password:
            data["password"] = self.password
        return data

    def to_curl(self) -> Dict[str, str]:
        return {"http": self.server, "https": self.server}


def _parse_proxy(url: str) -> Optional[Proxy]:
    url = url.strip()
    if not url:
        return None
    if "://" not in url:
        url = f"http://{url}"
    parsed = urlparse(url)
    if not parsed.hostname or not parsed.port:
        return None
    server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
    username = parsed.username
    password = parsed.password
    return Proxy(server=server, username=username, password=password)


class ProxyProvider:
    def __init__(self, proxies: Optional[Iterable[str]] = None) -> None:
        if proxies is None:
            env_raw = os.getenv("PROXIES", "").replace(";", ",").replace("\n", ",")
            proxies = [chunk.strip() for chunk in env_raw.split(",") if chunk.strip()]
        parsed: List[Proxy] = []
        for p in proxies or []:
            pp = _parse_proxy(p)
            if pp:
                parsed.append(pp)
        self._proxies: List[Proxy] = parsed
        self._cycle: Iterator[Proxy] = itertools.cycle(self._proxies) if self._proxies else iter(())

    def has_proxies(self) -> bool:
        return bool(self._proxies)

    def next(self) -> Optional[Proxy]:
        try:
            return next(self._cycle)
        except Exception:
            return None


