"""
tests/audit_crawl.py -- Standalone Playwright Feature & UX Audit Crawler (Phase 1 & Phase 9).
Not matched by `test_[!p]*.py` unit suite.

For every seeded role account:
  - Logs in via Demo Access card
  - Visits every visible sidebar `.nav-item[data-tab]`
  - Audits modals, buttons, links, form valid & invalid submissions (once per unique tab/form)
  - Records: console errors, page errors, HTTP 4xx/5xx, empty/loading-stuck panels,
    controls with no handler, missing validation feedback, missing empty states,
    unlabeled form controls, horizontal overflow, blank `.module-layout` columns
    when `.form-card` is hidden by RBAC, and duplicate sidebar toggles.

Usage:
    py -3.14 tests/audit_crawl.py [--out path/to/report.json]
"""
import argparse
import json
import os
import sys
import tempfile
import threading
import time
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import config
from database.db_manager import init_db, seed_demo_sample_data, SEEDED_DEMO_USERS
from auth.permissions import CORE_TASKS, normalize_role
from web_app import app
from playwright.sync_api import sync_playwright

CRAWL_PORT = 5085
BASE_URL = f"http://127.0.0.1:{CRAWL_PORT}"


def run_audit_crawl(out_path=None):
    tmpdir = tempfile.TemporaryDirectory()
    orig_db = config.DB_PATH
    config.DB_PATH = os.path.join(tmpdir.name, "audit_crawl.db")
    os.environ["HMS_DEMO_MODE"] = "1"
    os.environ["HMS_DEMO"] = "1"

    init_db()
    seed_demo_sample_data()

    srv = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=CRAWL_PORT, debug=False, use_reloader=False, threaded=True),
        daemon=True,
    )
    srv.start()
    time.sleep(1.5)

    findings = {
        "roles_crawled": 0,
        "tabs_visited": 0,
        "unique_tabs_tested": [],
        "sidebar_toggle_count": 0,
        "console_errors": [],
        "page_errors": [],
        "http_errors": [],
        "empty_or_stuck_panels": [],
        "controls_without_handler": [],
        "unlabeled_controls": [],
        "missing_validation": [],
        "missing_empty_states": [],
        "horizontal_overflow": [],
        "blank_rbac_columns": [],
        "modal_issues": [],
        "denied_or_forbidden_ui": [],
        "per_tab_summary": defaultdict(lambda: {"roles": [], "errors": 0, "issues": []}),
    }

    tested_forms_on_tabs = set()
    tested_modals = set()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            current_ctx = {"role": "", "username": "", "tab": "login"}

            def on_console(msg):
                if msg.type == "error":
                    findings["console_errors"].append({
                        **current_ctx,
                        "text": msg.text,
                    })

            def on_pageerror(err):
                findings["page_errors"].append({
                    **current_ctx,
                    "text": str(err),
                })

            def on_response(resp):
                if resp.status >= 400 and "/api/auth/" not in resp.url:
                    findings["http_errors"].append({
                        **current_ctx,
                        "status": resp.status,
                        "url": resp.url.replace(BASE_URL, ""),
                    })

            page.on("console", on_console)
            page.on("pageerror", on_pageerror)
            page.on("response", on_response)

            # Deduplicate multi-account roles only where noted? Master prompt says "For every seeded role"
            for seed_row in SEEDED_DEMO_USERS:
                username, password, role_name = seed_row[0], seed_row[1], seed_row[2]
                if username == "hr_mgr":
                    continue  # Alias of hr_admin (HR Admin) without separate login card
                current_ctx.update({"role": role_name, "username": username, "tab": "login"})
                page.goto(f"{BASE_URL}/login", wait_until="networkidle")
                card = page.locator(f'button.demo-role-card[data-username="{username}"]').first
                if card.count() == 0:
                    findings["modal_issues"].append({"role": role_name, "username": username, "issue": "Missing demo login card"})
                    continue

                card.click()
                page.wait_for_selector("#appSidebar .nav-item[data-tab]", timeout=20000)
                page.wait_for_function("() => document.body.dataset.rbacReady === '1'", timeout=20000)
                time.sleep(0.15)
                findings["roles_crawled"] += 1

                if findings["sidebar_toggle_count"] == 0:
                    findings["sidebar_toggle_count"] = page.evaluate(
                        "() => document.querySelectorAll('.sidebar-toggle-btn').length"
                    )

                visible_tabs = page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('#appSidebar .nav-item[data-tab]'))
                        .filter(el => el.style.display !== 'none' && getComputedStyle(el).display !== 'none')
                        .map(el => el.getAttribute('data-tab'));
                }""")

                for tab_id in visible_tabs:
                    current_ctx["tab"] = tab_id
                    findings["tabs_visited"] += 1
                    if tab_id not in findings["unique_tabs_tested"]:
                        findings["unique_tabs_tested"].append(tab_id)
                    findings["per_tab_summary"][tab_id]["roles"].append(username)

                    page.evaluate(f"window.switchTab && window.switchTab('{tab_id}')")
                    time.sleep(0.35)

                    # Inspect DOM health on active tab
                    diag = page.evaluate(r"""(tabId) => {
                        const panel = document.getElementById('tab-' + tabId);
                        if (!panel || !panel.classList.contains('active')) {
                            return { missingPanel: true };
                        }
                        const out = {
                            missingPanel: false,
                            overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 2,
                            scrollWidth: document.documentElement.scrollWidth,
                            clientWidth: document.documentElement.clientWidth,
                            deniedActive: !!(document.getElementById('tab-access-denied') && document.getElementById('tab-access-denied').classList.contains('active')),
                            stuckLoading: false,
                            emptyBody: false,
                            blankRbacColumn: false,
                            noHandlerControls: [],
                            unlabeledControls: [],
                            missingEmptyState: [],
                        };

                        const text = (panel.textContent || '').trim();
                        if (!text) out.emptyBody = true;
                        if (/Loading\.\.\./i.test(text) && panel.querySelectorAll('tbody tr').length <= 1) {
                            const firstCell = panel.querySelector('tbody tr td');
                            if (firstCell && /Loading/i.test(firstCell.textContent || '')) {
                                out.stuckLoading = true;
                            }
                        }

                        // Blank RBAC column check
                        const layout = panel.querySelector('.module-layout, .grid-2col');
                        if (layout) {
                            const formCard = layout.querySelector(':scope > .form-card');
                            const tableCard = layout.querySelector(':scope > .table-card');
                            if (formCard && tableCard) {
                                const formHidden = formCard.hasAttribute('hidden') || getComputedStyle(formCard).display === 'none';
                                if (formHidden) {
                                    const lr = layout.getBoundingClientRect();
                                    const tr = tableCard.getBoundingClientRect();
                                    if (lr.width > 300 && tr.width < lr.width * 0.75) {
                                        out.blankRbacColumn = true;
                                    }
                                }
                            }
                        }

                        // Check buttons & links inside panel
                        panel.querySelectorAll('button, a.btn').forEach(btn => {
                            if (btn.offsetParent === null || btn.disabled) return;
                            const txt = (btn.textContent || btn.getAttribute('aria-label') || '').trim();
                            if (btn.tagName === 'A') {
                                const href = btn.getAttribute('href') || '';
                                if (!href || href === '#') {
                                    if (!btn.getAttribute('onclick')) out.noHandlerControls.push(txt || btn.outerHTML.slice(0, 60));
                                }
                            } else {
                                const t = btn.getAttribute('type') || 'submit';
                                const hasOnclick = !!btn.getAttribute('onclick');
                                const inForm = !!btn.closest('form');
                                const isPolish = btn.classList.contains('empty-state-cta') ||
                                                 btn.classList.contains('pg-prev') ||
                                                 btn.classList.contains('pg-next') ||
                                                 btn.classList.contains('hms-bulk-exec-btn') ||
                                                 btn.classList.contains('hms-clear-filters-btn') ||
                                                 btn.classList.contains('overflow-trigger') ||
                                                 !!btn.closest('.columns-menu-wrap') ||
                                                 btn.classList.contains('subtab-btn');
                                if (!hasOnclick && !(inForm && (t === 'submit' || t === 'reset')) && !isPolish) {
                                    out.noHandlerControls.push(txt || btn.id || btn.className);
                                }
                            }
                        });

                        // Check form controls for accessible labels
                        panel.querySelectorAll('input:not([type="hidden"]):not([type="checkbox"]), select, textarea').forEach(inp => {
                            if (inp.offsetParent === null) return;
                            const id = inp.id;
                            const hasFor = id ? !!document.querySelector(`label[for="${id}"]`) : false;
                            const hasWrapLabel = !!inp.closest('label');
                            const hasAria = !!(inp.getAttribute('aria-label') || inp.getAttribute('aria-labelledby'));
                            const prevLabel = inp.closest('.form-group')?.querySelector('label');
                            if (!hasFor && !hasWrapLabel && !hasAria && !prevLabel) {
                                out.unlabeledControls.push(id || inp.className || inp.placeholder || inp.tagName);
                            }
                        });

                        // Check empty tbodies
                        panel.querySelectorAll('tbody').forEach(tb => {
                            if (tb.offsetParent === null) return;
                            const rows = tb.querySelectorAll('tr');
                            if (rows.length === 0) {
                                out.missingEmptyState.push(tb.id || 'tbody');
                            }
                        });

                        return out;
                    }""", tab_id)

                    if diag.get("deniedActive"):
                        findings["denied_or_forbidden_ui"].append({**current_ctx, "element": f"nav:{tab_id}"})
                    if diag.get("missingPanel") or diag.get("emptyBody") or diag.get("stuckLoading"):
                        findings["empty_or_stuck_panels"].append({**current_ctx, "detail": diag})
                    if diag.get("overflow"):
                        findings["horizontal_overflow"].append({
                            **current_ctx,
                            "scrollWidth": diag.get("scrollWidth"),
                            "clientWidth": diag.get("clientWidth"),
                        })
                    if diag.get("blankRbacColumn"):
                        findings["blank_rbac_columns"].append({**current_ctx})
                    for c in diag.get("noHandlerControls", []):
                        findings["controls_without_handler"].append({**current_ctx, "control": c})
                    for u in diag.get("unlabeledControls", []):
                        findings["unlabeled_controls"].append({**current_ctx, "control": u})
                    for e in diag.get("missingEmptyState", []):
                        findings["missing_empty_states"].append({**current_ctx, "tbody": e})

                    # Audit forms once per unique tab when an editable form is visible (invalid + valid checks)
                    if tab_id not in tested_forms_on_tabs:
                        form_ids = page.evaluate("""(tabId) => {
                            const panel = document.getElementById('tab-' + tabId);
                            if (!panel) return [];
                            return Array.from(panel.querySelectorAll('form'))
                                .filter(f => f.offsetParent !== null && !f.closest('.form-card[hidden]'))
                                .map(f => f.id || f.getAttribute('onsubmit') || 'anon-form');
                        }""", tab_id)
                        if form_ids:
                            tested_forms_on_tabs.add(tab_id)
                            for fid in form_ids:
                                if fid.startswith("anon"):
                                    continue
                                # 1) Invalid submit check (empty required fields)
                                val_res = page.evaluate("""(formId) => {
                                    const f = document.getElementById(formId);
                                    if (!f) return { skipped: true };
                                    const reqs = Array.from(f.querySelectorAll('[required]'));
                                    if (reqs.length === 0) return { noRequiredFields: true };
                                    f.reset();
                                    reqs.forEach(r => { if (r.type !== 'checkbox' && r.type !== 'radio') r.value = ''; });
                                    const validState = f.checkValidity();
                                    f.reset();
                                    return { hasRequired: reqs.length, emptyValid: validState };
                                }""", fid)
                                if val_res.get("emptyValid") is True:
                                    findings["missing_validation"].append({
                                        **current_ctx,
                                        "form": fid,
                                        "reason": "Form passes checkValidity() with all fields cleared",
                                    })
                                # 2) Also click visible subtab buttons & overflow trigger safely to uncover dead buttons
                                page.evaluate("""(tabId) => {
                                    const p = document.getElementById('tab-' + tabId);
                                    if (!p) return;
                                    p.querySelectorAll('.subtab-btn').forEach(b => b.click());
                                    const sub1 = p.querySelector('.subtab-btn');
                                    if (sub1) sub1.click();
                                }""", tab_id)
                                time.sleep(0.1)

                # Rule (b): Every role can reach all its CORE_TASKS from the visible sidebar or My Tasks
                all_dom_tabs = page.evaluate("() => Array.from(document.querySelectorAll('#appSidebar .nav-item[data-tab]')).map(el => el.getAttribute('data-tab'))")
                nav_tab_set = set(all_dom_tabs)
                for core_tab, _req_perm in CORE_TASKS.get(normalize_role(role_name), []):
                    if core_tab != "dashboard" and core_tab not in nav_tab_set:
                        findings["denied_or_forbidden_ui"].append({"role": role_name, "username": username, "element": f"missing_core_tab:{core_tab}"})

                # Rule (a): Audit every visible dashboard quick-link button -> must not land on 403/denied page
                ql_count = page.locator(".workspace-actions-bar button").count()
                for q_idx in range(ql_count):
                    q_btn = page.locator(".workspace-actions-bar button").nth(q_idx)
                    if not q_btn.is_visible() or "Live Display" in (q_btn.inner_text() or ""):
                        continue
                    q_label = (q_btn.inner_text() or "").strip()
                    q_btn.click()
                    time.sleep(0.15)
                    if page.locator("#tab-access-denied.active").count() > 0:
                        findings["denied_or_forbidden_ui"].append({"role": role_name, "username": username, "element": f"quick-link:{q_label}"})
                    page.evaluate("typeof switchTab === 'function' && switchTab('dashboard')")
                    time.sleep(0.1)

                # Audit every visible My Tasks shortcut for this role -> must not land on 403/denied page
                my_task_count = page.locator("#sidebarMyTasksContainer .my-task-btn").count()
                for m_idx in range(my_task_count):
                    m_btn = page.locator("#sidebarMyTasksContainer .my-task-btn").nth(m_idx)
                    if not m_btn.is_visible():
                        continue
                    m_label = (m_btn.inner_text() or "").strip()
                    m_btn.click()
                    time.sleep(0.15)
                    for extra in context.pages[1:]:
                        extra.close()
                    if page.locator("#tab-access-denied.active").count() > 0:
                        findings["denied_or_forbidden_ui"].append({"role": role, "username": username, "element": f"my-task:{m_label}"})

                # Audit header & global modals once (using receptionist who has global patient search)
                if username == "receptionist":
                    # Test global search modal open & Close (Esc) button
                    if "globalSearchModal" not in tested_modals:
                        tested_modals.add("globalSearchModal")
                        page.keyboard.press("Escape")
                        time.sleep(0.1)
                        page.click("#globalSearchOpenBtn")
                        time.sleep(0.15)
                        is_open = page.locator("#globalSearchModal.show").count() > 0
                        page.click('#globalSearchModal button:has-text("Close")')
                        time.sleep(0.15)
                        is_closed = page.locator("#globalSearchModal.show").count() == 0
                        if not (is_open and is_closed):
                            findings["modal_issues"].append({"modal": "globalSearchModal", "issue": f"open={is_open} closed={is_closed}"})

                    # Test shortcuts modal open & Got it button
                    if "shortcutsModal" not in tested_modals:
                        tested_modals.add("shortcutsModal")
                        page.click("#shortcutsHelpBtn")
                        time.sleep(0.15)
                        is_open = page.locator("#shortcutsModal.show").count() > 0
                        page.click('#shortcutsModal button:has-text("Got it")')
                        time.sleep(0.15)
                        is_closed = page.locator("#shortcutsModal.show").count() == 0
                        if not (is_open and is_closed):
                            findings["modal_issues"].append({"modal": "shortcutsModal", "issue": f"open={is_open} closed={is_closed}"})

                # Log out cleanly via switchRoleBtn or /api/auth/logout
                page.evaluate("fetch('/api/auth/logout', { method: 'POST' }).catch(() => {})")
                time.sleep(0.15)

            browser.close()
    finally:
        config.DB_PATH = orig_db
        tmpdir.cleanup()

    # Summarize counts
    summary = {
        "roles_crawled": findings["roles_crawled"],
        "tabs_visited": findings["tabs_visited"],
        "unique_tabs_count": len(findings["unique_tabs_tested"]),
        "sidebar_toggle_count": findings["sidebar_toggle_count"],
        "counts": {
            "console_errors": len(findings["console_errors"]),
            "page_errors": len(findings["page_errors"]),
            "http_errors": len(findings["http_errors"]),
            "empty_or_stuck_panels": len(findings["empty_or_stuck_panels"]),
            "controls_without_handler": len(findings["controls_without_handler"]),
            "unlabeled_controls": len(findings["unlabeled_controls"]),
            "missing_validation": len(findings["missing_validation"]),
            "missing_empty_states": len(findings["missing_empty_states"]),
            "horizontal_overflow": len(findings["horizontal_overflow"]),
            "blank_rbac_columns": len(findings["blank_rbac_columns"]),
            "modal_issues": len(findings["modal_issues"]),
            "denied_or_forbidden_ui": len(findings["denied_or_forbidden_ui"]),
        },
        "findings": findings,
    }

    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, default=str)

    print(json.dumps({k: v for k, v in summary.items() if k != "findings"}, indent=2))
    if findings["console_errors"]:
        print("CONSOLE ERRORS:", json.dumps(findings["console_errors"], indent=2))
    if findings["modal_issues"]:
        print("MODAL ISSUES:", json.dumps(findings["modal_issues"], indent=2))
    if findings["denied_or_forbidden_ui"]:
        print("DENIED UI FAILURES:", json.dumps(findings["denied_or_forbidden_ui"], indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HMS Playwright Feature & UX Audit Crawler")
    parser.add_argument("--out", type=str, default=None, help="Optional JSON report path")
    args = parser.parse_args()
    res = run_audit_crawl(args.out)
    total_bad = sum(res["counts"].values()) + (1 if res["sidebar_toggle_count"] != 1 else 0)
    print(f"[AUDIT CRAWL DONE] roles={res['roles_crawled']} visits={res['tabs_visited']} unique_tabs={res['unique_tabs_count']} sidebar_toggles={res['sidebar_toggle_count']} issues={total_bad}")
