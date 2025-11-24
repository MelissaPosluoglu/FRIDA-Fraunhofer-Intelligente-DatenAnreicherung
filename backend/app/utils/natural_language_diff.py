# /app/utils/natural_language_diff.py

import os
import hashlib
import re
import logging
from collections import Counter
from bs4 import BeautifulSoup, NavigableString
from difflib import SequenceMatcher
from unidecode import unidecode
from app.config import settings
import ollama

# --- Logging Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Configuration (reads from app settings/environment) ---
OLLAMA_HOST = settings.OLLAMA_HOST
if OLLAMA_HOST:
    logger.info(f"Using Ollama host: {OLLAMA_HOST}")
    os.environ['OLLAMA_HOST'] = OLLAMA_HOST

MODEL_NAME = settings.OLLAMA_MODEL
if MODEL_NAME:
    logger.info(f"Using Ollama model: {MODEL_NAME}")


# --- Prompts for the final AI synthesis ---

# Prompt used when only a few changes were detected
PROMPT_FEW_CHANGES = """
### ROLE ###
You are an Expert Content Editor and Forensic Analyst. Your task is to provide a detailed, narrative report on a small number of specific content changes.

### CONTEXT ###
You will be given a pre-grouped list of changes identified between two versions of a document. Since there are only a few changes, the user needs a detailed explanation that interprets the meaning of each change.

### TASK ###
Your **only** task is to write a **comprehensive, paragraph-based summary with thematic subheadings**.
1.  Start with a brief introductory sentence that summarizes the overall nature of the changes.
2.  For each section (Context) where changes occurred, create a `###` subheading with that section's title.
3.  Under each subheading, write a narrative description of the changes. Explain what was added, removed, or modified and try to interpret the potential meaning or impact of the change.
4.  Combine closely related changes within the same section into a single, coherent paragraph.

### CRITICAL RULE ###
Your entire output MUST consist of ONLY the main heading, the primary summary subheading, and your narrative report structured with `###` subheadings for each affected section. **You must not create any bulleted lists.**

### INPUT ###
Here is the pre-grouped list of identified content changes:
{structured_summary}

### OUTPUT FORMAT ###
Your response must strictly adhere to this format:

# {change_count} content changes occurred

## Short summary of Changes
[Your brief introductory sentence goes here.]

## Thematic List of Affected Sections

### [Title of the first affected section]
[Your narrative description of the changes in this section goes here.]

### [Title of the second affected section]
[Your narrative description of the changes in this section goes here.]

### ...
"""

# Prompt used when many changes were detected
PROMPT_MANY_CHANGES = """
### ROLE ###
You are an Expert Technical Writer creating a high-level executive summary of a document revision.

### CONTEXT ###
You will be given a pre-grouped list of a large number of changes. The user does not want a list of every single change, but rather a high-level guide to which topics and sections were affected.

### TASK ###
Your **only** task is to write a two-part summary under a single heading:
1.  **Overview Paragraph:** Start with a flowing, narrative paragraph that summarizes the most important and impactful changes overall. Explain the main themes of the revision.
2.  **Thematic List of Affected Sections:** Following the overview paragraph, create a `###` subheading for each affected section (Context). For each section, briefly describe the *nature* of the change (e.g., "This section was heavily revised with new definitions", "Minor additions were made regarding deadlines", "This chapter was completely removed"). **You must not create any bulleted lists.**

### CRITICAL RULE ###
Your entire output MUST consist of ONLY the main heading, the summary subheading, the overview paragraph, the warning notice and the brief description for each subheading that follows it. **DO NOT** detail the specific old/new text from the input in your list.

### INPUT ###
Here is the pre-grouped list of identified content changes:
{structured_summary}

### OUTPUT FORMAT ###
Your response must strictly adhere to this format:

# {change_count} content changes occurred


## Short overview of Changes
[Your high-level overview paragraph goes here.]

## Thematic List of Affected Sections
**Warning:**
Due to the many changes, the following sections only show the most important categories where changes occurred. Furthermore, changes in these sections are highly summarized. For more details, use the Detailed Content Changes or compare the web pages in these sections manually.

### [Title of the second affected section]
[Brief description of the nature of changes in this section.]

### [Title of the second affected section]
[Your narrative description of the changes in this section goes here.]

### ...
"""

# --- Phase 0: Normalization & Helper Functions ---
def _normalize_text(text: str) -> str:
    """
    Aggressively cleans and normalizes text to eliminate irrelevant differences:
    - transliterate accents (unidecode)
    - add spacing around punctuation
    - collapse whitespace
    """
    if not text:
        return ""
    text = unidecode(text)
    text = re.sub(r'([.,;:\(\)])', r' \1 ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def _is_trivial_change(text1: str, text2: str) -> bool:
    """
    Return True if the difference between two strings is trivial
    (punctuation/whitespace only) by comparing alphanumerics only.
    """
    super_norm1 = re.sub(r'[^a-zA-Z0-9]', '', text1).lower()
    super_norm2 = re.sub(r'[^a-zA-Z0-9]', '', text2).lower()
    return super_norm1 == super_norm2


# --- Phase 1: Element Extraction ---
def extract_structured_elements(html: str) -> list:
    """
    Extracts structured element objects using a "leaf node" strategy.
    It identifies the smallest meaningful content-bearing tags, avoiding large containers.
    """
    soup = BeautifulSoup(html, 'lxml')
    elements = []

    main_content_area = soup.find('main') or soup.find('article')
    if not main_content_area:
        logger.warning("   - WARNING: No <main> or <article> tag found. Falling back to <body>.")
        main_content_area = soup.body if soup.body else soup

    # Define all tags that could potentially hold content.
    CONTENT_TAGS = ['p', 'h1', 'h2', 'h3', 'h4', 'li', 'td', 'div']
    
    # 1. Collect all potential candidate tags.
    candidates = main_content_area.find_all(CONTENT_TAGS)
    
    # 2. Keep only leaves (no immediate child in CONTENT_TAGS) and non-empty text
    leaf_nodes = []
    for tag in candidates:
        if not tag.find(CONTENT_TAGS, recursive=False):
            text_content = tag.get_text(strip=True)
            if text_content:
                leaf_nodes.append(tag)

    # 3) Build element cards with nearest heading context
    for tag in leaf_nodes:
        initial_text = tag.get_text(separator=" ", strip=True)
        normalized_text = _normalize_text(initial_text)
        
        if not normalized_text:
            continue

        h3 = tag.find_previous('h3')
        h2 = tag.find_previous('h2')
        h1 = tag.find_previous('h1')
        
        context_text = "N/A"
        if h3:
            context_text = h3.get_text(strip=True)
        elif h2:
            context_text = h2.get_text(strip=True)
        elif h1:
            context_text = h1.get_text(strip=True)
        
        normalized_context = _normalize_text(context_text)

        element_card = {
            "typ": tag.name, # tag name
            "text": normalized_text, # normalized leaf text
            "hash": hashlib.sha256(normalized_text.encode('utf-8')).hexdigest(),
            "kontext": normalized_context, # nearest heading text
            "original_text": initial_text  # original (un-normalized) text
        }
        elements.append(element_card)
            
    return elements

# --- Phase 2: Structure Comparison ---
def compare_structures(elements_old: list, elements_new: list) -> list:
    """
    Compares two lists of structured elements, with checks for trivial modifications.
    """
    change_list = []

    # Track duplicates using a counter for hashes in the new list
    new_hashes_counter = Counter(el['hash'] for el in elements_new)
    # Map last occurrence of each hash to an element (for stable matching)
    new_elements_map = {el['hash']: el for el in reversed(elements_new)}
    remaining_old = []
    
    # Pass 1: match exact same text (by hash). Detect MOVED/STRUCTURE_CHANGED.
    for old_el in elements_old:
        el_hash = old_el['hash']
        if new_hashes_counter.get(el_hash, 0) > 0:
            new_hashes_counter[el_hash] -= 1
            new_el = new_elements_map[el_hash]
            if old_el['kontext'] != new_el['kontext']:
                change_list.append({"typ": "MOVED", "element": old_el, "neuer_kontext": new_el['kontext']})
            if old_el['typ'] != new_el['typ']:
                 change_list.append({"typ": "STRUCTURE_CHANGED", "alt": old_el, "neu": new_el})
        else:
            remaining_old.append(old_el)
    
    # Build list of new elements that were not exact-matched above
    remaining_new = []
    for el in elements_new:
        if new_hashes_counter.get(el['hash'], 0) > 0:
            remaining_new.append(el)
            new_hashes_counter[el['hash']] -= 1
    
    # Pass 2: try fuzzy matching (same tag type + high textual similarity)
    unmatched_old = []
    for old_el in remaining_old:
        best_match, highest_similarity = None, 0.0
        if old_el['typ'] not in ['p', 'li', 'h1', 'h2', 'h3', 'h4', 'td', 'div']:
            unmatched_old.append(old_el)
            continue
        
        for new_el in remaining_new:
            if new_el['typ'] == old_el['typ']:
                similarity = SequenceMatcher(None, old_el['text'], new_el['text']).ratio()
                if similarity > highest_similarity:
                    highest_similarity = similarity
                    best_match = new_el
        
        if highest_similarity > 0.85:
            if best_match in remaining_new:
                remaining_new.remove(best_match)
            
            if not _is_trivial_change(old_el['text'], best_match['text']):
                change_list.append({"typ": "MODIFIED", "alt": old_el, "neu": best_match})
        else:
            unmatched_old.append(old_el)
    
    # Remaining unmatched items are removals/additions
    for old_el in unmatched_old:
        change_list.append({"typ": "REMOVED", "element": old_el})
    
    for new_el in remaining_new:
        change_list.append({"typ": "ADDED", "element": new_el})

    return change_list


# --- Phase 3: Interpretation & Formatting for AI ---
def analyze_and_format_diffs(change_list: list) -> (str, int):
    """
    Groups changes by context and formats them into a structured summary for the AI.
    Also returns the count of relevant content changes.

    Returns:
        tuple[str, int]: (structured_summary_text, number_of_content_changes)
    """
    if not change_list:
        return "No content changes detected.", 0
    
    # We only count/describe content-bearing changes
    content_changes = [c for c in change_list if c['typ'] in ["ADDED", "REMOVED", "MODIFIED"]]
    if not content_changes:
        return "No relevant content changes detected.", 0

    # Group changes by their context (section/header)
    changes_by_context = {}
    for change in content_changes:
        context = "General Changes"
        if change['typ'] in ["ADDED", "REMOVED"]:
            context = change['element']['kontext']
        elif change['typ'] == "MODIFIED":
            context = change['alt']['kontext']
        
        if context not in changes_by_context:
            changes_by_context[context] = []
        changes_by_context[context].append(change)

    # Format the grouped changes into a string for the AI prompt
    report_sections = []
    for context, changes in changes_by_context.items():
        section_str = f"--- Changes in Context: '{context}' ---\n"
        for change in changes:
            if change['typ'] == "ADDED":
                el = change['element']
                section_str += f"Type: ADDED | Text: \"{el.get('original_text', el['text'])}\"\n"
            elif change['typ'] == "REMOVED":
                el = change['element']
                section_str += f"Type: REMOVED | Text: \"{el.get('original_text', el['text'])}\"\n"
            elif change['typ'] == "MODIFIED":
                alt_el = change['alt']
                neu_el = change['neu']
                section_str += f"Type: MODIFIED | Old Text: \"{alt_el.get('original_text', alt_el['text'])}\" | New Text: \"{neu_el.get('original_text', neu_el['text'])}\"\n"
        report_sections.append(section_str)

    return "\n".join(report_sections), len(content_changes)


# --- Phase 4: Final Report Generation with AI ---
def generate_final_report(structured_summary: str, change_count: int):
    """
    Selects the appropriate prompt based on the number of changes,
    calls the AI model, and returns the final, formatted Markdown report.
    """
    if "No content changes detected" in structured_summary:
        return "No significant differences were found between the two HTML files."

    CHANGE_THRESHOLD = 15  # Threshold to switch between detailed and thematic summary

    if change_count < CHANGE_THRESHOLD:
        prompt_template = PROMPT_FEW_CHANGES
    else:
        prompt_template = PROMPT_MANY_CHANGES

    prompt = prompt_template.format(
        structured_summary=structured_summary,
        change_count=change_count
    )

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.2} 
        )
        report = response['message']['content']
        # Remove potential thinking/hidden annotations sometimes returned by models
        report = re.sub(r"<think>.*?</think>", "", report, flags=re.DOTALL | re.IGNORECASE)
        report = re.sub(r"^<\|im_start\|>think.*$", "", report, flags=re.MULTILINE | re.IGNORECASE)
        report = re.sub(r'^[ \t]*•', '- ', report, flags=re.MULTILINE) # normalize bullets if any slipped in
        return report.strip()
    except Exception as e:
        # Propagate a clear error for upstream handling
        raise Exception(f"Failed to synthesize report with AI: {e}")

# --- Main Orchestrator Function  ---
def natural_language_summary(html_old: str, html_new: str) -> dict:
    """
    Orchestrates the entire diffing process: extract, compare, format, and report.
    """

    logger.info("-> Phase 1: Extracting and normalizing relevant elements...")
    elements_old = extract_structured_elements(html_old)
    elements_new = extract_structured_elements(html_new)
    logger.info(f"   - Old version: {len(elements_old)} relevant elements found.")
    logger.info(f"   - New version: {len(elements_new)} relevant elements found.")

    logger.info("-> Phase 2: Comparing structures to find raw changes...")
    structured_diffs = compare_structures(elements_old, elements_new)
    logger.info(f"   - {len(structured_diffs)} raw, structured changes identified.")

    logger.info("-> Phase 3: Analyzing and formatting diffs for the AI prompt...")
    technical_summary, change_count = analyze_and_format_diffs(structured_diffs)
    logger.info(f"   - Technical summary for AI created with {change_count} content changes.")

    logger.info("-> Phase 4: Generating the final report with the AI...")
    final_report = generate_final_report(technical_summary, change_count)
    logger.info(f"   - Final report successfully generated.")
    
    logger.info("\nPROCESS COMPLETE.")

    return {
        "raw_diffs": structured_diffs,
        "final_report": final_report
    }
