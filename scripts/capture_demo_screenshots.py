"""
capture_demo_screenshots.py -- Regenerates desktop (1440px), tablet (820px), and mobile (390px)
screenshots in /screenshots across login page, admin dashboard (light & dark), and 6 role landing pages
by exercising real one-click Demo Access cards via Playwright.
"""
import os
import sys
import time
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ["HMS_DEMO_MODE"] = "1"
os.environ["HMS_DEMO"] = "1"

from database.db_manager import init_db, seed_demo_sample_data
from web_app import app
from playwright.sync_api import sync_playwright

PORT = 5066
BASE_URL = f"http://127.0.0.1:{PORT}"


def main():
    init_db()
    seed_demo_sample_data()
    os.makedirs("screenshots", exist_ok=True)

    t = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False),
        daemon=True,
    )
    t.start()
    time.sleep(1.5)

    role_landings = [
        ("doctor", "#tab-emr"),
        ("receptionist", "#tab-patients"),
        ("nurse", "#tab-nursing"),
        ("lab_tech", "#tab-lab"),
        ("desk_ent", "#tab-opd-desk"),
        ("cashier", "#tab-billing"),
        ("quality_mgr", "#tab-audit"),
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1. Login Page Desktop + Mobile
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
        page = ctx.new_page()
        page.goto(f"{BASE_URL}/login")
        page.wait_for_load_state("networkidle")
        page.wait_for_selector("#demoAccessSection")
        page.screenshot(path="screenshots/login_demo_desktop.png")

        page.set_viewport_size({"width": 390, "height": 844})
        time.sleep(0.3)
        page.screenshot(path="screenshots/login_demo_mobile_390.png")
        ctx.close()

        # 2. Admin Dashboard: Desktop (light + dark), Tablet (820px), Mobile (390px)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
        page = ctx.new_page()
        page.goto(f"{BASE_URL}/login")
        page.wait_for_load_state("networkidle")
        page.click('button.demo-role-card[data-username="admin"]')
        page.wait_for_selector("#roleWorkspaceContainer .role-workspace-banner", timeout=10000)
        page.wait_for_selector("#kpiThresholdSvgChart svg", timeout=10000)
        time.sleep(0.4)
        page.screenshot(path="screenshots/role_admin_desktop.png")
        page.screenshot(path="screenshots/dashboard_admin_desktop.png")

        # Dark Mode toggle screenshot
        page.click("#themeToggleBtn")
        time.sleep(0.3)
        page.screenshot(path="screenshots/role_admin_dark_desktop.png")
        page.click("#themeToggleBtn")
        time.sleep(0.2)

        # Tablet 820px
        page.set_viewport_size({"width": 820, "height": 900})
        time.sleep(0.3)
        page.screenshot(path="screenshots/role_admin_tablet_820.png")

        # Mobile 390px
        page.set_viewport_size({"width": 390, "height": 844})
        time.sleep(0.3)
        page.screenshot(path="screenshots/role_admin_mobile_390.png")
        ctx.close()

        # 3. Role Landing Pages via One-Click Demo Access (Desktop + Mobile)
        for username, tab_sel in role_landings:
            # Desktop 1440px
            ctx_d = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
            pg_d = ctx_d.new_page()
            pg_d.goto(f"{BASE_URL}/login")
            pg_d.wait_for_load_state("networkidle")
            pg_d.click(f'button.demo-role-card[data-username="{username}"]')
            pg_d.wait_for_selector(f"{tab_sel}.active", timeout=10000)
            pg_d.wait_for_load_state("networkidle")
            time.sleep(0.5)
            pg_d.screenshot(path=f"screenshots/role_{username}_desktop.png")
            ctx_d.close()

            # Mobile 390px
            ctx_m = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light")
            pg_m = ctx_m.new_page()
            pg_m.goto(f"{BASE_URL}/login")
            pg_m.wait_for_load_state("networkidle")
            pg_m.click(f'button.demo-role-card[data-username="{username}"]')
            pg_m.wait_for_selector(f"{tab_sel}.active", timeout=10000)
            pg_m.wait_for_load_state("networkidle")
            time.sleep(0.5)
            pg_m.screenshot(path=f"screenshots/role_{username}_mobile_390.png")
            ctx_m.close()

        # 4. Role-Specific Dashboard Screenshots for 5 key roles
        dashboard_roles = ["admin", "receptionist", "doctor", "lab_tech", "quality_mgr"]
        for username in dashboard_roles:
            ctx_d = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
            pg_d = ctx_d.new_page()
            pg_d.goto(f"{BASE_URL}/login")
            pg_d.wait_for_load_state("networkidle")
            pg_d.click(f'button.demo-role-card[data-username="{username}"]')
            pg_d.wait_for_selector("#roleWorkspaceContainer .role-workspace-banner", state="attached", timeout=10000)
            pg_d.evaluate("window.switchTab('dashboard')")
            pg_d.wait_for_selector("#tab-dashboard.active", timeout=10000)
            if username == "admin":
                pg_d.wait_for_selector("#kpiThresholdSvgChart svg", timeout=10000)
            else:
                pg_d.wait_for_selector("#roleDashboardContainer .role-dash-kpi-grid", timeout=10000)
            pg_d.wait_for_load_state("networkidle")
            time.sleep(0.4)
            pg_d.screenshot(path=f"screenshots/dashboard_{username}_desktop.png")
            ctx_d.close()

        browser.close()
    print("[+] Successfully regenerated desktop, tablet, and mobile demo screenshots in screenshots/")


if __name__ == "__main__":
    main()
