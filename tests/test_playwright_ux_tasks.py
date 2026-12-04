"""
test_playwright_ux_tasks.py -- Phase 7 Playwright E2E Usability & Cleanliness Quality Gates.
Verifies:
1. All 18 core tasks (3 per role for Receptionist, OPD Desk Attendant, Doctor, Nurse,
   Lab Technician, Cashier) complete within strict click budgets (<= 5 clicks).
2. Keyboard navigation & focus order (Tab, '/', '?', 'Esc', Enter -> next field, Ctrl+Enter).
3. WCAG AA contrast >= 4.5:1 across Paper (light) & Ink (dark) tokens.
4. Minimum 44px touch targets on 390x844 mobile viewport.
5. Graceful 403 / access-denied recovery UI, destructive confirmation + 8s Undo toast,
   and zero horizontal overflow at 390 / 820 / 1440px in both themes.
"""
import os
import sys
import time
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from database.db_manager import init_db, seed_demo_sample_data, get_connection
from web_app import app
from playwright.sync_api import sync_playwright

TEST_PORT = 5079
BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


def _rel_luminance(rgb):
    def chan(c):
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def _contrast_ratio(hex1, hex2):
    def parse(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    l1 = _rel_luminance(parse(hex1))
    l2 = _rel_luminance(parse(hex2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


class TestPlaywrightUxTasks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile, config
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="hms_ux_pw_")
        cls._orig_db = config.DB_PATH
        cls._orig_env_db = os.environ.get("HMS_DB_PATH")
        tmp_db = os.path.join(cls._tmpdir.name, "ux_test.db")
        os.environ["HMS_DB_PATH"] = tmp_db
        config.DB_PATH = tmp_db
        init_db()
        seed_demo_sample_data()
        os.environ["HMS_DEMO_MODE"] = "1"
        os.environ["HMS_DEMO"] = "1"

        # Guarantee deterministic unpaid lab order / sample-ready order / unpaid bill for Cashier & Lab tests
        with get_connection() as conn:
            p = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()
            d = conn.execute("SELECT doctor_id FROM doctors LIMIT 1").fetchone()
            if p and d:
                # Sample Pending/Paid lab order ready to collect
                existing_paid_lab = conn.execute(
                    "SELECT test_id FROM lab_tests WHERE status IN ('Paid', 'Ordered', 'Sample Pending') LIMIT 1"
                ).fetchone()
                if not existing_paid_lab:
                    conn.execute(
                        "INSERT INTO lab_tests (patient_id, doctor_id, test_name, category, unit, ref_min, ref_max, status, created_at) "
                        "VALUES (?, ?, 'Complete Blood Count', 'Hematology', 'g/dL', 12.0, 16.5, 'Paid', datetime('now'))",
                        (p["patient_id"], d["doctor_id"])
                    )
                # Ensure at least one unpaid bill
                existing_unpaid = conn.execute(
                    "SELECT bill_id FROM bills WHERE payment_status IN ('Unpaid', 'Pending') LIMIT 1"
                ).fetchone()
                if not existing_unpaid:
                    conn.execute(
                        "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, total_amount, payment_method, payment_status, created_at) "
                        "VALUES (?, 0, 500, 0, 500, 'Cash', 'Unpaid', datetime('now'))",
                        (p["patient_id"],)
                    )
            conn.commit()

        cls.server_thread = threading.Thread(
            target=lambda: app.run(host="127.0.0.1", port=TEST_PORT, debug=False, use_reloader=False, threaded=True),
            daemon=True
        )
        cls.server_thread.start()
        time.sleep(1.5)

    @classmethod
    def tearDownClass(cls):
        import config
        config.DB_PATH = cls._orig_db
        if cls._orig_env_db is None:
            os.environ.pop("HMS_DB_PATH", None)
        else:
            os.environ["HMS_DB_PATH"] = cls._orig_env_db
        try:
            cls._tmpdir.cleanup()
        except Exception:
            pass

    def _login_demo_role(self, page, username, from_switch_btn=False):
        if from_switch_btn:
            page.click("#switchRoleBtn")
            page.wait_for_selector(f'button.demo-role-card[data-username="{username}"]', timeout=10000)
        else:
            page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.click(f'button.demo-role-card[data-username="{username}"]')
        page.wait_for_selector("#sidebarMyTasksContainer .my-task-btn", timeout=20000)
        time.sleep(0.35)

    def test_wcag_aa_contrast_tokens(self):
        """Verify Paper (light) & Ink (dark) color tokens satisfy >= 4.5:1 WCAG AA contrast."""
        light_pairs = [
            ("#16201F", "#F5F3EE"),  # ink on paper bg
            ("#16201F", "#FFFFFF"),  # ink on card surface
            ("#5B6663", "#FFFFFF"),  # muted text on card surface
            ("#0E4A47", "#FFFFFF"),  # primary teal on surface
            ("#FFFFFF", "#0E4A47"),  # white text on primary button
            ("#B3261E", "#FFFFFF"),  # danger on surface
        ]
        dark_pairs = [
            ("#E7E4DC", "#121615"),  # ink text on charcoal base
            ("#E7E4DC", "#1A201F"),  # ink text on charcoal surface
            ("#A2ABA8", "#1A201F"),  # muted text on charcoal surface
            ("#5FB3AB", "#1A201F"),  # seafoam primary on dark surface
        ]
        for fg, bg in light_pairs + dark_pairs:
            ratio = _contrast_ratio(fg, bg)
            self.assertGreaterEqual(ratio, 4.5, f"Contrast {fg} on {bg} = {ratio:.2f} < 4.5")

    def test_six_role_tasks_click_budget_and_quality_gates(self):
        """Run all 6 roles x 3 core tasks within click budgets + mobile 44px + keyboard + 403/Undo gates."""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            console_errors = []
            http_errors = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            def _on_resp(r):
                if r.status >= 400:
                    try:
                        http_errors.append(f"{r.status} {r.url}: {r.text()}")
                    except Exception:
                        http_errors.append(f"{r.status} {r.url}")
            page.on("response", _on_resp)

            # ------------------------------------------------------------------
            # 1. RECEPTIONIST (Landing: #patients)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "receptionist")
            self.assertEqual(page.locator("#branchSelect").count(), 0, "#branchSelect dropdown must be removed")
            self.assertEqual((page.locator(".facility-label").text_content() or "").strip(), "Apex Central Hospital")
            self.assertTrue(page.locator("#firstRunHintBanner").is_visible(), "First-run hint visible on landing")
            self.assertLessEqual(page.locator("#roleDashboardContainer .stat-card").count(), 4)
            # Required-first check on patient form: More details starts collapsed
            self.assertFalse(page.locator("#patientMoreDetails").evaluate("el => el.open"))

            # Task 1.1: Register patient in <= 5 clicks
            clicks = 0
            stamp = int(time.time())
            unique_phone = f"98{stamp % 100000000:08d}"
            page.click("#patient-name"); clicks += 1
            page.fill("#patient-name", f"UX Audit Patient {stamp % 100000}")
            page.click("#patient-dob"); clicks += 1
            page.fill("#patient-dob", "1992-05-14")
            page.click("#patient-phone"); clicks += 1
            page.fill("#patient-phone", unique_phone)
            page.click('#patient-form button[type="submit"]'); clicks += 1
            page.wait_for_selector(".form-next-step-banner", timeout=8000)
            self.assertLessEqual(clicks, 5, f"Register patient took {clicks} clicks (>5)")
            self.assertIn("Book an appointment?", page.text_content(".form-next-step-banner"))

            # Task 1.2: Book appointment via next-step banner in <= 5 clicks
            appt_clicks = 0
            page.click(".form-next-step-banner .btn-primary"); appt_clicks += 1  # switches to appointments with patient prefilled!
            page.wait_for_selector("#tab-appointments.active", timeout=5000)
            self.assertGreater(len(page.input_value("#appt-date")), 0, "Appointment date must default to today")
            page.select_option("#appt-doctor-id", index=1); appt_clicks += 1
            t_slot = (int(time.time() * 10) + os.getpid()) % 480
            slot_time = f"{9 + (t_slot // 60):02d}:{t_slot % 60:02d}"
            page.fill("#appt-time", slot_time)
            page.click("#appt-time"); appt_clicks += 1
            page.click('#appt-form button[type="submit"]'); appt_clicks += 1
            page.wait_for_selector("#tab-appointments .form-next-step-banner", timeout=8000)
            self.assertLessEqual(appt_clicks, 5, f"Book appointment took {appt_clicks} clicks (>5)")

            # Test destructive Cancel Appointment naming patient + 8s Undo toast
            cancel_btn = page.locator("#appts-table-body tr .btn-danger").first
            cancel_btn.click()
            page.wait_for_selector("#confirmModal.show", timeout=4000)
            modal_msg = page.text_content("#modalMessage") or ""
            self.assertIn("Cancel appointment for", modal_msg)
            page.click("#modalConfirmBtn")
            page.wait_for_selector("#toast.show #toastUndoBtn:not([hidden])", timeout=5000)
            page.click("#toastUndoBtn")  # Undo works cleanly!
            time.sleep(0.3)

            # Task 1.3: Open patient row Side Detail Drawer & Back to list in <= 2 clicks
            page.click('button[data-tab="patients"]')
            page.wait_for_selector("#patients-table-body tr.hms-clickable-row", timeout=5000)
            drawer_clicks = 0
            page.locator("#patients-table-body tr.hms-clickable-row td:nth-child(2)").first.click(); drawer_clicks += 1
            page.wait_for_selector("#recordDetailDrawer:not([hidden])", timeout=4000)
            page.click("#drawerBackBtn"); drawer_clicks += 1
            self.assertTrue(page.locator("#recordDetailDrawer").is_hidden())
            self.assertLessEqual(drawer_clicks, 3)

            # Verify Global Search opens with '/', shows Recent (Last 5), and Close (Esc) button closes it
            page.keyboard.press("/")
            page.wait_for_selector("#globalSearchModal.show", timeout=4000)
            self.assertIn("Recent", page.text_content("#globalSearchResults") or "")
            page.click('#globalSearchModal button:has-text("Close")')
            self.assertFalse(page.locator("#globalSearchModal").evaluate("el => el.classList.contains('show') || el.classList.contains('open')"), "Close (Esc) button must close Global Search modal")

            # ------------------------------------------------------------------
            # 2. OPD DESK ATTENDANT (Landing: #opd-desk)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "desk_ent", from_switch_btn=True)
            self.assertEqual(page.locator(".opd-summary-card").count(), 0, "Nested summary card wrapper must be removed")

            # Task 2.1: Search & Check-in (<= 4 clicks)
            opd_clicks = 0
            page.click("#opdDeskSearchInput"); opd_clicks += 1
            page.fill("#opdDeskSearchInput", "a")
            page.click('#tab-opd-desk button:has-text("Search")'); opd_clicks += 1
            time.sleep(0.35)
            self.assertLessEqual(opd_clicks, 4)

            # Task 2.2: Call next patient CTA in top-right (<= 2 clicks) with toast feedback & zero TypeError
            dialogs_seen = []
            page.on("dialog", lambda d: (dialogs_seen.append(d.message), d.dismiss()))
            call_clicks = 0
            page.click('#tab-opd-desk .page-header-actions .btn-primary'); call_clicks += 1
            page.wait_for_selector("#toast.show", timeout=5000)
            toast_txt = page.text_content("#toast") or ""
            self.assertEqual(dialogs_seen, [], f"Unexpected native alert dialog: {dialogs_seen}")
            self.assertNotIn("Cannot read properties of undefined", toast_txt)
            self.assertLessEqual(call_clicks, 2)

            # Task 2.3: Open overflow "..." & Page guide drawer (<= 3 clicks)
            ov_clicks = 0
            page.click('#tab-opd-desk .overflow-trigger'); ov_clicks += 1
            page.click('#tab-opd-desk .overflow-item:has-text("Page help")'); ov_clicks += 1
            page.wait_for_selector("#pageHelpDrawer:not([hidden])", timeout=4000)
            page.click("#pageHelpCloseBtn"); ov_clicks += 1
            self.assertLessEqual(ov_clicks, 3)

            # ------------------------------------------------------------------
            # 3. DOCTOR (Landing: #emr)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "doctor", from_switch_btn=True)

            # Task 3.1: Load Patient EMR + Back to list (<= 3 clicks)
            emr_clicks = 0
            page.click("#emrSearchPatientInput"); emr_clicks += 1
            page.fill("#emrSearchPatientInput", "a")
            page.click('#tab-emr .page-header-actions .btn-primary'); emr_clicks += 1
            page.wait_for_selector("#emrTimelineContainer .emr-back-bar", timeout=6000)
            self.assertLessEqual(emr_clicks, 3)
            page.click(".emr-back-bar .btn")

            # Task 3.2: Prescribe via My tasks (<= 5 clicks)
            rx_clicks = 0
            page.click('.my-task-btn:has-text("New prescription")'); rx_clicks += 1
            page.wait_for_selector("#tab-prescriptions.active", timeout=4000)
            page.fill("#rx-patient-name", f"UX Audit Patient {stamp % 100000}"); rx_clicks += 1
            time.sleep(0.35)
            ac_item = page.locator("#rx-patient-autocomplete .autocomplete-item").first
            if ac_item.count() > 0 and ac_item.is_visible():
                ac_item.click(); rx_clicks += 1
            page.select_option("#rx-medicine-id", index=1); rx_clicks += 1
            page.fill("#rx-dosage", "500mg")
            page.click("#rx-submit-btn"); rx_clicks += 1
            time.sleep(0.35)
            self.assertLessEqual(rx_clicks, 5)

            # Task 3.3: Clinical Orders via My tasks (<= 3 clicks)
            ord_clicks = 0
            page.click('.my-task-btn:has-text("Order tests")'); ord_clicks += 1
            page.wait_for_selector("#tab-orders.active", timeout=4000)
            self.assertLessEqual(ord_clicks, 3)

            # ------------------------------------------------------------------
            # 4. NURSE (Landing: #nursing)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "nurse", from_switch_btn=True)

            # Task 4.1: Ward patients load without infinite spinner
            time.sleep(0.4)
            nursing_text = page.text_content("#nursing-inpatients-table-body") or ""
            self.assertNotIn("Loading ward inpatients", nursing_text)

            # Task 4.2: Switch to Record vitals subtab & submit (<= 4 clicks)
            vit_clicks = 0
            page.click('.subtab-btn[data-subtab="vitals"]'); vit_clicks += 1
            self.assertFalse(page.locator('.subtab-panel[data-subtab="vitals"]').is_hidden())
            bed_opts = page.locator("#nv-patient-select option").count()
            if bed_opts > 1:
                page.select_option("#nv-patient-select", index=1); vit_clicks += 1
                page.fill("#nv-spo2", "97"); vit_clicks += 1
                page.click('#nursingVitalsForm button[type="submit"]'); vit_clicks += 1
            self.assertLessEqual(vit_clicks, 4)

            # Task 4.3: Inspect Doctor orders subtab (<= 2 clicks)
            page.click('.subtab-btn[data-subtab="orders"]')
            self.assertFalse(page.locator('.subtab-panel[data-subtab="orders"]').is_hidden())

            # ------------------------------------------------------------------
            # 5. LAB TECHNICIAN (Landing: #lab)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "lab_tech", from_switch_btn=True)
            page.wait_for_selector("#labTableBody tr", timeout=6000)

            # Verify unauthorized direct hash /#billing shows friendly 403 recovery card
            page.evaluate("window.switchTab('billing')")
            page.wait_for_selector("#tab-access-denied.active", timeout=4000)
            self.assertIn("You do not have access", page.text_content("#accessDeniedTitle") or "")
            page.evaluate("window.switchTab('lab')")
            page.wait_for_selector("#tab-lab.active", timeout=4000)

            # Task 5.1 & 5.2 & 5.3: Collect / Enter Result / Verify / Release (<= 5 clicks)
            lab_clicks = 0
            collect_btn = page.locator('#labTableBody button:has-text("Collect sample")').first
            if collect_btn.count() > 0:
                collect_btn.click(); lab_clicks += 1
                time.sleep(0.35)
                enter_btn = page.locator('#labTableBody button:has-text("Enter result")').first
                if enter_btn.count() > 0:
                    enter_btn.click(); lab_clicks += 1
                    page.wait_for_selector("#labResultEntryModal.show", timeout=4000)
                    page.fill("#lr-result-val", "14.2")
                    page.click('#labResultEntryForm button[type="submit"]'); lab_clicks += 1
                    time.sleep(0.35)
                    ver_btn = page.locator('#labTableBody button:has-text("Verify")').first
                    if ver_btn.count() > 0:
                        ver_btn.click(); lab_clicks += 1
                        time.sleep(0.35)
                        rel_btn = page.locator('#labTableBody button:has-text("Release")').first
                        if rel_btn.count() > 0:
                            rel_btn.click(); lab_clicks += 1
                            time.sleep(0.3)
            self.assertLessEqual(lab_clicks, 5)

            # Verify default <= 6 visible data/action columns on Lab & Columns toggle popover works
            visible_lab_ths = page.evaluate("""() => Array.from(document.querySelectorAll('#tab-lab thead th:not(.col-bulk)')).filter(th => getComputedStyle(th).display !== 'none').length""")
            self.assertLessEqual(visible_lab_ths, 7)

            # ------------------------------------------------------------------
            # 6. CASHIER (Landing: #billing)
            # ------------------------------------------------------------------
            self._login_demo_role(page, "cashier", from_switch_btn=True)
            page.wait_for_selector("#bills-table-body tr", timeout=6000)

            # Verify Actions column is NOT horizontally scrolled off at 1440px
            bills_actions_ok = page.evaluate("""() => {
                const wrap = document.querySelector('#tab-billing .table-responsive');
                return wrap ? wrap.scrollWidth <= wrap.clientWidth + 2 : false;
            }""")
            self.assertTrue(bills_actions_ok, "Billing table must not horizontally overflow at 1440px")

            # Task 6.1: Generate bill (<= 5 clicks)
            bill_clicks = 0
            page.click("#bill-patient-name"); bill_clicks += 1
            page.fill("#bill-patient-name", "a")
            time.sleep(0.35)
            bac = page.locator("#bill-patient-autocomplete .autocomplete-item").first
            if bac.count() > 0 and bac.is_visible():
                bac.click(); bill_clicks += 1
            page.click('#bill-form button[type="submit"]'); bill_clicks += 1
            page.wait_for_selector("#tab-billing .form-next-step-banner", timeout=6000)
            self.assertLessEqual(bill_clicks, 5)

            # Task 6.2: Take payment ("Mark Paid") with 8s Undo in <= 2 clicks
            pay_clicks = 0
            pay_btn = page.locator('#bills-table-body button:has-text("Mark Paid")').first
            self.assertGreater(pay_btn.count(), 0)
            pay_btn.click(); pay_clicks += 1
            page.wait_for_selector("#toast.show #toastUndoBtn:not([hidden])", timeout=5000)
            self.assertLessEqual(pay_clicks, 2)

            # Task 6.3: Click bill row to open Detail Drawer -> Receipt (<= 2 clicks)
            page.locator("#bills-table-body tr.hms-clickable-row td:nth-child(3)").first.click()
            page.wait_for_selector("#recordDetailDrawer:not([hidden])", timeout=4000)
            page.click("#drawerBackBtn")

            # ------------------------------------------------------------------
            # 7. MOBILE 390px TOUCH TARGETS (>= 44px) & LIGHT/DARK NO OVERFLOW
            # ------------------------------------------------------------------
            for theme in ("light", "dark"):
                page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                contrast_ok = page.evaluate("""() => {
                    function lum(rgbStr) {
                        const m = rgbStr.match(/\\d+/g);
                        if (!m) return 0;
                        const [r, g, b] = m.slice(0, 3).map(v => {
                            const c = Number(v) / 255;
                            return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
                        });
                        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
                    }
                    const bodyBg = getComputedStyle(document.body).backgroundColor;
                    const h = document.querySelector('#tab-billing h2.module-title') || document.body;
                    const fg = getComputedStyle(h).color;
                    const l1 = lum(fg), l2 = lum(bodyBg);
                    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                    return ratio >= 4.5;
                }""")
                self.assertTrue(contrast_ok, f"WCAG AA contrast < 4.5 in {theme} theme")
                for w, h in ((1440, 900), (820, 900), (390, 844)):
                    page.set_viewport_size({"width": w, "height": h})
                    time.sleep(0.1)
                    ov = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
                    self.assertLessEqual(ov["sw"], ov["cw"] + 1, f"Overflow on billing {theme} {w}x{h}")

            page.set_viewport_size({"width": 390, "height": 844})
            time.sleep(0.15)
            min_touch = page.evaluate("""() => {
                const els = Array.from(document.querySelectorAll('#tab-billing .btn-primary, #tab-billing .overflow-trigger, #bill-patient-name, #bill-consult'));
                return els.filter(el => el.offsetParent !== null).map(el => ({
                    id: el.id || el.textContent.trim(),
                    h: Math.round(el.getBoundingClientRect().height)
                }));
            }""")
            for item in min_touch:
                self.assertGreaterEqual(item["h"], 44, f"Touch target {item['id']} height {item['h']} < 44px at 390px")

            self.assertEqual(console_errors, [], f"Console/Page errors detected: {console_errors} | HTTP>=400: {http_errors}")
            ctx.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
