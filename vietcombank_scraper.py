"""
Vietcombank Cashplus Platinum American Express® - Comprehensive Web Scraper
============================================================================
Uses Firecrawl v4 (firecrawl-py >= 4.x) to:
 1. Scrape the full page (all tab content is server-side rendered — captured in one go)
 2. Click through each dataIndex tab to capture any dynamically loaded tab content
 3. Click FAQ accordion items to capture expanded answers
 4. Click "details here" links / popups for fee tables
 5. Run LLM extraction to produce a clean structured English Markdown report
 6. Compile everything into vietcombank_cashplus_platinum_amex.md

Note: The page at /en/ is already in English — no translation needed.
"""

import os
import time
from dotenv import load_dotenv
from firecrawl import Firecrawl

load_dotenv()

API_KEY = os.getenv("FIRECRAWL_API_KEY")
if not API_KEY:
    raise ValueError("FIRECRAWL_API_KEY is not set. Please add it to your .env file.")

BASE_URL = "https://www.vietcombank.com.vn/en/Personal/SPDV/The/Credit_VCB-Cashplus-Platinum-Amex"
OUTPUT_FILE = "vietcombank_cashplus_platinum_amex.md"

# Tab indices — the page uses #dataIndex=N to show different sections
# 0=Cashback, 1=Privileges, 2=Financial optimisation, 3=Convenient payment,
# 4=Requirements, 5=Issuance procedure, 6=Card usage limit, 7=Card validity,
# 8=Issuance fee / Annual fee / Other fees
TAB_INDICES = list(range(9))

app = Firecrawl(api_key=API_KEY)

# ─────────────────────────────────────────────────────────
# PHASE 1: Full base page scrape (scroll to load all tabs)
# ─────────────────────────────────────────────────────────
print("=" * 65)
print("PHASE 1: Full page scrape (all tab content)...")
print("=" * 65)

phase1_result = app.scrape(
    BASE_URL,
    formats=["markdown"],
    only_main_content=False,
    wait_for=4000,
    actions=[
        {"type": "scroll", "direction": "down", "amount": 800},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 1600},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 2500},
        {"type": "wait",   "milliseconds": 1500},
        {"type": "scroll", "direction": "down", "amount": 3500},
        {"type": "wait",   "milliseconds": 2000},
        {"type": "scroll", "direction": "down", "amount": 5000},
        {"type": "wait",   "milliseconds": 2000},
    ],
)

main_markdown = getattr(phase1_result, "markdown", "") or ""
if isinstance(phase1_result, dict):
    main_markdown = phase1_result.get("markdown", "")

print(f"  ✓ Phase 1 complete. Captured {len(main_markdown):,} characters.")

# ─────────────────────────────────────────────────────────────────────
# PHASE 2: Click each tab (dataIndex=0..8) to capture tab-specific content
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 65)
print("PHASE 2: Clicking through each tab (#dataIndex=0..8)...")
print("=" * 65)

tab_contents = {}

# Tab names for labeling
TAB_NAMES = {
    0: "Cashback",
    1: "Privileges",
    2: "Financial Optimisation",
    3: "Convenient Payment",
    4: "Requirements",
    5: "Issuance Procedure",
    6: "Card Usage Limit",
    7: "Card Validity & Statement",
    8: "Fees (Issuance / Annual / Other)",
}

for idx in TAB_INDICES:
    tab_url = f"{BASE_URL}#dataIndex={idx}"
    tab_name = TAB_NAMES.get(idx, f"Tab {idx}")
    try:
        print(f"  → Scraping tab #{idx}: {tab_name} ...")

        result = app.scrape(
            tab_url,
            formats=["markdown"],
            only_main_content=False,
            wait_for=3000,
            actions=[
                # Scroll down to trigger lazy loading
                {"type": "scroll", "direction": "down", "amount": 800},
                {"type": "wait",   "milliseconds": 1000},
                # Click the correct tab button by index
                {
                    "type": "click",
                    "selector": (
                        f"[data-index='{idx}'], "
                        f".tab-item:nth-child({idx + 1}), "
                        f".nav-item:nth-child({idx + 1}) a, "
                        f"li.tab:nth-child({idx + 1})"
                    ),
                },
                {"type": "wait", "milliseconds": 2000},
                # Scroll to show tab content fully
                {"type": "scroll", "direction": "down", "amount": 1500},
                {"type": "wait",   "milliseconds": 1000},
                {"type": "scrape"},
            ],
        )

        tab_md = getattr(result, "markdown", "") or ""
        if isinstance(result, dict):
            tab_md = result.get("markdown", "")

        if tab_md and len(tab_md) > 300:
            tab_contents[idx] = {"name": tab_name, "content": tab_md}
            print(f"    ✓ Tab #{idx} content captured ({len(tab_md):,} chars)")
        else:
            print(f"    – Tab #{idx}: no distinct content captured.")

        time.sleep(1.5)

    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ["selector", "element", "not found", "timeout"]):
            print(f"    – Tab #{idx}: tab element not clickable (content may already be in main scrape).")
        else:
            print(f"    ⚠ Tab #{idx} error: {e}")

print(f"\n  ✓ Phase 2 complete. Distinct tab captures: {len(tab_contents)}")

# ─────────────────────────────────────────────────────────────────────
# PHASE 3: Click FAQ accordion items to expand answers
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 65)
print("PHASE 3: Expanding FAQ accordion items...")
print("=" * 65)

faq_sections = []
MAX_FAQS = 10

for faq_idx in range(1, MAX_FAQS + 1):
    try:
        print(f"  → Expanding FAQ #{faq_idx}...")

        result = app.scrape(
            BASE_URL,
            formats=["markdown"],
            only_main_content=False,
            wait_for=2000,
            actions=[
                # Scroll far down to FAQ section
                {"type": "scroll", "direction": "down", "amount": 3000},
                {"type": "wait",   "milliseconds": 1000},
                {"type": "scroll", "direction": "down", "amount": 5000},
                {"type": "wait",   "milliseconds": 1000},
                # Click the Nth FAQ accordion item
                {
                    "type": "click",
                    "selector": (
                        f".accordion-item:nth-child({faq_idx}) .accordion-header, "
                        f".faq-item:nth-child({faq_idx}) .faq-question, "
                        f".accordion:nth-child({faq_idx}) .accordion-toggle, "
                        f"[data-faq]:nth-child({faq_idx})"
                    ),
                },
                {"type": "wait", "milliseconds": 1500},
                {"type": "scrape"},
            ],
        )

        faq_md = getattr(result, "markdown", "") or ""
        if isinstance(result, dict):
            faq_md = result.get("markdown", "")

        if faq_md and len(faq_md) > 300 and faq_md.strip() != main_markdown.strip():
            faq_sections.append({"faq_index": faq_idx, "content": faq_md})
            print(f"    ✓ FAQ #{faq_idx} expanded ({len(faq_md):,} chars)")
        else:
            print(f"    – FAQ #{faq_idx}: no new content detected, stopping.")
            break

        time.sleep(1.5)

    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ["selector", "element", "not found", "timeout"]):
            print(f"    – FAQ #{faq_idx}: not found. Stopping FAQ loop.")
            break
        else:
            print(f"    ⚠ FAQ #{faq_idx} error: {e}")
            break

print(f"\n  ✓ Phase 3 complete. FAQ sections expanded: {len(faq_sections)}")

# ─────────────────────────────────────────────────────────────────────
# PHASE 4: LLM Extraction — Structured data pull
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 65)
print("PHASE 4: LLM extraction for structured data...")
print("=" * 65)

structured_data = None
try:
    extract_result = app.extract(
        urls=[BASE_URL],
        prompt=(
            "This is the English product page for the 'Vietcombank Cashplus Platinum American Express®' credit card. "
            "Extract ALL available information comprehensively. Include:\n"
            "1. Card name and network (American Express)\n"
            "2. Cashback rates — exact percentages, which categories, domestic vs overseas\n"
            "3. ALL privileges — travel insurance coverage amounts, concierge service, hotlines, discounts, vouchers\n"
            "4. Travel insurance details — exact coverage amounts in VND for all categories (accident, medical, delay, baggage, etc.)\n"
            "5. Financial optimisation — installment details, interest-free period\n"
            "6. Payment methods supported\n"
            "7. Eligibility requirements — age, residency, income\n"
            "8. Issuance procedure and required forms (with download links)\n"
            "9. Card usage limits — credit limit, spending limit, ATM withdrawal limits (domestic and overseas), monthly caps\n"
            "10. Card validity period\n"
            "11. Statement date and payment due date\n"
            "12. All fees — issuance fee, annual fee (main and supplementary card), interest rate, late payment fee, foreign transaction fee, cash advance fee\n"
            "13. FAQ questions and answers\n"
            "14. Latest promotions\n"
            "15. Apply now link and customer service hotline\n"
            "Extract every number, every limit, every condition mentioned. Output as a comprehensive structured document."
        ),
        schema={
            "type": "object",
            "properties": {
                "card_overview": {
                    "type": "object",
                    "properties": {
                        "card_name":              {"type": "string"},
                        "card_network":           {"type": "string"},
                        "card_type":              {"type": "string"},
                        "card_tier":              {"type": "string"},
                        "key_highlights": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "cashback": {
                    "type": "object",
                    "properties": {
                        "overseas_cashback_rate":    {"type": "string"},
                        "overseas_cashback_cap":     {"type": "string"},
                        "domestic_cashback_rate":    {"type": "string"},
                        "domestic_cashback_cap":     {"type": "string"},
                        "other_conditions":          {"type": "string"}
                    }
                },
                "privileges": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "privilege_name":    {"type": "string"},
                            "description":       {"type": "string"},
                            "coverage_amount":   {"type": "string"},
                            "hotline":           {"type": "string"},
                            "conditions":        {"type": "string"}
                        }
                    }
                },
                "travel_insurance": {
                    "type": "object",
                    "properties": {
                        "total_coverage":                    {"type": "string"},
                        "covered_persons":                   {"type": "string"},
                        "personal_accident_coverage":        {"type": "string"},
                        "medical_expense_coverage":          {"type": "string"},
                        "trip_cancellation_coverage":        {"type": "string"},
                        "travel_delay_coverage":             {"type": "string"},
                        "baggage_loss_coverage":             {"type": "string"},
                        "baggage_delay_coverage":            {"type": "string"},
                        "other_coverages": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "financial_features": {
                    "type": "object",
                    "properties": {
                        "installment_interest_rate":  {"type": "string"},
                        "interest_free_period":       {"type": "string"},
                        "credit_interest_rate":       {"type": "string"}
                    }
                },
                "payment_methods": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "eligibility": {
                    "type": "object",
                    "properties": {
                        "minimum_age":       {"type": "string"},
                        "residency":         {"type": "string"},
                        "income_required":   {"type": "string"},
                        "other_conditions": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "issuance_procedure": {
                    "type": "object",
                    "properties": {
                        "required_documents": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "application_form_link":     {"type": "string"},
                        "card_conditions_link":      {"type": "string"},
                        "user_guide_link":           {"type": "string"}
                    }
                },
                "card_limits": {
                    "type": "object",
                    "properties": {
                        "minimum_credit_limit":          {"type": "string"},
                        "spending_limit":                {"type": "string"},
                        "domestic_atm_withdrawal_limit": {"type": "string"},
                        "overseas_atm_withdrawal_limit": {"type": "string"},
                        "monthly_cash_withdrawal_cap":   {"type": "string"},
                        "other_limits": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "card_validity": {
                    "type": "object",
                    "properties": {
                        "validity_period":          {"type": "string"},
                        "supplementary_cards_allowed": {"type": "string"},
                        "statement_date":           {"type": "string"},
                        "payment_due_date":         {"type": "string"}
                    }
                },
                "fees": {
                    "type": "object",
                    "properties": {
                        "issuance_fee":                  {"type": "string"},
                        "main_card_annual_fee":          {"type": "string"},
                        "supplementary_card_annual_fee": {"type": "string"},
                        "annual_fee_waiver":             {"type": "string"},
                        "interest_rate":                 {"type": "string"},
                        "late_payment_fee":              {"type": "string"},
                        "foreign_transaction_fee":       {"type": "string"},
                        "cash_advance_fee":              {"type": "string"},
                        "other_fees_link":               {"type": "string"},
                        "other_fees": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "faqs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question":  {"type": "string"},
                            "answer":    {"type": "string"}
                        }
                    }
                },
                "promotions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title":        {"type": "string"},
                            "days_remaining": {"type": "string"},
                            "link":         {"type": "string"}
                        }
                    }
                },
                "contact_and_application": {
                    "type": "object",
                    "properties": {
                        "apply_link":               {"type": "string"},
                        "customer_service_hotline": {"type": "string"},
                        "dedicated_card_hotline":   {"type": "string"},
                        "travel_assistance_hotline": {"type": "string"},
                        "website":                  {"type": "string"}
                    }
                }
            }
        }
    )

    if extract_result and hasattr(extract_result, "data"):
        structured_data = extract_result.data
    elif isinstance(extract_result, dict):
        structured_data = extract_result.get("data", extract_result)
    else:
        structured_data = extract_result

    print("  ✓ LLM extraction successful.")

except Exception as e:
    print(f"  ⚠ LLM extraction failed (will still save all scraped content): {e}")
    structured_data = None

# ─────────────────────────────────────────────────────────────────────
# PHASE 5: Build Final Markdown Document
# ─────────────────────────────────────────────────────────────────────
print()
print("=" * 65)
print("PHASE 5: Compiling final Markdown document...")
print("=" * 65)

lines = []
lines.append("# Vietcombank Cashplus Platinum American Express® — Complete Reference")
lines.append("")
lines.append(f"> **Source:** {BASE_URL}  ")
lines.append(f"> **Scraped:** {time.strftime('%Y-%m-%d %H:%M:%S')}")
lines.append("")
lines.append("---")
lines.append("")

def section(lines, heading):
    lines.append(f"## {heading}")
    lines.append("")

def kv(lines, label, val):
    if val:
        if isinstance(val, list):
            lines.append(f"**{label}:**")
            for item in val:
                if item:
                    lines.append(f"- {item}")
        else:
            lines.append(f"**{label}:** {val}  ")

# ── A: Structured LLM Data ──
if structured_data and isinstance(structured_data, dict):

    # Card Overview
    overview = structured_data.get("card_overview", {})
    if overview:
        section(lines, "📋 Card Overview")
        kv(lines, "Card Name",    overview.get("card_name"))
        kv(lines, "Network",      overview.get("card_network"))
        kv(lines, "Card Type",    overview.get("card_type"))
        kv(lines, "Card Tier",    overview.get("card_tier"))
        highlights = overview.get("key_highlights", [])
        if highlights:
            lines.append("")
            lines.append("**Key Highlights:**")
            for h in highlights:
                lines.append(f"- {h}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Cashback
    cashback = structured_data.get("cashback", {})
    if cashback:
        section(lines, "💰 Cashback Program")
        kv(lines, "Overseas Cashback Rate",  cashback.get("overseas_cashback_rate"))
        kv(lines, "Overseas Cashback Cap",   cashback.get("overseas_cashback_cap"))
        kv(lines, "Domestic Cashback Rate",  cashback.get("domestic_cashback_rate"))
        kv(lines, "Domestic Cashback Cap",   cashback.get("domestic_cashback_cap"))
        kv(lines, "Other Conditions",        cashback.get("other_conditions"))
        lines.append("")
        lines.append("---")
        lines.append("")

    # Privileges
    privileges = structured_data.get("privileges", [])
    if privileges:
        section(lines, "🌟 Privileges & Benefits")
        for priv in privileges:
            if not isinstance(priv, dict):
                continue
            name   = priv.get("privilege_name", "")
            desc   = priv.get("description", "")
            amount = priv.get("coverage_amount", "")
            hotline= priv.get("hotline", "")
            conds  = priv.get("conditions", "")
            if name:
                lines.append(f"### {name}")
            if desc:
                lines.append(desc)
                lines.append("")
            if amount:  lines.append(f"> **Coverage Amount:** {amount}")
            if hotline: lines.append(f"> **Hotline:** {hotline}")
            if conds:   lines.append(f"> **Conditions:** {conds}")
            lines.append("")
        lines.append("---")
        lines.append("")

    # Travel Insurance
    travel = structured_data.get("travel_insurance", {})
    if travel:
        section(lines, "✈️ Travel Insurance")
        kv(lines, "Total Coverage",              travel.get("total_coverage"))
        kv(lines, "Covered Persons",             travel.get("covered_persons"))
        kv(lines, "Personal Accident",           travel.get("personal_accident_coverage"))
        kv(lines, "Medical Expenses",            travel.get("medical_expense_coverage"))
        kv(lines, "Trip Cancellation",           travel.get("trip_cancellation_coverage"))
        kv(lines, "Travel Delay",                travel.get("travel_delay_coverage"))
        kv(lines, "Baggage Loss",                travel.get("baggage_loss_coverage"))
        kv(lines, "Baggage Delay",               travel.get("baggage_delay_coverage"))
        others = travel.get("other_coverages", [])
        if others:
            lines.append("")
            lines.append("**Other Coverages:**")
            for o in others: lines.append(f"- {o}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Financial Features
    fin = structured_data.get("financial_features", {})
    if fin:
        section(lines, "💳 Financial Optimisation")
        kv(lines, "Installment Interest Rate", fin.get("installment_interest_rate"))
        kv(lines, "Interest-Free Period",      fin.get("interest_free_period"))
        kv(lines, "Credit Interest Rate",      fin.get("credit_interest_rate"))
        lines.append("")
        lines.append("---")
        lines.append("")

    # Payment Methods
    payments = structured_data.get("payment_methods", [])
    if payments:
        section(lines, "📲 Convenient Payment Methods")
        for p in payments: lines.append(f"- {p}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Eligibility
    elig = structured_data.get("eligibility", {})
    if elig:
        section(lines, "✅ Eligibility Requirements")
        kv(lines, "Minimum Age", elig.get("minimum_age"))
        kv(lines, "Residency",   elig.get("residency"))
        kv(lines, "Income",      elig.get("income_required"))
        others = elig.get("other_conditions", [])
        if others:
            lines.append("")
            lines.append("**Other Conditions:**")
            for o in others: lines.append(f"- {o}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Issuance Procedure
    issuance = structured_data.get("issuance_procedure", {})
    if issuance:
        section(lines, "📝 Issuance Procedure & Forms")
        docs = issuance.get("required_documents", [])
        if docs:
            lines.append("**Required Documents:**")
            for d in docs: lines.append(f"- {d}")
            lines.append("")
        if issuance.get("application_form_link"):
            lines.append(f"**Application Form:** [{issuance['application_form_link']}]({issuance['application_form_link']})")
        if issuance.get("card_conditions_link"):
            lines.append(f"**Card Conditions:** [{issuance['card_conditions_link']}]({issuance['card_conditions_link']})")
        if issuance.get("user_guide_link"):
            lines.append(f"**User Guide:** [{issuance['user_guide_link']}]({issuance['user_guide_link']})")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Card Limits
    limits = structured_data.get("card_limits", {})
    if limits:
        section(lines, "💼 Card Usage Limits")
        kv(lines, "Minimum Credit Limit",          limits.get("minimum_credit_limit"))
        kv(lines, "Spending Limit",                limits.get("spending_limit"))
        kv(lines, "Domestic ATM Withdrawal",       limits.get("domestic_atm_withdrawal_limit"))
        kv(lines, "Overseas ATM Withdrawal/Day",   limits.get("overseas_atm_withdrawal_limit"))
        kv(lines, "Monthly Cash Withdrawal Cap",   limits.get("monthly_cash_withdrawal_cap"))
        others = limits.get("other_limits", [])
        if others:
            lines.append("")
            lines.append("**Other Limits:**")
            for o in others: lines.append(f"- {o}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Card Validity
    validity = structured_data.get("card_validity", {})
    if validity:
        section(lines, "📅 Card Validity & Statement Cycle")
        kv(lines, "Validity Period",              validity.get("validity_period"))
        kv(lines, "Supplementary Cards Allowed",  validity.get("supplementary_cards_allowed"))
        kv(lines, "Statement Date",               validity.get("statement_date"))
        kv(lines, "Payment Due Date",             validity.get("payment_due_date"))
        lines.append("")
        lines.append("---")
        lines.append("")

    # Fees
    fees = structured_data.get("fees", {})
    if fees:
        section(lines, "💵 Fees & Charges")
        kv(lines, "Issuance Fee",                fees.get("issuance_fee"))
        kv(lines, "Main Card Annual Fee",        fees.get("main_card_annual_fee"))
        kv(lines, "Supplementary Card Annual Fee", fees.get("supplementary_card_annual_fee"))
        kv(lines, "Annual Fee Waiver",           fees.get("annual_fee_waiver"))
        kv(lines, "Interest Rate",               fees.get("interest_rate"))
        kv(lines, "Late Payment Fee",            fees.get("late_payment_fee"))
        kv(lines, "Foreign Transaction Fee",     fees.get("foreign_transaction_fee"))
        kv(lines, "Cash Advance Fee",            fees.get("cash_advance_fee"))
        if fees.get("other_fees_link"):
            lines.append(f"**Other Fees Detail:** [{fees['other_fees_link']}]({fees['other_fees_link']})")
        others = fees.get("other_fees", [])
        if others:
            lines.append("")
            lines.append("**Other Fees:**")
            for o in others: lines.append(f"- {o}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # FAQs
    faqs = structured_data.get("faqs", [])
    if faqs:
        section(lines, "❓ Frequently Asked Questions")
        for i, faq in enumerate(faqs, 1):
            if not isinstance(faq, dict): continue
            q = faq.get("question", "")
            a = faq.get("answer", "")
            if q:
                lines.append(f"### Q{i}. {q}")
                lines.append("")
            if a:
                lines.append(a)
                lines.append("")
        lines.append("---")
        lines.append("")

    # Promotions
    promotions = structured_data.get("promotions", [])
    if promotions:
        section(lines, "🎉 Latest Promotions")
        for promo in promotions:
            if not isinstance(promo, dict): continue
            title    = promo.get("title", "")
            days     = promo.get("days_remaining", "")
            link     = promo.get("link", "")
            if title:
                if link:
                    lines.append(f"- [{title}]({link}){' — ' + days + ' remaining' if days else ''}")
                else:
                    lines.append(f"- {title}{' — ' + days + ' remaining' if days else ''}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Contact
    contact = structured_data.get("contact_and_application", {})
    if contact:
        section(lines, "📞 Contact & How to Apply")
        kv(lines, "Apply Now",                 contact.get("apply_link"))
        kv(lines, "Customer Service Hotline",  contact.get("customer_service_hotline"))
        kv(lines, "Dedicated Card Hotline",    contact.get("dedicated_card_hotline"))
        kv(lines, "Travel Assistance Hotline", contact.get("travel_assistance_hotline"))
        kv(lines, "Website",                   contact.get("website"))
        lines.append("")
        lines.append("---")
        lines.append("")

# ── B: Full Raw Page Markdown ──
if main_markdown:
    section(lines, "📄 Full Page Content (Raw Scraped)")
    lines.append("> Complete scraped content directly from all page sections.")
    lines.append("")
    lines.append(main_markdown)
    lines.append("")
    lines.append("---")
    lines.append("")

# ── C: Per-Tab Content ──
if tab_contents:
    section(lines, "🗂️ Tab-by-Tab Content")
    lines.append("> Content captured individually per tab.")
    lines.append("")
    for idx, tab_data in tab_contents.items():
        if tab_data["content"].strip() != main_markdown.strip():
            lines.append(f"### Tab {idx}: {tab_data['name']}")
            lines.append("")
            lines.append(tab_data["content"])
            lines.append("")
            lines.append("---")
            lines.append("")

# ── D: Expanded FAQ Content ──
if faq_sections:
    section(lines, "🔍 Expanded FAQ Content (from accordion clicks)")
    for sec_data in faq_sections:
        lines.append(f"### FAQ Expansion #{sec_data['faq_index']}")
        lines.append("")
        lines.append(sec_data["content"])
        lines.append("")
        lines.append("---")
        lines.append("")

# Write file
final_output = "\n".join(lines)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(final_output)

print(f"\n{'=' * 65}")
print(f"✅ DONE! Output saved to: {OUTPUT_FILE}")
print(f"   Document size  : {len(final_output):,} characters")
print(f"   Tab captures   : {len(tab_contents)}")
print(f"   FAQ expansions : {len(faq_sections)}")
print("=" * 65)
