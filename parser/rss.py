"""RSS parsing with trafilatura full-text extraction."""

import feedparser
import httpx
from loguru import logger
from trafilatura import extract, fetch_url


def get_feed_data(url: str) -> dict:
    """Fetch and parse RSS feed."""
    try:
        feed = feedparser.parse(url)
        return feed
    except Exception as e:
        logger.error("RSS parse error ({url}): {e}", url=url, e=e)
        return {"status": 500, "error": str(e)}


def _full_text(url: str) -> str | None:
    """Extract clean full text from article URL via trafilatura."""
    try:
        downloaded = fetch_url(url)
        if downloaded:
            return extract(downloaded, output_format="txt", include_links=False)
    except Exception as e:
        logger.warning("trafilatura failed ({url}): {e}", url=url, e=e)
        return None


def _feed_text(entry: dict) -> str | None:
    """Get text from feed entry (summary/content as fallback)."""
    if entry.get("content"):
        for c in entry["content"]:
            if c.get("value"):
                return c["value"]
    if entry.get("summary_detail") and entry["summary_detail"].get("value"):
        return entry["summary_detail"]["value"]
    if entry.get("summary"):
        return entry["summary"]
    return None


def parse_feed(feed: dict, fetch_full: bool = True) -> list:
    """Parse feed and return list of normalized article dicts.

    If fetch_full is True, also extract full article text via trafilatura.
    """
    if feed.get("status") not in (200, 301, 302):
        return []

    data = []
    for entry in feed.get("entries", []):
        # Get first link
        url = None
        links = entry.get("links", [])
        if links:
            for link in links:
                if link.get("rel") == "alternate":
                    url = link["href"]
                    break
            if not url and links:
                url = links[0].get("href")

        title = entry.get("title")
        published = entry.get("published") or entry.get("updated")

        summary = entry.get("summary")
        feed_text = _feed_text(entry)

        article = {
            "url": url,
            "title": title,
            "content_raw": feed_text,
            "content_clean": None,
            "summary": summary,
            "published_at": published,
        }

        # Try trafilatura for full text
        if fetch_full and url:
            full = _full_text(url)
            if full:
                article["content_clean"] = full
                article["content_raw"] = full

        data.append(article)

    logger.info("Parsed {n} entries from feed", n=len(data))
    return data
