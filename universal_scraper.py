"""
Universal Web Scraper — Works on ANY URL
=========================================
Usage:
    python universal_scraper.py <URL>
    python universal_scraper.py <URL> --output my_file.md
    python universal_scraper.py  (will prompt for URL)

Features:
  - Full page scrape with progressive scrolling
  - Auto-discovers interactive elements (tabs, accordions, modals,
    "read more" buttons) via JavaScript — no hardcoded selectors
  - Clicks each discovered interactive element to capture hidden content
  - Auto-detects page language and translates everything to English
  - Generic LLM extraction that adapts to whatever the page is about
  - Auto-names the output file from the URL slug
  - Saves a comprehensive English Markdown file
"""

import os
import sys
import re
import time
import json
import argparse
from urllib.parse import urlparse, unquote
from dotenv import load_dotenv
from firecrawl import Firecrawl

# ─────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────
load_dotenv()
API_KEY = os.getenv("FIRECRAWL_API_KEY")
if not API_KEY:
    raise ValueError("FIRECRAWL_API_KEY not set. Add it to your .env file.")

# Parse arguments
parser = argparse.ArgumentParser(description="Universal Firecrawl scraper — works on any URL.")
parser.add_argument("url", nargs="?", help="URL to scrape")
parser.add_argument("--output", "-o", help="Output markdown filename (auto-generated if omitted)")
parser.add_argument("--max-interactions", "-m", type=int, default=20,
                    help="Max interactive elements to click (default: 20)")
parser.add_argument("--translate", "-t", action="store_true", default=True,
                    help="Translate non-English content to English (default: True)")
args = parser.parse_args()

URL = args.url or input("Enter the URL to scrape: ").strip()
if not URL.startswith("http"):
    URL = "https://" + URL

MAX_INTERACTIONS = args.max_interactions

# Auto-generate output filename from URL
def url_to_filename(url: str) -> str:
    parsed = urlparse(url)
    path = unquote(parsed.path).strip("/")
    slug = re.sub(r"[^\w\-]", "_", path)
    slug = re.sub(r"_+", "_", slug).strip("_")
    hostname = parsed.hostname.replace("www.", "").replace(".", "_")
    name = f"{hostname}_{slug}" if slug else hostname
    return name[:100] + ".md"

OUTPUT_FILE = args.output or url_to_filename(URL)

print(f"\n{'=' * 65}")
print(f"  Universal Scraper — Firecrawl v4")
print(f"{'=' * 65}")
print(f"  URL    : {URL}")
print(f"  Output : {OUTPUT_FILE}")
print(f"  Max interactions: {MAX_INTERACTIONS}")
print(f"{'=' * 65}\n")

app = Firecrawl(api_key=API_KEY)

# ─────────────────────────────────────────────────────────────────────
# PHASE 1: Full Page Scrape (scroll all the way down to trigger lazy loads)
# ─────────────────────────────────────────────────────────────────────
print("PHASE 1: Full page scrape...")
print("-" * 45)

phase1 = app.scrape(
    URL,
    formats=["markdown"],
    only_main_content=False,
    wait_for=4000,
    actions=[
        {"type": "scroll", "direction": "down", "amount": 800},
        {"type": "wait",   "milliseconds": 1200},
        {"type": "scroll", "direction": "down", "amount": 1800},
        {"type": "wait",   "milliseconds": 1200},
        {"type": "scroll", "direction": "down", "amount": 3000},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 5000},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 8000},
        {"type": "wait",   "milliseconds": 2000},
    ],
)

main_markdown = getattr(phase1, "markdown", "") or ""
if isinstance(phase1, dict):
    main_markdown = phase1.get("markdown", "")

print(f"  ✓ Phase 1 done. {len(main_markdown):,} characters captured.")

# ─────────────────────────────────────────────────────────────────────
# PHASE 2: Discover Interactive Elements via JavaScript
# ─────────────────────────────────────────────────────────────────────
print("\nPHASE 2: Discovering interactive elements via JavaScript...")
print("-" * 45)

# We inject JavaScript to enumerate ALL interactive/collapsible elements on the page.
# This is the key to making the scraper generic — we let the browser tell us what's clickable.
JS_DISCOVER = """
(function() {
  var results = [];
  var seen = new Set();

  // Candidate selectors that typically hide content behind interactions
  var selectors = [
    // Accordions / expandable sections
    '[data-toggle="collapse"]', '[data-bs-toggle="collapse"]',
    '.accordion-button', '.accordion-header', '.accordion-toggle',
    '[aria-expanded]', '.collapse-trigger', '.expandable',

    // Tabs
    '[role="tab"]', '.tab-item', '.tab-link', '.nav-link',
    '[data-tab]', '[data-index]', '.tab',

    // Modal / popup triggers
    '[data-toggle="modal"]', '[data-bs-toggle="modal"]',
    '[data-target]', '.modal-trigger', '.popup-trigger',

    // Generic "more" buttons
    '.read-more', '.show-more', '.more-detail', '.btn-more',
    '.detail-btn', '.btn-detail', 'a[href="#"]',
    '[class*="more"]', '[class*="detail"]', '[class*="expand"]',
    '[class*="toggle"]', '[class*="show-"]',

    // FAQ items
    '.faq-question', '.faq-item .question', '.faq-toggle',
    '[class*="faq"]', 'details > summary',

    // Generic buttons that look interactive
    'button:not([type="submit"]):not([type="reset"])',
  ];

  selectors.forEach(function(sel) {
    try {
      var els = document.querySelectorAll(sel);
      els.forEach(function(el) {
        // Skip hidden, disabled, and very small elements (icons etc.)
        var rect = el.getBoundingClientRect();
        if (el.disabled || el.hidden) return;
        if (rect.width < 5 || rect.height < 5) return;  // too small

        // Build a unique key for deduplication
        var text = (el.innerText || el.textContent || '').trim().slice(0, 80);
        var tag  = el.tagName;
        var cls  = (el.className || '').slice(0, 60);
        var key  = tag + '|' + cls + '|' + text;
        if (seen.has(key)) return;
        seen.add(key);

        // Build CSS path (simple: use nth-of-type up to 3 levels)
        function cssPath(node) {
          var parts = []; var cur = node;
          for (var i = 0; i < 5 && cur && cur.tagName; i++) {
            var idx = 1;
            var sib = cur;
            while ((sib = sib.previousElementSibling)) { idx++; }
            parts.unshift(cur.tagName.toLowerCase() + ':nth-of-type(' + idx + ')');
            cur = cur.parentElement;
          }
          return parts.join(' > ');
        }

        results.push({
          selector: cssPath(el),
          text: text,
          tag: tag,
          class: cls,
          aria_expanded: el.getAttribute('aria-expanded'),
          data_toggle: el.getAttribute('data-toggle') || el.getAttribute('data-bs-toggle'),
          role: el.getAttribute('role'),
        });
      });
    } catch(e) {}
  });

  return JSON.stringify(results.slice(0, 60));  // cap at 60 candidates
})();
"""

discovered_elements = []
try:
    discovery_result = app.scrape(
        URL,
        formats=["markdown"],
        only_main_content=False,
        wait_for=3000,
        actions=[
            {"type": "scroll", "direction": "down", "amount": 500},
            {"type": "wait",   "milliseconds": 1000},
            {"type": "execute_javascript", "script": JS_DISCOVER},
            {"type": "wait",   "milliseconds": 500},
        ],
    )
    # Try to get JS result from action results
    raw = None
    if hasattr(discovery_result, "actions"):
        for act in (discovery_result.actions or []):
            if isinstance(act, dict) and act.get("result"):
                raw = act["result"]
                break
    elif isinstance(discovery_result, dict):
        for act in discovery_result.get("actions", []):
            if isinstance(act, dict) and act.get("result"):
                raw = act["result"]
                break

    if raw:
        try:
            discovered_elements = json.loads(raw) if isinstance(raw, str) else raw
            print(f"  ✓ Discovered {len(discovered_elements)} interactive elements via JavaScript.")
        except Exception:
            print("  ⚠ Could not parse JS discovery result — will use fallback selectors.")
    else:
        print("  ⚠ JS discovery returned nothing — will use fallback selectors.")

except Exception as e:
    print(f"  ⚠ JS discovery failed: {e}")

# ─────────────────────────────────────────────────────────────────────
# PHASE 3: Click Each Discovered Interactive Element
# ─────────────────────────────────────────────────────────────────────
print(f"\nPHASE 3: Clicking up to {MAX_INTERACTIONS} interactive elements...")
print("-" * 45)

# Fallback: generic selectors to try if JS discovery found nothing
FALLBACK_SELECTORS = [
    "details > summary",                    # native HTML5 details/summary
    "[aria-expanded='false']",              # collapsed accordions
    "[data-toggle='collapse']",
    "[data-bs-toggle='collapse']",
    ".accordion-button",
    "[role='tab']",
    "[data-toggle='modal']",
    ".read-more", ".show-more",
    "a[href='#']",
    "button",
]

interaction_contents = []
consecutive_empty = 0
MAX_CONSECUTIVE_EMPTY = 4

# Build click targets list
click_targets = []
if discovered_elements:
    for el in discovered_elements[:MAX_INTERACTIONS]:
        click_targets.append({
            "selector": el.get("selector", ""),
            "label":    el.get("text", "")[:50] or el.get("class", "")[:30]
        })
else:
    # Fallback: use index-based nth-of-type for each generic selector
    for sel in FALLBACK_SELECTORS:
        for n in range(1, 6):
            click_targets.append({
                "selector": f"{sel}:nth-of-type({n})",
                "label":    f"{sel} #{n}"
            })
    click_targets = click_targets[:MAX_INTERACTIONS]

for i, target in enumerate(click_targets):
    if consecutive_empty >= MAX_CONSECUTIVE_EMPTY:
        print(f"  Stopping after {MAX_CONSECUTIVE_EMPTY} consecutive empty results.")
        break

    selector = target["selector"]
    label    = target["label"] or selector[:40]

    try:
        print(f"  [{i+1}/{len(click_targets)}] Clicking: {label[:55]}...")

        result = app.scrape(
            URL,
            formats=["markdown"],
            only_main_content=False,
            wait_for=2000,
            actions=[
                {"type": "scroll", "direction": "down", "amount": 300},
                {"type": "wait",   "milliseconds": 800},
                {"type": "click",  "selector": selector},
                {"type": "wait",   "milliseconds": 2000},
                {"type": "scroll", "direction": "down", "amount": 800},
                {"type": "wait",   "milliseconds": 500},
                {"type": "scrape"},
            ],
        )

        md = getattr(result, "markdown", "") or ""
        if isinstance(result, dict):
            md = result.get("markdown", "")

        # Only keep if it differs meaningfully from the baseline
        if md and len(md) > 300:
            # Simple diff: check if there are substantially different lines
            baseline_lines = set(main_markdown.splitlines())
            new_lines = [l for l in md.splitlines() if l.strip() and l not in baseline_lines]
            new_content_size = sum(len(l) for l in new_lines)

            if new_content_size > 200:
                interaction_contents.append({
                    "index":   i + 1,
                    "label":   label,
                    "selector": selector,
                    "new_content": "\n".join(new_lines[:300]),  # cap each section
                    "full_content": md,
                })
                print(f"    ✓ {new_content_size:,} chars of new content captured.")
                consecutive_empty = 0
            else:
                print(f"    – No new content after clicking (same as baseline).")
                consecutive_empty += 1
        else:
            print(f"    – Empty result.")
            consecutive_empty += 1

        time.sleep(1.2)

    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ["selector", "element", "not found", "queryselector", "timeout"]):
            print(f"    – Element not found/clickable.")
        else:
            print(f"    ⚠ Error: {str(e)[:80]}")
        consecutive_empty += 1

print(f"\n  ✓ Phase 3 done. {len(interaction_contents)} interactions yielded new content.")

# ─────────────────────────────────────────────────────────────────────
# PHASE 4: Generic LLM Extraction — Adaptive to Any Page Type
# ─────────────────────────────────────────────────────────────────────
print("\nPHASE 4: LLM extraction (adaptive — translates if needed)...")
print("-" * 45)

GENERIC_EXTRACTION_PROMPT = f"""
You are analyzing the web page at: {URL}

Your tasks:
1. IDENTIFY: What type of page is this? (e.g., product page, credit card, insurance, article, landing page, etc.)
2. TRANSLATE: If any content is NOT in English, translate ALL of it to English.
3. EXTRACT: Pull out every piece of meaningful information on the page. Be exhaustive.
   Common sections to look for (not limited to these):
   - Product/service name, description, key highlights
   - Features and benefits (ALL of them, including those in expandable sections)
   - Pricing, fees, rates, percentages, limits, thresholds
   - Eligibility requirements, conditions, terms
   - How it works / step-by-step instructions
   - Comparison tables or data
   - Promotions, offers, validity periods
   - FAQs with full answers
   - Contact info, hotlines, links
   - Any legal or regulatory notes
   - Any call-to-action information
4. FORMAT: Return the extraction as a structured, comprehensive plain-text document.

IMPORTANT: Do NOT skip anything. If a section seems minor, include it anyway. 
Every number, rate, condition, partner name, and date matters.
If the page is in a non-English language, translate EVERYTHING.
"""

structured_extraction = None
try:
    extract_result = app.extract(
        urls=[URL],
        prompt=GENERIC_EXTRACTION_PROMPT,
        schema={
            "type": "object",
            "properties": {
                "page_type": {
                    "type": "string",
                    "description": "What kind of page is this (e.g., 'Credit Card Product Page', 'Insurance Details', 'Article', etc.)"
                },
                "page_language": {
                    "type": "string",
                    "description": "Primary language detected on the page (e.g., 'Thai', 'Vietnamese', 'English')"
                },
                "page_title": {
                    "type": "string",
                    "description": "The main title or product/service name of this page"
                },
                "summary": {
                    "type": "string",
                    "description": "A 2-3 sentence English summary of what this page is about"
                },
                "key_highlights": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "The most important features or selling points (translated to English)"
                },
                "all_sections": {
                    "type": "array",
                    "description": "ALL sections of the page as individual items",
                    "items": {
                        "type": "object",
                        "properties": {
                            "section_name": {
                                "type": "string",
                                "description": "Name/heading of this section (in English)"
                            },
                            "content": {
                                "type": "string",
                                "description": "Full content of this section, translated to English. Include ALL sub-items, numbers, conditions."
                            }
                        }
                    }
                },
                "structured_data": {
                    "type": "object",
                    "description": "Any structured/tabular data: fees, rates, limits, dates, requirements — as key-value pairs or tables",
                    "additionalProperties": {"type": "string"}
                },
                "links_and_documents": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label":   {"type": "string"},
                            "url":     {"type": "string"},
                            "purpose": {"type": "string"}
                        }
                    },
                    "description": "Important links, PDF downloads, application forms, etc."
                },
                "contact_info": {
                    "type": "object",
                    "properties": {
                        "phone":   {"type": "string"},
                        "email":   {"type": "string"},
                        "website": {"type": "string"},
                        "address": {"type": "string"},
                        "other":   {"type": "string"}
                    }
                },
                "faqs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"},
                            "answer":   {"type": "string"}
                        }
                    }
                },
                "promotions_or_offers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title":      {"type": "string"},
                            "details":    {"type": "string"},
                            "valid_until":{"type": "string"},
                            "link":       {"type": "string"}
                        }
                    }
                },
                "terms_and_conditions": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            }
        }
    )

    if hasattr(extract_result, "data"):
        structured_extraction = extract_result.data
    elif isinstance(extract_result, dict):
        structured_extraction = extract_result.get("data", extract_result)
    else:
        structured_extraction = extract_result

    if structured_extraction:
        print(f"  ✓ LLM extraction successful.")
        page_lang = (structured_extraction.get("page_language", "Unknown")
                     if isinstance(structured_extraction, dict) else "Unknown")
        page_type = (structured_extraction.get("page_type", "Unknown")
                     if isinstance(structured_extraction, dict) else "Unknown")
        print(f"    Page type    : {page_type}")
        print(f"    Page language: {page_lang}")
    else:
        print("  ⚠ LLM extraction returned no data.")

except Exception as e:
    print(f"  ⚠ LLM extraction failed: {e}")
    structured_extraction = None

# ─────────────────────────────────────────────────────────────────────
# PHASE 5: Compile Final Markdown Document
# ─────────────────────────────────────────────────────────────────────
print("\nPHASE 5: Compiling final Markdown document...")
print("-" * 45)

lines = []
timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

# Determine title
if structured_extraction and isinstance(structured_extraction, dict):
    doc_title = structured_extraction.get("page_title") or urlparse(URL).hostname
    page_type = structured_extraction.get("page_type", "")
    page_lang = structured_extraction.get("page_language", "")
else:
    doc_title = urlparse(URL).hostname
    page_type = ""
    page_lang = ""

lines.append(f"# {doc_title}")
if page_type:
    lines.append(f"*{page_type}*")
lines.append("")
lines.append(f"> **Source:** {URL}  ")
lines.append(f"> **Scraped:** {timestamp}  ")
if page_lang and page_lang.lower() not in ("english", "en"):
    lines.append(f"> **Original Language:** {page_lang} — translated to English  ")
lines.append("")
lines.append("---")
lines.append("")

# ── A: LLM Structured Output ──
if structured_extraction and isinstance(structured_extraction, dict):

    # Summary
    summary = structured_extraction.get("summary", "")
    if summary:
        lines.append("## 📌 Summary")
        lines.append("")
        lines.append(summary)
        lines.append("")
        lines.append("---")
        lines.append("")

    # Key Highlights
    highlights = structured_extraction.get("key_highlights", [])
    if highlights:
        lines.append("## ⭐ Key Highlights")
        lines.append("")
        for h in highlights:
            if h: lines.append(f"- {h}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # All Sections (the heart of the extraction)
    sections = structured_extraction.get("all_sections", [])
    if sections:
        lines.append("## 📋 All Page Sections")
        lines.append("")
        for sec in sections:
            if not isinstance(sec, dict): continue
            name    = sec.get("section_name", "")
            content = sec.get("content", "")
            if name:
                lines.append(f"### {name}")
                lines.append("")
            if content:
                lines.append(content)
                lines.append("")
        lines.append("---")
        lines.append("")

    # Structured / Tabular Data (rates, fees, limits, etc.)
    struct = structured_extraction.get("structured_data", {})
    if struct and isinstance(struct, dict):
        lines.append("## 📊 Structured Data (Rates, Fees, Limits)")
        lines.append("")
        lines.append("| Field | Value |")
        lines.append("|-------|-------|")
        for key, val in struct.items():
            if key and val:
                lines.append(f"| {key} | {val} |")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Links & Documents
    links = structured_extraction.get("links_and_documents", [])
    if links:
        lines.append("## 🔗 Important Links & Documents")
        lines.append("")
        for lnk in links:
            if not isinstance(lnk, dict): continue
            label   = lnk.get("label", "Link")
            url_val = lnk.get("url", "")
            purpose = lnk.get("purpose", "")
            if url_val:
                lines.append(f"- **[{label}]({url_val})**{' — ' + purpose if purpose else ''}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Promotions / Offers
    promotions = structured_extraction.get("promotions_or_offers", [])
    if promotions:
        lines.append("## 🎉 Promotions & Offers")
        lines.append("")
        for promo in promotions:
            if not isinstance(promo, dict): continue
            title   = promo.get("title", "")
            details = promo.get("details", "")
            valid   = promo.get("valid_until", "")
            link    = promo.get("link", "")
            if title:
                if link:
                    lines.append(f"### [{title}]({link})")
                else:
                    lines.append(f"### {title}")
            if details: lines.append(details); lines.append("")
            if valid:   lines.append(f"> **Valid Until:** {valid}")
            lines.append("")
        lines.append("---")
        lines.append("")

    # FAQs
    faqs = structured_extraction.get("faqs", [])
    if faqs:
        lines.append("## ❓ FAQs")
        lines.append("")
        for i, faq in enumerate(faqs, 1):
            if not isinstance(faq, dict): continue
            q = faq.get("question", "")
            a = faq.get("answer", "")
            if q: lines.append(f"**Q{i}. {q}**"); lines.append("")
            if a: lines.append(a); lines.append("")
        lines.append("---")
        lines.append("")

    # Terms & Conditions
    tc = structured_extraction.get("terms_and_conditions", [])
    if tc:
        lines.append("## 📝 Terms & Conditions")
        lines.append("")
        for item in tc:
            if item: lines.append(f"- {item}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Contact Info
    contact = structured_extraction.get("contact_info", {})
    if contact and isinstance(contact, dict) and any(contact.values()):
        lines.append("## 📞 Contact Information")
        lines.append("")
        for key, val in contact.items():
            if val: lines.append(f"**{key.title()}:** {val}  ")
        lines.append("")
        lines.append("---")
        lines.append("")

# ── B: Interaction-Captured Content (new content from clicking elements) ──
if interaction_contents:
    lines.append("## 🔍 Content from Interactive Elements")
    lines.append("")
    lines.append("> The following content was revealed by clicking tabs, accordions, modals, and 'read more' buttons.")
    lines.append("")
    for item in interaction_contents:
        lines.append(f"### Interaction #{item['index']}: {item['label'][:60]}")
        lines.append(f"*Selector used: `{item['selector'][:80]}`*")
        lines.append("")
        lines.append(item["new_content"])
        lines.append("")
        lines.append("---")
        lines.append("")

# ── C: Full Raw Page Markdown ──
if main_markdown:
    lines.append("## 📄 Full Raw Page Content")
    lines.append("")
    lines.append("> Complete scraped content from the page (may include original language + navigation).")
    lines.append("")
    lines.append(main_markdown)
    lines.append("")

# Write output
final_output = "\n".join(lines)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(final_output)

print(f"\n{'=' * 65}")
print(f"  ✅ DONE!")
print(f"  Output          : {OUTPUT_FILE}")
print(f"  Document size   : {len(final_output):,} characters / {len(final_output.encode('utf-8')):,} bytes")
print(f"  Interactions hit: {len(interaction_contents)}")
if structured_extraction and isinstance(structured_extraction, dict):
    secs = structured_extraction.get("all_sections", [])
    print(f"  LLM sections    : {len(secs)}")
print(f"{'=' * 65}")
