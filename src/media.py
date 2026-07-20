"""Image/media extraction for news articles."""

import httpx
from bs4 import BeautifulSoup
from loguru import logger
from trafilatura import extract_metadata


def get_main_image(url: str) -> str | None:
    """Extract the main image URL from a webpage.

    Tries in order:
    1) trafilatura extract_metadata().image
    2) og:image meta tag
    3) twitter:image meta tag
    4) None
    """
    # 1) trafilatura
    try:
        meta = extract_metadata(url)
        if meta and meta.image:
            logger.debug("trafilatura found image for {url}: {img}", url=url, img=meta.image)
            return meta.image
    except Exception as e:
        logger.warning("trafilatura metadata failed for {url}: {e}", url=url, e=e)

    # 2-3) BeautifulSoup fallback
    try:
        resp = httpx.get(url, timeout=15, follow_redirects=True, headers={
            "User-Agent": "Mozilla/5.0 (compatible; NewsParser/1.0)",
        })
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        og = soup.find("meta", property="og:image")
        if og and og.get("content"):
            logger.debug("og:image found for {url}: {img}", url=url, img=og["content"])
            return og["content"]

        tw = soup.find("meta", attrs={"name": "twitter:image"})
        if tw and tw.get("content"):
            logger.debug("twitter:image found for {url}: {img}", url=url, img=tw["content"])
            return tw["content"]
    except Exception as e:
        logger.warning("BS4 image extraction failed for {url}: {e}", url=url, e=e)

    return None


def extract_images_from_rss(entry: dict) -> list[str]:
    """Extract image URLs from an RSS feed entry.

    Checks media:content, media:thumbnail, and enclosure tags.
    """
    images: list[str] = []

    # media:content
    for media in entry.get("media_content", []):
        url = media.get("url", "")
        medium = media.get("medium", "")
        if url and (medium == "image" or url.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif"))):
            images.append(url)

    # media:thumbnail
    for thumb in entry.get("media_thumbnail", []):
        url = thumb.get("url", "")
        if url:
            images.append(url)

    # enclosure
    enc = entry.get("enclosure", {})
    if enc:
        href = enc.get("href", "")
        etype = enc.get("type", "")
        if href and (etype.startswith("image/") or href.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif"))):
            images.append(href)

    return images
