"""
test_playwright_roles.py -- Playwright browser verification for HMS
Runs real Chromium browser sessions across multiple roles:
Admin, Doctor, Nurse, Cashier, Patient, Receptionist, Lab Tech, Quality Manager.
Verifies login, navigation, RBAC visibility, topbar readability, hash routing, theme toggling, and mobile drawer.
"""
import os
import sys
import time
import threading
import unittest

# Ensure src is in sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from web_app import app
from database.db_manager import init_db
from api.auth import DEMO_PERSONAS

from playwright.sync_api import sync_playwright

TEST_PORT = 5055
BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


class TestPlaywrightRoles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile, config
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="hms_roles_pw_")
        cls._orig_db = config.DB_PATH
        tmp_db = os.path.join(cls._tmpdir.name, "roles_test.db")
        os.environ["HMS_DB_PATH"] = tmp_db
        config.DB_PATH = tmp_db
        init_db()
        os.environ["HMS_DEMO"] = "1"
        cls.server_thread = threading.Thread(
            target=lambda: app.run(host="127.0.0.1", port=TEST_PORT, debug=False, use_reloader=False),
            daemon=True
        )
        cls.server_thread.start()
        time.sleep(1.5)  # Allow Flask server to initialize
        os.makedirs("screenshots", exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        import config
        config.DB_PATH = cls._orig_db
        os.environ.pop("HMS_DB_PATH", None)
        try:
            cls._tmpdir.cleanup()
        except Exception:
            pass

    def test_browser_roles_verification(self):
        """Verify at least 5 different roles in a real browser with Playwright."""
        test_roles = [
            ("admin", "admin123", "System Administrator"),
            ("doctor", "doctor123", "Doctor"),
            ("nurse", "nurse123", "Nurse"),
            ("cashier", "cash123", "Cashier"),
            ("patient", "patient123", "Patient"),
            ("receptionist", "recep123", "Receptionist"),
            ("desk_ent", "desk123", "OPD Desk Attendant"),
            ("lab_tech", "lab123", "Lab Technician"),
            ("quality_mgr", "quality123", "Quality Manager"),
            ("mrd_officer", "mrd123", "MRD Officer"),
            ("telemed_doc", "tele123", "Telemedicine Doctor"),
            ("physiotherapist", "physio123", "Physiotherapist"),
            ("infection_control", "ic123", "Infection Control Nurse"),
            ("security_officer", "sec123", "Security Officer"),
            ("mortuary_attendant", "mort123", "Mortuary Attendant"),
            ("cssd_tech", "cssd123", "CSSD Technician")
        ]

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            for username, password, expected_role in test_roles:
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                page = context.new_page()

                console_errors = []
                page.on("console", lambda msg: print(f"[{username}] JS CONSOLE [{msg.type}]: {msg.text}"))
                page.on("pageerror", lambda err: print(f"[{username}] JS PAGE ERROR: {err}"))

                # 1. Unauthenticated root redirects to /login
                page.goto(f"{BASE_URL}/")
                page.wait_for_load_state("networkidle")
                self.assertIn("login", page.url.lower(), f"Unauthenticated request should redirect to /login, got {page.url}")

                # 2. Fill login credentials and submit
                page.fill("#username", username)
                page.fill("#password", password)
                page.click("#submitBtn")

                # Wait for redirect to dashboard
                page.wait_for_url(f"{BASE_URL}/", timeout=10000)
                page.wait_for_load_state("networkidle")
                time.sleep(0.5)

                # 3. Verify user name and role badge in topbar and sidebar
                topbar_role = page.text_content("#currentRoleBadge")
                self.assertIn(expected_role, topbar_role)

                sidebar_user_name = page.text_content("#sidebarUserName")
                self.assertTrue(len(sidebar_user_name.strip()) > 0)

                # 4. Verify role workspace banner rendered on Dashboard (waits for async loadCurrentUser)
                page.wait_for_selector("#roleWorkspaceContainer .role-workspace-banner", timeout=8000)
                workspace_banner = page.locator("#roleWorkspaceContainer .role-workspace-banner")
                self.assertTrue(workspace_banner.count() > 0, f"Role workspace banner missing for {expected_role}")

                # 5. Role-specific module visibility check
                if expected_role == "Patient":
                    # Patient should NOT see EMR, Lab admin, Billing management, etc.
                    emr_btn = page.locator('.nav-item[data-tab="emr"]')
                    if emr_btn.count() > 0:
                        self.assertFalse(emr_btn.is_visible(), "Patient must not see EMR tab")
                    # Patient SHOULD see portal
                    portal_btn = page.locator('.nav-item[data-tab="portal"]')
                    self.assertTrue(portal_btn.is_visible(), "Patient must see portal tab")
                elif expected_role == "Cashier":
                    # Cashier should NOT see EMR
                    emr_btn = page.locator('.nav-item[data-tab="emr"]')
                    if emr_btn.count() > 0:
                        self.assertFalse(emr_btn.is_visible(), "Cashier must not see EMR tab")
                    # Cashier SHOULD see billing
                    billing_btn = page.locator('.nav-item[data-tab="billing"]')
                    self.assertTrue(billing_btn.is_visible(), "Cashier must see billing tab")
                elif expected_role == "Doctor":
                    # Doctor SHOULD see triage, emr, prescriptions, orders
                    emr_btn = page.locator('.nav-item[data-tab="emr"]')
                    self.assertTrue(emr_btn.is_visible(), "Doctor must see EMR tab")
                elif expected_role == "MRD Officer":
                    mrd_btn = page.locator('.nav-item[data-tab="mrd"]')
                    self.assertTrue(mrd_btn.is_visible(), "MRD Officer must see MRD tab")
                    bill_btn = page.locator('.nav-item[data-tab="billing"]')
                    if bill_btn.count() > 0:
                        self.assertFalse(bill_btn.is_visible(), "MRD Officer must not see billing")
                elif expected_role == "Telemedicine Doctor":
                    tele_btn = page.locator('.nav-item[data-tab="telemedicine"]')
                    self.assertTrue(tele_btn.is_visible(), "Telemed Doctor must see telemedicine tab")
                    bill_btn = page.locator('.nav-item[data-tab="billing"]')
                    if bill_btn.count() > 0:
                        self.assertFalse(bill_btn.is_visible(), "Telemed Doctor must not see billing")
                elif expected_role == "Physiotherapist":
                    pt_btn = page.locator('.nav-item[data-tab="physiotherapy"]')
                    self.assertTrue(pt_btn.is_visible(), "Physio must see physiotherapy tab")
                elif expected_role == "Infection Control Nurse":
                    ic_btn = page.locator('.nav-item[data-tab="infection-control"]')
                    self.assertTrue(ic_btn.is_visible(), "Infection nurse must see infection control tab")
                elif expected_role == "Security Officer":
                    sec_btn = page.locator('.nav-item[data-tab="security-log"]')
                    self.assertTrue(sec_btn.is_visible(), "Security officer must see security tab")
                elif expected_role == "Mortuary Attendant":
                    mor_btn = page.locator('.nav-item[data-tab="mortuary"]')
                    self.assertTrue(mor_btn.is_visible(), "Mortuary attendant must see mortuary tab")
                elif expected_role == "CSSD Technician":
                    cssd_btn = page.locator('.nav-item[data-tab="cssd"]')
                    self.assertTrue(cssd_btn.is_visible(), "CSSD technician must see CSSD tab")
                elif expected_role == "OPD Desk Attendant":
                    opd_btn = page.locator('.nav-item[data-tab="opd-desk"]')
                    self.assertTrue(opd_btn.is_visible(), "OPD Desk Attendant must see OPD Token Desk tab")
                    emr_btn = page.locator('.nav-item[data-tab="emr"]')
                    if emr_btn.count() > 0:
                        self.assertFalse(emr_btn.is_visible(), "OPD Desk Attendant must not see EMR tab")
                elif expected_role == "Receptionist":
                    nursing_btn = page.locator('.nav-item[data-tab="nursing"]')
                    if nursing_btn.count() > 0:
                        self.assertFalse(nursing_btn.is_visible(), "Receptionist must not see nursing tab")
                    backup_card = page.locator('#dashboardBackupCard')
                    if backup_card.count() > 0:
                        self.assertFalse(backup_card.is_visible(), "Receptionist must not see database backup card")
                elif expected_role == "System Administrator":
                    backup_card = page.locator('#dashboardBackupCard')
                    self.assertTrue(backup_card.is_visible(), "System Administrator must see database backup card")

                # 6. Test Accordion expansion
                first_header = page.locator(".sidebar-section-header").first
                if first_header.count() > 0 and first_header.is_visible():
                    first_header.click()
                    time.sleep(0.2)

                # 7. Test Hash Routing
                if expected_role in ("System Administrator", "Doctor"):
                    page.evaluate("window.switchTab('patients')")
                    time.sleep(0.3)
                    self.assertIn("#patients", page.url)

                # 8. Test Dark/Light Theme Toggle
                theme_btn = page.locator("#themeToggleBtn")
                if theme_btn.count() > 0:
                    theme_btn.click()
                    time.sleep(0.2)
                    theme = page.get_attribute("html", "data-theme")
                    self.assertEqual(theme, "dark")
                    theme_btn.click()
                    time.sleep(0.2)
                    theme = page.get_attribute("html", "data-theme")
                    self.assertEqual(theme, "light")

                # 9. Test Command Palette (Ctrl+K)
                page.keyboard.press("Control+KeyK")
                time.sleep(0.3)
                cmd_palette = page.locator("#cmdPaletteOverlay")
                self.assertTrue(cmd_palette.is_visible(), "Command palette should open on Ctrl+K")
                page.keyboard.press("Escape")
                time.sleep(0.2)

                # 10. Take screenshot
                screenshot_path = f"screenshots/role_{username}_desktop.png"
                page.screenshot(path=screenshot_path)
                self.assertTrue(os.path.exists(screenshot_path))

                # Also test tablet (820px) and mobile (390px) for Admin
                if username == "admin":
                    # Tablet 820px
                    page.set_viewport_size({"width": 820, "height": 900})
                    time.sleep(0.3)
                    page.screenshot(path="screenshots/role_admin_tablet_820.png")

                    # Mobile 390px
                    page.set_viewport_size({"width": 390, "height": 844})
                    time.sleep(0.3)
                    # Test mobile hamburger opening
                    page.evaluate("window.toggleSidebar()")
                    time.sleep(0.3)
                    sidebar = page.locator("#appSidebar")
                    self.assertTrue(sidebar.is_visible())
                    page.screenshot(path="screenshots/role_admin_mobile_390.png")

                context.close()

            browser.close()

    def test_receptionist_doctors_full_width_and_no_overflow(self):
        """Receptionist on #doctors sees full-width table (>=80% content area), no horizontal scroll at >=1024px, full phone, and 390px card layout."""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))

            # Log in as Receptionist
            page.goto(f"{BASE_URL}/login")
            page.wait_for_load_state("networkidle")
            page.fill("#username", "receptionist")
            page.fill("#password", "recep123")
            page.click("#submitBtn")
            page.wait_for_url(f"{BASE_URL}/", timeout=10000)
            page.wait_for_selector("#roleWorkspaceContainer .role-workspace-banner", timeout=8000)

            # Navigate to #doctors
            page.evaluate("window.switchTab('doctors')")
            page.wait_for_selector("#doctors-table-body tr", timeout=8000)
            time.sleep(0.4)

            for vp_w, vp_h in [(1440, 900), (1024, 768)]:
                page.set_viewport_size({"width": vp_w, "height": vp_h})
                time.sleep(0.25)

                metrics = page.evaluate("""() => {
                    const panel = document.getElementById('tab-doctors');
                    const layout = panel.querySelector('.module-layout');
                    const formCard = document.getElementById('doctor-form-card');
                    const tableCard = panel.querySelector('.table-card');
                    const tableWrap = panel.querySelector('.table-responsive');
                    const viewport = document.querySelector('.content-viewport') || document.querySelector('main');
                    const firstPhoneCell = document.querySelector('#doctors-table-body tr td:nth-child(4)');
                    return {
                        formHiddenAttr: formCard ? formCard.hidden : null,
                        formVisible: formCard ? (formCard.offsetWidth > 0 && formCard.offsetHeight > 0) : false,
                        hasSingleClass: layout ? layout.classList.contains('module-layout--single') : false,
                        tableCardWidth: tableCard ? tableCard.getBoundingClientRect().width : 0,
                        viewportInnerWidth: viewport ? viewport.clientWidth - parseFloat(getComputedStyle(viewport).paddingLeft) - parseFloat(getComputedStyle(viewport).paddingRight) : 0,
                        scrollWidth: tableWrap ? tableWrap.scrollWidth : 0,
                        clientWidth: tableWrap ? tableWrap.clientWidth : 0,
                        phoneText: firstPhoneCell ? firstPhoneCell.textContent.trim() : '',
                        phoneTruncated: firstPhoneCell ? (firstPhoneCell.scrollWidth > firstPhoneCell.clientWidth + 1) : true
                    };
                }""")

                self.assertTrue(metrics["formHiddenAttr"], f"Doctor form should have hidden attribute at {vp_w}px")
                self.assertFalse(metrics["formVisible"], f"Doctor form should not be visible at {vp_w}px")
                self.assertTrue(metrics["hasSingleClass"], f".module-layout should have module-layout--single at {vp_w}px")
                self.assertGreaterEqual(
                    metrics["tableCardWidth"],
                    0.80 * metrics["viewportInnerWidth"],
                    f"Doctors table-card width {metrics['tableCardWidth']} < 80% of content area {metrics['viewportInnerWidth']} at {vp_w}px"
                )
                self.assertLessEqual(
                    metrics["scrollWidth"],
                    metrics["clientWidth"],
                    f"Doctors table overflows horizontally at {vp_w}px: scrollWidth={metrics['scrollWidth']} clientWidth={metrics['clientWidth']}"
                )
                self.assertRegex(metrics["phoneText"], r"\+91-\d{5}-\d{5}|\d{10}", "Doctor phone must display in full")
                self.assertFalse(metrics["phoneTruncated"], f"Doctor phone cell truncated at {vp_w}px")

            # Verify 390px mobile card layout is intact
            page.set_viewport_size({"width": 390, "height": 844})
            time.sleep(0.3)
            mobile_styles = page.evaluate("""() => {
                const tr = document.querySelector('#doctors-table-body tr');
                const td = document.querySelector('#doctors-table-body tr td:nth-child(4)');
                const tbl = document.querySelector('#tab-doctors table');
                return {
                    hasMobileClass: tbl ? tbl.classList.contains('mobile-card-table') : false,
                    trDisplay: tr ? getComputedStyle(tr).display : '',
                    tdDisplay: td ? getComputedStyle(td).display : '',
                    phoneLabel: td ? td.getAttribute('data-label') : ''
                };
            }""")
            self.assertTrue(mobile_styles["hasMobileClass"], "Doctors table must retain mobile-card-table class")
            self.assertEqual(mobile_styles["trDisplay"], "block", "Mobile card row must be display:block at 390px")
            self.assertEqual(mobile_styles["tdDisplay"], "flex", "Mobile card cell must be display:flex at 390px")
            self.assertEqual((mobile_styles["phoneLabel"] or "").lower(), "phone")

            # Also verify Receptionist on #billing collapses .module-layout to single column
            page.set_viewport_size({"width": 1440, "height": 900})
            page.evaluate("window.switchTab('billing')")
            time.sleep(0.3)
            billing_metrics = page.evaluate("""() => {
                const panel = document.getElementById('tab-billing');
                const layout = panel.querySelector('.module-layout');
                const formCard = layout.querySelector('.form-card');
                const tableCard = layout.querySelector('.table-card');
                const viewport = document.querySelector('.content-viewport') || document.querySelector('main');
                return {
                    formHidden: formCard ? formCard.hidden : null,
                    hasSingleClass: layout ? layout.classList.contains('module-layout--single') : false,
                    tableWidth: tableCard ? tableCard.getBoundingClientRect().width : 0,
                    viewportInner: viewport ? viewport.clientWidth - parseFloat(getComputedStyle(viewport).paddingLeft) - parseFloat(getComputedStyle(viewport).paddingRight) : 0
                };
            }""")
            self.assertTrue(billing_metrics["formHidden"])
            self.assertTrue(billing_metrics["hasSingleClass"])
            self.assertGreaterEqual(billing_metrics["tableWidth"], 0.80 * billing_metrics["viewportInner"])

            # Verify Receptionist switching to #dashboard renders 'Front Desk Overview' without Admin/revenue grids
            page.evaluate("window.switchTab('dashboard')")
            page.wait_for_selector("#roleDashboardContainer .role-dash-kpi-grid", timeout=8000)
            dash_state = page.evaluate("""() => {
                const title = document.getElementById('dashboardPageTitle')?.textContent?.trim();
                const adminStats = document.getElementById('adminDashboardStatsGrid');
                const adminAudit = document.getElementById('dashboardAuditCard');
                const roleDashText = document.getElementById('roleDashboardContainer')?.textContent || '';
                return {
                    title,
                    adminHidden: adminStats ? adminStats.hidden : false,
                    auditVisible: adminAudit ? (adminAudit.offsetWidth > 0 && adminAudit.offsetHeight > 0) : false,
                    hasRevenueWord: /Total Revenue|Revenue Collected/i.test(roleDashText),
                    hasFrontDeskMetrics: roleDashText.includes(\"Today's Appointments\") && roleDashText.includes('No-Show Rate')
                };
            }""")
            self.assertEqual(dash_state["title"], "Front Desk Overview")
            self.assertTrue(dash_state["adminHidden"])
            self.assertFalse(dash_state["auditVisible"])
            self.assertFalse(dash_state["hasRevenueWord"])
            self.assertTrue(dash_state["hasFrontDeskMetrics"])

            self.assertEqual(errors, [], f"Unexpected JS errors: {errors}")
            context.close()
            browser.close()

    def test_clinical_editorial_visual_smoke(self):
        """Smoke-test login, dashboard, doctors, patients, and opd-desk across 4 roles, 3 widths, and 2 themes."""
        # 1. Verify self-hosted font payload stays under 400 KB budget
        fonts_dir = os.path.join(os.path.dirname(__file__), "..", "src", "static", "fonts")
        font_files = [
            os.path.join(fonts_dir, f)
            for f in os.listdir(fonts_dir)
            if f.endswith(".woff2")
        ]
        self.assertGreaterEqual(len(font_files), 3, "Self-hosted WOFF2 fonts must exist offline")
        total_font_bytes = sum(os.path.getsize(f) for f in font_files)
        self.assertLessEqual(total_font_bytes, 400 * 1024, f"Font bundle too large: {total_font_bytes} bytes")

        role_screens = [
            ("admin", "admin123", ["dashboard", "doctors", "patients", "opd-desk"]),
            ("receptionist", "recep123", ["dashboard", "doctors", "patients"]),
            ("doctor", "doctor123", ["dashboard", "doctors", "patients"]),
            ("desk_ent", "desk123", ["dashboard", "opd-desk", "patients"]),
        ]
        viewports = [(1440, 900), (820, 900), (390, 844)]
        themes = ["light", "dark"]

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # Verify /login across viewports and themes
            login_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            login_page = login_ctx.new_page()
            login_errors = []
            login_failed_http = []
            login_page.on("pageerror", lambda err: login_errors.append(str(err)))
            login_page.on("console", lambda msg: login_errors.append(msg.text) if msg.type == "error" else None)
            login_page.on("response", lambda res: login_failed_http.append(f"{res.status} {res.url}") if res.status >= 400 else None)

            login_page.goto(f"{BASE_URL}/login", wait_until="networkidle")
            for theme in themes:
                login_page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                for w, h in viewports:
                    login_page.set_viewport_size({"width": w, "height": h})
                    time.sleep(0.1)
                    ov = login_page.evaluate("() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
                    self.assertLessEqual(
                        ov["sw"],
                        ov["cw"] + 1,
                        f"/login horizontal overflow in {theme} at {w}x{h}: {ov['sw']} > {ov['cw']}"
                    )
            self.assertEqual(login_errors, [], f"/login console/page errors: {login_errors}")
            self.assertEqual(login_failed_http, [], f"/login HTTP >=400 assets: {login_failed_http}")
            login_ctx.close()

            # Verify 4 roles across their permitted screens, 3 widths, and both themes
            for username, password, screens in role_screens:
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)

                page.goto(f"{BASE_URL}/login", wait_until="networkidle")
                page.fill("#username", username)
                page.fill("#password", password)
                page.click("#submitBtn")
                page.wait_for_url(f"{BASE_URL}/", timeout=10000)
                page.wait_for_load_state("networkidle")
                time.sleep(0.35)

                for screen in screens:
                    page.evaluate(f"if (typeof window.switchTab === 'function') window.switchTab('{screen}')")
                    time.sleep(0.25)
                    for theme in themes:
                        page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                        for w, h in viewports:
                            page.set_viewport_size({"width": w, "height": h})
                            time.sleep(0.1)
                            ov = page.evaluate(
                                "() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })"
                            )
                            self.assertLessEqual(
                                ov["sw"],
                                ov["cw"] + 1,
                                f"Role={username} screen=#{screen} theme={theme} {w}x{h} horizontal overflow: {ov['sw']} > {ov['cw']}"
                            )

                self.assertEqual(errors, [], f"Visual smoke errors for {username}: {errors}")
                ctx.close()

            # Verify public OPD display board at 1440x900
            disp_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            disp_page = disp_ctx.new_page()
            disp_errors = []
            disp_page.on("pageerror", lambda err: disp_errors.append(str(err)))
            disp_page.on("console", lambda msg: disp_errors.append(msg.text) if msg.type == "error" else None)
            disp_page.goto(f"{BASE_URL}/display/ENT", wait_until="networkidle")
            disp_ov = disp_page.evaluate("() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
            self.assertLessEqual(disp_ov["sw"], disp_ov["cw"] + 1)
            self.assertEqual(disp_errors, [])
            disp_ctx.close()

            browser.close()


if __name__ == "__main__":
    unittest.main()
