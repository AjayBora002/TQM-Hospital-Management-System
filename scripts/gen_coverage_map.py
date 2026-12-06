"""
gen_coverage_map.py -- Generates docs/HIS_COVERAGE_MAP.md from src/config.py COVERAGE_MAP.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

from config import COVERAGE_MAP


def main():
    counts = {}
    for row in COVERAGE_MAP:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    lines = [
        "# HIS Coverage Map (Honest Implementation Inventory)",
        "",
        "Generated automatically from `COVERAGE_MAP` in `src/config.py` via `scripts/gen_coverage_map.py`.",
        "",
        "## Selected Deep Journey (P0 / P1 Focus)",
        "",
        "In line with the Base Project Guideline (Section 9.1–9.2), this project concentrates **Deep** engineering on the end-to-end **Outpatient Department (OPD) & Clinical Safety Journey**: Patient Registration & UHID -> Slot-Based Appointment Booking (with approved leave blocking) -> OPD Queue & Tokens -> Consultation/EMR (SOAP, coded `encounter_diagnoses`, structured `follow_ups`) -> Drug Formulary Prescribing (allergy/DDI/duplicate/max-dose Poka-Yoke) -> Diagnostic Laboratory (`SR-LAB-05` billing gate, `Accepted` receipt, verify-before-release) -> Itemized Billing & Payments (`bill_items`, `payments`, four-eyes SoD) -> Timestamp KPIs & TQM SPC/Six Sigma -> Security/Audit/Backup. Remaining P2–P4 hospital areas are implemented as Working modules, breadth-level Prototypes, explicitly labelled Simulated stubs, or documented Out-of-Scope boundaries.",
        "",
        "## Summary Counts",
        "",
        ", ".join(f"**{k}:** {counts.get(k, 0)}" for k in ("Deep", "Working", "Prototype", "Simulated", "Not built")) + f" (Total: {len(COVERAGE_MAP)} areas)",
        "",
        "## Area-by-Area Coverage Matrix",
        "",
        "| Area | Priority | Status | Evidence (Code / Tables / Routes) | SRS / Traceability | Honest Scope Note |",
        "|---|---|---|---|---|---|",
    ]
    for r in COVERAGE_MAP:
        lines.append(
            f"| {r['area']} | {r['priority']} | **{r['status']}** | `{r['evidence']}` | {r['srs_ids']} | {r['note']} |"
        )
    lines.append("")

    out_path = os.path.join(BASE_DIR, "docs", "HIS_COVERAGE_MAP.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Generated {out_path} ({len(COVERAGE_MAP)} areas)")


if __name__ == "__main__":
    main()
