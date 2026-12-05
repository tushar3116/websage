from dataclasses import dataclass, field
import re
from typing import Optional

from bs4 import BeautifulSoup
import httpx


NOISE_TAGS = (
    "script",
    "style",
    "noscript",
    "svg",
    "iframe",
    "nav",
    "footer",
    "aside",
    "form",
)


@dataclass
class ExtractedWebpage:
    """Normalized representation of an extracted webpage."""

    url: str
    title: str
    content: str
    headings: list[str] = field(default_factory=list)


def clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph boundaries."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned_lines: list[str] = []
    previous_blank = False
    for line in lines:
        if not line:
            if not previous_blank and cleaned_lines:
                cleaned_lines.append("")
            previous_blank = True
        else:
            cleaned_lines.append(line)
            previous_blank = False
    return "\n".join(cleaned_lines).strip()


def _create_soup(html: str) -> BeautifulSoup:
    """Parse HTML using lxml when available, falling back to html.parser."""
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:
        return BeautifulSoup(html, "html.parser")


def extract_from_html(
    html: str,
    url: str,
    title: Optional[str] = None,
) -> ExtractedWebpage:
    """Strip boilerplate HTML tags and extract title, headings, and main content."""
    soup = _create_soup(html)

    resolved_title = (title or "").strip()
    if not resolved_title and soup.title and soup.title.string:
        resolved_title = soup.title.string.strip()
    if not resolved_title:
        resolved_title = url

    for tag_name in NOISE_TAGS:
        for element in soup.find_all(tag_name):
            element.decompose()

    main_container = (
        soup.find("main")
        or soup.find("article")
        or soup.find(attrs={"role": "main"})
        or soup.body
        or soup
    )

    headings: list[str] = []
    seen_headings: set[str] = set()
    for heading_tag in main_container.find_all(["h1", "h2", "h3", "h4"]):
        heading_text = clean_text(heading_tag.get_text(" ", strip=True))
        if heading_text and heading_text not in seen_headings:
            seen_headings.add(heading_text)
            headings.append(heading_text)

    raw_text = main_container.get_text(separator="\n")
    normalized_content = clean_text(raw_text)

    return ExtractedWebpage(
        url=url.strip(),
        title=resolved_title,
        content=normalized_content,
        headings=headings[:40],
    )


def normalize_extracted_content(
    url: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    html: Optional[str] = None,
    headings: Optional[list[str]] = None,
) -> ExtractedWebpage:
    """Normalize content sent directly from the Chrome extension or raw HTML."""
    if html and not (content and content.strip()):
        extracted = extract_from_html(html=html, url=url, title=title)
        if headings:
            merged_headings = list(dict.fromkeys([*headings, *extracted.headings]))
            extracted.headings = merged_headings[:40]
        return extracted

    cleaned_content = clean_text(content or "")
    cleaned_headings = [
        clean_text(h) for h in (headings or []) if clean_text(h)
    ]
    resolved_title = (title or "").strip() or url.strip()

    return ExtractedWebpage(
        url=url.strip(),
        title=resolved_title,
        content=cleaned_content,
        headings=list(dict.fromkeys(cleaned_headings))[:40],
    )


async def fetch_and_extract_url(url: str, timeout: float = 20.0) -> ExtractedWebpage:
    """Fetch a webpage by URL and extract cleaned content using BeautifulSoup / WebBaseLoader."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
    }
    async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return extract_from_html(html=response.text, url=str(response.url))
