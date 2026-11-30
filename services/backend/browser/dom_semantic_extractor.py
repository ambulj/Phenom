"""
Semantic DOM Decomposer & Visual Layout Extractor (Milestone 55.0 - Phase 2).
Provides:
1. High-speed DOM cleaning stripping cookie banners, ads, headers, footers, and overlays.
2. Semantic HTML-to-Markdown conversion preserving headings, paragraphs, lists, and tables.
3. Interactive element coordinate mapper identifying actionable buttons, links, inputs, and bounding boxes.
"""

import re
from typing import List, Dict, Any, Tuple, Optional
from bs4 import BeautifulSoup, Tag, NavigableString

from playwright.async_api import Page

from services.backend.schemas.browser_copilot import (
    BoundingBox,
    InteractiveElement,
    ExtractedContent,
    ExtractedInteractiveElements,
)


# Selectors and patterns for stripping boilerplate and clutter
BOILERPLATE_TAGS = {"script", "style", "noscript", "svg", "iframe", "head", "object", "embed"}
CLUTTER_ROLE_PATTERNS = {"banner", "navigation", "contentinfo", "complementary"}
CLUTTER_CLASS_ID_REGEX = re.compile(
    r"(cookie|consent|banner|ad-|ads-|advertisement|sidebar|modal-backdrop|popup|widget-banner|newsletter)",
    re.IGNORECASE
)


class DOMSemanticExtractor:
    """Cleans DOM trees, converts content into structured Markdown, and maps interactive elements."""

    @staticmethod
    def clean_html(raw_html: str) -> Tuple[BeautifulSoup, int, List[str]]:
        """
        Strip clutter tags and boilerplate containers while identifying main content.
        Returns: (cleaned_soup, clutter_removed_nodes, list_of_headings)
        """
        soup = BeautifulSoup(raw_html, "html.parser")
        clutter_count = 0

        # 1. Remove non-content tags
        for tag in soup.find_all(list(BOILERPLATE_TAGS)):
            tag.decompose()
            clutter_count += 1

        # 2. Remove semantic boilerplate tags: header, footer, nav, aside
        for tag in soup.find_all(["header", "footer", "nav", "aside"]):
            tag.decompose()
            clutter_count += 1

        # 3. Remove clutter by role attribute
        for role in CLUTTER_ROLE_PATTERNS:
            for tag in soup.find_all(attrs={"role": role}):
                tag.decompose()
                clutter_count += 1

        # 4. Remove elements with clutter class or id
        for tag in soup.find_all(True):
            if not isinstance(tag, Tag) or not hasattr(tag, "attrs") or tag.attrs is None:
                continue
            raw_class = tag.attrs.get("class", [])
            classes = " ".join(raw_class) if isinstance(raw_class, list) else str(raw_class or "")
            tag_id = str(tag.attrs.get("id", "") or "")
            if CLUTTER_CLASS_ID_REGEX.search(classes) or CLUTTER_CLASS_ID_REGEX.search(tag_id):
                tag.decompose()
                clutter_count += 1

        # 5. Extract heading outlines
        headings: List[str] = []
        for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
            text = h.get_text(strip=True)
            if text:
                level = h.name
                headings.append(f"{level.upper()}: {text}")

        # 6. Locate main content container if available
        main_container = soup.find(["article", "main"]) or soup.find(id=re.compile(r"(main|content)", re.I))
        if main_container and isinstance(main_container, Tag):
            return main_container, clutter_count, headings

        body = soup.find("body")
        if body and isinstance(body, Tag):
            return body, clutter_count, headings

        return soup, clutter_count, headings

    @classmethod
    def _render_inline(cls, node) -> str:
        """Render inline elements (links, bold, italics, code) into Markdown."""
        if isinstance(node, NavigableString):
            return str(node)
        if not isinstance(node, Tag):
            return ""

        tag = node.name.lower()
        inner = "".join(cls._render_inline(child) for child in node.children)

        if tag == "a":
            href = node.attrs.get("href", "") if hasattr(node, "attrs") and node.attrs else ""
            clean_inner = inner.strip()
            if clean_inner and href:
                return f" [{clean_inner}]({href}) "
            return f" {clean_inner} " if clean_inner else ""

        if tag in ["strong", "b"]:
            clean_inner = inner.strip()
            return f" **{clean_inner}** " if clean_inner else ""

        if tag in ["em", "i"]:
            clean_inner = inner.strip()
            return f" *{clean_inner}* " if clean_inner else ""

        if tag == "code":
            clean_inner = inner.strip()
            return f" `{clean_inner}` " if clean_inner else ""

        return inner

    @classmethod
    def convert_to_markdown(cls, soup_node: Tag) -> str:
        """
        Convert cleaned BeautifulSoup node into clean, well-formatted Markdown text.
        """
        lines: List[str] = []

        def _traverse(node):
            if isinstance(node, NavigableString):
                text = str(node).strip()
                if text:
                    lines.append(f" {text} ")
                return

            if not isinstance(node, Tag):
                return

            tag = node.name.lower()

            if tag in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                level = int(tag[1])
                heading_text = cls._render_inline(node).strip()
                if heading_text:
                    lines.append(f"\n\n{'#' * level} {heading_text}\n\n")
                return

            if tag == "p":
                p_text = cls._render_inline(node).strip()
                if p_text:
                    lines.append(f"\n\n{p_text}\n\n")
                return

            if tag in ["ul", "ol"]:
                lines.append("\n\n")
                idx = 1
                for li in node.find_all("li", recursive=False):
                    li_text = cls._render_inline(li).strip()
                    if li_text:
                        prefix = f"{idx}." if tag == "ol" else "-"
                        lines.append(f"{prefix} {li_text}\n")
                        idx += 1
                lines.append("\n")
                return

            if tag == "table":
                lines.append("\n\n")
                rows = node.find_all("tr")
                if rows:
                    first_row = rows[0]
                    headers = [cls._render_inline(th).strip() for th in first_row.find_all(["th", "td"])]
                    if headers:
                        lines.append("| " + " | ".join(headers) + " |\n")
                        lines.append("| " + " | ".join(["---"] * len(headers)) + " |\n")
                        start_row = 1
                    else:
                        start_row = 0

                    for r in rows[start_row:]:
                        cols = [cls._render_inline(td).strip() for td in r.find_all(["td", "th"])]
                        if cols:
                            if headers and len(cols) < len(headers):
                                cols.extend([""] * (len(headers) - len(cols)))
                            lines.append("| " + " | ".join(cols[:len(headers) if headers else len(cols)]) + " |\n")
                lines.append("\n")
                return

            if tag == "blockquote":
                q_text = cls._render_inline(node).strip()
                if q_text:
                    lines.append(f"\n\n> {q_text}\n\n")
                return

            if tag in ["pre", "code"]:
                code_text = node.get_text(strip=True)
                if code_text:
                    if tag == "pre" or "\n" in code_text:
                        lines.append(f"\n\n```\n{code_text}\n```\n\n")
                    else:
                        lines.append(f" `{code_text}` ")
                return

            # Generic container - recurse into children
            for child in node.children:
                _traverse(child)

        _traverse(soup_node)

        raw_md = "".join(lines)
        # Normalize redundant newlines (max 2 consecutive newlines)
        cleaned_md = re.sub(r"\n{3,}", "\n\n", raw_md).strip()
        # Clean multi-spaces inside lines
        cleaned_md = re.sub(r"[ \t]+", " ", cleaned_md)
        return cleaned_md

    @classmethod
    def extract_content(cls, raw_html: str, url: str = "", title: str = "") -> ExtractedContent:
        """
        Clean raw HTML and convert it into structured Markdown with extracted headings.
        """
        cleaned_node, clutter_count, headings = cls.clean_html(raw_html)
        markdown_text = cls.convert_to_markdown(cleaned_node)

        return ExtractedContent(
            url=url,
            title=title,
            markdown=markdown_text,
            headings=headings,
            extracted_length_chars=len(markdown_text),
            clutter_removed_nodes=clutter_count,
        )

    @classmethod
    async def extract_interactive_elements(cls, page: Page) -> ExtractedInteractiveElements:
        """
        Execute in-browser evaluation to map actionable elements (buttons, links, inputs)
        with coordinates and CSS selectors.
        """
        raw_elements: List[Dict[str, Any]] = await page.evaluate(
            """() => {
                const results = [];
                const interactiveSelectors = [
                    'button',
                    'a[href]',
                    'input:not([type="hidden"])',
                    'select',
                    'textarea',
                    '[role="button"]',
                    '[role="link"]',
                    '[tabindex="0"]'
                ];
                
                const elements = document.querySelectorAll(interactiveSelectors.join(','));
                let idx = 0;
                
                for (const el of elements) {
                    const rect = el.getBoundingClientRect();
                    const style = window.getComputedStyle(el);
                    
                    // Filter out invisible, off-screen, or zero-sized elements
                    if (
                        rect.width <= 0 ||
                        rect.height <= 0 ||
                        style.visibility === 'hidden' ||
                        style.display === 'none' ||
                        style.opacity === '0' ||
                        rect.bottom < 0 ||
                        rect.top > window.innerHeight
                    ) {
                        continue;
                    }
                    
                    // Determine tag and type
                    const tagName = el.tagName.toLowerCase();
                    let elementType = tagName;
                    if (tagName === 'a') elementType = 'link';
                    if (tagName === 'input') elementType = el.type || 'input';
                    if (el.getAttribute('role') === 'button') elementType = 'button';
                    
                    // Determine label
                    let label = (
                        el.innerText ||
                        el.getAttribute('aria-label') ||
                        el.getAttribute('title') ||
                        el.getAttribute('value') ||
                        el.getAttribute('alt') ||
                        ''
                    ).trim();
                    
                    if (label.length > 80) {
                        label = label.substring(0, 80) + '...';
                    }
                    
                    // Generate selector
                    let selector = tagName;
                    if (el.id) {
                        selector = `#${CSS.escape(el.id)}`;
                    } else if (el.name) {
                        selector = `${tagName}[name="${CSS.escape(el.name)}"]`;
                    } else if (el.className && typeof el.className === 'string') {
                        const firstClass = el.className.trim().split(/\\s+/)[0];
                        if (firstClass && !firstClass.startsWith('css-') && !firstClass.includes(':')) {
                            selector = `${tagName}.${CSS.escape(firstClass)}`;
                        }
                    }
                    
                    results.push({
                        index: idx++,
                        tag_name: tagName,
                        element_type: elementType,
                        selector: selector,
                        text_label: label,
                        placeholder: el.getAttribute('placeholder') || null,
                        is_visible: true,
                        is_clickable: !el.disabled,
                        bounding_box: {
                            x: Math.round(rect.x),
                            y: Math.round(rect.y),
                            width: Math.round(rect.width),
                            height: Math.round(rect.height)
                        }
                    });
                    
                    // Cap at 150 elements for performance
                    if (results.length >= 150) break;
                }
                return results;
            }"""
        )

        elements: List[InteractiveElement] = []
        for raw in raw_elements:
            bbox = BoundingBox(
                x=float(raw["bounding_box"]["x"]),
                y=float(raw["bounding_box"]["y"]),
                width=float(raw["bounding_box"]["width"]),
                height=float(raw["bounding_box"]["height"]),
            )
            elements.append(
                InteractiveElement(
                    index=raw["index"],
                    tag_name=raw["tag_name"],
                    element_type=raw["element_type"],
                    selector=raw["selector"],
                    text_label=raw["text_label"],
                    placeholder=raw.get("placeholder"),
                    is_visible=raw["is_visible"],
                    is_clickable=raw["is_clickable"],
                    bounding_box=bbox,
                )
            )

        current_url = page.url
        return ExtractedInteractiveElements(
            url=current_url,
            total_elements=len(elements),
            elements=elements,
        )


# Global extractor helper
dom_extractor = DOMSemanticExtractor()
