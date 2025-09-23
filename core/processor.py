"""
HTML processor to parse Avito listings from page HTML.

Find all listing containers and extract:
 - title
 - price_text
 - bail_text
 - tax_text
 - services_text
 - address
 - description
 - images (list)
 - link
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Iterable, List, Optional

from bs4 import BeautifulSoup  # type: ignore
import re


@dataclass
class ParsedListing:
    title: Optional[str]
    price_text: Optional[str]
    bail_text: Optional[str]
    tax_text: Optional[str]
    services_text: Optional[str]
    address: Optional[str]
    description: Optional[str]
    images: List[str]
    link: Optional[str]


def _text_or_none(elem) -> Optional[str]:
    if not elem:
        return None
    text = elem.get_text(strip=True)
    return text or None


def _parse_srcset(srcset: str) -> List[str]:
    urls: List[str] = []
    for part in srcset.split(","):
        token = part.strip()
        if not token:
            continue
        # format: URL [width]
        url = token.split(" ", 1)[0]
        if url and url not in urls:
            urls.append(url)
    return urls


def _collect_images(container) -> List[str]:
    images: List[str] = []

    # 1) From data-marker on carousel items: data-marker="slider-image/image-<URL>"
    for li in container.select("[data-marker*='slider-image/image-']"):
        marker = li.get("data-marker", "")
        m = re.search(r"slider-image/image-(https?://[^'\"\s>]+)", marker)
        if m:
            url = m.group(1)
            if url not in images:
                images.append(url)

    # 2) From <img> tags: src and srcset
    for img in container.select("img[src], img[srcset], img[data-src], img[data-original]"):
        src = img.get("src") or img.get("data-src") or img.get("data-original")
        if src and src not in images:
            images.append(src)
        srcset = img.get("srcset")
        if srcset:
            for url in _parse_srcset(srcset):
                if url not in images:
                    images.append(url)

    # 3) From <source> tags
    for source in container.select("source[srcset], source[src]"):
        srcset = source.get("srcset")
        if srcset:
            for url in _parse_srcset(srcset):
                if url not in images:
                    images.append(url)
        src = source.get("src")
        if src and src not in images:
            images.append(src)

    return images


def _find_detail(container, positives: List[str], negatives: List[str] | None = None) -> Optional[str]:
    negatives = negatives or []
    # Areas more likely to contain details
    scoped = []
    scoped.extend(container.select("[data-marker*='params'], [class*='params'], [data-marker*='item-params']"))
    scoped.extend(container.select("[data-marker*='footer'], [class*='footer']"))
    scoped.append(container)

    best: Optional[str] = None
    best_len = 10**9
    for root in scoped:
        for node in root.select("*"):
            t = node.get_text(" ", strip=True)
            if not t:
                continue
            if any(n in t for n in negatives):
                continue
            if any(p in t for p in positives):
                # try to reduce to the sentence/fragment containing keyword
                for p in positives:
                    if p in t:
                        # capture from keyword up to end or punctuation
                        m = re.search(rf"{re.escape(p)}[^.|\n]*", t)
                        frag = (m.group(0) if m else t).strip()
                        # prefer shorter, more specific fragment
                        if 0 < len(frag) < best_len:
                            best = frag
                            best_len = len(frag)
                        break
    return best


def _extract_bail_tax_from_details(container) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Parse combined details like:
    "Залог 39 000 ₽ · Без комиссии · ЖКУ включены без счетчиков"
    into (bail, tax) where
    bail = "Залог 39 000 ₽"
    tax = "Без комиссии · ЖКУ включены без счетчиков"
    """
    # Candidate nodes that typically hold the combined details row
    candidates = []
    candidates.extend(container.select("[data-marker*='params'], [class*='params']"))
    candidates.extend(container.select("[data-marker*='footer'], [class*='footer']"))
    candidates.extend(container.select("ul, ol, .styles-module-list, .styles-module-params"))
    candidates.append(container)

    bail: Optional[str] = None
    tax_parts: List[str] = []
    services_parts: List[str] = []
    for root in candidates:
        text = root.get_text(" ", strip=True)
        if not text:
            continue
        if "Залог" not in text and "Предоплата" not in text and "Комиссия" not in text and "ЖКУ" not in text and "комиссии" not in text:
            continue
        # split by common separators used in Avito UI
        tokens = re.split(r"\s*[·•\|]\s*", text)
        # if no separators, still process as a single token
        for token in tokens:
            token = token.strip()
            if not token:
                continue
            if token.startswith("Залог") or token.startswith("Предоплата"):
                bail = token
            elif (
                token.startswith("Комиссия")
                or token.startswith("Без комиссии")
                or "комисси" in token.lower()
            ):
                if token not in tax_parts:
                    tax_parts.append(token)
            elif token.startswith("ЖКУ") or "включен" in token.lower():
                if token not in services_parts:
                    services_parts.append(token)
        # if we found at least one of them, stop on first good container
        if bail or tax_parts or services_parts:
            break

    tax = " · ".join(tax_parts) if tax_parts else None
    services = " · ".join(services_parts) if services_parts else None
    return bail, tax, services

def parse_listings(html: str) -> List[ParsedListing]:
    soup = BeautifulSoup(html, "lxml")

    # Try several known container patterns from Avito SERP and item lists
    containers = []
    selector_candidates = [
        "div[data-marker='item']",
        "div[data-marker='item-root']",
        "article[data-marker='item']",
        "div.index-root",
        "div[class*='iva-item-root']",
        "div[class*='items-listItem']",
        "li[class*='items-listItem']",
    ]
    for sel in selector_candidates:
        found = soup.select(sel)
        if found:
            containers.extend(found)

    # De-duplicate while preserving order
    seen_ids = set()
    unique_containers = []
    for c in containers:
        key = id(c)
        if key in seen_ids:
            continue
        seen_ids.add(key)
        unique_containers.append(c)

    results: List[ParsedListing] = []

    for c in unique_containers:
        # Title
        title = None
        title_el = (
            c.select_one("a[data-marker='item-title']")
            or c.select_one("h3[itemprop='name']")
            or c.select_one("a[itemprop='url']")
            or c.select_one("a[title]")
            or c.select_one("h3, h2, a")
        )
        if title_el:
            title = title_el.get("title") or title_el.get_text(strip=True)

        # Link
        link = None
        link_el = c.select_one("a[data-marker='item-title'][href]") or c.select_one("a[href]")
        if link_el:
            link = link_el.get("href")
            if link and link.startswith("/"):
                link = f"https://www.avito.ru{link}"

        # Price and other monetary details: try text search within blocks
        price_text = None
        bail_text = None
        tax_text = None
        services_text = None

        # Heuristics: find nodes that contain the keywords
        candidates = []
        candidates.extend(c.select("[data-marker='item-price']"))
        candidates.extend(c.select("[data-marker*='price']"))
        candidates.extend(c.select("span[class*='price'], div[class*='price']"))
        # Fallback: any node that likely contains currency symbol
        candidates.extend(c.select("*"))
        for node in candidates:
            t = node.get_text(" ", strip=True)
            if not t:
                continue
            if price_text is None and ("₽" in t or "в месяц" in t):
                price_text = t
            if services_text is None and ("включено" in t or "включено в платёж" in t):
                services_text = t

        # Combined row parsing has priority to keep fields cleanly split
        bail_combined, tax_combined, services_combined = _extract_bail_tax_from_details(c)
        if bail_combined:
            bail_text = bail_combined
        if tax_combined:
            tax_text = tax_combined
        if services_combined and not services_text:
            services_text = services_combined
        # If still not found, fallback to targeted keyword search
        if bail_text is None:
            bail_text = _find_detail(
                c,
                positives=["Залог", "Предоплата"],
                negatives=["Комиссия"],
            )
        if tax_text is None:
            tax_text = _find_detail(
                c,
                positives=["Комиссия", "Без комиссии", "ЖКУ"],
                negatives=["Залог", "Предоплата"],
            )

        # Address
        address = None
        addr_el = (
            c.select_one("[data-marker='item-address']")
            or c.select_one("address")
            or c.select_one(".geo-address, .style-item-address")
        )
        address = _text_or_none(addr_el)

        # Description
        description = None
        desc_el = (
            c.select_one("[data-marker='item-description']")
            or c.select_one(".text, .description, .item-description")
        )
        description = _text_or_none(desc_el)

        images = _collect_images(c)

        results.append(
            ParsedListing(
                title=title,
                price_text=price_text,
                bail_text=bail_text,
                tax_text=tax_text,
                services_text=services_text,
                address=address,
                description=description,
                images=images,
                link=link,
            )
        )

    return results


