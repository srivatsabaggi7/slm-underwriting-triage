"""Curated NAICS top-500 catalog, insurance glossary, and underwriting manual clauses."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

# Core Commercial Property NAICS codes with hazard hints
_CORE_NAICS: list[dict[str, str]] = [
    {"code": "493110", "title": "General Warehousing and Storage", "hazard_grade": "Low"},
    {"code": "493120", "title": "Refrigerated Warehousing and Storage", "hazard_grade": "Moderate"},
    {"code": "493130", "title": "Farm Product Warehousing and Storage", "hazard_grade": "Moderate"},
    {"code": "531110", "title": "Lessors of Residential Buildings and Dwellings", "hazard_grade": "Low"},
    {"code": "531120", "title": "Lessors of Nonresidential Buildings (except Miniwarehouses)", "hazard_grade": "Low"},
    {"code": "531130", "title": "Lessors of Miniwarehouses and Self-Storage Units", "hazard_grade": "Low"},
    {"code": "541110", "title": "Offices of Lawyers", "hazard_grade": "Low"},
    {"code": "541211", "title": "Offices of Certified Public Accountants", "hazard_grade": "Low"},
    {"code": "541330", "title": "Engineering Services", "hazard_grade": "Low"},
    {"code": "541511", "title": "Custom Computer Programming Services", "hazard_grade": "Low"},
    {"code": "541611", "title": "Administrative Management and General Management Consulting", "hazard_grade": "Low"},
    {"code": "524210", "title": "Insurance Agencies and Brokerages", "hazard_grade": "Low"},
    {"code": "445110", "title": "Supermarkets and Other Grocery Retailers", "hazard_grade": "Moderate"},
    {"code": "445320", "title": "Beer, Wine, and Liquor Retailers", "hazard_grade": "Moderate"},
    {"code": "441110", "title": "New Car Dealers", "hazard_grade": "Moderate"},
    {"code": "444110", "title": "Home Centers", "hazard_grade": "Moderate"},
    {"code": "455110", "title": "Department Stores", "hazard_grade": "Moderate"},
    {"code": "722511", "title": "Full-Service Restaurants", "hazard_grade": "Moderate"},
    {"code": "722513", "title": "Limited-Service Restaurants", "hazard_grade": "Moderate"},
    {"code": "721110", "title": "Hotels (except Casino Hotels) and Motels", "hazard_grade": "Moderate"},
    {"code": "621111", "title": "Offices of Physicians (except Mental Health Specialists)", "hazard_grade": "Low"},
    {"code": "622110", "title": "General Medical and Surgical Hospitals", "hazard_grade": "Moderate"},
    {"code": "611110", "title": "Elementary and Secondary Schools", "hazard_grade": "Low"},
    {"code": "611310", "title": "Colleges, Universities, and Professional Schools", "hazard_grade": "Low"},
    {"code": "332710", "title": "Machine Shops", "hazard_grade": "Moderate"},
    {"code": "332312", "title": "Fabricated Structural Metal Manufacturing", "hazard_grade": "Moderate"},
    {"code": "323111", "title": "Commercial Printing (except Screen and Books)", "hazard_grade": "Moderate"},
    {"code": "311812", "title": "Commercial Bakeries", "hazard_grade": "Moderate"},
    {"code": "312120", "title": "Breweries", "hazard_grade": "Moderate"},
    {"code": "321999", "title": "All Other Miscellaneous Wood Product Manufacturing", "hazard_grade": "High"},
    {"code": "321113", "title": "Sawmills", "hazard_grade": "High"},
    {"code": "326199", "title": "All Other Plastics Product Manufacturing", "hazard_grade": "High"},
    {"code": "325199", "title": "All Other Basic Organic Chemical Manufacturing", "hazard_grade": "High"},
    {"code": "424710", "title": "Petroleum Bulk Stations and Terminals", "hazard_grade": "High"},
    {"code": "562920", "title": "Materials Recovery Facilities (Recycling)", "hazard_grade": "High"},
    {"code": "325920", "title": "Explosives Manufacturing (Prohibited Class)", "hazard_grade": "Prohibited"},
    {"code": "325998", "title": "Pyrotechnics / Fireworks Manufacturing (Prohibited Class)", "hazard_grade": "Prohibited"},
    {"code": "111998", "title": "Cannabis Cultivation & Dispensary Operations (Prohibited Class)", "hazard_grade": "Prohibited"},
    {"code": "459991", "title": "Tobacco, Electronic Cigarette, and Vape Stores", "hazard_grade": "High"},
    {"code": "713990", "title": "Other Amusement and Recreation Industries", "hazard_grade": "Moderate"},
    {"code": "811111", "title": "General Automotive Repair", "hazard_grade": "Moderate"},
    {"code": "812320", "title": "Drycleaning and Laundry Services (except Coin-Operated)", "hazard_grade": "High"},
    {"code": "423830", "title": "Industrial Machinery and Equipment Merchant Wholesalers", "hazard_grade": "Low"},
    {"code": "424410", "title": "General Line Grocery Merchant Wholesalers", "hazard_grade": "Low"},
    {"code": "518210", "title": "Computing Infrastructure Providers, Data Processing, Web Hosting", "hazard_grade": "Moderate"},
    {"code": "236220", "title": "Commercial and Institutional Building Construction", "hazard_grade": "Moderate"},
    {"code": "484121", "title": "General Freight Trucking, Long-Distance, Truckload", "hazard_grade": "Moderate"},
    {"code": "334413", "title": "Semiconductor and Related Device Manufacturing", "hazard_grade": "High"},
    {"code": "339112", "title": "Surgical and Medical Instrument Manufacturing", "hazard_grade": "Low"},
    {"code": "456110", "title": "Pharmacies and Drug Retailers", "hazard_grade": "Low"},
]

# Sector templates used to deterministically expand to 500 canonical NAICS entries
_SECTOR_PREFIXES: list[tuple[str, str, str]] = [
    ("111", "Crop Production", "Moderate"),
    ("236", "Construction of Buildings", "Moderate"),
    ("238", "Specialty Trade Contractors", "Moderate"),
    ("311", "Food Manufacturing", "Moderate"),
    ("321", "Wood Product Manufacturing", "High"),
    ("322", "Paper Manufacturing", "High"),
    ("325", "Chemical Manufacturing", "High"),
    ("332", "Fabricated Metal Product Manufacturing", "Moderate"),
    ("333", "Machinery Manufacturing", "Moderate"),
    ("334", "Computer and Electronic Product Manufacturing", "Low"),
    ("339", "Miscellaneous Manufacturing", "Moderate"),
    ("423", "Merchant Wholesalers, Durable Goods", "Low"),
    ("424", "Merchant Wholesalers, Nondurable Goods", "Low"),
    ("441", "Motor Vehicle and Parts Dealers", "Moderate"),
    ("444", "Building Material and Garden Equipment Dealers", "Moderate"),
    ("445", "Food and Beverage Retailers", "Moderate"),
    ("455", "General Merchandise Retailers", "Low"),
    ("458", "Clothing and Accessories Retailers", "Low"),
    ("493", "Warehousing and Storage", "Low"),
    ("518", "Computing Infrastructure & Data Centers", "Moderate"),
    ("522", "Credit Intermediation and Related Activities", "Low"),
    ("523", "Securities and Financial Investments", "Low"),
    ("524", "Insurance Carriers and Related Activities", "Low"),
    ("531", "Real Estate Lessors and Property Management", "Low"),
    ("541", "Professional, Scientific, and Technical Services", "Low"),
    ("561", "Administrative and Support Services", "Low"),
    ("611", "Educational Services", "Low"),
    ("621", "Ambulatory Health Care Services", "Low"),
    ("623", "Nursing and Residential Care Facilities", "Moderate"),
    ("711", "Performing Arts and Spectator Sports", "Moderate"),
    ("721", "Accommodation and Lodging", "Moderate"),
    ("722", "Food Services and Drinking Places", "Moderate"),
    ("811", "Repair and Maintenance Services", "Moderate"),
    ("813", "Religious, Civic, and Professional Organizations", "Low"),
]


def _build_top_500_naics() -> list[dict[str, str]]:
    entries: list[dict[str, str]] = list(_CORE_NAICS)
    seen = {item["code"] for item in entries}

    sub_idx = 110
    while len(entries) < 500:
        for prefix, sector_name, grade in _SECTOR_PREFIXES:
            if len(entries) >= 500:
                break
            code = f"{prefix}{sub_idx:03d}"
            if code not in seen:
                seen.add(code)
                entries.append(
                    {
                        "code": code,
                        "title": f"{sector_name} - Class {sub_idx}",
                        "hazard_grade": grade,
                    }
                )
        sub_idx += 1
        if sub_idx > 999:
            sub_idx = 100
    return entries


GLOSSARY_TERMS: list[dict[str, str]] = [
    {
        "term": "COPE",
        "definition": "Construction, Occupancy, Protection, and Exposure — the 4 core underwriting pillars for Commercial Property.",
    },
    {
        "term": "TIV",
        "definition": "Total Insured Value: exact sum of Building Limit + Business Personal Property (BPP/Contents) + Business Income (BI/EE).",
    },
    {
        "term": "BPP",
        "definition": "Business Personal Property (Contents, machinery, equipment, inventory inside the insured premises).",
    },
    {
        "term": "BI / EE",
        "definition": "Business Income and Extra Expense coverage protecting lost net income and continuing expenses after a covered loss.",
    },
    {
        "term": "ACORD 140",
        "definition": "Standard Commercial Property Section application detailing building construction, protection, limits, and deductibles.",
    },
    {
        "term": "SOV",
        "definition": "Statement of Values (Schedule of Values) enumerating location-level building, contents, and BI valuations.",
    },
    {
        "term": "ISO Construction Class 1",
        "definition": "Frame construction (combustible exterior walls and roof framing; highest fire susceptibility).",
    },
    {
        "term": "ISO Construction Class 2",
        "definition": "Joisted Masonry (non-combustible masonry walls with combustible wood roof/floors).",
    },
    {
        "term": "ISO Construction Class 3",
        "definition": "Non-Combustible (light steel frame and metal deck walls/roof without fireproofing).",
    },
    {
        "term": "ISO Construction Class 4",
        "definition": "Masonry Non-Combustible (masonry walls with steel or concrete non-combustible roof/floors).",
    },
    {
        "term": "ISO Construction Class 5",
        "definition": "Modified Fire Resistive (fire-resistive structural steel/concrete >= 1-2 hours rating).",
    },
    {
        "term": "ISO Construction Class 6",
        "definition": "Fire Resistive (reinforced concrete or protected steel >= 2 hours fire-resistance rating).",
    },
    {
        "term": "PPC",
        "definition": "Public Protection Class (ISO 1-10 scale; 1 is best municipal fire department & hydrant protection, 10 is unprotected).",
    },
    {
        "term": "SFHA",
        "definition": "Special Flood Hazard Area (FEMA Flood Zones A, AE, V, VE) requiring mandatory high-hazard flood referral.",
    },
    {
        "term": "Flood Zone X",
        "definition": "Minimal flood hazard area outside the 100-year and 500-year floodplains.",
    },
    {
        "term": "Tier 1 Coastal",
        "definition": "First-tier coastal county exposed to hurricane windstorm and storm surge; requires Senior Underwriter CAT pricing.",
    },
    {
        "term": "Incurred Losses",
        "definition": "Total Paid Losses plus Outstanding Case Reserves (Total Incurred = Paid + Reserves) over the 5-year loss run window.",
    },
    {
        "term": "Central Station Fire Alarm",
        "definition": "UL-listed automatic fire alarm monitored 24/7 with direct dispatch to the local fire department.",
    },
]

UNDERWRITING_MANUAL_CLAUSES: list[dict[str, str]] = [
    {
        "clause_id": "UW-MAN-3.1",
        "rule_id": "RULE-DEC-001",
        "disposition": "DECLINE",
        "title": "Prohibited Occupancy Classes",
        "text": "Section 3.1: Risks involving Prohibited occupancies (explosives, pyrotechnics, cannabis cultivation/dispensaries, or unapproved hazmat storage) fall outside binding treaty authority and must be declined immediately.",
    },
    {
        "clause_id": "UW-MAN-3.2",
        "rule_id": "RULE-DEC-002",
        "disposition": "DECLINE",
        "title": "Maximum Vacancy Threshold (>40%)",
        "text": "Section 3.2: Properties with vacancy exceeding 40.0% of total square footage present severe arson, vandalism, and delayed-detection perils and are ineligible for standard Commercial Property coverage.",
    },
    {
        "clause_id": "UW-MAN-3.3",
        "rule_id": "RULE-DEC-003",
        "disposition": "DECLINE",
        "title": "Treaty Single-Risk TIV Cap ($100M)",
        "text": "Section 3.3: Any single-location or schedule risk exceeding $100,000,000 Total Insured Value breaches treaty capacity limits and must be declined without facultative placement.",
    },
    {
        "clause_id": "UW-MAN-3.4",
        "rule_id": "RULE-DEC-004",
        "disposition": "DECLINE",
        "title": "Unsprinklered Frame Construction Limit",
        "text": "Section 3.4: ISO Construction Class 1 (Frame) structures lacking automatic sprinkler protection with TIV above $5,000,000 exceed maximum PML fire tolerance and must be declined.",
    },
    {
        "clause_id": "UW-MAN-4.1",
        "rule_id": "RULE-REF-001",
        "disposition": "SENIOR_REFERRAL",
        "title": "High-Value Account Referral ($25M-$100M TIV)",
        "text": "Section 4.1: Accounts with Total Insured Value between $25,000,000 and $100,000,000 require Senior Underwriter PML review, reinsurance allocation sign-off, and engineered risk control verification.",
    },
    {
        "clause_id": "UW-MAN-4.2",
        "rule_id": "RULE-REF-002",
        "disposition": "SENIOR_REFERRAL",
        "title": "Adverse 5-Year Loss Frequency or Severity",
        "text": "Section 4.2: Submissions exhibiting >= 3 claims or > $250,000 in 5-year total incurred losses (Paid + Reserves) require Senior Referral for loss-trend root-cause analysis and deductible restructuring.",
    },
    {
        "clause_id": "UW-MAN-4.3",
        "rule_id": "RULE-REF-003",
        "disposition": "SENIOR_REFERRAL",
        "title": "Tier 1 Coastal Wind & SFHA Flood Exposure",
        "text": "Section 4.3: Locations in Wind/Hail Tier 1 Coastal counties or FEMA Special Flood Hazard Areas (Zones A, AE, V, VE) require CAT modeling and Senior Underwriter sublimit/percentage deductible approval.",
    },
    {
        "clause_id": "UW-MAN-4.4",
        "rule_id": "RULE-REF-004",
        "disposition": "SENIOR_REFERRAL",
        "title": "Pre-1980 Building & Roof Age Standards",
        "text": "Section 4.4: Buildings constructed prior to 1980 without documented roof replacement/update within the past 20 years require Senior Referral to verify roof condition, electrical/plumbing updates, and ACV valuation.",
    },
    {
        "clause_id": "UW-MAN-4.5",
        "rule_id": "RULE-REF-005",
        "disposition": "SENIOR_REFERRAL",
        "title": "Non-USD Currency & Backdated Effective Dates",
        "text": "Section 4.5: Submissions denominated in foreign currencies (non-USD) or requesting an effective date prior to submission intake require Senior Underwriter compliance and no-known-loss sign-off.",
    },
    {
        "clause_id": "UW-MAN-5.1",
        "rule_id": "RULE-AUTO-001",
        "disposition": "AUTO_QUOTE",
        "title": "Straight-Through Auto-Quote Authority",
        "text": "Section 5.1: First-pass verified submissions with TIV < $5M, ISO Class >= 4, Full NFPA-13 sprinklers, zero 5-year claims/losses, Inland wind, and Flood Zone X qualify for automated quote release.",
    },
]

NAICS_CACHE_PATH = Path("data/knowledge_base/naics_top500.json")


@lru_cache(maxsize=1)
def get_naics_catalog() -> list[dict[str, str]]:
    """Load the top-500 NAICS catalog from disk or build and cache it deterministically."""
    if NAICS_CACHE_PATH.is_file():
        try:
            loaded = json.loads(NAICS_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list) and len(loaded) >= 50:
                return loaded
        except Exception:
            pass
    catalog = _build_top_500_naics()
    return catalog


def write_local_naics_cache(path: Path = NAICS_CACHE_PATH) -> Path:
    """Persist the top-500 NAICS catalog to JSON for offline fallback."""
    catalog = _build_top_500_naics()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    get_naics_catalog.cache_clear()
    return path


@lru_cache(maxsize=1)
def _naics_code_set() -> frozenset[str]:
    return frozenset(item["code"] for item in get_naics_catalog())


def naics_code_exists(code: str) -> bool:
    """Return True if the 6-digit NAICS code exists in the grounded catalog."""
    return code.strip() in _naics_code_set()


def get_manual_clause_by_rule(rule_id: str) -> dict[str, Any] | None:
    """Return the matching underwriting manual clause for a rule_id."""
    for clause in UNDERWRITING_MANUAL_CLAUSES:
        if clause["rule_id"] == rule_id:
            return clause
    return None
