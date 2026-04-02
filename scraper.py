"""
KTC X Visa Signature - Comprehensive Web Scraper
================================================
Uses Firecrawl v4 (firecrawl-py >= 4.x) to:
 1. Scrape the full page content (including all divs, features, benefits)
 2. Use browser actions to click detail buttons and capture popup/modal content
 3. Run LLM extraction to translate Thai → English structured data
 4. Combine everything into a comprehensive English Markdown file
"""

import os
import time
from dotenv import load_dotenv
from firecrawl import Firecrawl

load_dotenv()

API_KEY = os.getenv("FIRECRAWL_API_KEY")
if not API_KEY:
    raise ValueError("FIRECRAWL_API_KEY is not set. Please add it to your .env file.")

URL = "https://www.ktc.co.th/credit-card/generic/ktc-x-visa-signature"
OUTPUT_FILE = "ktc_x_visa_signature_english.md"

app = Firecrawl(api_key=API_KEY)

# ─────────────────────────────────────────────
# PHASE 1: Full Page Scrape with scroll actions
# ─────────────────────────────────────────────
print("=" * 60)
print("PHASE 1: Scraping full page content...")
print("=" * 60)

phase1_result = app.scrape(
    URL,
    formats=["markdown"],
    only_main_content=False,
    wait_for=3000,
    actions=[
        {"type": "scroll", "direction": "down", "amount": 1000},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 2000},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 3000},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 4000},
        {"type": "wait",   "milliseconds": 2000},
        {"type": "scroll", "direction": "down", "amount": 5000},
        {"type": "wait",   "milliseconds": 2000},
    ],
)

# Document object — access attributes directly
main_markdown = getattr(phase1_result, "markdown", None) or ""
if isinstance(phase1_result, dict):
    main_markdown = phase1_result.get("markdown", "")

print(f"  ✓ Phase 1 complete. Captured {len(main_markdown):,} characters of page content.")

# ─────────────────────────────────────────────────────────────────────
# PHASE 2: Click popup/modal buttons and capture each modal's content
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 60)
print("PHASE 2: Capturing popup/modal content via button clicks...")
print("=" * 60)

popup_sections = []
consecutive_empty = 0
MAX_BUTTONS = 15

for btn_index in range(1, MAX_BUTTONS + 1):
    try:
        print(f"  → Clicking interactive element #{btn_index}...")

        result = app.scrape(
            URL,
            formats=["markdown"],
            only_main_content=False,
            wait_for=2000,
            actions=[
                # Scroll to lazy-load all content first
                {"type": "scroll", "direction": "down", "amount": 500},
                {"type": "wait",   "milliseconds": 1000},
                {"type": "scroll", "direction": "down", "amount": 1500},
                {"type": "wait",   "milliseconds": 1000},
                {"type": "scroll", "direction": "down", "amount": 2500},
                {"type": "wait",   "milliseconds": 1000},
                # Click the Nth "more detail" style button
                {
                    "type": "click",
                    "selector": (
                        f"[data-toggle='modal']:nth-of-type({btn_index}), "
                        f"a[href='#']:nth-of-type({btn_index}), "
                        f".more-detail:nth-of-type({btn_index}), "
                        f".btn-detail:nth-of-type({btn_index})"
                    ),
                },
                {"type": "wait", "milliseconds": 2500},
                # Scrape after popup opens
                {"type": "scrape"},
            ],
        )

        popup_md = getattr(result, "markdown", None) or ""
        if isinstance(result, dict):
            popup_md = result.get("markdown", "")

        if popup_md and len(popup_md) > 300 and popup_md.strip() != main_markdown.strip():
            popup_sections.append({"button_index": btn_index, "content": popup_md})
            print(f"    ✓ Captured popup content from button #{btn_index} ({len(popup_md):,} chars)")
            consecutive_empty = 0
        else:
            print(f"    – No new modal content from button #{btn_index}.")
            consecutive_empty += 1
            if consecutive_empty >= 3:
                print("    Stopping popup loop (3 consecutive empty results).")
                break

        time.sleep(1.5)

    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ["selector", "element", "not found", "timeout", "click"]):
            print(f"    – Button #{btn_index}: element not found or not clickable. Stopping popup loop.")
            break
        else:
            print(f"    ⚠ Error on button #{btn_index}: {e}")
            consecutive_empty += 1
            if consecutive_empty >= 3:
                break

print(f"\n  ✓ Phase 2 complete. Captured {len(popup_sections)} popup section(s).")

# ─────────────────────────────────────────────────────────────────────
# PHASE 3: LLM Extraction — Translate & Structured Output
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 60)
print("PHASE 3: Running LLM extraction for translation & structure...")
print("=" * 60)

structured_data = None
try:
    extract_result = app.extract(
        urls=[URL],
        prompt=(
            "This is a Thai credit card product page for the 'KTC X Visa Signature' card. "
            "Extract and translate ALL content from Thai to English comprehensively. Include:\n"
            "1. Card name, card type, annual fee, credit limit, income requirements\n"
            "2. ALL features and benefits sections — translate every heading and body text fully\n"
            "3. ALL privilege categories with complete details\n"
            "4. Cash back rates, point earning rates, and every spending condition\n"
            "5. Airport lounge benefits (lounge names, concourse details, visit limits per year)\n"
            "6. Travel insurance — exact coverage amounts\n"
            "7. Dining and lifestyle benefits with partner merchants\n"
            "8. Shopping benefits with all partner brands\n"
            "9. Any MCC codes mentioned anywhere on the page\n"
            "10. Fees, minimum spend, spending thresholds for each benefit\n"
            "11. Terms, conditions, eligibility, and fee waivers\n"
            "12. How to apply and contact information\n"
            "Return everything as a comprehensive structured English document."
        ),
        schema={
            "type": "object",
            "properties": {
                "card_overview": {
                    "type": "object",
                    "properties": {
                        "card_name":              {"type": "string"},
                        "card_type":              {"type": "string"},
                        "annual_fee":             {"type": "string"},
                        "fee_waiver_condition":   {"type": "string"},
                        "credit_limit_min":       {"type": "string"},
                        "income_requirement":     {"type": "string"},
                        "interest_rate":          {"type": "string"},
                        "cash_advance_fee":       {"type": "string"},
                        "foreign_transaction_fee":{"type": "string"},
                        "application_requirements":{"type": "array", "items": {"type": "string"}},
                    }
                },
                "features_and_benefits": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "category":         {"type": "string"},
                            "headline":         {"type": "string"},
                            "full_details":     {"type": "string"},
                            "conditions":       {"type": "string"},
                            "mcc_codes":        {"type": "string"},
                            "min_spend":        {"type": "string"},
                            "cashback_rate":    {"type": "string"},
                            "valid_period":     {"type": "string"},
                            "partner_brands":   {"type": "array", "items": {"type": "string"}},
                        }
                    }
                },
                "airport_lounges": {
                    "type": "object",
                    "properties": {
                        "domestic_lounges":      {"type": "array", "items": {"type": "string"}},
                        "international_lounges": {"type": "array", "items": {"type": "string"}},
                        "visits_per_year":       {"type": "string"},
                        "conditions":            {"type": "string"},
                        "guest_policy":          {"type": "string"},
                    }
                },
                "travel_benefits": {
                    "type": "object",
                    "properties": {
                        "travel_accident_insurance":      {"type": "string"},
                        "travel_delay_coverage":          {"type": "string"},
                        "lost_baggage_coverage":          {"type": "string"},
                        "medical_expense_coverage":       {"type": "string"},
                        "other_travel_perks":             {"type": "array", "items": {"type": "string"}},
                    }
                },
                "rewards_program": {
                    "type": "object",
                    "properties": {
                        "points_per_baht":     {"type": "string"},
                        "cashback_rate":       {"type": "string"},
                        "bonus_categories":    {"type": "string"},
                        "points_redemption":   {"type": "string"},
                        "expiry":              {"type": "string"},
                    }
                },
                "terms_and_conditions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "contact_and_application": {
                    "type": "object",
                    "properties": {
                        "hotline":    {"type": "string"},
                        "website":    {"type": "string"},
                        "apply_link": {"type": "string"},
                    }
                },
            }
        },
    )

    # v4 extract returns the structured data directly or in .data
    if extract_result and hasattr(extract_result, "data"):
        structured_data = extract_result.data
    elif isinstance(extract_result, dict):
        structured_data = extract_result.get("data", extract_result)
    else:
        structured_data = extract_result

    print("  ✓ LLM extraction successful.")

except Exception as e:
    print(f"  ⚠ LLM extraction failed (will still save full scraped markdown): {e}")
    structured_data = None

# ─────────────────────────────────────────────────────────────────────
# PHASE 4: Build Final Markdown Document
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 60)
print("PHASE 4: Compiling final English Markdown document...")
print("=" * 60)

lines = []
lines.append("# KTC X Visa Signature — Complete English Reference")
lines.append("")
lines.append(f"> **Source:** {URL}  ")
lines.append(f"> **Scraped:** {time.strftime('%Y-%m-%d %H:%M:%S')}")
lines.append("")
lines.append("---")
lines.append("")

def append_kv(lines, label, val):
    if val:
        if isinstance(val, list):
            lines.append(f"**{label}:**")
            for item in val:
                lines.append(f"- {item}")
        else:
            lines.append(f"**{label}:** {val}  ")

# ── A: Structured / Translated Data ──
if structured_data and isinstance(structured_data, dict):

    # Card Overview
    overview = structured_data.get("card_overview", {})
    if overview:
        lines.append("## 📋 Card Overview")
        lines.append("")
        for key, val in overview.items():
            append_kv(lines, key.replace("_", " ").title(), val)
        lines.append("")
        lines.append("---")
        lines.append("")

    # Features & Benefits
    features = structured_data.get("features_and_benefits", [])
    if features:
        lines.append("## 🎁 Features & Benefits")
        lines.append("")
        for feat in features:
            if not isinstance(feat, dict):
                continue
            cat      = feat.get("category", "")
            headline = feat.get("headline", "")
            details  = feat.get("full_details", "")
            conds    = feat.get("conditions", "")
            mcc      = feat.get("mcc_codes", "")
            min_sp   = feat.get("min_spend", "")
            cashback = feat.get("cashback_rate", "")
            period   = feat.get("valid_period", "")
            partners = feat.get("partner_brands", [])

            if cat:      lines.append(f"### {cat}")
            if headline: lines.append(f"**{headline}**"); lines.append("")
            if details:  lines.append(details); lines.append("")
            if conds:    lines.append(f"> **Conditions:** {conds}")
            if mcc:      lines.append(f"> **MCC Codes:** {mcc}")
            if min_sp:   lines.append(f"> **Min Spend:** {min_sp}")
            if cashback: lines.append(f"> **Cashback Rate:** {cashback}")
            if period:   lines.append(f"> **Valid Period:** {period}")
            if partners:
                lines.append("")
                lines.append("**Partner Brands:**")
                for p in partners: lines.append(f"- {p}")
            lines.append("")
        lines.append("---")
        lines.append("")

    # Airport Lounges
    lounges = structured_data.get("airport_lounges", {})
    if lounges:
        lines.append("## ✈️ Airport Lounge Benefits")
        lines.append("")
        append_kv(lines, "Visits Per Year", lounges.get("visits_per_year"))
        append_kv(lines, "Guest Policy",    lounges.get("guest_policy"))
        append_kv(lines, "Conditions",      lounges.get("conditions"))
        lines.append("")
        if lounges.get("domestic_lounges"):
            lines.append("### Domestic Lounges")
            for l in lounges["domestic_lounges"]: lines.append(f"- {l}")
            lines.append("")
        if lounges.get("international_lounges"):
            lines.append("### International Lounges")
            for l in lounges["international_lounges"]: lines.append(f"- {l}")
            lines.append("")
        lines.append("---")
        lines.append("")

    # Travel Benefits
    travel = structured_data.get("travel_benefits", {})
    if travel:
        lines.append("## 🌍 Travel Benefits & Insurance")
        lines.append("")
        for key, val in travel.items():
            append_kv(lines, key.replace("_", " ").title(), val)
        lines.append("")
        lines.append("---")
        lines.append("")

    # Rewards
    rewards = structured_data.get("rewards_program", {})
    if rewards:
        lines.append("## 💎 Rewards Program")
        lines.append("")
        for key, val in rewards.items():
            append_kv(lines, key.replace("_", " ").title(), val)
        lines.append("")
        lines.append("---")
        lines.append("")

    # Terms & Conditions
    tc = structured_data.get("terms_and_conditions", [])
    if tc:
        lines.append("## 📝 Terms & Conditions")
        lines.append("")
        for item in tc: lines.append(f"- {item}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Contact
    contact = structured_data.get("contact_and_application", {})
    if contact:
        lines.append("## 📞 Contact & Application")
        lines.append("")
        for key, val in contact.items():
            append_kv(lines, key.replace("_", " ").title(), val)
        lines.append("")
        lines.append("---")
        lines.append("")

# ── B: Full Raw Scraped Markdown ──
if main_markdown:
    lines.append("## 📄 Full Page Content (Raw Scraped)")
    lines.append("")
    lines.append("> Complete scraped text from the page (contains original Thai and any available translations).")
    lines.append("")
    lines.append(main_markdown)
    lines.append("")
    lines.append("---")
    lines.append("")

# ── C: Popup / Modal Content ──
if popup_sections:
    lines.append("## 🔍 Popup / Modal Detail Sections")
    lines.append("")
    lines.append("> Content captured by clicking 'more detail' buttons on the page.")
    lines.append("")
    for sec in popup_sections:
        lines.append(f"### Detail Popup #{sec['button_index']}")
        lines.append("")
        lines.append(sec["content"])
        lines.append("")
        lines.append("---")
        lines.append("")

# Write output
final_output = "\n".join(lines)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(final_output)

print(f"\n{'=' * 60}")
print(f"✅ DONE! Output saved to: {OUTPUT_FILE}")
print(f"   Document size : {len(final_output):,} characters")
print(f"   Popup sections: {len(popup_sections)}")
print("=" * 60)
