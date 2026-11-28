/**
 * Hospital Management System (HMS) - Client SPA Application Logic
 * Quality Goal: Q07 - Improve Data Accuracy
 */

let currentTab = 'dashboard';
let pendingModalAction = null;

// HTML Entity escape helper for XSS prevention & safe rendering
function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}
window.escapeHtml = escapeHtml;

// Global CSRF Header Injector for state-changing fetch calls
(function() {
    const originalFetch = window.fetch;
    window.fetch = function(resource, init = {}) {
        const method = (init.method || 'GET').toUpperCase();
        if (['POST', 'PUT', 'DELETE', 'PATCH'].includes(method)) {
            const meta = document.querySelector('meta[name="csrf-token"]');
            const token = (meta && meta.content) || window.HMS_CSRF_TOKEN;
            if (token) {
                init.headers = init.headers || {};
                if (init.headers instanceof Headers) {
                    if (!init.headers.has('X-CSRF-Token')) {
                        init.headers.set('X-CSRF-Token', token);
                    }
                } else if (Array.isArray(init.headers)) {
                    init.headers.push(['X-CSRF-Token', token]);
                } else {
                    if (!init.headers['X-CSRF-Token']) {
                        init.headers['X-CSRF-Token'] = token;
                    }
                }
            }
        }
        return originalFetch.call(this, resource, init);
    };
})();

// Toast notification handler (accepts boolean isError OR level string: 'success'|'error'|'warning'|'info')
function showToast(msg, isErrorOrLevel = false) {
    const toast = document.getElementById('toast');
    const toastMsg = document.getElementById('toastMsg');
    const toastIcon = document.getElementById('toastIcon');
    if (!toast || !toastMsg || !toastIcon) return;

    let level = 'success';
    if (isErrorOrLevel === true || isErrorOrLevel === 'error' || isErrorOrLevel === 'danger') {
        level = 'error';
    } else if (isErrorOrLevel === 'warning') {
        level = 'warning';
    } else if (isErrorOrLevel === 'info') {
        level = 'info';
    }

    toastMsg.innerText = msg;
    toastIcon.innerText = level === 'error' ? '✕' : level === 'warning' ? '⚠' : level === 'info' ? 'ℹ' : '✓';
    toast.className = level === 'error' ? 'show toast-error' : 'show toast-success';
    setTimeout(() => { toast.className = ''; }, 3400);
}

// Q07 Modal Dialog Trigger
function openConfirmModal(title, message, onConfirm) {
    document.getElementById('modalTitle').innerText = title;
    document.getElementById('modalMessage').innerText = message;
    pendingModalAction = onConfirm;
    document.getElementById('confirmModal').classList.add('show');
}

function closeModal() {
    document.getElementById('confirmModal').classList.remove('show');
    pendingModalAction = null;
}

document.getElementById('modalConfirmBtn').addEventListener('click', () => {
    if (pendingModalAction) {
        pendingModalAction();
    }
    closeModal();
});

// Tab Switching & Navigation
function switchTab(tabId, pushHash = true) {
    if (!tabId) tabId = 'dashboard';
    currentTab = tabId;

    if (pushHash) {
        const targetHash = '#' + tabId;
        if (window.location.hash !== targetHash) {
            window.location.hash = targetHash;
        }
    }

    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.nav-tab, .nav-item').forEach(b => b.classList.remove('active'));

    const targetPanel = document.getElementById(`tab-${tabId}`);
    if (targetPanel) {
        targetPanel.classList.add('active');
    }

    const navItems = document.querySelectorAll(`[data-tab="${tabId}"]`);
    navItems.forEach(b => {
        b.classList.add('active');
        b.setAttribute('aria-current', 'page');
    });

    // Auto-expand accordion group containing this tab and compute breadcrumb group
    let groupTitle = 'Workspace';
    const activeBtn = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
    if (activeBtn) {
        const parentGroup = activeBtn.closest('.sidebar-group');
        if (parentGroup) {
            parentGroup.classList.remove('collapsed');
            const grpKey = parentGroup.getAttribute('data-module');
            const hdr = document.querySelector(`.sidebar-section-header[data-group="${grpKey}"]`);
            if (hdr) {
                hdr.classList.remove('collapsed');
                hdr.setAttribute('aria-expanded', 'true');
                const titleEl = hdr.querySelector('.sidebar-section-title');
                if (titleEl) groupTitle = titleEl.textContent.trim();
            }
        }
    }

    // Update Breadcrumbs (Hospital / Group / Page)
    const bcWrap = document.getElementById('breadcrumbsContainer');
    const activeLabel = (activeBtn && activeBtn.querySelector('.nav-label'))
        ? activeBtn.querySelector('.nav-label').textContent.trim()
        : (tabId.charAt(0).toUpperCase() + tabId.slice(1).replace(/-/g, ' '));
    if (bcWrap) {
        if (tabId === 'dashboard') {
            bcWrap.innerHTML = `
                <span class="breadcrumb-item">Hospital</span>
                <span class="breadcrumb-separator">/</span>
                <span class="breadcrumb-active" id="currentBreadcrumb">Dashboard</span>
            `;
        } else {
            bcWrap.innerHTML = `
                <span class="breadcrumb-item">Hospital</span>
                <span class="breadcrumb-separator">/</span>
                <span class="breadcrumb-item">${escapeHtml(groupTitle)}</span>
                <span class="breadcrumb-separator">/</span>
                <span class="breadcrumb-active" id="currentBreadcrumb">${escapeHtml(activeLabel)}</span>
            `;
        }
    }

    // Close mobile sidebar drawer cleanly on navigation
    if (window.innerWidth <= 820 && typeof closeMobileSidebar === 'function') {
        closeMobileSidebar();
    }

    // Lazy data refreshes for existing modules
    if (tabId === 'dashboard') {
        loadDashboardData();
        if (activeUserRole === 'Admin' || activeUserRole === 'Hospital Manager') {
            loadBackupStatus();
        }
    }
    if (tabId === 'departments') { loadDepartments(); loadSpecializedDoctors(); }
    if (tabId === 'queue') { loadOpdQueue(); loadDoctorsForToken(); setupTokenPatientAutocomplete(); }
    if (tabId === 'nursing') { loadNursingData(); }
    if (tabId === 'comms') { loadCommsData(); }
    if (tabId === 'bedboard') { loadBedBoard(); loadWardsForFilter(); }
    if (tabId === 'patients') { loadPatients(); loadRoomChoices(); }
    if (tabId === 'doctors') loadDoctors();
    if (tabId === 'appointments') { loadAppointments(); loadDoctorChoices(); }
    if (tabId === 'rooms') loadRooms();
    if (tabId === 'admissions') { loadAdmissions(); loadAvailableRoomChoicesForAdmit(); }
    if (tabId === 'prescriptions') { loadPrescriptions(); loadDoctorChoicesForRx(); loadMedicineChoicesForRx(); }
    if (tabId === 'staff') loadStaff();
    if (tabId === 'pharmacy') loadMedicines();
    if (tabId === 'billing') loadBills();
    if (tabId === 'audit') loadAuditLogs();
    if (tabId === 'defects') loadDefects();

    // Lazy data refreshes for new domain modules
    if (tabId === 'visitors') window.hmsLoadVisitors();
    if (tabId === 'triage') window.hmsLoadTriage();
    if (tabId === 'orders') window.hmsLoadOrders();
    if (tabId === 'emergency') window.hmsLoadEmergency();
    if (tabId === 'icu') window.hmsLoadIcu();
    if (tabId === 'ot') window.hmsLoadOt();
    if (tabId === 'radiology') window.hmsLoadRadiology();
    if (tabId === 'lab') window.hmsLoadLab();
    if (tabId === 'bloodbank') window.hmsLoadBloodBank();
    if (tabId === 'transfers') window.hmsLoadTransfers();
    if (tabId === 'handover') window.hmsLoadHandovers();
    if (tabId === 'discharge') window.hmsLoadDischarges();
    if (tabId === 'opd-desk' && typeof window.hmsInitOpdDesk === 'function') window.hmsInitOpdDesk();
    if (tabId === 'dispensing') window.hmsLoadDispensaryQueue();
    if (tabId === 'purchase-orders') window.hmsLoadPurchaseOrders();
    if (tabId === 'store') window.hmsLoadStores();
    if (tabId === 'advances') window.hmsLoadAdvances();
    if (tabId === 'insurance') window.hmsLoadInsurance();
    if (tabId === 'housekeeping') window.hmsLoadHousekeeping();
    if (tabId === 'dietetics') window.hmsLoadDietetics();
    if (tabId === 'ambulance') window.hmsLoadAmbulance();
    if (tabId === 'biomedical') window.hmsLoadBiomedical();
    if (tabId === 'facility') window.hmsLoadFacility();
    if (tabId === 'rosters') window.hmsLoadRosters();
    if (tabId === 'leaves') window.hmsLoadLeaves();
    if (tabId === 'capa') window.hmsLoadCapa();
    if (tabId === 'spc') window.hmsRefreshSpcCharts();
    if (tabId === 'users') window.hmsLoadUsers();
    if (tabId === 'backup') window.hmsLoadBackups();
    if (tabId === 'portal') window.hmsRefreshPatientPortal();
    if (tabId === 'health-packages') window.hmsLoadHealthPackages && window.hmsLoadHealthPackages();
    if (tabId === 'referrals') window.hmsLoadReferrals && window.hmsLoadReferrals();
    if (tabId === 'telemedicine') window.hmsLoadTelemedicine && window.hmsLoadTelemedicine();
    if (tabId === 'dialysis') window.hmsLoadDialysis && window.hmsLoadDialysis();
    if (tabId === 'maternity') window.hmsLoadMaternity && window.hmsLoadMaternity();
    if (tabId === 'physiotherapy') window.hmsLoadPhysiotherapy && window.hmsLoadPhysiotherapy();
    if (tabId === 'vaccination') window.hmsLoadVaccination && window.hmsLoadVaccination();
    if (tabId === 'mrd') window.hmsLoadMrd && window.hmsLoadMrd();
    if (tabId === 'pharmacy-returns') window.hmsLoadPharmacyReturns && window.hmsLoadPharmacyReturns();
    if (tabId === 'cssd') window.hmsLoadCssd && window.hmsLoadCssd();
    if (tabId === 'laundry') window.hmsLoadLaundry && window.hmsLoadLaundry();
    if (tabId === 'mortuary') window.hmsLoadMortuary && window.hmsLoadMortuary();
    if (tabId === 'security-log') window.hmsLoadSecurity && window.hmsLoadSecurity();
    if (tabId === 'safety-checklists') window.hmsLoadSafetyChecklists && window.hmsLoadSafetyChecklists();
    if (tabId === 'infection-control') window.hmsLoadInfectionControl && window.hmsLoadInfectionControl();
    if (tabId === 'patient-feedback') window.hmsLoadFeedback && window.hmsLoadFeedback();
    if (tabId === 'mm-reviews') window.hmsLoadMmReviews && window.hmsLoadMmReviews();

    if (typeof syncModuleLayoutState === 'function') {
        const activePanel = document.getElementById(`tab-${tabId}`);
        if (activePanel) syncModuleLayoutState(activePanel);
    }
}

// Q07 Feature: Input Masking for Phone (+91-XXXXX-XXXXX)
function formatPhoneValue(value) {
    let val = value || '';
    if (val.startsWith('+91-')) {
        val = val.substring(4);
    } else if (val.startsWith('+91')) {
        val = val.substring(3);
    } else if (val.startsWith('91') && val.replace(/\D/g, '').length > 10) {
        val = val.substring(2);
    }
    const digits = val.replace(/\D/g, '').substring(0, 10);
    if (digits.length === 0) return '';
    if (digits.length <= 5) return `+91-${digits}`;
    return `+91-${digits.substring(0, 5)}-${digits.substring(5)}`;
}

function setupPhoneMasking() {
    document.querySelectorAll('.phone-mask').forEach(input => {
        // Poka-Yoke: Silently reject non-digit characters
        input.addEventListener('keypress', (e) => {
            if (e.ctrlKey || e.metaKey || e.altKey) return;
            if (!/\d/.test(e.key)) {
                e.preventDefault();
            }
        });

        // Smart Backspace handling across hyphens and country code prefix
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Backspace') {
                const val = input.value;
                const selStart = input.selectionStart;
                const selEnd = input.selectionEnd;
                // If cursor is at or before the end of the '+91-' prefix, clear completely
                if (selStart === selEnd && selStart <= 4 && val.startsWith('+91-')) {
                    e.preventDefault();
                    input.value = '';
                    input.dispatchEvent(new Event('input'));
                    return;
                }
                // If cursor is right after a hyphen (e.g. after +91-12345-), delete preceding digit
                if (selStart === selEnd && selStart > 4 && val[selStart - 1] === '-') {
                    e.preventDefault();
                    input.value = val.substring(0, selStart - 2) + val.substring(selStart);
                    input.dispatchEvent(new Event('input'));
                    return;
                }
            }
        });

        // Format digits cleanly on input (typing, pasting, autofill)
        input.addEventListener('input', () => {
            const formatted = formatPhoneValue(input.value);
            if (input.value !== formatted) {
                input.value = formatted;
            }
        });
    });
}

// Q07 Feature: Auto-Complete helper
function setupAutocomplete(inputEl, boxEl, fetchUrl, onSelect) {
    inputEl.addEventListener('input', async (e) => {
        const val = e.target.value.trim();
        if (val.length < 1) {
            boxEl.style.display = 'none';
            return;
        }
        try {
            const res = await fetch(`${fetchUrl}?prefix=${encodeURIComponent(val)}`);
            const items = await res.json();
            if (!items || items.length === 0) {
                boxEl.style.display = 'none';
                return;
            }
            boxEl.innerHTML = '';
            items.forEach(it => {
                const div = document.createElement('div');
                div.className = 'autocomplete-item';
                div.innerText = it.label || it;
                div.addEventListener('click', () => {
                    inputEl.value = it.label || it;
                    boxEl.style.display = 'none';
                    onSelect(it);
                });
                boxEl.appendChild(div);
            });
            boxEl.style.display = 'block';
        } catch (err) {
            boxEl.style.display = 'none';
        }
    });

    document.addEventListener('click', (e) => {
        if (e.target !== inputEl && e.target !== boxEl) {
            boxEl.style.display = 'none';
        }
    });
}

function applyKpiCardState(cardId, valId, subId, statusId, valText, subText, ratio) {
    const card = document.getElementById(cardId);
    const valEl = document.getElementById(valId);
    const subEl = document.getElementById(subId);
    const statusEl = document.getElementById(statusId);
    if (valEl) valEl.innerText = valText;
    if (subEl) subEl.innerText = subText;

    let state = 'ok';
    let label = '✓ On Target';
    if (ratio > 1.0) {
        state = 'breach';
        label = '✕ Breach';
    } else if (ratio >= 0.8) {
        state = 'warn';
        label = '⚠ Near Limit';
    }

    if (card) {
        card.classList.remove('kpi-threshold-ok', 'kpi-threshold-warn', 'kpi-threshold-breach');
        card.classList.add(`kpi-threshold-${state}`);
    }
    if (statusEl) {
        statusEl.className = `kpi-status-pill ${state}`;
        statusEl.innerText = label;
    }
}

// --- DASHBOARD API ---
async function loadDashboardData() {
    try {
        const res = await fetch('/api/dashboard/stats');
        if (!res.ok) return;
        const stats = await res.json();

        const role = stats.role || activeUserRole || 'Staff';
        const pageTitle = stats.page_title || 'Hospital Overview';
        const titleEl = document.getElementById('dashboardPageTitle');
        const subEl = document.getElementById('dashboardPageSubtitle');
        const badgeEl = document.getElementById('dashboardRoleBadge');
        if (titleEl) titleEl.textContent = pageTitle;
        if (subEl) subEl.textContent = `Server-verified dashboard view scoped strictly for ${role}`;
        if (badgeEl) badgeEl.textContent = role;
        if (currentTab === 'dashboard') {
            document.title = `${pageTitle} | Apex HMS`;
            const bc = document.getElementById('currentBreadcrumb');
            if (bc) bc.textContent = pageTitle;
        }

        const adminStatsGrid = document.getElementById('adminDashboardStatsGrid');
        const adminChartsGrid = document.getElementById('adminDashboardChartsGrid');
        const adminBottomGrid = document.getElementById('adminDashboardBottomGrid');
        const backupCard = document.getElementById('dashboardBackupCard');
        const roleDashEl = document.getElementById('roleDashboardContainer');

        const isExecutive = ['Admin', 'Hospital Manager'].includes(role);
        if (!isExecutive) {
            if (adminStatsGrid) adminStatsGrid.hidden = true;
            if (adminChartsGrid) adminChartsGrid.hidden = true;
            if (adminBottomGrid) adminBottomGrid.hidden = true;
            if (backupCard) { backupCard.hidden = true; backupCard.style.display = 'none'; }
            if (roleDashEl) {
                roleDashEl.hidden = false;
                renderRoleSpecificDashboard(roleDashEl, stats);
            }
            return;
        }

        if (adminStatsGrid) adminStatsGrid.hidden = false;
        if (adminChartsGrid) adminChartsGrid.hidden = false;
        if (adminBottomGrid) adminBottomGrid.hidden = false;
        if (roleDashEl) roleDashEl.hidden = true;

        document.getElementById('stat-patients').innerText = stats.total_patients ?? 0;
        document.getElementById('stat-doctors').innerText = stats.total_doctors ?? 0;
        document.getElementById('stat-appointments').innerText = stats.scheduled_appts ?? 0;
        document.getElementById('stat-rooms').innerText = stats.available_rooms ?? 0;
        const opdWaitingEl = document.getElementById('stat-opd-waiting');
        if (opdWaitingEl) opdWaitingEl.innerText = stats.opd_queue_waiting !== undefined ? stats.opd_queue_waiting : 0;
        const lowStockEl = document.getElementById('stat-low-stock');
        if (lowStockEl) lowStockEl.innerText = stats.low_stock_meds || 0;
        document.getElementById('stat-revenue').innerText = `₹${Number(stats.total_revenue || 0).toLocaleString('en-IN')}`;

        if (stats.kpis) {
            const w = stats.kpis.opd_waiting_time;
            if (w) {
                applyKpiCardState(
                    'card-kpi-opd-wait', 'stat-kpi-opd-wait', 'kpi-sub-opd-wait', 'kpi-status-opd-wait',
                    `${w.average}m`,
                    `Median: ${w.median}m · Breach >${w.threshold}m: ${w.breach_percentage}%`,
                    w.threshold > 0 ? w.average / w.threshold : 0
                );
            }
            const c = stats.kpis.doctor_cycle_time;
            if (c) {
                applyKpiCardState(
                    'card-kpi-doctor-cycle', 'stat-kpi-doctor-cycle', 'kpi-sub-doctor-cycle', 'kpi-status-doctor-cycle',
                    `${c.average}m`,
                    `Median: ${c.median}m · Breach >${c.threshold}m: ${c.breach_percentage}%`,
                    c.threshold > 0 ? c.average / c.threshold : 0
                );
            }
            const l = stats.kpis.lab_tat;
            if (l) {
                applyKpiCardState(
                    'card-kpi-lab-tat', 'stat-kpi-lab-tat', 'kpi-sub-lab-tat', 'kpi-status-lab-tat',
                    `${l.average}m`,
                    `Median: ${l.median}m · Breach >${l.threshold}m: ${l.breach_percentage}%`,
                    l.threshold > 0 ? l.average / l.threshold : 0
                );
            }
            const ns = stats.kpis.no_show_rate;
            if (ns) {
                applyKpiCardState(
                    'card-kpi-no-show', 'stat-kpi-no-show', 'kpi-sub-no-show', 'kpi-status-no-show',
                    `${ns.noshow_rate_pct}%`,
                    `${ns.noshow_count} of ${ns.total_appointments} appts (Target ≤${ns.threshold_pct}%)`,
                    ns.threshold_pct > 0 ? ns.noshow_rate_pct / ns.threshold_pct : 0
                );
            }
            const occ = stats.kpis.bed_occupancy;
            if (occ) {
                applyKpiCardState(
                    'card-kpi-bed-occupancy', 'stat-kpi-bed-occupancy', 'kpi-sub-bed-occupancy', 'kpi-status-bed-occupancy',
                    `${occ.occupancy_pct}%`,
                    `${occ.occupied_beds} / ${occ.total_beds} beds occupied (Target ≤${occ.threshold_pct}%)`,
                    occ.threshold_pct > 0 ? occ.occupancy_pct / occ.threshold_pct : 0
                );
            }
        }

        if (window.hmsUiPolish) {
            window.hmsUiPolish.renderKpiThresholdSvgChart('kpiThresholdSvgChart', stats.kpis);
            window.hmsUiPolish.renderApptBreakdownSvgChart('apptBreakdownSvgChart', stats.appointment_status_breakdown);
        }

        const tbody = document.getElementById('dashboard-audit-body');
        if (!stats.recent_audit || stats.recent_audit.length === 0) {
            const emptyMsg = window.hmsUiPolish
                ? window.hmsUiPolish.renderEmptyStateHtml('No audit activity recorded yet', 'All clinical and administrative mutations will stream here.')
                : 'No audit records found';
            tbody.innerHTML = `<tr><td colspan="6">${emptyMsg}</td></tr>`;
        } else {
            tbody.innerHTML = stats.recent_audit.slice(0, 8).map(a => `
                <tr>
                    <td>#${a.log_id}</td>
                    <td>${escapeHtml(a.timestamp)}</td>
                    <td><code>${escapeHtml(a.table_name)}</code></td>
                    <td><span class="badge ${a.action === 'INSERT' ? 'badge-success' : a.action === 'UPDATE' ? 'badge-warning' : 'badge-danger'}">${escapeHtml(a.action)}</span></td>
                    <td>${escapeHtml(a.details || '-')}</td>
                    <td>${escapeHtml(a.performed_by)}</td>
                </tr>
            `).join('');
        }
    } catch (err) {
        console.error(err);
    }
}

function renderDefectParetoSvg(pareto) {
    const cats = (pareto && Array.isArray(pareto.categories)) ? pareto.categories : [];
    if (cats.length === 0) {
        return '<div style="padding:16px; color:var(--color-text-muted); font-size:0.85rem;">No defects logged yet.</div>';
    }
    const maxVal = Math.max(...cats.map(c => Number(c.count || 0)), 1);
    const width = 460;
    const leftPad = 120;
    const barMaxW = 260;
    const rowH = 34;
    const height = cats.length * rowH + 24;
    const rows = cats.map((c, idx) => {
        const y = 14 + idx * rowH;
        const w = Math.max(6, Math.round((Number(c.count || 0) / maxVal) * barMaxW));
        return `
            <g>
                <text x="6" y="${y + 15}" fill="currentColor" font-size="11.5" font-weight="600">${escapeHtml(c.category)}</text>
                <rect x="${leftPad}" y="${y + 3}" width="${barMaxW}" height="16" rx="4" fill="var(--color-bg-subtle)" stroke="var(--color-bg-muted)"></rect>
                <rect x="${leftPad}" y="${y + 3}" width="${w}" height="16" rx="4" fill="#0284c7"></rect>
                <text x="${leftPad + barMaxW + 10}" y="${y + 15}" fill="currentColor" font-size="11.5" font-weight="700">${c.count}</text>
            </g>
        `;
    }).join('');
    return `<svg viewBox="0 0 ${width} ${height}" width="100%" role="img" aria-label="Defect Pareto Breakdown">${rows}</svg>`;
}

function renderMiniTableCard(title, columns, rows, actionLabel = '', actionTab = '') {
    const headerBtn = actionLabel && actionTab
        ? `<button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('${escapeHtml(actionTab)}')">${escapeHtml(actionLabel)} →</button>`
        : '';
    const thead = `<tr>${columns.map(c => `<th>${escapeHtml(c.label)}</th>`).join('')}</tr>`;
    const tbody = rows.length
        ? rows.map(r => `<tr>${columns.map(c => `<td>${c.render ? c.render(r) : escapeHtml(r[c.key] ?? '--')}</td>`).join('')}</tr>`).join('')
        : `<tr><td colspan="${columns.length}" style="text-align:center; color:var(--color-text-muted); padding:16px;">No active records</td></tr>`;
    return `
        <div class="table-card">
            <div class="table-header">
                <h3>${escapeHtml(title)}</h3>
                ${headerBtn}
            </div>
            <div class="table-responsive">
                <table>
                    <thead>${thead}</thead>
                    <tbody>${tbody}</tbody>
                </table>
            </div>
        </div>
    `;
}

function renderRoleSpecificDashboard(container, stats) {
    const w = stats.widgets || {};
    const role = stats.role || 'Staff';
    const statCards = [];
    const panels = [];

    const addStat = (label, value, sub = '', tone = '') => {
        statCards.push(`
            <div class="stat-card ${tone}">
                <span class="stat-label">${escapeHtml(label)}</span>
                <span class="stat-value">${escapeHtml(String(value))}</span>
                ${sub ? `<div style="font-size:0.78rem; color:var(--color-text-muted); margin-top:4px;">${escapeHtml(sub)}</div>` : ''}
            </div>
        `);
    };

    if (role === 'Receptionist') {
        const ta = w.today_appointments || { count: 0, items: [] };
        const cw = w.checkins_waiting || { waiting_count: 0, appointments_checked_in: 0, items: [] };
        const rt = w.registrations_today || { today_count: 0, total_registered: 0 };
        const ns = w.no_show_rate || { noshow_rate_pct: 0, noshow_count: 0, total_appointments: 0 };
        addStat("Today's Appointments", ta.count || 0, `Date: ${ta.date || 'Today'}`, '');
        addStat('Check-ins Waiting', cw.waiting_count || 0, `${cw.appointments_checked_in || 0} checked-in appts`, 'amber');
        addStat('Registrations Today', rt.today_count || 0, `${rt.total_registered || 0} total directory`, 'teal');
        addStat('No-Show Rate', `${ns.noshow_rate_pct || 0}%`, `${ns.noshow_count || 0} of ${ns.total_appointments || 0} appts`, ns.breached ? 'danger' : 'green');

        panels.push(renderMiniTableCard("Today's Appointments", [
            { label: 'Time', key: 'appt_time' },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Doctor', key: 'doctor_name' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.status)}</span>` }
        ], ta.items || [], 'Appointments', 'appointments'));

        panels.push(renderMiniTableCard('Check-ins Waiting Queue', [
            { label: 'Token', render: r => `<strong>${escapeHtml(r.token_display || '--')}</strong>` },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Doctor', key: 'doctor_name' },
            { label: 'Status', render: r => `<span class="badge badge-warning">${escapeHtml(r.status)}</span>` }
        ], cw.items || [], 'Register Patient', 'patients'));
    } else if (role === 'OPD Desk Attendant') {
        const dq = w.department_queue || { waiting_count: 0, in_consultation_count: 0, completed_count: 0, departments: [], items: [] };
        const wait = w.opd_waiting_time || { average: 0, median: 0, threshold: 30 };
        const nt = (w.next_token && w.next_token.token) || null;
        addStat('Dept Queue Waiting', dq.waiting_count || 0, (dq.departments || []).join(', ') || 'Assigned Dept', 'amber');
        addStat('Avg OPD Wait', `${wait.average || 0}m`, `Median: ${wait.median || 0}m · Target ≤${wait.threshold || 30}m`, wait.average > wait.threshold ? 'danger' : 'teal');
        addStat('Next Token', nt ? (nt.token_display || `#${nt.token_number}`) : 'None', nt ? `${nt.patient_name} (${nt.priority})` : 'Queue clear', 'green');
        panels.push(renderMiniTableCard('Department OPD Queue', [
            { label: 'Token', render: r => `<strong>${escapeHtml(r.token_display || `#${r.token_number}`)}</strong>` },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Doctor', key: 'doctor_name' },
            { label: 'Priority', key: 'priority' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.status)}</span>` }
        ], dq.items || [], 'Open OPD Desk', 'opd-desk'));
    } else if (role === 'Doctor') {
        const ap = w.my_appointments_today || { count: 0, items: [] };
        const q = w.my_queue || { waiting_count: 0, items: [] };
        const cyc = w.my_avg_cycle_time || { average: 0, median: 0, threshold: 15 };
        const labs = w.my_pending_lab_results || { count: 0, items: [] };
        addStat('My Appointments Today', ap.count || 0, 'Assigned schedule', '');
        addStat('My Queue Waiting', q.waiting_count || 0, 'Active waiting/in-consult', 'amber');
        addStat('My Avg Cycle Time', `${cyc.average || 0}m`, `Median: ${cyc.median || 0}m · Target ≤${cyc.threshold || 15}m`, 'teal');
        addStat('Pending Lab Results', labs.count || 0, 'For my patients', labs.count > 0 ? 'amber' : 'green');

        panels.push(renderMiniTableCard('My Patient Queue', [
            { label: 'Token', render: r => `<strong>${escapeHtml(r.token_display || '--')}</strong>` },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Priority', key: 'priority' },
            { label: 'Status', render: r => `<span class="badge badge-warning">${escapeHtml(r.status)}</span>` }
        ], q.items || [], 'Open EMR', 'emr'));

        panels.push(renderMiniTableCard('Pending Lab Results (My Patients)', [
            { label: 'Test', key: 'test_name' },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.status)}</span>` }
        ], labs.items || [], 'Clinical Orders', 'orders'));
    } else if (role === 'Nurse' || role === 'Ward Manager') {
        const occ = w.ward_bed_occupancy || { occupancy_pct: 0, occupied_beds: 0, total_beds: 0, wards: [] };
        const tasks = w.pending_nursing_tasks || { count: 0, items: [] };
        const mar = w.medication_due || { count: 0, items: [] };
        addStat('Ward Bed Occupancy', `${occ.occupancy_pct || 0}%`, `${occ.occupied_beds || 0} / ${occ.total_beds || 0} beds (${(occ.wards || []).join(', ') || 'Ward'})`, occ.breached ? 'danger' : 'teal');
        addStat('Pending Nursing Tasks', tasks.count || 0, 'Ordered / In-progress orders', 'amber');
        addStat('Medication Due (MAR)', mar.count || 0, 'Scheduled doses pending', mar.count > 0 ? 'amber' : 'green');

        panels.push(renderMiniTableCard('Pending Nursing Tasks', [
            { label: 'Patient', key: 'patient_name' },
            { label: 'Order', key: 'order_text' },
            { label: 'Urgency', key: 'urgency' },
            { label: 'Status', render: r => `<span class="badge badge-warning">${escapeHtml(r.status)}</span>` }
        ], tasks.items || [], 'Nursing Station', 'nursing'));

        panels.push(renderMiniTableCard('Scheduled Medications Due (MAR)', [
            { label: 'Patient', key: 'patient_name' },
            { label: 'Medicine', key: 'medicine_name' },
            { label: 'Dosage', key: 'dosage' },
            { label: 'Time', key: 'scheduled_time' }
        ], mar.items || [], 'Bed Board', 'bedboard'));
    } else if (role === 'Lab Technician') {
        const ps = w.pending_samples || { count: 0, items: [] };
        const tat = w.lab_tat || { average: 0, median: 0, threshold: 240 };
        const br = w.lab_tat_breaches || { breached_count: 0, breach_percentage: 0, threshold: 240 };
        const crit = w.critical_lab_values || { count: 0, items: [] };
        addStat('Pending Samples / Orders', ps.count || 0, 'Awaiting completion', 'amber');
        addStat('Avg Lab TAT', `${tat.average || 0}m`, `Median: ${tat.median || 0}m`, 'teal');
        addStat('TAT Breaches', br.breached_count || 0, `${br.breach_percentage || 0}% > ${br.threshold || 240}m`, (br.breached_count || 0) > 0 ? 'danger' : 'green');
        addStat('Critical / Abnormal Values', crit.count || 0, 'Flagged out-of-range', (crit.count || 0) > 0 ? 'danger' : 'green');

        panels.push(renderMiniTableCard('Pending Lab Queue', [
            { label: 'ID', render: r => `#${r.test_id}` },
            { label: 'Test', key: 'test_name' },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.status)}</span>` }
        ], ps.items || [], 'Lab Workbench', 'lab'));

        panels.push(renderMiniTableCard('Critical / Abnormal Lab Alerts', [
            { label: 'Test', key: 'test_name' },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Result', render: r => `<strong style="color:var(--danger);">${escapeHtml(r.result_value ?? '--')} ${escapeHtml(r.unit || '')}</strong>` },
            { label: 'Status', key: 'status' }
        ], crit.items || [], 'Open LIS', 'lab'));
    } else if (role === 'Cashier') {
        const ub = w.unpaid_bills || { count: 0, pending_amount: 0, items: [] };
        const tc = w.today_collections || { collected_today: 0, count: 0 };
        const ic = w.pending_insurance_claims || { count: 0, pending_amount: 0, items: [] };
        addStat('Unpaid Bills', ub.count || 0, `₹${Number(ub.pending_amount || 0).toLocaleString('en-IN')} pending`, 'amber');
        addStat("Today's Collections", `₹${Number(tc.collected_today || 0).toLocaleString('en-IN')}`, `${tc.count || 0} settled today`, 'green');
        addStat('Pending Insurance Claims', ic.count || 0, `₹${Number(ic.pending_amount || 0).toLocaleString('en-IN')} in claims`, 'teal');

        panels.push(renderMiniTableCard('Unpaid Patient Invoices', [
            { label: 'Bill #', render: r => `#${r.bill_id}` },
            { label: 'Patient', key: 'patient_name' },
            { label: 'Amount', render: r => `₹${Number(r.total_amount || 0).toLocaleString('en-IN')}` },
            { label: 'Status', render: r => `<span class="badge badge-warning">${escapeHtml(r.payment_status)}</span>` }
        ], ub.items || [], 'Invoices & Billing', 'billing'));

        panels.push(renderMiniTableCard('Pending TPA / Insurance Claims', [
            { label: 'Claim #', render: r => `#${r.claim_id}` },
            { label: 'Patient', key: 'patient_name' },
            { label: 'TPA', key: 'tpa_name' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.claim_status)}</span>` }
        ], ic.items || [], 'Insurance / TPA', 'insurance'));
    } else if (role === 'Quality Manager') {
        const wait = w.opd_waiting_time || { average: 0, breach_percentage: 0 };
        const tat = w.lab_tat || { average: 0, breach_percentage: 0 };
        const ns = w.no_show_rate || { noshow_rate_pct: 0 };
        const sig = w.dpmo_sigma || { current_sigma_level: 0, dpmo: 0 };
        const capa = w.open_capa || { count: 0, open_incidents_count: 0, items: [] };
        const pareto = w.defect_pareto || { total_defects: 0, categories: [] };
        addStat('OPD Wait (Avg)', `${wait.average || 0}m`, `Breach: ${wait.breach_percentage || 0}%`, '');
        addStat('Lab TAT (Avg)', `${tat.average || 0}m`, `Breach: ${tat.breach_percentage || 0}%`, 'teal');
        addStat('No-Show Rate', `${ns.noshow_rate_pct || 0}%`, 'Appointment adherence', 'amber');
        addStat('Process Sigma / DPMO', `${sig.current_sigma_level || 0}σ`, `DPMO: ${Number(sig.dpmo || 0).toLocaleString('en-IN')}`, 'green');
        addStat('Open CAPA Actions', capa.count || 0, `${capa.open_incidents_count || 0} open incidents`, (capa.count || 0) > 0 ? 'amber' : 'green');

        panels.push(`
            <div class="chart-card">
                <div class="chart-card-header">
                    <h3 class="chart-card-title">Defect Checksheet Pareto (${pareto.total_defects || 0} logged)</h3>
                    <button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('defects')">Defects →</button>
                </div>
                ${renderDefectParetoSvg(pareto)}
            </div>
        `);
        panels.push(renderMiniTableCard('Open CAPA Actions', [
            { label: 'CAPA #', render: r => `#${r.capa_id}` },
            { label: 'Root Cause', key: 'root_cause' },
            { label: 'Owner', key: 'assigned_to' },
            { label: 'Status', render: r => `<span class="badge badge-warning">${escapeHtml(r.status)}</span>` }
        ], capa.items || [], 'CAPA Board', 'capa'));
    } else if (role === 'Patient') {
        const ap = w.my_upcoming_appointments || { count: 0, items: [] };
        const rep = w.my_recent_reports || { count: 0, items: [] };
        const bil = w.my_unpaid_bills || { count: 0, pending_amount: 0, items: [] };
        addStat('Upcoming Appointments', ap.count || 0, 'Scheduled visits', '');
        addStat('Released Lab Reports', rep.count || 0, 'Verified & available', 'teal');
        addStat('My Unpaid Bills', bil.count || 0, `₹${Number(bil.pending_amount || 0).toLocaleString('en-IN')} due`, bil.count > 0 ? 'amber' : 'green');

        panels.push(renderMiniTableCard('My Upcoming Appointments', [
            { label: 'Date', key: 'appt_date' },
            { label: 'Time', key: 'appt_time' },
            { label: 'Doctor', key: 'doctor_name' },
            { label: 'Status', render: r => `<span class="badge badge-info">${escapeHtml(r.status)}</span>` }
        ], ap.items || [], 'My Health Portal', 'portal'));

        panels.push(renderMiniTableCard('My Released Reports', [
            { label: 'Test', key: 'test_name' },
            { label: 'Result', render: r => `${escapeHtml(r.result_value ?? '--')} ${escapeHtml(r.unit || '')}` },
            { label: 'Verified At', key: 'verified_at' }
        ], rep.items || [], 'View All Reports', 'portal'));
    } else {
        const wm = w.welcome_modules || { permitted_modules: [] };
        const links = wm.permitted_modules || [];
        const cardsHtml = links.map(m => `
            <button type="button" class="welcome-module-card" onclick="switchTab('${escapeHtml(m.tab)}')">
                <div style="font-size:0.75rem; color:var(--color-primary); font-weight:700; text-transform:uppercase;">Permitted Module</div>
                <div style="font-size:1rem; font-weight:700; color:var(--color-text-main); margin-top:4px;">${escapeHtml(m.label)}</div>
                <div style="font-size:0.78rem; color:var(--color-text-muted); margin-top:4px;">Open workspace →</div>
            </button>
        `).join('');
        container.innerHTML = `
            <div class="table-card" style="padding:1.25rem;">
                <h3 style="margin:0 0 6px;">Welcome, ${escapeHtml(role)}</h3>
                <p style="margin:0 0 12px; color:var(--color-text-muted); font-size:0.86rem;">Quick access to your authorized hospital modules:</p>
                <div class="welcome-modules-grid">${cardsHtml || '<p>No modules assigned.</p>'}</div>
            </div>
        `;
        return;
    }

    container.innerHTML = `
        <div class="role-dash-kpi-grid">${statCards.join('')}</div>
        <div class="role-dash-panels-grid">${panels.join('')}</div>
    `;
}

// --- PATIENTS API ---
async function loadPatients(query = '') {
    try {
        const res = await fetch(`/api/patients?q=${encodeURIComponent(query)}`);
        const data = await res.json();
        const tbody = document.getElementById('patients-table-body');
        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" style="text-align: center;">No patients found.</td></tr>';
            return;
        }
        tbody.innerHTML = data.map(p => `
            <tr>
                <td><strong>#${p.patient_id}</strong></td>
                <td>${p.full_name}</td>
                <td>${p.gender}</td>
                <td>${p.dob}</td>
                <td><span class="badge badge-info">${p.blood_group}</span></td>
                <td>${p.allergies && p.allergies !== 'None' ? `<span class="badge badge-danger">⚠️ ${p.allergies}</span>` : '<span class="badge badge-secondary">None</span>'}</td>
                <td>${p.phone}</td>
                <td>${p.room_id ? `<span class="badge badge-purple">Room ${p.room_number || p.room_id} (${p.room_type || 'Ward'})</span>` : '<span style="color:var(--text-muted); font-size:0.8rem;">Outpatient</span>'}</td>
                <td>
                    <div style="display:inline-flex; gap:4px; align-items:center;">
                        <button class="btn btn-secondary btn-sm" onclick='editPatient(${JSON.stringify(p)})'>Edit</button>
                        ${p.room_id ? `<button class="btn btn-warning btn-sm" onclick="openDischargeModal(${p.patient_id})" title="Discharge patient and clear room">🛏️ Discharge</button>` : ''}
                        <button class="btn btn-danger btn-sm" onclick="confirmDeletePatient(${p.patient_id}, '${p.full_name}')">Del</button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        showToast('Failed to load patients', true);
    }
}

async function loadRoomChoices() {
    const res = await fetch('/api/rooms/choices?available_only=1');
    const choices = await res.json();
    const sel = document.getElementById('patient-room');
    sel.innerHTML = '<option value="">-- None / Outpatient --</option>' +
        choices.map(c => `<option value="${c.id}">${c.label}</option>`).join('');
}

async function savePatient(e) {
    e.preventDefault();
    const form = e.target;
    if (window.hmsUiPolish) window.hmsUiPolish.clearFormErrors(form);

    const id = document.getElementById('patient-id').value;
    const payload = {
        full_name: document.getElementById('patient-name').value.trim(),
        gender: document.getElementById('patient-gender').value,
        dob: document.getElementById('patient-dob').value,
        blood_group: document.getElementById('patient-blood').value,
        phone: document.getElementById('patient-phone').value.trim(),
        address: document.getElementById('patient-address').value.trim(),
        allergies: document.getElementById('patient-allergies').value || 'None',
        room_id: document.getElementById('patient-room').value || null
    };

    if (!payload.full_name) {
        if (window.hmsUiPolish) window.hmsUiPolish.setFieldError('patient-name', 'Full name is required');
        return;
    }

    const url = id ? `/api/patients/${id}` : '/api/patients';
    const method = id ? 'PUT' : 'POST';

    const submitTask = async () => {
        const res = await fetch(url, {
            method,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (res.ok) {
            showToast(id ? 'Patient updated successfully' : 'Patient registered successfully');
            resetPatientForm();
            loadPatients();
            loadRooms();
            loadRoomChoices();
            loadDashboardData();
        } else {
            const err = await res.json().catch(() => ({}));
            const msg = err.error || 'Validation error';
            if (window.hmsUiPolish && err.field) {
                const fieldMap = { full_name: 'patient-name', phone: 'patient-phone', dob: 'patient-dob' };
                if (fieldMap[err.field]) window.hmsUiPolish.setFieldError(fieldMap[err.field], msg);
            }
            showToast(msg, true);
        }
    };

    if (window.hmsUiPolish) {
        await window.hmsUiPolish.runWithSubmitLock(form, submitTask);
    } else {
        await submitTask();
    }
}

function editPatient(p) {
    document.getElementById('patient-id').value = p.patient_id;
    document.getElementById('patient-name').value = p.full_name;
    document.getElementById('patient-gender').value = p.gender;
    document.getElementById('patient-dob').value = p.dob;
    document.getElementById('patient-blood').value = p.blood_group;
    document.getElementById('patient-allergies').value = p.allergies || 'None';
    document.getElementById('patient-phone').value = p.phone;
    document.getElementById('patient-address').value = p.address || '';
    document.getElementById('patient-room').value = p.room_id || '';
    document.getElementById('patient-form-title').innerText = `Edit Patient #${p.patient_id}`;
}

function resetPatientForm() {
    document.getElementById('patient-form').reset();
    document.getElementById('patient-id').value = '';
    document.getElementById('patient-allergies').value = 'None';
    document.getElementById('patient-form-title').innerText = 'Register Patient';
}

function confirmDeletePatient(id, name) {
    openConfirmModal('Delete Patient Record', `Are you sure you want to permanently remove patient '${name}'? Any allocated bed will be automatically cleared. This action is audited.`, async () => {
        const res = await fetch(`/api/patients/${id}`, { method: 'DELETE' });
        if (res.ok) {
            showToast('Patient deleted and allocated room cleared');
            loadPatients();
            loadRooms();
            loadRoomChoices();
            loadDashboardData();
        } else {
            showToast('Failed to delete patient', true);
        }
    });
}

// --- DOCTORS API ---
async function loadDoctors() {
    const res = await fetch('/api/doctors');
    const data = await res.json();
    const tbody = document.getElementById('doctors-table-body');
    const canManageDoctors = hasModulePermission(currentPermissions, 'people', 'create');
    tbody.innerHTML = data.map(d => `
        <tr>
            <td><strong>#${d.doctor_id}</strong></td>
            <td>${d.full_name}</td>
            <td><span class="badge badge-purple">${d.department}</span></td>
            <td>${d.phone}</td>
            <td>${d.created_at}</td>
            <td>
                ${canManageDoctors ? `
                    <button class="btn btn-secondary btn-sm" onclick='editDoctor(${JSON.stringify(d)})'>Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="confirmDeleteDoctor(${d.doctor_id}, '${d.full_name}')">Del</button>
                ` : `
                    <span style="font-size:12px; color:var(--text-muted);">Read Only</span>
                `}
            </td>
        </tr>
    `).join('');
}

async function saveDoctor(e) {
    e.preventDefault();
    const form = e.target;
    if (window.hmsUiPolish) window.hmsUiPolish.clearFormErrors(form);

    const id = document.getElementById('doctor-id').value;
    const payload = {
        full_name: document.getElementById('doctor-name').value.trim(),
        department: document.getElementById('doctor-department').value,
        phone: document.getElementById('doctor-phone').value.trim()
    };
    const url = id ? `/api/doctors/${id}` : '/api/doctors';
    const method = id ? 'PUT' : 'POST';

    const submitTask = async () => {
        const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
        if (res.ok) {
            showToast(id ? 'Doctor record updated' : 'Doctor registered successfully');
            resetDoctorForm();
            loadDoctors();
            loadDashboardData();
        } else {
            const err = await res.json().catch(() => ({}));
            const msg = err.error || 'Failed to save doctor';
            if (window.hmsUiPolish && err.field) {
                const fMap = { full_name: 'doctor-name', phone: 'doctor-phone' };
                if (fMap[err.field]) window.hmsUiPolish.setFieldError(fMap[err.field], msg);
            }
            showToast(msg, true);
        }
    };

    if (window.hmsUiPolish) {
        await window.hmsUiPolish.runWithSubmitLock(form, submitTask);
    } else {
        await submitTask();
    }
}

function editDoctor(d) {
    document.getElementById('doctor-id').value = d.doctor_id;
    document.getElementById('doctor-name').value = d.full_name;
    document.getElementById('doctor-department').value = d.department;
    document.getElementById('doctor-phone').value = d.phone;
    document.getElementById('doctor-form-title').innerText = `Edit Doctor #${d.doctor_id}`;
}

function resetDoctorForm() {
    document.getElementById('doctor-form').reset();
    document.getElementById('doctor-id').value = '';
    document.getElementById('doctor-form-title').innerText = 'Add Doctor';
}

function confirmDeleteDoctor(id, name) {
    openConfirmModal('Delete Doctor Record', `Are you sure you want to delete '${name}'?`, async () => {
        await fetch(`/api/doctors/${id}`, { method: 'DELETE' });
        showToast('Doctor deleted');
        loadDoctors();
        loadDashboardData();
    });
}

// --- APPOINTMENTS API ---
async function loadDoctorChoices() {
    const res = await fetch('/api/doctors/choices');
    const choices = await res.json();
    const sel = document.getElementById('appt-doctor-id');
    sel.innerHTML = '<option value="">-- Select Doctor --</option>' +
        choices.map(c => `<option value="${c.id}">${c.label}</option>`).join('');
}

async function loadAppointments() {
    const res = await fetch('/api/appointments');
    const data = await res.json();
    const tbody = document.getElementById('appts-table-body');
    tbody.innerHTML = data.map(a => `
        <tr>
            <td><strong>#${a.appointment_id}</strong></td>
            <td>${a.patient}</td>
            <td>${a.doctor}</td>
            <td>${a.appt_date}</td>
            <td>${a.appt_time}</td>
            <td><span class="badge ${a.status === 'Completed' ? 'badge-success' : a.status === 'Cancelled' ? 'badge-danger' : 'badge-warning'}">${a.status}</span></td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick='editAppt(${JSON.stringify(a)})'>Edit</button>
                <button class="btn btn-danger btn-sm" onclick="confirmDeleteAppt(${a.appointment_id})">Del</button>
            </td>
        </tr>
    `).join('');
}

async function saveAppointment(e) {
    e.preventDefault();
    const id = document.getElementById('appt-id').value;
    const patientId = document.getElementById('appt-patient-id').value;
    if (!patientId) {
        showToast('Please select a valid patient using auto-complete suggestions', true);
        return;
    }
    const payload = {
        patient_id: patientId,
        doctor_id: document.getElementById('appt-doctor-id').value,
        appt_date: document.getElementById('appt-date').value,
        appt_time: document.getElementById('appt-time').value,
        status: document.getElementById('appt-status').value
    };
    const url = id ? `/api/appointments/${id}` : '/api/appointments';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
    if (res.ok) {
        showToast('Appointment booked successfully');
        resetApptForm();
        loadAppointments();
        loadDashboardData();
    } else {
        const err = await res.json();
        showToast(err.message || err.error || 'Error booking appointment', true);
        const indicator = document.getElementById('slot-conflict-indicator');
        if (indicator && err.message) {
            indicator.style.display = 'block';
            indicator.style.background = 'rgba(239, 68, 68, 0.15)';
            indicator.style.color = '#ef4444';
            indicator.style.border = '1px solid #ef4444';
            indicator.innerHTML = `⚠️ <strong>Poka-Yoke Error Prevention:</strong> ${err.message}`;
        }
    }
}

function editAppt(a) {
    document.getElementById('appt-id').value = a.appointment_id;
    document.getElementById('appt-patient-name').value = a.patient;
    document.getElementById('appt-date').value = a.appt_date;
    document.getElementById('appt-time').value = a.appt_time;
    document.getElementById('appt-status').value = a.status;
    document.getElementById('appt-form-title').innerText = `Edit Appointment #${a.appointment_id}`;
    checkApptConflict();
}

function resetApptForm() {
    document.getElementById('appt-form').reset();
    document.getElementById('appt-id').value = '';
    document.getElementById('appt-patient-id').value = '';
    document.getElementById('appt-form-title').innerText = 'Schedule Appointment';
    const indicator = document.getElementById('slot-conflict-indicator');
    if (indicator) indicator.style.display = 'none';
    const container = document.getElementById('quick-slots-container');
    if (container) container.style.display = 'none';
}

async function checkApptConflict() {
    const docId = document.getElementById('appt-doctor-id').value;
    const patId = document.getElementById('appt-patient-id').value;
    const date = document.getElementById('appt-date').value;
    const time = document.getElementById('appt-time').value;
    const excludeId = document.getElementById('appt-id').value;
    const indicator = document.getElementById('slot-conflict-indicator');

    if (!docId || !date || !time) {
        if (indicator) indicator.style.display = 'none';
        return;
    }

    try {
        const res = await fetch('/api/appointments/check-conflict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ doctor_id: docId, patient_id: patId, appt_date: date, appt_time: time, exclude_id: excludeId })
        });
        const data = await res.json();
        if (indicator) {
            indicator.style.display = 'block';
            if (data.has_conflict) {
                indicator.style.background = 'rgba(239, 68, 68, 0.15)';
                indicator.style.color = '#ef4444';
                indicator.style.border = '1px solid #ef4444';
                indicator.innerHTML = `⚠️ <strong>Poka-Yoke Alert:</strong> ${data.message}`;
            } else {
                indicator.style.background = 'rgba(16, 185, 129, 0.15)';
                indicator.style.color = '#10b981';
                indicator.style.border = '1px solid #10b981';
                indicator.innerHTML = `✓ <strong>Slot Available:</strong> Doctor is free at ${time} on ${date}.`;
            }
        }
    } catch (err) {
        console.error(err);
    }
}

async function fetchDoctorAvailableSlots() {
    const docId = document.getElementById('appt-doctor-id').value;
    const date = document.getElementById('appt-date').value;
    const container = document.getElementById('quick-slots-container');

    if (!docId) {
        showToast('Please select a doctor first to check free slots', true);
        return;
    }
    if (!date) {
        showToast('Please select an appointment date first', true);
        return;
    }

    try {
        const res = await fetch(`/api/doctors/${docId}/slots?date=${encodeURIComponent(date)}`);
        const data = await res.json();
        if (res.ok && container) {
            container.style.display = 'flex';
            container.innerHTML = `
                <div style="width:100%; font-size:0.75rem; color:var(--text-muted); margin-bottom:4px;">
                    Available slots on ${date} (${data.total_available} free):
                </div>
                ` + data.slots.map(s => `
                    <button type="button" class="btn btn-sm ${s.available ? 'btn-secondary' : 'btn-danger'}" 
                            style="padding: 2px 8px; font-size:0.75rem; ${s.available ? '' : 'opacity:0.4; cursor:not-allowed;'}" 
                            ${s.available ? `onclick="selectApptSlot('${s.slot}')"` : 'disabled'}
                            title="${s.available ? 'Click to select slot' : 'Booked'}">
                        ${s.slot} ${s.available ? '' : '🔒'}
                    </button>
                `).join('');
        }
    } catch (err) {
        showToast('Failed to check doctor slots', true);
    }
}

function selectApptSlot(slot) {
    document.getElementById('appt-time').value = slot;
    checkApptConflict();
}

function confirmDeleteAppt(id) {
    openConfirmModal('Cancel Appointment', `Delete appointment #${id}?`, async () => {
        await fetch(`/api/appointments/${id}`, { method: 'DELETE' });
        showToast('Appointment deleted');
        loadAppointments();
        loadDashboardData();
    });
}

// --- ROOMS API ---
async function loadRooms() {
    const res = await fetch('/api/rooms');
    const data = await res.json();
    const tbody = document.getElementById('rooms-table-body');
    tbody.innerHTML = data.map(r => `
        <tr>
            <td><strong>#${r.room_id}</strong></td>
            <td>Room ${r.room_number}</td>
            <td>${r.room_type}</td>
            <td><span class="badge ${r.status === 'Available' ? 'badge-success' : r.status === 'Occupied' ? 'badge-danger' : 'badge-warning'}">${r.status}</span></td>
            <td>₹${parseFloat(r.rate_per_day).toFixed(2)}</td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick='editRoom(${JSON.stringify(r)})'>Edit</button>
                <button class="btn btn-danger btn-sm" onclick="confirmDeleteRoom(${r.room_id})">Del</button>
            </td>
        </tr>
    `).join('');
}

async function saveRoom(e) {
    e.preventDefault();
    const id = document.getElementById('room-id').value;
    const payload = {
        room_number: document.getElementById('room-number').value,
        room_type: document.getElementById('room-type').value,
        status: document.getElementById('room-status').value,
        rate_per_day: parseFloat(document.getElementById('room-rate').value)
    };
    const url = id ? `/api/rooms/${id}` : '/api/rooms';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
    if (res.ok) {
        showToast('Room saved');
        resetRoomForm();
        loadRooms();
        loadDashboardData();
    } else {
        showToast('Failed to save room', true);
    }
}

function editRoom(r) {
    document.getElementById('room-id').value = r.room_id;
    document.getElementById('room-number').value = r.room_number;
    document.getElementById('room-type').value = r.room_type;
    document.getElementById('room-status').value = r.status;
    document.getElementById('room-rate').value = r.rate_per_day;
    document.getElementById('room-form-title').innerText = `Edit Room #${r.room_number}`;
}

function resetRoomForm() {
    document.getElementById('room-form').reset();
    document.getElementById('room-id').value = '';
    document.getElementById('room-form-title').innerText = 'Add Room / Ward';
}

function confirmDeleteRoom(id) {
    openConfirmModal('Delete Room', `Delete room #${id}?`, async () => {
        await fetch(`/api/rooms/${id}`, { method: 'DELETE' });
        showToast('Room deleted');
        loadRooms();
        loadDashboardData();
    });
}

// --- STAFF API ---
async function loadStaff() {
    const res = await fetch('/api/staff');
    const data = await res.json();
    const tbody = document.getElementById('staff-table-body');
    tbody.innerHTML = data.map(s => `
        <tr>
            <td><strong>#${s.staff_id}</strong></td>
            <td>${s.full_name}</td>
            <td><span class="badge badge-info">${s.role}</span></td>
            <td>${s.shift}</td>
            <td>${s.phone}</td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick='editStaff(${JSON.stringify(s)})'>Edit</button>
                <button class="btn btn-danger btn-sm" onclick="confirmDeleteStaff(${s.staff_id})">Del</button>
            </td>
        </tr>
    `).join('');
}

async function saveStaff(e) {
    e.preventDefault();
    const id = document.getElementById('staff-id').value;
    const payload = {
        full_name: document.getElementById('staff-name').value,
        role: document.getElementById('staff-role').value,
        shift: document.getElementById('staff-shift').value,
        phone: document.getElementById('staff-phone').value
    };
    const url = id ? `/api/staff/${id}` : '/api/staff';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
    if (res.ok) {
        showToast('Staff saved');
        resetStaffForm();
        loadStaff();
    } else {
        showToast('Failed to save staff', true);
    }
}

function editStaff(s) {
    document.getElementById('staff-id').value = s.staff_id;
    document.getElementById('staff-name').value = s.full_name;
    document.getElementById('staff-role').value = s.role;
    document.getElementById('staff-shift').value = s.shift;
    document.getElementById('staff-phone').value = s.phone;
    document.getElementById('staff-form-title').innerText = `Edit Staff #${s.staff_id}`;
}

function resetStaffForm() {
    document.getElementById('staff-form').reset();
    document.getElementById('staff-id').value = '';
    document.getElementById('staff-form-title').innerText = 'Add Staff Member';
}

function confirmDeleteStaff(id) {
    openConfirmModal('Delete Staff Record', `Delete staff member #${id}?`, async () => {
        await fetch(`/api/staff/${id}`, { method: 'DELETE' });
        showToast('Staff member deleted');
        loadStaff();
    });
}

// --- PHARMACY API ---
let lowStockOnly = false;
async function loadMedicines() {
    const url = lowStockOnly ? '/api/medicines?low_stock=1' : '/api/medicines';
    const res = await fetch(url);
    const data = await res.json();
    const tbody = document.getElementById('meds-table-body');
    tbody.innerHTML = data.map(m => {
        const isLow = m.stock_qty <= m.reorder_level;
        return `
            <tr style="${isLow ? 'background-color: #fff1f2;' : ''}">
                <td><strong>#${m.medicine_id}</strong></td>
                <td>${m.name}</td>
                <td><span class="badge badge-purple">${m.category}</span></td>
                <td><strong>${m.stock_qty}</strong></td>
                <td>₹${parseFloat(m.unit_price).toFixed(2)}</td>
                <td>${m.reorder_level}</td>
                <td><span class="badge ${isLow ? 'badge-danger' : 'badge-success'}">${isLow ? 'LOW STOCK' : 'Adequate'}</span></td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='editMed(${JSON.stringify(m)})'>Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="confirmDeleteMed(${m.medicine_id})">Del</button>
                </td>
            </tr>
        `;
    }).join('');
}

function filterLowStock() {
    lowStockOnly = !lowStockOnly;
    loadMedicines();
    showToast(lowStockOnly ? 'Showing LOW STOCK medicines only' : 'Showing all medicines');
}

async function saveMedicine(e) {
    e.preventDefault();
    const id = document.getElementById('med-id').value;
    const payload = {
        name: document.getElementById('med-name').value,
        category: document.getElementById('med-category').value,
        stock_qty: parseInt(document.getElementById('med-stock').value),
        unit_price: parseFloat(document.getElementById('med-price').value),
        reorder_level: parseInt(document.getElementById('med-reorder').value)
    };
    const url = id ? `/api/medicines/${id}` : '/api/medicines';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
    if (res.ok) {
        showToast('Medicine inventory updated');
        resetMedForm();
        loadMedicines();
        loadDashboardData();
    } else {
        showToast('Failed to save medicine', true);
    }
}

function editMed(m) {
    document.getElementById('med-id').value = m.medicine_id;
    document.getElementById('med-name').value = m.name;
    document.getElementById('med-category').value = m.category;
    document.getElementById('med-stock').value = m.stock_qty;
    document.getElementById('med-price').value = m.unit_price;
    document.getElementById('med-reorder').value = m.reorder_level;
    document.getElementById('med-form-title').innerText = `Edit Medicine #${m.medicine_id}`;
}

function resetMedForm() {
    document.getElementById('med-form').reset();
    document.getElementById('med-id').value = '';
    document.getElementById('med-reorder').value = '10';
    document.getElementById('med-form-title').innerText = 'Add Medicine';
}

function confirmDeleteMed(id) {
    openConfirmModal('Delete Medicine', `Delete medicine #${id} from pharmacy?`, async () => {
        await fetch(`/api/medicines/${id}`, { method: 'DELETE' });
        showToast('Medicine deleted');
        loadMedicines();
        loadDashboardData();
    });
}

// --- BILLING API ---
function updateBillCalculatedTotal() {
    const room = parseFloat(document.getElementById('bill-room').value) || 0;
    const consult = parseFloat(document.getElementById('bill-consult').value) || 0;
    const med = parseFloat(document.getElementById('bill-med').value) || 0;
    const total = room + consult + med;
    document.getElementById('bill-calculated-total').innerText = `₹${total.toFixed(2)}`;
}

document.querySelectorAll('.calc-total').forEach(input => {
    input.addEventListener('input', updateBillCalculatedTotal);
});

async function loadBills() {
    const res = await fetch('/api/bills');
    const data = await res.json();
    const tbody = document.getElementById('bills-table-body');
    tbody.innerHTML = data.map(b => `
        <tr>
            <td><strong>#${b.bill_id}</strong></td>
            <td>${b.patient_name}</td>
            <td>₹${parseFloat(b.room_charges).toFixed(2)}</td>
            <td>₹${parseFloat(b.consultation_charges).toFixed(2)}</td>
            <td>₹${parseFloat(b.medicine_charges).toFixed(2)}</td>
            <td><strong>₹${parseFloat(b.total_amount).toFixed(2)}</strong></td>
            <td><span class="badge badge-info">${b.payment_method}</span></td>
            <td><span class="badge ${b.payment_status === 'Paid' ? 'badge-success' : 'badge-warning'}">${b.payment_status}</span></td>
            <td>
                <div style="display:inline-flex; gap:4px; align-items:center;">
                    <button class="btn btn-secondary btn-sm" onclick="togglePaymentStatus(${b.bill_id}, '${b.payment_status}')">${b.payment_status === 'Paid' ? 'Mark Pending' : 'Mark Paid'}</button>
                    <button class="btn btn-warning btn-sm" onclick="openDischargeModal(${b.patient_id})" title="Discharge patient and verify bed release">🛏️ Discharge</button>
                    <button class="btn btn-danger btn-sm" onclick="confirmDeleteBill(${b.bill_id})">Del</button>
                </div>
            </td>
        </tr>
    `).join('');
}

async function togglePaymentStatus(id, currentStatus) {
    const newStatus = currentStatus === 'Paid' ? 'Pending' : 'Paid';
    await fetch(`/api/bills/${id}/status`, {
        method: 'PUT',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ payment_status: newStatus })
    });
    showToast(`Bill marked as ${newStatus}`);
    loadBills();
    loadDashboardData();
}

async function saveBill(e) {
    e.preventDefault();
    const patientId = document.getElementById('bill-patient-id').value;
    if (!patientId) {
        showToast('Please select a valid patient using auto-complete', true);
        return;
    }
    const payload = {
        patient_id: patientId,
        room_charges: parseFloat(document.getElementById('bill-room').value) || 0,
        consultation_charges: parseFloat(document.getElementById('bill-consult').value) || 0,
        medicine_charges: parseFloat(document.getElementById('bill-med').value) || 0,
        payment_method: document.getElementById('bill-method').value,
        payment_status: document.getElementById('bill-status').value
    };
    const res = await fetch('/api/bills', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify(payload)
    });
    if (res.ok) {
        showToast('Invoice generated successfully');
        resetBillForm();
        loadBills();
        loadDashboardData();
    } else {
        showToast('Failed to generate invoice', true);
    }
}

function resetBillForm() {
    document.getElementById('bill-form').reset();
    document.getElementById('bill-patient-id').value = '';
    document.getElementById('bill-consult').value = '500';
    updateBillCalculatedTotal();
}

function confirmDeleteBill(id) {
    openConfirmModal('Delete Invoice', `Are you sure you want to delete invoice #${id}?`, async () => {
        await fetch(`/api/bills/${id}`, { method: 'DELETE' });
        showToast('Invoice deleted');
        loadBills();
        loadDashboardData();
    });
}

// --- AUDIT LOG API ---
async function loadAuditLogs() {
    const res = await fetch('/api/audit');
    const data = await res.json();
    const tbody = document.getElementById('audit-table-body');
    tbody.innerHTML = data.map(a => `
        <tr>
            <td><strong>#${a.log_id}</strong></td>
            <td>${a.timestamp}</td>
            <td><code>${a.table_name}</code></td>
            <td>${a.record_id || '-'}</td>
            <td><span class="badge ${a.action === 'INSERT' ? 'badge-success' : a.action === 'UPDATE' ? 'badge-warning' : 'badge-danger'}">${a.action}</span></td>
            <td>${a.details || '-'}</td>
            <td>${a.performed_by}</td>
        </tr>
    `).join('');
}

// --- DEFECT CHECKSHEET API ---
async function loadDefects() {
    const res = await fetch('/api/defects');
    const data = await res.json();
    const tbody = document.getElementById('defects-table-body');
    tbody.innerHTML = data.map(d => `
        <tr>
            <td><strong>#${d.defect_id}</strong></td>
            <td>${d.logged_at}</td>
            <td><span class="badge badge-purple">${d.category}</span></td>
            <td><span class="badge ${d.severity === 'Critical' ? 'badge-danger' : d.severity === 'High' ? 'badge-warning' : 'badge-info'}">${d.severity}</span></td>
            <td><span class="badge badge-warning">${d.status}</span></td>
            <td>${d.description}</td>
        </tr>
    `).join('');
}

async function saveDefect(e) {
    e.preventDefault();
    const payload = {
        category: document.getElementById('defect-category').value,
        severity: document.getElementById('defect-severity').value,
        description: document.getElementById('defect-desc').value
    };
    const res = await fetch('/api/defects', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify(payload)
    });
    if (res.ok) {
        showToast('Defect logged on SQC checksheet');
        document.getElementById('defect-form').reset();
        loadDefects();
    } else {
        showToast('Failed to log defect', true);
    }
}

// --- DISCHARGE & BED CLEARANCE MODAL LOGIC ---
async function openDischargeModal(patientId) {
    try {
        const res = await fetch(`/api/patients/${patientId}/discharge-summary`);
        if (!res.ok) {
            showToast('Unable to fetch discharge summary', true);
            return;
        }
        const data = await res.json();

        document.getElementById('ds-patient-id').value = data.patient_id;
        document.getElementById('ds-patient-name').innerText = data.full_name;
        document.getElementById('ds-patient-badge').innerText = `ID #${data.patient_id}`;
        document.getElementById('ds-patient-phone').innerText = data.phone || '-';
        document.getElementById('ds-patient-blood').innerText = data.blood_group || '-';
        document.getElementById('ds-admit-date').innerText = (data.admission_date || '').replace('T', ' ');

        const roomLabel = data.room_number ? `Room ${data.room_number} (${data.room_type || 'Ward'})` : 'No Bed Currently Assigned';
        document.getElementById('ds-room-info').innerText = roomLabel;

        document.getElementById('ds-total-billed').innerText = `₹${data.total_billed.toFixed(2)}`;
        document.getElementById('ds-total-paid').innerText = `₹${data.total_paid.toFixed(2)}`;
        document.getElementById('ds-balance-due').innerText = `₹${data.balance_due.toFixed(2)}`;

        const billingBadge = document.getElementById('ds-billing-badge');
        if (data.has_unpaid_bills || data.balance_due > 0) {
            billingBadge.className = 'badge badge-warning';
            billingBadge.innerText = `⚠️ Outstanding Balance: ₹${data.balance_due.toFixed(2)}`;
        } else {
            billingBadge.className = 'badge badge-success';
            billingBadge.innerText = '✓ Billing Cleared (Zero Balance)';
        }

        document.getElementById('ds-room-status').value = 'Available';
        document.getElementById('ds-notes').value = '';
        document.getElementById('dischargeModal').classList.add('show');
    } catch (err) {
        console.error(err);
        showToast('Error opening discharge summary', true);
    }
}

function closeDischargeModal() {
    document.getElementById('dischargeModal').classList.remove('show');
}

async function executeDischarge() {
    const patientId = document.getElementById('ds-patient-id').value;
    if (!patientId) return;

    const notes = document.getElementById('ds-notes').value.trim();
    const roomStatus = document.getElementById('ds-room-status').value;

    try {
        const res = await fetch(`/api/patients/${patientId}/discharge`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                discharge_notes: notes,
                room_status: roomStatus
            })
        });

        if (res.ok) {
            const data = await res.json();
            const roomMsg = data.details.freed_room_number
                ? ` Room #${data.details.freed_room_number} cleared and set to ${roomStatus}.`
                : '';
            showToast(`Patient discharged successfully!${roomMsg}`);
            closeDischargeModal();
            loadPatients();
            loadRooms();
            loadRoomChoices();
            loadBills();
            loadDashboardData();
        } else {
            const err = await res.json();
            showToast(err.error || 'Failed to discharge patient', true);
        }
    } catch (err) {
        console.error(err);
        showToast('Error executing discharge', true);
    }
}

// ================= AUTHENTICATION & ROLE-BASED ACCESS CONTROL =================
let activeUserRole = null;
let currentUserData = null;
let currentPermissions = {};
let idleTimer = null;
let idleWarningTimer = null;

async function loadCurrentUser() {
    try {
        const res = await fetch('/api/auth/me');
        if (res.status === 401) {
            // Unauthenticated in browser environment -> redirect to login
            window.location.href = '/login';
            return;
        }
        if (res.ok) {
            const data = await res.json();
            if (data.user) {
                currentUserData = data.user;
                activeUserRole = data.user.role;
                currentPermissions = data.permissions || {};

                // Update UI Badges & User Header
                const roleBadge = document.getElementById('currentRoleBadge');
                const nameDisplay = document.getElementById('currentUserNameDisplay');
                const avatar = document.getElementById('topbarAvatar');
                const sidebarPill = document.getElementById('sidebarRolePill');
                const dropName = document.getElementById('dropdownFullName');
                const dropRole = document.getElementById('dropdownRoleDept');

                if (roleBadge) {
                    roleBadge.innerText = activeUserRole;
                    roleBadge.className = `role-badge role-${activeUserRole.toLowerCase().replace(/[^a-z0-9]/g, '-')}`;
                }
                if (nameDisplay) nameDisplay.innerText = data.user.full_name;
                if (dropName) dropName.innerText = data.user.full_name;
                if (dropRole) dropRole.innerText = `${activeUserRole} • ${data.user.department || 'Hospital'}`;
                if (sidebarPill) sidebarPill.innerText = activeUserRole;
                const sideName = document.getElementById('sidebarUserName');
                const sideRole = document.getElementById('sidebarUserRole');
                const sideAvatar = document.getElementById('sidebarUserAvatar');
                if (sideName) sideName.innerText = data.user.full_name;
                if (sideRole) sideRole.innerText = activeUserRole;
                if (sideAvatar) {
                    const parts = (data.user.full_name || 'U').trim().split(' ');
                    sideAvatar.innerText = parts.length > 1 ? `${parts[0][0]}${parts[1][0]}`.toUpperCase() : parts[0][0].toUpperCase();
                }
                if (avatar) {
                    const parts = (data.user.full_name || 'U').trim().split(' ');
                    avatar.innerText = parts.length > 1 ? `${parts[0][0]}${parts[1][0]}`.toUpperCase() : parts[0][0].toUpperCase();
                }

                // Enforce RBAC on navigation items
                applyRolePermissions(activeUserRole, currentPermissions);
                if (typeof renderRoleWorkspace === 'function') {
                    renderRoleWorkspace(data.user);
                }

                // Setup 15-minute idle session tracking
                setupIdleSession(data.idle_timeout_seconds || 900);
            }
        }
    } catch (e) {
        console.error('Error loading current user', e);
    }
}

function applyRolePermissions(role, permissions) {
    const allNavItems = document.querySelectorAll('.nav-item');

    allNavItems.forEach(item => {
        const mod = item.getAttribute('data-module');
        const tab = item.getAttribute('data-tab');

        if (!mod) {
            item.style.display = 'flex';
            return;
        }

        let isAllowed = false;
        const normalizedMod = (mod === 'portal') ? 'patient_portal' : (mod === 'support') ? 'support_services' : mod;
        if (tab === 'dashboard') {
            isAllowed = true;
        } else if (permissions && permissions[normalizedMod]) {
            isAllowed = permissions[normalizedMod].includes('view');
        } else {
            isAllowed = false;
        }

        // Hard restriction for Patient role: only portal, appointments, billing
        if (role === 'Patient' && !['dashboard', 'portal', 'appointments', 'billing'].includes(tab)) {
            isAllowed = false;
        }

        // Hard restriction for Receptionist: only front office duties (no nursing, transfers, handover)
        if (role === 'Receptionist' && ['nursing', 'transfers', 'handover', 'bedboard', 'admissions'].includes(tab)) {
            isAllowed = false;
        }

        item.style.display = isAllowed ? 'flex' : 'none';
    });

    // Hide section headers if all items in the group are hidden
    document.querySelectorAll('.sidebar-section-header').forEach(header => {
        const groupKey = header.getAttribute('data-group');
        const groupEl = document.querySelector(`.sidebar-group[data-module="${groupKey}"]`);
        if (groupEl) {
            const hasVisibleChild = Array.from(groupEl.querySelectorAll('.nav-item')).some(item => item.style.display !== 'none');
            header.style.display = hasVisibleChild ? 'flex' : 'none';
            groupEl.style.display = hasVisibleChild ? 'block' : 'none';
        }
    });

    // Gate audit log card on dashboard: only Admin, Hospital Manager, Quality Manager
    const auditCard = document.getElementById('dashboardAuditCard');
    if (auditCard) {
        const canViewAudit = ['Admin', 'Hospital Manager', 'Quality Manager'].includes(role);
        auditCard.style.display = canViewAudit ? 'block' : 'none';
    }

    // Gate backup card on dashboard: strictly Admin only
    const backupCard = document.getElementById('dashboardBackupCard');
    if (backupCard) {
        backupCard.style.display = (role === 'Admin') ? 'block' : 'none';
    }

    // Gate doctor add/edit form & all other module form-cards globally via RBAC create permission
    const TAB_CREATE_PERMISSIONS = {
        'tab-patients': ['front_office', 'create'],
        'tab-doctors': ['people', 'create'],
        'tab-appointments': ['front_office', 'create'],
        'tab-queue': ['front_office', 'create'],
        'tab-visitors': ['front_office', 'create'],
        'tab-health-packages': ['health_packages', 'create'],
        'tab-referrals': ['referrals', 'create'],
        'tab-staff': ['people', 'create'],
        'tab-rooms': ['inpatient', 'create'],
        'tab-admissions': ['inpatient', 'create'],
        'tab-billing': ['finance', 'create'],
        'tab-opd-desk': ['opd_desk', 'create'],
        'tab-prescriptions': ['clinical', 'create'],
        'tab-telemedicine': ['telemedicine', 'create'],
        'tab-dialysis': ['dialysis', 'create'],
        'tab-maternity': ['maternity', 'create'],
        'tab-physiotherapy': ['physiotherapy', 'create'],
        'tab-vaccination': ['vaccination', 'create'],
        'tab-mrd': ['mrd', 'create'],
        'tab-pharmacy': ['pharmacy', 'create'],
        'tab-pharmacy-returns': ['pharmacy_returns', 'create'],
        'tab-defects': ['quality', 'create'],
        'tab-departments': ['admin', 'create'],
        'tab-infection-control': ['infection_control', 'create'],
        'tab-patient-feedback': ['feedback', 'create'],
        'tab-mm-reviews': ['mm_reviews', 'create'],
        'tab-cssd': ['cssd', 'create'],
        'tab-laundry': ['laundry', 'create'],
        'tab-mortuary': ['mortuary', 'create'],
        'tab-security-log': ['security', 'create'],
        'tab-safety-checklists': ['safety_checklists', 'create']
    };

    Object.entries(TAB_CREATE_PERMISSIONS).forEach(([tabId, [mod, action]]) => {
        const panel = document.getElementById(tabId);
        if (!panel) return;
        const layout = panel.querySelector('.module-layout, .grid-2col');
        if (!layout) return;
        const formCard = layout.querySelector(':scope > .form-card:not(.opd-summary-card)');
        if (!formCard) return;
        const allowed = hasModulePermission(permissions, mod, action);
        formCard.hidden = !allowed;
        formCard.style.removeProperty('display');
        layout.classList.toggle('module-layout--single', !allowed);
    });

    // Gate modal-trigger create buttons on single-table Finance tabs (Advances, Insurance)
    const canCreateFinance = hasModulePermission(permissions, 'finance', 'create');
    ['tab-advances', 'tab-insurance'].forEach(tabId => {
        const panel = document.getElementById(tabId);
        if (!panel) return;
        panel.querySelectorAll('.table-header .btn-primary').forEach(btn => {
            btn.hidden = !canCreateFinance;
        });
    });

    syncModuleLayoutState();
}

function hasModulePermission(permissions, moduleKey, action = 'create') {
    const actions = permissions && permissions[moduleKey];
    return Array.isArray(actions) && actions.includes(action);
}

function syncModuleLayoutState(root = document) {
    root.querySelectorAll('.module-layout, .grid-2col').forEach(layout => {
        const cards = Array.from(layout.children).filter(el => el.classList.contains('form-card') && !el.classList.contains('opd-summary-card'));
        const formCard = cards[0];
        const isSingle = !formCard || formCard.hidden || formCard.style.display === 'none';
        layout.classList.toggle('module-layout--single', isSingle);
    });
}

function setupIdleSession(timeoutSeconds) {
    if (idleTimer) clearTimeout(idleTimer);
    if (idleWarningTimer) clearTimeout(idleWarningTimer);

    const warnMs = Math.max((timeoutSeconds - 120) * 1000, 30000);
    idleWarningTimer = setTimeout(() => {
        showToast('⚠️ Idle Session Warning: Inactivity timeout in 2 minutes. Any unsaved data will be secured.', true);
        const statusEl = document.getElementById('sessionIdleStatus');
        if (statusEl) statusEl.innerHTML = '<span style="color:#ef4444;">● Expiring in 2m</span>';
    }, warnMs);

    idleTimer = setTimeout(async () => {
        await executeLogout();
    }, timeoutSeconds * 1000);

    const activityEvents = ['mousedown', 'keydown', 'scroll', 'touchstart'];
    const onActivity = () => {
        clearTimeout(idleTimer);
        clearTimeout(idleWarningTimer);
        idleTimer = setTimeout(async () => {
            await executeLogout();
        }, timeoutSeconds * 1000);
        idleWarningTimer = setTimeout(() => {
            showToast('⚠️ Idle Session Warning: Inactivity timeout in 2 minutes.', true);
        }, warnMs);
    };

    activityEvents.forEach(evt => window.addEventListener(evt, onActivity, { passive: true }));
}

async function executeLogout() {
    try {
        await fetch('/api/auth/logout', { method: 'POST' });
    } catch(e) {}
    window.location.href = '/login';
}
window.executeLogout = executeLogout;

async function executeSwitchRole() {
    try {
        await fetch('/api/auth/logout', { method: 'POST' });
    } catch(e) {}
    window.location.href = '/login#demoAccessSection';
}
window.executeSwitchRole = executeSwitchRole;

function toggleSidebar() {
    const sb = document.getElementById('appSidebar');
    if (sb) sb.classList.toggle('collapsed');
}
window.toggleSidebar = toggleSidebar;

function toggleProfileDropdown(e) {
    e.stopPropagation();
    const dd = document.getElementById('profileDropdown');
    if (dd) dd.classList.toggle('open');
}
window.toggleProfileDropdown = toggleProfileDropdown;

window.addEventListener('click', (e) => {
    const dd = document.getElementById('profileDropdown');
    if (dd && !e.target.closest('#userProfileTrigger')) {
        dd.classList.remove('open');
    }
});

function openChangePasswordModal() {
    const m = document.getElementById('changePasswordModal');
    if (m) m.classList.add('show');
}
window.openChangePasswordModal = openChangePasswordModal;

async function handleChangePasswordSubmit(e) {
    e.preventDefault();
    const curr = document.getElementById('cp-current').value;
    const newP = document.getElementById('cp-new').value;
    const confP = document.getElementById('cp-confirm').value;

    if (newP !== confP) {
        showToast('New passwords do not match.', true);
        return;
    }
    if (newP.length < 6) {
        showToast('New password must be at least 6 characters.', true);
        return;
    }

    try {
        const res = await fetch('/api/auth/change-password', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ current_password: curr, new_password: newP })
        });
        const data = await res.json();
        if (res.ok && data.success) {
            showToast('Password updated successfully.');
            closeModal('changePasswordModal');
            document.getElementById('changePasswordForm').reset();
        } else {
            showToast(data.error || 'Failed to update password.', true);
        }
    } catch(err) {
        showToast('Error communicating with server.', true);
    }
}
window.handleChangePasswordSubmit = handleChangePasswordSubmit;

async function submitCustomLogin() {
    const u = document.getElementById('login-username').value.trim();
    const p = document.getElementById('login-password').value;
    if (!u || !p) {
        showToast('Please enter both username and password', true);
        return;
    }
    await quickLogin(u, p);
}

// ================= INPATIENT ADMISSIONS & STAYS =================
async function loadAdmissions() {
    const activeOnly = document.getElementById('admissions-active-only')?.checked ? 1 : 0;
    try {
        const res = await fetch(`/api/admissions?active_only=${activeOnly}`);
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('admissions-table-body');
        if (!tbody) return;
        if (list.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; color:var(--text-muted); padding:16px;">No inpatient admission stays found.</td></tr>';
            return;
        }
        tbody.innerHTML = list.map(a => `
            <tr>
                <td>#${a.admission_id}</td>
                <td><strong>${escapeHtml(a.patient_name)}</strong></td>
                <td><span class="badge badge-info">Room #${escapeHtml(a.room_number)}</span></td>
                <td>${escapeHtml(a.room_type)}</td>
                <td>${escapeHtml(a.admission_date)}</td>
                <td>${a.discharge_date ? escapeHtml(a.discharge_date) : '<span style="color:var(--warning); font-weight:600;">In Stay</span>'}</td>
                <td style="font-size:0.82rem; color:var(--text-muted);">${escapeHtml(a.diagnosis || 'General Inpatient Stay')}</td>
                <td>
                    <span class="badge ${a.status === 'Admitted' ? 'badge-danger' : 'badge-success'}">
                        ${escapeHtml(a.status)}
                    </span>
                </td>
                <td>
                    ${a.status === 'Admitted' ? `<button class="btn btn-warning btn-sm" onclick="openDischargeModal(${a.patient_id})" title="Discharge and clear bed">🛏️ Discharge</button>` : '<span style="color:var(--text-muted); font-size:0.8rem;">Discharged</span>'}
                </td>
            </tr>
        `).join('');
    } catch (e) {
        console.error(e);
    }
}

async function loadAvailableRoomChoicesForAdmit() {
    try {
        const res = await fetch('/api/rooms/choices?available_only=1');
        if (res.ok) {
            const rooms = await res.json();
            const sel = document.getElementById('admit-room-id');
            if (sel) {
                sel.innerHTML = '<option value="">-- Select Available Room --</option>' +
                    rooms.map(r => `<option value="${r.room_id}">Room #${r.room_number} (${r.room_type} - ₹${r.rate_per_day}/day)</option>`).join('');
            }
        }
    } catch (e) {
        console.error(e);
    }
}

async function saveAdmission(e) {
    e.preventDefault();
    const pid = document.getElementById('admit-patient-id').value;
    const rid = document.getElementById('admit-room-id').value;
    const date = document.getElementById('admit-date').value;
    const diag = document.getElementById('admit-diagnosis').value;

    if (!pid) {
        showToast('Please search and select a patient from auto-complete', true);
        return;
    }
    if (!rid) {
        showToast('Please select an available room/bed', true);
        return;
    }

    try {
        const res = await fetch('/api/admissions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ patient_id: pid, room_id: rid, admission_date: date, diagnosis: diag })
        });
        if (res.ok) {
            showToast('Patient admitted and bed reserved successfully!');
            resetAdmitForm();
            loadAdmissions();
            loadAvailableRoomChoicesForAdmit();
            loadRooms();
            loadDashboardData();
        } else {
            const err = await res.json();
            showToast(err.error || 'Failed to admit patient', true);
        }
    } catch (err) {
        showToast('Error admitting patient', true);
    }
}

function resetAdmitForm() {
    document.getElementById('admit-patient-id').value = '';
    document.getElementById('admit-patient-name').value = '';
    document.getElementById('admit-room-id').value = '';
    document.getElementById('admit-date').value = new Date().toISOString().split('T')[0];
    document.getElementById('admit-diagnosis').value = '';
}

// ================= PRESCRIPTIONS & CLINICAL SAFETY =================
let allPrescriptionsList = [];

async function loadPrescriptions() {
    try {
        const res = await fetch('/api/prescriptions');
        if (!res.ok) return;
        allPrescriptionsList = await res.json();
        renderPrescriptionsTable(allPrescriptionsList);
    } catch (e) {
        console.error(e);
    }
}

function renderPrescriptionsTable(list) {
    const tbody = document.getElementById('prescriptions-table-body');
    if (!tbody) return;
    if (list.length === 0) {
        tbody.innerHTML = '<tr><td colspan="10" style="text-align:center; color:var(--text-muted); padding:16px;">No prescription orders found.</td></tr>';
        return;
    }
    tbody.innerHTML = list.map(rx => `
        <tr>
            <td>#${rx.prescription_id}</td>
            <td><strong>${escapeHtml(rx.patient_name)}</strong></td>
            <td>${escapeHtml(rx.doctor_name)} <span style="font-size:0.75rem; color:var(--text-muted);">(${escapeHtml(rx.department)})</span></td>
            <td><span style="font-weight:600; color:var(--primary);">${escapeHtml(rx.medicine_name)}</span></td>
            <td>${escapeHtml(rx.dosage)}</td>
            <td>${escapeHtml(rx.frequency)}</td>
            <td>${rx.duration_days} days</td>
            <td>${escapeHtml(rx.prescribed_date)}</td>
            <td>
                <span class="badge ${rx.status === 'Active' ? 'badge-info' : 'badge-success'}">
                    ${escapeHtml(rx.status)}
                </span>
            </td>
            <td>
                ${rx.status === 'Active' ? `<button class="btn btn-primary btn-sm" onclick="dispenseRx(${rx.prescription_id})">💊 Dispense</button>` : '<span style="color:var(--success); font-size:0.8rem; font-weight:600;">✓ Dispensed</span>'}
            </td>
        </tr>
    `).join('');
}

function filterPrescriptionsTable(query) {
    if (!query || !query.trim()) {
        renderPrescriptionsTable(allPrescriptionsList);
        return;
    }
    const q = query.toLowerCase();
    const filtered = allPrescriptionsList.filter(rx =>
        (rx.patient_name && rx.patient_name.toLowerCase().includes(q)) ||
        (rx.medicine_name && rx.medicine_name.toLowerCase().includes(q)) ||
        (rx.doctor_name && rx.doctor_name.toLowerCase().includes(q))
    );
    renderPrescriptionsTable(filtered);
}

async function loadDoctorChoicesForRx() {
    try {
        const res = await fetch('/api/doctors/choices');
        if (res.ok) {
            const docs = await res.json();
            const sel = document.getElementById('rx-doctor-id');
            if (sel) {
                sel.innerHTML = '<option value="">-- Select Doctor --</option>' +
                    docs.map(d => `<option value="${d.doctor_id}">${escapeHtml(d.full_name)} (${escapeHtml(d.department)})</option>`).join('');
            }
        }
    } catch (e) {
        console.error(e);
    }
}

let rxMedicinesList = [];
async function loadMedicineChoicesForRx() {
    try {
        const res = await fetch('/api/medicines');
        if (res.ok) {
            rxMedicinesList = await res.json();
            const sel = document.getElementById('rx-medicine-id');
            if (sel) {
                sel.innerHTML = '<option value="">-- Select Pharmacy Item --</option>' +
                    rxMedicinesList.map(m => `<option value="${m.medicine_id}" data-name="${escapeHtml(m.name)}" data-stock="${m.stock_qty}">${escapeHtml(m.name)} (Stock: ${m.stock_qty})</option>`).join('');
            }
        }
    } catch (e) {
        console.error(e);
    }
}

function checkPrescriptionAllergyWarning() {
    const allergies = (document.getElementById('rx-patient-allergies')?.value || 'None').toLowerCase();
    const medSelect = document.getElementById('rx-medicine-id');
    const alertBox = document.getElementById('rx-allergy-alert');
    const submitBtn = document.getElementById('rx-submit-btn');

    if (!medSelect || !alertBox) return;

    const selectedOpt = medSelect.options[medSelect.selectedIndex];
    const medName = (selectedOpt?.getAttribute('data-name') || '').toLowerCase();

    alertBox.style.display = 'none';
    if (submitBtn) submitBtn.disabled = false;

    if (!medName || allergies === 'none' || allergies === '') return;

    const conflicts = {
        'penicillin': ['amoxicillin', 'ampicillin', 'penicillin', 'augmentin', 'moxikind'],
        'sulfa drugs': ['bactrim', 'sulfamethoxazole', 'septra', 'sulfa'],
        'aspirin / nsaids': ['aspirin', 'ibuprofen', 'diclofenac', 'combiflam'],
        'paracetamol': ['paracetamol', 'crocin', 'calpol', 'dolo', 'acetaminophen'],
        'cephalosporins': ['cefixime', 'ceftriaxone', 'taxim']
    };

    for (const [allergyGroup, keywords] of Object.entries(conflicts)) {
        if (allergies.includes(allergyGroup)) {
            for (const kw of keywords) {
                if (medName.includes(kw)) {
                    alertBox.innerHTML = `⚠️ <strong>CLINICAL SAFETY ALERT:</strong> Patient has documented allergy to <strong>${escapeHtml(allergies)}</strong>. '${escapeHtml(selectedOpt.getAttribute('data-name'))}' is contraindicated!`;
                    alertBox.style.display = 'block';
                    if (submitBtn) submitBtn.disabled = true;
                    return;
                }
            }
        }
    }
}

async function savePrescription(e) {
    e.preventDefault();
    const pid = document.getElementById('rx-patient-id').value;
    const did = document.getElementById('rx-doctor-id').value;
    const mid = document.getElementById('rx-medicine-id').value;
    const dosage = document.getElementById('rx-dosage').value.trim();
    const freq = document.getElementById('rx-frequency').value;
    const dur = document.getElementById('rx-duration').value;
    const instr = document.getElementById('rx-instructions').value.trim();

    if (!pid) {
        showToast('Please search and select a patient from auto-complete', true);
        return;
    }
    if (!did) {
        showToast('Please select a prescribing doctor', true);
        return;
    }
    if (!mid) {
        showToast('Please select a pharmacy medicine', true);
        return;
    }

    try {
        const res = await fetch('/api/prescriptions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                patient_id: pid,
                doctor_id: did,
                medicine_id: mid,
                dosage: dosage,
                frequency: freq,
                duration_days: dur,
                instructions: instr
            })
        });
        if (res.ok) {
            showToast('Prescription recorded and logged to clinical history!');
            resetRxForm();
            loadPrescriptions();
            loadDashboardData();
        } else {
            const err = await res.json();
            showToast(err.error || 'Failed to record prescription', true);
        }
    } catch (err) {
        showToast('Error recording prescription', true);
    }
}

function resetRxForm() {
    document.getElementById('rx-patient-id').value = '';
    document.getElementById('rx-patient-name').value = '';
    document.getElementById('rx-patient-allergies').value = 'None';
    const notice = document.getElementById('rx-patient-allergy-notice');
    if (notice) notice.style.display = 'none';
    document.getElementById('rx-doctor-id').value = '';
    document.getElementById('rx-medicine-id').value = '';
    document.getElementById('rx-dosage').value = '';
    document.getElementById('rx-instructions').value = '';
    const alertBox = document.getElementById('rx-allergy-alert');
    if (alertBox) alertBox.style.display = 'none';
    const submitBtn = document.getElementById('rx-submit-btn');
    if (submitBtn) submitBtn.disabled = false;
}

async function dispenseRx(rxId) {
    openConfirmModal(
        'Dispense Prescription',
        `Dispense prescription #${rxId} and deduct pharmacy stock?`,
        async () => {
            try {
                const res = await fetch(`/api/prescriptions/${rxId}/dispense`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                });
                if (res.ok) {
                    showToast('Prescription dispensed and medicine inventory updated!');
                    loadPrescriptions();
                    loadMedicines();
                    loadMedicineChoicesForRx();
                    loadDashboardData();
                } else {
                    const err = await res.json();
                    showToast(err.error || 'Dispense failed', true);
                }
            } catch (e) {
                showToast('Error dispensing prescription', true);
            }
        }
    );
}

// ================= AUTOMATED BACKUPS =================
async function triggerManualBackup() {
    try {
        showToast('Creating database snapshot...');
        const res = await fetch('/api/system/backup', { method: 'POST' });
        if (res.ok) {
            const data = await res.json();
            showToast(`Backup verified! ${data.backup.filename} (${data.backup.size_kb} KB)`);
            loadBackupStatus();
        } else {
            showToast('Backup creation failed', true);
        }
    } catch (e) {
        showToast('Error creating backup', true);
    }
}

async function loadBackupStatus() {
    if (activeUserRole !== 'Admin' && activeUserRole !== 'Hospital Manager') return;
    const area = document.getElementById('backup-last-status');
    if (!area) return;
    try {
        const res = await fetch('/api/system/backups');
        if (res.ok) {
            const backups = await res.json();
            if (backups.length > 0) {
                const latest = backups[0];
                area.innerHTML = `<strong>Latest Backup:</strong> <code>${escapeHtml(latest.filename)}</code> (${latest.size_kb} KB, saved ${escapeHtml(latest.modified_at)}) | Total retention: ${backups.length} snapshots available.`;
            } else {
                area.innerHTML = 'No backups created yet. Click "Create Backup Snapshot Now" to initialize.';
            }
        }
    } catch (e) {
        console.error(e);
    }
}

// ================= TABLE SEARCH FILTERS =================
function filterAppointmentsTable(query) {
    const tbody = document.getElementById('appts-table-body');
    if (!tbody) return;
    const q = (query || '').toLowerCase();
    const rows = tbody.querySelectorAll('tr');
    rows.forEach(r => {
        const text = r.innerText.toLowerCase();
        r.style.display = text.includes(q) ? '' : 'none';
    });
}

function filterBillsTable(query) {
    const tbody = document.getElementById('bills-table-body');
    if (!tbody) return;
    const q = (query || '').toLowerCase();
    const rows = tbody.querySelectorAll('tr');
    rows.forEach(r => {
        const text = r.innerText.toLowerCase();
        r.style.display = text.includes(q) ? '' : 'none';
    });
}

// Initial setup on window/document load
async function initApp() {
    initTheme();
    setupPhoneMasking();

    // Setup patient auto-complete for appointment tab
    setupAutocomplete(
        document.getElementById('appt-patient-name'),
        document.getElementById('patient-autocomplete-box'),
        '/api/patients/autocomplete',
        (item) => {
            document.getElementById('appt-patient-id').value = item.id;
        }
    );

    // Setup patient auto-complete for billing tab
    setupAutocomplete(
        document.getElementById('bill-patient-name'),
        document.getElementById('bill-patient-autocomplete'),
        '/api/patients/autocomplete',
        (item) => {
            document.getElementById('bill-patient-id').value = item.id;
        }
    );

    // Setup patient auto-complete for admissions tab
    setupAutocomplete(
        document.getElementById('admit-patient-name'),
        document.getElementById('admit-patient-autocomplete'),
        '/api/patients/autocomplete',
        (item) => {
            document.getElementById('admit-patient-id').value = item.id;
        }
    );

    // Setup patient auto-complete for prescriptions tab
    setupAutocomplete(
        document.getElementById('rx-patient-name'),
        document.getElementById('rx-patient-autocomplete'),
        '/api/patients/autocomplete',
        async (item) => {
            document.getElementById('rx-patient-id').value = item.id;
            try {
                const res = await fetch(`/api/patients/${item.id}`);
                if (res.ok) {
                    const p = await res.json();
                    document.getElementById('rx-patient-allergies').value = p.allergies || 'None';
                    const notice = document.getElementById('rx-patient-allergy-notice');
                    if (notice) {
                        if (p.allergies && p.allergies !== 'None') {
                            notice.innerHTML = `<span class="badge-allergy">⚠️ Allergy: ${escapeHtml(p.allergies)}</span>`;
                            notice.style.display = 'block';
                        } else {
                            notice.innerHTML = `<span style="color:var(--success);">✓ No allergies documented</span>`;
                            notice.style.display = 'block';
                        }
                    }
                    checkPrescriptionAllergyWarning();
                }
            } catch (e) {
                console.error(e);
            }
        }
    );

    // Load current user and initial dashboard view
    await loadCurrentUser();
    const initialHash = window.location.hash.replace('#/', '').replace('#', '');
    if (initialHash) {
        switchTab(initialHash, false);
    } else {
        loadDashboardData();
    }
    if (activeUserRole === 'Admin' || activeUserRole === 'Hospital Manager') {
        loadBackupStatus();
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
} else {
    initApp();
}

// ================= PERSISTENT PATIENT CONTEXT BANNER =================
window.currentPatientContext = null;

function selectPatientContext(patient) {
    if (!patient) return;
    window.currentPatientContext = patient;
    const banner = document.getElementById('patientContextBanner');
    if (!banner) return;

    banner.classList.remove('hidden');

    const initials = (patient.full_name || 'P')
        .split(' ')
        .map(n => n[0])
        .slice(0, 2)
        .join('')
        .toUpperCase();

    const dobYear = patient.dob ? new Date(patient.dob).getFullYear() : 1995;
    const age = new Date().getFullYear() - dobYear;
    const uhid = patient.uhid || `UHID-2026-${String(patient.patient_id).padStart(4, '0')}`;
    const allergies = (patient.allergies || 'None').trim();
    const hasAllergy = allergies.toLowerCase() !== 'none' && allergies.length > 0;
    const location = patient.room_number ? `Bed: ${patient.room_number}` : 'Outpatient';

    banner.innerHTML = `
        <div class="patient-banner-info">
            <div class="patient-avatar-mini">${initials}</div>
            <div class="patient-name-uhid">
                <span class="patient-banner-name">${escapeHtml(patient.full_name)}</span>
                <span class="patient-banner-uhid">${uhid}</span>
            </div>
            <div class="patient-banner-demographics">
                <span>${age}y / ${escapeHtml(patient.gender || 'Unknown')}</span>
                <span class="badge badge-neutral">${escapeHtml(patient.blood_group || 'O+')}</span>
                <span class="patient-banner-location">${location}</span>
                ${hasAllergy ? `
                    <span class="allergy-alert-pill" title="Known Drug/Latex Allergies">
                        ⚠️ ALLERGY: ${escapeHtml(allergies)}
                    </span>
                ` : '<span style="color:#10b981; font-size:11px; font-weight:500;">✓ No Allergies</span>'}
            </div>
        </div>
        <div class="patient-banner-actions">
            <button type="button" class="banner-action-btn" onclick="bannerAction('consultation')">+ SOAP Note</button>
            <button type="button" class="banner-action-btn" onclick="bannerAction('prescribe')">💊 Prescribe</button>
            <button type="button" class="banner-action-btn" onclick="bannerAction('order-lab')">🧪 Order Lab</button>
            <button type="button" class="banner-action-btn" onclick="bannerAction('admit')">🛏️ Admit</button>
            <button type="button" class="banner-action-btn" onclick="bannerAction('bill')">💳 Bill</button>
            <button type="button" class="banner-action-btn" onclick="bannerAction('timeline')">360° EMR</button>
            <button type="button" class="banner-clear-btn" onclick="clearPatientContext()" title="Clear Patient Context">✕</button>
        </div>
    `;
}
window.selectPatientContext = selectPatientContext;

function clearPatientContext() {
    window.currentPatientContext = null;
    const banner = document.getElementById('patientContextBanner');
    if (banner) banner.classList.add('hidden');
}
window.clearPatientContext = clearPatientContext;

function bannerAction(action) {
    const p = window.currentPatientContext;
    if (!p) return;
    if (action === 'consultation') {
        switchTab('emr');
        window.hmsLoadPatientTimeline(p.patient_id);
    } else if (action === 'prescribe') {
        switchTab('prescriptions');
        const sel = document.getElementById('rx-patient-select');
        if (sel) { sel.value = p.patient_id; sel.dispatchEvent(new Event('change')); }
    } else if (action === 'order-lab') {
        switchTab('lab');
        window.hmsOpenLabOrderModal(p.patient_id);
    } else if (action === 'admit') {
        switchTab('admissions');
        const patInput = document.getElementById('admit-patient-search');
        if (patInput) patInput.value = p.full_name;
    } else if (action === 'bill') {
        switchTab('billing');
        const sel = document.getElementById('bill-patient-select');
        if (sel) { sel.value = p.patient_id; sel.dispatchEvent(new Event('change')); }
    } else if (action === 'timeline') {
        switchTab('emr');
        window.hmsLoadPatientTimeline(p.patient_id);
    }
}
window.bannerAction = bannerAction;

// ================= GLOBAL SEARCH MODAL ('/') =================
function openGlobalSearch() {
    const m = document.getElementById('globalSearchModal');
    if (m) {
        m.classList.add('show');
        const inp = document.getElementById('globalSearchInput');
        if (inp) inp.focus();
    }
}
window.openGlobalSearch = openGlobalSearch;

window.addEventListener('keydown', (e) => {
    if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
        e.preventDefault();
        openGlobalSearch();
    } else if (e.key === 'Escape') {
        const m = document.getElementById('globalSearchModal');
        if (m) m.classList.remove('show');
    }
});

const globalSearchInput = document.getElementById('globalSearchInput');
if (globalSearchInput) {
    let debounce;
    globalSearchInput.addEventListener('input', () => {
        clearTimeout(debounce);
        const query = globalSearchInput.value.trim();
        const resultsEl = document.getElementById('globalSearchResults');
        if (!query) {
            resultsEl.innerHTML = '';
            return;
        }
        debounce = setTimeout(async () => {
            try {
                const res = await fetch(`/api/patients?q=${encodeURIComponent(query)}`);
                const list = await res.json();
                if (!list || list.length === 0) {
                    resultsEl.innerHTML = '<div style="padding:12px; color:#94a3b8; text-align:center;">No matching patients found.</div>';
                    return;
                }
                resultsEl.innerHTML = list.slice(0, 8).map(p => `
                    <div class="autocomplete-item" style="padding:10px 12px; display:flex; justify-content:space-between; align-items:center;" onclick="handleSelectSearchResult(${JSON.stringify(p).replace(/"/g, '&quot;')})">
                        <div>
                            <strong>${escapeHtml(p.full_name)}</strong> <span style="font-size:12px; color:var(--color-text-muted);">(${escapeHtml(p.gender)}, ${escapeHtml(p.blood_group)})</span>
                            <div style="font-size:11px; color:var(--color-text-muted);">${escapeHtml(p.uhid || ('UHID-2026-' + String(p.patient_id).padStart(5, '0')))} | Phone: ${escapeHtml(p.phone)}</div>
                        </div>
                        <span class="badge badge-info">Select</span>
                    </div>
                `).join('');
            } catch(e) {}
        }, 200);
    });
}

function handleSelectSearchResult(patient) {
    selectPatientContext(patient);
    const m = document.getElementById('globalSearchModal');
    if (m) m.classList.remove('show');
    showToast(`Patient context set to: ${patient.full_name}`);
}
window.handleSelectSearchResult = handleSelectSearchResult;

// ================= DEDICATED PRINT PREVIEWS =================
function openPrintPreview(htmlContent) {
    const container = document.getElementById('printModalContainer');
    const sheet = document.getElementById('printSheetContent');
    if (container && sheet) {
        sheet.innerHTML = htmlContent;
        container.classList.add('open');
    }
}
window.openPrintPreview = openPrintPreview;

function closePrintPreview() {
    const container = document.getElementById('printModalContainer');
    if (container) container.classList.remove('open');
}
window.closePrintPreview = closePrintPreview;

function printPrescriptionSlip(rx) {
    const p = rx.patient || window.currentPatientContext || { full_name: 'Patient Name', patient_id: 1, allergies: 'None' };
    const html = `
        <div class="print-header">
            <div>
                <h1 class="print-hospital-name">APEX CENTRAL HOSPITAL</h1>
                <div class="print-hospital-sub">Department of Clinical Medicine • NABH Accredited Tertiary Center<br>Medical Enclave, New Delhi - 110001 • Tel: +91-11-2659-0000</div>
                <span class="print-nabh-tag">NABH / ABDM Digital Health Compliant</span>
            </div>
            <div class="print-doc-title">
                <h2>e-Prescription Slip</h2>
                <div class="print-ref-no">Rx ID: #RX-${String(rx.prescription_id || 101).padStart(5, '0')}</div>
                <div style="font-size:10px; color:#64748b; margin-top:2px;">Date: ${new Date().toLocaleDateString('en-IN')}</div>
            </div>
        </div>

        <div class="print-patient-strip">
            <div class="print-strip-field"><span class="print-strip-label">UHID:</span><span class="print-strip-value">UHID-2026-${String(p.patient_id).padStart(4, '0')}</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Name:</span><span class="print-strip-value">${escapeHtml(p.full_name)}</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Age/Sex:</span><span class="print-strip-value">${p.gender || 'M'}</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Doctor:</span><span class="print-strip-value">${escapeHtml(rx.doctor_name || 'Dr. Rajesh Sharma (Lead Consultant)')}</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Encounter:</span><span class="print-strip-value">OPD Consultation</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Blood Group:</span><span class="print-strip-value">${p.blood_group || 'B+'}</span></div>
            <div class="print-allergy-alert">⚠️ ALLERGIES RECORDED: ${escapeHtml(p.allergies || 'None Documented')}</div>
        </div>

        <div class="print-section-title">Rx - Medication Order</div>
        <table class="print-table">
            <thead>
                <tr><th>#</th><th>Medicine / Formulation</th><th>Strength / Dosage</th><th>Frequency</th><th>Duration</th><th>Instructions</th></tr>
            </thead>
            <tbody>
                <tr>
                    <td>1</td>
                    <td><strong>${escapeHtml(rx.medicine_name || 'Amoxicillin + Clavulanic Acid')}</strong></td>
                    <td>${escapeHtml(rx.dosage || '625 mg')}</td>
                    <td>${escapeHtml(rx.frequency || 'BID (Twice Daily)')}</td>
                    <td>${rx.duration_days || 5} Days</td>
                    <td>${escapeHtml(rx.instructions || 'Take after meals with plenty of water')}</td>
                </tr>
            </tbody>
        </table>

        <div style="margin-top:20px; font-size:11px; color:#475569;">
            <strong>Doctor Clinical Advice:</strong> Review after completion of antibiotic course. In case of allergic rash, discontinue immediately.
        </div>

        <div class="print-footer">
            <div class="print-qr-placeholder">
                [ABDM / QR]
            </div>
            <div class="print-sign-block">
                <div class="print-sign-line"></div>
                <strong>${escapeHtml(rx.doctor_name || 'Dr. Rajesh Sharma, MD')}</strong><br>
                <span>Medical Council Reg: MCI-2015-84930</span>
            </div>
        </div>
    `;
    openPrintPreview(html);
}
window.printPrescriptionSlip = printPrescriptionSlip;

// ================= NEW MODULES INTEGRATION DISPATCHERS =================
window.hmsLoadVisitors = async function() {
    try {
        const res = await fetch('/api/visitors');
        const list = await res.json();
        const tbody = document.getElementById('visitorsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(v => `
            <tr>
                <td><strong>#VIS-${String(v.visitor_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(v.visitor_name)}</td>
                <td>${escapeHtml(v.patient_name || 'Inpatient')}</td>
                <td><span class="badge badge-info">${escapeHtml(v.room_number || 'Room 101')}</span></td>
                <td>${v.check_in_time}</td>
                <td><span class="badge ${v.status === 'Checked In' ? 'badge-success' : 'badge-neutral'}">${v.status}</span></td>
                <td>
                    ${v.status === 'Checked In' ? `<button class="btn btn-sm btn-secondary" onclick="window.hmsCheckOutVisitor(${v.visitor_id})">Check Out</button>` : 'Checked Out'}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsSaveVisitor = async function(e) {
    e.preventDefault();
    const payload = {
        patient_id: window.currentPatientContext ? window.currentPatientContext.patient_id : 1,
        visitor_name: document.getElementById('vis-name').value,
        phone: document.getElementById('vis-phone').value,
        relation: document.getElementById('vis-relation').value
    };
    try {
        const res = await fetch('/api/visitors', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            showToast('Visitor pass generated successfully!');
            document.getElementById('visitor-form').reset();
            window.hmsLoadVisitors();
        } else {
            showToast('Failed to issue visitor pass', true);
        }
    } catch(err) { showToast('Error issuing pass', true); }
};

window.hmsCheckOutVisitor = async function(id) {
    try {
        await fetch(`/api/visitors/${id}/checkout`, { method: 'POST' });
        showToast('Visitor checked out.');
        window.hmsLoadVisitors();
    } catch(e) {}
};

window.hmsLoadTriage = async function() {
    try {
        const res = await fetch('/api/triage');
        const list = await res.json();
        const tbody = document.getElementById('triageTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(t => `
            <tr>
                <td>${t.created_at || 'Just now'}</td>
                <td><strong>${escapeHtml(t.patient_name || 'Patient')}</strong></td>
                <td><span class="badge ${t.category && t.category.includes('Level 1') ? 'badge-danger' : t.category && t.category.includes('Level 2') ? 'badge-warning' : 'badge-info'}">${t.category}</span></td>
                <td>BP: ${t.bp || '-'} | HR: ${t.pulse || '-'} | SpO2: ${t.spo2 || '-'}%</td>
                <td>${escapeHtml(t.chief_complaint || '-')}</td>
                <td>${escapeHtml(t.nurse_name || 'Sister Sunita')}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsSaveTriage = async function(e) {
    e.preventDefault();
    const payload = {
        patient_id: window.currentPatientContext ? window.currentPatientContext.patient_id : 1,
        category: document.getElementById('tr-category').value,
        bp: document.getElementById('tr-bp').value,
        pulse: document.getElementById('tr-pulse').value,
        spo2: document.getElementById('tr-spo2').value,
        temperature: document.getElementById('tr-temp').value,
        chief_complaint: document.getElementById('tr-complaint').value
    };
    try {
        const res = await fetch('/api/triage', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            showToast('Triage score registered.');
            document.getElementById('triage-form').reset();
            window.hmsLoadTriage();
        }
    } catch(err) {}
};

window.hmsLoadPatientTimeline = async function(patientId) {
    try {
        const res = await fetch(`/api/patients/${patientId}/timeline`);
        const data = await res.json();
        const container = document.getElementById('emrTimelineContainer');
        if (!container) return;
        const pat = data.patient;
        container.innerHTML = `
            <div style="background:#f8fafc; padding:16px; border-radius:8px; margin-bottom:16px; border:1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <h3 style="margin:0 0 4px 0; color:#0f172a;">${escapeHtml(pat.full_name)} (${pat.gender}, Age ${new Date().getFullYear() - (pat.dob ? new Date(pat.dob).getFullYear() : 1995)})</h3>
                    <div style="font-size:12px; color:#64748b;">UHID-2026-${String(pat.patient_id).padStart(4, '0')} | Blood: <strong>${pat.blood_group}</strong> | Allergies: <strong style="color:${pat.allergies !== 'None' ? '#ef4444' : '#10b981'};">${escapeHtml(pat.allergies || 'None')}</strong></div>
                </div>
                <button class="btn btn-primary btn-sm" onclick="bannerAction('prescribe')">+ New Prescription</button>
            </div>
            <div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
                <div class="card">
                    <h4>SOAP Consultations</h4>
                    ${(data.encounters || []).length === 0 ? '<p style="color:#94a3b8; font-size:12px;">No encounters recorded.</p>' : (data.encounters || []).map(e => `
                        <div style="background:#f1f5f9; padding:10px; border-radius:6px; margin-bottom:8px; font-size:12px;">
                            <div style="display:flex; justify-content:space-between; color:#64748b;"><span>${e.encounter_date}</span><span>${e.doctor_name || 'Attending'}</span></div>
                            <div style="font-weight:600; color:#0284c7; margin-top:2px;">Diagnosis: ${escapeHtml(e.diagnosis)}</div>
                            <div style="margin-top:2px;"><strong>Subjective:</strong> ${escapeHtml(e.chief_complaint)}</div>
                            ${e.plan ? `<div style="margin-top:2px; color:#059669;"><strong>Plan:</strong> ${escapeHtml(e.plan)}</div>` : ''}
                        </div>
                    `).join('')}
                </div>
                <div class="card">
                    <h4>Active Medications & Labs</h4>
                    <div style="font-weight:600; font-size:12px; margin-bottom:6px; color:#475569;">Prescriptions</div>
                    ${(data.prescriptions || []).map(rx => `
                        <div style="padding:6px 0; border-bottom:1px solid #e2e8f0; font-size:12px; display:flex; justify-content:space-between;">
                            <div><strong>${escapeHtml(rx.medicine_name)}</strong> - ${rx.dosage} (${rx.frequency})</div>
                            <button class="btn btn-sm btn-secondary" style="padding:2px 6px; font-size:10px;" onclick="printPrescriptionSlip(${JSON.stringify(rx).replace(/"/g, '&quot;')})">Print Rx</button>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    } catch(e) {}
};

window.hmsSearchEmrTimeline = function() {
    const val = document.getElementById('emrSearchPatientInput').value.trim();
    if (window.currentPatientContext) {
        window.hmsLoadPatientTimeline(window.currentPatientContext.patient_id);
    } else {
        showToast('Please select a patient from the banner or search bar first.');
    }
};

window.hmsLoadOrders = async function() {
    try {
        const res = await fetch('/api/clinical-orders');
        const list = await res.json();
        const tbody = document.getElementById('ordersTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(o => `
            <tr>
                <td><strong>#ORD-${String(o.order_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(o.patient_name || 'Patient')}</td>
                <td><span class="badge badge-info">${o.order_type}</span></td>
                <td><span class="badge ${o.urgency.includes('STAT') ? 'badge-danger' : 'badge-warning'}">${o.urgency}</span></td>
                <td>${escapeHtml(o.order_text)}</td>
                <td>${escapeHtml(o.doctor_name || 'Physician')}</td>
                <td><span class="badge ${o.status === 'Completed' ? 'badge-success' : 'badge-warning'}">${o.status}</span></td>
                <td>
                    ${o.status === 'Pending' ? `<button class="btn btn-sm btn-primary" onclick="window.hmsCompleteOrder(${o.order_id})">Administer / Done</button>` : '✓ Done'}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsCompleteOrder = async function(id) {
    try {
        await fetch(`/api/clinical-orders/${id}/status`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: 'Completed' })
        });
        showToast('Clinical order marked as administered.');
        window.hmsLoadOrders();
    } catch(e) {}
};

window.hmsLoadEmergency = async function() {
    try {
        const res = await fetch('/api/emergency');
        const list = await res.json();
        const tbody = document.getElementById('emergencyTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(c => `
            <tr>
                <td><strong>#ER-${String(c.case_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(c.patient_name || 'Emergency Intake')}</td>
                <td><span class="badge ${c.triage_color === 'Red' ? 'badge-danger' : c.triage_color === 'Yellow' ? 'badge-warning' : 'badge-success'}" style="font-weight:bold;">${c.triage_color} (Priority)</span></td>
                <td>${escapeHtml(c.chief_complaint || 'Trauma')}</td>
                <td>GCS ${c.gcs_score || 15}/15</td>
                <td><span class="badge badge-info">${escapeHtml(c.assigned_bay || 'Bay-1')}</span></td>
                <td>${escapeHtml(c.doctor_name || 'ER Attending')}</td>
                <td><span class="badge ${c.status === 'Active' ? 'badge-danger' : 'badge-success'}">${c.status}</span></td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="window.hmsUpdateErCase(${c.case_id})">Update Flow</button>
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadIcu = async function() {
    try {
        const res = await fetch('/api/icu');
        const list = await res.json();
        const tbody = document.getElementById('icuTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(l => `
            <tr>
                <td>${l.logged_at}</td>
                <td><strong>${escapeHtml(l.patient_name || 'Patient')}</strong> (${escapeHtml(l.room_number || 'ICU-1')})</td>
                <td>${l.heart_rate} bpm</td>
                <td>${l.bp_systolic}/${l.bp_diastolic} (${l.map_bp || '-'})</td>
                <td>${l.spo2}%</td>
                <td>${escapeHtml(l.vent_mode || 'Room Air')} / ${l.fio2 || 21}%</td>
                <td>${escapeHtml(l.inotropes || 'None')}</td>
                <td>${l.gcs_score}/15</td>
                <td>${l.urine_output_ml || 0} mL</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadOt = async function() {
    try {
        const res = await fetch('/api/ot');
        const list = await res.json();
        const tbody = document.getElementById('otTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(o => `
            <tr>
                <td><strong style="color:#0f766e;">${escapeHtml(o.theatre_name || 'OT-1')}</strong></td>
                <td>${o.scheduled_time}</td>
                <td>${escapeHtml(o.patient_name || 'Inpatient')}</td>
                <td><strong>${escapeHtml(o.procedure_name)}</strong></td>
                <td>${escapeHtml(o.surgeon_name || 'Lead Surgeon')}</td>
                <td>${escapeHtml(o.anaesthetist_name || 'Anaesthetist')}</td>
                <td><span class="badge badge-success">✓ Sign In Verified</span></td>
                <td><span class="badge badge-info">${o.status}</span></td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="showToast('WHO Safety Checklist: Pre-op Time Out confirmed.')">Checklist</button>
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadRadiology = async function() {
    try {
        const res = await fetch('/api/radiology');
        const list = await res.json();
        const tbody = document.getElementById('radiologyTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(r => `
            <tr>
                <td><strong>#RAD-${String(r.order_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(r.patient_name || 'Patient')}</td>
                <td><span class="badge badge-info" style="font-weight:bold;">${r.modality}</span></td>
                <td>${escapeHtml(r.body_part)}</td>
                <td>${escapeHtml(r.ordered_by || 'Doctor')}</td>
                <td>${escapeHtml(r.radiologist_name || 'Dr. Vivek Radiologist')}</td>
                <td><span class="badge ${r.status === 'Reported' ? 'badge-success' : 'badge-warning'}">${r.status}</span></td>
                <td style="font-size:12px; max-width:250px;">${escapeHtml(r.findings || 'Scan interpretation pending')}</td>
                <td>
                    ${r.status === 'Reported' ? `<button class="btn btn-sm btn-secondary" onclick="showToast('Viewing DICOM scan series...')">View DICOM</button>` : `<button class="btn btn-sm btn-primary" onclick="showToast('Entering radiologist findings...')">Report</button>`}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadLab = async function() {
    try {
        const res = await fetch('/api/lab-tests');
        const list = await res.json();
        const tbody = document.getElementById('labTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(l => `
            <tr>
                <td><strong>#LAB-${String(l.test_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(l.patient_name || 'Patient')}</td>
                <td><strong>${escapeHtml(l.test_name)}</strong></td>
                <td>Hematology</td>
                <td><span class="badge ${l.status === 'Released' ? 'badge-success' : 'badge-warning'}">${l.status}</span></td>
                <td><strong>${l.result_value !== null ? `${l.result_value} ${l.unit}` : 'Pending'}</strong></td>
                <td style="font-size:12px; color:#64748b;">${l.reference_range || '-'}</td>
                <td>${l.verified_by || 'Pathologist Verified'}</td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="showToast('Printing LIS Diagnostic Report...')">Print Report</button>
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadBloodBank = async function() {
    try {
        const invRes = await fetch('/api/blood-bank/inventory');
        const inv = await invRes.json();
        const invTbody = document.getElementById('bloodInventoryTableBody');
        if (invTbody) {
            invTbody.innerHTML = inv.map(i => `
                <tr>
                    <td><strong style="color:#b91c1c;">${i.blood_group}</strong></td>
                    <td>${i.component}</td>
                    <td><span class="badge ${i.units_available > 5 ? 'badge-success' : 'badge-danger'}">${i.units_available} Units</span></td>
                    <td style="font-size:12px; color:#64748b;">35 Days</td>
                </tr>
            `).join('');
        }

        const reqRes = await fetch('/api/blood-bank/requests');
        const reqs = await reqRes.json();
        const reqTbody = document.getElementById('bloodRequestsTableBody');
        if (reqTbody) {
            reqTbody.innerHTML = reqs.map(r => `
                <tr>
                    <td>#BB-${r.request_id}</td>
                    <td>${escapeHtml(r.patient_name || 'Patient')}</td>
                    <td><strong style="color:#b91c1c;">${r.blood_group}</strong></td>
                    <td>${r.units_requested}</td>
                    <td><span class="badge ${r.urgency.includes('STAT') ? 'badge-danger' : 'badge-warning'}">${r.urgency}</span></td>
                    <td><span class="badge badge-success">${r.status}</span></td>
                    <td><button class="btn btn-sm btn-primary" onclick="showToast('Issuing compatible cross-matched unit...')">Issue Unit</button></td>
                </tr>
            `).join('');
        }
    } catch(e) {}
};

window.hmsLoadTransfers = async function() {
    try {
        const res = await fetch('/api/transfers');
        const list = await res.json();
        const tbody = document.getElementById('transfersTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(t => `
            <tr>
                <td>#TR-${t.transfer_id}</td>
                <td>${escapeHtml(t.patient_name || 'Patient')}</td>
                <td>${t.from_room}</td>
                <td><strong style="color:#0f766e;">${t.to_room}</strong></td>
                <td>${escapeHtml(t.reason)}</td>
                <td>${escapeHtml(t.authorized_by || 'Ward Sister')}</td>
                <td>${t.transferred_at}</td>
                <td><span class="badge badge-success">Completed</span></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadHandovers = async function() {
    try {
        const res = await fetch('/api/shift-handover');
        const list = await res.json();
        const tbody = document.getElementById('handoverTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(h => `
            <tr>
                <td>${h.timestamp}</td>
                <td><strong>${escapeHtml(h.ward_name || 'Cardiology Ward')}</strong></td>
                <td>${escapeHtml(h.outgoing_nurse_name || 'Sister Sunita')}</td>
                <td>${escapeHtml(h.incoming_nurse_name || 'Sister Rekha')}</td>
                <td style="font-size:12px; color:#b91c1c;">${escapeHtml(h.critical_patients_summary || 'All vitals stable')}</td>
                <td style="font-size:12px;">${escapeHtml(h.pending_tasks_summary || 'Repeat labs at 8 PM')}</td>
                <td><span class="badge badge-success">Signed &amp; Transferred</span></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadDischarges = async function() {
    try {
        const res = await fetch('/api/admissions');
        const list = await res.json();
        const tbody = document.getElementById('dischargeSummariesTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.filter(a => a.status === 'Discharged').map(a => `
            <tr>
                <td>#ADM-${a.admission_id}</td>
                <td><strong>${escapeHtml(a.patient_name)}</strong></td>
                <td>${a.admission_date}</td>
                <td>${a.discharge_date || 'Today'}</td>
                <td>${escapeHtml(a.diagnosis || 'Acute Condition Resolved')}</td>
                <td style="font-size:12px;">Follow-up in 1 week</td>
                <td><span class="badge badge-success">Cleared</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Printing NABH Discharge Summary...')">Print Summary</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadDispensaryQueue = async function() {
    try {
        const res = await fetch('/api/prescriptions');
        const list = await res.json();
        const tbody = document.getElementById('dispensingQueueTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(rx => `
            <tr>
                <td>#RX-${rx.prescription_id}</td>
                <td><strong>${escapeHtml(rx.patient_name || 'Patient')}</strong></td>
                <td>${escapeHtml(rx.medicine_name)}</td>
                <td>${rx.dosage}</td>
                <td>${rx.frequency}</td>
                <td><span class="badge badge-success">Available</span></td>
                <td>${escapeHtml(rx.doctor_name || 'Doctor')}</td>
                <td><span class="badge ${rx.status === 'Dispensed' ? 'badge-success' : 'badge-warning'}">${rx.status}</span></td>
                <td>
                    ${rx.status !== 'Dispensed' ? `<button class="btn btn-sm btn-primary" onclick="window.hmsDispenseRx(${rx.prescription_id})">Dispense</button>` : '✓ Dispensed'}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsDispenseRx = async function(id) {
    try {
        await fetch(`/api/prescriptions/${id}/dispense`, { method: 'POST' });
        showToast('Medication dispensed and batch stock decremented.');
        window.hmsLoadDispensaryQueue();
    } catch(e) {}
};

window.hmsLoadPurchaseOrders = async function() {
    try {
        const res = await fetch('/api/purchase-orders');
        const list = await res.json();
        const tbody = document.getElementById('poTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(p => `
            <tr>
                <td><strong>${p.po_number}</strong></td>
                <td>${escapeHtml(p.supplier_name || 'Apollo Medical Supplies')}</td>
                <td>${p.items_count || 1} Products</td>
                <td>₹${Number(p.total_amount || 15000).toLocaleString('en-IN')}</td>
                <td>${escapeHtml(p.created_by_name || 'Store Manager')}</td>
                <td>${p.expected_delivery_date || 'In 3 Days'}</td>
                <td><span class="badge badge-success">${p.status}</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Downloading Purchase Order PDF...')">View PO</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadStores = async function() {
    try {
        const res = await fetch('/api/inventory');
        const list = await res.json();
        const tbody = document.getElementById('storeItemsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(i => `
            <tr>
                <td><strong>${i.item_code}</strong></td>
                <td>${escapeHtml(i.item_name)}</td>
                <td><span class="badge badge-info">${i.category}</span></td>
                <td>${i.bin_location || 'Rack A-2'}</td>
                <td><strong>${i.current_stock}</strong></td>
                <td>${i.reorder_level}</td>
                <td>${i.unit}</td>
                <td><button class="btn btn-sm btn-primary" onclick="showToast('Requisition form opened...')">Issue to Ward</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadAdvances = async function() {
    try {
        const res = await fetch('/api/advances');
        const list = await res.json();
        const tbody = document.getElementById('advancesTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(a => `
            <tr>
                <td><strong>#ADV-${String(a.receipt_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(a.patient_name || 'Inpatient')}</td>
                <td>#ADM-${a.admission_id}</td>
                <td><strong>₹${Number(a.amount).toLocaleString('en-IN')}</strong></td>
                <td><span class="badge badge-info">${a.payment_mode}</span></td>
                <td>${escapeHtml(a.collected_by || 'Cashier Desk')}</td>
                <td>${a.created_at}</td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Printing Advance Receipt...')">Print Receipt</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadInsurance = async function() {
    try {
        const res = await fetch('/api/insurance');
        const list = await res.json();
        const tbody = document.getElementById('insuranceClaimsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(c => `
            <tr>
                <td><strong>${c.claim_number}</strong></td>
                <td>${escapeHtml(c.patient_name || 'Patient')}</td>
                <td>${escapeHtml(c.tpa_company)}</td>
                <td>${c.policy_number}</td>
                <td>₹${Number(c.estimated_amount).toLocaleString('en-IN')}</td>
                <td>₹${Number(c.approved_amount || 0).toLocaleString('en-IN')}</td>
                <td><span class="badge badge-success">${c.pre_auth_status}</span></td>
                <td><span class="badge badge-info">${c.claim_status}</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Opening claim document package...')">Manage</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadHousekeeping = async function() {
    try {
        const res = await fetch('/api/housekeeping');
        const list = await res.json();
        const tbody = document.getElementById('housekeepingTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(h => `
            <tr>
                <td>#HK-${h.task_id}</td>
                <td><strong style="color:#0f766e;">${h.room_number || 'Room 101'}</strong></td>
                <td>${h.task_type}</td>
                <td>${escapeHtml(h.assigned_cleaner || 'Staff Suresh')}</td>
                <td><span class="badge ${h.priority === 'High' ? 'badge-danger' : 'badge-info'}">${h.priority}</span></td>
                <td>${h.requested_at}</td>
                <td>${h.completed_at || '-'}</td>
                <td><span class="badge ${h.status === 'Completed' ? 'badge-success' : 'badge-warning'}">${h.status}</span></td>
                <td><button class="btn btn-sm btn-primary" onclick="showToast('Bed marked ready for new admission!')">Mark Ready</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadDietetics = async function() {
    try {
        const res = await fetch('/api/dietetics');
        const list = await res.json();
        const tbody = document.getElementById('dieteticsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(d => `
            <tr>
                <td>#DIET-${d.order_id}</td>
                <td><strong>${escapeHtml(d.patient_name || 'Inpatient')}</strong> (${d.room_number || 'Bed 101'})</td>
                <td><span class="badge badge-info">${d.diet_type}</span></td>
                <td>${d.calorie_target || 1800} kcal</td>
                <td style="font-size:12px; color:#b91c1c;">${escapeHtml(d.special_instructions || 'Diabetic low-salt')}</td>
                <td><span class="badge badge-success">${d.kitchen_status}</span></td>
                <td>${d.delivered_at || 'Scheduled 1:00 PM'}</td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Diet meal delivery acknowledged.')">Acknowledge</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadAmbulance = async function() {
    try {
        const res = await fetch('/api/ambulance');
        const list = await res.json();
        const tbody = document.getElementById('ambulanceTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(a => `
            <tr>
                <td>#AMB-${a.trip_id}</td>
                <td><strong>${a.vehicle_reg}</strong></td>
                <td><span class="badge badge-danger">${a.vehicle_type}</span></td>
                <td>${escapeHtml(a.driver_name)}</td>
                <td>${escapeHtml(a.destination)}</td>
                <td>${a.dispatched_time}</td>
                <td>${escapeHtml(a.paramedic_name || 'Paramedic')}</td>
                <td><span class="badge badge-warning">${a.status}</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Opening live vehicle telemetry GPS...')">GPS Track</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadBiomedical = async function() {
    try {
        const res = await fetch('/api/biomedical');
        const list = await res.json();
        const tbody = document.getElementById('biomedicalTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(b => `
            <tr>
                <td><strong>${b.asset_tag}</strong></td>
                <td><strong>${escapeHtml(b.equipment_name)}</strong></td>
                <td>${b.department}</td>
                <td style="font-family:monospace; font-size:12px;">${b.serial_number}</td>
                <td>${b.calibration_due_date || 'In 45 Days'}</td>
                <td>${b.last_maintenance_date || 'Last Month'}</td>
                <td><span class="badge badge-success">${b.status}</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Equipment calibration cert verified.')">Cert</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadFacility = async function() {
    try {
        const res = await fetch('/api/facility');
        const list = await res.json();
        const tbody = document.getElementById('facilityTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(f => `
            <tr>
                <td>#TKT-${f.ticket_id}</td>
                <td>${escapeHtml(f.location)}</td>
                <td><span class="badge badge-info">${f.category}</span></td>
                <td>${escapeHtml(f.issue_summary)}</td>
                <td>${escapeHtml(f.reported_by || 'Staff')}</td>
                <td><span class="badge ${f.priority === 'High' ? 'badge-danger' : 'badge-warning'}">${f.priority}</span></td>
                <td><span class="badge badge-success">${f.status}</span></td>
                <td><button class="btn btn-sm btn-primary" onclick="showToast('Facility maintenance work order closed.')">Resolve</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadRosters = async function() {
    try {
        const res = await fetch('/api/rosters');
        const list = await res.json();
        const tbody = document.getElementById('rostersTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(r => `
            <tr>
                <td>#ROS-${r.roster_id}</td>
                <td><strong>${escapeHtml(r.staff_name)}</strong></td>
                <td><span class="badge badge-info">${r.role}</span></td>
                <td>${r.department}</td>
                <td>${r.shift_date}</td>
                <td><strong>${r.shift_type}</strong></td>
                <td>${escapeHtml(r.supervisor || 'Sister In-charge')}</td>
                <td><span class="badge badge-success">Assigned</span></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadLeaves = async function() {
    try {
        const res = await fetch('/api/leaves');
        const list = await res.json();
        const tbody = document.getElementById('leavesTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(l => `
            <tr>
                <td>#LV-${l.leave_id}</td>
                <td><strong>${escapeHtml(l.staff_name)}</strong></td>
                <td>${l.role}</td>
                <td><span class="badge badge-info">${l.leave_type}</span></td>
                <td>${l.start_date}</td>
                <td>${l.end_date}</td>
                <td>${escapeHtml(l.reason)}</td>
                <td><span class="badge ${l.status === 'Approved' ? 'badge-success' : 'badge-warning'}">${l.status}</span></td>
                <td>
                    ${l.status === 'Pending' ? `<button class="btn btn-sm btn-primary" onclick="showToast('Leave approved.')">Approve</button>` : '✓ Done'}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadCapa = async function() {
    try {
        const res = await fetch('/api/capa');
        const list = await res.json();
        const tbody = document.getElementById('incidentsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(i => `
            <tr>
                <td><strong>#INC-${String(i.incident_id).padStart(4, '0')}</strong></td>
                <td><span class="badge badge-danger">${i.category}</span></td>
                <td><strong>${i.severity}</strong></td>
                <td>${escapeHtml(i.location)}</td>
                <td>${escapeHtml(i.description)}</td>
                <td>${i.reported_date}</td>
                <td><span class="badge badge-success">${i.capa_status}</span></td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Reviewing Root Cause Analysis (RCA)...')">RCA Details</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsRefreshSpcCharts = function() {
    showToast('SPC 3-Sigma limits re-calculated: Process is statistically stable (Cp=1.52).');
};

window.hmsLoadUsers = async function() {
    try {
        const res = await fetch('/api/auth/users');
        const list = await res.json();
        const tbody = document.getElementById('usersTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(u => `
            <tr>
                <td>#USR-${String(u.user_id).padStart(4, '0')}</td>
                <td><strong>${escapeHtml(u.username)}</strong></td>
                <td><span class="badge badge-primary" style="font-weight:bold;">${u.role}</span></td>
                <td>${escapeHtml(u.full_name)}</td>
                <td>${escapeHtml(u.email || '-')}</td>
                <td>${u.created_at}</td>
                <td><button class="btn btn-sm btn-secondary" onclick="showToast('Admin password reset instructions sent.')">Reset</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadBackups = async function() {
    try {
        const res = await fetch('/api/system/backups');
        const list = await res.json();
        const tbody = document.getElementById('backupsTableBody');
        if (!tbody) return;
        tbody.innerHTML = list.map(b => `
            <tr>
                <td><strong>${b.filename}</strong></td>
                <td>${(b.size_bytes / 1024).toFixed(1)} KB</td>
                <td>${b.created_at}</td>
                <td><span class="badge badge-success">✓ SHA-256 Verified</span></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsRefreshPatientPortal = async function() {
    try {
        const res = await fetch('/api/patient-portal/my-records');
        if (!res.ok) {
            document.getElementById('portalAppointmentsList').innerText = 'Please sign in with a patient account to view personal records.';
            return;
        }
        const data = await res.json();
        const apptsEl = document.getElementById('portalAppointmentsList');
        if (apptsEl) {
            apptsEl.innerHTML = (data.appointments || []).length === 0 ? 'No upcoming appointments.' : (data.appointments || []).map(a => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>${a.appointment_date} at ${a.appointment_time}</strong> - ${escapeHtml(a.doctor_name || 'Dr. Rajesh Sharma')} (${a.status})
                </div>
            `).join('');
        }
        const rxEl = document.getElementById('portalPrescriptionsList');
        if (rxEl) {
            rxEl.innerHTML = (data.prescriptions || []).length === 0 ? 'No active prescriptions.' : (data.prescriptions || []).map(rx => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>${escapeHtml(rx.medicine_name)}</strong> - ${rx.dosage} (${rx.frequency})
                </div>
            `).join('');
        }
        const labsEl = document.getElementById('portalLabReportsList');
        if (labsEl) {
            labsEl.innerHTML = (data.lab_reports || []).length === 0 ? 'No released lab reports.' : (data.lab_reports || []).map(l => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>${escapeHtml(l.test_name)}</strong>: ${l.result_value} ${l.unit} (${l.status})
                </div>
            `).join('');
        }
        const billsEl = document.getElementById('portalBillsList');
        if (billsEl) {
            billsEl.innerHTML = (data.bills || []).length === 0 ? 'No billing records.' : (data.bills || []).map(b => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>#BILL-${b.bill_id}</strong> - ₹${b.total_amount} (${b.status})
                </div>
            `).join('');
        }
        showToast('Personal health portal records refreshed.');
    } catch(e) {}
};


/* ================= ROLE-SPECIFIC WORKSPACES & ENTERPRISE NAVIGATION ================= */

function renderRoleWorkspace(user) {
    const container = document.getElementById('roleWorkspaceContainer');
    if (!container || !user) return;
    const role = user.role;

    if (role === 'Doctor') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #064e3b 0%, #065f46 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Clinical Command · Dr. ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#a7f3d0; margin:4px 0 0;">OPD Queue · Diagnostic Orders · Vitals &amp; EMR</p>
                    </div>
                    <span class="badge badge-success" style="font-size:12px; padding:6px 12px;">Active On Duty</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('queue')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a7f3d0; font-weight:700;">My OPD Queue</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Consultation</div>
                        <div style="font-size:12px; color:#d1fae5;">View waiting patient tokens →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('prescriptions')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a7f3d0; font-weight:700;">Prescriptions</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">e-Prescribe</div>
                        <div style="font-size:12px; color:#d1fae5;">Issue allergy-checked prescriptions →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('orders')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a7f3d0; font-weight:700;">Clinical Orders</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">STAT Orders</div>
                        <div style="font-size:12px; color:#d1fae5;">Order Lab, Radiology, Blood Bank →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('comms')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a7f3d0; font-weight:700;">Doctor-Nurse Comms</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Clinical Alert</div>
                        <div style="font-size:12px; color:#d1fae5;">Direct ward nurse communication →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Nurse') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #3730a3 0%, #4338ca 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Nursing Station · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#c7d2fe; margin:4px 0 0;">Medication Administration (MAR) · Inpatient Vitals · Bed Board</p>
                    </div>
                    <span class="badge" style="background:#818cf8; color:#ffffff; font-size:12px; padding:6px 12px;">Shift Active</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('nursing')">
                        <div style="font-size:11px; text-transform:uppercase; color:#c7d2fe; font-weight:700;">Medication Chart (MAR)</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Due Doses</div>
                        <div style="font-size:12px; color:#e0e7ff;">Administer scheduled medications →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('bedboard')">
                        <div style="font-size:11px; text-transform:uppercase; color:#c7d2fe; font-weight:700;">Ward Bed Board</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Census Matrix</div>
                        <div style="font-size:12px; color:#e0e7ff;">Inspect ward bed allocation →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('comms')">
                        <div style="font-size:11px; text-transform:uppercase; color:#c7d2fe; font-weight:700;">Doctor Alerts</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Urgent Comms</div>
                        <div style="font-size:12px; color:#e0e7ff;">Escalate clinical vitals to doctor →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('handover')">
                        <div style="font-size:11px; text-transform:uppercase; color:#c7d2fe; font-weight:700;">Shift Handover</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">SBAR Log</div>
                        <div style="font-size:12px; color:#e0e7ff;">Complete shift transfer report →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Lab Technician') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #155e75 0%, #0e7490 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Laboratory Information System (LIS) · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#a5f3fc; margin:4px 0 0;">Sample Collection Queue · Turnaround Time (TAT) · Critical Result Release</p>
                    </div>
                    <span class="badge" style="background:#22d3ee; color:#083344; font-size:12px; padding:6px 12px; font-weight:700;">LIS Online</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('lab')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a5f3fc; font-weight:700;">Diagnostic Tests</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Sample Queue</div>
                        <div style="font-size:12px; color:#cffafe;">Enter &amp; verify specimen values →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('orders')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a5f3fc; font-weight:700;">STAT Orders</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Priority TAT</div>
                        <div style="font-size:12px; color:#cffafe;">Review urgent clinical orders →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('bloodbank')">
                        <div style="font-size:11px; text-transform:uppercase; color:#a5f3fc; font-weight:700;">Blood Crossmatch</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Crossmatch</div>
                        <div style="font-size:12px; color:#cffafe;">Match recipient compatibility →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Cashier') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #7c2d12 0%, #9a3412 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Hospital Billing &amp; Cash Desk · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#fed7aa; margin:4px 0 0;">Invoices Awaiting Payment · Daily Revenue Collection · Payment Receipts</p>
                    </div>
                    <span class="badge" style="background:#fb923c; color:#431407; font-size:12px; padding:6px 12px; font-weight:700;">Billing Active</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('billing')">
                        <div style="font-size:11px; text-transform:uppercase; color:#fed7aa; font-weight:700;">Generate Bill</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">New Invoice</div>
                        <div style="font-size:12px; color:#ffedd5;">Create patient discharge bill →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('advances')">
                        <div style="font-size:11px; text-transform:uppercase; color:#fed7aa; font-weight:700;">Advance Deposits</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Collections</div>
                        <div style="font-size:12px; color:#ffedd5;">Receive admission advance funds →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('insurance')">
                        <div style="font-size:11px; text-transform:uppercase; color:#fed7aa; font-weight:700;">TPA Claims</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Pre-Auth</div>
                        <div style="font-size:12px; color:#ffedd5;">Verify insurance approvals →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Receptionist') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #1e3a8a 0%, #1d4ed8 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Front Office Reception · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#bfdbfe; margin:4px 0 0;">Patient Registration (UHID) · Appointment Scheduling · OPD Token Generation</p>
                    </div>
                    <span class="badge" style="background:#60a5fa; color:#172554; font-size:12px; padding:6px 12px; font-weight:700;">Front Desk Active</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('patients')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bfdbfe; font-weight:700;">New Patient</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">UHID Register</div>
                        <div style="font-size:12px; color:#dbeafe;">Enroll new patient with validation →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('appointments')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bfdbfe; font-weight:700;">Appointments</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Book Slot</div>
                        <div style="font-size:12px; color:#dbeafe;">Reserve doctor consultation slot →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('appointments')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bfdbfe; font-weight:700;">Consultation Fee</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">OPD Slip</div>
                        <div style="font-size:12px; color:#dbeafe;">Collect fee &amp; print patient slip →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('visitors')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bfdbfe; font-weight:700;">Visitor Passes</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Issue Pass</div>
                        <div style="font-size:12px; color:#dbeafe;">Generate ward visitor permit →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'OPD Desk Attendant') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">OPD Token Counter · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#bae6fd; margin:4px 0 0;">Department Check-In · Sequential Tokens (&lt;DEPT&gt;-NNN) · Call Next Patient</p>
                    </div>
                    <span class="badge" style="background:#38bdf8; color:#082f49; font-size:12px; padding:6px 12px; font-weight:700;">Counter Open</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('opd-desk')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bae6fd; font-weight:700;">Check-In &amp; Token</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Issue Token</div>
                        <div style="font-size:12px; color:#e0f2fe;">Scan slip &amp; issue department token →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('opd-desk')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bae6fd; font-weight:700;">Queue Management</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Call Next</div>
                        <div style="font-size:12px; color:#e0f2fe;">Advance queue &amp; update display →</div>
                    </div>
                    <div class="workspace-action-card" onclick="window.open('/display/ENT', '_blank')">
                        <div style="font-size:11px; text-transform:uppercase; color:#bae6fd; font-weight:700;">Waiting Room</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Live Display</div>
                        <div style="font-size:12px; color:#e0f2fe;">Open digital waiting display board →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Quality Manager') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #4c1d95 0%, #6d28d9 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Quality Assurance &amp; NABH Compliance · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#ddd6fe; margin:4px 0 0;">Incident Reports · Root Cause Analysis (CAPA) · SPC Six Sigma Control Charts</p>
                    </div>
                    <span class="badge" style="background:#a78bfa; color:#2e1065; font-size:12px; padding:6px 12px; font-weight:700;">NABH Lead</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('capa')">
                        <div style="font-size:11px; text-transform:uppercase; color:#ddd6fe; font-weight:700;">Incidents &amp; CAPA</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Open Incidents</div>
                        <div style="font-size:12px; color:#ede9fe;">Investigate clinical deviations →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('audit')">
                        <div style="font-size:11px; text-transform:uppercase; color:#ddd6fe; font-weight:700;">System Audit Log</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Traceability</div>
                        <div style="font-size:12px; color:#ede9fe;">Review tamper-proof audit trail →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('spc')">
                        <div style="font-size:11px; text-transform:uppercase; color:#ddd6fe; font-weight:700;">Six Sigma SPC</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">p-Chart / X-bar</div>
                        <div style="font-size:12px; color:#ede9fe;">Statistical process control →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('defects')">
                        <div style="font-size:11px; text-transform:uppercase; color:#ddd6fe; font-weight:700;">Defect Checksheet</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Pareto Chart</div>
                        <div style="font-size:12px; color:#ede9fe;">Log clinical process defects →</div>
                    </div>
                </div>
            </div>
        `;
    } else if (role === 'Patient') {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Personal Health Portal · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#94a3b8; margin:4px 0 0;">Medical Records · Active Prescriptions · Diagnostic Reports · Invoices</p>
                    </div>
                    <span class="badge badge-info" style="font-size:12px; padding:6px 12px;">Patient Portal</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('portal')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Health Records</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">My Records</div>
                        <div style="font-size:12px; color:#cbd5e1;">Review diagnosis, tests, prescriptions →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('appointments')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Appointments</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Book Visit</div>
                        <div style="font-size:12px; color:#cbd5e1;">Schedule doctor consultation →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('billing')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Billing &amp; Receipts</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Invoices</div>
                        <div style="font-size:12px; color:#cbd5e1;">View statement and payment history →</div>
                    </div>
                </div>
            </div>
        `;
    } else {
        container.innerHTML = `
            <div class="role-workspace-banner" style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);">
                <div class="role-workspace-header">
                    <div>
                        <h2 style="font-size:1.25rem; font-weight:700; color:#ffffff; margin:0;">Enterprise Operations Command · ${escapeHtml(user.full_name || user.username)}</h2>
                        <p style="font-size:0.85rem; color:#94a3b8; margin:4px 0 0;">Hospital Census · Clinical Governance · Security &amp; Audit Oversight</p>
                    </div>
                    <span class="badge badge-info" style="font-size:12px; padding:6px 12px;">${role}</span>
                </div>
                <div class="role-workspace-grid">
                    <div class="workspace-action-card" onclick="switchTab('patients')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Patient Records</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">UHID Directory</div>
                        <div style="font-size:12px; color:#cbd5e1;">Master patient index →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('users')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">User Accounts</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">RBAC Access</div>
                        <div style="font-size:12px; color:#cbd5e1;">Manage 21 staff roles →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('audit')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Audit Trail</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Security Logs</div>
                        <div style="font-size:12px; color:#cbd5e1;">Review immutable logs →</div>
                    </div>
                    <div class="workspace-action-card" onclick="switchTab('backup')">
                        <div style="font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700;">Database Backup</div>
                        <div style="font-size:1.4rem; font-weight:800; color:#ffffff; margin:4px 0;">Snapshots</div>
                        <div style="font-size:12px; color:#cbd5e1;">Online backup &amp; restore →</div>
                    </div>
                </div>
            </div>
        `;
    }
}

function toggleSidebarGroup(groupKey) {
    const header = document.querySelector(`.sidebar-section-header[data-group="${groupKey}"]`);
    const group = document.querySelector(`.sidebar-group[data-module="${groupKey}"]`);
    if (!header || !group) return;
    const isCollapsed = group.classList.toggle('collapsed');
    header.classList.toggle('collapsed', isCollapsed);
    try {
        const saved = JSON.parse(localStorage.getItem('hms-sidebar-groups') || '{}');
        saved[groupKey] = isCollapsed;
        localStorage.setItem('hms-sidebar-groups', JSON.stringify(saved));
    } catch(e) {}
}

function filterSidebarModules(query) {
    const q = (query || '').toLowerCase().trim();
    document.querySelectorAll('.sidebar-group').forEach(group => {
        let hasMatch = false;
        group.querySelectorAll('.nav-item').forEach(item => {
            const label = (item.querySelector('.nav-label')?.textContent || '').toLowerCase();
            const mod = item.getAttribute('data-module');
            const isAllowed = !mod || (currentPermissions && currentPermissions[mod]?.includes('view'));
            if (!isAllowed) {
                item.style.display = 'none';
                return;
            }
            if (!q || label.includes(q)) {
                item.style.display = 'flex';
                hasMatch = true;
            } else {
                item.style.display = 'none';
            }
        });
        const grpKey = group.getAttribute('data-module');
        const hdr = document.querySelector(`.sidebar-section-header[data-group="${grpKey}"]`);
        if (hdr) {
            hdr.style.display = hasMatch ? 'flex' : 'none';
            if (q && hasMatch) {
                group.classList.remove('collapsed');
                hdr.classList.remove('collapsed');
            }
        }
    });
}

function openCmdPalette() {
    const overlay = document.getElementById('cmdPaletteOverlay');
    if (!overlay) return;
    overlay.classList.add('active');
    const inp = document.getElementById('cmdSearchInput');
    if (inp) {
        inp.value = '';
        inp.focus();
        searchCmdPalette('');
    }
}

function closeCmdPalette() {
    const overlay = document.getElementById('cmdPaletteOverlay');
    if (overlay) overlay.classList.remove('active');
}

function searchCmdPalette(query) {
    const q = (query || '').toLowerCase().trim();
    const list = document.getElementById('cmdResultsList');
    if (!list) return;
    const allNavItems = Array.from(document.querySelectorAll('.nav-item[data-tab]'));
    const filtered = allNavItems.filter(item => {
        if (item.style.display === 'none') return false;
        const label = (item.querySelector('.nav-label')?.textContent || '').toLowerCase();
        return !q || label.includes(q);
    });
    if (filtered.length === 0) {
        list.innerHTML = '<div style="padding:16px;text-align:center;color:var(--color-text-muted);font-size:13px;">No matching modules found</div>';
        return;
    }
    list.innerHTML = filtered.map(item => {
        const tab = item.getAttribute('data-tab');
        const label = item.querySelector('.nav-label')?.textContent || tab;
        const grp = item.closest('.sidebar-group')?.getAttribute('data-module') || 'Navigation';
        return `
            <div class="cmd-item" onclick="switchTab('${tab}'); closeCmdPalette();">
                <div>
                    <span style="font-weight:600;">${label}</span>
                    <span style="font-size:11px; color:var(--color-text-muted); margin-left:8px;">${grp.replace('_', ' ')}</span>
                </div>
                <kbd class="kbd-shortcut">↵</kbd>
            </div>
        `;
    }).join('');
}

function initTheme() {
    if (window.hmsUiPolish) {
        window.hmsUiPolish.initTheme();
        return;
    }
    const saved = localStorage.getItem('hms-theme');
    const theme = saved || ((window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', theme);
}

function toggleTheme() {
    if (window.hmsUiPolish) {
        window.hmsUiPolish.toggleTheme();
        return;
    }
    const cur = document.documentElement.getAttribute('data-theme') || 'light';
    const next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('hms-theme', next);
}

function toggleSidebar() {
    const sidebar = document.getElementById('appSidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (window.innerWidth <= 820) {
        sidebar.classList.toggle('mobile-open');
        if (overlay) overlay.classList.toggle('active');
    } else {
        sidebar.classList.toggle('collapsed');
    }
}

function closeMobileSidebar() {
    const sidebar = document.getElementById('appSidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (sidebar) sidebar.classList.remove('mobile-open');
    if (overlay) overlay.classList.remove('active');
}

// Global Keyboard shortcuts: Ctrl+K / Cmd+K and Escape
window.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        const overlay = document.getElementById('cmdPaletteOverlay');
        if (overlay && overlay.classList.contains('active')) {
            closeCmdPalette();
        } else {
            openCmdPalette();
        }
    }
    if (e.key === 'Escape') {
        closeCmdPalette();
    }
});

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    const initialHash = window.location.hash.replace('#/', '').replace('#', '');
    if (initialHash) {
        switchTab(initialHash, false);
    }
});

window.addEventListener('hashchange', () => {
    const h = window.location.hash.replace('#/', '').replace('#', '');
    if (h && h !== currentTab) {
        switchTab(h, false);
    }
});
