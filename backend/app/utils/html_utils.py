import re
import logging
from typing import List
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Block-level tags that typically start on a new line in rendered text.
BLOCK_TAGS = {
    'h1','h2','h3','h4','h5','h6',
    'p','div','section','article','header','footer','main',
    'nav','ul','ol','li','table','thead','tbody','tfoot','tr','td','th','blockquote'
}


def clean_html(html: str) -> str:
    """
    Strip out noise from HTML for diffing:
      - Remove <script>, <style>, comments
      - Drop timestamp meta tags
      - Remove dynamic IDs/attributes
      - Normalize whitespace
      - Prune empty elements
    Returns cleaned HTML string.
    """
    if not html or not html.strip():
        return ''

    soup = BeautifulSoup(html, 'html.parser')

    # 1) Remove scripts, styles, and comments
    for tag in soup(['script', 'style']):
        tag.decompose()
    for comment in soup.find_all(string=lambda txt: isinstance(txt, Comment)):
        comment.extract()

    # 2) Drop timestamp-related meta tags (date/modified/updated/etc.)
    for meta in soup.find_all('meta'):
        name = (meta.get('name') or '').lower()
        prop = (meta.get('property') or '').lower()
        if re.search(r'date|time|timestamp|modified|created|updated', name + prop):
            meta.decompose()

    # 3) Remove dynamic IDs and PII-like attributes
    for tag in soup.find_all(attrs={'id': True}):
        if re.search(r'\d', tag['id']):
            del tag['id']
    # Common framework/test attributes that add noise for diffs        
    dynamic_attrs = ['data-reactid','data-testid','data-cy','data-v-']
    for tag in soup.find_all():
        for attr in dynamic_attrs:
            tag.attrs.pop(attr, None)

    # 4) Normalize whitespace in text nodes:
    #    - strip leading/trailing whitespace
    #    - collapse multiple spaces/newlines to a single space
    for node in soup.find_all(string=True):
        if not isinstance(node, NavigableString):
            continue
        text = node.strip()
        if not text:
            node.extract()
        else:
            node.replace_with(re.sub(r'\s+', ' ', text))

    # 5) Recursively remove empty tags 
    def prune(el: Tag):
        for child in list(el.contents):
            if isinstance(child, Tag):
                prune(child)
        # remove if no meaningful text or children
        if el.name and not el.get_text(strip=True) and not any(isinstance(c, Tag) for c in el.contents):
            el.decompose()
    prune(soup)

    return str(soup)


def format_html_for_diff_display(html: str) -> str:
    """
    Render cleaned HTML as markdown-like text for diff display:
      - Headings -> '#'
      - Paragraphs separated by blank lines
      - Lists with '-' or '1.'
      - Links formatted as [text](url)
      - Tables rendered as markdown tables

    Returns:
        str: Markdown-like text suitable for line-based diffing.
    """
    cleaned = clean_html(html)
    if not cleaned:
        return ''
    soup = BeautifulSoup(cleaned, 'html.parser')
    # Prefer <main>, otherwise fallback to <body> or whole document
    container = soup.find('main') or soup.body or soup

    lines: List[str] = []

    def walk(node, indent: int = 0):
        for el in node.children:
            # Text node
            if isinstance(el, NavigableString):
                txt = el.strip()
                if txt:
                    lines.append('  ' * indent + txt)
                continue
            # Only process element nodes
            if not isinstance(el, Tag):
                continue

            tag = el.name.lower()
            text = el.get_text(' ', strip=True)

            if tag in ('h1','h2','h3','h4','h5','h6'):
                level = int(tag[1])
                lines.append(f"{'#'*level} {text}")
                lines.append('')
            elif tag == 'p':
                if text:
                    lines.append(text)
                    lines.append('')
            elif tag in ('ul','ol'):
                for idx, li in enumerate(el.find_all('li', recursive=False), start=1):
                    prefix = '-' if tag=='ul' else f'{idx}.'
                    li_text = li.get_text(' ', strip=True)
                    lines.append('  '*indent + f"{prefix} {li_text}")
                     # Walk deeper to catch nested lists
                    walk(li, indent+1)
                lines.append('')
            elif tag == 'a':
                href = el.get('href','')
                lines.append('  '*indent + f"[{text}]({href})")
            elif tag == 'table':
                # Build markdown table
                rows = []
                for tr in el.find_all('tr'):
                    cells = [td.get_text(' ',strip=True) for td in tr.find_all(['th','td'])]
                    rows.append(cells)
                if rows:
                    header = rows[0]
                    sep = ['---'] * len(header)
                    lines.append('| ' + ' | '.join(header) + ' |')
                    lines.append('| ' + ' | '.join(sep) + ' |')
                    for row in rows[1:]:
                        lines.append('| ' + ' | '.join(row) + ' |')
                    lines.append('')
            else:
                # Recurse into other elements
                walk(el, indent)

    walk(container)

    # Collapse consecutive blank lines to a single blank line
    result: List[str] = []
    prev_blank = False
    for l in lines:
        if not l.strip():
            if not prev_blank:
                result.append('')
            prev_blank = True
        else:
            result.append(l)
            prev_blank = False

    return '\n'.join(result).strip()


def extract_text_content(html: str) -> str:
    """
    Extract and normalize plain text from HTML.

    Steps:
      - Clean the HTML (remove scripts/styles/empty nodes/etc.)
      - Join all text nodes with single spaces
      - Collapse consecutive whitespace
    """
    cleaned = clean_html(html)
    soup = BeautifulSoup(cleaned, 'html.parser')
    text = ' '.join(soup.stripped_strings)
    return re.sub(r'\s+', ' ', text).strip()


def get_html_structure(html: str) -> str:
    """
    Produce a simple tag hierarchy string for structural diffing.

    Returns:
        str: Multi-line string with opening/closing tags and indentation.
    """
    cleaned = clean_html(html)
    soup = BeautifulSoup(cleaned, 'html.parser')
    lines: List[str] = []

    def walk(el: Tag, indent: int = 0):
        for child in el.children:
            if isinstance(child, Tag):
                lines.append('  '*indent + f'<{child.name}>')
                walk(child, indent+1)
                lines.append('  '*indent + f'</{child.name}>')

    walk(soup)
    return '\n'.join(lines)
