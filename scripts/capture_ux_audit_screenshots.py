"""
capture_ux_audit_screenshots.py -- Captures 1440px baseline screenshots of every HMS page/tab
plus DOM metrics (visible form fields, table columns, distinct card panels) for Phase 1 UX audit.
"""
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["HMS_DEMO_MODE"] = "1"
os.environ["HMS_DEMO"] = "1"

from database.db_manager import init_db, seed_demo_sample_data
from playwright.sync_api import sync_playwright
from web_app import app

PORT = 5077
BASE_URL = f"http://127.0.0.1:{PORT}"


def main():
    init_db()
    seed_demo_sample_data()
    out_dir = os.path.join("screenshots", "ux_audit")
    os.makedirs(out_dir, exist_ok=True)

    t = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False),
        daemon=True,
    )
    t.start()
    time.sleep(1.5)

    pages = [
        "dashboard", "patients", "doctors", "appointments", "opd-desk",
        "visitors", "health-packages", "referrals", "triage", "emr",
        "prescriptions", "formulary", "orders", "emergency", "icu", "ot",
        "radiology", "telemedicine", "dialysis", "maternity", "physiotherapy",
        "vaccination", "mrd", "lab", "bloodbank", "admissions", "bedboard",
        "transfers", "nursing", "comms", "handover", "discharge", "billing",
        "advances", "insurance", "housekeeping", "dietetics", "ambulance",
        "biomedical", "facility", "cssd", "laundry", "mortuary", "security-log",
        "safety-checklists", "staff", "rosters", "leaves", "capa", "audit",
        "defects", "spc", "infection-control", "patient-feedback", "mm-reviews",
        "users", "departments", "rooms", "backup",
    ]

    metrics = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
        page = ctx.new_page()

        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.wait_for_selector("#demoAccessSection")
        page.screenshot(path=os.path.join(out_dir, "login.png"))

        page.click('button.demo-role-card[data-username="admin"]')
        page.wait_for_selector("#roleWorkspaceContainer .role-workspace-banner", timeout=10000)
        time.sleep(0.4)
        _errs = []

        page.on("response", lambda res: _errs.append(f"{res.status} {res.url}") if res.status >= 400 else None)
        for tab_id in pages:
            _errs.clear()
            eval_err = page.evaluate(f"""() => {{
                try {{
                    window.switchTab('{tab_id}');
                    return null;
                }} catch (e) {{
                    return String(e);
                }}
            }}""")
            time.sleep(0.25)
            m = page.evaluate(f"""() => {{
                const panel = document.getElementById('tab-{tab_id}');
                if (!panel) return null;
                const inputs = panel.querySelectorAll('form input:not([type=hidden]):not([type=checkbox]), form select, form textarea').length;
                const ths = Array.from(panel.querySelectorAll('table thead th')).map(th => th.textContent.trim());
                const cards = panel.querySelectorAll(':scope > .module-layout > div, :scope > .card, :scope > .table-card, :scope > .grid-2col > div, :scope > .dashboard-charts-grid > div').length;
                const nestedCards = panel.querySelectorAll('.card .card, .form-card .stat-card, .table-card .card').length;
                const headers = panel.querySelectorAll('.table-header, .table-toolbar, .module-header').length;
                return {{ inputs, cols: ths.length, colNames: ths, cards, nestedCards, headers }};
            }}""")
            if m is not None:
                m["jsError"] = eval_err
                m["httpErrors"] = list(_errs)
            metrics[tab_id] = m
            page.screenshot(path=os.path.join(out_dir, f"{tab_id}.png"))

        ctx.close()

        # Display board
        dctx = browser.new_context(viewport={"width": 1440, "height": 900})
        dpage = dctx.new_page()
        dpage.goto(f"{BASE_URL}/display/ENT", wait_until="networkidle")
        dpage.screenshot(path=os.path.join(out_dir, "display_ENT.png"))
        dctx.close()

        # Patient portal via patient demo login
        pctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ppage = pctx.new_page()
        ppage.goto(f"{BASE_URL}/login", wait_until="networkidle")
        ppage.click('button.demo-role-card[data-username="patient"]')
        ppage.wait_for_selector("#tab-portal.active", timeout=10000)
        time.sleep(0.3)
        ppage.screenshot(path=os.path.join(out_dir, "portal.png"))
        pctx.close()

        browser.close()

    with open(os.path.join(out_dir, "_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"[+] Captured {len(pages) + 3} 1440px screenshots in {out_dir}")


if __name__ == "__main__":
    main()
