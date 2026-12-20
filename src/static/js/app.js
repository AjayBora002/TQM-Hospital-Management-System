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

// Toast notification handler (accepts boolean isError OR level string + optional 8s Undo action)
let toastDismissTimer = null;
function showToast(msg, isErrorOrLevel = false, options = {}) {
    const toast = document.getElementById('toast');
    const toastMsg = document.getElementById('toastMsg');
    const toastIcon = document.getElementById('toastIcon');
    const undoBtn = document.getElementById('toastUndoBtn');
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
    toastIcon.innerText = level === 'error' ? '!' : level === 'warning' ? '!' : level === 'info' ? 'i' : '✓';

    if (undoBtn) {
        if (options && typeof options.onUndo === 'function') {
            undoBtn.hidden = false;
            undoBtn.textContent = options.undoLabel || 'Undo';
            undoBtn.onclick = async () => {
                undoBtn.disabled = true;
                try {
                    await options.onUndo();
                } finally {
                    undoBtn.disabled = false;
                    undoBtn.hidden = true;
                    toast.className = '';
                }
            };
        } else {
            undoBtn.hidden = true;
            undoBtn.onclick = null;
        }
    }

    const duration = (options && options.durationMs) || (options && options.onUndo ? 8000 : 3600);
    toast.className = level === 'error' ? 'show toast-error' : 'show toast-success';
    clearTimeout(toastDismissTimer);
    toastDismissTimer = setTimeout(() => {
        toast.className = '';
        if (undoBtn) undoBtn.hidden = true;
    }, duration);
}

// Q07 Modal Dialog Trigger
function openConfirmModal(title, message, onConfirm) {
    document.getElementById('modalTitle').innerText = title;
    document.getElementById('modalMessage').innerText = message;
    pendingModalAction = onConfirm;
    document.getElementById('confirmModal').classList.add('show');
}

function closeModal(modalId) {
    const targetId = modalId || 'confirmModal';
    const el = document.getElementById(targetId);
    if (el) {
        el.classList.remove('show', 'open');
    }
    if (targetId === 'confirmModal') {
        pendingModalAction = null;
    }
}
window.closeModal = closeModal;

document.addEventListener('click', (e) => {
    const overlay = e.target && e.target.classList && e.target.classList.contains('modal-overlay') ? e.target : null;
    if (overlay && overlay.id && overlay.id !== 'loginModal') {
        closeModal(overlay.id);
    }
});

document.getElementById('modalConfirmBtn').addEventListener('click', () => {
    if (pendingModalAction) {
        pendingModalAction();
    }
    closeModal();
});

// Tab Switching & Navigation
function switchTab(tabId, pushHash = true) {
    if (!tabId) tabId = 'dashboard';
    if (activeUserRole && tabId !== 'dashboard' && tabId !== 'access-denied' && !isTabPermittedByFinePerms(tabId)) {
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        const deniedPanel = document.getElementById('tab-access-denied');
        const targetNavBtn = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
        const label = targetNavBtn?.querySelector('.nav-label')?.textContent?.trim() || tabId;
        const titleEl = document.getElementById('accessDeniedTitle');
        const msgEl = document.getElementById('accessDeniedMessage');
        if (titleEl) titleEl.textContent = `You do not have access to ${label}`;
        if (msgEl) msgEl.textContent = `Your active role (${activeUserRole}) cannot open ${label}. Contact your admin or switch role.`;
        if (deniedPanel) deniedPanel.classList.add('active');
        return;
    }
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

    // Auto-expand accordion group containing this tab, collapse others, and compute breadcrumb group
    let groupTitle = 'Workspace';
    const activeBtn = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
    if (activeBtn) {
        const parentGroup = activeBtn.closest('.sidebar-group');
        if (parentGroup) {
            const grpKey = parentGroup.getAttribute('data-module');
            collapseSidebarGroupsExceptActive(grpKey);
            const hdr = document.querySelector(`.sidebar-section-header[data-group="${grpKey}"]`);
            if (hdr) {
                const titleEl = hdr.querySelector('.sidebar-section-title');
                if (titleEl) groupTitle = titleEl.textContent.trim();
            }
        }
    }
    if (typeof window.closeAllOverflowMenus === 'function') window.closeAllOverflowMenus();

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
        if (['System Administrator', 'Admin', 'Hospital Manager'].includes(activeUserRole)) {
            loadBackupStatus();
        }
    }
    if (tabId === 'approvals') window.hmsLoadApprovals && window.hmsLoadApprovals();
    if (tabId === 'hospital-profile') window.hmsLoadHospitalProfile && window.hmsLoadHospitalProfile();
    if (tabId === 'quality-goals') window.hmsLoadQualityGoals && window.hmsLoadQualityGoals();
    if (tabId === 'licences') window.hmsLoadLicences && window.hmsLoadLicences();
    if (tabId === 'equipment') window.hmsLoadEquipmentRegister && window.hmsLoadEquipmentRegister();
    if (tabId === 'equipment-incoming') window.hmsLoadEquipmentIncoming && window.hmsLoadEquipmentIncoming();
    if (tabId === 'equipment-stock') window.hmsLoadEquipmentStock && window.hmsLoadEquipmentStock();
    if (tabId === 'equipment-desk') window.hmsLoadEquipmentDesk && window.hmsLoadEquipmentDesk();
    if (tabId === 'scheme-rules') window.hmsLoadSchemeRules && window.hmsLoadSchemeRules();
    if (tabId === 'gst-policy') window.hmsLoadGstPolicy && window.hmsLoadGstPolicy();
    if (tabId === 'tariffs') window.hmsLoadMasters && window.hmsLoadMasters();
    if (tabId === 'emr') { window.hmsInitEmrConsultation && window.hmsInitEmrConsultation(); }
    if (tabId === 'departments') { loadDepartments(); loadSpecializedDoctors(); }
    if (tabId === 'queue') { loadOpdQueue(); loadDoctorsForToken(); setupTokenPatientAutocomplete(); }
    if (tabId === 'nursing') { loadNursingData(); }
    if (tabId === 'comms') { loadCommsData(); }
    if (tabId === 'bedboard') { loadBedBoard(); loadWardsForFilter(); }
    if (tabId === 'patients') { loadPatients(); loadRoomChoices(); }
    if (tabId === 'doctors') loadDoctors();
    if (tabId === 'appointments') { loadAppointments(); loadDoctorChoices(); }
    if (tabId === 'rooms') { loadRooms(); window.hmsLoadRoomTypes && window.hmsLoadRoomTypes(); }
    if (tabId === 'admissions') { loadAdmissions(); loadAvailableRoomChoicesForAdmit(); }
    if (tabId === 'prescriptions') { loadPrescriptions(); loadDoctorChoicesForRx(); loadMedicineChoicesForRx(); }
    if (tabId === 'staff') loadStaff();
    if (tabId === 'formulary') loadFormulary();
    if (tabId === 'billing') { loadBills(); window.hmsLoadBillingTariffsAndPackages && window.hmsLoadBillingTariffsAndPackages(); }
    if (tabId === 'payroll') window.hmsLoadPayroll && window.hmsLoadPayroll();
    if (tabId === 'reports') window.hmsLoadReport && window.hmsLoadReport();
    if (tabId === 'safety-command') window.hmsLoadSafetyCommandCentre && window.hmsLoadSafetyCommandCentre();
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
    if (tabId === 'cssd') window.hmsLoadCssd && window.hmsLoadCssd();
    if (tabId === 'laundry') window.hmsLoadLaundry && window.hmsLoadLaundry();
    if (tabId === 'mortuary') window.hmsLoadMortuary && window.hmsLoadMortuary();
    if (tabId === 'security-log') window.hmsLoadSecurity && window.hmsLoadSecurity();
    if (tabId === 'safety-checklists') window.hmsLoadSafetyChecklists && window.hmsLoadSafetyChecklists();
    if (tabId === 'infection-control') window.hmsLoadInfectionControl && window.hmsLoadInfectionControl();
    if (tabId === 'patient-feedback') window.hmsLoadFeedback && window.hmsLoadFeedback();
    if (tabId === 'mm-reviews') window.hmsLoadMmReviews && window.hmsLoadMmReviews();
    if (tabId === 'care-team') window.hmsLoadCareTeam && window.hmsLoadCareTeam();
    if (tabId === 'my-assignments') window.hmsLoadMyAssignments && window.hmsLoadMyAssignments();
    if (tabId === 'nurse-assignments') window.hmsLoadNurseAssignments && window.hmsLoadNurseAssignments();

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
            const hName = (window.HMS_HOSPITAL_PROFILE && window.HMS_HOSPITAL_PROFILE.hospital_name) || 'HMS';
            document.title = `${pageTitle} | ${hName}`;
            const bc = document.getElementById('currentBreadcrumb');
            if (bc) bc.textContent = pageTitle;
        }

        const adminStatsGrid = document.getElementById('adminDashboardStatsGrid');
        const adminChartsGrid = document.getElementById('adminDashboardChartsGrid');
        const adminBottomGrid = document.getElementById('adminDashboardBottomGrid');
        const backupCard = document.getElementById('dashboardBackupCard');
        const roleDashEl = document.getElementById('roleDashboardContainer');
        const ownerSection = document.getElementById('ownerDashboardSection');

        if (role === 'Hospital Owner') {
            if (adminStatsGrid) adminStatsGrid.hidden = true;
            if (adminChartsGrid) adminChartsGrid.hidden = true;
            if (adminBottomGrid) adminBottomGrid.hidden = true;
            if (backupCard) { backupCard.hidden = true; backupCard.style.display = 'none'; }
            if (roleDashEl) roleDashEl.hidden = true;
            if (ownerSection) {
                ownerSection.hidden = false;
                await renderOwnerDashboard(ownerSection);
            }
            return;
        }
        if (ownerSection) ownerSection.hidden = true;

        const isExecutive = ['System Administrator', 'Admin', 'Hospital Manager'].includes(role);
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
        if (backupCard && window.hasFinePerm && window.hasFinePerm('admin.backups.manage')) {
            backupCard.hidden = false;
            backupCard.style.display = 'block';
        }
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
            const setSpark = (id, vals, ratio) => {
                const el = document.getElementById(id);
                if (el && window.hmsUiPolish && typeof window.hmsUiPolish.renderSparklineSvg === 'function') {
                    const clr = ratio > 1 ? 'var(--color-danger, #B3261E)' : 'var(--color-primary, #0E4A47)';
                    el.innerHTML = window.hmsUiPolish.renderSparklineSvg(vals, clr);
                }
            };
            const w = stats.kpis.opd_waiting_time;
            if (w) {
                const wRatio = w.threshold > 0 ? w.average / w.threshold : 0;
                applyKpiCardState(
                    'card-kpi-opd-wait', 'stat-kpi-opd-wait', 'kpi-sub-opd-wait', 'kpi-status-opd-wait',
                    `${w.average}m`,
                    `Median: ${w.median}m · Breach >${w.threshold}m: ${w.breach_percentage}%`,
                    wRatio
                );
                setSpark('spark-kpi-opd-wait', w.values, wRatio);
            }
            const c = stats.kpis.doctor_cycle_time;
            if (c) {
                const cRatio = c.threshold > 0 ? c.average / c.threshold : 0;
                applyKpiCardState(
                    'card-kpi-doctor-cycle', 'stat-kpi-doctor-cycle', 'kpi-sub-doctor-cycle', 'kpi-status-doctor-cycle',
                    `${c.average}m`,
                    `Median: ${c.median}m · Breach >${c.threshold}m: ${c.breach_percentage}%`,
                    cRatio
                );
                setSpark('spark-kpi-doctor-cycle', c.values, cRatio);
            }
            const l = stats.kpis.lab_tat;
            if (l) {
                const lRatio = l.threshold > 0 ? l.average / l.threshold : 0;
                applyKpiCardState(
                    'card-kpi-lab-tat', 'stat-kpi-lab-tat', 'kpi-sub-lab-tat', 'kpi-status-lab-tat',
                    `${l.average}m`,
                    `Median: ${l.median}m · Breach >${l.threshold}m: ${l.breach_percentage}%`,
                    lRatio
                );
                setSpark('spark-kpi-lab-tat', l.values, lRatio);
            }
            const ns = stats.kpis.no_show_rate;
            if (ns) {
                const nsRatio = ns.threshold_pct > 0 ? ns.noshow_rate_pct / ns.threshold_pct : 0;
                applyKpiCardState(
                    'card-kpi-no-show', 'stat-kpi-no-show', 'kpi-sub-no-show', 'kpi-status-no-show',
                    `${ns.noshow_rate_pct}%`,
                    `${ns.noshow_count} of ${ns.total_appointments} appts (Target ≤${ns.threshold_pct}%)`,
                    nsRatio
                );
                setSpark('spark-kpi-no-show', [ns.completed_count || 0, ns.noshow_count || 0, ns.total_appointments || 0], nsRatio);
            }
            const occ = stats.kpis.bed_occupancy;
            if (occ) {
                const occRatio = occ.threshold_pct > 0 ? occ.occupancy_pct / occ.threshold_pct : 0;
                applyKpiCardState(
                    'card-kpi-bed-occupancy', 'stat-kpi-bed-occupancy', 'kpi-sub-bed-occupancy', 'kpi-status-bed-occupancy',
                    `${occ.occupancy_pct}%`,
                    `${occ.occupied_beds} / ${occ.total_beds} beds occupied (Target ≤${occ.threshold_pct}%)`,
                    occRatio
                );
                setSpark('spark-kpi-bed-occupancy', [occ.available_beds || 0, occ.occupied_beds || 0, occ.total_beds || 0], occRatio);
            }
            const bt = stats.kpis.billing_turnaround;
            if (bt) {
                const btRatio = bt.threshold > 0 ? bt.average / bt.threshold : 0;
                applyKpiCardState(
                    'card-kpi-billing-tat', 'stat-kpi-billing-tat', 'kpi-sub-billing-tat', 'kpi-status-billing-tat',
                    `${bt.average}m`,
                    `Median: ${bt.median}m · Breach >${bt.threshold}m: ${bt.breach_percentage}%`,
                    btRatio
                );
                setSpark('spark-kpi-billing-tat', bt.values, btRatio);
            }
            const co = stats.kpis.capa_overdue_rate;
            if (co) {
                const coRatio = co.threshold_pct > 0 ? co.overdue_rate_pct / co.threshold_pct : 0;
                applyKpiCardState(
                    'card-kpi-capa-overdue', 'stat-kpi-capa-overdue', 'kpi-sub-capa-overdue', 'kpi-status-capa-overdue',
                    `${co.overdue_rate_pct}%`,
                    `${co.overdue_count} of ${co.open_count} open (Target ≤${co.threshold_pct}%)`,
                    coRatio
                );
            }
            const btat = stats.kpis.bed_turnaround;
            if (btat) {
                const btatRatio = btat.threshold > 0 ? btat.average / btat.threshold : 0;
                applyKpiCardState(
                    'card-kpi-bed-turnaround', 'stat-kpi-bed-turnaround', 'kpi-sub-bed-turnaround', 'kpi-status-bed-turnaround',
                    `${btat.average}m`,
                    `Median: ${btat.median}m · Breach >${btat.threshold}m: ${btat.breach_percentage}%`,
                    btatRatio
                );
                setSpark('spark-kpi-bed-turnaround', btat.values, btatRatio);
            }
        }

        if (window.hmsUiPolish) {
            window.hmsUiPolish.renderKpiThresholdSvgChart('kpiThresholdSvgChart', stats.kpis);
            window.hmsUiPolish.renderApptBreakdownSvgChart('apptBreakdownSvgChart', stats.appointment_status_breakdown);
        }

        const tbody = document.getElementById('dashboard-audit-body');
        if (tbody) {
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
                <rect x="${leftPad}" y="${y + 3}" width="${barMaxW}" height="14" rx="2" fill="var(--color-bg-base)" stroke="var(--color-bg-muted)"></rect>
                <rect x="${leftPad}" y="${y + 3}" width="${w}" height="14" rx="2" fill="${idx === 0 ? 'var(--color-primary, #0E4A47)' : 'var(--color-text-muted, #5B6663)'}"></rect>
                <text x="${leftPad + barMaxW + 10}" y="${y + 14}" fill="currentColor" font-family="var(--font-family-mono)" font-size="11" font-weight="600">${c.count}</text>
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
        panels.push(`<div id="followUpsDuePanel" class="card"><div class="card-header"><h4>Follow-ups Due</h4></div><p style="font-size:12px;color:var(--color-text-muted);">Loading follow-ups...</p></div>`);
        setTimeout(() => window.hmsLoadFollowUpsDuePanel && window.hmsLoadFollowUpsDuePanel(), 10);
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
        panels.push(`<div id="followUpsDuePanel" class="card"><div class="card-header"><h4>Follow-ups Due</h4></div><p style="font-size:12px;color:var(--color-text-muted);">Loading follow-ups...</p></div>`);
        setTimeout(() => window.hmsLoadFollowUpsDuePanel && window.hmsLoadFollowUpsDuePanel(), 10);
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
        const bt = w.billing_turnaround || { average: 0, median: 0, breach_percentage: 0 };
        const co = w.capa_overdue_rate || { overdue_rate_pct: 0, overdue_count: 0, open_count: 0 };
        const btat = w.bed_turnaround || { average: 0, median: 0, breach_percentage: 0 };
        addStat('OPD Wait (Avg)', `${wait.average || 0}m`, `Breach: ${wait.breach_percentage || 0}%`, '');
        addStat('Lab TAT (Avg)', `${tat.average || 0}m`, `Breach: ${tat.breach_percentage || 0}%`, 'teal');
        addStat('No-Show Rate', `${ns.noshow_rate_pct || 0}%`, 'Appointment adherence', 'amber');
        addStat('Process Sigma / DPMO', `${sig.current_sigma_level || 0}σ`, `DPMO: ${Number(sig.dpmo || 0).toLocaleString('en-IN')}`, 'green');
        addStat('Open CAPA Actions', capa.count || 0, `${capa.open_incidents_count || 0} open incidents`, (capa.count || 0) > 0 ? 'amber' : 'green');
        addStat('Billing Turnaround', `${bt.average || 0}m`, `Median: ${bt.median || 0}m · Breach: ${bt.breach_percentage || 0}%`, 'teal');
        addStat('CAPA Overdue Rate', `${co.overdue_rate_pct || 0}%`, `${co.overdue_count || 0} of ${co.open_count || 0} open`, co.breached ? 'danger' : 'green');
        addStat('Bed Turnaround', `${btat.average || 0}m`, `Median: ${btat.median || 0}m · Breach: ${btat.breach_percentage || 0}%`, 'teal');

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
    } else if (role === 'Finance Admin') {
        addStat('Discount % of Billed', 'Loading...', 'Applied discounts / gross billed', 'amber');
        setTimeout(async () => {
            try {
                const dr = await fetch('/api/reports/discounts').then(r => r.ok ? r.json() : null);
                if (dr) {
                    const card = container.querySelector('.stat-card .stat-value');
                    if (card) card.textContent = `${dr.discount_pct_of_billed || 0}%`;
                }
            } catch (_) {}
        }, 10);
        const wm = w.welcome_modules || { permitted_modules: [] };
        const links = (wm.permitted_modules || []).filter(m => !m.tab || isTabPermittedByFinePerms(m.tab));
        if (links.length) panels.push(`<div class="card"><div class="card-header"><h4>Finance Controls</h4></div><div style="display:flex;gap:8px;flex-wrap:wrap;">${links.map(m => `<button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('${escapeHtml(m.tab)}')">${escapeHtml(m.label || m.tab)}</button>`).join('')}</div></div>`);
    } else {
        const wm = w.welcome_modules || { permitted_modules: [] };
        const links = (wm.permitted_modules || []).filter(m => !m.tab || isTabPermittedByFinePerms(m.tab));
        const cardsHtml = links.map(m => `
            <button type="button" class="welcome-module-card" onclick="switchTab('${escapeHtml(m.tab)}')">
                <div style="font-size:0.75rem; color:var(--color-primary); font-weight:700; text-transform:uppercase;">Permitted Module</div>
                <div style="font-size:1rem; font-weight:700; color:var(--color-text-main); margin-top:4px;">${escapeHtml(m.label)}</div>
                <div style="font-size:0.78rem; color:var(--color-text-muted); margin-top:4px;">Open workspace →</div>
            </button>
        `).join('');
        let extraBanner = '';
        if (w.licences_expiring) {
            const le = w.licences_expiring;
            extraBanner += `<div class="card" style="margin-bottom:12px; padding:12px 16px; border-left:4px solid ${le.expired > 0 ? 'var(--danger, #b3261e)' : 'var(--warning, #9a5b13)'};"><strong>Licences Expiring / Expired:</strong> ${le.value || 0} (${le.expiring || 0} expiring, ${le.expired || 0} expired of ${le.total || 0})</div>`;
        }
        if (w.critical_equipment_out) {
            const ce = w.critical_equipment_out;
            extraBanner += `<div class="card" style="margin-bottom:12px; padding:12px 16px; border-left:4px solid ${ce.count > 0 ? 'var(--danger, #b3261e)' : 'var(--primary, #0e4a47)'};"><strong>Critical Equipment Out of Service:</strong> ${ce.count || 0}</div>`;
        }
        if (w.equipment_lifecycle_alerts) {
            const ea = w.equipment_lifecycle_alerts;
            extraBanner += `<div class="card" style="margin-bottom:12px; padding:12px 16px; border-left:4px solid ${(ea.delayed_pos > 0 || ea.overdue_returns > 0) ? 'var(--warning, #9a5b13)' : 'var(--primary, #0e4a47)'};"><strong>Equipment Lifecycle Alerts:</strong> ${ea.delayed_pos || 0} delayed PO(s), ${ea.overdue_returns || 0} overdue return(s)</div>`;
        }
        if (w.unverified_coverages) {
            const uc = w.unverified_coverages;
            extraBanner += `<div class="card" style="margin-bottom:12px; padding:12px 16px; border-left:4px solid ${uc.count > 0 ? 'var(--warning, #9a5b13)' : 'var(--primary, #0e4a47)'}; display:flex; justify-content:space-between; align-items:center;"><span><strong>My Tasks — Verify coverage cards:</strong> ${uc.count || 0} unverified card(s)</span><button type="button" class="btn btn-sm btn-primary" onclick="switchTab('insurance'); setTimeout(() => window.hmsSwitchInsuranceSubtab && window.hmsSwitchInsuranceSubtab('coverages'), 50);">Open Coverage Cards</button></div>`;
            const sbBadge = document.getElementById('sidebar-unverified-cards-badge');
            if (sbBadge) { sbBadge.textContent = String(uc.count || 0); sbBadge.style.display = uc.count > 0 ? 'inline-block' : 'none'; }
        }
        container.innerHTML = `
            ${extraBanner}
            <div class="table-card" style="padding:1.25rem;">
                <h3 style="margin:0 0 6px;">Welcome, ${escapeHtml(role)}</h3>
                <p style="margin:0 0 12px; color:var(--color-text-muted); font-size:0.86rem;">Quick access to your authorized hospital modules:</p>
                <div class="welcome-modules-grid">${cardsHtml || '<p>No modules assigned.</p>'}</div>
            </div>
        `;
        return;
    }

    container.innerHTML = `
        <div class="role-dash-kpi-grid">${statCards.slice(0, 4).join('')}</div>
        <div class="role-dash-panels-grid">${panels.join('')}</div>
    `;
}

function hmsStatusBadgeClass(status) {
    const s = String(status || '').toLowerCase();
    if (['critical', 'stat', 'emergency', 'unpaid', 'overdue', 'cancelled', 'no-show', 'breach', 'high'].some(k => s.includes(k))) {
        return 'badge-danger';
    }
    if (['pending', 'waiting', 'ordered', 'billing pending', 'sample pending', 'collected', 'processing', 'checked-in', 'in progress', 'urgent'].some(k => s.includes(k))) {
        return 'badge-warning';
    }
    if (['completed', 'released', 'paid', 'verified', 'available', 'resolved', 'cleared', 'discharged', 'approved'].some(k => s.includes(k))) {
        return 'badge-success';
    }
    return 'badge-info';
}
window.hmsStatusBadgeClass = hmsStatusBadgeClass;

function hmsUrgencyRank(status) {
    const s = String(status || '').toLowerCase();
    if (['emergency', 'stat', 'critical', 'unpaid', 'pending', 'billing pending', 'waiting'].some(k => s.includes(k))) return 1;
    if (['ordered', 'sample pending', 'checked-in', 'collected', 'processing', 'in consultation', 'scheduled', 'admitted'].some(k => s.includes(k))) return 2;
    if (s.includes('verified')) return 3;
    if (['completed', 'released', 'paid', 'discharged'].some(k => s.includes(k))) return 4;
    if (['cancelled', 'no-show', 'archived'].some(k => s.includes(k))) return 5;
    return 3;
}
window.hmsUrgencyRank = hmsUrgencyRank;

// --- PATIENTS API ---
async function loadPatients(query = '') {
    try {
        const res = await fetch(`/api/patients?q=${encodeURIComponent(query)}`);
        const data = await res.json();
        const tbody = document.getElementById('patients-table-body');
        if (!tbody) return;
        if (!Array.isArray(data) || data.length === 0) {
            const msg = window.hmsUiPolish
                ? window.hmsUiPolish.renderEmptyStateHtml(
                    'No patients registered yet',
                    'Register a patient on the left or clear your active filter to view records.',
                    'New patient',
                    "window.hmsFocusTabForm('patients','patient-name','resetPatientForm')"
                )
                : 'No patients found.';
            tbody.innerHTML = `<tr><td colspan="9">${msg}</td></tr>`;
            return;
        }
        const canEdit = hasFinePerm('front_office.patient.edit') || hasFinePerm('front_office.patient.register');
        tbody.innerHTML = data.map(p => `
            <tr data-record-type="patient" data-record-id="${p.patient_id}" data-record-name="${escapeHtml(p.full_name)}">
                <td><span class="mono-num" style="font-weight:600;">#${p.patient_id}</span></td>
                <td><strong>${escapeHtml(p.full_name)}</strong></td>
                <td><span class="mono-num" style="white-space:nowrap;">${escapeHtml(p.phone)}</span></td>
                <td>${escapeHtml(p.gender)}</td>
                <td>${p.allergies && p.allergies !== 'None' ? `<span class="badge badge-danger">${escapeHtml(p.allergies)}</span>` : '<span class="badge badge-neutral">None</span>'}</td>
                <td><span class="mono-num">${escapeHtml(p.dob)}</span></td>
                <td><span class="badge badge-info">${escapeHtml(p.blood_group)}</span></td>
                <td>${p.room_id ? `<span class="badge badge-info">Room ${escapeHtml(p.room_number || p.room_id)}</span>` : '<span style="color:var(--color-text-muted); font-size:12px;">Outpatient</span>'}</td>
                <td>
                    <div style="display:inline-flex; gap:4px; align-items:center;">
                        ${canEdit ? `<button type="button" class="btn btn-secondary btn-sm" onclick='editPatient(${JSON.stringify(p)})'>Edit</button>` : ''}
                        <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsPrintUhidCard && window.hmsPrintUhidCard(${p.patient_id})" title="UHID Identity Card with QR">Card</button>
                        <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsPrintWristband && window.hmsPrintWristband(${p.patient_id})" title="Inpatient Wristband Print">Band</button>
                        ${canEdit ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsOpenConsentCertModal && window.hmsOpenConsentCertModal(${p.patient_id})" title="Consents &amp; Medical/Fitness Certificates">Docs</button>` : ''}
                        ${(hasFinePerm('billing.coverage.manage') || hasFinePerm('billing.coverage.verify')) ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsOpenPatientCoveragesModal && window.hmsOpenPatientCoveragesModal(${p.patient_id}, '${escapeHtml(p.full_name).replace(/'/g, "\\'")}')">Coverage</button>` : ''}
                        ${canEdit && p.room_id ? `<button type="button" class="btn btn-warning btn-sm" onclick="openDischargeModal(${p.patient_id})" title="Discharge patient and clear room">Discharge</button>` : ''}
                        ${hasFinePerm('front_office.patient.deactivate') ? `<button type="button" class="btn btn-danger btn-sm" onclick="confirmDeactivatePatient(${p.patient_id}, '${escapeHtml(p.full_name).replace(/'/g, "\\'")}')">Deactivate</button>` : ''}
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        showToast('Failed to load patients', true);
    }
}

async function loadRoomChoices() {
    const sel = document.getElementById('patient-room');
    if (!sel) return;
    const inpatientPerms = (currentPermissions && currentPermissions.inpatient) || [];
    if (!inpatientPerms.includes('view')) {
        sel.innerHTML = '<option value="">-- None / Outpatient --</option>';
        return;
    }
    try {
        const res = await fetch('/api/rooms/choices?available_only=1');
        if (!res.ok) {
            sel.innerHTML = '<option value="">-- None / Outpatient --</option>';
            return;
        }
        const choices = await res.json();
        sel.innerHTML = '<option value="">-- None / Outpatient --</option>' +
            (Array.isArray(choices) ? choices.map(c => `<option value="${c.id}">${c.label}</option>`).join('') : '');
    } catch (_) {
        sel.innerHTML = '<option value="">-- None / Outpatient --</option>';
    }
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
            const saved = await res.json().catch(() => ({}));
            const savedId = id || saved.patient_id || saved.id;
            const savedName = payload.full_name;
            showToast(id ? 'Patient updated' : 'Patient registered');
            recordRecentItem({
                type: 'patient',
                id: savedId,
                label: savedName,
                sub: `${payload.gender} · ${payload.phone}`,
                tab: 'patients',
                patient: { patient_id: savedId, full_name: savedName, gender: payload.gender, blood_group: payload.blood_group, phone: payload.phone, allergies: payload.allergies }
            });
            resetPatientForm();
            loadPatients();
            loadRooms();
            loadRoomChoices();
            loadDashboardData();
            if (window.hmsUiPolish && window.hmsUiPolish.showNextStepBanner) {
                window.hmsUiPolish.showNextStepBanner(
                    'patient-form',
                    `${escapeHtml(savedName)} registered.`,
                    'Book an appointment?',
                    () => {
                        switchTab('appointments');
                        setTimeout(() => {
                            const nameEl = document.getElementById('appt-patient-name');
                            const idEl = document.getElementById('appt-patient-id');
                            if (idEl && savedId) idEl.value = savedId;
                            if (nameEl) nameEl.value = savedName;
                            if (window.hmsUiPolish && window.hmsUiPolish.applySmartFormDefaults) window.hmsUiPolish.applySmartFormDefaults();
                            const docEl = document.getElementById('appt-doctor-id');
                            if (docEl) docEl.focus();
                        }, 100);
                    }
                );
            }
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
    const det = document.getElementById('patientMoreDetails');
    if (det && (p.address || p.room_id || (p.allergies && p.allergies !== 'None'))) det.open = true;
    recordRecentItem({ type: 'patient', id: p.patient_id, label: p.full_name, sub: `${p.uhid || ''} · ${p.phone || ''}`, tab: 'patients', patient: p });
    document.getElementById('patient-name')?.focus();
}

function resetPatientForm() {
    document.getElementById('patient-form').reset();
    document.getElementById('patient-id').value = '';
    document.getElementById('patient-allergies').value = 'None';
    document.getElementById('patient-form-title').innerText = 'Register Patient';
    const det = document.getElementById('patientMoreDetails');
    if (det) det.open = false;
    if (window.hmsUiPolish) window.hmsUiPolish.clearFormErrors('patient-form');
}

function confirmDeactivatePatient(id, name) {
    const reason = (window.prompt(`Reason to deactivate patient '${name}' (#${id})?`) || '').trim();
    if (!reason) {
        showToast('Deactivation reason is required', true);
        return;
    }
    openConfirmModal('Deactivate Patient Record', `Submit deactivation request for '${name}' (#${id})? Requires second-approver sign-off.`, async () => {
        const res = await fetch(`/api/patients/${id}/deactivate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason })
        });
        const data = await res.json().catch(() => ({}));
        if (res.ok) {
            showToast(data.message || `Patient '${name}' deactivated`);
            loadPatients();
            loadDashboardData();
        } else {
            showToast(data.error || 'Failed to deactivate patient', true);
        }
    });
}

// --- DOCTORS API ---
async function loadDoctors() {
    const res = await fetch('/api/doctors');
    const data = await res.json();
    const tbody = document.getElementById('doctors-table-body');
    const canManageDoctors = hasFinePerm('admin.masters.manage');
    tbody.innerHTML = data.map(d => {
        const active = d.is_active === undefined || d.is_active === null || Number(d.is_active) === 1;
        return `
        <tr>
            <td><strong>#${d.doctor_id}</strong></td>
            <td>${escapeHtml(d.full_name)} ${active ? '' : '<span class="badge badge-neutral">Inactive</span>'}</td>
            <td><span class="badge badge-purple">${escapeHtml(d.department)}</span></td>
            <td>${escapeHtml(d.phone)}</td>
            <td>${escapeHtml(d.created_at)}</td>
            <td>
                ${canManageDoctors ? `
                    <button class="btn btn-secondary btn-sm" onclick='editDoctor(${JSON.stringify(d)})'>Edit</button>
                    <button class="btn btn-secondary btn-sm" onclick="window.hmsOpenDoctorScheduleModal(${d.doctor_id})">Schedule</button>
                    <button class="btn btn-secondary btn-sm" onclick="window.hmsToggleDoctorActive(${d.doctor_id})">${active ? 'Deactivate' : 'Activate'}</button>
                    <button class="btn btn-danger btn-sm" onclick="confirmDeleteDoctor(${d.doctor_id}, '${escapeHtml(d.full_name)}')">Del</button>
                ` : `
                    <button class="btn btn-secondary btn-sm" onclick="window.hmsOpenDoctorScheduleModal(${d.doctor_id})">Schedule</button>
                `}
            </td>
        </tr>`;
    }).join('');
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
    openConfirmModal('Delete Doctor Record', `Remove Dr. ${name.replace(/^Dr\.\s*/i, '')} (#${id}) from the directory?`, async () => {
        await fetch(`/api/doctors/${id}`, { method: 'DELETE' });
        showToast(`Doctor '${name}' removed`);
        loadDoctors();
        loadDashboardData();
    });
}

// --- APPOINTMENTS API ---
async function loadDoctorChoices() {
    if (window.hasFinePerm && !window.hasFinePerm('front_office.appointment.view') && !window.hasFinePerm('clinical.order.create') && !window.hasFinePerm('opd_desk.queue.view') && !window.hasFinePerm('patient_portal.self.book') && !window.hasFinePerm('clinical.telemedicine.consult')) {
        return;
    }
    const sel = document.getElementById('appt-doctor-id');
    const encSel = document.getElementById('enc-doctor-id');
    try {
        const res = await fetch('/api/doctors/choices');
        if (!res.ok) {
            if (sel) sel.innerHTML = '<option value="">-- Select Doctor --</option>';
            return;
        }
        const choices = await res.json();
        window._allDoctorChoices = Array.isArray(choices) ? choices : [];
        if (encSel) {
            encSel.innerHTML = '<option value="">-- Select Doctor --</option>' +
                window._allDoctorChoices.map(c => `<option value="${c.id}">${escapeHtml(c.label)}</option>`).join('');
        }
        window.hmsFilterApptDoctors();
    } catch (_) {
        if (sel) sel.innerHTML = '<option value="">-- Select Doctor --</option>';
    }
}

window.hmsFilterApptDoctors = function() {
    const sel = document.getElementById('appt-doctor-id');
    const deptSel = document.getElementById('appt-dept-filter');
    const alertBox = document.getElementById('appt-no-doctor-alert');
    const formBtn = document.querySelector('#appt-form button[type="submit"]');
    if (!sel) return;
    const dept = deptSel ? deptSel.value.trim() : '';
    const all = Array.isArray(window._allDoctorChoices) ? window._allDoctorChoices : [];
    const filtered = dept ? all.filter(c => (c.department || '') === dept || (c.label || '').includes(`(${dept})`)) : all;
    if (dept && filtered.length === 0) {
        sel.innerHTML = '<option value="">-- No doctor available --</option>';
        if (alertBox) alertBox.style.display = 'block';
        if (formBtn) formBtn.disabled = true;
    } else {
        if (alertBox) alertBox.style.display = 'none';
        if (formBtn) formBtn.disabled = false;
        const byDept = {};
        filtered.forEach(c => {
            const d = c.department || 'General';
            (byDept[d] = byDept[d] || []).push(c);
        });
        sel.innerHTML = '<option value="">-- Select Doctor --</option>' +
            Object.keys(byDept).sort().map(d =>
                `<optgroup label="${escapeHtml(d)}">${byDept[d].map(c => `<option value="${c.id}">${escapeHtml(c.full_name || c.label)}</option>`).join('')}</optgroup>`
            ).join('');
    }
};

async function loadAppointments() {
    if (window.hasFinePerm && !window.hasFinePerm('front_office.appointment.view') && !window.hasFinePerm('patient_portal.self.book')) return;
    const res = await fetch('/api/appointments');
    const raw = await res.json();
    const tbody = document.getElementById('appts-table-body');
    if (!tbody) return;
    const data = Array.isArray(raw) ? [...raw].sort((a, b) => hmsUrgencyRank(a.status) - hmsUrgencyRank(b.status)) : [];
    const canBook = window.hasFinePerm && window.hasFinePerm('front_office.appointment.book');
    if (data.length === 0) {
        const msg = window.hmsUiPolish
            ? (canBook
                ? window.hmsUiPolish.renderEmptyStateHtml(
                    'No appointments scheduled',
                    'Select a patient and doctor slot on the left to book a visit.',
                    'Book appointment',
                    "window.hmsFocusTabForm('appointments','appt-patient-name','resetApptForm')"
                )
                : window.hmsUiPolish.renderEmptyStateHtml(
                    'No appointments scheduled',
                    'No appointments scheduled for your department.'
                ))
            : 'No appointments found.';
        tbody.innerHTML = `<tr><td colspan="7">${msg}</td></tr>`;
        return;
    }
    const canEdit = hasFinePerm('front_office.appointment.book') || hasFinePerm('front_office.appointment.manage');
    window._hmsApptsCache = window._hmsApptsCache || {};
    data.forEach(a => { window._hmsApptsCache[a.appointment_id] = a; });
    tbody.innerHTML = data.map(a => {
        const isTerminal = ['Cancelled', 'Completed', 'No-show'].includes(a.status);
        return `
        <tr data-record-type="appointment" data-record-id="${a.appointment_id}" data-record-name="${escapeHtml(a.patient)} (${escapeHtml(a.appt_time)})" data-status="${escapeHtml(a.status)}" data-date="${escapeHtml(a.appt_date)}">
            <td><span class="mono-num" style="font-weight:600;">#${a.appointment_id}</span></td>
            <td><strong>${escapeHtml(a.patient)}</strong></td>
            <td>${escapeHtml(a.doctor)}</td>
            <td><span class="mono-num">${escapeHtml(a.appt_date)}</span></td>
            <td><span class="mono-num">${escapeHtml(a.appt_time)}</span></td>
            <td><span class="badge ${hmsStatusBadgeClass(a.status)}">${escapeHtml(a.status)}</span></td>
            <td>
                <div style="display:inline-flex; gap:4px; align-items:center;">
                    ${canEdit ? `<button type="button" class="btn btn-secondary btn-sm" onclick='editAppt(${JSON.stringify(a)})'>Edit</button>` : ''}
                    ${(hasFinePerm('billing.consultation_fee.collect') && !isTerminal) ? `<button type="button" class="btn btn-primary btn-sm" onclick="collectConsultationFee(${a.appointment_id})">Collect fee</button>` : ''}
                    ${(canEdit && !isTerminal) ? `<button type="button" class="btn btn-danger btn-sm" onclick="confirmDeleteAppt(${a.appointment_id}, '${escapeHtml(a.patient).replace(/'/g, "\\'")}', '${escapeHtml(a.appt_time)}')">Cancel</button>` : ''}
                </div>
            </td>
        </tr>
    `;
    }).join('');
}

async function saveAppointment(e) {
    e.preventDefault();
    const form = e.target;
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
    const submitTask = async () => {
        const res = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)});
        if (res.ok) {
            const apptPatientName = document.getElementById('appt-patient-name')?.value?.trim() || 'Patient';
            const apptTime = payload.appt_time;
            showToast('Appointment booked');
            resetApptForm();
            loadAppointments();
            loadDashboardData();
            if (window.hmsUiPolish && window.hmsUiPolish.showNextStepBanner) {
                window.hmsUiPolish.showNextStepBanner(
                    'appt-form',
                    `Appointment scheduled for ${escapeHtml(apptPatientName)} (${escapeHtml(payload.appt_date)} ${escapeHtml(apptTime)}).`,
                    hasModulePermission(currentPermissions, 'opd_desk', 'view') ? 'Open check-in desk?' : 'Create bill?',
                    () => switchTab(hasModulePermission(currentPermissions, 'opd_desk', 'view') ? 'opd-desk' : 'billing')
                );
            }
        } else {
            const err = await res.json().catch(() => ({}));
            showToast(err.message || err.error || 'Error booking appointment', true);
            const indicator = document.getElementById('slot-conflict-indicator');
            if (indicator && err.message) {
                indicator.style.display = 'block';
                indicator.style.background = 'rgba(239, 68, 68, 0.15)';
                indicator.style.color = '#ef4444';
                indicator.style.border = '1px solid #ef4444';
                indicator.innerHTML = `<strong>Slot Conflict:</strong> ${escapeHtml(err.message)}`;
            }
        }
    };
    if (window.hmsUiPolish) await window.hmsUiPolish.runWithSubmitLock(form, submitTask);
    else await submitTask();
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
    const dEl = document.getElementById('appt-date');
    if (dEl) dEl.value = new Date().toISOString().slice(0, 10);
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
            body: JSON.stringify({
                doctor_id: docId ? parseInt(docId, 10) : 0,
                patient_id: patId ? parseInt(patId, 10) : 0,
                appt_date: date,
                appt_time: time,
                exclude_id: excludeId ? parseInt(excludeId, 10) : null
            })
        });
        const data = await res.json();
        if (indicator) {
            indicator.style.display = 'block';
            if (data.has_conflict) {
                indicator.style.background = 'rgba(239, 68, 68, 0.15)';
                indicator.style.color = '#ef4444';
                indicator.style.border = '1px solid #ef4444';
                indicator.innerHTML = `<svg class="inline-svg-ic" width="13" height="13"><use href="#ic-alert"/></svg> <strong>Poka-Yoke Alert:</strong> ${data.message}`;
            } else {
                indicator.style.background = 'rgba(16, 185, 129, 0.15)';
                indicator.style.color = '#10b981';
                indicator.style.border = '1px solid #10b981';
                indicator.innerHTML = `<svg class="inline-svg-ic" width="13" height="13"><use href="#ic-check"/></svg> <strong>Slot Available:</strong> Doctor is free at ${time} on ${date}.`;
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
                        ${s.slot} ${s.available ? '' : '<svg class="inline-svg-ic" width="11" height="11"><use href="#ic-lock"/></svg>'}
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

function confirmDeleteAppt(id, patientName = '', apptTime = '') {
    const desc = (patientName && apptTime)
        ? `Cancel appointment for ${patientName} at ${apptTime}?`
        : (patientName ? `Cancel appointment #${id} for ${patientName}?` : `Cancel appointment #${id}?`);
    const cached = (window._hmsApptsCache && window._hmsApptsCache[id]) ? { ...window._hmsApptsCache[id] } : null;
    openConfirmModal('Cancel Appointment', desc, async () => {
        const res = await fetch(`/api/appointments/${id}/status`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: 'Cancelled', reason: 'Cancelled by staff' })
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            showToast(err.error || 'Failed to cancel appointment', true);
            return;
        }
        loadAppointments();
        loadDashboardData();
        const toastOpts = { durationMs: 8000 };
        if (cached) {
            toastOpts.undoLabel = 'Undo';
            toastOpts.onUndo = async () => {
                const [pRes, dRes] = await Promise.all([
                    fetch(`/api/patients?q=${encodeURIComponent(cached.patient)}`),
                    fetch('/api/doctors/choices')
                ]);
                const patients = pRes.ok ? await pRes.json() : [];
                const doctors = dRes.ok ? await dRes.json() : [];
                const pat = Array.isArray(patients) ? patients.find(p => p.full_name === cached.patient) : null;
                const doc = Array.isArray(doctors) ? doctors.find(d => String(d.label || '').startsWith(cached.doctor)) : null;
                if (pat && doc) {
                    const rebookRes = await fetch('/api/appointments', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            patient_id: pat.patient_id,
                            doctor_id: doc.id,
                            appt_date: cached.appt_date,
                            appt_time: cached.appt_time,
                            status: 'Scheduled'
                        })
                    });
                    if (rebookRes.ok) {
                        showToast(`Restored appointment for ${cached.patient} at ${cached.appt_time}`);
                        loadAppointments();
                        loadDashboardData();
                    }
                }
            };
        }
        showToast(
            patientName ? `Cancelled appointment for ${patientName}` : `Appointment #${id} cancelled`,
            'warning',
            toastOpts
        );
    });
}

// --- ROOMS API ---
async function loadRooms() {
    if (!hasModulePermission(currentPermissions, 'inpatient', 'view')) return;
    const res = await fetch('/api/rooms');
    if (!res.ok) return;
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
    if (!hasModulePermission(currentPermissions, 'people', 'view')) return;
    try {
        const res = await fetch('/api/staff');
        if (!res.ok) return;
        const data = await res.json();
        const tbody = document.getElementById('staff-table-body');
        if (!tbody) return;
        if (!Array.isArray(data) || !data.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="empty-state-cell">No staff directory records found.</td></tr>';
            return;
        }
        tbody.innerHTML = data.map(s => `
        <tr>
            <td><strong>#${s.staff_id}</strong></td>
            <td>${escapeHtml(s.full_name)}</td>
            <td><span class="badge badge-info">${escapeHtml(s.role)}</span></td>
            <td>${escapeHtml(s.shift || '-')}</td>
            <td>${escapeHtml(s.phone || '-')}</td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick='editStaff(${JSON.stringify(s)})'>Edit</button>
                <button class="btn btn-danger btn-sm" onclick="confirmDeleteStaff(${s.staff_id})">Del</button>
            </td>
        </tr>
    `).join('');
    } catch (_) {}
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

// Drug Formulary Master (Admin editable, read-only reference for prescribing; stock/dispensing removed)
async function loadFormulary() {
    if (window.hasFinePerm && !window.hasFinePerm('clinical.prescription.view') && !window.hasFinePerm('admin.masters.manage')) return;
    const tbody = document.getElementById('formulary-table-body');
    if (!tbody) return;
    try {
        const res = await fetch('/api/formulary');
        if (!res.ok) return;
        const rows = await res.json();
        const canEdit = hasModulePermission(currentPermissions, 'formulary', 'edit');
        const canDel = hasModulePermission(currentPermissions, 'formulary', 'delete');
        if (!rows.length) {
            tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--text-muted); padding:16px;">No formulary entries yet.</td></tr>';
            return;
        }
        tbody.innerHTML = rows.map(f => `
            <tr data-record-type="formulary" data-record-id="${f.formulary_id}" data-record-name="${escapeHtml(f.name)}">
                <td><span class="mono-num">#F-${f.formulary_id}</span></td>
                <td><strong>${escapeHtml(f.name)}</strong></td>
                <td>${escapeHtml(f.form || 'Tablet')}</td>
                <td><span class="mono-num">${escapeHtml(f.strength || '-')}</span></td>
                <td>${escapeHtml(f.category || 'General')}</td>
                <td><span class="badge ${f.allergy_class && f.allergy_class !== 'None' ? 'badge-warning' : 'badge-info'}">${escapeHtml(f.allergy_class || 'None')}</span></td>
                <td>
                    ${canEdit ? `<button type="button" class="btn btn-secondary btn-sm" onclick='editFormularyItem(${JSON.stringify(f)})'>Edit</button>` : ''}
                    ${canDel ? `<button type="button" class="btn btn-danger btn-sm" onclick="confirmDeleteFormularyItem(${f.formulary_id}, '${escapeHtml(f.name).replace(/'/g, "\\'")}')">Del</button>` : ''}
                </td>
            </tr>
        `).join('');
    } catch (e) { console.error(e); }
}

async function saveFormularyItem(e) {
    e.preventDefault();
    const id = document.getElementById('form-drug-id').value;
    const payload = {
        name: document.getElementById('form-drug-name').value.trim(),
        form: document.getElementById('form-drug-form').value,
        strength: document.getElementById('form-drug-strength').value.trim(),
        category: document.getElementById('form-drug-category').value.trim() || 'General',
        allergy_class: document.getElementById('form-drug-allergy').value.trim() || 'None'
    };
    const url = id ? `/api/formulary/${id}` : '/api/formulary';
    const method = id ? 'PUT' : 'POST';
    const res = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    if (res.ok) {
        showToast(id ? 'Formulary entry updated' : 'Formulary entry added');
        resetFormularyForm();
        loadFormulary();
    } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.error || err.message || 'Failed to save drug formulary item', true);
    }
}

function editFormularyItem(f) {
    document.getElementById('form-drug-id').value = f.formulary_id;
    document.getElementById('form-drug-name').value = f.name || '';
    document.getElementById('form-drug-form').value = f.form || 'Tablet';
    document.getElementById('form-drug-strength').value = f.strength || '';
    document.getElementById('form-drug-category').value = f.category || 'General';
    document.getElementById('form-drug-allergy').value = f.allergy_class || 'None';
    document.getElementById('formulary-form-title').innerText = `Edit Formulary Drug #${f.formulary_id}`;
}

function resetFormularyForm() {
    document.getElementById('formulary-form')?.reset();
    document.getElementById('form-drug-id').value = '';
    document.getElementById('formulary-form-title').innerText = 'Add Formulary Drug';
}

function confirmDeleteFormularyItem(id, name = '') {
    openConfirmModal('Delete Formulary Drug', `Remove ${name || `#F-${id}`} from Drug Formulary?`, async () => {
        const res = await fetch(`/api/formulary/${id}`, { method: 'DELETE' });
        if (res.ok) {
            showToast(`Removed ${name || `#F-${id}`} from Drug Formulary`);
            loadFormulary();
        }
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
    if (window.hasFinePerm && !window.hasFinePerm('billing.view') && !window.hasFinePerm('patient_portal.self.pay')) return;
    const res = await fetch('/api/bills');
    const raw = await res.json();
    const tbody = document.getElementById('bills-table-body');
    if (!tbody) return;
    const data = Array.isArray(raw) ? [...raw].sort((a, b) => hmsUrgencyRank(a.payment_status) - hmsUrgencyRank(b.payment_status)) : [];
    window._lastLoadedBills = data;
    if (data.length === 0) {
        const msg = window.hmsUiPolish
            ? window.hmsUiPolish.renderEmptyStateHtml(
                'No invoices recorded yet',
                'Select a patient on the left to generate an itemized bill.',
                'New bill',
                "window.hmsFocusTabForm('billing','bill-patient-name','resetBillForm')"
            )
            : 'No bills found.';
        tbody.innerHTML = `<tr><td colspan="9">${msg}</td></tr>`;
        return;
    }
    const canEdit = hasFinePerm('billing.payment.take') || hasFinePerm('billing.invoice.create');
    tbody.innerHTML = data.map(b => `
        <tr data-record-type="bill" data-record-id="${b.bill_id}" data-record-name="${escapeHtml(b.invoice_no || `Bill #${b.bill_id}`)} · ${escapeHtml(b.patient_name)}" data-status="${escapeHtml(b.payment_status)}">
            <td><span class="mono-num" style="font-weight:600;">${escapeHtml(b.invoice_no || `#${b.bill_id}`)}</span></td>
            <td><strong>${escapeHtml(b.patient_name)}</strong></td>
            <td><span class="mono-num" style="font-weight:600;">₹${parseFloat(b.total_amount).toFixed(2)}</span></td>
            <td><span class="badge badge-info">${escapeHtml(b.payment_method)}</span></td>
            <td><span class="badge ${hmsStatusBadgeClass(b.payment_status)}">${escapeHtml(b.payment_status)}</span></td>
            <td><span class="mono-num">₹${parseFloat(b.room_charges).toFixed(2)}</span></td>
            <td><span class="mono-num">₹${parseFloat(b.consultation_charges).toFixed(2)}</span></td>
            <td><span class="mono-num">₹${parseFloat(b.medicine_charges).toFixed(2)}</span></td>
            <td>
                <div style="display:inline-flex; gap:4px; align-items:center; flex-wrap:wrap;">
                    ${canEdit ? `<button type="button" class="btn btn-primary btn-sm" onclick="togglePaymentStatus(${b.bill_id}, '${b.payment_status}')">${b.payment_status === 'Paid' ? 'Mark Pending' : 'Mark Paid'}</button>` : ''}
                    <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsShowBillDetails && window.hmsShowBillDetails(${b.bill_id})">Details</button>
                    <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsOpenBillReceipt(${b.bill_id})">Receipt</button>
                    <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsShowUpiQr && window.hmsShowUpiQr(${b.bill_id})">UPI QR ${window.hmsSimBadge ? window.hmsSimBadge('online_upi_payment') : ''}</button>
                    ${canEdit && b.payment_status !== 'Paid' ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsRequestBillDiscount && window.hmsRequestBillDiscount(${b.bill_id})">Disc Req</button>` : ''}
                    ${canEdit && b.payment_status === 'Paid' ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsRequestBillRefund && window.hmsRequestBillRefund(${b.bill_id})">Refund Req</button>` : ''}
                    ${hasFinePerm('billing.refund.approve') ? `<button type="button" class="btn btn-danger btn-sm" onclick="confirmDeleteBill(${b.bill_id}, '${escapeHtml(b.patient_name).replace(/'/g, "\\'")}')">Del</button>` : ''}
                </div>
            </td>
        </tr>
    `).join('');
}

async function togglePaymentStatus(id, currentStatus, patientName = '') {
    const newStatus = currentStatus === 'Paid' ? 'Pending' : 'Paid';
    const res = await fetch(`/api/bills/${id}/status`, {
        method: 'PUT',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ payment_status: newStatus })
    });
    if (res.ok) {
        loadBills();
        loadDashboardData();
        const label = patientName ? `Bill #${id} (${patientName}) marked ${newStatus}` : `Bill #${id} marked ${newStatus}`;
        showToast(label, 'success', {
            durationMs: 8000,
            undoLabel: 'Undo',
            onUndo: async () => {
                await fetch(`/api/bills/${id}/status`, {
                    method: 'PUT',
                    headers: {'Content-Type':'application/json'},
                    body: JSON.stringify({ payment_status: currentStatus })
                });
                loadBills();
                loadDashboardData();
                showToast(`Reverted Bill #${id} to ${currentStatus}`);
            }
        });
    }
}

async function saveBill(e) {
    e.preventDefault();
    const form = e.target;
    const patientId = document.getElementById('bill-patient-id').value;
    if (!patientId) {
        showToast('Please select a valid patient using auto-complete', true);
        return;
    }
    const selTariff = document.getElementById('bill-tariff-select')?.value;
    const selPackage = document.getElementById('bill-package-select')?.value;
    const selCov = document.getElementById('bill-coverage-id')?.value;
    const preAuth = document.getElementById('bill-pre-auth')?.value?.trim() || '';
    const payload = {
        patient_id: patientId,
        room_charges: parseFloat(document.getElementById('bill-room').value) || 0,
        consultation_charges: parseFloat(document.getElementById('bill-consult').value) || 0,
        medicine_charges: parseFloat(document.getElementById('bill-med').value) || 0,
        tariff_ids: selTariff ? [Number(selTariff)] : [],
        package_id: selPackage ? Number(selPackage) : null,
        coverage_id: selCov ? Number(selCov) : null,
        pre_auth_number: preAuth,
        payment_method: document.getElementById('bill-method').value,
        payment_status: document.getElementById('bill-status').value
    };
    const submitTask = async () => {
        const res = await fetch('/api/bills', {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const savedBill = await res.json().catch(() => ({}));
            const totalAmt = (payload.room_charges + payload.consultation_charges + payload.medicine_charges).toFixed(2);
            const billPatientName = document.getElementById('bill-patient-name')?.value?.trim() || 'Patient';
            showToast('Invoice generated');
            resetBillForm();
            loadBills();
            loadDashboardData();
            if (window.hmsUiPolish && window.hmsUiPolish.showNextStepBanner) {
                window.hmsUiPolish.showNextStepBanner(
                    'bill-form',
                    `Bill saved for ${escapeHtml(billPatientName)} (₹${totalAmt}).`,
                    savedBill.bill_id ? 'Print receipt?' : null,
                    () => savedBill.bill_id && window.hmsOpenBillReceipt(savedBill.bill_id)
                );
            }
        } else {
            showToast('Failed to generate invoice', true);
        }
    };
    if (window.hmsUiPolish) await window.hmsUiPolish.runWithSubmitLock(form, submitTask);
    else await submitTask();
}

window.hmsShowBillDetails = function(billId) {
    const b = (window._lastLoadedBills || []).find(x => Number(x.bill_id) === Number(billId));
    if (!b) return;
    const items = Array.isArray(b.bill_items) ? b.bill_items : [];
    const pays = Array.isArray(b.payments) ? b.payments : [];
    const html = `
        <div style="font-family:system-ui,sans-serif;padding:18px;max-width:680px;margin:auto;">
            <h3 style="margin:0 0 6px;">Invoice ${escapeHtml(b.invoice_no || `#${b.bill_id}`)} — ${escapeHtml(b.patient_name || '')}</h3>
            <p style="font-size:13px;color:#555;margin:0 0 8px;">Status: <strong>${escapeHtml(b.payment_status)}</strong> | Payer: <strong>${escapeHtml(b.payer_type || 'Self')}</strong> | Total: <strong>₹${parseFloat(b.total_amount || 0).toFixed(2)}</strong> | Paid: <strong>₹${parseFloat(b.amount_paid || 0).toFixed(2)}</strong></p>
            <p style="font-size:12px;color:#666;margin:0 0 12px;">Subtotal: ₹${parseFloat(b.subtotal || b.total_amount || 0).toFixed(2)} | Discount: ₹${parseFloat(b.discount_total || 0).toFixed(2)} (${escapeHtml(b.discount_status || 'None')}) | Tax: ₹${parseFloat(b.tax_total || 0).toFixed(2)} (CGST ₹${parseFloat(b.cgst_amount || 0).toFixed(2)} + SGST ₹${parseFloat(b.sgst_amount || 0).toFixed(2)} + IGST ₹${parseFloat(b.igst_amount || 0).toFixed(2)})${parseFloat(b.insurer_share || 0) > 0 ? ` | Insurer Share: ₹${parseFloat(b.insurer_share).toFixed(2)} | Patient Share: ₹${parseFloat(b.patient_share || 0).toFixed(2)}` : ''}</p>
            ${hasFinePerm('billing.discount.apply') ? `<div style="margin-bottom:10px;"><button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsApplyBillDiscountPrompt && window.hmsApplyBillDiscountPrompt(${b.bill_id})">Apply Discount</button></div>` : ''}
            <h4 style="margin:12px 0 6px;">Line Items (Read-only)</h4>
            <table style="width:100%;border-collapse:collapse;font-size:12px;margin-bottom:14px;">
                <thead><tr style="background:#f5f5f5;"><th style="text-align:left;padding:6px;border:1px solid #ddd;">Type</th><th style="text-align:left;padding:6px;border:1px solid #ddd;">Description</th><th style="text-align:right;padding:6px;border:1px solid #ddd;">Qty</th><th style="text-align:right;padding:6px;border:1px solid #ddd;">Amount</th></tr></thead>
                <tbody>${items.length ? items.map(it => `<tr><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(it.item_type)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(it.description)}</td><td style="text-align:right;padding:6px;border:1px solid #ddd;">${it.quantity}</td><td style="text-align:right;padding:6px;border:1px solid #ddd;">₹${parseFloat(it.amount || 0).toFixed(2)}</td></tr>`).join('') : '<tr><td colspan="4" style="padding:6px;border:1px solid #ddd;color:#777;">No line items</td></tr>'}</tbody>
            </table>
            <h4 style="margin:12px 0 6px;">Payments (Read-only)</h4>
            <table style="width:100%;border-collapse:collapse;font-size:12px;">
                <thead><tr style="background:#f5f5f5;"><th style="text-align:left;padding:6px;border:1px solid #ddd;">Date</th><th style="text-align:left;padding:6px;border:1px solid #ddd;">Method</th><th style="text-align:left;padding:6px;border:1px solid #ddd;">Status</th><th style="text-align:right;padding:6px;border:1px solid #ddd;">Amount</th></tr></thead>
                <tbody>${pays.length ? pays.map(p => `<tr><td style="padding:6px;border:1px solid #ddd;">${escapeHtml((p.paid_at || '').slice(0, 16))}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(p.method)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(p.status)}</td><td style="text-align:right;padding:6px;border:1px solid #ddd;">₹${parseFloat(p.amount || 0).toFixed(2)}</td></tr>`).join('') : '<tr><td colspan="4" style="padding:6px;border:1px solid #ddd;color:#777;">No payments recorded</td></tr>'}</tbody>
            </table>
        </div>`;
    if (typeof openPrintPreview === 'function') openPrintPreview(html);
};

window.hmsOpenBillReceipt = async function(billId) {
    try {
        const res = await fetch(`/api/bills/${billId}/receipt`);
        if (res.ok) {
            const html = await res.text();
            if (typeof openPrintPreview === 'function') openPrintPreview(html);
            return;
        }
    } catch (_) {}
    window.open(`/api/bills/${billId}/receipt`, '_blank');
};
window.hmsPrintReceipt = window.hmsOpenBillReceipt;

function resetBillForm() {
    document.getElementById('bill-form').reset();
    document.getElementById('bill-patient-id').value = '';
    if (window.hmsLoadPatientCoveragesForBill) window.hmsLoadPatientCoveragesForBill(null);
    document.getElementById('bill-consult').value = '500';
    const det = document.getElementById('billMoreDetails');
    if (det) det.open = false;
    if (window.hmsUiPolish) window.hmsUiPolish.clearFormErrors('bill-form');
    updateBillCalculatedTotal();
}

function confirmDeleteBill(id, patientName = '') {
    const msg = patientName ? `Delete invoice #${id} for ${patientName}?` : `Delete invoice #${id}?`;
    openConfirmModal('Delete Invoice', msg, async () => {
        await fetch(`/api/bills/${id}`, { method: 'DELETE' });
        showToast(`Invoice #${id} deleted`);
        loadBills();
        loadDashboardData();
    });
}

// --- AUDIT LOG API ---
async function loadAuditLogs() {
    if (!hasModulePermission(currentPermissions, 'admin', 'view') &&
        !hasModulePermission(currentPermissions, 'quality', 'view') &&
        !hasModulePermission(currentPermissions, 'compliance', 'view')) return;
    try {
        const qs = new URLSearchParams();
        const tbl = document.getElementById('auditFilterTable')?.value?.trim();
        const act = document.getElementById('auditFilterAction')?.value?.trim();
        const usr = document.getElementById('auditFilterUser')?.value?.trim();
        const dt = document.getElementById('auditFilterDate')?.value?.trim();
        if (tbl) qs.set('table_name', tbl);
        if (act) qs.set('action', act);
        if (usr) qs.set('performed_by', usr);
        if (dt) qs.set('date', dt);
        const url = qs.toString() ? `/api/audit?${qs.toString()}` : '/api/audit';
        const res = await fetch(url);
        const tbody = document.getElementById('audit-table-body');
        if (!tbody) return;
        if (!res.ok) {
            tbody.innerHTML = '<tr><td colspan="7" class="empty-state-cell">Audit log access restricted for this role.</td></tr>';
            return;
        }
        const data = await res.json();
        if (!Array.isArray(data) || !data.length) {
            tbody.innerHTML = '<tr><td colspan="7" class="empty-state-cell">No audit trail entries recorded yet.</td></tr>';
            return;
        }
        tbody.innerHTML = data.map(a => `
        <tr>
            <td><strong>#${a.log_id}</strong></td>
            <td>${escapeHtml(a.timestamp)}</td>
            <td><code>${escapeHtml(a.table_name)}</code></td>
            <td>${a.record_id || '-'}</td>
            <td><span class="badge ${a.action === 'INSERT' ? 'badge-success' : a.action === 'UPDATE' ? 'badge-warning' : 'badge-danger'}">${escapeHtml(a.action)}</span></td>
            <td>${escapeHtml(a.details || '-')}</td>
            <td>${escapeHtml(a.performed_by)}</td>
        </tr>
    `).join('');
    } catch (_) {}
}

// --- DEFECT CHECKSHEET API ---
async function loadDefects() {
    try {
        const res = await fetch('/api/defects');
        const tbody = document.getElementById('defects-table-body');
        if (!tbody) return;
        if (!res.ok) return;
        const data = await res.json();
        if (!Array.isArray(data) || !data.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="empty-state-cell">No quality defects logged on checksheet yet.</td></tr>';
            return;
        }
        tbody.innerHTML = data.map(d => `
        <tr>
            <td><strong>#${d.defect_id}</strong></td>
            <td>${escapeHtml(d.logged_at)}</td>
            <td><span class="badge badge-purple">${escapeHtml(d.category)}</span></td>
            <td><span class="badge ${d.severity === 'Critical' ? 'badge-danger' : d.severity === 'High' ? 'badge-warning' : 'badge-info'}">${escapeHtml(d.severity)}</span></td>
            <td><span class="badge badge-warning">${escapeHtml(d.status)}</span></td>
            <td>${escapeHtml(d.description)}</td>
        </tr>
    `).join('');
    } catch (_) {}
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
            billingBadge.innerText = `Outstanding Balance: ₹${data.balance_due.toFixed(2)}`;
        } else {
            billingBadge.className = 'badge badge-success';
            billingBadge.innerText = 'Billing Cleared (Zero Balance)';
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
                window.currentFinePermissions = Array.isArray(data.fine_permissions) ? data.fine_permissions : [];
                window.hasFinePerm = (p) => window.currentFinePermissions.includes(p);
                const evalBanner = document.getElementById('demoEvaluatorBanner');
                if (evalBanner) evalBanner.hidden = (activeUserRole !== 'Demo Evaluator');
                applyRolePermissions(activeUserRole, currentPermissions);
                document.body.dataset.rbacReady = '1';
                if (typeof renderRoleWorkspace === 'function') {
                    renderRoleWorkspace(data.user);
                }

                // Setup 15-minute idle session tracking
                setupIdleSession(data.idle_timeout_seconds || 900);
                window.hmsRefreshNotificationBadge && window.hmsRefreshNotificationBadge();
                window.hmsApplyPortalLang && window.hmsApplyPortalLang();
            }
        }
    } catch (e) {
        console.error('Error loading current user', e);
    }
}

const TAB_REQUIRED_FINE_PERMS = {
    'dashboard': [],
    'doctors': ['front_office.patient.view', 'people.roster.view', 'opd_desk.queue.view', 'admin.masters.manage'],
    'patients': ['front_office.patient.register', 'front_office.patient.edit', 'clinical.summary.view', 'billing.invoice.create', 'opd_desk.checkin', 'mrd.record.index'],
    'appointments': ['front_office.appointment.view'],
    'opd-desk': ['opd_desk.queue.view'],
    'visitors': ['front_office.visitor.manage'],
    'health-packages': ['billing.tariff.manage', 'admin.masters.manage'],
    'referrals': ['clinical.referral.create'],
    'triage': ['clinical.triage.manage', 'clinical.vitals.record'],
    'emr': ['clinical.soap_note.create', 'clinical.soap_note.view', 'clinical.consultation.manage'],
    'prescriptions': ['clinical.prescription.create', 'clinical.prescription.view'],
    'orders': ['clinical.order.create'],
    'emergency': ['clinical.triage.manage'],
    'mrd': ['mrd.record.index', 'mrd.clinical_doc.view'],
    'icu': ['inpatient.bed.view', 'clinical.vitals.record', 'clinical.consultation.manage'],
    'ot': ['ot.view', 'ot.schedule.manage', 'clinical.surgery.request'],
    'telemedicine': ['clinical.telemedicine.consult'],
    'dialysis': ['clinical.consultation.manage'],
    'maternity': ['clinical.consultation.manage'],
    'physiotherapy': ['support.physiotherapy.manage'],
    'vaccination': ['clinical.consultation.manage'],
    'lab': ['diagnostics.lab.view'],
    'radiology': ['diagnostics.radiology.view'],
    'bloodbank': ['diagnostics.bloodbank.view'],
    'admissions': ['inpatient.admission.order', 'inpatient.bed.allocate', 'inpatient.admission.view'],
    'bedboard': ['inpatient.bed.view'],
    'transfers': ['inpatient.bed.transfer'],
    'nursing': ['clinical.vitals.record', 'clinical.mar.administer', 'clinical.nursing_note.create', 'clinical.order.acknowledge'],
    'comms': ['clinical.handover.manage', 'clinical.consultation.manage'],
    'handover': ['clinical.handover.manage'],
    'discharge': ['clinical.discharge.decide'],
    'billing': ['billing.view'],
    'advances': ['billing.advance.manage'],
    'insurance': ['insurance.view', 'insurance.claims.manage'],
    'housekeeping': ['support.housekeeping.manage', 'support.housekeeping.request'],
    'dietetics': ['support.dietetics.manage'],
    'ambulance': ['support.ambulance.manage'],
    'biomedical': ['support.biomedical.manage'],
    'facility': ['support.store.manage'],
    'cssd': ['support.cssd.manage'],
    'laundry': ['support.housekeeping.manage'],
    'mortuary': ['support.mortuary.manage'],
    'security-log': ['support.security.manage'],
    'safety-checklists': ['ot.checklist.manage', 'quality.audit.manage'],
    'staff': ['people.staff.manage', 'people.roster.view'],
    'rosters': ['people.shift.manage', 'people.roster.view'],
    'leaves': ['people.leave.manage'],
    'payroll': ['people.payroll.manage'],
    'capa': ['quality.capa.manage', 'quality.incident.manage'],
    'audit': ['compliance.audit.view', 'admin.logs.view', 'quality.audit.manage'],
    'defects': ['quality.view'],
    'spc': ['quality.spc_fmea.view'],
    'infection-control': ['support.infection_control.manage'],
    'patient-feedback': ['quality.feedback.manage'],
    'mm-reviews': ['quality.audit.manage'],
    'approvals': ['governance.approval.manage', 'compliance.break_glass.review'],
    'reports': ['reports.operational.view', 'reports.financial.view', 'reports.l1_owner.view'],
    'safety-command': ['quality.safety_net.manage', 'quality.spc_fmea.view'],
    'hospital-profile': ['admin.settings.manage'],
    'users': ['admin.users.manage', 'admin.roles.manage'],
    'departments': ['admin.masters.manage'],
    'rooms': ['admin.masters.manage', 'inpatient.bed.allocate'],
    'tariffs': ['billing.tariff.manage', 'admin.masters.manage'],
    'formulary': ['admin.masters.manage', 'clinical.prescription.view'],
    'backup': ['admin.backups.manage'],
    'portal': ['patient_portal.self.view'],
    'care-team': ['clinical.care_team.view'],
    'my-assignments': ['clinical.my_assignments.view'],
    'nurse-assignments': ['people.nurse_assignment.manage'],
    'quality-goals': ['quality.goal.manage', 'quality.goal.view'],
    'licences': ['admin.licence.manage', 'admin.licence.view'],
    'equipment': ['support.equipment.manage', 'support.equipment.view'],
    'equipment-incoming': ['support.equipment.procure'],
    'equipment-stock': ['support.equipment.manage', 'support.equipment.procure', 'support.equipment.view'],
    'equipment-desk': ['support.equipment.issue'],
    'scheme-rules': ['billing.scheme_rules.manage', 'billing.scheme_rules.view'],
    'gst-policy': ['billing.tax.manage', 'billing.view', 'billing.scheme_rules.view']
};

function isTabPermittedByFinePerms(tab) {
    if (!tab || tab === 'dashboard') return true;
    const fine = Array.isArray(window.currentFinePermissions) ? window.currentFinePermissions : [];
    const reqs = TAB_REQUIRED_FINE_PERMS[tab];
    if (!reqs) return false;
    if (reqs.length === 0) return true;
    return reqs.some(p => fine.includes(p));
}

function isNavItemAllowedForRole(item, role, permissions) {
    const tab = item.getAttribute('data-tab');
    return isTabPermittedByFinePerms(tab);
}

function getDefaultExpandedGroup(role, permissions) {
    const tabToGroup = (tab) => {
        const btn = document.querySelector(`.nav-item[data-tab="${tab}"]`);
        return btn?.closest('.sidebar-group')?.getAttribute('data-module') || null;
    };
    if (currentTab && currentTab !== 'dashboard') {
        const g = tabToGroup(currentTab);
        if (g) return g;
    }
    const roleGroupDefaults = {
        'Receptionist': 'front_office',
        'OPD Desk Attendant': 'front_office',
        'Doctor': 'clinical',
        'Nurse': 'inpatient',
        'Ward Manager': 'inpatient',
        'Lab Technician': 'diagnostics',
        'Radiologist': 'diagnostics',
        'Blood Bank Technician': 'diagnostics',
        'Cashier': 'finance',
        'Insurance/TPA Desk': 'finance',
        'Quality Manager': 'quality',
        'Infection Control Nurse': 'quality',
        'Patient': 'patient_portal',
        'MRD Officer': 'clinical',
        'Telemedicine Doctor': 'specialty',
        'Physiotherapist': 'specialty',
        'OT Manager': 'specialty',
        'Dietitian': 'support_services',
        'Housekeeping Supervisor': 'support_services',
        'Biomedical Engineer': 'support_services',
        'Store/Inventory Manager': 'support_services',
        'Ambulance Dispatcher': 'support_services',
        'CSSD Technician': 'safety_ops',
        'Mortuary Attendant': 'safety_ops',
        'Security Officer': 'safety_ops',
        'HR Manager': 'people',
        'HR Admin': 'people',
        'Finance Admin': 'finance',
        'Compliance Officer': 'quality',
        'Hospital Owner': 'dashboard',
        'Demo Evaluator': 'front_office',
        'Vendor Support': 'admin',
        'System Administrator': 'admin',
        'Admin': 'front_office',
        'Hospital Manager': 'front_office'
    };
    const preferred = roleGroupDefaults[role];
    if (preferred) {
        const grp = document.querySelector(`.sidebar-group[data-module="${preferred}"]`);
        if (grp && grp.style.display !== 'none') return preferred;
    }
    const firstVisibleHdr = Array.from(document.querySelectorAll('.sidebar-section-header')).find(h => h.style.display !== 'none');
    return firstVisibleHdr ? firstVisibleHdr.getAttribute('data-group') : null;
}

function collapseSidebarGroupsExceptActive(activeGroupKey) {
    document.querySelectorAll('.sidebar-section-header').forEach(hdr => {
        const gk = hdr.getAttribute('data-group');
        const grp = document.querySelector(`.sidebar-group[data-module="${gk}"]`);
        if (!grp) return;
        const shouldExpand = Boolean(activeGroupKey && gk === activeGroupKey);
        grp.classList.toggle('collapsed', !shouldExpand);
        hdr.classList.toggle('collapsed', !shouldExpand);
        hdr.setAttribute('aria-expanded', shouldExpand ? 'true' : 'false');
    });
}

function renderMyTasksSidebar(role, permissions) {
    const box = document.getElementById('sidebarMyTasksContainer');
    if (!box) return;
    const roleTasks = {
        'Receptionist': [
            { tab: 'patients', label: 'Register patient', hint: 'New', action: () => window.hmsFocusTabForm('patients', 'patient-name', 'resetPatientForm') },
            { tab: 'appointments', label: 'Book appointment', hint: 'Slot', action: () => window.hmsFocusTabForm('appointments', 'appt-patient-name', 'resetApptForm') },
            { tab: 'visitors', label: 'Issue visitor pass', hint: 'Pass', action: () => window.hmsFocusTabForm('visitors', 'vis-name') }
        ],
        'OPD Desk Attendant': [
            { tab: 'opd-desk', label: 'Check in patient', hint: 'Token', action: () => window.hmsFocusTabForm('opd-desk', 'opdDeskSearchInput') },
            { tab: 'opd-desk', label: 'Call next patient', hint: 'Next', action: () => { switchTab('opd-desk'); setTimeout(() => window.hmsCallNextPatient && window.hmsCallNextPatient(), 120); } },
            { tab: 'opd-desk', label: 'Waiting room board', hint: 'TV', action: () => { switchTab('opd-desk'); setTimeout(() => window.hmsOpenDisplayBoard && window.hmsOpenDisplayBoard(), 120); } }
        ],
        'Doctor': [
            { tab: 'emr', label: 'Open medical record', hint: 'EMR', action: () => window.hmsFocusTabForm('emr', 'emrSearchPatientInput') },
            { tab: 'prescriptions', label: 'New prescription', hint: 'Rx', action: () => window.hmsFocusTabForm('prescriptions', 'rx-patient-name', 'resetRxForm') },
            { tab: 'orders', label: 'Order tests / care', hint: 'Order', action: () => switchTab('orders') }
        ],
        'Telemedicine Doctor': [
            { tab: 'telemedicine', label: 'Virtual consults', hint: 'Video', action: () => switchTab('telemedicine') },
            { tab: 'emr', label: 'SOAP notes', hint: 'EMR', action: () => switchTab('emr') },
            { tab: 'prescriptions', label: 'New prescription', hint: 'Rx', action: () => switchTab('prescriptions') }
        ],
        'Nurse': [
            { tab: 'nursing', label: 'Nursing station', hint: 'MAR', action: () => switchTab('nursing') },
            { tab: 'nursing', label: 'Record vitals', hint: 'SpO2', action: () => window.hmsFocusTabForm('nursing', 'nv-patient-select') },
            { tab: 'handover', label: 'Shift handover', hint: 'SBAR', action: () => switchTab('handover') }
        ],
        'Ward Manager': [
            { tab: 'bedboard', label: 'Ward bed board', hint: 'Beds', action: () => switchTab('bedboard') },
            { tab: 'transfers', label: 'Bed transfers', hint: 'Move', action: () => switchTab('transfers') },
            { tab: 'housekeeping', label: 'Ward housekeeping', hint: 'Clean', action: () => switchTab('housekeeping') }
        ],
        'OT Manager': [
            { tab: 'ot', label: 'OT schedule', hint: 'Cases', action: () => switchTab('ot') },
            { tab: 'safety-checklists', label: 'WHO checklist', hint: 'Safe', action: () => switchTab('safety-checklists') },
            { tab: 'ot', label: 'Theatre overview', hint: 'KPI', action: () => { switchTab('ot'); const kpi = document.getElementById('otOverviewKpiBar'); if (kpi) kpi.scrollIntoView({ behavior: 'smooth', block: 'start' }); } }
        ],
        'Lab Technician': [
            { tab: 'lab', label: 'Process lab queue', hint: 'Queue', action: () => switchTab('lab') },
            { tab: 'lab', label: 'Collect & enter results', hint: 'Enter', action: () => switchTab('lab') },
            { tab: 'dashboard', label: 'Lab turnaround KPI', hint: 'TAT', action: () => switchTab('dashboard') }
        ],
        'Radiologist': [
            { tab: 'radiology', label: 'Imaging worklist', hint: 'Queue', action: () => switchTab('radiology') },
            { tab: 'radiology', label: 'Reports pending', hint: 'Report', action: () => switchTab('radiology') },
            { tab: 'radiology', label: 'DICOM viewer', hint: 'Scan', action: () => switchTab('radiology') }
        ],
        'Blood Bank Technician': [
            { tab: 'bloodbank', label: 'Blood inventory', hint: 'Stock', action: () => switchTab('bloodbank') },
            { tab: 'bloodbank', label: 'Crossmatch requests', hint: 'Issue', action: () => switchTab('bloodbank') }
        ],
        'Cashier': [
            { tab: 'billing', label: 'Collect payment', hint: 'Pay', action: () => switchTab('billing') },
            { tab: 'billing', label: 'New patient bill', hint: 'Bill', action: () => window.hmsFocusTabForm('billing', 'bill-patient-name', 'resetBillForm') },
            { tab: 'advances', label: 'Advance deposits', hint: 'IPD', action: () => switchTab('advances') }
        ],
        'Insurance/TPA Desk': [
            { tab: 'insurance', label: 'TPA claims queue', hint: 'Claims', action: () => switchTab('insurance') },
            { tab: 'billing', label: 'View bill summary', hint: 'Bills', action: () => switchTab('billing') }
        ],
        'System Administrator': [
            { tab: 'users', label: 'Users & roles', hint: 'RBAC', action: () => switchTab('users') },
            { tab: 'approvals', label: 'Approvals & SoD', hint: 'SoD', action: () => switchTab('approvals') },
            { tab: 'backup', label: 'Backups & recovery', hint: 'DB', action: () => switchTab('backup') }
        ],
        'Hospital Administrator': [
            { tab: 'approvals', label: 'Approvals queue', hint: 'SoD', action: () => switchTab('approvals') },
            { tab: 'departments', label: 'Department setup', hint: 'Dept', action: () => switchTab('departments') },
            { tab: 'rosters', label: 'Staff rosters', hint: 'Shift', action: () => switchTab('rosters') }
        ],
        'Hospital Manager': [
            { tab: 'dashboard', label: 'Operational KPIs', hint: 'KPI', action: () => switchTab('dashboard') },
            { tab: 'bedboard', label: 'Beds overview', hint: 'Beds', action: () => switchTab('bedboard') },
            { tab: 'reports', label: 'Operational reports', hint: 'Rpt', action: () => switchTab('reports') }
        ],
        'Compliance Officer': [
            { tab: 'approvals', label: 'Break-glass & SoD', hint: 'SoD', action: () => switchTab('approvals') },
            { tab: 'audit', label: 'Immutable audit log', hint: 'SHA256', action: () => switchTab('audit') },
            { tab: 'reports', label: 'Compliance reports', hint: 'Rpt', action: () => switchTab('reports') }
        ],
        'Finance Admin': [
            { tab: 'billing', label: 'Billing & day-end', hint: 'Bills', action: () => switchTab('billing') },
            { tab: 'approvals', label: 'Refund & discount queue', hint: 'SoD', action: () => switchTab('approvals') },
            { tab: 'tariffs', label: 'Tariff master', hint: 'Rates', action: () => switchTab('tariffs') }
        ],
        'HR Admin': [
            { tab: 'staff', label: 'Staff directory', hint: 'HR', action: () => switchTab('staff') },
            { tab: 'rosters', label: 'Shift rosters', hint: 'Shift', action: () => switchTab('rosters') },
            { tab: 'payroll', label: 'Payroll run', hint: 'Pay', action: () => switchTab('payroll') }
        ],
        'Hospital Owner': [
            { tab: 'dashboard', label: 'L1 Owner summary', hint: 'KPI', action: () => switchTab('dashboard') },
            { tab: 'spc', label: 'SPC control charts', hint: 'SPC', action: () => switchTab('spc') },
            { tab: 'reports', label: 'Aggregated reports', hint: 'L1', action: () => switchTab('reports') }
        ],
        'Demo Evaluator': [
            { tab: 'dashboard', label: 'Hospital overview', hint: 'ReadOnly', action: () => switchTab('dashboard') },
            { tab: 'patients', label: 'Patients directory', hint: 'View', action: () => switchTab('patients') },
            { tab: 'audit', label: 'Immutable audit log', hint: 'Verify', action: () => switchTab('audit') }
        ],
        'Vendor Support': [
            { tab: 'audit', label: 'System logs', hint: 'Log', action: () => switchTab('audit') },
            { tab: 'dashboard', label: 'System health', hint: 'Health', action: () => switchTab('dashboard') }
        ],
        'Quality Manager': [
            { tab: 'safety-command', label: 'Safety Net & DQI', hint: 'DQI', action: () => switchTab('safety-command') },
            { tab: 'capa', label: 'Incidents & CAPA', hint: 'RCA', action: () => switchTab('capa') },
            { tab: 'audit', label: 'Quality audits', hint: 'NABH', action: () => switchTab('audit') }
        ],
        'Dietitian': [{ tab: 'dietetics', label: 'Inpatient meal plans', hint: 'Diet', action: () => switchTab('dietetics') }],
        'Physiotherapist': [{ tab: 'physiotherapy', label: 'Rehab sessions', hint: 'PT', action: () => switchTab('physiotherapy') }],
        'MRD Officer': [{ tab: 'mrd', label: 'MRD & certificates', hint: 'MRD', action: () => switchTab('mrd') }],
        'Infection Control Nurse': [{ tab: 'infection-control', label: 'HAI surveillance', hint: 'HAI', action: () => switchTab('infection-control') }],
        'Housekeeping Supervisor': [{ tab: 'housekeeping', label: 'Cleaning queue', hint: 'Clean', action: () => switchTab('housekeeping') }],
        'Biomedical Engineer': [{ tab: 'biomedical', label: 'Equipment queue', hint: 'Equip', action: () => switchTab('biomedical') }],
        'Ambulance Dispatcher': [{ tab: 'ambulance', label: 'Dispatch queue', hint: 'Amb', action: () => switchTab('ambulance') }],
        'Security Officer': [{ tab: 'security-log', label: 'Gate & visitor log', hint: 'Sec', action: () => switchTab('security-log') }],
        'Store/Inventory Manager': [{ tab: 'facility', label: 'Store & facility', hint: 'Store', action: () => switchTab('facility') }],
        'Mortuary Attendant': [{ tab: 'mortuary', label: 'Mortuary register', hint: 'Reg', action: () => switchTab('mortuary') }],
        'CSSD Technician': [{ tab: 'cssd', label: 'Sterilization queue', hint: 'CSSD', action: () => switchTab('cssd') }],
        'Patient': [
            { tab: 'portal', label: 'My health summary', hint: 'Home', action: () => switchTab('portal') },
            { tab: 'portal', label: 'My appointments', hint: 'Slot', action: () => switchTab('portal') },
            { tab: 'portal', label: 'My bills', hint: 'Pay', action: () => switchTab('portal') }
        ]
    };
    const normRole = role === 'Admin' ? 'System Administrator' : (role === 'HR Manager' ? 'HR Admin' : (role === 'Insurance/TPA' ? 'Insurance/TPA Desk' : (role === 'Radiology Technician' ? 'Radiologist' : role)));
    const tasks = (roleTasks[normRole] || []).filter(t => isTabPermittedByFinePerms(t.tab));

    if (!tasks || !tasks.length) {
        box.hidden = true;
        box.innerHTML = '';
        return;
    }

    box.hidden = false;
    box.innerHTML = `<div class="my-tasks-title">My tasks</div>` + tasks.slice(0, 3).map((t, idx) =>
        `<button type="button" class="my-task-btn" data-my-task-index="${idx}"><span>${escapeHtml(t.label)}</span><span class="my-task-btn-hint">${escapeHtml(t.hint)}</span></button>`
    ).join('');
    box.querySelectorAll('.my-task-btn').forEach((btn, idx) => {
        btn.addEventListener('click', () => tasks[idx] && tasks[idx].action());
    });
}

function applyRolePermissions(role, permissions) {
    const allNavItems = document.querySelectorAll('.nav-item');

    allNavItems.forEach(item => {
        const isAllowed = isNavItemAllowedForRole(item, role, permissions);
        if (!isAllowed) {
            item.remove();
        } else {
            item.style.display = 'flex';
        }
    });

    // Enforce max 7 visible items per group and remove empty section headers/groups from DOM
    document.querySelectorAll('.sidebar-section-header').forEach(header => {
        const groupKey = header.getAttribute('data-group');
        const nextEl = (header.nextElementSibling && header.nextElementSibling.classList.contains('sidebar-group')) ? header.nextElementSibling : null;
        const groupEl = nextEl || document.querySelector(`.sidebar-group[data-module="${groupKey}"]`);
        if (groupEl) {
            const visibleItems = Array.from(groupEl.querySelectorAll('.nav-item')).filter(el => el.style.display !== 'none');
            visibleItems.forEach((item, idx) => {
                if (idx >= 7) item.style.display = 'none';
            });
            if (visibleItems.length === 0) {
                header.remove();
                groupEl.remove();
            } else {
                header.style.display = 'flex';
                groupEl.style.display = 'block';
            }
        } else {
            header.remove();
        }
    });

    // Gate Global Patient Search button from DOM when role lacks patient view
    const canGlobalSearch = window.hasFinePerm && window.hasFinePerm('front_office.patient.view') &&
        !['Hospital Owner', 'Vendor Support', 'Radiologist', 'Lab Technician', 'Blood Bank Technician'].includes(role);
    const gsBtn = document.getElementById('globalSearchOpenBtn');
    if (gsBtn && !canGlobalSearch) gsBtn.remove();

    // Pin top 3 actions in "My tasks" and collapse all groups except active one
    renderMyTasksSidebar(role, permissions);
    const activeGrp = getDefaultExpandedGroup(role, permissions);
    collapseSidebarGroupsExceptActive(activeGrp);

    // Gate audit log card on dashboard from DOM using fine permissions
    const auditCard = document.getElementById('dashboardAuditCard');
    if (auditCard && !(window.hasFinePerm && (window.hasFinePerm('compliance.audit.view') || window.hasFinePerm('admin.logs.view')))) {
        auditCard.remove();
    }

    // Gate backup card on dashboard from DOM using fine permissions
    const backupCard = document.getElementById('dashboardBackupCard');
    if (backupCard && !(window.hasFinePerm && window.hasFinePerm('admin.backups.manage'))) {
        backupCard.remove();
    }

    // Read-only Demo Evaluator: hide all mutation controls cleanly
    const isReadOnlyEval = (role === 'Demo Evaluator');
    const evalBanner = document.getElementById('demoEvaluatorBanner');
    if (evalBanner) evalBanner.hidden = !isReadOnlyEval;

    // Gate create form-cards strictly via fine-grained permissions and REMOVE from DOM when disallowed
    const TAB_CREATE_FINE_PERMS = {
        'tab-patients': 'front_office.patient.register',
        'tab-doctors': 'people.staff.manage',
        'tab-appointments': 'front_office.appointment.book',
        'tab-visitors': 'front_office.visitor.manage',
        'tab-health-packages': 'billing.tariff.manage',
        'tab-referrals': 'clinical.order.create',
        'tab-staff': 'people.staff.manage',
        'tab-rooms': 'inpatient.bed.allocate',
        'tab-admissions': 'inpatient.admission.order',
        'tab-billing': 'billing.invoice.create',
        'tab-opd-desk': 'opd_desk.checkin',
        'tab-prescriptions': 'clinical.prescription.create',
        'tab-telemedicine': 'clinical.telemedicine.consult',
        'tab-dialysis': 'clinical.consultation.manage',
        'tab-maternity': 'clinical.consultation.manage',
        'tab-physiotherapy': 'support.physiotherapy.manage',
        'tab-vaccination': 'clinical.consultation.manage',
        'tab-mrd': 'mrd.record.index',
        'tab-formulary': 'admin.masters.manage',
        'tab-defects': 'quality.incident.manage',
        'tab-departments': 'admin.masters.manage',
        'tab-infection-control': 'support.infection_control.manage',
        'tab-patient-feedback': 'quality.feedback.manage',
        'tab-mm-reviews': 'quality.audit.manage',
        'tab-radiology': 'diagnostics.radiology.order',
        'tab-lab': 'clinical.order.create',
        'tab-cssd': 'support.cssd.manage',
        'tab-laundry': 'support.housekeeping.manage',
        'tab-mortuary': 'support.mortuary.manage',
        'tab-security-log': 'support.security.manage',
        'tab-safety-checklists': 'ot.checklist.manage'
    };

    Object.entries(TAB_CREATE_FINE_PERMS).forEach(([tabId, finePerm]) => {
        const panel = document.getElementById(tabId);
        if (!panel) return;
        const layout = panel.querySelector('.module-layout, .grid-2col');
        if (!layout) return;
        const formCard = layout.querySelector(':scope > .form-card:not(.opd-summary-card)');
        if (!formCard) return;
        const allowed = window.hasFinePerm ? window.hasFinePerm(finePerm) : false;
        if (!allowed) {
            formCard.remove();
            layout.classList.add('module-layout--single');
        }
    });

    // Gate modal-trigger create buttons on Finance tabs (Advances, Insurance)
    if (!(window.hasFinePerm && window.hasFinePerm('billing.advance.manage'))) {
        document.querySelectorAll('#tab-advances .table-header .btn-primary').forEach(b => b.remove());
    }
    if (!(window.hasFinePerm && window.hasFinePerm('insurance.claims.manage'))) {
        document.querySelectorAll('#tab-insurance .table-header .btn-primary').forEach(b => b.remove());
    }

    // Remove header/inline buttons tagged with data-create-perm or data-fine-perm when disallowed
    document.querySelectorAll('[data-create-perm]').forEach(el => {
        const spec = el.getAttribute('data-create-perm') || '';
        const [mod, action = 'create'] = spec.split(':');
        if (!hasModulePermission(permissions, mod, action)) el.remove();
    });
    document.querySelectorAll('[data-fine-perm]').forEach(el => {
        const raw = el.getAttribute('data-fine-perm') || '';
        const list = raw.split(',').map(s => s.trim()).filter(Boolean);
        if (list.length && !list.some(p => window.hasFinePerm && window.hasFinePerm(p))) el.remove();
    });

    syncModuleLayoutState();
}

function hasFinePerm(p) {
    return Array.isArray(window.currentFinePermissions) && window.currentFinePermissions.includes(p);
}
window.hasFinePerm = hasFinePerm;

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
        showToast('Notice: Idle Session Warning — Inactivity timeout in 2 minutes. Any unsaved data will be secured.', true);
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
            showToast('Notice: Idle Session Warning — Inactivity timeout in 2 minutes.', true);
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
    const sidebar = document.getElementById('appSidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (!sidebar) return;
    if (window.innerWidth <= 820) {
        sidebar.classList.toggle('mobile-open');
        if (overlay) overlay.classList.toggle('active');
    } else {
        sidebar.classList.toggle('collapsed');
    }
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
                    ${a.is_mlc ? `<span class="badge badge-danger" title="Medico-Legal Case">${escapeHtml(a.mlc_number || 'MLC')}</span>` : ''}
                    ${a.discharge_summary_approved ? `<span class="badge badge-success" title="Approved by ${escapeHtml(a.discharge_summary_approved_by || 'Doctor')}">Summary Signed</span>` : (hasFinePerm('clinical.soap_note.edit') ? `<button class="btn btn-secondary btn-sm" onclick="window.hmsApproveDischargeSummary(${a.admission_id})">Approve Summary</button>` : '')}
                    <a class="btn btn-secondary btn-sm" href="/api/admissions/${a.admission_id}/discharge-summary" target="_blank">Summary</a>
                    ${a.status === 'Admitted' ? `<button class="btn btn-warning btn-sm" onclick="openDischargeModal(${a.patient_id})" title="Discharge and clear bed"><svg class="inline-svg-ic" width="13" height="13"><use href="#ic-bed"/></svg> Discharge</button>` : '<span style="color:var(--text-muted); font-size:0.8rem;">Discharged</span>'}
                    ${!a.is_mlc && (hasFinePerm('clinical.mlc.register') || hasFinePerm('mrd.record.index')) ? `<button class="btn btn-secondary btn-sm" onclick="window.hmsFlagMlc && window.hmsFlagMlc(${a.admission_id})">MLC</button>` : ''}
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
                <button type="button" class="btn btn-secondary btn-sm" onclick='printPrescriptionSlip(${JSON.stringify(rx)})'>Print Rx</button>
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
    const disp = document.getElementById('rx-doctor-display');
    const hid = document.getElementById('rx-doctor-id');
    const userName = (document.getElementById('userNameDisplay')?.textContent || '').trim();
    if (disp) disp.value = userName || 'Logged-in Doctor';
    if (!hasModulePermission(currentPermissions, 'front_office', 'view') &&
        !hasModulePermission(currentPermissions, 'clinical', 'view') &&
        !hasModulePermission(currentPermissions, 'opd_desk', 'view') &&
        !hasModulePermission(currentPermissions, 'admin', 'view')) {
        return;
    }
    try {
        const res = await fetch('/api/doctors/choices');
        if (res.ok) {
            const docs = await res.json();
            const base = userName.split('(')[0].trim().toLowerCase();
            const mine = docs.find(d => (d.full_name || '').toLowerCase().startsWith(base)) || null;
            if (hid) hid.value = mine ? String(mine.id ?? mine.doctor_id ?? '') : '';
            if (disp && mine) disp.value = mine.label || mine.full_name;
        }
    } catch (e) {
        console.error(e);
    }
}

let rxMedicinesList = [];
async function loadMedicineChoicesForRx() {
    try {
        const res = await fetch('/api/formulary');
        if (res.ok) {
            rxMedicinesList = await res.json();
            const sel = document.getElementById('rx-medicine-id');
            if (sel) {
                sel.innerHTML = '<option value="">-- Select Medication (Drug Formulary) --</option>' +
                    rxMedicinesList.map(m => {
                        const mid = (m.formulary_id !== undefined && m.formulary_id !== null) ? m.formulary_id : (m.medicine_id ?? m.id ?? '');
                        const meta = m.strength || m.form || m.category || 'Formulary';
                        return `<option value="${mid}" data-name="${escapeHtml(m.name)}">${escapeHtml(m.name)} (${escapeHtml(meta)})</option>`;
                    }).join('');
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
                    alertBox.innerHTML = `<svg class="inline-svg-ic" width="14" height="14"><use href="#ic-alert"/></svg> <strong>CLINICAL SAFETY ALERT:</strong> Patient has documented allergy to <strong>${escapeHtml(allergies)}</strong>. '${escapeHtml(selectedOpt.getAttribute('data-name'))}' is contraindicated!`;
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
    const freq = (document.getElementById('rx-frequency')?.value || '').trim() || 'Twice daily (BD)';
    const dur = document.getElementById('rx-duration')?.value || '5';
    const instr = document.getElementById('rx-instructions').value.trim();

    if (!pid) {
        showToast('Please search and select a patient from auto-complete', true);
        return;
    }
    if (!mid) {
        showToast('Please select a medication from formulary', true);
        return;
    }

    try {
        const res = await fetch('/api/prescriptions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                patient_id: pid,
                doctor_id: did || null,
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
            if (res.status === 409 && err.requires_override) {
                const warnLines = (err.alerts || []).map(a => `- [${a.type}] ${a.message}`).join('\n');
                const reason = window.prompt(`CLINICAL SAFETY WARNING:\n${warnLines}\n\nEnter clinical override reason to proceed:`, '');
                if (reason && reason.trim()) {
                    const retry = await fetch('/api/prescriptions', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            patient_id: pid, doctor_id: did, medicine_id: mid,
                            dosage, frequency: freq, duration_days: dur, instructions: instr,
                            override_reason: reason.trim()
                        })
                    });
                    if (retry.ok) {
                        showToast('Prescription recorded with documented safety override.');
                        resetRxForm();
                        loadPrescriptions();
                        loadDashboardData();
                        return;
                    }
                    const retryErr = await retry.json();
                    showToast(retryErr.error || 'Override rejected', true);
                    return;
                }
            }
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

// Prescription dispensing removed (pharmacy dispensing is out of scope; use Print Rx for external fulfillment)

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
    if (!['System Administrator', 'Admin', 'Hospital Manager'].includes(activeUserRole)) return;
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
            if (window.hmsLoadPatientCoveragesForBill) window.hmsLoadPatientCoveragesForBill(item.id);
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
                const res = await fetch(`/api/patients?q=${encodeURIComponent(item.label || '')}`);
                if (res.ok) {
                    const list = await res.json();
                    const p = Array.isArray(list) ? (list.find(x => String(x.patient_id) === String(item.id)) || list[0]) : null;
                    if (p) {
                        document.getElementById('rx-patient-allergies').value = p.allergies || 'None';
                        const notice = document.getElementById('rx-patient-allergy-notice');
                        if (notice) {
                            if (p.allergies && p.allergies !== 'None') {
                                notice.innerHTML = `<span class="badge-allergy"><svg class="inline-svg-ic" width="12" height="12"><use href="#ic-alert"/></svg> Allergy: ${escapeHtml(p.allergies)}</span>`;
                                notice.style.display = 'block';
                            } else {
                                notice.innerHTML = `<span style="color:var(--success);"><svg class="inline-svg-ic" width="12" height="12"><use href="#ic-check"/></svg> No allergies documented</span>`;
                                notice.style.display = 'block';
                            }
                        }
                        checkPrescriptionAllergyWarning();
                    }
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
    if (['System Administrator', 'Admin', 'Hospital Manager'].includes(activeUserRole)) {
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

    const BANNER_ACTIONS = [
        { key: 'consultation', label: 'SOAP Note', shortLabel: '+ SOAP Note', icon: 'ic-plus', perm: ['clinical', 'create'] },
        { key: 'prescribe', label: 'Prescribe', shortLabel: 'Prescribe', icon: 'ic-file', perm: ['clinical', 'create'] },
        { key: 'order-lab', label: 'Order Lab', shortLabel: 'Order Lab', icon: 'ic-flask', perm: ['diagnostics', 'create'] },
        { key: 'admit', label: 'Admit', shortLabel: 'Admit', icon: 'ic-bed', perm: ['inpatient', 'create'] },
        { key: 'bill', label: 'Bill', shortLabel: 'Bill', icon: 'ic-card', perm: ['finance', 'create'] },
        { key: 'timeline', label: '360° EMR', shortLabel: '360° EMR', icon: 'ic-activity', perm: ['clinical', 'view'] },
    ];
    const allowedActions = BANNER_ACTIONS.filter(a =>
        hasModulePermission(currentPermissions, a.perm[0], a.perm[1]) && activeUserRole !== 'Demo Evaluator'
    );
    const desktopBtnsHtml = allowedActions.map(a =>
        `<button type="button" class="banner-action-btn" onclick="bannerAction('${a.key}')"><svg width="13" height="13"><use href="#${a.icon}"/></svg><span>${escapeHtml(a.shortLabel)}</span></button>`
    ).join('');
    const mobileMenuHtml = allowedActions.length ? `
        <div class="banner-actions-mobile">
            <button type="button" class="banner-action-btn" aria-haspopup="true" aria-expanded="false" onclick="toggleBannerActionsMenu(event)">Actions ▾</button>
            <div class="banner-overflow-menu" id="bannerOverflowMenu" role="menu">
                ${allowedActions.map(a => `<button type="button" class="banner-overflow-item" role="menuitem" onclick="bannerAction('${a.key}'); closeBannerActionsMenu();"><svg width="13" height="13"><use href="#${a.icon}"/></svg><span>${escapeHtml(a.label)}</span></button>`).join('')}
            </div>
        </div>
    ` : '';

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
                        <svg width="12" height="12"><use href="#ic-alert"/></svg>
                        <span>ALLERGY: ${escapeHtml(allergies)}</span>
                    </span>
                ` : '<span style="color:var(--color-ok, #10b981); font-size:11px; font-weight:500;"><svg class="inline-svg-ic" width="12" height="12"><use href="#ic-check"/></svg> No Allergies</span>'}
            </div>
        </div>
        <div class="patient-banner-actions">
            <div class="banner-actions-desktop">${desktopBtnsHtml}</div>
            ${mobileMenuHtml}
            <button type="button" class="banner-clear-btn" onclick="clearPatientContext()" title="Clear Patient Context" aria-label="Clear Patient Context"><svg width="14" height="14"><use href="#ic-close"/></svg></button>
        </div>
    `;
}
window.selectPatientContext = selectPatientContext;

function toggleBannerActionsMenu(ev) {
    if (ev) ev.stopPropagation();
    const menu = document.getElementById('bannerOverflowMenu');
    if (menu) menu.classList.toggle('open');
}
window.toggleBannerActionsMenu = toggleBannerActionsMenu;

function closeBannerActionsMenu() {
    const menu = document.getElementById('bannerOverflowMenu');
    if (menu) menu.classList.remove('open');
}
window.closeBannerActionsMenu = closeBannerActionsMenu;
document.addEventListener('click', () => closeBannerActionsMenu());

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
        const card = document.getElementById('consultationComposerCard');
        if (card && (hasFinePerm('clinical.soap_note.create') || hasFinePerm('clinical.consultation.manage')) && activeUserRole !== 'Demo Evaluator') {
            card.hidden = false;
        }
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
// ================= RECENT RECORDS & GLOBAL SEARCH MODAL ('/') =================
function _getRecentStorageKey() {
    const uname = (currentUserData && currentUserData.username) || activeUserRole || 'user';
    return `hms_recent_records_${uname}`;
}

function getRecentItems() {
    try {
        const raw = localStorage.getItem(_getRecentStorageKey());
        const list = raw ? JSON.parse(raw) : [];
        return Array.isArray(list) ? list.slice(0, 5) : [];
    } catch (_) {
        return [];
    }
}

function recordRecentItem(entry) {
    if (!entry || !entry.label) return;
    try {
        const key = `${entry.type || 'record'}:${entry.id || entry.label}`;
        const list = getRecentItems().filter(it => `${it.type || 'record'}:${it.id || it.label}` !== key);
        list.unshift({
            type: entry.type || 'patient',
            id: entry.id || null,
            label: entry.label,
            sub: entry.sub || '',
            tab: entry.tab || 'patients',
            patient: entry.patient || null
        });
        localStorage.setItem(_getRecentStorageKey(), JSON.stringify(list.slice(0, 5)));
    } catch (_) {}
}
window.recordRecentItem = recordRecentItem;

function renderRecentSearchList() {
    const resultsEl = document.getElementById('globalSearchResults');
    if (!resultsEl) return;
    const recent = getRecentItems();
    if (!recent.length) {
        resultsEl.innerHTML = '<div style="padding:14px; color:var(--color-text-muted); text-align:center; font-size:13px;">No recent records yet. Type a name, UHID, or phone number above to search.</div>';
        return;
    }
    resultsEl.innerHTML = `<div class="search-section-label">Recent (Last ${recent.length})</div>` + recent.map((item, idx) => `
        <div class="autocomplete-item recent-search-item" style="padding:10px 12px; display:flex; justify-content:space-between; align-items:center;" data-recent-idx="${idx}" onclick="handleSelectRecentSearch(${idx})">
            <div>
                <strong>${escapeHtml(item.label)}</strong>
                <div style="font-size:11px; color:var(--color-text-muted);">${escapeHtml(item.sub || item.type)}</div>
            </div>
            <span class="badge badge-neutral">Recent</span>
        </div>
    `).join('');
}

window.handleSelectRecentSearch = function(idx) {
    const item = getRecentItems()[idx];
    if (!item) return;
    if (item.patient) {
        handleSelectSearchResult(item.patient);
        return;
    }
    const m = document.getElementById('globalSearchModal');
    if (m) m.classList.remove('show');
    if (item.tab) switchTab(item.tab);
};

function openGlobalSearch() {
    const m = document.getElementById('globalSearchModal');
    if (m) {
        m.classList.add('show');
        const inp = document.getElementById('globalSearchInput');
        if (inp) {
            inp.value = '';
            inp.focus();
        }
        renderRecentSearchList();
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
        if (typeof window.closeAllOverflowMenus === 'function') window.closeAllOverflowMenus();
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
            renderRecentSearchList();
            return;
        }
        debounce = setTimeout(async () => {
            try {
                const res = await fetch(`/api/patients?q=${encodeURIComponent(query)}`);
                const list = await res.json();
                if (!list || list.length === 0) {
                    resultsEl.innerHTML = '<div style="padding:12px; color:var(--color-text-muted); text-align:center;">No matching patients found.</div>';
                    return;
                }
                resultsEl.innerHTML = `<div class="search-section-label">Matching Patients (${list.length})</div>` + list.slice(0, 8).map(p => `
                    <div class="autocomplete-item" style="padding:10px 12px; display:flex; justify-content:space-between; align-items:center;" onclick="handleSelectSearchResult(${JSON.stringify(p).replace(/"/g, '&quot;')})">
                        <div>
                            <strong>${escapeHtml(p.full_name)}</strong> <span style="font-size:12px; color:var(--color-text-muted);">(${escapeHtml(p.gender)}, ${escapeHtml(p.blood_group)})</span>
                            <div style="font-size:11px; color:var(--color-text-muted);">${escapeHtml(p.uhid || ('UHID-2026-' + String(p.patient_id).padStart(5, '0')))} | Phone: ${escapeHtml(p.phone)}</div>
                        </div>
                        <span class="badge badge-info">Open</span>
                    </div>
                `).join('');
            } catch(e) {}
        }, 200);
    });
}

function handleSelectSearchResult(patient) {
    selectPatientContext(patient);
    recordRecentItem({
        type: 'patient',
        id: patient.patient_id,
        label: patient.full_name,
        sub: `${patient.uhid || ('UHID-' + patient.patient_id)} · ${patient.phone || ''}`,
        tab: currentTab || 'patients',
        patient
    });
    const m = document.getElementById('globalSearchModal');
    if (m) m.classList.remove('show');
    showToast(`Selected patient: ${patient.full_name}`);
}
window.handleSelectSearchResult = handleSelectSearchResult;

// Overflow "..." dropdown menu helper and primary form focus helper
window.closeAllOverflowMenus = function() {
    document.querySelectorAll('.overflow-dropdown.open').forEach(dd => dd.classList.remove('open'));
};

window.toggleOverflowMenu = function(btn, e) {
    if (e) e.stopPropagation();
    const wrap = btn.closest('.overflow-menu-wrap');
    const dd = wrap ? wrap.querySelector('.overflow-dropdown') : null;
    if (!dd) return;
    const wasOpen = dd.classList.contains('open');
    window.closeAllOverflowMenus();
    if (!wasOpen) dd.classList.add('open');
};

window.hmsFocusTabForm = function(tabId, focusFieldId, resetFnName) {
    if (currentTab !== tabId) switchTab(tabId);
    setTimeout(() => {
        if (resetFnName && typeof window[resetFnName] === 'function') {
            window[resetFnName]();
        }
        const el = focusFieldId ? document.getElementById(focusFieldId) : null;
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            el.focus();
        }
    }, 80);
};

window.addEventListener('click', (e) => {
    if (!e.target.closest('.overflow-menu-wrap')) {
        window.closeAllOverflowMenus();
    }
});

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
    const prof = window.HMS_HOSPITAL_PROFILE || {};
    const hospName = escapeHtml((prof.hospital_name || 'Hospital Management System').toUpperCase());
    const hospMeta = escapeHtml([prof.address, prof.phone ? `Tel: ${prof.phone}` : '', prof.registration_no ? `Reg: ${prof.registration_no}` : ''].filter(Boolean).join(' • ') || 'Outpatient Clinical Consultation');
    const html = `
        <div class="print-header">
            <div>
                <h1 class="print-hospital-name">${hospName}</h1>
                <div class="print-hospital-sub">${hospMeta}</div>
                <span class="print-nabh-tag">Clinical Documentation &amp; Q07 Verified</span>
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
            <div class="print-allergy-alert">ALLERGIES RECORDED: ${escapeHtml(p.allergies || 'None Documented')}</div>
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
            <strong>Doctor Clinical Advice:</strong> Complete prescribed course as directed. In case of any adverse reaction, discontinue immediately and contact hospital emergency.<br>
            <strong style="display:inline-block; margin-top:6px;">Medicines to be purchased from the pharmacy of the patient's choice</strong>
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
function renderTableEmptyRow(tbody, colspan, title, hint = '') {
    if (!tbody) return;
    const html = (window.hmsUiPolish && typeof window.hmsUiPolish.renderEmptyStateHtml === 'function')
        ? window.hmsUiPolish.renderEmptyStateHtml(title, hint)
        : escapeHtml(title);
    tbody.innerHTML = `<tr><td colspan="${colspan}" class="empty-state-cell">${html}</td></tr>`;
}

window.hmsLoadVisitors = async function() {
    try {
        const res = await fetch('/api/visitors');
        const tbody = document.getElementById('visitorsTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 7, 'No active visitor passes issued', 'Issue a visitor pass from the form on the left.');
            return;
        }
        tbody.innerHTML = list.map(v => `
            <tr>
                <td><strong>#VIS-${String(v.visitor_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(v.visitor_name)}</td>
                <td>${escapeHtml(v.patient_name || 'Inpatient')}</td>
                <td><span class="badge badge-info">${escapeHtml(v.room_number || 'Reception')}</span></td>
                <td>${escapeHtml(v.check_in_time || '-')}</td>
                <td><span class="badge ${v.status === 'Checked In' ? 'badge-success' : 'badge-neutral'}">${escapeHtml(v.status)}</span></td>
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
        patient_uhid: (document.getElementById('vis-patient-input')?.value || '').trim(),
        visitor_name: (document.getElementById('vis-name')?.value || '').trim(),
        phone: (document.getElementById('vis-phone')?.value || '').trim(),
        relation: (document.getElementById('vis-relation')?.value || 'Visitor').trim()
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
            const err = await res.json().catch(() => ({}));
            showToast(err.error || 'Failed to issue visitor pass', true);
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
        const res = await fetch('/api/triage/queue');
        if (!res.ok) return;
        const data = await res.json();
        const list = Array.isArray(data) ? data : (data.queue || []);
        const tbody = document.getElementById('triageTableBody');
        if (!tbody) return;
        if (!list.length) {
            renderTableEmptyRow(tbody, 6, 'Triage queue is currently empty', 'New arrival assessments appear here immediately.');
            return;
        }
        tbody.innerHTML = list.map(t => `
            <tr>
                <td>${escapeHtml(t.created_at || t.arrival_time || 'Just now')}</td>
                <td><strong>${escapeHtml(t.patient_name || 'Patient')}</strong></td>
                <td><span class="badge ${String(t.category || t.tier || '').includes('Red') || String(t.category || '').includes('1') ? 'badge-danger' : String(t.category || t.tier || '').includes('Yellow') || String(t.category || '').includes('2') ? 'badge-warning' : 'badge-info'}">${escapeHtml(t.category || t.tier || 'Routine')}</span></td>
                <td>BP: ${escapeHtml(t.bp || '-')} | HR: ${escapeHtml(String(t.pulse || '-'))} | SpO2: ${escapeHtml(String(t.spo2 || '-'))}%</td>
                <td>${escapeHtml(t.chief_complaint || t.complaints || '-')}</td>
                <td>${escapeHtml(t.nurse_name || 'Triage Desk')}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsSaveTriage = async function(e) {
    e.preventDefault();
    const bpParts = String(document.getElementById('tr-bp')?.value || '120/80').split('/');
    const payload = {
        systolic: parseInt(bpParts[0], 10) || 120,
        diastolic: parseInt(bpParts[1], 10) || 80,
        pulse: parseInt(document.getElementById('tr-pulse')?.value || '76', 10) || 76,
        spo2: parseInt(document.getElementById('tr-spo2')?.value || '98', 10) || 98,
        temperature: parseFloat(document.getElementById('tr-temp')?.value || '98.6') || 98.6
    };
    try {
        const res = await fetch('/api/triage/evaluate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const evalRes = await res.json();
            showToast(`Triage evaluated: ${evalRes.tier || 'Recorded'}`);
            document.getElementById('triage-form')?.reset();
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
        const pidEl = document.getElementById('enc-patient-id');
        const plblEl = document.getElementById('enc-patient-label');
        if (pidEl) pidEl.value = pat.patient_id;
        if (plblEl) plblEl.value = `${pat.full_name} (UHID-2026-${String(pat.patient_id).padStart(4, '0')})`;
        window._lastLoadedEncounters = data.encounters || [];
        container.innerHTML = `
            <div style="background:var(--color-bg-subtle); padding:16px; border-radius:4px; margin-bottom:16px; border:1px solid var(--color-bg-muted); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div>
                    <h3 style="margin:0 0 4px 0;">${escapeHtml(pat.full_name)} (${escapeHtml(pat.gender || '-')}, Age ${new Date().getFullYear() - (pat.dob ? new Date(pat.dob).getFullYear() : 1995)})</h3>
                    <div style="font-size:12px; color:var(--color-text-muted);" class="mono-num">UHID-2026-${String(pat.patient_id).padStart(4, '0')} | Blood: <strong>${escapeHtml(pat.blood_group || '-')}</strong> | Allergies: <strong style="color:${pat.allergies !== 'None' ? 'var(--color-danger)' : 'var(--color-ok)'};">${escapeHtml(pat.allergies || 'None')}</strong></div>
                </div>
                <button class="btn btn-primary btn-sm" onclick="bannerAction('prescribe')">+ New Prescription</button>
            </div>
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:16px;">
                <div class="card">
                    <h4>SOAP &amp; Specialty Consultations</h4>
                    ${(data.encounters || []).length === 0 ? '<p style="color:var(--color-text-muted); font-size:12px;">No encounters recorded.</p>' : (data.encounters || []).map((e, idx) => {
                        const sdata = (e.specialty_data && typeof e.specialty_data === 'object') ? e.specialty_data : {};
                        const sEntries = Object.entries(sdata).filter(([, v]) => v !== '' && v !== null && v !== undefined);
                        const specHtml = sEntries.length ? `<div style="margin-top:6px; padding:6px 8px; border-left:2px solid var(--color-primary); background:var(--color-bg-surface); font-size:11px;">${sEntries.map(([k, v]) => `<div><strong>${escapeHtml(k.replace(/_/g, ' '))}:</strong> ${escapeHtml(String(v))}</div>`).join('')}</div>` : '';
                        return `
                        <div style="background:var(--color-bg-subtle); border:1px solid var(--color-bg-muted); padding:10px; border-radius:4px; margin-bottom:8px; font-size:12px;">
                            <div style="display:flex; justify-content:space-between; align-items:center; color:var(--color-text-muted); margin-bottom:4px;">
                                <span class="mono-num">${escapeHtml(e.encounter_date || '')} · <span class="badge badge-info">${escapeHtml(e.specialty || 'General SOAP')}</span></span>
                                <button type="button" class="btn btn-secondary btn-sm" style="padding:2px 8px; font-size:11px;" onclick="window.hmsPrintEncounter(${idx})">Print Note</button>
                            </div>
                            <div style="font-weight:600; color:var(--color-primary); margin-top:2px;">Diagnosis: ${escapeHtml(e.diagnosis)} (${escapeHtml(e.doctor_name || 'Attending')})</div>
                            ${Array.isArray(e.diagnoses) && e.diagnoses.length > 1 ? `<div style="margin-top:2px;font-size:11px;color:var(--color-text-muted);">Coded/Additional: ${e.diagnoses.map(d => `<span class="badge badge-neutral">${escapeHtml(d.diagnosis_text)}${d.icd10_code ? ` (${escapeHtml(d.icd10_code)})` : ''}</span>`).join(' ')}</div>` : ''}
                            <div style="margin-top:2px;"><strong>Subjective:</strong> ${escapeHtml(e.chief_complaint)}</div>
                            ${e.plan ? `<div style="margin-top:2px; color:var(--color-ok);"><strong>Plan:</strong> ${escapeHtml(e.plan)}</div>` : ''}
                            ${e.follow_up ? `<div style="margin-top:3px; font-size:11px;"><strong>Follow-up Due:</strong> <span class="mono-num">${escapeHtml(e.follow_up.due_date)}</span> <span class="badge badge-info">${escapeHtml(e.follow_up.status)}</span></div>` : ''}
                            ${specHtml}
                        </div>`;
                    }).join('')}
                </div>
                <div class="card">
                    <h4>Active Medications &amp; Labs</h4>
                    <div style="font-weight:600; font-size:12px; margin-bottom:6px; color:var(--color-text-muted);">Prescriptions</div>
                    ${(data.prescriptions || []).length === 0 ? '<p style="color:var(--color-text-muted); font-size:12px;">No prescriptions.</p>' : (data.prescriptions || []).map(rx => `
                        <div style="padding:6px 0; border-bottom:1px solid var(--color-bg-muted); font-size:12px; display:flex; justify-content:space-between; align-items:center;">
                            <div><strong>${escapeHtml(rx.medicine_name)}</strong> - ${escapeHtml(rx.dosage)} (${escapeHtml(rx.frequency)})</div>
                            <button class="btn btn-sm btn-secondary" style="padding:2px 6px; font-size:10px;" onclick="printPrescriptionSlip(${JSON.stringify(rx).replace(/"/g, '&quot;')})">Print Rx</button>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    } catch(e) {}
};

window.hmsResetEmrView = function() {
    const inp = document.getElementById('emrSearchPatientInput');
    if (inp) { inp.value = ''; inp.focus(); }
    const cont = document.getElementById('emrTimelineContainer');
    if (cont && window.hmsUiPolish) {
        cont.innerHTML = window.hmsUiPolish.renderEmptyStateHtml(
            '360° Medical Record Timeline',
            'Search a patient above or press / to open your Recent patients.',
            'Search / Recent patients',
            'openGlobalSearch()'
        );
    }
};

window.hmsSearchEmrTimeline = async function() {
    const val = (document.getElementById('emrSearchPatientInput')?.value || '').trim();
    const cont = document.getElementById('emrTimelineContainer');
    if (val) {
        if (cont) cont.innerHTML = '<div class="card" style="padding:18px;"><div class="skeleton-block skeleton-line"></div><div class="skeleton-block skeleton-line short"></div></div>';
        try {
            const res = await fetch(`/api/patients?q=${encodeURIComponent(val)}`);
            const matches = res.ok ? await res.json() : [];
            if (Array.isArray(matches) && matches.length > 0) {
                const p = matches[0];
                selectPatientContext(p);
                recordRecentItem({ type: 'patient', id: p.patient_id, label: p.full_name, sub: `${p.uhid || ''} · ${p.phone || ''}`, tab: 'emr', patient: p });
                await window.hmsLoadPatientTimeline(p.patient_id);
                if (cont && !cont.querySelector('.emr-back-bar')) {
                    const bar = document.createElement('div');
                    bar.className = 'emr-back-bar';
                    bar.style.cssText = 'display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;';
                    bar.innerHTML = `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsResetEmrView()">← Back to list</button><span style="font-size:12px; color:var(--color-text-muted); font-family:var(--font-family-mono);">Medical records / ${escapeHtml(p.full_name)}</span>`;
                    cont.insertBefore(bar, cont.firstChild);
                }
                return;
            }
        } catch (_) {}
    }
    if (window.currentPatientContext) {
        await window.hmsLoadPatientTimeline(window.currentPatientContext.patient_id);
        if (cont && !cont.querySelector('.emr-back-bar')) {
            const bar = document.createElement('div');
            bar.className = 'emr-back-bar';
            bar.style.cssText = 'display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;';
            bar.innerHTML = `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsResetEmrView()">← Back to list</button><span style="font-size:12px; color:var(--color-text-muted); font-family:var(--font-family-mono);">Medical records / ${escapeHtml(window.currentPatientContext.full_name || 'Patient')}</span>`;
            cont.insertBefore(bar, cont.firstChild);
        }
    } else {
        showToast('Enter a patient name/UHID or pick from / Global Search.', true);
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
        const tbody = document.getElementById('icuTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No ICU flowsheet logs recorded yet', 'Admitted ICU beds will display ventilator and vitals logs here.');
            return;
        }
        tbody.innerHTML = list.map(l => `
            <tr>
                <td>${escapeHtml(l.logged_at)}</td>
                <td><strong>${escapeHtml(l.patient_name || 'Patient')}</strong> (${escapeHtml(l.room_number || 'ICU')})</td>
                <td>${escapeHtml(String(l.heart_rate ?? '-'))}</td>
                <td>${escapeHtml(String(l.bp_systolic ?? '-'))}/${escapeHtml(String(l.bp_diastolic ?? '-'))} (${escapeHtml(String(l.map_bp || '-'))})</td>
                <td>${escapeHtml(String(l.spo2 ?? '-'))}</td>
                <td>${escapeHtml(l.vent_mode || 'Room Air')} / ${l.fio2 ?? 21}%</td>
                <td>${escapeHtml(l.inotropes || 'None')}</td>
                <td>${l.gcs_score ? `${l.gcs_score}/15` : '-'}</td>
                <td>${l.urine_output_ml ?? 0} mL</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadOt = async function() {
    try {
        const res = await fetch('/api/ot');
        const tbody = document.getElementById('otTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        const kpiBar = document.getElementById('otOverviewKpiBar');
        if (kpiBar) {
            const rows = Array.isArray(list) ? list : [];
            const sched = rows.filter(r => r.status === 'Scheduled').length;
            const prog = rows.filter(r => r.status === 'In Progress').length;
            const done = rows.filter(r => r.status === 'Completed').length;
            const verified = rows.filter(r => Number(r.pre_op_checklist_ok) === 1).length;
            const pct = rows.length ? Math.round((verified / rows.length) * 100) : 0;
            kpiBar.innerHTML = `
                <div class="stat-card"><span class="stat-label">Total OT Cases</span><span class="stat-value">${rows.length}</span></div>
                <div class="stat-card amber"><span class="stat-label">Scheduled</span><span class="stat-value">${sched}</span></div>
                <div class="stat-card teal"><span class="stat-label">In Progress</span><span class="stat-value">${prog}</span></div>
                <div class="stat-card green"><span class="stat-label">Completed</span><span class="stat-value">${done}</span></div>
                <div class="stat-card"><span class="stat-label">WHO Checklist</span><span class="stat-value">${pct}%</span></div>
            `;
        }
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No surgical procedures scheduled today', 'Scheduled OT theatre cases and WHO safety checklists appear here.');
            return;
        }
        const canManageOt = hasFinePerm('ot.schedule.manage');
        const canChecklist = hasFinePerm('ot.checklist.manage') || hasFinePerm('ot.checklist.fill');
        tbody.innerHTML = list.map(o => `
            <tr>
                <td><strong style="color:#0f766e;">${escapeHtml(o.theatre_name || o.ot_room || 'OT-1')}</strong></td>
                <td>${escapeHtml(o.scheduled_time || o.scheduled_start || '-')}</td>
                <td>${escapeHtml(o.patient_name || 'Inpatient')}</td>
                <td><strong>${escapeHtml(o.procedure_name)}</strong></td>
                <td>${escapeHtml(o.surgeon_name || 'Lead Surgeon')}</td>
                <td>${escapeHtml(o.anaesthetist_name || o.anesthetist_name || 'Anaesthetist')}</td>
                <td><span class="badge ${o.pre_op_checklist_ok ? 'badge-success' : 'badge-warning'}">${o.pre_op_checklist_ok ? '✓ Sign In Verified' : 'Pending'}</span></td>
                <td><span class="badge ${hmsStatusBadgeClass(o.status)}">${escapeHtml(o.status)}</span></td>
                <td>
                    <div style="display:inline-flex; gap:4px; flex-wrap:wrap;">
                        ${canChecklist ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsConfirmOtChecklist(${o.ot_id})">Checklist</button>` : ''}
                        ${canManageOt && o.status !== 'Completed' && o.status !== 'Cancelled' ? `
                            <button type="button" class="btn btn-sm btn-primary" onclick="window.hmsUpdateOtStatus(${o.ot_id}, 'In Progress')">Start</button>
                            <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsUpdateOtStatus(${o.ot_id}, 'Completed')">Complete</button>
                            <button type="button" class="btn btn-sm btn-danger" onclick="window.hmsUpdateOtStatus(${o.ot_id}, 'Cancelled')">Cancel</button>
                        ` : ''}
                    </div>
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsUpdateOtStatus = async function(otId, newStatus) {
    let reason = '';
    if (newStatus === 'Cancelled') {
        reason = (window.prompt('Cancellation reason:') || '').trim();
        if (!reason) return;
    }
    const res = await fetch(`/api/ot/schedules/${otId}/status`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus, reason })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(`OT #${otId} marked ${newStatus}`);
        window.hmsLoadOt();
    } else {
        showToast(data.error || 'Failed to update OT schedule', true);
    }
};

window.hmsLoadRadiology = async function() {
    try {
        const res = await fetch('/api/radiology/orders');
        const tbody = document.getElementById('radiologyTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No radiology imaging orders pending', 'Diagnostic imaging requests appear here once ordered.');
            return;
        }
        tbody.innerHTML = list.map(r => `
            <tr>
                <td><strong>#RAD-${String(r.order_id).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(r.patient_name || 'Patient')}</td>
                <td><span class="badge badge-info" style="font-weight:bold;">${escapeHtml(r.modality)}</span></td>
                <td>${escapeHtml(r.body_part)}</td>
                <td>${escapeHtml(r.ordering_doctor_name || r.ordered_by || 'Doctor')}</td>
                <td>${escapeHtml(r.radiologist_name || 'Pending Assignment')}</td>
                <td><span class="badge ${r.status === 'Reported' ? 'badge-success' : 'badge-warning'}">${escapeHtml(r.status)}</span></td>
                <td style="font-size:12px; max-width:250px;">${escapeHtml(r.findings || r.clinical_indication || 'Scan interpretation pending')}</td>
                <td>
                    ${r.status === 'Reported' ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsOpenSimulatedDicom(${r.order_id})">Image viewer ${window.hmsSimBadge ? window.hmsSimBadge('dicom_viewer') : ''}</button>` : (hasFinePerm('diagnostics.radiology.report') ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsOpenRadiologyReportModal(${r.order_id})">Report</button>` : '')}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadLab = async function() {
    try {
        const res = await fetch('/api/lab-tests');
        if (!res.ok) return;
        const raw = await res.json();
        const tbody = document.getElementById('labTableBody');
        if (!tbody) return;
        const labRank = (st) => {
            const s = String(st || '').toLowerCase();
            if (s === 'collected' || s === 'processing') return 1;
            if (s === 'paid' || s === 'sample pending') return 2;
            if (s === 'verified') return 3;
            if (s === 'ordered' || s === 'billing pending' || s === 'pending') return 4;
            if (s === 'released' || s === 'completed') return 5;
            return 3;
        };
        const list = Array.isArray(raw) ? [...raw].sort((a, b) => labRank(a.status) - labRank(b.status)) : [];
        if (list.length === 0) {
            const msg = window.hmsUiPolish
                ? window.hmsUiPolish.renderEmptyStateHtml(
                    'No laboratory orders in queue',
                    'Order a diagnostic investigation or switch roles to review patient requests.',
                    'New lab test',
                    'window.hmsOpenLabOrderModal && window.hmsOpenLabOrderModal()'
                )
                : 'No lab orders found.';
            tbody.innerHTML = `<tr><td colspan="9">${msg}</td></tr>`;
            return;
        }
        const canEditLab = hasFinePerm('diagnostics.sample.collect') || hasFinePerm('diagnostics.result.enter') || hasFinePerm('diagnostics.result.verify') || hasFinePerm('diagnostics.result.release');
        tbody.innerHTML = list.map(l => {
            const st = l.status || 'Ordered';
            let actionBtn = `<button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsPrintLabReport(${l.test_id})">Report</button>`;
            if (canEditLab) {
                if (['Paid', 'Sample Pending'].includes(st)) {
                    actionBtn = `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsCollectLabSample(${l.test_id})">Collect sample</button>`;
                } else if (['Ordered', 'Billing Pending', 'Pending'].includes(st)) {
                    actionBtn = `<button type="button" class="btn btn-secondary btn-sm" disabled title="SR-LAB-05: Linked bill must be Paid before sample collection">Awaiting billing</button>`;
                } else if (st === 'Collected') {
                    actionBtn = `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsAcceptLabSample(${l.test_id})">Receive in lab</button> <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsOpenLabResultEntry(${l.test_id}, '${escapeHtml(l.test_name).replace(/'/g, "\\'")}', '${escapeHtml(l.unit || '')}')">Enter result</button>`;
                } else if (st === 'Accepted') {
                    actionBtn = `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsOpenLabResultEntry(${l.test_id}, '${escapeHtml(l.test_name).replace(/'/g, "\\'")}', '${escapeHtml(l.unit || '')}')">Enter result</button>`;
                } else if (st === 'Processing') {
                    actionBtn = l.result_value !== null && l.result_value !== undefined
                        ? `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsVerifyLabOrder(${l.test_id})">Verify</button>`
                        : `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsOpenLabResultEntry(${l.test_id}, '${escapeHtml(l.test_name).replace(/'/g, "\\'")}', '${escapeHtml(l.unit || '')}')">Enter result</button>`;
                } else if (st === 'Verified') {
                    actionBtn = `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsReleaseLabOrder(${l.test_id})">Release</button>`;
                }
            }
            const refText = (l.ref_min !== null && l.ref_max !== null) ? `${l.ref_min}-${l.ref_max} ${l.unit || ''}`.trim() : (l.reference_range || '-');
            return `
            <tr data-record-type="lab" data-record-id="${l.test_id}" data-record-name="${escapeHtml(l.test_name)} · ${escapeHtml(l.patient_name || '')}" data-status="${escapeHtml(st)}">
                <td><span class="mono-num" style="font-weight:600;">#LAB-${String(l.test_id).padStart(4, '0')}</span></td>
                <td>${escapeHtml(l.patient_name || 'Patient')}</td>
                <td><strong>${escapeHtml(l.test_name)}</strong></td>
                <td><span class="badge ${hmsStatusBadgeClass(st)}">${escapeHtml(st)}</span></td>
                <td><strong class="mono-num">${l.result_value !== null && l.result_value !== undefined ? `${escapeHtml(l.result_value)} ${escapeHtml(l.unit || '')}` : 'Pending'}</strong></td>
                <td>${escapeHtml(l.category || 'Laboratory')}</td>
                <td class="mono-num" style="font-size:12px; color:var(--color-text-muted);">${escapeHtml(refText)}</td>
                <td>${escapeHtml(l.verified_by || 'Pending verification')}</td>
                <td>
                    <div style="display:inline-flex; gap:4px; align-items:center; flex-wrap:wrap;">
                        ${actionBtn}
                        <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsPrintLabBarcode && window.hmsPrintLabBarcode(${l.test_id})" title="Print Specimen Barcode Label">Barcode</button>
                    </div>
                </td>
            </tr>`;
        }).join('');
    } catch(e) {}
};

window.hmsCollectLabSample = async function(testId) {
    try {
        const res = await fetch(`/api/lab-tests/${testId}/collect`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            showToast(data.error || 'Cannot collect sample yet (verify bill payment first)', true);
            return;
        }
        showToast(`Sample collected for #LAB-${String(testId).padStart(4, '0')}`);
        window.hmsLoadLab();
    } catch (_) {
        showToast('Network error collecting sample', true);
    }
};

window.hmsAcceptLabSample = async function(testId) {
    try {
        const res = await fetch(`/api/lab-tests/${testId}/accept`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            showToast(data.error || 'Cannot receive sample in lab', true);
            return;
        }
        showToast(`Sample received in lab for #LAB-${String(testId).padStart(4, '0')}`);
        window.hmsLoadLab();
    } catch (_) {
        showToast('Network error receiving sample', true);
    }
};

window.hmsOpenLabResultEntry = function(testId, testName, unit) {
    const modal = document.getElementById('labResultEntryModal');
    if (!modal) return;
    document.getElementById('lr-test-id').value = String(testId);
    document.getElementById('labResultModalTitle').textContent = `Enter Result · ${testName}`;
    document.getElementById('lr-ref-hint').textContent = unit ? `Expected unit: ${unit}` : 'Enter numeric measurement';
    document.getElementById('lr-result-val').value = '';
    document.getElementById('lr-notes').value = '';
    modal.classList.add('show');
    setTimeout(() => document.getElementById('lr-result-val')?.focus(), 50);
};

window.hmsSubmitLabResult = async function(e) {
    e.preventDefault();
    const testId = document.getElementById('lr-test-id').value;
    const val = parseFloat(document.getElementById('lr-result-val').value);
    const notes = document.getElementById('lr-notes').value.trim();
    const res = await fetch(`/api/lab-tests/${testId}/result`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ result_value: val, notes })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        showToast(data.error || 'Failed to save lab result', true);
        return;
    }
    document.getElementById('labResultEntryModal')?.classList.remove('show');
    showToast('Lab result saved. Ready to verify.');
    window.hmsLoadLab();
};

window.hmsVerifyLabOrder = async function(testId) {
    const res = await fetch(`/api/lab-tests/${testId}/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        showToast(data.error || 'Cannot verify order yet', true);
        return;
    }
    showToast(`#LAB-${String(testId).padStart(4, '0')} verified`);
    window.hmsLoadLab();
};

window.hmsReleaseLabOrder = async function(testId) {
    const res = await fetch(`/api/lab-tests/${testId}/release`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        showToast(data.error || 'Cannot release report before verification', true);
        return;
    }
    showToast(`Report released for #LAB-${String(testId).padStart(4, '0')}`);
    window.hmsLoadLab();
};

window.hmsLoadBloodBank = async function() {
    try {
        const invRes = await fetch('/api/blood-bank/inventory');
        const inv = await invRes.json();
        const invTbody = document.getElementById('bloodInventoryTableBody');
        if (invTbody) {
            invTbody.innerHTML = inv.map(i => {
                const comp = i.component_type || i.component || 'Whole Blood';
                const units = i.units_available ?? 1;
                return `
                <tr>
                    <td><strong style="color:#b91c1c;">${escapeHtml(i.blood_group || '-')}</strong></td>
                    <td>${escapeHtml(comp)}</td>
                    <td><span class="badge ${units > 5 ? 'badge-success' : 'badge-danger'}">${units} Units</span></td>
                    <td style="font-size:12px; color:#64748b;">${escapeHtml(i.expiry_date || '35 Days')}</td>
                </tr>`;
            }).join('');
        }

        const reqRes = await fetch('/api/blood-bank/requests');
        const reqTbody = document.getElementById('bloodRequestsTableBody');
        if (reqTbody && reqRes.ok) {
            const reqs = await reqRes.json();
            if (!Array.isArray(reqs) || !reqs.length) {
                renderTableEmptyRow(reqTbody, 7, 'No pending blood cross-match requests', 'New ward or OT blood component requests appear here.');
            } else {
                reqTbody.innerHTML = reqs.map(r => `
                <tr>
                    <td>#BB-${r.request_id}</td>
                    <td>${escapeHtml(r.patient_name || 'Patient')}</td>
                    <td><strong style="color:#b91c1c;">${escapeHtml(r.blood_group)}</strong></td>
                    <td>${r.units_requested}</td>
                    <td><span class="badge ${String(r.urgency || '').includes('STAT') ? 'badge-danger' : 'badge-warning'}">${escapeHtml(r.urgency || 'Routine')}</span></td>
                    <td><span class="badge badge-success">${escapeHtml(r.status)}</span></td>
                    <td>${hasFinePerm('diagnostics.bloodbank.manage') ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsIssueBloodUnit(${r.request_id})">Issue Unit</button>` : '-'}</td>
                </tr>
            `).join('');
            }
        }
    } catch(e) {}
};

window.hmsLoadTransfers = async function() {
    try {
        const res = await fetch('/api/transfers');
        const tbody = document.getElementById('transfersTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No bed or ward transfers recorded yet', 'Inpatient room transfers appear here.');
            return;
        }
        tbody.innerHTML = list.map(t => `
            <tr>
                <td>#TR-${t.transfer_id}</td>
                <td>${escapeHtml(t.patient_name || 'Patient')}</td>
                <td>${escapeHtml(t.from_room)}</td>
                <td><strong style="color:#0f766e;">${escapeHtml(t.to_room)}</strong></td>
                <td>${escapeHtml(t.reason)}</td>
                <td>${escapeHtml(t.authorized_by || 'Ward Sister')}</td>
                <td>${escapeHtml(t.transferred_at)}</td>
                <td><span class="badge badge-success">${escapeHtml(t.status || 'Completed')}</span></td>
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
        const tbody = document.getElementById('dischargeSummariesTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        const discharged = Array.isArray(list) ? list.filter(a => a.status === 'Discharged') : [];
        if (!discharged.length) {
            renderTableEmptyRow(tbody, 8, 'No finalized discharge summaries yet', 'Completed inpatient discharges will appear here for printing.');
            return;
        }
        tbody.innerHTML = discharged.map(a => `
            <tr>
                <td>#ADM-${a.admission_id}</td>
                <td><strong>${escapeHtml(a.patient_name)}</strong></td>
                <td>${a.admission_date}</td>
                <td>${a.discharge_date || 'Today'}</td>
                <td>${escapeHtml(a.diagnosis || 'Acute Condition Resolved')}</td>
                <td style="font-size:12px;">Follow-up in 1 week</td>
                <td><span class="badge badge-success">Cleared</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsPrintDischargeSummary(${a.admission_id})">Print Summary</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

// Dispensary & pharmacy purchase orders removed (pharmacy dispensing is out of scope in this version)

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
                <td>${hasFinePerm('support.inventory.issue') || hasFinePerm('support.store.manage') ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsOpenStoreIssueModal(${i.item_id}, '${escapeHtml(i.item_name).replace(/'/g, "\\'")}')">Issue to Ward</button>` : '-'}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadAdvances = async function() {
    try {
        const res = await fetch('/api/finance/advance-deposits');
        const tbody = document.getElementById('advancesTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No advance deposits recorded yet', 'Inpatient security deposits and receipts appear here.');
            return;
        }
        tbody.innerHTML = list.map(a => `
            <tr>
                <td><strong>#ADV-${String(a.deposit_id ?? a.receipt_id ?? 0).padStart(4, '0')}</strong></td>
                <td>${escapeHtml(a.patient_name || 'Inpatient')}</td>
                <td>${a.admission_id ? `#ADM-${a.admission_id}` : 'OPD'}</td>
                <td><strong>₹${Number(a.amount || 0).toLocaleString('en-IN')}</strong></td>
                <td><span class="badge badge-info">${escapeHtml(a.payment_method || a.payment_mode || 'Cash')}</span></td>
                <td>${escapeHtml(a.received_by || a.collected_by || 'Cashier Desk')}</td>
                <td>${escapeHtml(a.receipt_date || a.created_at || '-')}</td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsPrintAdvanceReceipt(${a.deposit_id ?? a.receipt_id ?? 0})">Print Receipt</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadInsurance = async function() {
    try {
        const res = await fetch('/api/finance/insurance-claims');
        const tbody = document.getElementById('insuranceClaimsTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 10, 'No TPA / insurance claims filed yet', 'Cashless pre-authorizations and claims appear here.');
            return;
        }
        tbody.innerHTML = list.map(c => `
            <tr>
                <td><strong>${escapeHtml(c.claim_number || `#CLM-${c.claim_id}`)}</strong></td>
                <td>${escapeHtml(c.patient_name || 'Patient')}</td>
                <td>${escapeHtml(c.tpa_name || c.tpa_company || '-')}</td>
                <td>${escapeHtml(c.payer_type || c.coverage_provider || '-')} ${c.card_or_policy_masked ? `<br><small>${escapeHtml(c.card_or_policy_masked)}</small>` : ''}</td>
                <td>${escapeHtml(c.policy_number || '-')}</td>
                <td>₹${Number(c.claim_amount ?? c.estimated_amount ?? 0).toLocaleString('en-IN')}</td>
                <td>₹${Number(c.approved_amount || 0).toLocaleString('en-IN')}</td>
                <td><span class="badge badge-success">${escapeHtml(c.pre_auth_status || 'Pending')}</span></td>
                <td><span class="badge badge-info">${escapeHtml(c.claim_status || 'Submitted')}</span></td>
                <td>${hasFinePerm('insurance.claims.manage') ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsOpenClaimSettleModal(${c.claim_id})">Manage</button>` : '-'}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadHousekeeping = async function() {
    try {
        const res = await fetch('/api/support/housekeeping');
        const tbody = document.getElementById('housekeepingTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No housekeeping tasks queued', 'Room sanitization and bed turnaround requests appear here.');
            return;
        }
        tbody.innerHTML = list.map(h => `
            <tr>
                <td>#HK-${h.task_id}</td>
                <td><strong style="color:#0f766e;">${escapeHtml(h.room_number || h.area_name || 'Ward Area')}</strong></td>
                <td>${escapeHtml(h.task_type)}</td>
                <td>${escapeHtml(h.assigned_to || h.assigned_cleaner || 'Sanitation Team')}</td>
                <td><span class="badge ${h.priority === 'Immediate' || h.priority === 'Urgent' || h.priority === 'High' ? 'badge-danger' : 'badge-info'}">${escapeHtml(h.priority)}</span></td>
                <td>${escapeHtml(h.requested_at || '-')}</td>
                <td>${escapeHtml(h.completed_at || '-')}</td>
                <td><span class="badge ${h.status === 'Completed' ? 'badge-success' : 'badge-warning'}">${escapeHtml(h.status)}</span></td>
                <td>${hasFinePerm('support.housekeeping.manage') && h.status !== 'Completed' ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsCompleteHousekeeping(${h.task_id})">Mark Ready</button>` : (h.status === 'Completed' ? '✓ Ready' : '-')}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadDietetics = async function() {
    try {
        const res = await fetch('/api/support/diet-orders');
        const tbody = document.getElementById('dieteticsTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No therapeutic diet orders active', 'Inpatient nutrition prescriptions appear here.');
            return;
        }
        tbody.innerHTML = list.map(d => `
            <tr>
                <td>#DIET-${d.order_id}</td>
                <td><strong>${escapeHtml(d.patient_name || 'Inpatient')}</strong> (${escapeHtml(d.room_number || 'Ward')})</td>
                <td><span class="badge badge-info">${escapeHtml(d.diet_type)}</span></td>
                <td>${d.calories_kcal ?? d.calorie_target ?? 1800} kcal</td>
                <td style="font-size:12px; color:#b91c1c;">${escapeHtml(d.dietitian_notes || d.allergies || d.special_instructions || 'Standard Clinical Plan')}</td>
                <td><span class="badge badge-success">${escapeHtml(d.status || d.kitchen_status || 'Ordered')}</span></td>
                <td>${escapeHtml(d.delivery_date || d.delivered_at || '-')}</td>
                <td>${(hasFinePerm('support.dietetics.manage') || hasFinePerm('support.diet.request')) && d.status !== 'Delivered' ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsAcknowledgeDiet(${d.order_id})">Acknowledge</button>` : '✓ Delivered'}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadAmbulance = async function() {
    try {
        const res = await fetch('/api/support/ambulance-trips');
        const tbody = document.getElementById('ambulanceTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No active ambulance dispatch trips', 'Emergency ambulance runs and transfers appear here.');
            return;
        }
        tbody.innerHTML = list.map(a => `
            <tr>
                <td>#AMB-${a.trip_id}</td>
                <td><strong>${escapeHtml(a.vehicle_number || a.vehicle_reg || '-')}</strong></td>
                <td><span class="badge badge-danger">${escapeHtml(a.trip_type || a.vehicle_type || '-')}</span></td>
                <td>${escapeHtml(a.driver_name)}</td>
                <td>${escapeHtml(a.drop_location || a.destination || '-')}</td>
                <td>${escapeHtml(a.dispatch_time || a.dispatched_time || '-')}</td>
                <td>${escapeHtml(a.paramedic_name || 'Paramedic')}</td>
                <td><span class="badge badge-warning">${escapeHtml(a.status)}</span></td>
                <td>${escapeHtml(a.notes || a.status || 'Dispatched')}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadBiomedical = async function() {
    try {
        const res = await fetch('/api/support/biomedical');
        const tbody = document.getElementById('biomedicalTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No biomedical equipment assets registered', 'Calibration schedules and asset inventory appear here.');
            return;
        }
        tbody.innerHTML = list.map(b => `
            <tr>
                <td><strong>${escapeHtml(b.asset_tag || `#BM-${b.equip_id}`)}</strong></td>
                <td><strong>${escapeHtml(b.equipment_name)}</strong></td>
                <td>${escapeHtml(b.department_name || b.department || b.location || '-')}</td>
                <td style="font-family:monospace; font-size:12px;">${escapeHtml(b.serial_number)}</td>
                <td>${escapeHtml(b.calibration_due || b.calibration_due_date || '-')}</td>
                <td>${escapeHtml(b.last_service_date || b.last_maintenance_date || '-')}</td>
                <td><span class="badge badge-success">${escapeHtml(b.status)}</span></td>
                <td>${hasFinePerm('support.biomedical.manage') ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsVerifyBiomedicalCert(${b.equip_id})">Cert</button>` : '-'}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadFacility = async function() {
    try {
        const res = await fetch('/api/support/facility-tickets');
        const tbody = document.getElementById('facilityTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No open facility maintenance tickets', 'Infrastructure and biomedical tickets appear here.');
            return;
        }
        tbody.innerHTML = list.map(f => `
            <tr>
                <td>#TKT-${f.ticket_id}</td>
                <td>${escapeHtml(f.location)}</td>
                <td><span class="badge badge-info">${escapeHtml(f.issue_category || f.category || '-')}</span></td>
                <td>${escapeHtml(f.description || f.issue_summary || '-')}</td>
                <td>${escapeHtml(f.reported_by || 'Staff')}</td>
                <td><span class="badge ${f.urgency === 'High' || f.urgency === 'Critical Emergency' || f.priority === 'High' ? 'badge-danger' : 'badge-warning'}">${escapeHtml(f.urgency || f.priority || 'Medium')}</span></td>
                <td><span class="badge badge-success">${escapeHtml(f.status)}</span></td>
                <td>${f.status !== 'Resolved' ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsResolveFacilityTicket(${f.ticket_id})">Resolve</button>` : '✓ Resolved'}</td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadRosters = async function() {
    try {
        const res = await fetch('/api/people/shifts');
        const tbody = document.getElementById('rostersTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No duty shifts scheduled yet', 'Staff shift assignments appear here.');
            return;
        }
        tbody.innerHTML = list.map(r => `
            <tr>
                <td>#ROS-${r.shift_id ?? r.roster_id}</td>
                <td><strong>${escapeHtml(r.staff_name)}</strong></td>
                <td><span class="badge badge-info">${escapeHtml(r.staff_role || r.role || '-')}</span></td>
                <td>${escapeHtml(r.department)}</td>
                <td>${escapeHtml(r.shift_date)}</td>
                <td><strong>${escapeHtml(r.shift_type)}</strong></td>
                <td>${escapeHtml(r.supervisor || 'Duty Supervisor')}</td>
                <td><span class="badge badge-success">Assigned</span></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadLeaves = async function() {
    try {
        const res = await fetch('/api/people/leaves');
        const tbody = document.getElementById('leavesTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 9, 'No staff leave applications submitted', 'Pending and approved staff leave requests appear here.');
            return;
        }
        tbody.innerHTML = list.map(l => `
            <tr>
                <td>#LV-${l.leave_id}</td>
                <td><strong>${escapeHtml(l.staff_name)}</strong></td>
                <td>${escapeHtml(l.staff_role || l.role || '-')}</td>
                <td><span class="badge badge-info">${escapeHtml(l.leave_type)}</span></td>
                <td>${escapeHtml(l.start_date)}</td>
                <td>${escapeHtml(l.end_date)}</td>
                <td>${escapeHtml(l.reason)}</td>
                <td><span class="badge ${l.status === 'Approved' ? 'badge-success' : 'badge-warning'}">${escapeHtml(l.status)}</span></td>
                <td>
                    ${l.status === 'Pending' && (hasFinePerm('people.leave.manage') || hasFinePerm('governance.approval.manage')) ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsApproveLeave(${l.leave_id})">Approve</button>` : (l.status === 'Pending' ? 'Pending SoD' : '✓ Done')}
                </td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsLoadCapa = async function() {
    try {
        const res = await fetch('/api/governance/incidents');
        const tbody = document.getElementById('incidentsTableBody');
        if (!tbody || !res.ok) return;
        const list = await res.json();
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 8, 'No quality incidents or CAPA actions logged', 'Reported incidents and corrective action plans appear here.');
            return;
        }
        tbody.innerHTML = list.map(i => `
            <tr>
                <td><strong>#INC-${String(i.incident_id).padStart(4, '0')}</strong></td>
                <td><span class="badge badge-danger">${escapeHtml(i.incident_type || i.category || '-')}</span></td>
                <td><strong>${escapeHtml(i.severity)}</strong></td>
                <td>${escapeHtml(i.department || i.location || '-')}</td>
                <td>${escapeHtml(i.description)}</td>
                <td>${escapeHtml(i.reported_at || i.reported_date || '-')}</td>
                <td><span class="badge badge-success">${escapeHtml(i.capa_status || i.status || 'Reported')}</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsOpenRcaModal(${i.incident_id})">RCA Details</button></td>
            </tr>
        `).join('');
    } catch(e) {}
};

window.hmsRefreshSpcCharts = async function() {
    const res = await fetch('/api/safety/command-centre');
    if (!res.ok) {
        showToast('Failed to refresh SPC chart', true);
        return;
    }
    const data = await res.json();
    if (typeof window.hmsRenderSpcChart === 'function') window.hmsRenderSpcChart(data.spc || data);
    if (typeof window.hmsRenderSafetyPareto === 'function' && data.pareto) window.hmsRenderSafetyPareto(data.pareto);
    showToast(`SPC refreshed (Sigma=${data.sigma?.current_sigma_level ?? '4.5+'})`);
};

window.hmsLoadUsers = async function() {
    try {
        const res = await fetch('/api/auth/users');
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('usersTableBody');
        if (!tbody) return;
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 6, 'No user accounts found');
            return;
        }
        tbody.innerHTML = list.map(u => {
            const active = u.is_active === undefined || u.is_active === null || Number(u.is_active) === 1;
            return `
            <tr>
                <td>#USR-${String(u.user_id).padStart(4, '0')}</td>
                <td><strong>${escapeHtml(u.username)}</strong></td>
                <td><span class="badge badge-primary" style="font-weight:bold;">${escapeHtml(u.role)}</span></td>
                <td>${escapeHtml(u.full_name)}</td>
                <td><span class="badge ${active ? 'badge-success' : 'badge-neutral'}">${active ? 'Active' : 'Inactive'}</span></td>
                <td>
                    <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleUserActive(${u.user_id})">${active ? 'Deactivate' : 'Activate'}</button>
                    <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsAdminResetUserPassword('${escapeHtml(u.username).replace(/'/g, "\\'")}')">Reset</button>
                </td>
            </tr>`;
        }).join('');
    } catch(e) {}
};

window.hmsLoadBackups = async function() {
    try {
        const [res, polRes] = await Promise.all([
            fetch('/api/system/backups'),
            fetch('/api/system/backup-settings')
        ]);
        if (polRes.ok) {
            const pol = await polRes.json();
            const chk = document.getElementById('bk-auto-enabled');
            const iv = document.getElementById('bk-interval');
            const ret = document.getElementById('bk-retention');
            const lr = document.getElementById('bk-last-run');
            if (chk) chk.checked = Number(pol.auto_enabled) === 1;
            if (iv && pol.interval_minutes) iv.value = pol.interval_minutes;
            if (ret && pol.retention_count) ret.value = pol.retention_count;
            if (lr) lr.textContent = `Last scheduled backup: ${pol.last_auto_backup_at || 'Not run yet'}`;
        }
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('backupsTableBody');
        if (!tbody) return;
        if (!Array.isArray(list) || !list.length) {
            renderTableEmptyRow(tbody, 4, 'No database backups created yet', 'Click + Create Instant Snapshot to generate one.');
            return;
        }
        tbody.innerHTML = list.map(b => `
            <tr>
                <td><strong>${escapeHtml(b.filename)}</strong></td>
                <td>${Number(b.size_kb || ((b.size_bytes || 0) / 1024)).toFixed(1)} KB</td>
                <td>${escapeHtml(b.created_at || b.modified_at || '-')}</td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsVerifyBackup('${escapeHtml(b.filename)}')">Verify Integrity</button></td>
            </tr>
        `).join('');
        window.hmsLoadDowntimeLogs && window.hmsLoadDowntimeLogs();
    } catch(e) {}
};

window.hmsApproveDischargeSummary = async function(admissionId) {
    const res = await fetch(`/api/admissions/${admissionId}/approve-discharge-summary`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(`Discharge summary signed off by ${data.approved_by || 'Doctor'}`);
        if (typeof loadAdmissions === 'function') loadAdmissions();
    } else {
        showToast(data.error || 'Failed to approve discharge summary', true);
    }
};

window.hmsLoadDowntimeLogs = async function() {
    const tbody = document.getElementById('downtimeTableBody');
    if (!tbody) return;
    try {
        const res = await fetch('/api/system/downtime');
        if (!res.ok) return;
        const rows = await res.json();
        if (!Array.isArray(rows) || !rows.length) {
            renderTableEmptyRow(tbody, 8, 'No IT downtime events logged', 'System has operated with zero recorded outages.');
            return;
        }
        tbody.innerHTML = rows.map(d => `
            <tr>
                <td>#${d.downtime_id}</td>
                <td><strong>${escapeHtml(d.title)}</strong></td>
                <td>${escapeHtml(d.downtime_type)}</td>
                <td>${escapeHtml(d.paper_backup_ref || '-')}</td>
                <td>${escapeHtml(d.started_at)}</td>
                <td><span class="badge ${d.status === 'Active' ? 'badge-danger' : 'badge-success'}">${escapeHtml(d.status)}</span></td>
                <td>${Number(d.back_entry_count || 0)}</td>
                <td>${d.status === 'Active' && hasFinePerm('admin.backups.manage') ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsResolveDowntime(${d.downtime_id})">Resolve &amp; Sync</button>` : escapeHtml(d.resolved_by || '-')}</td>
            </tr>
        `).join('');
    } catch (e) {}
};

window.hmsStartDowntime = async function() {
    const title = prompt('Enter IT Downtime / Contingency reason (e.g. UPS Maintenance / Network Outage):');
    if (!title) return;
    const paperRef = prompt('Paper backup register reference (optional, e.g. DT-REG-2026-01):') || '';
    const res = await fetch('/api/system/downtime', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, downtime_type: 'Contingency / Maintenance', paper_backup_ref: paperRef })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('IT Downtime event logged');
        window.hmsLoadDowntimeLogs();
    } else {
        showToast(data.error || 'Failed to log downtime', true);
    }
};

window.hmsResolveDowntime = async function(downtimeId) {
    const cnt = prompt('Number of paper back-entries reconciled after recovery:', '0');
    if (cnt === null) return;
    const res = await fetch(`/api/system/downtime/${downtimeId}/resolve`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ back_entry_count: Number(cnt || 0) })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('IT Downtime resolved & reconciled');
        window.hmsLoadDowntimeLogs();
    } else {
        showToast(data.error || 'Failed to resolve downtime', true);
    }
};

// ---------------- PHASE 2 INSTITUTIONAL MASTERS & PROFILE ----------------
window.hmsLoadHospitalProfile = async function() {
    try {
        const res = await fetch('/api/hospital-profile');
        if (!res.ok) return;
        const prof = await res.json();
        window.HMS_HOSPITAL_PROFILE = prof;
        const map = {
            'prof-hospital-name': prof.hospital_name || '',
            'prof-phone': prof.phone || '',
            'prof-reg-no': prof.registration_no || '',
            'prof-address': prof.address || '',
            'prof-tagline': prof.tagline || '',
            'prof-logo': prof.logo_data || ''
        };
        Object.entries(map).forEach(([id, val]) => {
            const el = document.getElementById(id);
            if (el) el.value = val;
        });
        const hdr = document.querySelector('#facilityHeaderLabel span');
        if (hdr && prof.hospital_name) hdr.textContent = prof.hospital_name;
        const brand = document.querySelector('.sidebar-brand-text');
        if (brand && prof.hospital_name) brand.textContent = prof.hospital_name;
        const profLicTb = document.getElementById('profile-licences-tbody');
        const finePerms = Array.isArray(window.currentFinePermissions) ? window.currentFinePermissions : [];
        if (profLicTb && (finePerms.includes('admin.licence.manage') || finePerms.includes('admin.licence.view'))) {
            const lres = await fetch('/api/licences');
            if (lres.ok) {
                const ldata = await lres.json();
                profLicTb.innerHTML = (ldata.licences || []).map(l => `
                    <tr>
                        <td>${escapeHtml(l.licence_type)}</td>
                        <td>${escapeHtml(l.licence_no)}</td>
                        <td>${escapeHtml(l.valid_until)}</td>
                        <td><span class="badge ${l.status === 'Valid' ? 'badge-success' : (l.status === 'Expiring' ? 'badge-warning' : 'badge-danger')}">${escapeHtml(l.status)}</span></td>
                    </tr>
                `).join('') || '<tr><td colspan="4">No licences recorded.</td></tr>';
            }
        }
    } catch (_) {}
};

window.hmsSaveHospitalProfile = async function(e) {
    e.preventDefault();
    const payload = {
        hospital_name: document.getElementById('prof-hospital-name')?.value || '',
        phone: document.getElementById('prof-phone')?.value || '',
        registration_no: document.getElementById('prof-reg-no')?.value || '',
        address: document.getElementById('prof-address')?.value || '',
        tagline: document.getElementById('prof-tagline')?.value || '',
        logo_data: document.getElementById('prof-logo')?.value || ''
    };
    const res = await fetch('/api/hospital-profile', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Hospital profile saved.');
        window.hmsLoadHospitalProfile();
    } else {
        showToast(data.error || 'Failed to save profile', true);
    }
};

window.hmsCreateUserAccount = async function(e) {
    e.preventDefault();
    const payload = {
        username: document.getElementById('usr-username')?.value || '',
        full_name: document.getElementById('usr-fullname')?.value || '',
        role: document.getElementById('usr-role')?.value || '',
        email: document.getElementById('usr-email')?.value || '',
        password: document.getElementById('usr-password')?.value || ''
    };
    const res = await fetch('/api/auth/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('User account created.');
        document.getElementById('create-user-form')?.reset();
        window.hmsLoadUsers();
    } else {
        showToast(data.error || 'Failed to create user', true);
    }
};

window.hmsToggleUserActive = async function(userId) {
    const res = await fetch(`/api/auth/users/${userId}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(data.is_active ? 'User activated' : 'User deactivated');
        window.hmsLoadUsers();
    } else {
        showToast(data.error || 'Failed to update user status', true);
    }
};

window.hmsSwitchMastersSubtab = function(paneId, btn) {
    document.querySelectorAll('#tab-tariffs .masters-subpane').forEach(p => p.style.display = 'none');
    const target = document.getElementById(`masters-subtab-${paneId}`);
    if (target) target.style.display = 'block';
    document.querySelectorAll('#tab-tariffs .subtab-btn').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
};

window.hmsLoadMasters = async function() {
    await Promise.all([window.hmsLoadTariffs(), window.hmsLoadLabCatalog(), window.hmsLoadOpdDesks()]);
};

window.hmsLoadTariffs = async function() {
    try {
        const res = await fetch('/api/tariffs');
        const tbody = document.getElementById('tariffsTableBody');
        if (!tbody || !res.ok) return;
        const rows = await res.json();
        if (!Array.isArray(rows) || !rows.length) {
            renderTableEmptyRow(tbody, 6, 'No tariffs configured');
            return;
        }
        tbody.innerHTML = rows.map(t => `
            <tr>
                <td class="mono-num"><strong>${escapeHtml(t.service_code)}</strong></td>
                <td>${escapeHtml(t.service_name)}</td>
                <td><span class="badge badge-info">${escapeHtml(t.category)}</span></td>
                <td class="mono-num">₹${Number(t.amount).toFixed(2)}</td>
                <td><span class="badge ${t.is_active ? 'badge-success' : 'badge-neutral'}">${t.is_active ? 'Active' : 'Inactive'}</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleTariff(${t.tariff_id})">${t.is_active ? 'Deactivate' : 'Activate'}</button></td>
            </tr>
        `).join('');
    } catch (_) {}
};

window.hmsSaveTariff = async function(e) {
    e.preventDefault();
    const res = await fetch('/api/tariffs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            service_code: document.getElementById('trf-code')?.value || '',
            service_name: document.getElementById('trf-name')?.value || '',
            category: document.getElementById('trf-category')?.value || 'Consultation',
            amount: document.getElementById('trf-amount')?.value || 0
        })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Service tariff saved.');
        document.getElementById('tariff-form')?.reset();
        window.hmsLoadTariffs();
    } else {
        showToast(data.error || 'Failed to save tariff', true);
    }
};

window.hmsToggleTariff = async function(id) {
    const res = await fetch(`/api/tariffs/${id}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) { showToast('Tariff status updated'); window.hmsLoadTariffs(); }
};

window.hmsLoadLabCatalog = async function() {
    try {
        const res = await fetch('/api/lab-tests/catalog');
        const tbody = document.getElementById('labCatalogTableBody');
        if (!tbody || !res.ok) return;
        const rows = await res.json();
        if (!Array.isArray(rows) || !rows.length) {
            renderTableEmptyRow(tbody, 7, 'No lab tests configured');
            return;
        }
        tbody.innerHTML = rows.map(c => `
            <tr>
                <td class="mono-num"><strong>${escapeHtml(c.test_code)}</strong></td>
                <td>${escapeHtml(c.test_name)}</td>
                <td>${escapeHtml(c.category)}</td>
                <td class="mono-num">${c.ref_min} - ${c.ref_max} ${escapeHtml(c.unit)}</td>
                <td class="mono-num">₹${Number(c.price).toFixed(2)}</td>
                <td><span class="badge ${c.is_active ? 'badge-success' : 'badge-neutral'}">${c.is_active ? 'Active' : 'Inactive'}</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleLabCatalog(${c.catalog_id})">${c.is_active ? 'Deactivate' : 'Activate'}</button></td>
            </tr>
        `).join('');
    } catch (_) {}
};

window.hmsSaveLabCatalog = async function(e) {
    e.preventDefault();
    const res = await fetch('/api/lab-tests/catalog', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            test_code: document.getElementById('lc-code')?.value || '',
            test_name: document.getElementById('lc-name')?.value || '',
            category: document.getElementById('lc-cat')?.value || 'Hematology',
            unit: document.getElementById('lc-unit')?.value || '',
            ref_min: document.getElementById('lc-min')?.value || 0,
            ref_max: document.getElementById('lc-max')?.value || 0,
            price: document.getElementById('lc-price')?.value || 0
        })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Lab catalogue item added.');
        document.getElementById('lab-catalog-form')?.reset();
        window.hmsLoadLabCatalog();
    } else {
        showToast(data.error || 'Failed to save lab test', true);
    }
};

window.hmsToggleLabCatalog = async function(id) {
    const res = await fetch(`/api/lab-tests/catalog/${id}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) { showToast('Lab test updated'); window.hmsLoadLabCatalog(); }
};

window.hmsLoadOpdDesks = async function() {
    try {
        const res = await fetch('/api/opd-desks');
        const tbody = document.getElementById('opdDesksTableBody');
        if (!tbody || !res.ok) return;
        const rows = await res.json();
        if (!Array.isArray(rows) || !rows.length) {
            renderTableEmptyRow(tbody, 7, 'No OPD desks configured');
            return;
        }
        tbody.innerHTML = rows.map(d => `
            <tr>
                <td class="mono-num"><strong>${escapeHtml(d.desk_code)}</strong></td>
                <td><strong>${escapeHtml(d.desk_name)}</strong> ${d.is_general_fallback ? '<span class="badge badge-info">Fallback</span>' : ''}</td>
                <td>${escapeHtml(d.location || '-')}</td>
                <td>${d.is_general_fallback ? 'All unmapped OPD clinics' : ((d.departments || []).map(x => `${escapeHtml(x.name)} (${escapeHtml(x.code)})`).join(', ') || 'None')}</td>
                <td>${(d.users || []).map(u => `${escapeHtml(u.full_name || u.username)} <span class="mono-num" style="font-size:11px;color:var(--color-text-muted);">(${escapeHtml(u.username)})</span>`).join('<br>') || 'Unassigned'}</td>
                <td><span class="badge ${d.is_active ? 'badge-success' : 'badge-neutral'}">${d.is_active ? 'Active' : 'Inactive'}</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleOpdDesk(${d.desk_id})">${d.is_active ? 'Deactivate' : 'Activate'}</button></td>
            </tr>
        `).join('');
    } catch (_) {}
};

window.hmsSaveOpdDesk = async function(e) {
    e.preventDefault();
    const res = await fetch('/api/opd-desks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            desk_code: document.getElementById('od-code')?.value || '',
            desk_name: document.getElementById('od-name')?.value || '',
            location: document.getElementById('od-location')?.value || '',
            is_general_fallback: Boolean(document.getElementById('od-fallback')?.checked)
        })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('OPD desk created.');
        document.getElementById('opd-desk-form')?.reset();
        window.hmsLoadOpdDesks();
    } else {
        showToast(data.error || 'Failed to save OPD desk', true);
    }
};

window.hmsToggleOpdDesk = async function(id) {
    const res = await fetch(`/api/opd-desks/${id}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) { showToast('OPD desk updated'); window.hmsLoadOpdDesks(); }
};

window.hmsLoadRoomTypes = async function() {
    try {
        const res = await fetch('/api/room-types');
        const tbody = document.getElementById('roomTypesTableBody');
        if (!tbody || !res.ok) return;
        const rows = await res.json();
        if (!Array.isArray(rows) || !rows.length) {
            renderTableEmptyRow(tbody, 6, 'No room types configured');
            return;
        }
        tbody.innerHTML = rows.map(rt => `
            <tr>
                <td>#${rt.type_id}</td>
                <td><strong>${escapeHtml(rt.type_name)}</strong></td>
                <td class="mono-num">₹${Number(rt.default_rate).toFixed(2)}</td>
                <td>${escapeHtml(rt.description || '-')}</td>
                <td><span class="badge ${rt.is_active ? 'badge-success' : 'badge-neutral'}">${rt.is_active ? 'Active' : 'Inactive'}</span></td>
                <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleRoomType(${rt.type_id})">${rt.is_active ? 'Deactivate' : 'Activate'}</button></td>
            </tr>
        `).join('');
    } catch (_) {}
};

window.hmsSaveRoomType = async function(e) {
    e.preventDefault();
    const res = await fetch('/api/room-types', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            type_name: document.getElementById('rt-name')?.value || '',
            default_rate: document.getElementById('rt-rate')?.value || 0,
            description: document.getElementById('rt-desc')?.value || ''
        })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Room type added.');
        document.getElementById('room-type-form')?.reset();
        window.hmsLoadRoomTypes();
    } else {
        showToast(data.error || 'Failed to save room type', true);
    }
};

window.hmsToggleRoomType = async function(id) {
    const res = await fetch(`/api/room-types/${id}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) { showToast('Room type updated'); window.hmsLoadRoomTypes(); }
};

window.hmsOpenDoctorScheduleModal = async function(doctorId) {
    const modal = document.getElementById('doctorScheduleModal');
    const cont = document.getElementById('docSchedRowsContainer');
    if (!modal || !cont) return;
    const res = await fetch(`/api/doctors/${doctorId}/schedule`);
    if (!res.ok) { showToast('Unable to load schedule', true); return; }
    const data = await res.json();
    document.getElementById('docSchedDoctorId').value = doctorId;
    document.getElementById('docSchedModalTitle').textContent = `Weekly Schedule — ${data.doctor.full_name}`;
    const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
    const byDay = {};
    (data.schedules || []).forEach(s => { byDay[s.weekday] = s; });
    const canEditSched = Boolean(window.hasFinePerm && (window.hasFinePerm('people.shift.manage') || window.hasFinePerm('admin.masters.manage')));
    const disAttr = canEditSched ? '' : 'disabled';
    cont.innerHTML = days.map((lbl, idx) => {
        const s = byDay[idx];
        return `
            <div style="display:grid; grid-template-columns:120px 1fr 1fr 80px; gap:8px; align-items:center;">
                <label style="display:flex; align-items:center; gap:6px; font-size:13px;">
                    <input type="checkbox" class="ds-day-chk" data-day="${idx}" ${s ? 'checked' : ''} ${disAttr}> ${lbl}
                </label>
                <input type="text" class="form-control ds-start" data-day="${idx}" value="${s ? s.start_time : '09:00'}" placeholder="09:00" aria-label="${lbl} start time" ${disAttr}>
                <input type="text" class="form-control ds-end" data-day="${idx}" value="${s ? s.end_time : '17:00'}" placeholder="17:00" aria-label="${lbl} end time" ${disAttr}>
                <input type="number" class="form-control ds-slot" data-day="${idx}" value="${s ? s.slot_minutes : 15}" min="5" max="60" aria-label="${lbl} slot minutes" ${disAttr}>
            </div>
        `;
    }).join('');
    const footer = document.getElementById('docSchedSaveFooter');
    if (footer) {
        if (canEditSched) {
            footer.innerHTML = '<button type="submit" id="docSchedSaveBtn" class="btn btn-primary" style="width:100%;">Save Weekly Schedule</button>';
        } else if (window.hasFinePerm && window.hasFinePerm('front_office.appointment.book')) {
            footer.innerHTML = `<button type="button" class="btn btn-primary" style="width:100%;" onclick="document.getElementById('doctorScheduleModal').style.display='none'; switchTab('appointments');">Book Appointment →</button>`;
        } else {
            footer.remove();
        }
    }
    modal.style.display = 'flex';
};

window.hmsSaveDoctorSchedule = async function(e) {
    e.preventDefault();
    const docId = document.getElementById('docSchedDoctorId').value;
    const schedules = [];
    document.querySelectorAll('.ds-day-chk:checked').forEach(chk => {
        const d = Number(chk.dataset.day);
        schedules.push({
            weekday: d,
            start_time: document.querySelector(`.ds-start[data-day="${d}"]`)?.value || '09:00',
            end_time: document.querySelector(`.ds-end[data-day="${d}"]`)?.value || '17:00',
            slot_minutes: Number(document.querySelector(`.ds-slot[data-day="${d}"]`)?.value || 15)
        });
    });
    const res = await fetch(`/api/doctors/${docId}/schedule`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ schedules })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Doctor weekly schedule saved.');
        document.getElementById('doctorScheduleModal').style.display = 'none';
    } else {
        showToast(data.error || 'Failed to update schedule', true);
    }
};

window.hmsToggleDoctorActive = async function(doctorId) {
    const res = await fetch(`/api/doctors/${doctorId}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(data.is_active ? 'Doctor activated' : 'Doctor deactivated');
        loadDoctors();
    }
};

window.hmsSaveBackupPolicy = async function(e) {
    e.preventDefault();
    const res = await fetch('/api/system/backup-settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            auto_enabled: document.getElementById('bk-auto-enabled')?.checked ? 1 : 0,
            interval_minutes: Number(document.getElementById('bk-interval')?.value || 360),
            retention_count: Number(document.getElementById('bk-retention')?.value || 15)
        })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Backup policy updated.');
        window.hmsLoadBackups();
    } else {
        showToast(data.error || 'Failed to update backup policy', true);
    }
};

window.hmsVerifyBackup = async function(filename) {
    const res = await fetch(`/api/system/backups/${encodeURIComponent(filename)}/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.integrity_ok) {
        showToast(`Verified OK: ${filename} (${data.result})`);
    } else {
        showToast(data.error || 'Integrity check failed', true);
    }
};

window.hmsLoadHospitalProfile && window.hmsLoadHospitalProfile();

window.hmsRefreshPatientPortal = async function() {
    if (!hasFinePerm('patient_portal.self.view')) {
        const el = document.getElementById('portalAppointmentsList');
        if (el) el.innerText = 'Please sign in with a patient account to view personal records.';
        return;
    }
    try {
        const [apptRes, rxRes, labRes, billRes] = await Promise.all([
            fetch('/api/patient-portal/appointments'),
            fetch('/api/patient-portal/prescriptions'),
            fetch('/api/patient-portal/lab-reports'),
            fetch('/api/patient-portal/bills')
        ]);
        const appointments = apptRes.ok ? await apptRes.json() : [];
        const prescriptions = rxRes.ok ? await rxRes.json() : [];
        const lab_reports = labRes.ok ? await labRes.json() : [];
        const bills = billRes.ok ? await billRes.json() : [];
        const apptsEl = document.getElementById('portalAppointmentsList');
        if (apptsEl) {
            apptsEl.innerHTML = (!Array.isArray(appointments) || !appointments.length) ? 'No upcoming appointments.' : appointments.map(a => {
                const aid = a.appt_id || a.appointment_id;
                const d = a.appt_date || a.appointment_date || '';
                const t = a.appt_time || a.appointment_time || '';
                const active = a.status !== 'Cancelled' && a.status !== 'Completed';
                return `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                    <span><strong>${escapeHtml(d)} at ${escapeHtml(t)}</strong> - ${escapeHtml(a.doctor_name || 'Consulting Doctor')} (${escapeHtml(a.status)})</span>
                    ${active ? `<span style="display:inline-flex; gap:4px;">
                        <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsPortalRescheduleAppt(${aid})">Reschedule</button>
                        <button type="button" class="btn btn-danger btn-sm" onclick="window.hmsPortalCancelAppt(${aid})">Cancel</button>
                    </span>` : ''}
                </div>`;
            }).join('');
        }
        const rxEl = document.getElementById('portalPrescriptionsList');
        if (rxEl) {
            rxEl.innerHTML = (!Array.isArray(prescriptions) || !prescriptions.length) ? 'No active prescriptions.' : prescriptions.map(rx => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>${escapeHtml(rx.medicine_name)}</strong> - ${escapeHtml(rx.dosage)} (${escapeHtml(rx.frequency)})
                </div>
            `).join('');
        }
        const labsEl = document.getElementById('portalLabReportsList');
        if (labsEl) {
            labsEl.innerHTML = (!Array.isArray(lab_reports) || !lab_reports.length) ? 'No released lab reports.' : lab_reports.map(l => `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0;">
                    <strong>${escapeHtml(l.test_name)}</strong>: ${escapeHtml(l.result_value)} ${escapeHtml(l.unit || '')} (${escapeHtml(l.status)})
                </div>
            `).join('');
        }
        const billsEl = document.getElementById('portalBillsList');
        if (billsEl) {
            billsEl.innerHTML = (!Array.isArray(bills) || !bills.length) ? 'No billing records.' : bills.map(b => {
                const st = b.payment_status || b.status || 'Pending';
                return `
                <div style="padding:6px 0; border-bottom:1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                    <span><strong>#BILL-${b.bill_id}</strong> - ₹${b.total_amount} (${escapeHtml(st)})</span>
                    ${st !== 'Paid' ? `<button type="button" class="btn btn-primary btn-sm" onclick="window.hmsPortalPayBill(${b.bill_id})">Pay Now ${window.hmsSimBadge ? window.hmsSimBadge('online_upi_payment') : '(Simulated)'}</button>` : ''}
                </div>`;
            }).join('');
        }
        showToast('Personal health portal records refreshed.');
    } catch(e) {}
};

window.collectConsultationFee = async function(apptId) {
    const method = (window.prompt('Payment method (Cash / UPI / Card):', 'Cash') || 'Cash').trim();
    const res = await fetch('/api/bills/consultation-fee', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ appointment_id: apptId, payment_method: method })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(data.already_collected ? 'Consultation fee already collected' : `Collected consultation fee ₹${data.amount || ''}`);
        loadAppointments();
    } else {
        showToast(data.error || 'Failed to collect consultation fee', true);
    }
};

window.hmsPortalCancelAppt = async function(apptId) {
    const reason = (window.prompt('Cancellation reason:') || '').trim();
    if (!reason) return;
    const res = await fetch(`/api/patient-portal/appointments/${apptId}/cancel`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Appointment cancelled');
        window.hmsRefreshPatientPortal();
    } else {
        showToast(data.error || 'Failed to cancel', true);
    }
};

window.hmsPortalRescheduleAppt = async function(apptId) {
    const appt_date = (window.prompt('New date (YYYY-MM-DD):') || '').trim();
    const appt_time = (window.prompt('New time (HH:MM):', '10:30') || '').trim();
    if (!appt_date || !appt_time) return;
    const res = await fetch(`/api/patient-portal/appointments/${apptId}/reschedule`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ appt_date, appt_time })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Appointment rescheduled');
        window.hmsRefreshPatientPortal();
    } else {
        showToast(data.error || 'Failed to reschedule', true);
    }
};

window.hmsPortalPayBill = async function(billId) {
    const res = await fetch(`/api/patient-portal/bills/${billId}/pay`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ payment_method: 'Online (Simulated)' })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Payment completed (simulated)');
        window.hmsRefreshPatientPortal();
    } else {
        showToast(data.error || 'Payment failed', true);
    }
};

window.hmsLoadCareTeam = async function() {
    const tbody = document.getElementById('careTeamTableBody');
    if (!tbody) return;
    const res = await fetch('/api/care-team/mine');
    const rows = res.ok ? await res.json() : [];
    tbody.innerHTML = (!Array.isArray(rows) || !rows.length)
        ? '<tr><td colspan="5" class="empty-state-cell">No nurses assigned yet.</td></tr>'
        : rows.map(r => `<tr><td>${escapeHtml(r.nurse_name || r.nurse_username)}</td><td>${escapeHtml(r.shift)}</td><td>${escapeHtml(r.department_name || '-')}</td><td>${escapeHtml(r.start_date || '')}</td><td><span class="badge ${r.on_leave ? 'badge-warning' : 'badge-success'}">${r.on_leave ? 'On Leave' : 'Active'}</span></td></tr>`).join('');
};

window.hmsLoadMyAssignments = async function() {
    const tbody = document.getElementById('myAssignmentsTableBody');
    if (!tbody) return;
    const res = await fetch('/api/nurse-assignments/mine');
    const rows = res.ok ? await res.json() : [];
    tbody.innerHTML = (!Array.isArray(rows) || !rows.length)
        ? '<tr><td colspan="6" class="empty-state-cell">No active assignments.</td></tr>'
        : rows.map(r => {
            const dates = r.end_date ? `${r.start_date || ''} → ${r.end_date}` : `${r.start_date || ''} (Ongoing)`;
            return `<tr><td>${escapeHtml(r.doctor_name || '-')}</td><td>${escapeHtml(r.department_name || '-')}</td><td>${escapeHtml(r.shift)} <small style="color:var(--text-muted);">(${escapeHtml(r.schedule_type || '8h Shift')})</small></td><td><span class="mono-num">${escapeHtml(r.shift_window || '07:00 – 15:00')}</span></td><td><span class="mono-num">${escapeHtml(dates)}</span></td><td><span class="badge badge-info">Active</span></td></tr>`;
        }).join('');
};

window.hmsLoadNurseAssignments = async function() {
    const tbody = document.getElementById('nurseAssignmentsTableBody');
    if (!tbody) return;
    const res = await fetch('/api/nurse-assignments');
    const data = res.ok ? await res.json() : {};
    const rows = data.assignments || (Array.isArray(data) ? data : []);
    const warnEl = document.getElementById('naUncoveredWarning');
    if (warnEl) {
        const uncov = data.uncovered_shifts || [];
        warnEl.textContent = uncov.length ? `Uncovered shifts: ${uncov.length}` : 'All active shifts covered.';
    }
    tbody.innerHTML = !rows.length
        ? '<tr><td colspan="7" class="empty-state-cell">No nurse assignments found.</td></tr>'
        : rows.map(r => `<tr><td>#${r.id}</td><td>${escapeHtml(r.nurse_name || r.nurse_username)}</td><td>${escapeHtml(r.department_name || '-')}</td><td>${escapeHtml(r.doctor_name || '-')}</td><td>${escapeHtml(r.shift)}</td><td>${r.is_active ? 'Active' : 'Ended'}</td><td>${r.is_active ? `<button type="button" class="btn btn-danger btn-sm" onclick="window.hmsEndNurseAssignment(${r.id})">End</button>` : '-'}</td></tr>`).join('');
};

window.hmsCreateNurseAssignment = async function(e) {
    e.preventDefault();
    const nurse_user_id = Number(document.getElementById('naNurseId').value);
    const department_id = Number(document.getElementById('naDeptId').value);
    const docVal = document.getElementById('naDoctorId').value;
    const shift = document.getElementById('naShift').value;
    const payload = { nurse_user_id, department_id, shift };
    if (docVal) payload.doctor_id = Number(docVal);
    const res = await fetch('/api/nurse-assignments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('Nurse assigned');
        window.hmsLoadNurseAssignments();
    } else {
        showToast(data.error || 'Failed to assign nurse', true);
    }
};

window.hmsEndNurseAssignment = async function(id) {
    const res = await fetch(`/api/nurse-assignments/${id}/end`, { method: 'POST' });
    if (res.ok) {
        showToast('Assignment ended');
        window.hmsLoadNurseAssignments();
    } else {
        const data = await res.json().catch(() => ({}));
        showToast(data.error || 'Failed to end assignment', true);
    }
};


/* ================= ROLE-SPECIFIC WORKSPACES & ENTERPRISE NAVIGATION ================= */

function renderRoleWorkspace(user) {
    const container = document.getElementById('roleWorkspaceContainer');
    if (!container || !user) return;
    const role = user.role;

    const specs = {
        'Doctor': {
            title: `Clinical Command · ${/^Dr\./i.test(user.full_name || '') ? '' : 'Dr. '}${user.full_name || user.username}`,
            sub: 'OPD Queue · Diagnostic Orders · Vitals & EMR',
            status: 'Active On Duty',
            tone: 'badge-success',
            cards: [
                ['queue', 'My OPD Queue', 'Consultation', 'View waiting patient tokens →'],
                ['prescriptions', 'Prescriptions', 'e-Prescribe', 'Issue allergy-checked prescriptions →'],
                ['orders', 'Clinical Orders', 'STAT Orders', 'Order Lab, Radiology, Blood Bank →'],
                ['care-team', 'My Care Team', 'Assigned Nurses', 'View nurses assigned to your team →'],
                ['comms', 'Doctor-Nurse Comms', 'Clinical Alert', 'Direct ward nurse communication →']
            ]
        },
        'Nurse': {
            title: `Nursing Station · ${user.full_name || user.username}`,
            sub: 'Medication Administration (MAR) · Inpatient Vitals · Bed Board',
            status: 'Shift Active',
            tone: 'badge-info',
            cards: [
                ['nursing', 'Medication Chart (MAR)', 'Due Doses', 'Administer scheduled medications →'],
                ['bedboard', 'Ward Bed Board', 'Census Matrix', 'Inspect ward bed allocation →'],
                ['comms', 'Doctor Alerts', 'Urgent Comms', 'Escalate clinical vitals to doctor →'],
                ['handover', 'Shift Handover', 'SBAR Log', 'Complete shift transfer report →']
            ]
        },
        'Lab Technician': {
            title: `Laboratory Information System (LIS) · ${user.full_name || user.username}`,
            sub: 'Sample Collection Queue · Turnaround Time (TAT) · Critical Result Release',
            status: 'LIS Online',
            tone: 'badge-info',
            cards: [
                ['lab', 'Diagnostic Tests', 'Sample Queue', 'Enter & verify specimen values →'],
                ['orders', 'STAT Orders', 'Priority TAT', 'Review urgent clinical orders →'],
                ['bloodbank', 'Blood Crossmatch', 'Crossmatch', 'Match recipient compatibility →']
            ]
        },
        'Cashier': {
            title: `Hospital Billing & Cash Desk · ${user.full_name || user.username}`,
            sub: 'Invoices Awaiting Payment · Daily Revenue Collection · Payment Receipts',
            status: 'Billing Active',
            tone: 'badge-warning',
            cards: [
                ['billing', 'Generate Bill', 'New Invoice', 'Create patient discharge bill →'],
                ['advances', 'Advance Deposits', 'Collections', 'Receive admission advance funds →'],
                ['insurance', 'TPA Claims', 'Pre-Auth', 'Verify insurance approvals →']
            ]
        },
        'Receptionist': {
            title: `Front Office Reception · ${user.full_name || user.username}`,
            sub: 'Patient Registration (UHID) · Appointment Scheduling · Visitor Passes',
            status: 'Front Desk Active',
            tone: 'badge-info',
            cards: [
                ['patients', 'New Patient', 'UHID Register', 'Enroll new patient with validation →'],
                ['appointments', 'Appointments', 'Book Slot', 'Reserve doctor consultation slot →'],
                ['doctors', 'Doctors Directory', 'Schedule Lookup', 'Check consultant availability →'],
                ['visitors', 'Visitor Passes', 'Issue Pass', 'Generate ward visitor permit →']
            ]
        },
        'OPD Desk Attendant': {
            title: `OPD Token Counter · ${user.full_name || user.username}`,
            sub: 'Department Check-In · Sequential Tokens (<DEPT>-NNN) · Call Next Patient',
            status: 'Counter Open',
            tone: 'badge-info',
            cards: [
                ['opd-desk', 'Check-In & Token', 'Issue Token', 'Scan slip & issue department token →'],
                ['opd-desk', 'Queue Management', 'Call Next', 'Advance queue & update display →']
            ]
        },
        'Quality Manager': {
            title: `Quality Assurance & NABH Compliance · ${user.full_name || user.username}`,
            sub: 'Incident Reports · Root Cause Analysis (CAPA) · SPC Six Sigma Control Charts',
            status: 'NABH Lead',
            tone: 'badge-success',
            cards: [
                ['capa', 'Incidents & CAPA', 'Open Incidents', 'Investigate clinical deviations →'],
                ['audit', 'System Audit Log', 'Traceability', 'Review tamper-proof audit trail →'],
                ['spc', 'Six Sigma SPC', 'c-Chart', 'Statistical process control →'],
                ['defects', 'Defect Checksheet', 'Pareto Chart', 'Log clinical process defects →']
            ]
        },
        'Patient': {
            title: `Personal Health Portal · ${user.full_name || user.username}`,
            sub: 'Medical Records · Active Prescriptions · Diagnostic Reports · Invoices',
            status: 'Patient Portal',
            tone: 'badge-info',
            cards: [
                ['portal', 'Health Records', 'My Records', 'Review diagnosis, tests, prescriptions →'],
                ['portal', 'Appointments', 'My Schedule', 'View, reschedule, or cancel bookings →'],
                ['portal', 'Billing & Receipts', 'My Bills', 'View statements and pay online →']
            ]
        },
        'OT Manager': {
            title: `OT Suite Command · ${user.full_name || user.username}`,
            sub: 'Theatre Scheduling · WHO Surgical Checklists · Scoped Patient Summary',
            status: 'OT Coordinator',
            tone: 'badge-info',
            cards: [
                ['ot', 'Operation Theatre', 'OT Schedule', 'Manage theatre slots and surgical status →'],
                ['safety-checklists', 'Safety Checklists', 'WHO Checklists', 'Sign-In, Time-Out & Sign-Out compliance →'],
                ['patients', 'OT Patients', 'Scoped Patients', 'Review OT-scheduled patient records →']
            ]
        },
        'Physiotherapist': {
            title: `Physiotherapy & Rehab · ${user.full_name || user.username}`,
            sub: 'Rehabilitation Sessions · Mobility Assessments · Scoped Patients',
            status: 'Rehab Active',
            tone: 'badge-info',
            cards: [
                ['physiotherapy', 'Physiotherapy', 'Rehab Sessions', 'Manage physiotherapy & rehab plans →'],
                ['patients', 'Patients', 'Scoped Patients', 'View assigned rehab patients →']
            ]
        },
        'Hospital Administrator': {
            title: `Hospital Administration · ${user.full_name || user.username}`,
            sub: 'Approvals · Departments & Masters · Nurse Shift Coverage',
            status: 'Hospital Admin',
            tone: 'badge-info',
            cards: [
                ['approvals', 'Approvals Queue', 'SoD Sign-offs', 'Review pending approvals →'],
                ['departments', 'Departments', 'Masters', 'Manage hospital departments →'],
                ['nurse-assignments', 'Nurse Assignments', 'Shift Matrix', 'Assign nurses to doctors & shifts →'],
                ['staff', 'Staff Directory', 'HR & Rosters', 'View staff and shift schedules →']
            ]
        },
        'MRD Officer': {
            title: `Medical Records (MRD) · ${user.full_name || user.username}`,
            sub: 'ICD-10 Coding · Chart Archival · MLC & Certificates',
            status: 'MRD Desk',
            tone: 'badge-info',
            cards: [
                ['mrd', 'MRD Archives', 'Chart Indexing', 'Code ICD-10 and manage chart custody →'],
                ['patients', 'Patients', 'UHID Lookup', 'View patient medical record index →']
            ]
        },
        'Dietitian': {
            title: `Clinical Dietetics · ${user.full_name || user.username}`,
            sub: 'Therapeutic Diet Orders · Inpatient Meal Plans',
            status: 'Nutrition Active',
            tone: 'badge-info',
            cards: [
                ['dietetics', 'Diet & Nutrition', 'Meal Plans', 'Review and fulfill inpatient diet orders →'],
                ['bedboard', 'Bed Board', 'IPD Census', 'Check admitted ward patients →']
            ]
        },
        'Ambulance Dispatcher': {
            title: `Ambulance Dispatch · ${user.full_name || user.username}`,
            sub: 'ALS / BLS Fleet · Emergency Dispatch Log',
            status: 'Fleet Active',
            tone: 'badge-info',
            cards: [['ambulance', 'Ambulance Fleet', 'Dispatch Queue', 'Manage emergency ambulance trips →']]
        },
        'Biomedical Engineer': {
            title: `Biomedical Engineering · ${user.full_name || user.username}`,
            sub: 'Medical Equipment · Preventive Maintenance & Calibration',
            status: 'Biomedical Active',
            tone: 'badge-info',
            cards: [['biomedical', 'Biomedical Assets', 'Equipment Log', 'Track calibration and repair tickets →']]
        },
        'Store/Inventory Manager': {
            title: `Central Store & Inventory · ${user.full_name || user.username}`,
            sub: 'Consumables Stock · Ward Issues & Reorder Alerts',
            status: 'Store Active',
            tone: 'badge-info',
            cards: [['facility', 'Store & Inventory', 'Stock & Issues', 'Manage store items and ward issues →']]
        },
        'CSSD Technician': {
            title: `CSSD Sterilization · ${user.full_name || user.username}`,
            sub: 'Autoclave Loads · Sterile Tray Dispatch',
            status: 'CSSD Active',
            tone: 'badge-info',
            cards: [['cssd', 'CSSD Sterilization', 'Sterile Trays', 'Log sterilization cycles and tray issues →']]
        },
        'Mortuary Attendant': {
            title: `Mortuary Register · ${user.full_name || user.username}`,
            sub: 'Cold Storage Chambers · Release Documentation',
            status: 'Mortuary Desk',
            tone: 'badge-neutral',
            cards: [['mortuary', 'Mortuary Register', 'Chamber Log', 'Manage mortuary custody and releases →']]
        },
        'Security Officer': {
            title: `Hospital Security · ${user.full_name || user.username}`,
            sub: 'Gate Log · Incident & Visitor Oversight',
            status: 'Security On Duty',
            tone: 'badge-info',
            cards: [['security-log', 'Security Gate Log', 'Gate Entries', 'Record security incidents and gate logs →']]
        },
        'Infection Control Nurse': {
            title: `Infection Control · ${user.full_name || user.username}`,
            sub: 'HAI Surveillance · Isolation & Terminal Cleaning',
            status: 'ICN Active',
            tone: 'badge-warning',
            cards: [
                ['infection-control', 'Infection Control', 'Surveillance', 'Monitor HAI alerts and isolation beds →'],
                ['housekeeping', 'Housekeeping', 'Terminal Clean', 'Request terminal bed sanitization →'],
                ['audit', 'Quality Audits', 'Compliance', 'Review infection control audits →']
            ]
        },
        'Blood Bank Technician': {
            title: `Blood Bank · ${user.full_name || user.username}`,
            sub: 'Component Inventory · Cross-Match & Issue Safety',
            status: 'Blood Bank Active',
            tone: 'badge-danger',
            cards: [['bloodbank', 'Blood Bank', 'Cross-Match', 'Manage blood units and cross-match requests →']]
        },
        'Housekeeping Supervisor': {
            title: `Housekeeping & Turnaround · ${user.full_name || user.username}`,
            sub: 'Bed Turnaround · Terminal Cleaning · Laundry',
            status: 'Housekeeping Lead',
            tone: 'badge-info',
            cards: [
                ['housekeeping', 'Housekeeping', 'Cleaning Queue', 'Complete bed sanitization requests →'],
                ['laundry', 'Laundry & Linen', 'Linen Cycle', 'Track hospital linen batches →']
            ]
        },
        'Insurance/TPA Desk': {
            title: `Insurance & TPA Desk · ${user.full_name || user.username}`,
            sub: 'Pre-Authorizations · Claims Submission & Settlement',
            status: 'TPA Desk',
            tone: 'badge-info',
            cards: [
                ['insurance', 'Insurance / TPA', 'Claims Queue', 'Submit and settle insurance claims →'],
                ['billing', 'Billing Ledger', 'Invoices', 'Review patient billing summaries →']
            ]
        },
        'Compliance Officer': {
            title: `Compliance & Governance · ${user.full_name || user.username}`,
            sub: 'Break-Glass Reviews · Immutable Audit Trail',
            status: 'Compliance Lead',
            tone: 'badge-warning',
            cards: [
                ['approvals', 'Break-Glass & SoD', 'Reviews', 'Review emergency access and SoD items →'],
                ['audit', 'Audit Trail', 'Immutable Logs', 'Inspect system-wide audit logs →']
            ]
        },
        'Finance Admin': {
            title: `Finance Administration · ${user.full_name || user.username}`,
            sub: 'Tariffs · Refunds & Discounts · Day-End Reconciliation',
            status: 'Finance Lead',
            tone: 'badge-success',
            cards: [
                ['billing', 'Invoices & Billing', 'Day-End Close', 'Manage billing and day-end close →'],
                ['approvals', 'Refund & Discount', 'Approvals', 'Approve pending financial waivers →'],
                ['tariffs', 'Service Tariffs', 'Pricing', 'Manage hospital tariff master →']
            ]
        },
        'HR Admin': {
            title: `Human Resources · ${user.full_name || user.username}`,
            sub: 'Staff Directory · Shift Rosters · Leaves & Payroll',
            status: 'HR Admin',
            tone: 'badge-info',
            cards: [
                ['staff', 'Staff Directory', 'Employees', 'Manage hospital staff records →'],
                ['rosters', 'Shift Rosters', 'Scheduling', 'Manage department shift rosters →'],
                ['nurse-assignments', 'Nurse Assignments', 'Coverage', 'Assign nurses to doctors & shifts →'],
                ['payroll', 'Payroll', 'Compensation', 'Process monthly staff payroll →']
            ]
        },
        'Radiologist': {
            title: `Radiology & PACS · ${user.full_name || user.username}`,
            sub: 'Imaging Worklist · Diagnostic Reporting · Scoped Patients',
            status: 'Radiology Active',
            tone: 'badge-info',
            cards: [
                ['radiology', 'Radiology & PACS', 'Imaging Queue', 'Review imaging orders and submit reports →'],
                ['patients', 'Patients', 'Scoped Patients', 'View imaging-ordered patient profiles →']
            ]
        },
        'Vendor Support': {
            title: `L3 Vendor Diagnostics · ${user.full_name || user.username}`,
            sub: 'System Audit Logs · Time-Limited Support Session',
            status: 'Support Session',
            tone: 'badge-warning',
            cards: [
                ['audit', 'Audit Trail', 'System Logs', 'Inspect diagnostic and error audit logs →']
            ]
        },
        'Demo Evaluator': {
            title: `TQM Evaluation Tour · ${user.full_name || user.username}`,
            sub: 'Read-Only Walkthrough · Zero Write Mutations Allowed',
            status: 'Read-Only Evaluator',
            tone: 'badge-neutral',
            cards: [
                ['patients', 'Patients & UHID', 'Directory', 'Browse master patient index →'],
                ['appointments', 'Appointments', 'Schedule', 'Inspect clinical scheduling →'],
                ['bedboard', 'Bed Board', 'Ward Matrix', 'Inspect real-time bed occupancy →'],
                ['audit', 'Audit Trail', 'Traceability', 'Verify immutable audit logs →']
            ]
        }
    };

    const cfg = specs[role] || {
        title: `Hospital Operations Command · ${user.full_name || user.username}`,
        sub: 'Hospital Census · Clinical Governance · Security & Audit Oversight',
        status: role,
        tone: 'badge-info',
        cards: [
            ['patients', 'Patient Records', 'UHID Directory', 'Master patient index →'],
            ['users', 'User Accounts', 'RBAC Access', 'Manage hospital staff roles →'],
            ['audit', 'Audit Trail', 'Security Logs', 'Review immutable logs →'],
            ['backup', 'Database Backup', 'Snapshots', 'Online backup & restore →']
        ]
    };

    const permittedCards = (cfg.cards || []).filter(([tab]) => isTabPermittedByFinePerms(tab));
    const actionsHtml = permittedCards.map(([tab, _label, head]) =>
        `<button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('${tab}')">${escapeHtml(head)} →</button>`
    ).join('');

    const opdDisplayBtn = (role === 'OPD Desk Attendant' && isTabPermittedByFinePerms('opd-desk'))
        ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.open('/display/ENT', '_blank')">Live Display →</button>`
        : '';

    const actionsBarHtml = (actionsHtml || opdDisplayBtn)
        ? `<div class="workspace-actions-bar">${actionsHtml}${opdDisplayBtn}</div>`
        : '';

    container.innerHTML = `
        <div class="role-workspace-banner">
            <div class="role-workspace-header">
                <div>
                    <h2 style="font-size:18px; font-weight:500; margin:0;">${escapeHtml(cfg.title)}</h2>
                    <p style="font-size:12px; margin:2px 0 0;">${escapeHtml(cfg.sub)}</p>
                </div>
                <span class="badge ${cfg.tone}">${escapeHtml(cfg.status)}</span>
            </div>
            ${actionsBarHtml}
        </div>
    `;
    renderFirstRunHint(role);
}

// Dismissible First-Run Hint Banner (Phase 5)
function renderFirstRunHint(role) {
    const box = document.getElementById('firstRunHintBanner');
    if (!box || !role) return;
    const key = `hms_hint_dismissed_${role.toLowerCase().replace(/[^a-z0-9]/g, '_')}`;
    try {
        if (localStorage.getItem(key) === '1') {
            box.hidden = true;
            return;
        }
    } catch (_) {}

    const hints = {
        'Receptionist': [
            '1. Use <strong>My tasks → Register patient</strong> (only 4 required fields first).',
            '2. Press <strong>/</strong> anytime to open Search &amp; Recent patients.',
            '3. Click any patient or appointment row to open details in the side panel.'
        ],
        'OPD Desk Attendant': [
            '1. Search patient by name, phone, or UHID in <strong>Check In Arrival</strong>.',
            '2. Click <strong>Call next patient</strong> in the top-right to advance the queue.',
            '3. Use <strong>...</strong> menu to open the waiting room display screen.'
        ],
        'Doctor': [
            '1. Press <strong>/</strong> to load a patient from your Recent list.',
            '2. Use <strong>My tasks</strong> on the left to jump between Records, Prescriptions, and Orders.',
            '3. Allergies trigger automatic clinical warnings before saving prescriptions.'
        ],
        'Nurse': [
            '1. Switch between <strong>Ward patients</strong>, <strong>Record vitals</strong>, and <strong>Doctor orders</strong> tabs.',
            '2. SpO2 values under 90% notify the attending doctor automatically.',
            '3. Click any patient row to view full ward and allergy details.'
        ],
        'Lab Technician': [
            '1. Unpaid or urgent orders appear at the top of <strong>Lab tests</strong>.',
            '2. Click a row or inline button: <strong>Collect → Enter result → Verify → Release</strong>.',
            '3. Use the <strong>Columns</strong> menu to show or hide extra analyzer columns.'
        ],
        'Cashier': [
            '1. Unpaid bills sort to the top of <strong>Bills</strong>.',
            '2. Click <strong>Mark Paid</strong> or click any row to open the receipt side drawer.',
            '3. Use <strong>New bill</strong> (+ New bill) with optional charges tucked under More details.'
        ]
    };

    const tips = hints[role] || [
        '1. Use <strong>My tasks</strong> at the top of the sidebar for your 3 daily shortcuts.',
        '2. Press <strong>/</strong> to search patients and open Recent records.',
        '3. Click any table row for a side-panel summary, or open <strong>... → Page help</strong>.'
    ];

    box.hidden = false;
    box.innerHTML = `
        <div class="first-run-tips">
            ${tips.map(t => `<span class="first-run-tip">${t}</span>`).join('')}
        </div>
        <div style="display:flex; gap:6px; align-items:center;">
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsOpenPageHelp && window.hmsOpenPageHelp(currentTab || 'dashboard')">Page guide</button>
            <button type="button" class="btn btn-secondary btn-sm" id="dismissFirstRunHintBtn">Dismiss</button>
        </div>
    `;
    document.getElementById('dismissFirstRunHintBtn')?.addEventListener('click', () => {
        try { localStorage.setItem(key, '1'); } catch (_) {}
        box.hidden = true;
    });
}
window.renderFirstRunHint = renderFirstRunHint;

// Single-job Subtab Switcher (Nursing, etc.)
window.hmsSwitchSubtab = function(group, subtab) {
    document.querySelectorAll(`.subtab-btn[data-subtab-group="${group}"]`).forEach(b => {
        b.classList.toggle('active', b.getAttribute('data-subtab') === subtab);
    });
    document.querySelectorAll(`.subtab-panel[data-subtab-group="${group}"]`).forEach(p => {
        p.hidden = p.getAttribute('data-subtab') !== subtab;
    });
};

// Per-Page 5-Line Plain-Language Help Drawer ('?' Guide)
window.hmsOpenPageHelp = function(tabId) {
    const drawer = document.getElementById('pageHelpDrawer');
    const overlay = document.getElementById('pageHelpDrawerOverlay');
    if (!drawer || !overlay) return;
    const guides = {
        dashboard: ['Overview of live workload scoped strictly to your role.', 'Top tiles show up to 4 priority indicators above the fold.', 'Charts compare wait time and turnaround targets against hospital limits.', 'Use My tasks on the left to jump straight into frequent work.', 'Expand More indicators below charts for secondary counts.'],
        patients: ['Use + New patient (top right) or fill the 4 required fields on the left.', 'Optional fields like address and ward live under More details.', 'Click any row to open the full patient record in a side panel.', 'Use the sticky filter bar above the table to search or toggle Columns.', 'After saving, click Book an appointment? in the green banner to continue.'],
        appointments: ['Search an existing patient or pick a newly registered patient.', 'Date defaults to today; click Free Slots to pick open doctor times.', 'Use the status and date filters to show waiting or scheduled visits.', 'Click any row to edit details or cancel with confirmation + 8s Undo.', 'Select multiple checkboxes to cancel appointments in bulk.'],
        'opd-desk': ['Verify the active department dropdown at the top of Check-In.', 'Search patient by name, UHID, or phone and click Issue Token.', 'Click Call next patient (top right) to bring the next waiting token in.', 'Use ... -> Open waiting room display for the public token monitor.', 'Waiting and emergency patients sort automatically to the top.'],
        emr: ['Search a patient by name or UHID or press / for your Recent list.', 'Review allergy warnings before prescribing medications.', 'Inspect clinical encounters, lab reports, and vitals chronologically.', 'Use My tasks to switch to Prescriptions or Orders in one click.', 'All record lookups and edits are logged for audit accuracy.'],
        lab: ['Billing Pending and Ordered tests sort to the top of the queue.', 'Click Collect sample once billing is cleared by the Cashier.', 'Click Enter result to record numeric readings against reference ranges.', 'Verify before releasing so unverified reports cannot be published.', 'Click any row to view Department, Reference Range, and Pathologist details.'],
        nursing: ['Use the subtabs above to focus on Ward patients, Record vitals, or Doctor orders.', 'Select an inpatient bed and enter SpO2 (%) — below 90% alerts the doctor.', 'Expand More details only when recording blood pressure, pulse, or temperature.', 'Mark doctor orders completed from the Doctor orders tab.', 'Click any ward patient row to view allergies and admission notes.'],
        billing: ['Pick a patient and review the default consultation fee and grand total.', 'Expand More details only when room or medicine charges apply.', 'Unpaid bills appear at the top of the table for immediate collection.', 'Click Mark Paid or click any row to inspect charges and print a receipt.', 'After saving, click Print receipt? in the confirmation banner.']
    };
    const key = tabId || currentTab || 'dashboard';
    const lines = guides[key] || [
        'Use the top-right primary button to start a new entry.',
        'Secondary exports, refresh tools, and guides live inside the ... menu.',
        'Click any row in a table to view all fields inside the side drawer.',
        'Use the sticky filter bar above tables to filter by text, status, or date.',
        'Press / to search patients or ? for keyboard shortcuts.'
    ];
    document.getElementById('pageHelpTitle').textContent = `Guide · ${key.replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}`;
    document.getElementById('pageHelpSubtitle').textContent = '5-step plain-language workflow summary';
    document.getElementById('pageHelpBody').innerHTML = `<ol class="help-guide-list">${lines.map(l => `<li>${escapeHtml(l)}</li>`).join('')}</ol>`;
    overlay.hidden = false;
    drawer.hidden = false;
    document.getElementById('pageHelpCloseBtn')?.focus();
};

window.hmsClosePageHelp = function() {
    const drawer = document.getElementById('pageHelpDrawer');
    const overlay = document.getElementById('pageHelpDrawerOverlay');
    if (drawer) drawer.hidden = true;
    if (overlay) overlay.hidden = true;
};

// Real implementations for Nursing, Bed Board, Comms, Departments tabs
async function loadNursingData() {
    if (!hasModulePermission(currentPermissions, 'inpatient', 'view')) return;
    try {
        const canViewOrders = hasModulePermission(currentPermissions, 'clinical', 'view') || hasModulePermission(currentPermissions, 'inpatient', 'view');
        const [inpRes, ordRes] = await Promise.all([
            fetch('/api/nursing/inpatients'),
            canViewOrders ? fetch('/api/clinical-orders') : Promise.resolve({ ok: true, json: async () => [] })
        ]);
        const inpatients = inpRes.ok ? await inpRes.json() : [];
        const orders = ordRes.ok ? await ordRes.json() : [];

        const tbody = document.getElementById('nursing-inpatients-table-body');
        const cntBadge = document.getElementById('nursing-patient-count');
        const sel = document.getElementById('nv-patient-select');

        if (cntBadge) cntBadge.textContent = `${Array.isArray(inpatients) ? inpatients.length : 0} Inpatients`;
        if (sel && Array.isArray(inpatients)) {
            sel.innerHTML = '<option value="">Select Inpatient Bed...</option>' + inpatients.map(p =>
                `<option value="${p.patient_id}" data-room="${escapeHtml(p.room_number || '')}">Bed ${escapeHtml(p.room_number || p.room_id || '--')} · ${escapeHtml(p.full_name)}</option>`
            ).join('');
        }
        if (tbody) {
            if (!Array.isArray(inpatients) || !inpatients.length) {
                tbody.innerHTML = `<tr><td colspan="9">${window.hmsUiPolish ? window.hmsUiPolish.renderEmptyStateHtml('No active ward inpatients', 'Inpatients appear here once admitted to a bed.') : 'No ward inpatients.'}</td></tr>`;
            } else {
                tbody.innerHTML = inpatients.map(p => `
                    <tr data-record-type="inpatient" data-record-id="${p.patient_id}" data-record-name="${escapeHtml(p.full_name)}">
                        <td><span class="mono-num" style="font-weight:600;">${escapeHtml(p.room_number || p.room_id || '--')}</span></td>
                        <td>${escapeHtml(p.ward_name || p.room_type || 'Ward')}</td>
                        <td><strong>${escapeHtml(p.full_name)}</strong></td>
                        <td>${escapeHtml(p.gender || '-')}</td>
                        <td><span class="badge badge-info">${escapeHtml(p.blood_group || '-')}</span></td>
                        <td>${p.allergies && p.allergies !== 'None' ? `<span class="badge badge-danger">${escapeHtml(p.allergies)}</span>` : '<span class="badge badge-neutral">None</span>'}</td>
                        <td><span class="mono-num">${escapeHtml(p.admission_date || '-')}</span></td>
                        <td>${escapeHtml(p.diagnosis || 'Under care')}</td>
                        <td><button type="button" class="btn btn-primary btn-sm" onclick="window.hmsSwitchSubtab('nursing','vitals'); document.getElementById('nv-patient-select').value='${p.patient_id}'; document.getElementById('nv-spo2')?.focus();">Record vitals</button></td>
                    </tr>
                `).join('');
            }
        }

        const ordCont = document.getElementById('nursing-orders-container');
        const ordBadge = document.getElementById('nursing-orders-count');
        const pendingOrders = Array.isArray(orders) ? orders.filter(o => !['Completed', 'Cancelled'].includes(o.status)) : [];
        if (ordBadge) ordBadge.textContent = `${pendingOrders.length} Pending`;
        if (ordCont) {
            if (!pendingOrders.length) {
                ordCont.innerHTML = window.hmsUiPolish ? window.hmsUiPolish.renderEmptyStateHtml('All doctor orders completed', 'New inpatient orders appear here immediately.') : '<p>No pending orders.</p>';
            } else {
                ordCont.innerHTML = pendingOrders.map(o => `
                    <div class="card" style="padding:12px; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center; gap:10px;">
                        <div>
                            <strong>${escapeHtml(o.patient_name || ('Patient #' + o.patient_id))}</strong>
                            <span class="badge ${hmsStatusBadgeClass(o.urgency || o.status)}" style="margin-left:6px;">${escapeHtml(o.urgency || o.status)}</span>
                            <div style="font-size:12px; color:var(--color-text-muted); margin-top:3px;">${escapeHtml(o.order_text || o.notes || 'Clinical instruction')}</div>
                        </div>
                        <button type="button" class="btn btn-primary btn-sm" onclick="window.hmsCompleteNursingOrder(${o.order_id})">Mark done</button>
                    </div>
                `).join('');
            }
        }
    } catch (_) {}
    window.hmsLoadNursingMarAndMissing && window.hmsLoadNursingMarAndMissing();
}
window.loadNursingData = loadNursingData;

window.hmsLoadNursingMarAndMissing = async function() {
    try {
        const [missRes, marRes] = await Promise.all([
            fetch('/api/nursing/mar/missing-doses'),
            fetch('/api/nursing/mar')
        ]);
        if (missRes.ok) {
            const missed = await missRes.json();
            const badge = document.getElementById('nursing-missing-badge');
            const cnt = document.getElementById('nursing-missing-count');
            const tbody = document.getElementById('nursing-missing-doses-body');
            if (badge) {
                badge.textContent = missed.length;
                badge.style.display = missed.length ? 'inline-block' : 'none';
            }
            if (cnt) cnt.textContent = `${missed.length} Overdue`;
            if (tbody) {
                tbody.innerHTML = missed.length ? missed.map(m => `
                    <tr>
                        <td><strong>${escapeHtml(m.patient_name || ('#' + m.patient_id))}</strong> (${escapeHtml(m.uhid || '')})</td>
                        <td>${escapeHtml(m.medicine_name)} (${escapeHtml(m.dosage)})</td>
                        <td>${escapeHtml(m.scheduled_time)}</td>
                        <td><span class="badge badge-danger">${Number(m.overdue_minutes || 0)} min</span></td>
                        <td><button type="button" class="btn btn-sm btn-primary" onclick="window.hmsAdministerMar(${m.mar_id})">Administer</button></td>
                    </tr>
                `).join('') : '<tr><td colspan="5" class="empty-state-cell">No overdue scheduled doses right now.</td></tr>';
            }
        }
        if (marRes.ok) {
            const list = await marRes.json();
            const tbody = document.getElementById('nursing-mar-history-body');
            if (tbody) {
                tbody.innerHTML = list.length ? list.slice(0, 20).map(m => `
                    <tr>
                        <td>#${m.patient_id}</td>
                        <td><strong>${escapeHtml(m.medicine_name)}</strong> (${escapeHtml(m.dosage)})</td>
                        <td>${m.is_prn ? `<span class="badge badge-warning" title="${escapeHtml(m.prn_indication || '')}">PRN</span>` : '<span class="badge badge-info">Scheduled</span>'}</td>
                        <td><span class="badge ${m.status === 'Given' ? 'badge-success' : 'badge-warning'}">${escapeHtml(m.status)}</span></td>
                        <td>${m.status === 'Scheduled' ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsAdministerMar(${m.mar_id})">Give</button>` : escapeHtml(m.administered_time || m.scheduled_time || '-')}</td>
                    </tr>
                `).join('') : '<tr><td colspan="5" class="empty-state-cell">No MAR records found.</td></tr>';
            }
        }
    } catch (_) {}
};

window.hmsAdministerMar = async function(marId) {
    const res = await fetch(`/api/nursing/mar/${marId}/administer`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('MAR administration recorded');
        window.hmsLoadNursingMarAndMissing();
    } else {
        showToast(data.error || 'Could not administer MAR dose', true);
    }
};

window.hmsSubmitPrnMar = async function(e) {
    e.preventDefault();
    const payload = {
        patient_id: Number(document.getElementById('prn-patient-id')?.value || 0),
        medicine_name: document.getElementById('prn-medicine')?.value || '',
        dosage: document.getElementById('prn-dosage')?.value || '',
        is_prn: true,
        prn_min_interval_hours: Number(document.getElementById('prn-interval')?.value || 4),
        prn_indication: document.getElementById('prn-indication')?.value || ''
    };
    const res = await fetch('/api/nursing/mar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast('PRN dose scheduled (safety guards passed)');
        document.getElementById('nursingPrnForm')?.reset();
        window.hmsLoadNursingMarAndMissing();
    } else {
        showToast(data.error || 'PRN safety check failed', true);
    }
};

window.hmsCompleteNursingOrder = async function(orderId) {
    const res = await fetch(`/api/clinical-orders/${orderId}/complete`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) {
        showToast('Order marked completed');
        loadNursingData();
    } else {
        showToast('Could not complete order', true);
    }
};

async function handleNursingVitalsSubmit(e) {
    e.preventDefault();
    const patId = document.getElementById('nv-patient-select')?.value;
    const spo2 = parseInt(document.getElementById('nv-spo2')?.value || '98', 10);
    if (!patId) {
        showToast('Select an inpatient bed first', true);
        return;
    }
    const sys = document.getElementById('nv-systolic')?.value;
    const dia = document.getElementById('nv-diastolic')?.value;
    const pulse = document.getElementById('nv-pulse')?.value;
    const temp = document.getElementById('nv-temp')?.value;
    const vitalsPayload = {
        systolic: sys ? parseInt(sys, 10) : 120,
        diastolic: dia ? parseInt(dia, 10) : 80,
        pulse: pulse ? parseInt(pulse, 10) : 72,
        temperature: temp ? parseFloat(temp) : 98.6,
        spo2
    };
    const canClinicalCreate = hasModulePermission(currentPermissions, 'clinical', 'create');
    const url = canClinicalCreate ? `/api/patients/${parseInt(patId, 10)}/vitals` : '/api/triage/evaluate';
    const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(vitalsPayload)
    });
    if (res.ok) {
        const result = await res.json().catch(() => ({}));
        const tierMsg = result.tier ? ` (${result.tier})` : '';
        showToast(spo2 < 90 ? `Critical SpO2 logged${tierMsg} and doctor alerted!` : `Inpatient vitals recorded${tierMsg}`);
        document.getElementById('nursingVitalsForm')?.reset();
    } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.message || err.error || 'Could not record vitals', true);
    }
}
window.handleNursingVitalsSubmit = handleNursingVitalsSubmit;

async function loadWardsForFilter() {
    const sel = document.getElementById('bedboard-ward-filter');
    if (!sel) return;
    try {
        const res = await fetch('/api/wards');
        if (!res.ok) return;
        const wards = await res.json();
        sel.innerHTML = '<option value="">All Wards</option>' + (Array.isArray(wards) ? wards.map(w =>
            `<option value="${w.ward_id}">${escapeHtml(w.name || w.ward_name)}</option>`
        ).join('') : '');
    } catch (_) {}
}
window.loadWardsForFilter = loadWardsForFilter;

async function loadBedBoard(wardId = '') {
    try {
        const url = wardId ? `/api/wards/bed-board?ward_id=${encodeURIComponent(wardId)}` : '/api/wards/bed-board';
        const res = await fetch(url);
        if (!res.ok) return;
        const data = await res.json();
        const beds = Array.isArray(data) ? data : (data.beds || []);
        const stats = (!Array.isArray(data) && data.stats) ? data.stats : {
            total: beds.length,
            available: beds.filter(b => b.status === 'Available').length,
            occupied: beds.filter(b => b.status === 'Occupied').length,
            cleaning: beds.filter(b => String(b.status || '').startsWith('Cleaning')).length,
        };
        const setEl = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = String(v); };
        setEl('bb-stat-total', stats.total || 0);
        setEl('bb-stat-available', stats.available || 0);
        setEl('bb-stat-occupied', stats.occupied || 0);
        setEl('bb-stat-cleaning', stats.cleaning || 0);
        setEl('bb-stat-rate', `${stats.total ? Math.round(((stats.occupied || 0) / stats.total) * 100) : 0}%`);

        const cont = document.getElementById('bed-matrix-container');
        if (!cont) return;
        if (!beds.length) {
            cont.innerHTML = window.hmsUiPolish ? window.hmsUiPolish.renderEmptyStateHtml('No beds match this filter', 'Select All Wards or add a room in Admin.') : '<p>No beds found.</p>';
            return;
        }
        cont.innerHTML = beds.map(b => `
            <div class="stat-card ${b.status === 'Occupied' ? 'danger' : b.status === 'Available' ? 'green' : 'amber'}">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="mono-num" style="font-weight:700;">Room ${escapeHtml(b.room_number)}</span>
                    <span class="badge ${hmsStatusBadgeClass(b.status)}">${escapeHtml(b.status)}</span>
                </div>
                <div style="font-size:12px; color:var(--color-text-muted);">${escapeHtml(b.room_type)} · ${escapeHtml(b.ward_name || 'Ward')}</div>
                <div style="font-size:13px; font-weight:600; margin-top:4px;">${b.patient_name ? escapeHtml(b.patient_name) : (b.status === 'Isolation' ? 'Isolation (Blocked)' : 'Available')}</div>
                ${hasFinePerm('inpatient.bed.status_update') && b.status !== 'Occupied' ? `<div style="margin-top:6px;"><button type="button" class="btn btn-secondary btn-sm" onclick="window.hmsToggleIsolationBed(${b.room_id}, '${b.status === 'Isolation' ? 'Available' : 'Isolation'}')">${b.status === 'Isolation' ? 'Clear Isolation' : 'Set Isolation'}</button></div>` : ''}
            </div>
        `).join('');
    } catch (_) {}
}
window.hmsToggleIsolationBed = async function(roomId, nextStatus) {
    try {
        const res = await fetch(`/api/wards/beds/${roomId}/status`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: nextStatus })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to update bed status', true); return; }
        showToast(`Bed updated to ${nextStatus}`);
        loadBedBoard();
    } catch (_) { showToast('Network error updating bed', true); }
};
window.loadBedBoard = loadBedBoard;

async function loadCommsData() {
    if (!hasModulePermission(currentPermissions, 'clinical', 'view') && !hasModulePermission(currentPermissions, 'inpatient', 'view')) return;
    try {
        const res = await fetch('/api/communication/messages');
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('comms-table-body');
        if (!tbody) return;
        if (!Array.isArray(list) || !list.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="empty-state-cell">No ward communication logs yet.</td></tr>';
            return;
        }
        tbody.innerHTML = list.map(m => `
            <tr>
                <td class="mono-num">#${m.message_id}</td>
                <td class="mono-num">${escapeHtml(m.created_at || '-')}</td>
                <td>${escapeHtml(m.sender_name || m.sender || '-')}</td>
                <td>${escapeHtml(m.patient_name || '-')}</td>
                <td>${escapeHtml(m.message || m.notes || '-')}</td>
                <td><span class="badge ${hmsStatusBadgeClass(m.priority || 'Routine')}">${escapeHtml(m.priority || 'Normal')}</span></td>
            </tr>
        `).join('');
    } catch (_) {}
}
window.loadCommsData = loadCommsData;

async function loadDepartments() {
    if (!hasModulePermission(currentPermissions, 'front_office', 'view') &&
        !hasModulePermission(currentPermissions, 'admin', 'view') &&
        !hasModulePermission(currentPermissions, 'people', 'view') &&
        !hasModulePermission(currentPermissions, 'opd_desk', 'view') &&
        !hasModulePermission(currentPermissions, 'quality', 'view')) return;
    try {
        const res = await fetch('/api/departments');
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('departments-table-body') || document.getElementById('departmentsTableBody');
        if (!tbody || !Array.isArray(list)) return;
        const totEl = document.getElementById('dept-stat-total');
        const opdEl = document.getElementById('dept-stat-opd');
        const ipdEl = document.getElementById('dept-stat-ipd');
        const docEl = document.getElementById('dept-stat-doctors');
        if (totEl) totEl.textContent = list.length;
        if (opdEl) opdEl.textContent = list.filter(d => Number(d.has_opd) === 1).length;
        if (ipdEl) ipdEl.textContent = list.filter(d => Number(d.has_ipd) === 1).length;
        if (docEl) docEl.textContent = list.reduce((s, d) => s + Number(d.doctor_count || 0), 0);
        const canEditDept = hasModulePermission(currentPermissions, 'admin', 'edit');
        tbody.innerHTML = list.map(d => {
            const active = d.active === undefined || Number(d.active) === 1;
            return `
            <tr>
                <td class="mono-num">${escapeHtml(d.code)}</td>
                <td><strong>${escapeHtml(d.name)}</strong> ${active ? '' : '<span class="badge badge-neutral">Inactive</span>'}</td>
                <td>${escapeHtml(d.location || 'OPD Block')}</td>
                <td class="mono-num">${d.doctor_count ?? '--'}</td>
                <td>${escapeHtml(d.scope || (d.has_opd ? 'OPD' : '') + (d.has_ipd ? ' / IPD' : '') || 'Clinical')}</td>
                <td class="mono-num">${escapeHtml(d.phone || '-')}</td>
                <td>
                    <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsViewDepartmentDetail && window.hmsViewDepartmentDetail(${d.department_id})">Details</button>
                    ${canEditDept ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsToggleDepartmentActive(${d.department_id})">${active ? 'Deactivate' : 'Activate'}</button>` : ''}
                </td>
            </tr>`;
        }).join('');
    } catch (_) {}
}
window.hmsToggleDepartmentActive = async function(deptId) {
    const res = await fetch(`/api/departments/${deptId}/toggle-active`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (res.ok) { showToast('Department status updated'); loadDepartments(); }
};
window.loadDepartments = loadDepartments;

async function loadSpecializedDoctors() {
    if (!hasModulePermission(currentPermissions, 'front_office', 'view') &&
        !hasModulePermission(currentPermissions, 'clinical', 'view') &&
        !hasModulePermission(currentPermissions, 'people', 'view') &&
        !hasModulePermission(currentPermissions, 'admin', 'view')) return;
    try {
        const res = await fetch('/api/doctors');
        if (!res.ok) return;
        const list = await res.json();
        const tbody = document.getElementById('specialized-doctors-table-body') || document.getElementById('specializedDoctorsTableBody');
        if (!tbody || !Array.isArray(list)) return;
        tbody.innerHTML = list.map(d => `
            <tr>
                <td class="mono-num">#${d.doctor_id}</td>
                <td><strong>${escapeHtml(d.full_name)}</strong></td>
                <td>${escapeHtml(d.department)}</td>
                <td>${escapeHtml(d.specialization || d.department)}</td>
                <td>${escapeHtml(d.qualifications || 'MD / MS')}</td>
                <td>${escapeHtml(d.experience || '5+ yrs')}</td>
                <td class="mono-num">${escapeHtml(d.opd_room || 'OPD')}</td>
                <td class="mono-num">₹${d.fee || 500}</td>
                <td class="mono-num">${escapeHtml(d.phone || '-')}</td>
            </tr>
        `).join('');
    } catch (_) {}
}
window.loadSpecializedDoctors = loadSpecializedDoctors;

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
    if (!q) {
        applyRolePermissions(activeUserRole, currentPermissions);
        return;
    }
    document.querySelectorAll('.sidebar-group').forEach(group => {
        let hasMatch = false;
        group.querySelectorAll('.nav-item').forEach(item => {
            const label = (item.querySelector('.nav-label')?.textContent || '').toLowerCase();
            const tip = (item.getAttribute('title') || '').toLowerCase();
            const isAllowed = isNavItemAllowedForRole(item, activeUserRole, currentPermissions);
            if (!isAllowed) {
                item.style.display = 'none';
                return;
            }
            if (label.includes(q) || tip.includes(q)) {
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
            if (hasMatch) {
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

// ================= PHASE 3: OWNER L1 SUMMARY, AUDIT CHAIN & SOD APPROVALS =================
async function renderOwnerDashboard(container) {
    try {
        const res = await fetch('/api/owner/summary');
        if (!res.ok) {
            container.innerHTML = '<div class="form-card"><p>Unable to load L1 executive summary.</p></div>';
            return;
        }
        const d = await res.json();
        const k = d.totals || {};
        const deptRows = Array.isArray(d.department_breakdown) ? d.department_breakdown : [];
        container.innerHTML = `
            <div class="grid-dashboard" style="grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); margin-bottom:18px;">
                <div class="stat-card"><span class="stat-label">Total Revenue (Collected)</span><span class="stat-value">₹${Number(k.collected_revenue || 0).toLocaleString('en-IN')}</span></div>
                <div class="stat-card"><span class="stat-label">Outstanding Bills</span><span class="stat-value">₹${Number(k.pending_revenue || 0).toLocaleString('en-IN')}</span></div>
                <div class="stat-card"><span class="stat-label">Bed Occupancy Rate</span><span class="stat-value">${k.bed_occupancy_pct ?? 0}%</span><div style="font-size:12px; color:var(--color-text-muted); margin-top:4px;">${k.occupied_beds ?? 0} / ${k.total_beds ?? 0} beds</div></div>
                <div class="stat-card"><span class="stat-label">Active Clinical Workforce</span><span class="stat-value">${k.active_doctors ?? 0} Doctors · ${k.active_staff ?? 0} Staff</span><div style="font-size:12px; color:var(--color-text-muted); margin-top:4px;">Process Sigma: ${k.sigma_level ?? 0}σ (Zero PII view)</div></div>
            </div>
            <div class="table-card">
                <div class="table-header">
                    <h3>Department Appointment &amp; Census Breakdown (Aggregated L1 — Zero PII)</h3>
                </div>
                <div class="table-responsive">
                    <table>
                        <thead><tr><th>Department</th><th>Scheduled / Checked-In Appts</th><th>Completed Appts</th></tr></thead>
                        <tbody>
                            ${deptRows.length ? deptRows.map(r => `<tr><td><strong>${escapeHtml(r.department)}</strong></td><td class="mono-num">${r.total_appointments || 0}</td><td class="mono-num">${r.completed_appointments || 0}</td></tr>`).join('') : '<tr><td colspan="3" class="empty-state-cell">No department activity recorded.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    } catch (_) {}
}

window.hmsClearAuditFilters = function() {
    ['auditFilterTable', 'auditFilterAction', 'auditFilterUser', 'auditFilterDate'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = '';
    });
    loadAuditLogs();
};

window.hmsVerifyAuditChain = async function() {
    const statusEl = document.getElementById('auditChainVerifyStatus');
    try {
        const res = await fetch('/api/audit/verify');
        const data = await res.json();
        if (!res.ok) {
            showToast(data.error || 'Audit chain verification failed', true);
            return;
        }
        if (statusEl) {
            if (data.valid) {
                statusEl.textContent = `Verified: ${data.total_rows ?? data.checked_rows ?? 0} rows intact`;
                statusEl.style.color = 'var(--color-ok, #10b981)';
            } else {
                statusEl.textContent = `TAMPER DETECTED @ #${data.broken_at_log_id}`;
                statusEl.style.color = 'var(--color-danger, #B3261E)';
            }
        }
        showToast(data.valid ? `Audit hash chain verified (${data.total_rows ?? data.checked_rows ?? 0} rows intact).` : `Tampering detected at log #${data.broken_at_log_id}!`, !data.valid);
    } catch (e) {
        showToast('Failed to verify audit hash chain', true);
    }
};

window.hmsLoadApprovals = async function() {
    // 1. Pending Four-Eyes Approvals
    const canApprovals = hasModulePermission(currentPermissions, 'admin', 'view') ||
        hasModulePermission(currentPermissions, 'compliance', 'view') ||
        hasModulePermission(currentPermissions, 'quality', 'view') ||
        hasModulePermission(currentPermissions, 'finance', 'view');
    if (canApprovals) {
        try {
            const res = await fetch('/api/approvals');
            const tbody = document.getElementById('pendingApprovalsTableBody');
            if (tbody) {
                if (!res.ok) {
                    tbody.innerHTML = '<tr><td colspan="7" class="empty-state-cell">Approval queue restricted for this role.</td></tr>';
                } else {
                    const list = await res.json();
                    if (!Array.isArray(list) || !list.length) {
                        renderTableEmptyRow(tbody, 7, 'No four-eyes approval requests yet', 'Sensitive admin and finance actions appear here.');
                    } else {
                        const canDecide = activeUserRole !== 'Demo Evaluator' && (
                            hasModulePermission(currentPermissions, 'admin', 'approve') ||
                            hasModulePermission(currentPermissions, 'compliance', 'approve') ||
                            hasModulePermission(currentPermissions, 'finance', 'approve') ||
                            hasModulePermission(currentPermissions, 'quality', 'approve')
                        );
                        tbody.innerHTML = list.map(a => `
                            <tr>
                                <td class="mono-num">#${a.approval_id}</td>
                                <td><code>${escapeHtml(a.action_type)}</code></td>
                                <td class="mono-num">${escapeHtml(a.target_table)}${a.target_id ? ` #${a.target_id}` : ''}</td>
                                <td>${escapeHtml(a.requested_by)} <span class="badge badge-neutral">${escapeHtml(a.requester_role)}</span></td>
                                <td><span class="badge ${a.status === 'Approved' ? 'badge-success' : a.status === 'Rejected' ? 'badge-danger' : 'badge-warning'}">${escapeHtml(a.status)}</span></td>
                                <td class="mono-num">${escapeHtml(a.created_at || '-')}</td>
                                <td>
                                    ${(a.status === 'Pending' && canDecide)
                                        ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsDecideApproval(${a.approval_id}, 'approve')">Approve</button>
                                           <button type="button" class="btn btn-sm btn-danger" onclick="window.hmsDecideApproval(${a.approval_id}, 'reject')">Reject</button>`
                                        : `<span style="font-size:12px; color:var(--color-text-muted);">${escapeHtml(a.approved_by || 'Pending')} (${escapeHtml(a.approver_role || a.status)})</span>`
                                    }
                                </td>
                            </tr>
                        `).join('');
                    }
                }
            }
        } catch (_) {}
    }

    // 2. Break-Glass Review Queue
    const canBg = hasModulePermission(currentPermissions, 'compliance', 'view') ||
        hasModulePermission(currentPermissions, 'admin', 'view') ||
        hasModulePermission(currentPermissions, 'quality', 'view');
    const bgCard = document.getElementById('breakGlassReviewCard');
    if (!canBg) {
        if (bgCard) bgCard.style.display = 'none';
    } else {
        try {
            const res = await fetch('/api/compliance/break-glass');
            const tbody = document.getElementById('breakGlassReviewTableBody');
            if (tbody) {
                if (!res.ok) {
                    if (bgCard) bgCard.style.display = 'none';
                } else {
                    if (bgCard) bgCard.style.display = '';
                    const list = await res.json();
                    if (!Array.isArray(list) || !list.length) {
                        renderTableEmptyRow(tbody, 7, 'No break-glass events logged', 'Administrator PII unmasks appear here for compliance review.');
                    } else {
                        const canReviewBg = activeUserRole !== 'Demo Evaluator' && (
                            hasModulePermission(currentPermissions, 'compliance', 'approve') ||
                            hasModulePermission(currentPermissions, 'quality', 'approve')
                        );
                        tbody.innerHTML = list.map(b => `
                            <tr>
                                <td class="mono-num">#BG-${b.bg_id}</td>
                                <td>${escapeHtml(b.username)} <span class="badge badge-neutral">${escapeHtml(b.role)}</span></td>
                                <td class="mono-num">${b.patient_id ? `#${b.patient_id}` : 'Global'}</td>
                                <td>${escapeHtml(b.reason)}</td>
                                <td class="mono-num">${escapeHtml(b.expires_at)}</td>
                                <td><span class="badge ${b.review_status === 'Reviewed' ? 'badge-success' : b.review_status === 'Flagged' ? 'badge-danger' : 'badge-warning'}">${escapeHtml(b.review_status)}</span></td>
                                <td>
                                    ${(b.review_status === 'Pending Review' && canReviewBg)
                                        ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsReviewBreakGlass(${b.bg_id}, 'Reviewed')">Verify</button>
                                           <button type="button" class="btn btn-sm btn-danger" onclick="window.hmsReviewBreakGlass(${b.bg_id}, 'Flagged')">Flag</button>`
                                        : `<span style="font-size:12px; color:var(--color-text-muted);">${escapeHtml(b.reviewed_by || b.review_status)}</span>`
                                    }
                                </td>
                            </tr>
                        `).join('');
                    }
                }
            }
        } catch (_) {}
    }

    // 3. Vendor Support Sessions
    const canSup = hasModulePermission(currentPermissions, 'admin', 'view') ||
        hasModulePermission(currentPermissions, 'compliance', 'view');
    const sec = document.getElementById('vendorSupportSection');
    if (!canSup) {
        if (sec) sec.style.display = 'none';
    } else {
        try {
            const res = await fetch('/api/admin/support-sessions');
            const tbody = document.getElementById('supportSessionsTableBody');
            if (tbody) {
                if (!res.ok) {
                    if (sec) sec.style.display = 'none';
                } else {
                    if (sec) {
                        sec.style.display = '';
                        const fc = sec.querySelector('.form-card');
                        const canGrant = activeUserRole !== 'Demo Evaluator' && hasModulePermission(currentPermissions, 'admin', 'create');
                        if (fc) fc.hidden = !canGrant;
                        sec.classList.toggle('module-layout--single', !canGrant);
                    }
                    const list = await res.json();
                    if (!Array.isArray(list) || !list.length) {
                        renderTableEmptyRow(tbody, 6, 'No vendor support sessions granted', 'Use the form to grant a time-limited support session.');
                    } else {
                        const canRevoke = activeUserRole !== 'Demo Evaluator' && hasModulePermission(currentPermissions, 'admin', 'edit');
                        tbody.innerHTML = list.map(s => `
                            <tr>
                                <td class="mono-num">#SUP-${s.session_id} · ${escapeHtml(s.vendor_username)}</td>
                                <td>${escapeHtml(s.granted_by)}</td>
                                <td>${escapeHtml(s.reason)}</td>
                                <td class="mono-num">${escapeHtml(s.expires_at)}</td>
                                <td><span class="badge ${s.revoked ? 'badge-danger' : 'badge-success'}">${s.revoked ? 'Revoked' : 'Active'}</span></td>
                                <td>${(!s.revoked && canRevoke) ? `<button type="button" class="btn btn-sm btn-danger" onclick="window.hmsRevokeSupportSession(${s.session_id})">Revoke</button>` : '-'}</td>
                            </tr>
                        `).join('');
                    }
                }
            }
        } catch (_) {}
    }
};

window.hmsDecideApproval = async function(id, decision) {
    try {
        const res = await fetch(`/api/approvals/${id}/${decision}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: decision === 'approve' ? 'Second-role verified' : 'Rejected by reviewer' })
        });
        const data = await res.json();
        showToast(data.message || data.error || 'Updated', !res.ok);
        window.hmsLoadApprovals();
    } catch (e) {
        showToast('Failed to process approval', true);
    }
};

window.hmsReviewBreakGlass = async function(bgId, status) {
    try {
        const res = await fetch(`/api/compliance/break-glass/${bgId}/review`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ review_status: status, notes: `Marked ${status} in Compliance queue` })
        });
        const data = await res.json();
        showToast(data.message || data.error || 'Updated', !res.ok);
        window.hmsLoadApprovals();
    } catch (e) {
        showToast('Failed to update review status', true);
    }
};

window.hmsGrantSupportSession = async function(ev) {
    ev.preventDefault();
    try {
        const payload = {
            vendor_username: document.getElementById('sup-username').value.trim(),
            duration_minutes: Number(document.getElementById('sup-duration').value || 60),
            reason: document.getElementById('sup-reason').value.trim(),
        };
        const res = await fetch('/api/admin/support-sessions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        showToast(data.message || data.error || 'Session updated', !res.ok);
        if (res.ok) {
            document.getElementById('sup-reason').value = '';
            window.hmsLoadApprovals();
        }
    } catch (e) {
        showToast('Failed to grant support session', true);
    }
};

window.hmsRevokeSupportSession = async function(sid) {
    try {
        const res = await fetch(`/api/admin/support-sessions/${sid}/revoke`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        const data = await res.json();
        showToast(data.message || data.error || 'Revoked', !res.ok);
        window.hmsLoadApprovals();
    } catch (e) {
        showToast('Failed to revoke session', true);
    }
};

// ================= PHASE 4: SPECIALTY TEMPLATES & DEPARTMENT DETAIL =================
window._specialtyTemplatesCache = null;

window.hmsInitEmrConsultation = async function() {
    if (!window._allDoctorChoices) await loadDoctorChoices();
    const sel = document.getElementById('enc-doctor-id');
    if (sel && Array.isArray(window._allDoctorChoices) && sel.options.length <= 1) {
        sel.innerHTML = '<option value="">-- Select Doctor --</option>' +
            window._allDoctorChoices.map(c => `<option value="${c.id}">${escapeHtml(c.label)}</option>`).join('');
    }
    if (window.currentPatientContext) {
        const pidEl = document.getElementById('enc-patient-id');
        const plblEl = document.getElementById('enc-patient-label');
        if (pidEl) pidEl.value = window.currentPatientContext.patient_id;
        if (plblEl) plblEl.value = `${window.currentPatientContext.full_name} (UHID-2026-${String(window.currentPatientContext.patient_id).padStart(4, '0')})`;
    }
    if (!window._specialtyTemplatesCache && hasModulePermission(currentPermissions, 'clinical', 'view')) {
        try {
            const res = await fetch('/api/encounters/templates');
            if (res.ok) window._specialtyTemplatesCache = await res.json();
        } catch (_) {}
    }
    const specSel = document.getElementById('enc-specialty');
    if (specSel) window.hmsRenderSpecialtyFields(specSel.value || 'General SOAP');
};

window.hmsToggleConsultationComposer = async function() {
    const card = document.getElementById('consultationComposerCard');
    if (!card) return;
    card.hidden = !card.hidden;
    if (!card.hidden) await window.hmsInitEmrConsultation();
};

window.hmsRenderSpecialtyFields = function(specialty) {
    const box = document.getElementById('specialtyFieldsContainer');
    if (!box) return;
    const tpls = window._specialtyTemplatesCache || {};
    const fields = (tpls[specialty] && Array.isArray(tpls[specialty].fields)) ? tpls[specialty].fields : [];
    if (!fields.length) {
        box.innerHTML = '<div style="grid-column:1/-1; font-size:12px; color:var(--color-text-muted);">Using standard General SOAP structured charting.</div>';
        return;
    }
    box.innerHTML = fields.map(f => {
        const reqAttr = f.required ? 'required' : '';
        const star = f.required ? ' *' : '';
        const id = `spec-field-${f.key}`;
        if (f.type === 'select') {
            return `
                <div class="form-group">
                    <label for="${id}">${escapeHtml(f.label)}${star}</label>
                    <select id="${id}" data-spec-key="${escapeHtml(f.key)}" class="form-control" ${reqAttr}>
                        ${(f.options || []).map(o => `<option value="${escapeHtml(o)}">${escapeHtml(o)}</option>`).join('')}
                    </select>
                </div>`;
        }
        return `
            <div class="form-group">
                <label for="${id}">${escapeHtml(f.label)}${star}</label>
                <input type="${escapeHtml(f.type || 'text')}" id="${id}" data-spec-key="${escapeHtml(f.key)}" class="form-control" ${reqAttr}
                       ${f.min !== undefined ? `min="${f.min}"` : ''} ${f.max !== undefined ? `max="${f.max}"` : ''}
                       placeholder="${escapeHtml(f.placeholder || '')}">
            </div>`;
    }).join('');
};

window.hmsAddDiagnosisRow = function() {
    const wrap = document.getElementById('encAdditionalDiagnoses');
    if (!wrap) return;
    const row = document.createElement('div');
    row.style.cssText = 'display:grid; grid-template-columns: 2fr 1fr auto; gap:6px; align-items:center;';
    row.innerHTML = `
        <input type="text" class="form-control enc-extra-diag-text" placeholder="Additional diagnosis">
        <input type="text" class="form-control enc-extra-diag-icd" placeholder="ICD-10 (optional)">
        <button type="button" class="btn btn-secondary btn-sm" onclick="this.parentElement.remove()">Remove</button>
    `;
    wrap.appendChild(row);
};

window.hmsLoadFollowUpsDuePanel = async function() {
    const panel = document.getElementById('followUpsDuePanel');
    if (!panel) return;
    try {
        const res = await fetch('/api/follow-ups?status=Planned');
        if (!res.ok) { panel.innerHTML = '<div class="card-header"><h4>Follow-ups Due</h4></div><p style="font-size:12px;color:var(--color-text-muted);">No follow-ups available.</p>'; return; }
        const rows = await res.json();
        panel.innerHTML = `
            <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;">
                <h4>Follow-ups Due</h4>
                <span class="badge badge-info">${rows.length}</span>
            </div>
            ${rows.length === 0 ? '<p style="font-size:12px;color:var(--color-text-muted);margin:8px 0 0;">No follow-ups due.</p>' : `
            <table class="data-table" style="font-size:12px;">
                <thead><tr><th>Due Date</th><th>Patient</th><th>Doctor</th><th>Action</th></tr></thead>
                <tbody>
                    ${rows.slice(0, 8).map(f => `
                        <tr>
                            <td class="mono-num">${escapeHtml(f.due_date)}</td>
                            <td>${escapeHtml(f.patient_name || `#${f.patient_id}`)}</td>
                            <td>${escapeHtml(f.doctor_name || `#${f.doctor_id}`)}</td>
                            <td><button type="button" class="btn btn-primary btn-sm" onclick="window.hmsBookFromFollowUp(${Number(f.patient_id)}, ${Number(f.doctor_id)}, '${escapeHtml(f.patient_name || '').replace(/'/g, "\\'")}', ${Number(f.follow_up_id)})">Book</button></td>
                        </tr>`).join('')}
                </tbody>
            </table>`}
        `;
    } catch (_) {
        panel.innerHTML = '<div class="card-header"><h4>Follow-ups Due</h4></div><p style="font-size:12px;color:var(--color-text-muted);">Unable to load follow-ups.</p>';
    }
};

window.hmsBookFromFollowUp = function(patientId, doctorId, patientName, followUpId) {
    if (typeof switchTab === 'function') switchTab('appointments');
    setTimeout(() => {
        const pidEl = document.getElementById('appt-patient-id');
        const pnameEl = document.getElementById('appt-patient-name');
        const docEl = document.getElementById('appt-doctor-id');
        if (pidEl) pidEl.value = patientId;
        if (pnameEl) pnameEl.value = patientName || `Patient #${patientId}`;
        if (docEl) docEl.value = String(doctorId);
        window._pendingFollowUpId = followUpId;
        if (typeof loadApptSlots === 'function') loadApptSlots();
    }, 60);
};

window.hmsSaveConsultation = async function(ev) {
    ev.preventDefault();
    const pid = document.getElementById('enc-patient-id')?.value;
    const did = document.getElementById('enc-doctor-id')?.value;
    const specialty = document.getElementById('enc-specialty')?.value || 'General SOAP';
    const chief = document.getElementById('enc-chief-complaint')?.value?.trim() || '';
    const diag = document.getElementById('enc-diagnosis')?.value?.trim() || '';
    const plan = document.getElementById('enc-plan')?.value?.trim() || '';
    const followUpDate = document.getElementById('enc-follow-up-date')?.value || null;
    if (!pid) {
        showToast('Search and select a patient in EMR before saving consultation.', true);
        return;
    }
    const specialty_data = {};
    document.querySelectorAll('#specialtyFieldsContainer [data-spec-key]').forEach(el => {
        const val = (el.value || '').trim();
        if (val !== '') specialty_data[el.getAttribute('data-spec-key')] = val;
    });
    const diagnoses = [];
    if (diag) diagnoses.push({ diagnosis_text: diag, is_primary: 1 });
    document.querySelectorAll('#encAdditionalDiagnoses > div').forEach(row => {
        const txt = row.querySelector('.enc-extra-diag-text')?.value?.trim() || '';
        const icd = row.querySelector('.enc-extra-diag-icd')?.value?.trim() || '';
        if (txt) diagnoses.push({ diagnosis_text: txt, icd10_code: icd || null, is_primary: 0 });
    });

    try {
        const res = await fetch('/api/encounters', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                patient_id: Number(pid),
                doctor_id: Number(did || 1),
                specialty,
                specialty_data,
                chief_complaint: chief,
                diagnosis: diag,
                diagnoses,
                plan,
                follow_up_date: followUpDate,
            }),
        });
        const data = await res.json();
        if (!res.ok) {
            showToast(data.message || data.error || 'Failed to save consultation', true);
            return;
        }
        showToast(`${specialty} consultation saved (#${data.encounter_id}).`);
        document.getElementById('consultation-composer-form')?.reset();
        const extraWrap = document.getElementById('encAdditionalDiagnoses');
        if (extraWrap) extraWrap.innerHTML = '';
        await window.hmsLoadPatientTimeline(Number(pid));
    } catch (e) {
        showToast('Failed to save consultation record', true);
    }
};

window.hmsPrintEncounter = function(idx) {
    const list = window._lastLoadedEncounters || [];
    const e = list[idx];
    if (!e) return;
    const pat = window.currentPatientContext || {};
    const hName = (window.HMS_HOSPITAL_PROFILE && window.HMS_HOSPITAL_PROFILE.hospital_name) || 'Apex Central Hospital';
    const sdata = (e.specialty_data && typeof e.specialty_data === 'object') ? e.specialty_data : {};
    const specRows = Object.entries(sdata).map(([k, v]) => `<tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">${escapeHtml(k.replace(/_/g, ' ').toUpperCase())}</th><td style="padding:6px; border:1px solid #ccc;">${escapeHtml(String(v))}</td></tr>`).join('');
    const html = `
        <div class="print-header">
            <div><div class="print-hosp-name">${escapeHtml(hName)}</div><div style="font-size:12px;">Clinical Consultation &amp; Specialty Record</div></div>
            <div style="text-align:right; font-size:12px;"><strong>${escapeHtml(e.specialty || 'General SOAP')}</strong><br>${escapeHtml(e.encounter_date || '')}</div>
        </div>
        <div class="print-patient-strip">
            <div class="print-strip-field"><span class="print-strip-label">Patient:</span><span class="print-strip-value">${escapeHtml(pat.full_name || `Patient #${e.patient_id}`)}</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Doctor:</span><span class="print-strip-value">${escapeHtml(e.doctor_name || 'Attending')} (${escapeHtml(e.department || '')})</span></div>
            <div class="print-strip-field"><span class="print-strip-label">Diagnosis:</span><span class="print-strip-value">${escapeHtml(e.diagnosis)}</span></div>
        </div>
        <p><strong>Chief Complaint:</strong> ${escapeHtml(e.chief_complaint)}</p>
        ${e.plan ? `<p><strong>Plan:</strong> ${escapeHtml(e.plan)}</p>` : ''}
        ${specRows ? `<h4>Specialty Findings (${escapeHtml(e.specialty)})</h4><table style="width:100%; border-collapse:collapse; margin-top:8px;">${specRows}</table>` : ''}
    `;
    openPrintPreview(html);
};

window.hmsViewDepartmentDetail = async function(deptId) {
    const card = document.getElementById('departmentDetailCard');
    const titleEl = document.getElementById('deptDetailTitle');
    const metaEl = document.getElementById('deptDetailMeta');
    const bodyEl = document.getElementById('deptDetailBody');
    if (!card || !bodyEl) return;
    card.hidden = false;
    bodyEl.innerHTML = '<p style="color:var(--color-text-muted);">Loading department profile...</p>';
    try {
        const res = await fetch(`/api/departments/${deptId}/detail`);
        const d = await res.json();
        if (!res.ok) {
            bodyEl.innerHTML = `<p>${escapeHtml(d.error || 'Access denied')}</p>`;
            return;
        }
        const dept = d.department || {};
        if (titleEl) titleEl.textContent = `${dept.name} (${dept.code})`;
        if (metaEl) metaEl.textContent = `Head: ${d.head_of_dept || 'Unassigned'} · Location: ${dept.location || '-'} · Desk: ${d.desk ? `${d.desk.desk_name} (${d.desk.desk_code})` : 'Central OPD Desk'}`;
        const kpis = d.kpis || {};
        const docs = Array.isArray(d.doctors) ? d.doctors : [];
        const queue = Array.isArray(d.queue) ? d.queue : [];
        bodyEl.innerHTML = `
            <div class="grid-dashboard" style="grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); margin-bottom:14px;">
                <div class="stat-card"><span class="stat-label">Active Doctors</span><span class="stat-value">${d.active_doctor_count ?? docs.length}</span></div>
                <div class="stat-card"><span class="stat-label">Waiting Queue</span><span class="stat-value">${kpis.waiting_count ?? 0}</span></div>
                <div class="stat-card"><span class="stat-label">Avg Wait Time</span><span class="stat-value">${kpis.wait_avg_minutes ?? 0}m</span></div>
                <div class="stat-card"><span class="stat-label">No-Show Rate</span><span class="stat-value">${kpis.no_show_rate_pct ?? 0}%</span></div>
            </div>
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap:14px;">
                <div>
                    <h4 style="margin:0 0 8px 0;">Doctors &amp; Weekly Schedules</h4>
                    ${docs.length ? docs.map(doc => `
                        <div style="padding:8px; border:1px solid var(--color-bg-muted); border-radius:4px; margin-bottom:6px; font-size:12px;">
                            <strong>${escapeHtml(doc.full_name)}</strong> · ${escapeHtml(doc.specialization)} (${escapeHtml(doc.room_number)})<br>
                            <span class="mono-num" style="color:var(--color-text-muted);">${(doc.schedules || []).map(s => `${s.day_label} ${s.start_time}-${s.end_time}`).join(' | ') || 'Schedule pending'}</span>
                        </div>
                    `).join('') : '<p style="font-size:12px; color:var(--color-text-muted);">No active doctors assigned to this department.</p>'}
                </div>
                <div>
                    <h4 style="margin:0 0 8px 0;">Today's Department Queue</h4>
                    ${d.queue_restricted ? '<p style="font-size:12px; color:var(--color-text-muted);">Queue patient details are restricted for your role.</p>' : (queue.length ? `
                        <table style="width:100%; font-size:12px;">
                            <thead><tr><th>Token</th><th>Patient</th><th>Status</th></tr></thead>
                            <tbody>${queue.map(q => `<tr><td class="mono-num">${escapeHtml(q.token_display)}</td><td>${escapeHtml(q.patient_name)}</td><td>${escapeHtml(q.status)}</td></tr>`).join('')}</tbody>
                        </table>
                    ` : '<p style="font-size:12px; color:var(--color-text-muted);">No patients checked into this department today.</p>')}
                </div>
            </div>
        `;
    } catch (e) {
        bodyEl.innerHTML = '<p>Failed to load department detail.</p>';
    }
};

// ================= PHASE 5: BILLING, BARCODES, CARDS, HR PAYROLL, REPORTS & EN/HI =================
window.hmsLoadBillingTariffsAndPackages = async function() {
    try {
        const tSel = document.getElementById('bill-tariff-select');
        const pSel = document.getElementById('bill-package-select');
        if (tSel && tSel.options.length <= 1) {
            const res = await fetch('/api/tariffs');
            if (res.ok) {
                const tariffs = await res.json();
                tSel.innerHTML = '<option value="">-- Optional Tariff --</option>' +
                    (Array.isArray(tariffs) ? tariffs.filter(t => t.is_active).map(t => `<option value="${t.tariff_id}" data-amt="${t.amount}">${escapeHtml(t.service_name)} (₹${Number(t.amount).toFixed(2)})</option>`).join('') : '');
            }
        }
        if (pSel && pSel.options.length <= 1 && hasModulePermission(currentPermissions, 'health_packages', 'view')) {
            const res2 = await fetch('/api/health-packages');
            if (res2.ok) {
                const pkgs = await res2.json();
                pSel.innerHTML = '<option value="">-- Optional Package --</option>' +
                    (Array.isArray(pkgs) ? pkgs.map(pk => `<option value="${pk.package_id}" data-amt="${pk.price}">${escapeHtml(pk.package_name)} (₹${Number(pk.price).toFixed(2)})</option>`).join('') : '');
            }
        }
    } catch (_) {}
};

window.hmsAccrueIpdBeds = async function() {
    const res = await fetch('/api/bills/accrue-ipd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json();
    showToast(data.message || data.error || 'IPD bed charges accrued', !res.ok);
    if (res.ok) loadBills();
};

window.hmsShowUpiQr = async function(billId) {
    const res = await fetch(`/api/bills/${billId}/upi-qr`);
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Failed to generate QR', true); return; }
    openPrintPreview(`
        <div style="text-align:center; max-width:380px; margin:0 auto; font-family:sans-serif;">
            <div style="background:#FFF8E7; border:1px solid #9A5B13; color:#9A5B13; padding:8px; font-size:12px; font-weight:600; margin-bottom:12px;">${escapeHtml(d.disclaimer)}</div>
            <h3>UPI Payment — ${escapeHtml(d.invoice_no)}</h3>
            <p><strong>${escapeHtml(d.patient_name)}</strong> · Amount: <span class="mono-num">₹${Number(d.amount).toFixed(2)}</span></p>
            <div style="margin:14px auto;">${d.qr_svg}</div>
            <div style="font-family:monospace; font-size:11px; color:var(--color-text-muted); word-break:break-all;">${escapeHtml(d.upi_uri)}</div>
        </div>
    `);
};

window.hmsRequestBillDiscount = async function(billId) {
    const amtStr = window.prompt('Enter discount amount (₹) to queue for Four-Eyes approval:');
    if (!amtStr) return;
    const reason = window.prompt('Enter clinical/administrative reason for discount:');
    if (!reason) return;
    const res = await fetch(`/api/bills/${billId}/discount-request`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ discount_amount: Number(amtStr), reason }),
    });
    const d = await res.json();
    showToast(d.message || d.error || 'Submitted', !res.ok);
};

window.hmsRequestBillRefund = async function(billId) {
    const reason = window.prompt('Enter reason for bill refund request (requires second-role approval):');
    if (!reason) return;
    const res = await fetch(`/api/bills/${billId}/refund-request`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason }),
    });
    const d = await res.json();
    showToast(d.message || d.error || 'Submitted', !res.ok);
};

window.hmsOpenDayEndClosing = async function() {
    const res = await fetch('/api/bills/day-end');
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Unable to load day-end summary', true); return; }
    const t = d.today || {};
    const html = `
        <div style="font-family:sans-serif; max-width:520px; margin:0 auto;">
            <h3>Cashier Day-End Closing Summary (Today)</h3>
            <table style="width:100%; border-collapse:collapse; margin:12px 0; font-size:13px;">
                <tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">Cash</th><td style="padding:6px; border:1px solid #ccc;">₹${Number(t.Cash || 0).toFixed(2)}</td></tr>
                <tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">Card</th><td style="padding:6px; border:1px solid #ccc;">₹${Number(t.Card || 0).toFixed(2)}</td></tr>
                <tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">UPI</th><td style="padding:6px; border:1px solid #ccc;">₹${Number(t.UPI || 0).toFixed(2)}</td></tr>
                <tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">Insurance</th><td style="padding:6px; border:1px solid #ccc;">₹${Number(t.Insurance || 0).toFixed(2)}</td></tr>
                <tr><th style="text-align:left; padding:6px; border:1px solid #ccc;">Total Collected (${t.bill_count || 0} bills)</th><td style="padding:6px; border:1px solid #ccc; font-weight:700;">₹${Number(t.total_collected || 0).toFixed(2)}</td></tr>
            </table>
            <button type="button" class="btn btn-primary" onclick="window.hmsConfirmDayEndClose()">Confirm &amp; Close Register</button>
        </div>
    `;
    openPrintPreview(html);
};

window.hmsConfirmDayEndClose = async function() {
    const res = await fetch('/api/bills/day-end', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ notes: 'Balanced cashier shift register' }) });
    const d = await res.json();
    showToast(d.message || d.error || 'Closed', !res.ok);
};

window.hmsPrintLabBarcode = async function(testId) {
    const res = await fetch(`/api/lab-tests/${testId}/barcode`);
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Failed to load barcode', true); return; }
    openPrintPreview(`
        <div style="border:1.5px solid #16201F; padding:14px; max-width:320px; margin:0 auto; text-align:center; background:#fff; color:#16201F;">
            <div style="font-size:11px; color:#5B6663;">LABORATORY SPECIMEN LABEL</div>
            <div style="font-weight:700; margin:4px 0;">${escapeHtml(d.patient_name || '')} (${escapeHtml(d.uhid || '')})</div>
            <div style="font-size:12px; margin-bottom:8px;">${escapeHtml(d.test_name || '')}</div>
            <div>${d.barcode_svg}</div>
        </div>
    `);
};

window.hmsPrintUhidCard = async function(patientId) {
    const res = await fetch(`/api/patients/${patientId}/card`);
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Cannot load UHID card', true); return; }
    openPrintPreview(d.html);
};

window.hmsPrintWristband = async function(patientId) {
    const res = await fetch(`/api/patients/${patientId}/wristband`);
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Cannot load wristband', true); return; }
    openPrintPreview(d.html);
};

window.hmsOpenConsentCertModal = async function(patientId) {
    const tplName = window.prompt('Enter Consent / Certificate type (e.g. Surgical Consent v2.0, Medical, Fitness, Sick Leave, Referral Letter):', 'General Treatment Consent');
    if (!tplName) return;
    const tLow = tplName.toLowerCase();
    if (['medical', 'fitness', 'sick leave', 'referral letter'].includes(tLow)) {
        const mapped = tLow === 'medical' ? 'Medical' : tLow === 'fitness' ? 'Fitness' : tLow === 'sick leave' ? 'Sick Leave' : 'Referral Letter';
        const diag = window.prompt('Enter Clinical Diagnosis / Summary:', 'Cleared for routine duties / Clinical follow-up') || 'Clinical review';
        const today = new Date().toISOString().slice(0, 10);
        const res = await fetch('/api/certificates', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ patient_id: patientId, cert_type: mapped, start_date: today, end_date: today, diagnosis_summary: diag }),
        });
        const d = await res.json();
        showToast(d.message || d.error || 'Issued', !res.ok);
        if (res.ok && d.cert_id) window.open(`/api/certificates/${d.cert_id}/print`, '_blank');
    } else {
        const signer = window.prompt('Signed By (Patient / Guardian):', 'Self') || 'Self';
        const res = await fetch('/api/consents', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ patient_id: patientId, template_name: tplName, version: 'v2.0', signed_by: signer }),
        });
        const d = await res.json();
        showToast(d.message || d.error || 'Consent saved', !res.ok);
    }
};

window.hmsFlagMlc = async function(admId) {
    const mlcNum = window.prompt('Enter Medico-Legal Case (MLC) Number:', `MLC-2026-${String(admId).padStart(4, '0')}`);
    if (!mlcNum) return;
    const ps = window.prompt('Enter Reporting Police Station:', 'Central Police Station');
    if (!ps) return;
    const res = await fetch('/api/mlc', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ admission_id: admId, mlc_number: mlcNum, police_station: ps }),
    });
    const d = await res.json();
    showToast(d.message || d.error || 'Updated', !res.ok);
    if (res.ok) loadAdmissions();
};

window.hmsLoadPayroll = async function() {
    const mInp = document.getElementById('payrollMonthInput');
    if (mInp && !mInp.value) mInp.value = new Date().toISOString().slice(0, 7);
    const res = await fetch('/api/people/payroll');
    const tbody = document.getElementById('payrollTableBody');
    if (!tbody || !res.ok) return;
    const rows = await res.json();
    if (!Array.isArray(rows) || !rows.length) {
        renderTableEmptyRow(tbody, 10, 'No payroll runs generated yet', 'Select a month and click Run Payroll to generate staff payslips.');
        return;
    }
    tbody.innerHTML = rows.map(r => `
        <tr>
            <td class="mono-num">#PAY-${r.payroll_id}</td>
            <td><strong>${escapeHtml(r.staff_name)}</strong></td>
            <td>${escapeHtml(r.staff_role)}</td>
            <td class="mono-num">${escapeHtml(r.pay_period)}</td>
            <td class="mono-num">${r.shifts_worked}</td>
            <td class="mono-num">${r.leave_days}</td>
            <td class="mono-num">₹${Number(r.base_pay).toFixed(2)}</td>
            <td class="mono-num">₹${Number(r.deductions).toFixed(2)}</td>
            <td class="mono-num"><strong>₹${Number(r.net_pay).toFixed(2)}</strong></td>
            <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsViewPayslip(${r.payroll_id})">Payslip</button></td>
        </tr>
    `).join('');
};

window.hmsRunPayroll = async function() {
    const period = document.getElementById('payrollMonthInput')?.value || new Date().toISOString().slice(0, 7);
    const res = await fetch('/api/people/payroll/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pay_period: period }),
    });
    const d = await res.json();
    showToast(d.message || d.error || 'Payroll generated', !res.ok);
    if (res.ok) window.hmsLoadPayroll();
};

window.hmsViewPayslip = async function(pid) {
    const res = await fetch(`/api/people/payroll/${pid}/payslip`);
    const d = await res.json();
    if (!res.ok) { showToast(d.error || 'Payslip not found', true); return; }
    openPrintPreview(d.html);
};

window.hmsLoadReport = async function() {
    const mod = document.getElementById('reportModuleSelect')?.value || 'patients';
    const sd = document.getElementById('reportStartDate')?.value || '';
    const ed = document.getElementById('reportEndDate')?.value || '';
    const qs = new URLSearchParams({ format: 'json' });
    if (sd) qs.set('start_date', sd);
    if (ed) qs.set('end_date', ed);
    const res = await fetch(`/api/reports/${mod}?${qs.toString()}`);
    const thead = document.getElementById('reportsTableHead');
    const tbody = document.getElementById('reportsTableBody');
    if (!res.ok || !thead || !tbody) return;
    const d = await res.json();
    window._lastReportData = d;
    const cols = d.columns || [];
    const rows = d.rows || [];
    thead.innerHTML = `<tr>${cols.map(c => `<th>${escapeHtml(c.replace(/_/g, ' ').toUpperCase())}</th>`).join('')}</tr>`;
    if (!rows.length) {
        renderTableEmptyRow(tbody, cols.length || 1, 'No records match this date range');
        return;
    }
    tbody.innerHTML = rows.map(r => `<tr>${cols.map(c => `<td class="mono-num">${escapeHtml(String(r[c] ?? ''))}</td>`).join('')}</tr>`).join('');
};

window.hmsExportReport = function(fmt) {
    const mod = document.getElementById('reportModuleSelect')?.value || 'patients';
    const sd = document.getElementById('reportStartDate')?.value || '';
    const ed = document.getElementById('reportEndDate')?.value || '';
    const qs = new URLSearchParams({ format: fmt });
    if (sd) qs.set('start_date', sd);
    if (ed) qs.set('end_date', ed);
    window.location.href = `/api/reports/${mod}?${qs.toString()}`;
};

window.hmsPrintReport = function() {
    const d = window._lastReportData;
    if (!d) { showToast('Generate a report first', true); return; }
    const cols = d.columns || [];
    const rows = d.rows || [];
    openPrintPreview(`
        <div style="font-family:sans-serif;">
            <h3>${escapeHtml(d.hospital_name || '')} — ${escapeHtml(d.title || '')}</h3>
            <p style="font-size:12px;">Rows: ${rows.length} · Filter: ${escapeHtml(d.start_date || 'Start')} to ${escapeHtml(d.end_date || 'Today')}</p>
            <table style="width:100%; border-collapse:collapse; font-size:11px;">
                <thead><tr>${cols.map(c => `<th style="border:1px solid #ccc; padding:4px; text-align:left;">${escapeHtml(c)}</th>`).join('')}</tr></thead>
                <tbody>${rows.map(r => `<tr>${cols.map(c => `<td style="border:1px solid #ccc; padding:4px;">${escapeHtml(String(r[c] ?? ''))}</td>`).join('')}</tr>`).join('')}</tbody>
            </table>
        </div>
    `);
};

window.hmsRefreshNotificationBadge = async function() {
    try {
        const res = await fetch('/api/notifications');
        if (!res.ok) return;
        const d = await res.json();
        const badge = document.getElementById('notifBadge');
        if (badge) badge.textContent = d.unread_count ?? 0;
    } catch (_) {}
};

window.hmsOpenNotificationsModal = async function() {
    const res = await fetch('/api/notifications');
    if (!res.ok) { showToast('Unable to load notifications', true); return; }
    const d = await res.json();
    const items = d.items || [];
    const listHtml = items.length ? items.map(n => `
        <div style="padding:8px; border-bottom:1px solid var(--color-bg-muted); font-size:12px;">
            <span class="badge ${n.severity === 'warning' ? 'badge-warning' : 'badge-info'}">${escapeHtml(n.category)}</span>
            <strong style="margin-left:6px;">${escapeHtml(n.title)}</strong>
            <div style="color:var(--color-text-muted); margin-top:2px;">${escapeHtml(n.message)}</div>
        </div>
    `).join('') : '<p style="font-size:13px;">No unread notifications.</p>';
    openPrintPreview(`
        <div style="max-width:560px; margin:0 auto;">
            <h3>In-App Reminders &amp; Notifications</h3>
            <div style="padding:8px; background:var(--color-bg-subtle); border:1px solid var(--color-bg-muted); font-size:12px; margin-bottom:10px;">
                ${escapeHtml(d.gateway_label || 'SMS/WhatsApp Gateway: Not Connected (Offline Stub)')} ${window.hmsSimBadge ? window.hmsSimBadge('sms_whatsapp_gateway') : ''}
            </div>
            <div>${listHtml}</div>
        </div>
    `);
};

window.hmsSimBadge = function(key) {
    const f = (window.HMS_SIMULATED_FEATURES || {})[key];
    if (!f) return '';
    return `<span class="badge badge-warning" title="${escapeHtml(f.note || '')}" style="margin-left:4px;font-size:10px;">${escapeHtml(f.label || 'Simulated')}</span>`;
};

window.hmsLoadPatientCoveragesForBill = async function(pid) {
    const sel = document.getElementById('bill-coverage-id');
    if (!sel) return;
    sel.innerHTML = '<option value="">Self-pay</option>';
    if (!pid) return;
    try {
        const rows = await fetch(`/api/patients/${pid}/coverages`).then(r => r.ok ? r.json() : []);
        rows.forEach(c => {
            const opt = document.createElement('option');
            opt.value = c.coverage_id;
            opt.textContent = `${c.coverage_type} · ${c.provider_name} (${c.card_or_policy_no}) [${c.status}]`;
            sel.appendChild(opt);
        });
    } catch (_) {}
};

window.hmsOpenPatientCoveragesModal = async function(patientId, patientName) {
    const rows = await fetch(`/api/patients/${patientId}/coverages`).then(r => r.ok ? r.json() : []);
    const canManage = hasFinePerm('billing.coverage.manage');
    const canVerify = hasFinePerm('billing.coverage.verify');
    const simBadge = window.hmsSimBadge ? window.hmsSimBadge('coverage_verification') : '';
    const html = `
        <div style="font-family:system-ui,sans-serif;padding:16px;max-width:660px;margin:auto;">
            <h3>Coverage Cards — ${escapeHtml(patientName || `Patient #${patientId}`)} ${simBadge}</h3>
            <table style="width:100%;border-collapse:collapse;font-size:12px;margin-bottom:14px;">
                <thead><tr style="background:#f5f5f5;"><th style="padding:6px;border:1px solid #ddd;">Type</th><th style="padding:6px;border:1px solid #ddd;">Provider</th><th style="padding:6px;border:1px solid #ddd;">Policy / Card</th><th style="padding:6px;border:1px solid #ddd;">Co-Pay %</th><th style="padding:6px;border:1px solid #ddd;">Status</th><th style="padding:6px;border:1px solid #ddd;">Action</th></tr></thead>
                <tbody>${rows.length ? rows.map(c => `<tr><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(c.coverage_type)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(c.provider_name)}</td><td class="mono-num" style="padding:6px;border:1px solid #ddd;">${escapeHtml(c.card_or_policy_no)}</td><td style="padding:6px;border:1px solid #ddd;">${c.co_pay_percent || 0}%</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(c.status)}</td><td style="padding:6px;border:1px solid #ddd;">${canVerify && c.status !== 'Verified' ? `<button type="button" class="btn btn-primary btn-sm" onclick="fetch('/api/coverages/${c.coverage_id}/verify',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json()).then(()=>{showToast('Simulated verification updated');window.hmsOpenPatientCoveragesModal(${patientId},'${escapeHtml(patientName || '').replace(/'/g, "\\'")}');})">Verify</button>` : ''}</td></tr>`).join('') : '<tr><td colspan="6" style="padding:8px;border:1px solid #ddd;color:#777;">No coverage cards on file.</td></tr>'}</tbody>
            </table>
            ${canManage ? `
            <h4>Add Coverage</h4>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12px;">
                <select id="cov-type" class="form-control"><option>Private Insurance</option><option>PM-JAY (Ayushman Bharat)</option><option>Government Scheme</option><option>Corporate</option></select>
                <input id="cov-prov" class="form-control" placeholder="Provider / Scheme name">
                <input id="cov-num" class="form-control" placeholder="Card / Policy Number">
                <input id="cov-copay" type="number" class="form-control" placeholder="Co-pay %" value="0">
                <input id="cov-valid-to" type="date" class="form-control" title="Valid To">
                <input id="cov-sum" type="number" class="form-control" placeholder="Sum Insured (optional)">
            </div>
            <button type="button" class="btn btn-primary btn-sm" style="margin-top:8px;" onclick="fetch('/api/patients/${patientId}/coverages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({coverage_type:document.getElementById('cov-type').value,provider_name:document.getElementById('cov-prov').value,card_or_policy_no:document.getElementById('cov-num').value,co_pay_percent:Number(document.getElementById('cov-copay').value||0),valid_to:document.getElementById('cov-valid-to').value,sum_insured:document.getElementById('cov-sum').value||null})}).then(r=>{if(r.ok){showToast('Coverage added');window.hmsOpenPatientCoveragesModal(${patientId},'${escapeHtml(patientName || '').replace(/'/g, "\\'")}');}else showToast('Failed to add coverage',true);})">Save Coverage</button>` : ''}
        </div>`;
    if (typeof openPrintPreview === 'function') openPrintPreview(html);
};

window.hmsApplyBillDiscountPrompt = async function(billId) {
    const val = parseFloat(window.prompt('Discount amount (₹):', '100') || '0');
    if (!val || val <= 0) return;
    const reasonCode = (window.prompt('Reason code (Staff / Senior citizen / Charity/BPL / Package / Goodwill / Other):', 'Goodwill') || 'Other').trim();
    const refText = (window.prompt('Reference / Notes (required for Staff/Senior citizen/Charity/BPL/Package):', 'Approved request') || '').trim();
    const res = await fetch(`/api/bills/${billId}/discount`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ discount_type: 'flat', discount_value: val, reason_code: reasonCode, reference_text: refText, reason_text: refText || reasonCode })
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) { showToast(d.error || 'Discount failed', true); return; }
    showToast(d.pending_approval ? 'Discount queued for approval' : 'Discount applied');
    loadBills();
};

window.hmsOpenDiscountReportModal = async function() {
    const d = await fetch('/api/reports/discounts').then(r => r.ok ? r.json() : { rows: [], discount_pct_of_billed: 0 });
    const rows = d.rows || [];
    openPrintPreview(`
        <div style="font-family:system-ui,sans-serif;padding:16px;max-width:680px;margin:auto;">
            <h3>Discount Report · ${d.discount_pct_of_billed || 0}% of Billed (₹${parseFloat(d.total_discount_applied || 0).toFixed(2)})</h3>
            <p><a href="/api/reports/discounts/export" download>Download CSV / Excel Export</a></p>
            <table style="width:100%;border-collapse:collapse;font-size:12px;">
                <thead><tr style="background:#f5f5f5;"><th style="padding:6px;border:1px solid #ddd;">Invoice</th><th style="padding:6px;border:1px solid #ddd;">Reason</th><th style="padding:6px;border:1px solid #ddd;">Amount</th><th style="padding:6px;border:1px solid #ddd;">Status</th><th style="padding:6px;border:1px solid #ddd;">User</th></tr></thead>
                <tbody>${rows.length ? rows.map(r => `<tr><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(r.invoice_no || `#${r.bill_id}`)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(r.reason_code)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.discount_amount || 0).toFixed(2)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(r.status)}</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(r.applied_by)}</td></tr>`).join('') : '<tr><td colspan="5" style="padding:6px;border:1px solid #ddd;">No discounts logged.</td></tr>'}</tbody>
            </table>
        </div>`);
};

window.hmsOpenGstSummaryModal = async function() {
    const d = await fetch('/api/reports/gst-summary').then(r => r.ok ? r.json() : { by_rate: [], refund_reversals: {} });
    const rows = d.by_rate || [];
    openPrintPreview(`
        <div style="font-family:system-ui,sans-serif;padding:16px;max-width:680px;margin:auto;">
            <h3>GST Summary Report</h3>
            <p><a href="/api/reports/gst-summary/export" download>Download CSV / Excel Export</a></p>
            <table style="width:100%;border-collapse:collapse;font-size:12px;">
                <thead><tr style="background:#f5f5f5;"><th style="padding:6px;border:1px solid #ddd;">Rate %</th><th style="padding:6px;border:1px solid #ddd;">Category</th><th style="padding:6px;border:1px solid #ddd;">Taxable</th><th style="padding:6px;border:1px solid #ddd;">CGST</th><th style="padding:6px;border:1px solid #ddd;">SGST</th><th style="padding:6px;border:1px solid #ddd;">IGST</th><th style="padding:6px;border:1px solid #ddd;">Total Tax</th></tr></thead>
                <tbody>${rows.length ? rows.map(r => `<tr><td style="padding:6px;border:1px solid #ddd;">${r.gst_rate}%</td><td style="padding:6px;border:1px solid #ddd;">${escapeHtml(r.tax_category)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.taxable_amount || 0).toFixed(2)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.cgst_amount || 0).toFixed(2)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.sgst_amount || 0).toFixed(2)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.igst_amount || 0).toFixed(2)}</td><td style="padding:6px;border:1px solid #ddd;">₹${parseFloat(r.tax_total || 0).toFixed(2)}</td></tr>`).join('') : '<tr><td colspan="7" style="padding:6px;border:1px solid #ddd;">No tax lines.</td></tr>'}</tbody>
            </table>
        </div>`);
};

window.hmsPortalLang = localStorage.getItem('hms-portal-lang') || 'en';
window.hmsTogglePortalLang = function() {
    window.hmsPortalLang = (window.hmsPortalLang === 'en') ? 'hi' : 'en';
    localStorage.setItem('hms-portal-lang', window.hmsPortalLang);
    window.hmsApplyPortalLang();
};

window.hmsApplyPortalLang = function() {
    const lang = window.hmsPortalLang || 'en';
    const dict = {
        en: {
            heading: 'Patient Self-Service Health Portal',
            sub: 'View your confirmed appointments, verified laboratory diagnostic results, active e-prescriptions, and billing receipts.',
            refresh: 'Refresh My Records',
            toggle: 'Language: EN / हिंदी',
            appts: 'My Appointments',
            labs: 'My Verified Lab Reports',
            rx: 'My e-Prescriptions',
            bills: 'My Invoices & Receipts',
        },
        hi: {
            heading: 'रोगी स्वयं-सेवा स्वास्थ्य पोर्टल',
            sub: 'अपनी निर्धारित नियुक्तियाँ, सत्यापित लैब रिपोर्ट, सक्रिय नुस्खे और बिल रसीदें देखें।',
            refresh: 'रिकॉर्ड रिफ्रेश करें',
            toggle: 'भाषा: हिंदी / EN',
            appts: 'मेरी नियुक्तियाँ',
            labs: 'मेरी सत्यापित लैब रिपोर्ट',
            rx: 'मेरे ई-नुस्खे (दवाइयाँ)',
            bills: 'मेरे बिल और रसीदें',
        },
    }[lang] || {};
    const set = (id, v) => { const el = document.getElementById(id); if (el && v) el.textContent = v; };
    set('portalHeadingText', dict.heading);
    set('portalSubtitleText', dict.sub);
    set('portalRefreshBtn', dict.refresh);
    set('portalLangToggleBtn', dict.toggle);
    set('portalApptTitle', dict.appts);
    set('portalLabTitle', dict.labs);
    set('portalRxTitle', dict.rx);
    set('portalBillsTitle', dict.bills);
};

// =============================================================
// PHASE 6: SAFETY NET & DATA QUALITY COMMAND CENTRE
// =============================================================
window.hmsLoadSafetyCommandCentre = async function() {
    try {
        const res = await fetch('/api/safety/command-centre');
        if (!res.ok) return;
        const data = await res.json();
        const sla = data.sla_stats || {};
        const rx = data.prescribing_kpi || {};
        const dqi = data.dqi || {};

        const setText = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
        setText('safetyKpiActive', `${sla.active_count || 0} / ${sla.escalated_count || 0}`);
        setText('safetyKpiBreaches', String(sla.sla_breached_count || 0));
        setText('safetyKpiDqi', `${dqi.overall_dqi ?? '--'}%`);
        setText('safetyKpiOverrideRate', `${rx.override_rate_pct ?? 0}%`);
        setText('safetyKpiOverrideCounts', `${rx.overridden_rx || 0} / ${rx.total_rx || 0} Rx`);
        setText('safetyKpiAvgAck', `${sla.avg_ack_minutes ?? 0} min`);

        const alertBody = document.getElementById('safetyAlertsTableBody');
        if (alertBody) {
            const alerts = data.alerts || [];
            alertBody.innerHTML = alerts.length ? alerts.map(a => `
                <tr>
                    <td>#${a.alert_id}</td>
                    <td>${escapeHtml(a.alert_type || '')}</td>
                    <td><span class="badge ${a.severity === 'Critical' ? 'badge-danger' : 'badge-warning'}">${escapeHtml(a.severity || '')}</span></td>
                    <td>${escapeHtml(a.patient_name || '')} ${a.uhid ? `(${escapeHtml(a.uhid)})` : ''}</td>
                    <td>${escapeHtml(a.summary || '')}</td>
                    <td>${escapeHtml(a.target_role || '')}</td>
                    <td><span class="badge ${a.status === 'Escalated' ? 'badge-danger' : (a.status === 'Active' ? 'badge-warning' : 'badge-success')}">${escapeHtml(a.status || '')}</span></td>
                    <td>${escapeHtml((a.due_at || a.sla_due_at || '').slice(0, 16))}</td>
                    <td>${a.status === 'Acknowledged'
                        ? `<span style="color:var(--text-muted); font-size:0.8rem;">Ack by ${escapeHtml(a.acknowledged_by || '')}</span>`
                        : `<button class="btn btn-primary btn-sm" onclick="window.hmsAckSafetyAlert(${a.alert_id})">Acknowledge</button>`}</td>
                </tr>
            `).join('') : '<tr><td colspan="9" class="empty-state-cell">No safety alerts recorded.</td></tr>';
        }

        const modBody = document.getElementById('dqiModuleTableBody');
        if (modBody) {
            const mods = dqi.modules || [];
            modBody.innerHTML = mods.length ? mods.map(m => `
                <tr><td>${escapeHtml(m.module)}</td><td>${m.total}</td><td>${m.complete}</td><td><strong>${m.dqi_pct}%</strong></td></tr>
            `).join('') : '<tr><td colspan="4" class="empty-state-cell">No DQI data</td></tr>';
        }

        const usrBody = document.getElementById('dqiUserTableBody');
        if (usrBody) {
            const usrs = dqi.per_user || [];
            usrBody.innerHTML = usrs.length ? usrs.map(u => `
                <tr><td>${escapeHtml(u.user)}</td><td>${u.total}</td><td>${u.complete}</td><td><strong>${u.dqi_pct}%</strong></td></tr>
            `).join('') : '<tr><td colspan="4" class="empty-state-cell">No user DQI data</td></tr>';
        }

        const wlBody = document.getElementById('dqiWorklistTableBody');
        if (wlBody) {
            const wl = dqi.worklist || [];
            wlBody.innerHTML = wl.length ? wl.map(w => `
                <tr><td>${escapeHtml(w.module)}</td><td>${escapeHtml(String(w.record_id))}</td><td>${escapeHtml(w.issue)}</td><td>${escapeHtml(w.detail || '')}</td></tr>
            `).join('') : '<tr><td colspan="4" class="empty-state-cell">Zero open data quality defects!</td></tr>';
        }

        window.hmsRenderSafetySpc && window.hmsRenderSafetySpc(dqi.spc || {});
        window.hmsRenderSafetyPareto && window.hmsRenderSafetyPareto(dqi.pareto || []);
        window.hmsLoadMergeHistory && window.hmsLoadMergeHistory();
    } catch (e) {
        console.error('Safety command centre load error:', e);
    }
};

window.hmsAckSafetyAlert = async function(alertId) {
    const res = await fetch(`/api/safety/alerts/${alertId}/acknowledge`, { method: 'POST' });
    if (res.ok) {
        showToast(`Safety alert #${alertId} acknowledged`);
        window.hmsLoadSafetyCommandCentre();
    } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.error || 'Failed to acknowledge alert', true);
    }
};

window.hmsLoadMergeHistory = async function() {
    const tbody = document.getElementById('dqiMergeHistoryBody');
    if (!tbody) return;
    const res = await fetch('/api/dqi/merges');
    if (!res.ok) return;
    const rows = await res.json();
    tbody.innerHTML = rows.length ? rows.map(r => `
        <tr>
            <td>#${r.merge_id}</td>
            <td>${r.primary_patient_id ?? '-'}</td>
            <td>${r.duplicate_patient_id ?? '-'}</td>
            <td>${escapeHtml((r.merged_at || '').slice(0, 16))}</td>
            <td>${r.undone_at ? 'Undone' : 'Active'}</td>
            <td>${r.undone_at ? '-' : `<button class="btn btn-secondary btn-sm" onclick="window.hmsUndoMerge(${r.merge_id})">Undo</button>`}</td>
        </tr>
    `).join('') : '<tr><td colspan="6" class="empty-state-cell">No patient merges recorded</td></tr>';
};

window.hmsMergePatients = async function() {
    const primary_id = document.getElementById('mergePrimaryId')?.value;
    const duplicate_id = document.getElementById('mergeDuplicateId')?.value;
    if (!primary_id || !duplicate_id) { showToast('Enter both Primary ID and Duplicate ID', true); return; }
    const res = await fetch('/api/dqi/merge-patients', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ primary_id: Number(primary_id), duplicate_id: Number(duplicate_id) })
    });
    const out = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(`Merged patient #${duplicate_id} into #${primary_id}`);
        window.hmsLoadSafetyCommandCentre();
    } else {
        showToast(out.error || 'Merge failed', true);
    }
};

window.hmsUndoMerge = async function(mergeId) {
    const res = await fetch(`/api/dqi/merge-patients/${mergeId}/undo`, { method: 'POST' });
    const out = await res.json().catch(() => ({}));
    if (res.ok) {
        showToast(`Merge #${mergeId} undone`);
        window.hmsLoadSafetyCommandCentre();
    } else {
        showToast(out.error || 'Undo failed', true);
    }
};

window.hmsRenderSafetySpc = function(spc) {
    const el = document.getElementById('safetySpcChartContainer');
    if (!el) return;
    const pts = spc.points || [];
    if (!pts.length) { el.innerHTML = '<p style="color:var(--text-muted);">No SPC points yet.</p>'; return; }
    const w = 420, h = 160, pad = 24;
    const maxV = Math.max(spc.ucl || 1, ...pts.map(p => p.count), 1);
    const scaleY = v => h - pad - ((v / maxV) * (h - 2 * pad));
    const stepX = pts.length > 1 ? (w - 2 * pad) / (pts.length - 1) : 0;
    const coords = pts.map((p, i) => `${pad + i * stepX},${scaleY(p.count)}`).join(' ');
    const uclY = scaleY(spc.ucl || 0), clY = scaleY(spc.cl || 0);
    el.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" style="width:100%; max-width:460px; height:auto;">
            <line x1="${pad}" y1="${uclY}" x2="${w - pad}" y2="${uclY}" stroke="#c0392b" stroke-dasharray="4 3" stroke-width="1"/>
            <line x1="${pad}" y1="${clY}" x2="${w - pad}" y2="${clY}" stroke="#2f6f4e" stroke-dasharray="2 2" stroke-width="1"/>
            <polyline fill="none" stroke="#1b4332" stroke-width="2" points="${coords}"/>
            ${pts.map((p, i) => `<circle cx="${pad + i * stepX}" cy="${scaleY(p.count)}" r="3.5" fill="${p.rule_flag ? '#c0392b' : '#1b4332'}"><title>${p.period}: ${p.count} ${p.rule_flag || ''}</title></circle>`).join('')}
        </svg>
        <div style="font-size:0.78rem; color:var(--text-muted);">CL: ${spc.cl ?? 0} | UCL: ${spc.ucl ?? 0} | LCL: ${spc.lcl ?? 0}</div>
    `;
};

window.hmsRenderSafetyPareto = function(pareto) {
    const el = document.getElementById('safetyParetoChartContainer');
    if (!el) return;
    if (!pareto.length) { el.innerHTML = '<p style="color:var(--text-muted);">No Pareto categories yet.</p>'; return; }
    const w = 420, h = 160, pad = 26;
    const maxC = Math.max(...pareto.map(p => p.count), 1);
    const bw = Math.max(18, Math.floor((w - 2 * pad) / pareto.length) - 8);
    el.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" style="width:100%; max-width:460px; height:auto;">
            ${pareto.map((p, i) => {
                const bh = ((p.count / maxC) * (h - 2 * pad));
                const x = pad + i * (bw + 8);
                const y = h - pad - bh;
                return `<rect x="${x}" y="${y}" width="${bw}" height="${bh}" fill="#2d6a4f" rx="2"><title>${p.category}: ${p.count} (${p.cum_pct}%)</title></rect>
                        <text x="${x + bw / 2}" y="${h - 8}" font-size="9" text-anchor="middle" fill="currentColor">${escapeHtml((p.category || '').slice(0, 8))}</text>`;
            }).join('')}
        </svg>
    `;
};

/* ================= REUSABLE ACTION MODAL & MISSING HANDLERS ================= */
window.hmsOpenQuickFormModal = function({ title, subtitle = '', fields = [], submitLabel = 'Save', url, method = 'POST', onSuccess }) {
    let overlay = document.getElementById('hmsQuickFormModalOverlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'hmsQuickFormModalOverlay';
        overlay.className = 'modal-overlay';
        overlay.innerHTML = `<div class="modal-card"><div class="modal-header"><div><div class="modal-title" id="hqfTitle"></div><div class="modal-subtitle" id="hqfSub"></div></div></div><div class="modal-body"><form id="hqfForm"></form></div></div>`;
        overlay.addEventListener('click', (ev) => { if (ev.target === overlay) overlay.style.display = 'none'; });
        document.body.appendChild(overlay);
    }
    document.getElementById('hqfTitle').textContent = title;
    document.getElementById('hqfSub').textContent = subtitle;
    const form = document.getElementById('hqfForm');
    form.innerHTML = fields.map(f => {
        const req = f.required ? 'required' : '';
        const val = f.value !== undefined ? `value="${escapeHtml(String(f.value))}"` : '';
        if (f.type === 'select') {
            const opts = (f.options || []).map(o => typeof o === 'object' ? `<option value="${escapeHtml(String(o.value))}">${escapeHtml(o.label)}</option>` : `<option value="${escapeHtml(String(o))}">${escapeHtml(String(o))}</option>`).join('');
            return `<div class="form-group"><label>${escapeHtml(f.label)}</label><select class="form-control" name="${f.name}" ${req}>${opts}</select></div>`;
        }
        if (f.type === 'textarea') {
            return `<div class="form-group"><label>${escapeHtml(f.label)}</label><textarea class="form-control" name="${f.name}" rows="2" placeholder="${escapeHtml(f.placeholder || '')}" ${req}>${escapeHtml(f.value || '')}</textarea></div>`;
        }
        return `<div class="form-group"><label>${escapeHtml(f.label)}</label><input type="${f.type || 'text'}" class="form-control" name="${f.name}" placeholder="${escapeHtml(f.placeholder || '')}" ${val} ${req}></div>`;
    }).join('') + `<div class="modal-actions"><button type="button" class="btn btn-secondary" onclick="document.getElementById('hmsQuickFormModalOverlay').style.display='none'">Cancel</button><button type="submit" class="btn btn-primary">${escapeHtml(submitLabel)}</button></div>`;
    form.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(form);
        const payload = {};
        for (const f of fields) {
            let v = fd.get(f.name);
            if (f.type === 'number' && v !== '' && v !== null) v = Number(v);
            if (v !== '' && v !== null) payload[f.name] = v;
        }
        const res = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
        const data = await res.json().catch(() => ({}));
        if (res.ok) {
            overlay.style.display = 'none';
            showToast(data.message || `${title} saved`);
            if (typeof onSuccess === 'function') onSuccess(data);
        } else {
            showToast(data.error || `Failed: ${title}`, true);
        }
    };
    overlay.style.display = 'flex';
};

async function _hmsFetchPatientOptions() {
    try {
        const r = await fetch('/api/patients');
        const pts = r.ok ? await r.json() : [];
        return (Array.isArray(pts) ? pts : []).map(p => ({ value: p.patient_id, label: `${p.full_name} (${p.uhid || '#' + p.patient_id})` }));
    } catch (_) { return []; }
}
async function _hmsFetchDoctorOptions() {
    try {
        const r = await fetch('/api/doctors/choices');
        const docs = r.ok ? await r.json() : [];
        return (Array.isArray(docs) ? docs : []).map(d => ({ value: d.doctor_id, label: d.label || d.full_name }));
    } catch (_) { return []; }
}

window.hmsOpenOtScheduleModal = async function() {
    const [pts, docs] = await Promise.all([_hmsFetchPatientOptions(), _hmsFetchDoctorOptions()]);
    const today = new Date().toISOString().slice(0, 10);
    window.hmsOpenQuickFormModal({
        title: 'Schedule Surgery (OT)',
        subtitle: 'Allocate OT suite, surgical team & time slot',
        url: '/api/ot/schedules',
        submitLabel: 'Schedule Surgery',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'procedure_name', label: 'Surgical Procedure *', required: true, placeholder: 'e.g. Laparoscopic Cholecystectomy' },
            { name: 'surgeon_id', label: 'Lead Surgeon *', type: 'select', options: docs, required: true },
            { name: 'anesthetist_name', label: 'Anaesthetist *', required: true, value: 'Dr. Ananya Verma' },
            { name: 'ot_room', label: 'OT Room *', type: 'select', options: ['OT-1 (General)', 'OT-2 (Cardiac)', 'OT-3 (Ortho)', 'OT-4 (Emergency)'], required: true },
            { name: 'scheduled_start', label: 'Start (YYYY-MM-DDTHH:MM) *', required: true, value: `${today}T10:00` },
            { name: 'scheduled_end', label: 'End (YYYY-MM-DDTHH:MM) *', required: true, value: `${today}T12:00` },
            { name: 'anesthesia_type', label: 'Anaesthesia Type', type: 'select', options: ['General', 'Spinal', 'Epidural', 'Local'] },
            { name: 'notes', label: 'Pre-op Notes', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadOt && window.hmsLoadOt()
    });
};

window.hmsOpenLabOrderModal = async function() {
    const [pts, docs] = await Promise.all([_hmsFetchPatientOptions(), _hmsFetchDoctorOptions()]);
    window.hmsOpenQuickFormModal({
        title: 'Order Lab Test',
        url: '/api/lab-tests',
        submitLabel: 'Submit Lab Order',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'doctor_id', label: 'Ordering Doctor *', type: 'select', options: docs, required: true },
            { name: 'test_name', label: 'Test Name *', required: true, placeholder: 'e.g. Complete Blood Count (CBC)' },
            { name: 'category', label: 'Category', type: 'select', options: ['Hematology', 'Biochemistry', 'Microbiology', 'Serology', 'Pathology'] },
            { name: 'notes', label: 'Clinical Notes', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadLabTests && window.hmsLoadLabTests()
    });
};

window.hmsOpenRadiologyOrderModal = async function() {
    const [pts, docs] = await Promise.all([_hmsFetchPatientOptions(), _hmsFetchDoctorOptions()]);
    window.hmsOpenQuickFormModal({
        title: 'Order Radiology / Imaging',
        url: '/api/radiology/orders',
        submitLabel: 'Submit Imaging Order',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'doctor_id', label: 'Ordering Doctor *', type: 'select', options: docs, required: true },
            { name: 'modality', label: 'Modality *', type: 'select', options: ['X-Ray', 'CT', 'MRI', 'Ultrasound', 'ECG'], required: true },
            { name: 'body_part', label: 'Study / Body Part *', required: true, placeholder: 'e.g. Chest PA View' },
            { name: 'clinical_indication', label: 'Clinical Indication', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadRadiology && window.hmsLoadRadiology()
    });
};

window.hmsOpenDonorModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Register Blood Donor',
        url: '/api/blood-bank/donors',
        submitLabel: 'Register Donor',
        fields: [
            { name: 'donor_name', label: 'Donor Full Name *', required: true },
            { name: 'blood_group', label: 'Blood Group *', type: 'select', options: ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'], required: true },
            { name: 'phone', label: 'Phone *', required: true },
            { name: 'units', label: 'Units Collected', type: 'number', value: 1 }
        ],
        onSuccess: () => window.hmsLoadBloodBank && window.hmsLoadBloodBank()
    });
};

window.hmsOpenBloodRequestModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Create Blood Cross-Match Request',
        url: '/api/blood-bank/requests',
        submitLabel: 'Request Blood',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'blood_group', label: 'Blood Group *', type: 'select', options: ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'], required: true },
            { name: 'component', label: 'Component', type: 'select', options: ['Packed RBC', 'Whole Blood', 'FFP', 'Platelets'] },
            { name: 'units_requested', label: 'Units *', type: 'number', value: 1, required: true },
            { name: 'urgency', label: 'Urgency', type: 'select', options: ['Routine', 'Urgent', 'Emergency'] }
        ],
        onSuccess: () => window.hmsLoadBloodBank && window.hmsLoadBloodBank()
    });
};

window.hmsOpenAdvanceModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Collect IPD Advance Deposit',
        url: '/api/finance/advance-deposits',
        submitLabel: 'Record Deposit',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'amount', label: 'Amount (₹) *', type: 'number', required: true },
            { name: 'payment_method', label: 'Payment Method', type: 'select', options: ['Cash', 'UPI', 'Card', 'NEFT'] },
            { name: 'notes', label: 'Remarks', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadAdvances && window.hmsLoadAdvances()
    });
};

window.hmsOpenClaimModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Submit Insurance / TPA Claim',
        url: '/api/finance/insurance-claims',
        submitLabel: 'Submit Claim',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'insurer_name', label: 'Insurer / TPA *', required: true, placeholder: 'e.g. Star Health TPA' },
            { name: 'policy_number', label: 'Policy Number *', required: true },
            { name: 'claimed_amount', label: 'Claimed Amount (₹) *', type: 'number', required: true }
        ],
        onSuccess: () => window.hmsLoadInsurance && window.hmsLoadInsurance()
    });
};

window.hmsOpenEmergencyIntakeModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Emergency / Casualty Intake',
        url: '/api/emergency',
        submitLabel: 'Register ER Case',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'chief_complaint', label: 'Chief Complaint *', required: true },
            { name: 'triage_level', label: 'ESI Triage Level', type: 'select', options: ['ESI-1 (Resuscitation)', 'ESI-2 (Emergent)', 'ESI-3 (Urgent)', 'ESI-4 (Less Urgent)'] },
            { name: 'arrival_mode', label: 'Arrival Mode', type: 'select', options: ['Ambulance', 'Walk-in', 'Police / MLC'] }
        ],
        onSuccess: () => window.hmsLoadEmergency && window.hmsLoadEmergency()
    });
};

window.hmsOpenIcuLogModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Record ICU Flowsheet Log',
        url: '/api/icu',
        submitLabel: 'Save ICU Log',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'ventilator_mode', label: 'Ventilator Mode', type: 'select', options: ['Room Air', 'SIMV', 'AC/VC', 'CPAP', 'BiPAP'] },
            { name: 'fio2', label: 'FiO2 (%)', type: 'number', value: 40 },
            { name: 'peep', label: 'PEEP', type: 'number', value: 5 },
            { name: 'gcs_score', label: 'GCS Score (3-15)', type: 'number', value: 15 },
            { name: 'urine_output_ml', label: 'Urine Output (ml)', type: 'number', value: 100 },
            { name: 'infusion_rates', label: 'Inotropes / Infusions' }
        ],
        onSuccess: () => window.hmsLoadIcu && window.hmsLoadIcu()
    });
};

window.hmsOpenBedTransferModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Transfer Inpatient Bed',
        url: '/api/transfers',
        submitLabel: 'Complete Transfer',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'from_room_id', label: 'From Room ID *', type: 'number', required: true },
            { name: 'to_room_id', label: 'To Room ID *', type: 'number', required: true },
            { name: 'transfer_reason', label: 'Transfer Reason *', required: true }
        ],
        onSuccess: () => { window.hmsLoadTransfers && window.hmsLoadTransfers(); loadRooms && loadRooms(); }
    });
};

window.hmsOpenRosterModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Assign Staff Shift Roster',
        url: '/api/people/shifts',
        submitLabel: 'Save Shift',
        fields: [
            { name: 'staff_name', label: 'Staff Name *', required: true },
            { name: 'department', label: 'Department *', required: true, value: 'Cardiology' },
            { name: 'shift_date', label: 'Date *', type: 'date', required: true, value: new Date().toISOString().slice(0, 10) },
            { name: 'shift_type', label: 'Shift', type: 'select', options: ['Morning', 'Evening', 'Night'] }
        ],
        onSuccess: () => window.hmsLoadRosters && window.hmsLoadRosters()
    });
};

window.hmsOpenLeaveModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Submit Staff Leave Request',
        url: '/api/people/leaves',
        submitLabel: 'Submit Leave',
        fields: [
            { name: 'staff_id', label: 'Staff ID *', type: 'number', required: true, value: 1 },
            { name: 'leave_type', label: 'Leave Type', type: 'select', options: ['Casual', 'Sick', 'Earned', 'Emergency'] },
            { name: 'start_date', label: 'Start Date *', type: 'date', required: true, value: new Date().toISOString().slice(0, 10) },
            { name: 'end_date', label: 'End Date *', type: 'date', required: true, value: new Date().toISOString().slice(0, 10) },
            { name: 'reason', label: 'Reason *', type: 'textarea', required: true }
        ],
        onSuccess: () => window.hmsLoadLeaves && window.hmsLoadLeaves()
    });
};

window.hmsOpenIncidentModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Report Clinical / Safety Incident',
        url: '/api/governance/incidents',
        submitLabel: 'Log Incident',
        fields: [
            { name: 'title', label: 'Incident Title *', required: true },
            { name: 'category', label: 'Category', type: 'select', options: ['Medication Error', 'Patient Fall', 'Surgical Safety', 'Lab Delay', 'Equipment Failure', 'Infection'] },
            { name: 'severity', label: 'Severity', type: 'select', options: ['Low', 'Medium', 'High', 'Critical'] },
            { name: 'description', label: 'Description *', type: 'textarea', required: true }
        ],
        onSuccess: () => window.hmsLoadCapa && window.hmsLoadCapa()
    });
};

window.hmsOpenHousekeepingModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Request Housekeeping / Terminal Cleaning',
        url: '/api/support/housekeeping',
        submitLabel: 'Create Request',
        fields: [
            { name: 'location', label: 'Ward / Room / OT *', required: true, placeholder: 'e.g. ICU Bed-04' },
            { name: 'task_type', label: 'Task Type', type: 'select', options: ['Terminal Clean', 'Spill Sanitization', 'Routine Cleaning', 'Linen Change'] },
            { name: 'priority', label: 'Priority', type: 'select', options: ['Normal', 'Urgent', 'STAT'] }
        ],
        onSuccess: () => window.hmsLoadHousekeeping && window.hmsLoadHousekeeping()
    });
};

window.hmsOpenDietOrderModal = async function() {
    const pts = await _hmsFetchPatientOptions();
    window.hmsOpenQuickFormModal({
        title: 'Create Therapeutic Diet Order',
        url: '/api/support/diet-orders',
        submitLabel: 'Submit Diet Order',
        fields: [
            { name: 'patient_id', label: 'Patient *', type: 'select', options: pts, required: true },
            { name: 'diet_type', label: 'Diet Type *', type: 'select', options: ['Normal', 'Diabetic', 'Low Sodium / Cardiac', 'Renal', 'Liquid / Soft', 'NPO'], required: true },
            { name: 'instructions', label: 'Special Instructions', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadDietetics && window.hmsLoadDietetics()
    });
};

window.hmsOpenAmbulanceModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Dispatch Ambulance',
        url: '/api/support/ambulance-trips',
        submitLabel: 'Dispatch',
        fields: [
            { name: 'vehicle_no', label: 'Vehicle No *', required: true, value: 'AMB-ALS-01' },
            { name: 'trip_type', label: 'Unit Type', type: 'select', options: ['ALS', 'BLS', 'Transfer'] },
            { name: 'pickup_location', label: 'Pickup Location *', required: true },
            { name: 'patient_name', label: 'Patient Name' }
        ],
        onSuccess: () => window.hmsLoadAmbulance && window.hmsLoadAmbulance()
    });
};

window.hmsOpenBiomedicalModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Register Biomedical Asset / Calibration',
        url: '/api/support/biomedical',
        submitLabel: 'Save Asset',
        fields: [
            { name: 'equipment_name', label: 'Equipment Name *', required: true, placeholder: 'e.g. Multiparameter Monitor' },
            { name: 'serial_no', label: 'Serial No *', required: true },
            { name: 'department', label: 'Department *', required: true, value: 'ICU' },
            { name: 'status', label: 'Status', type: 'select', options: ['Operational', 'Calibration Due', 'Under Repair'] }
        ],
        onSuccess: () => window.hmsLoadBiomedical && window.hmsLoadBiomedical()
    });
};

window.hmsOpenFacilityTicketModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Raise Facility Maintenance Ticket',
        url: '/api/support/facility-tickets',
        submitLabel: 'Raise Ticket',
        fields: [
            { name: 'title', label: 'Issue Summary *', required: true },
            { name: 'location', label: 'Location *', required: true },
            { name: 'priority', label: 'Priority', type: 'select', options: ['Normal', 'High', 'Urgent'] },
            { name: 'description', label: 'Details', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadFacility && window.hmsLoadFacility()
    });
};

window.openDoctorOrderModal = async function() {
    const m = document.getElementById('doctorOrderModal');
    if (!m) return;
    const sel = document.getElementById('do-patient-select');
    if (sel && sel.options.length <= 1) {
        const pts = await _hmsFetchPatientOptions();
        sel.innerHTML = '<option value="">Select Inpatient / Case...</option>' + pts.map(p => `<option value="${p.value}">${escapeHtml(p.label)}</option>`).join('');
    }
    m.style.display = 'flex';
};
window.closeDoctorOrderModal = function() { const m = document.getElementById('doctorOrderModal'); if (m) m.style.display = 'none'; };
window.handleDoctorOrderSubmit = async function(e) {
    e.preventDefault();
    const payload = {
        patient_id: Number(document.getElementById('do-patient-select').value),
        order_type: document.getElementById('do-order-type').value,
        urgency: document.getElementById('do-urgency').value,
        order_text: document.getElementById('do-order-text').value.trim()
    };
    const res = await fetch('/api/clinical-orders', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { window.closeDoctorOrderModal(); showToast('Order dispatched to nurse'); window.hmsLoadOrders && window.hmsLoadOrders(); }
    else showToast(data.error || 'Failed to dispatch order', true);
};

window.openHandoverModal = function() { const m = document.getElementById('shiftHandoverModal'); if (m) m.style.display = 'flex'; };
window.closeHandoverModal = function() { const m = document.getElementById('shiftHandoverModal'); if (m) m.style.display = 'none'; };
window.handleShiftHandoverSubmit = async function(e) {
    e.preventDefault();
    const payload = {
        ward_id: Number(document.getElementById('sh-ward-select').value),
        from_shift: document.getElementById('sh-from').value,
        to_shift: document.getElementById('sh-to').value,
        incoming_nurse: document.getElementById('sh-incoming-nurse').value.trim(),
        critical_patients: document.getElementById('sh-critical').value.trim(),
        pending_tasks: document.getElementById('sh-pending').value.trim()
    };
    const res = await fetch('/api/shift-handover', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { window.closeHandoverModal(); showToast('Shift handover signed'); window.hmsLoadHandovers && window.hmsLoadHandovers(); }
    else showToast(data.error || 'Failed to save handover', true);
};

window.closeLoginModal = function() { const m = document.getElementById('loginModal'); if (m) m.style.display = 'none'; };
window.handleTokenIssueSubmit = async function(e) {
    e.preventDefault();
    const form = e.target;
    const pid = form.querySelector('[name="patient_id"], #tokenPatientId')?.value;
    const did = form.querySelector('[name="doctor_id"], #tokenDoctorId')?.value;
    const res = await fetch('/api/opd-queue/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ patient_id: Number(pid), doctor_id: Number(did) }) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast(`Token issued: ${data.token_display || ''}`); window.hmsRefreshOpdQueue && window.hmsRefreshOpdQueue(); }
    else showToast(data.error || 'Failed to issue token', true);
};
window.handleDepartmentSubmit = async function(e) {
    e.preventDefault();
    const form = e.target;
    const name = form.querySelector('[name="name"], #deptName')?.value?.trim();
    const code = form.querySelector('[name="code"], #deptCode')?.value?.trim();
    const res = await fetch('/api/departments', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, code }) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Department saved'); form.reset(); loadDepartments && loadDepartments(); }
    else showToast(data.error || 'Failed to save department', true);
};
window.triggerBroadcastCodeRedModal = function() {
    window.hmsOpenQuickFormModal({
        title: 'Broadcast Clinical / Code Red Alert',
        url: '/api/communication/messages',
        submitLabel: 'Broadcast Alert',
        fields: [
            { name: 'recipient_role', label: 'Target Role', type: 'select', options: ['All', 'Doctor', 'Nurse', 'Ward Manager'] },
            { name: 'subject', label: 'Subject *', required: true, value: 'CODE RED / Urgent Clinical Alert' },
            { name: 'body', label: 'Message *', type: 'textarea', required: true },
            { name: 'priority', label: 'Priority', type: 'select', options: ['Urgent', 'STAT', 'Normal'] }
        ]
    });
};
window.handleCommsMessageSubmit = async function(e) {
    e.preventDefault();
    const form = e.target;
    const payload = {
        recipient_role: form.querySelector('[name="recipient_role"], #commsRecipientRole')?.value || 'All',
        subject: form.querySelector('[name="subject"], #commsSubject')?.value?.trim() || 'Clinical Message',
        body: form.querySelector('[name="body"], #commsBody')?.value?.trim() || ''
    };
    const res = await fetch('/api/communication/messages', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Message sent'); form.reset(); }
    else showToast(data.error || 'Failed to send message', true);
};

window.hmsConfirmOtChecklist = async function(otId) {
    const res = await fetch(`/api/ot/schedules/${otId}/checklist`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pre_op_checklist_ok: true })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('WHO Safety Checklist confirmed'); window.hmsLoadOt && window.hmsLoadOt(); }
    else showToast(data.error || 'Failed to update checklist', true);
};

window.hmsOpenRadiologyReportModal = function(orderId) {
    window.hmsOpenQuickFormModal({
        title: `Enter Radiology Findings (#RAD-${orderId})`,
        url: `/api/radiology/orders/${orderId}/report`,
        method: 'PUT',
        submitLabel: 'Submit Report',
        fields: [
            { name: 'findings', label: 'Radiologist Findings *', type: 'textarea', required: true },
            { name: 'impression', label: 'Clinical Impression', type: 'textarea' }
        ],
        onSuccess: () => window.hmsLoadRadiology && window.hmsLoadRadiology()
    });
};

window.hmsOpenSimulatedDicom = async function(orderId) {
    const res = await fetch('/api/radiology/orders');
    const list = res.ok ? await res.json() : [];
    const r = (Array.isArray(list) ? list : []).find(x => Number(x.order_id) === Number(orderId)) || {};
    openConfirmModal(`Simulated image viewer · #RAD-${orderId}`, `${r.modality || 'Imaging'} — ${r.body_part || ''} | Findings: ${r.findings || 'Reported'}`, () => {});
};

window.hmsPrintLabReport = async function(testId) {
    const res = await fetch(`/api/lab-tests/${testId}`);
    const t = res.ok ? await res.json() : {};
    const w = window.open('', '_blank', 'width=720,height=640');
    if (w) {
        w.document.write(`<html><head><title>Lab Report #LAB-${testId}</title></head><body style="font-family:sans-serif;padding:24px;"><h2>Laboratory Report #LAB-${testId}</h2><p><strong>Test:</strong> ${escapeHtml(t.test_name || '')} (${escapeHtml(t.category || '')})</p><p><strong>Result:</strong> ${escapeHtml(String(t.result_value ?? '-'))} ${escapeHtml(t.unit || '')}</p><p><strong>Status:</strong> ${escapeHtml(t.status || '')}</p><p><strong>Verified By:</strong> ${escapeHtml(t.verified_by || '-')}</p><script>window.print();</script></body></html>`);
        w.document.close();
    }
};

window.hmsIssueBloodUnit = async function(requestId) {
    const res = await fetch(`/api/blood-bank/requests/${requestId}/crossmatch`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: 'Issued' })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Compatible blood unit issued'); window.hmsLoadBloodBank && window.hmsLoadBloodBank(); }
    else showToast(data.error || 'Failed to issue blood unit', true);
};

window.hmsPrintDischargeSummary = async function(admissionId) {
    const res = await fetch('/api/admissions');
    const list = res.ok ? await res.json() : [];
    const a = (Array.isArray(list) ? list : []).find(x => Number(x.admission_id) === Number(admissionId)) || {};
    const w = window.open('', '_blank', 'width=720,height=640');
    if (w) {
        w.document.write(`<html><head><title>Discharge Summary #ADM-${admissionId}</title></head><body style="font-family:sans-serif;padding:24px;"><h2>NABH Discharge Summary (#ADM-${admissionId})</h2><p><strong>Patient:</strong> ${escapeHtml(a.patient_name || '')}</p><p><strong>Admission:</strong> ${escapeHtml(a.admission_date || '')} | <strong>Discharge:</strong> ${escapeHtml(a.discharge_date || 'Today')}</p><p><strong>Diagnosis:</strong> ${escapeHtml(a.diagnosis || 'Acute Condition Resolved')}</p><p><strong>Follow-up:</strong> Review in OPD after 7 days.</p><script>window.print();</script></body></html>`);
        w.document.close();
    }
};

window.hmsOpenStoreIssueModal = function(itemId, itemName) {
    window.hmsOpenQuickFormModal({
        title: `Issue Store Item to Ward (${itemName})`,
        url: '/api/inventory/issue-ward',
        submitLabel: 'Issue Stock',
        fields: [
            { name: 'item_id', label: 'Item ID', type: 'number', value: itemId, required: true },
            { name: 'ward_name', label: 'Ward / Department *', required: true, value: 'Cardiology Ward' },
            { name: 'quantity', label: 'Quantity *', type: 'number', value: 1, required: true }
        ],
        onSuccess: () => window.hmsLoadStores && window.hmsLoadStores()
    });
};

window.hmsPrintAdvanceReceipt = async function(depositId) {
    const res = await fetch('/api/finance/advance-deposits');
    const list = res.ok ? await res.json() : [];
    const a = (Array.isArray(list) ? list : []).find(x => Number(x.deposit_id ?? x.receipt_id) === Number(depositId)) || {};
    const w = window.open('', '_blank', 'width=640,height=520');
    if (w) {
        w.document.write(`<html><head><title>Advance Receipt #ADV-${depositId}</title></head><body style="font-family:sans-serif;padding:24px;"><h2>IPD Advance Receipt #ADV-${depositId}</h2><p><strong>Patient:</strong> ${escapeHtml(a.patient_name || 'Inpatient')}</p><p><strong>Amount:</strong> ₹${Number(a.amount || 0).toLocaleString('en-IN')}</p><p><strong>Method:</strong> ${escapeHtml(a.payment_method || a.payment_mode || 'Cash')}</p><p><strong>Date:</strong> ${escapeHtml(a.receipt_date || a.created_at || '')}</p><script>window.print();</script></body></html>`);
        w.document.close();
    }
};

window.hmsOpenClaimSettleModal = function(claimId) {
    window.hmsOpenQuickFormModal({
        title: `Settle / Manage Claim #CLM-${claimId}`,
        url: `/api/finance/insurance-claims/${claimId}/settle`,
        method: 'PUT',
        submitLabel: 'Update Claim',
        fields: [
            { name: 'claim_status', label: 'Claim Status', type: 'select', options: ['Approved', 'Settled', 'Partially Approved', 'Rejected'], required: true },
            { name: 'approved_amount', label: 'Approved Amount (₹)', type: 'number', required: true }
        ],
        onSuccess: () => window.hmsLoadInsurance && window.hmsLoadInsurance()
    });
};

window.hmsCompleteHousekeeping = async function(taskId) {
    const res = await fetch(`/api/support/housekeeping/${taskId}/complete`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Bed marked ready for admission'); window.hmsLoadHousekeeping && window.hmsLoadHousekeeping(); }
    else showToast(data.error || 'Failed to complete housekeeping', true);
};

window.hmsAcknowledgeDiet = async function(orderId) {
    const res = await fetch(`/api/support/diet-orders/${orderId}/acknowledge`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Diet meal delivery acknowledged'); window.hmsLoadDietetics && window.hmsLoadDietetics(); }
    else showToast(data.error || 'Failed to acknowledge diet', true);
};

window.hmsVerifyBiomedicalCert = async function(equipId) {
    const res = await fetch(`/api/support/biomedical/${equipId}/verify`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Calibration certificate verified'); window.hmsLoadBiomedical && window.hmsLoadBiomedical(); }
    else showToast(data.error || 'Failed to verify calibration', true);
};

window.hmsResolveFacilityTicket = async function(ticketId) {
    const res = await fetch(`/api/support/facility-tickets/${ticketId}/resolve`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Facility work order resolved'); window.hmsLoadFacility && window.hmsLoadFacility(); }
    else showToast(data.error || 'Failed to resolve ticket', true);
};

window.hmsApproveLeave = async function(leaveId) {
    const res = await fetch(`/api/people/leaves/${leaveId}/decision`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: 'Approved' })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { showToast('Leave approved'); window.hmsLoadLeaves && window.hmsLoadLeaves(); }
    else showToast(data.error || 'Failed to approve leave', true);
};

window.hmsOpenRcaModal = function(incidentId) {
    window.hmsOpenQuickFormModal({
        title: `Root Cause Analysis & CAPA (#INC-${incidentId})`,
        url: `/api/governance/incidents/${incidentId}/capa`,
        submitLabel: 'Save CAPA',
        fields: [
            { name: 'root_cause', label: 'Root Cause *', type: 'textarea', required: true },
            { name: 'corrective_action', label: 'Corrective / Preventive Action *', type: 'textarea', required: true },
            { name: 'assigned_to', label: 'Owner *', required: true, value: 'Quality Manager' }
        ],
        onSuccess: () => window.hmsLoadCapa && window.hmsLoadCapa()
    });
};

window.hmsAdminResetUserPassword = async function(username) {
    const res = await fetch('/api/auth/admin-reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
        openConfirmModal(`Temporary Password (${username})`, `Shown once: ${data.temporary_password || '(generated)'} — user must change on next login (audited).`, () => {});
    } else {
        showToast(data.error || 'Failed to reset password', true);
    }
};


// ==============================================================================
// ADMIN & INTEGRITY EXTENSIONS: QUALITY GOALS, LICENCES, EQUIPMENT REGISTER
// ==============================================================================

window.hmsLoadQualityGoals = async function() {
    const tbody = document.getElementById('quality-goals-tbody');
    if (!tbody) return;
    try {
        const res = await fetch('/api/quality-goals');
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="8">Unable to load quality goals.</td></tr>'; return; }
        const data = await res.json();
        const badge = document.getElementById('quality-goals-mode-badge');
        if (badge) badge.textContent = data.summary_only ? 'Summary View' : 'Live KPI';
        const goals = data.goals || [];
        window._hmsQualityGoalsCache = goals;
        tbody.innerHTML = goals.map(g => {
            const stCls = g.tracking_status === 'On track' ? 'badge-success' : (g.tracking_status === 'At risk' ? 'badge-warning' : 'badge-danger');
            return `
                <tr>
                    <td><strong>${escapeHtml(g.code)}</strong></td>
                    <td>${escapeHtml(g.title)}</td>
                    <td>${escapeHtml(String(g.target_value))} ${escapeHtml(g.unit || '')}</td>
                    <td><strong>${escapeHtml(String(g.actual_value))} ${escapeHtml(g.unit || '')}</strong></td>
                    <td><span class="badge ${stCls}">${escapeHtml(g.tracking_status)}</span></td>
                    <td>${escapeHtml(g.owner_role || '')}</td>
                    <td>${escapeHtml(g.linked_pdca_cycle || '-')}</td>
                    <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsViewQualityGoal(${g.goal_id})">Details</button></td>
                </tr>
            `;
        }).join('') || '<tr><td colspan="8">No quality goals found.</td></tr>';
    } catch (_) {}
};

window.hmsViewQualityGoal = async function(goalId) {
    const drawer = document.getElementById('quality-goal-drawer');
    const body = document.getElementById('qg-drawer-body');
    const title = document.getElementById('qg-drawer-title');
    if (!drawer || !body) return;
    try {
        const res = await fetch(`/api/quality-goals/${goalId}`);
        if (!res.ok) return;
        const g = await res.json();
        if (title) title.textContent = `${g.code} — ${g.title}`;
        const features = Array.isArray(g.linked_features) ? g.linked_features : [];
        const fmea = Array.isArray(g.linked_fmea_ids) ? g.linked_fmea_ids : [];
        const featHtml = features.length
            ? `<ul>${features.map(f => `<li><strong>${escapeHtml(f.name)}</strong>: ${escapeHtml(f.note || '')} ${f.target_tab ? `<button type="button" class="btn btn-sm btn-secondary" onclick="switchTab('${escapeHtml(f.target_tab)}')">Open</button>` : ''}</li>`).join('')}</ul>`
            : '<p style="color:var(--text-muted);">No linked features.</p>';
        body.innerHTML = `
            <p><strong>Objective:</strong> ${escapeHtml(g.objective || '-')}</p>
            <p><strong>KPI Key:</strong> <code>${escapeHtml(g.kpi_key)}</code> | <strong>Target:</strong> ${escapeHtml(String(g.target_value))} ${escapeHtml(g.unit || '')} | <strong>Actual (Live):</strong> ${escapeHtml(String(g.actual_value))} ${escapeHtml(g.unit || '')} | <strong>Status:</strong> ${escapeHtml(g.tracking_status)}</p>
            <p><strong>Linked FMEA IDs:</strong> ${escapeHtml(fmea.join(', ') || 'None')} | <strong>Linked PDCA Cycle:</strong> ${escapeHtml(g.linked_pdca_cycle || 'None')}</p>
            <div><strong>Linked Safety &amp; Quality Features:</strong>${featHtml}</div>
        `;
        drawer.style.display = 'block';
    } catch (_) {}
};

window.hmsOpenQualityGoalForm = async function() {
    const code = prompt('Goal Code (e.g. Q08):');
    if (!code) return;
    const title = prompt('Goal Title:');
    if (!title) return;
    const kpi_key = prompt('KPI Key (opd_waiting_time, lab_tat, noshow_rate, data_quality_index, duplicate_patient_rate, capa_overdue_rate, billing_turnaround):', 'opd_waiting_time');
    if (!kpi_key) return;
    const target_value = parseFloat(prompt('Target Value:', '30') || '30');
    const direction = prompt('Direction (LowerIsBetter or HigherIsBetter):', 'LowerIsBetter') || 'LowerIsBetter';
    try {
        const res = await fetch('/api/quality-goals', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ code, title, kpi_key, target_value, direction })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to create goal', 'error'); return; }
        showToast(`Quality goal ${data.code} created`, 'success');
        window.hmsLoadQualityGoals();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsLoadLicences = async function() {
    const tbody = document.getElementById('licences-tbody');
    const cards = document.getElementById('licences-summary-cards');
    if (!tbody) return;
    try {
        const res = await fetch('/api/licences');
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="8">Unable to load licences.</td></tr>'; return; }
        const data = await res.json();
        const s = data.summary || {};
        if (cards) {
            cards.innerHTML = `
                <div class="stat-card"><div class="stat-label">Total Licences</div><div class="stat-value">${s.total || 0}</div></div>
                <div class="stat-card"><div class="stat-label">Valid</div><div class="stat-value">${s.valid || 0}</div></div>
                <div class="stat-card"><div class="stat-label">Expiring Soon</div><div class="stat-value">${s.expiring || 0}</div></div>
                <div class="stat-card"><div class="stat-label">Expired</div><div class="stat-value">${s.expired || 0}</div></div>
            `;
        }
        tbody.innerHTML = (data.licences || []).map(l => {
            const cls = l.status === 'Valid' ? 'badge-success' : (l.status === 'Expiring' ? 'badge-warning' : 'badge-danger');
            return `
                <tr>
                    <td><strong>${escapeHtml(l.licence_type)}</strong></td>
                    <td>${escapeHtml(l.licence_no)}</td>
                    <td>${escapeHtml(l.issuing_authority)}</td>
                    <td>${escapeHtml(l.holder_name || '-')}<br><small>${escapeHtml(l.responsible_role || 'Hospital Administrator')}</small></td>
                    <td>${escapeHtml(l.valid_until)}</td>
                    <td>${escapeHtml(String(l.days_remaining))}d</td>
                    <td><span class="badge ${cls}">${escapeHtml(l.status)}</span></td>
                    <td>${l.document_url ? `<a href="${escapeHtml(l.document_url)}" target="_blank">View</a>` : '<span style="color:var(--text-muted);">None</span>'}</td>
                    <td style="white-space:nowrap;">
                        <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsRenewLicence(${l.licence_id})">Renew</button>
                        <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsUploadLicenceDoc(${l.licence_id})">Upload</button>
                    </td>
                </tr>
            `;
        }).join('') || '<tr><td colspan="8">No licences found.</td></tr>';
    } catch (_) {}
};

window.hmsOpenLicenceModal = async function() {
    const licence_type = prompt('Licence Type (e.g. Fire NOC):');
    if (!licence_type) return;
    const licence_no = prompt('Licence Number:');
    if (!licence_no) return;
    const issuing_authority = prompt('Issuing Authority:');
    if (!issuing_authority) return;
    const valid_until = prompt('Valid Until (YYYY-MM-DD):');
    if (!valid_until) return;
    try {
        const res = await fetch('/api/licences', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ licence_type, licence_no, issuing_authority, valid_until })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to add licence', 'error'); return; }
        showToast('Licence added', 'success');
        window.hmsLoadLicences();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsRenewLicence = async function(licenceId) {
    const valid_until = prompt('New Valid Until date (YYYY-MM-DD):');
    if (!valid_until) return;
    try {
        const res = await fetch(`/api/licences/${licenceId}/renew`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ valid_until })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Renewal failed', 'error'); return; }
        showToast('Licence renewed', 'success');
        window.hmsLoadLicences();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsUploadLicenceDoc = function(licenceId) {
    const inp = document.createElement('input');
    inp.type = 'file';
    inp.accept = '.pdf,.png,.jpg,.jpeg';
    inp.onchange = async () => {
        if (!inp.files || !inp.files[0]) return;
        const fd = new FormData();
        fd.append('file', inp.files[0]);
        try {
            const res = await fetch(`/api/licences/${licenceId}/document`, { method: 'POST', body: fd });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) { showToast(data.error || 'Upload failed', 'error'); return; }
            showToast('Document uploaded', 'success');
            window.hmsLoadLicences();
        } catch (_) { showToast('Network error', 'error'); }
    };
    inp.click();
};

window.hmsCheckLicenceAlerts = async function() {
    try {
        const res = await fetch('/api/licences/alerts?notify=1');
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Alert check failed', 'error'); return; }
        showToast(`${data.count || 0} licence expiry/expired alert(s) checked & notified`, 'info');
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsLoadEquipmentRegister = async function() {
    const tbody = document.getElementById('equipment-tbody');
    if (!tbody) return;
    const cat = document.getElementById('eq-filter-cat')?.value || '';
    const st = document.getElementById('eq-filter-status')?.value || '';
    const due = document.getElementById('eq-filter-due')?.checked ? '1' : '';
    const qs = new URLSearchParams();
    if (cat) qs.set('category', cat);
    if (st) qs.set('status', st);
    if (due) qs.set('due_soon', '1');
    try {
        const res = await fetch('/api/equipment?' + qs.toString());
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="8">Unable to load equipment register.</td></tr>'; return; }
        const data = await res.json();
        tbody.innerHTML = (data.equipment || []).map(e => {
            const cls = (e.status === 'In service' || e.status === 'Operational') ? 'badge-success' : (e.status === 'Out of service' || e.status === 'Condemned' ? 'badge-danger' : 'badge-warning');
            const cal = e.next_calibration_due || e.calibration_due || '-';
            return `
                <tr>
                    <td><code>${escapeHtml(e.asset_tag || ('AST-' + e.equip_id))}</code></td>
                    <td><strong>${escapeHtml(e.equipment_name)}</strong><br><small>${escapeHtml(e.make || '')} ${escapeHtml(e.model || '')}</small></td>
                    <td>${escapeHtml(e.category || 'Other')}</td>
                    <td>${escapeHtml(e.location || '')}</td>
                    <td>${escapeHtml(e.criticality || 'Medium')}</td>
                    <td>${escapeHtml(cal)}${e.calibration_alert ? ' <span class="badge badge-warning">Due</span>' : ''}</td>
                    <td><span class="badge ${cls}">${escapeHtml(e.status)}</span></td>
                    <td><button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsViewEquipment(${e.equip_id})">Detail</button></td>
                </tr>
            `;
        }).join('') || '<tr><td colspan="8">No equipment matches the filters.</td></tr>';
    } catch (_) {}
};

window.hmsViewEquipment = async function(equipId) {
    const drawer = document.getElementById('equipment-detail-drawer');
    const body = document.getElementById('eq-drawer-body');
    const title = document.getElementById('eq-drawer-title');
    if (!drawer || !body) return;
    try {
        const res = await fetch(`/api/equipment/${equipId}`);
        if (!res.ok) return;
        const e = await res.json();
        if (title) title.textContent = `${e.asset_tag || ''} — ${e.equipment_name}`;
        const logsHtml = (e.maintenance_logs || []).map(l => `<li>${escapeHtml(l.performed_on)} | <strong>${escapeHtml(l.type)}</strong> by ${escapeHtml(l.performed_by)} (${escapeHtml(l.notes || '-')})</li>`).join('') || '<li>No maintenance logs yet.</li>';
        body.innerHTML = `
            <p><strong>Serial:</strong> ${escapeHtml(e.serial_no || e.serial_number)} | <strong>Category:</strong> ${escapeHtml(e.category || 'Other')} | <strong>Criticality:</strong> ${escapeHtml(e.criticality || 'Medium')} | <strong>Status:</strong> ${escapeHtml(e.status)}</p>
            <p><strong>Vendor:</strong> ${escapeHtml(e.vendor || '-')} | <strong>Warranty Expiry:</strong> ${escapeHtml(e.warranty_expiry || '-')} | <strong>AMC Expiry:</strong> ${escapeHtml(e.amc_expiry || '-')} | <strong>Next Calibration Due:</strong> ${escapeHtml(e.next_calibration_due || e.calibration_due || '-')}</p>
            <div style="display:flex; gap:8px; margin-bottom:10px;">
                <button type="button" class="btn btn-sm btn-primary" onclick="window.hmsRecordCalibration(${e.equip_id})">Record Calibration</button>
                <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsLogEquipmentMaintenance(${e.equip_id})">Log Maintenance</button>
                <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsChangeEquipmentStatus(${e.equip_id})">Change Status</button>
            </div>
            <div><strong>Maintenance &amp; Calibration History:</strong><ul>${logsHtml}</ul></div>
        `;
        drawer.style.display = 'block';
    } catch (_) {}
};

window.hmsOpenEquipmentModal = async function() {
    const equipment_name = prompt('Equipment Name:');
    if (!equipment_name) return;
    const serial_no = prompt('Serial Number:');
    if (!serial_no) return;
    const location = prompt('Location (e.g. ICU Bay 2):', 'ICU');
    if (!location) return;
    const category = prompt('Category (Imaging, Life support, Lab analyser, OT, Monitoring, Dialysis, Other):', 'Monitoring') || 'Other';
    const criticality = prompt('Criticality (Low, Medium, High, Critical):', 'High') || 'Medium';
    try {
        const res = await fetch('/api/equipment', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ equipment_name, serial_no, location, category, criticality })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to register equipment', 'error'); return; }
        showToast('Equipment registered', 'success');
        window.hmsLoadEquipmentRegister();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsLogEquipmentMaintenance = async function(equipId) {
    const type = prompt('Type (Preventive, Breakdown, Inspection):', 'Preventive');
    if (!type) return;
    const notes = prompt('Notes / work performed:', 'Routine check completed') || '';
    try {
        const res = await fetch(`/api/equipment/${equipId}/maintenance`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ type, notes })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to log maintenance', 'error'); return; }
        showToast('Maintenance logged', 'success');
        window.hmsViewEquipment(equipId);
        window.hmsLoadEquipmentRegister();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsRecordCalibration = async function(equipId) {
    const notes = prompt('Calibration certificate / remarks:', 'NIST traceable calibration passed') || 'Calibrated';
    try {
        const res = await fetch(`/api/equipment/${equipId}/calibrate`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ notes })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to record calibration', 'error'); return; }
        showToast('Calibration recorded & next due updated', 'success');
        window.hmsViewEquipment(equipId);
        window.hmsLoadEquipmentRegister();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsChangeEquipmentStatus = async function(equipId) {
    const status = prompt('New Status (In service, Under maintenance, Out of service, Condemned):', 'Under maintenance');
    if (!status) return;
    const reason = prompt('Reason for status change:');
    if (!reason) return;
    try {
        const res = await fetch(`/api/equipment/${equipId}/status`, {
            method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ status, reason })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to change status', 'error'); return; }
        showToast('Equipment status updated', 'success');
        window.hmsViewEquipment(equipId);
        window.hmsLoadEquipmentRegister();
    } catch (_) { showToast('Network error', 'error'); }
};


// ==============================================================================
// EQUIPMENT LIFECYCLE: INCOMING PO/GRN, STOCK, DESK & TIMELINE
// ==============================================================================

window.hmsLoadEquipmentIncoming = async function() {
    const tbody = document.getElementById('eq-po-tbody');
    if (!tbody) return;
    try {
        const res = await fetch('/api/equipment-flow/pos');
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="7">Unable to load purchase orders.</td></tr>'; return; }
        const data = await res.json();
        tbody.innerHTML = (data.purchase_orders || []).map(po => {
            const cls = po.status === 'Received' ? 'badge-success' : (po.status === 'Delayed' ? 'badge-danger' : 'badge-warning');
            const itemsTxt = (po.items || []).map(i => `${escapeHtml(i.equipment_name)} (${i.quantity_received}/${i.quantity_ordered})`).join(', ');
            const canRec = po.status !== 'Received' && po.status !== 'Cancelled';
            return `
                <tr>
                    <td><strong>${escapeHtml(po.po_no)}</strong></td>
                    <td>${escapeHtml(po.supplier_name)}</td>
                    <td>${escapeHtml(po.order_date)}</td>
                    <td>${escapeHtml(po.expected_delivery_date)}</td>
                    <td>${itemsTxt || '-'}</td>
                    <td><span class="badge ${cls}">${escapeHtml(po.status)}</span></td>
                    <td>${canRec ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsReceiveEquipmentPo(${po.po_id})">Receive (GRN)</button>` : '-'}</td>
                </tr>
            `;
        }).join('') || '<tr><td colspan="7">No equipment purchase orders yet.</td></tr>';
    } catch (_) {}
};

window.hmsOpenEquipmentPoModal = async function() {
    const supplier_name = prompt('Supplier Name:');
    if (!supplier_name) return;
    const equipment_name = prompt('Equipment Name:');
    if (!equipment_name) return;
    const category = prompt('Category (Imaging, Life support, Lab analyser, OT, Monitoring, Dialysis, Other):', 'Monitoring') || 'Other';
    const quantity_ordered = parseInt(prompt('Quantity:', '2') || '1', 10);
    const unit_cost = parseFloat(prompt('Unit Cost (INR):', '25000') || '0');
    const expected_delivery_date = prompt('Expected Delivery Date (YYYY-MM-DD):', new Date(Date.now() + 7*86400000).toISOString().slice(0,10));
    if (!expected_delivery_date) return;
    try {
        const res = await fetch('/api/equipment/pos', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ supplier_name, expected_delivery_date, items: [{ equipment_name, category, quantity_ordered, unit_cost }] })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to create PO', 'error'); return; }
        showToast(`PO ${data.po_no} created`, 'success');
        window.hmsLoadEquipmentIncoming();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsReceiveEquipmentPo = async function(poId) {
    try {
        const posRes = await fetch('/api/equipment-flow/pos');
        const posData = await posRes.json();
        const po = (posData.purchase_orders || []).find(p => p.po_id === poId);
        if (!po) return;
        const firstPending = (po.items || []).find(i => i.quantity_received < i.quantity_ordered);
        if (!firstPending) { showToast('All items already received', 'info'); return; }
        const rem = firstPending.quantity_ordered - firstPending.quantity_received;
        const qty = parseInt(prompt(`Receive qty for ${firstPending.equipment_name} (remaining ${rem}):`, String(rem)) || '0', 10);
        if (qty <= 0) return;
        const challan_no = prompt('Challan / Invoice No:', 'CH-001') || '';
        const res = await fetch(`/api/equipment-flow/pos/${poId}/receive`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ challan_no, condition: 'OK', items: [{ po_item_id: firstPending.item_id, qty_received: qty }] })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'GRN failed', 'error'); return; }
        showToast(`GRN #${data.grn_id} recorded (${(data.created_equipment_ids || []).length} unit(s))`, 'success');
        window.hmsLoadEquipmentIncoming();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsLoadEquipmentStock = async function() {
    const cards = document.getElementById('eq-stock-cards');
    const bTb = document.getElementById('eq-stock-breakdown-tbody');
    const iTb = document.getElementById('eq-stock-items-tbody');
    if (!iTb) return;
    const search = document.getElementById('eq-stock-search')?.value || '';
    try {
        const res = await fetch('/api/equipment-flow/stock?search=' + encodeURIComponent(search));
        if (!res.ok) return;
        const data = await res.json();
        if (cards) {
            cards.innerHTML = `
                <div class="stat-card"><div class="stat-label">In Store Now</div><div class="stat-value">${data.in_store_now || 0}</div></div>
                <div class="stat-card"><div class="stat-label">In Use Now</div><div class="stat-value">${data.in_use_now || 0}</div></div>
                <div class="stat-card"><div class="stat-label">Total Units</div><div class="stat-value">${(data.items || []).length}</div></div>
            `;
        }
        if (bTb) {
            bTb.innerHTML = (data.breakdown || []).map(r => `<tr><td>${escapeHtml(r.category)}</td><td>${escapeHtml(r.status)}</td><td>${escapeHtml(r.location_name || '-')}</td><td><strong>${r.cnt}</strong></td></tr>`).join('') || '<tr><td colspan="4">No stock data.</td></tr>';
        }
        iTb.innerHTML = (data.items || []).map(e => `
            <tr>
                <td><code>${escapeHtml(e.asset_tag || '')}</code></td>
                <td><strong>${escapeHtml(e.equipment_name)}</strong></td>
                <td>${escapeHtml(e.location_name || e.location || '-')}</td>
                <td><span class="badge ${e.commissioning_status === 'Accepted' ? 'badge-success' : 'badge-warning'}">${escapeHtml(e.commissioning_status || 'Accepted')}</span></td>
                <td>${escapeHtml(e.status)}</td>
                <td style="white-space:nowrap;">
                    ${e.commissioning_status !== 'Accepted' ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.hmsCommissionEquipment(${e.equip_id})">Accept</button>` : ''}
                    <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsViewEquipmentTimeline(${e.equip_id})">Timeline</button>
                </td>
            </tr>
        `).join('') || '<tr><td colspan="6">No equipment found.</td></tr>';
    } catch (_) {}
};

window.hmsCommissionEquipment = async function(equipId) {
    try {
        const res = await fetch(`/api/equipment-flow/${equipId}/commission`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ commissioning_status: 'Accepted' })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Commissioning failed', 'error'); return; }
        showToast('Equipment commissioned & accepted', 'success');
        window.hmsLoadEquipmentStock();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsViewEquipmentTimeline = async function(equipId) {
    const drawer = document.getElementById('eq-timeline-drawer');
    const title = document.getElementById('eq-timeline-title');
    const body = document.getElementById('eq-timeline-body');
    if (!drawer || !body) return;
    try {
        const res = await fetch(`/api/equipment-flow/${equipId}/timeline`);
        if (!res.ok) return;
        const data = await res.json();
        const eq = data.equipment || {};
        if (title) title.textContent = `Timeline: ${eq.asset_tag || ''} — ${eq.equipment_name || ''}`;
        body.innerHTML = `<ul>${(data.timeline || []).map(ev => `<li><strong>${escapeHtml(ev.timestamp || '')}</strong> · ${escapeHtml(ev.event)} — ${escapeHtml(ev.details || '')} <em>(${escapeHtml(ev.actor || '')})</em></li>`).join('') || '<li>No lifecycle events yet.</li>'}</ul>`;
        drawer.style.display = 'block';
    } catch (_) {}
};

window.hmsLoadEquipmentDesk = async function() {
    const locSel = document.getElementById('eq-desk-loc');
    const openTb = document.getElementById('eq-open-issues-tbody');
    const availTb = document.getElementById('eq-desk-avail-tbody');
    if (!openTb || !availTb) return;
    try {
        const [locRes, openRes, avRes] = await Promise.all([
            fetch('/api/equipment-flow/locations'),
            fetch('/api/equipment-flow/open-issues'),
            fetch('/api/equipment-flow/desk/available')
        ]);
        if (locRes.ok && locSel && locSel.options.length === 0) {
            const ld = await locRes.json();
            locSel.innerHTML = (ld.locations || []).map(l => `<option value="${l.location_id}">${escapeHtml(l.name)} (${escapeHtml(l.location_type)})</option>`).join('');
        }
        if (openRes.ok) {
            const od = await openRes.json();
            openTb.innerHTML = (od.open_issues || []).map(o => `
                <tr style="${o.is_overdue ? 'background:rgba(179,38,30,0.08);' : ''}">
                    <td><code>${escapeHtml(o.asset_tag)}</code></td>
                    <td>${escapeHtml(o.equipment_name)}</td>
                    <td>${escapeHtml(o.to_location_name || '-')}</td>
                    <td>${escapeHtml(o.moved_by)}</td>
                    <td>${escapeHtml(o.expected_return_at || '-')}</td>
                    <td>${o.is_overdue ? '<span class="badge badge-danger">Overdue</span>' : '<span class="badge badge-info">In use</span>'}</td>
                    <td><button type="button" class="btn btn-sm btn-secondary" onclick="document.getElementById('eq-desk-tag').value='${escapeHtml(o.asset_tag)}'; window.hmsDeskReturnTag()">Return</button></td>
                </tr>
            `).join('') || '<tr><td colspan="7">No open issues.</td></tr>';
        }
        if (avRes.ok) {
            const ad = await avRes.json();
            availTb.innerHTML = (ad.available || []).map(a => `
                <tr>
                    <td><code>${escapeHtml(a.asset_tag || '')}</code></td>
                    <td><strong>${escapeHtml(a.equipment_name)}</strong></td>
                    <td>${escapeHtml(a.category || 'Other')}</td>
                    <td>${escapeHtml(a.location_name || a.location || '-')}</td>
                    <td>${a.calibration_overdue ? '<span class="badge badge-danger">Overdue</span>' : '<span class="badge badge-success">OK</span>'}</td>
                    <td><button type="button" class="btn btn-sm btn-primary" onclick="document.getElementById('eq-desk-tag').value='${escapeHtml(a.asset_tag || '')}'; window.hmsDeskIssueTag()">Issue</button></td>
                </tr>
            `).join('') || '<tr><td colspan="6">No available equipment in store.</td></tr>';
        }
    } catch (_) {}
};

window.hmsDeskIssueTag = async function() {
    const asset_tag = document.getElementById('eq-desk-tag')?.value?.trim();
    const to_location_id = document.getElementById('eq-desk-loc')?.value;
    const purpose = document.getElementById('eq-desk-purpose')?.value?.trim() || 'Clinical use';
    if (!asset_tag || !to_location_id) { showToast('Enter asset tag and target location', 'error'); return; }
    try {
        const res = await fetch('/api/equipment-flow/issue', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ asset_tag, to_location_id: parseInt(to_location_id, 10), purpose })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Issue failed', 'error'); return; }
        showToast(`Issued ${data.asset_tag} to ${data.location}`, 'success');
        window.hmsLoadEquipmentDesk();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsDeskReturnTag = async function() {
    const asset_tag = document.getElementById('eq-desk-tag')?.value?.trim();
    if (!asset_tag) { showToast('Enter asset tag to return', 'error'); return; }
    const condition_in = prompt('Return condition (Good / Damaged):', 'Good') || 'Good';
    try {
        const res = await fetch('/api/equipment-flow/return', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ asset_tag, condition_in })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Return failed', 'error'); return; }
        showToast(`Returned ${data.asset_tag} (${data.status})`, 'success');
        window.hmsLoadEquipmentDesk();
    } catch (_) { showToast('Network error', 'error'); }
};


// ==============================================================================
// BILLING POLICY: SCHEME RULES, GST POLICY & DISCOUNT SWITCH
// ==============================================================================

window.hmsLoadSchemeRules = async function() {
    const tbody = document.getElementById('scheme-rules-tbody');
    if (!tbody) return;
    try {
        const res = await fetch('/api/scheme-rules');
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="7">Unable to load scheme rules.</td></tr>'; return; }
        const data = await res.json();
        tbody.innerHTML = (data.rules || []).map(r => `
            <tr>
                <td><strong>${escapeHtml(r.coverage_type)}</strong>${r.provider_name ? `<br><small>${escapeHtml(r.provider_name)}</small>` : ''}</td>
                <td>${escapeHtml(r.package_name)} (₹${Number(r.package_price || 0).toLocaleString('en-IN')})</td>
                <td>${escapeHtml(r.coverage_mode)}</td>
                <td>${escapeHtml(String(r.coverage_value))}</td>
                <td>${escapeHtml(String(r.annual_limit_count))}/yr</td>
                <td>${r.active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-secondary">Inactive</span>'}</td>
                <td><small>${escapeHtml(r.note || '')}</small></td>
            </tr>
        `).join('') || '<tr><td colspan="7">No scheme rules configured.</td></tr>';
    } catch (_) {}
};

window.hmsOpenSchemeRuleModal = async function() {
    const coverage_type = prompt('Coverage Type (PM-JAY (Ayushman Bharat), Private Insurance, Government Scheme, Corporate):', 'PM-JAY (Ayushman Bharat)');
    if (!coverage_type) return;
    const package_id = parseInt(prompt('Health Package ID (e.g. 1):', '1') || '1', 10);
    const coverage_mode = prompt('Mode (Free, Percent, FixedAmount):', 'Percent') || 'Percent';
    const coverage_value = parseFloat(prompt('Value (100 for Free, % for Percent, INR for FixedAmount):', '30') || '0');
    try {
        const res = await fetch('/api/scheme-rules', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ coverage_type, package_id, coverage_mode, coverage_value })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to add rule', 'error'); return; }
        showToast('Scheme rule added', 'success');
        window.hmsLoadSchemeRules();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsLoadGstPolicy = async function() {
    const banner = document.getElementById('gst-policy-banner');
    const tTb = document.getElementById('gst-policy-tariffs-tbody');
    const pTb = document.getElementById('gst-policy-pkgs-tbody');
    if (!banner || !tTb || !pTb) return;
    try {
        const res = await fetch('/api/gst-policy');
        if (!res.ok) return;
        const d = await res.json();
        const hp = d.hospital_tax_profile || {};
        window._hmsDiscountsEnabled = !!hp.discounts_enabled;
        banner.innerHTML = `<strong>GSTIN:</strong> ${escapeHtml(hp.gstin || 'Not set')} | <strong>Discounts:</strong> <span class="badge ${hp.discounts_enabled ? 'badge-success' : 'badge-danger'}">${hp.discounts_enabled ? 'Enabled' : 'Disabled'}</span><br><small>${escapeHtml(d.disclaimer || '')}</small>`;
        tTb.innerHTML = (d.tariffs || []).map(t => `
            <tr>
                <td>${escapeHtml(t.service_name)}</td>
                <td>${escapeHtml(t.category)}</td>
                <td>${escapeHtml(t.hsn_sac_code || '-')}</td>
                <td>${escapeHtml(String(t.gst_rate || 0))}%</td>
                <td>₹${Number(t.amount || 0).toLocaleString('en-IN')}</td>
                <td><span class="badge ${t.gst_label === 'GST exempt' ? 'badge-secondary' : 'badge-info'}">${escapeHtml(t.gst_label)}</span></td>
            </tr>
        `).join('') || '<tr><td colspan="6">No tariffs found.</td></tr>';
        pTb.innerHTML = (d.health_packages || []).map(p => `
            <tr>
                <td>${escapeHtml(p.package_name)}</td>
                <td>${escapeHtml(p.code)}</td>
                <td>₹${Number(p.price || 0).toLocaleString('en-IN')}</td>
                <td><span class="badge badge-secondary">${escapeHtml(p.gst_label)}</span></td>
            </tr>
        `).join('') || '<tr><td colspan="4">No health packages found.</td></tr>';
    } catch (_) {}
};

window.hmsToggleDiscountsEnabled = async function() {
    const nextVal = !(window._hmsDiscountsEnabled !== false);
    try {
        const res = await fetch('/api/settings/discounts', {
            method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ discounts_enabled: nextVal })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Only Finance Admin / Hospital Admin can toggle discounts', 'error'); return; }
        window._hmsDiscountsEnabled = !!data.discounts_enabled;
        showToast(`Discounts ${data.discounts_enabled ? 'enabled' : 'disabled'}`, 'success');
        window.hmsLoadGstPolicy();
    } catch (_) { showToast('Network error', 'error'); }
};


// ==============================================================================
// INSURANCE AT BILLING: INLINE CARD, LIVE COVERAGE PREVIEW & CLAIM TRACKING
// ==============================================================================

window.hmsToggleInsuranceSwitch = function() {
    const sw = document.getElementById('bill-has-insurance');
    const panel = document.getElementById('bill-inline-cards-panel');
    if (panel) panel.style.display = (sw && sw.checked) ? 'block' : 'none';
    if (sw && sw.checked) {
        window.hmsRenderInlinePatientCards && window.hmsRenderInlinePatientCards();
    } else {
        const sel = document.getElementById('bill-coverage-id');
        if (sel) sel.value = '';
        window.hmsRefreshCoveragePreview && window.hmsRefreshCoveragePreview();
    }
};

window.hmsRenderInlinePatientCards = async function(autoSelectId = null) {
    const pid = document.getElementById('bill-patient-id')?.value;
    const listEl = document.getElementById('bill-inline-cards-list');
    const warnEl = document.getElementById('bill-card-warning');
    const sel = document.getElementById('bill-coverage-id');
    if (!listEl) return;
    if (!pid) { listEl.textContent = 'Select a patient first.'; return; }
    try {
        const res = await fetch(`/api/patients/${pid}/coverages`);
        if (!res.ok) return;
        const cards = await res.json();
        window._hmsInlineCardsCache = cards;
        if (sel) {
            const curVal = autoSelectId ? String(autoSelectId) : sel.value;
            sel.innerHTML = '<option value="">Self-pay</option>' + cards.map(c => `<option value="${c.coverage_id}">${escapeHtml(c.coverage_type)} (${escapeHtml(c.card_or_policy_masked || c.card_or_policy_no)}) [${escapeHtml(c.status)}]</option>`).join('');
            if (curVal) sel.value = curVal;
        }
        if (!cards.length) {
            listEl.innerHTML = 'No cards found. Click <strong>+ Add card</strong> to add one.';
            if (warnEl) warnEl.style.display = 'none';
        } else {
            const chosenId = autoSelectId ? String(autoSelectId) : (sel?.value || '');
            listEl.innerHTML = cards.map(c => `
                <label style="display:block; margin-bottom:4px; cursor:pointer;">
                    <input type="radio" name="bill-inline-card-radio" value="${c.coverage_id}" ${String(c.coverage_id) === chosenId ? 'checked' : ''} onchange="document.getElementById('bill-coverage-id').value='${c.coverage_id}'; window.hmsRefreshCoveragePreview && window.hmsRefreshCoveragePreview();">
                    <strong>${escapeHtml(c.coverage_type)}</strong> · ${escapeHtml(c.provider_name || '')} · <code>${escapeHtml(c.card_or_policy_masked || c.card_or_policy_no)}</code> · Valid: ${escapeHtml(c.valid_to || '-')} · <span class="badge ${c.status === 'Verified' ? 'badge-success' : 'badge-warning'}">${escapeHtml(c.status)}</span>
                </label>
            `).join('');
        }
        window.hmsRefreshCoveragePreview && window.hmsRefreshCoveragePreview();
    } catch (_) {}
};

window.hmsAddCardFromBillForm = async function() {
    const pid = document.getElementById('bill-patient-id')?.value;
    if (!pid) { showToast('Select a patient in the bill form first', 'error'); return; }
    const coverage_type = prompt('Coverage Type (PM-JAY (Ayushman Bharat), Private Insurance, Government Scheme, Corporate):', 'Private Insurance');
    if (!coverage_type) return;
    const provider_name = prompt('Provider / Scheme Name:', coverage_type.startsWith('PM-JAY') ? 'NHA' : 'Star Health') || '';
    const card_or_policy_no = prompt('Card / Policy Number (min 6 chars):');
    if (!card_or_policy_no) return;
    const valid_to = prompt('Valid To (YYYY-MM-DD):', '2028-12-31') || '2028-12-31';
    const co_pay_percent = parseFloat(prompt('Co-pay % (0 for PM-JAY):', coverage_type.startsWith('PM-JAY') ? '0' : '20') || '0');
    try {
        const res = await fetch(`/api/patients/${pid}/coverages`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ coverage_type, provider_name, card_or_policy_no, valid_to, co_pay_percent })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to add card', 'error'); return; }
        const sw = document.getElementById('bill-has-insurance');
        if (sw) sw.checked = true;
        const panel = document.getElementById('bill-inline-cards-panel');
        if (panel) panel.style.display = 'block';
        showToast('Coverage card added & selected', 'success');
        await window.hmsRenderInlinePatientCards(data.coverage_id);
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsRefreshCoveragePreview = async function() {
    const out = document.getElementById('bill-preview-rows');
    const warnEl = document.getElementById('bill-card-warning');
    if (!out) return;
    const payload = {
        patient_id: document.getElementById('bill-patient-id')?.value || null,
        coverage_id: document.getElementById('bill-coverage-id')?.value || null,
        consultation_charges: parseFloat(document.getElementById('bill-consult')?.value || '0') || 0,
        room_charges: parseFloat(document.getElementById('bill-room')?.value || '0') || 0,
        medicine_charges: parseFloat(document.getElementById('bill-med')?.value || '0') || 0,
        package_id: document.getElementById('bill-package-select')?.value || null,
        pre_auth_number: document.getElementById('bill-pre-auth')?.value || ''
    };
    try {
        const res = await fetch('/api/bills/preview-coverage', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        });
        if (!res.ok) return;
        const p = await res.json();
        out.innerHTML = `
            <div>Total bill: <strong>₹${Number(p.total_bill || 0).toFixed(2)}</strong> | Covered by insurer/scheme: <strong>₹${Number(p.insurer_share || 0).toFixed(2)}</strong></div>
            <div>Co-pay: ₹${Number(p.co_pay_amount || 0).toFixed(2)} | Non-payable: ₹${Number(p.non_payable_amount || 0).toFixed(2)} | Room excess: ₹${Number(p.room_rent_excess || 0).toFixed(2)}</div>
            <div>Patient pays now: <strong>₹${Number(p.patient_share || 0).toFixed(2)}</strong>${p.remaining_sum_insured !== null && p.remaining_sum_insured !== undefined ? ` | Sum Insured Balance: ₹${Number(p.remaining_sum_insured).toFixed(2)}` : ''}</div>
        `;
        if (warnEl) {
            if (p.cashless_blocked && p.block_reason) {
                warnEl.textContent = `Cashless blocked: ${p.block_reason} (Insurance/TPA Desk override required).`;
                warnEl.style.display = 'block';
            } else {
                warnEl.style.display = 'none';
            }
        }
    } catch (_) {}
};

document.addEventListener('DOMContentLoaded', () => {
    ['bill-consult', 'bill-room', 'bill-med', 'bill-tariff-select', 'bill-package-select'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener('change', () => window.hmsRefreshCoveragePreview && window.hmsRefreshCoveragePreview());
    });
});

window.hmsLoadInsurerReceivables = async function() {
    const panel = document.getElementById('insurance-receivables-panel');
    if (!panel) return;
    try {
        const res = await fetch('/api/finance/insurance-receivables');
        if (!res.ok) return;
        const r = await res.json();
        const b = r.ageing_buckets || {};
        const insHtml = (r.by_insurer || []).map(x => `<li>${escapeHtml(x.insurer)}: <strong>₹${Number(x.outstanding || 0).toLocaleString('en-IN')}</strong></li>`).join('') || '<li>No outstanding receivables.</li>';
        panel.innerHTML = `
            <div><strong>Total Outstanding Receivables:</strong> ₹${Number(r.total_outstanding || 0).toLocaleString('en-IN')} (${r.open_claim_count || 0} open claims)</div>
            <div style="font-size:12px; margin-top:4px;">Ageing: 0-30d: ₹${b['0-30d'] || 0} | 31-60d: ₹${b['31-60d'] || 0} | 61-90d: ₹${b['61-90d'] || 0} | &gt;90d: ₹${b['>90d'] || 0}</div>
            <ul style="font-size:12px; margin:6px 0 0;">${insHtml}</ul>
        `;
        panel.style.display = 'block';
    } catch (_) {}
};


// ==============================================================================
// INSURANCE / TPA DESK: COVERAGE CARDS SUB-TAB & VERIFICATION
// ==============================================================================

window.hmsSwitchInsuranceSubtab = function(which) {
    const claimsPane = document.getElementById('insurance-claims-pane');
    const covPane = document.getElementById('insurance-coverage-cards-pane');
    const cBtn = document.getElementById('ins-subtab-claims-btn');
    const vBtn = document.getElementById('ins-subtab-coverages-btn');
    if (which === 'coverages') {
        if (claimsPane) claimsPane.style.display = 'none';
        if (covPane) covPane.style.display = 'block';
        if (cBtn) cBtn.className = 'btn btn-secondary btn-sm';
        if (vBtn) vBtn.className = 'btn btn-primary btn-sm';
        window.hmsLoadAllCoverages && window.hmsLoadAllCoverages();
    } else {
        if (claimsPane) claimsPane.style.display = 'block';
        if (covPane) covPane.style.display = 'none';
        if (cBtn) cBtn.className = 'btn btn-primary btn-sm';
        if (vBtn) vBtn.className = 'btn btn-secondary btn-sm';
    }
};

window.hmsLoadAllCoverages = async function() {
    const tbody = document.getElementById('allCoveragesTableBody');
    if (!tbody) return;
    const status = document.getElementById('cov-filter-status')?.value || '';
    const q = document.getElementById('cov-filter-q')?.value || '';
    const qs = new URLSearchParams();
    if (status) qs.set('status', status);
    if (q) qs.set('q', q);
    try {
        const res = await fetch('/api/coverages?' + qs.toString());
        if (!res.ok) { tbody.innerHTML = '<tr><td colspan="10">Unable to load coverage cards.</td></tr>'; return; }
        const data = await res.json();
        const unv = data.unverified_count || 0;
        const sbBadge = document.getElementById('sidebar-unverified-cards-badge');
        const tabBadge = document.getElementById('ins-unverified-tab-badge');
        if (sbBadge) { sbBadge.textContent = String(unv); sbBadge.style.display = unv > 0 ? 'inline-block' : 'none'; }
        if (tabBadge) { tabBadge.textContent = String(unv); tabBadge.style.display = unv > 0 ? 'inline-block' : 'none'; }

        const fine = Array.isArray(window.currentFinePermissions) ? window.currentFinePermissions : [];
        const canVerify = fine.includes('billing.coverage.verify');
        const rows = data.coverages || [];
        tbody.innerHTML = rows.map(c => {
            const stCls = c.status === 'Verified' ? 'badge-success' : (c.status === 'Expired' ? 'badge-danger' : 'badge-warning');
            return `
                <tr>
                    <td><strong>${escapeHtml(c.patient_name || '')}</strong></td>
                    <td><code>${escapeHtml(c.uhid || '')}</code></td>
                    <td>${escapeHtml(c.coverage_type)}</td>
                    <td>${escapeHtml(c.provider_name || '-')}</td>
                    <td><code>${escapeHtml(c.card_or_policy_masked || c.card_or_policy_no)}</code></td>
                    <td>${escapeHtml(c.valid_to || '-')}</td>
                    <td>${escapeHtml(String(c.co_pay_percent || 0))}%</td>
                    <td><span class="badge ${stCls}">${escapeHtml(c.status)}</span></td>
                    <td>${c.verified_by ? `${escapeHtml(c.verified_by)}<br><small>${escapeHtml((c.verified_at || '').slice(0,10))}</small>` : '-'}</td>
                    <td style="white-space:nowrap;">
                        ${canVerify && c.status !== 'Verified' ? `<button type="button" class="btn btn-sm btn-primary" title="Simulated verification" onclick="window.hmsVerifyCoverageRow(${c.coverage_id})">Verify (Simulated)</button>` : ''}
                        ${c.status !== 'Expired' ? `<button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsMarkCoverageExpired(${c.coverage_id})">Mark expired</button>` : ''}
                        <button type="button" class="btn btn-sm btn-secondary" onclick="window.hmsOpenPatientCoverageModal && window.hmsOpenPatientCoverageModal(${c.patient_id}, '${escapeHtml(c.patient_name || '')}')">Patient coverage</button>
                    </td>
                </tr>
            `;
        }).join('') || '<tr><td colspan="10">No coverage cards match the filter.</td></tr>';
    } catch (_) {}
};

window.hmsVerifyCoverageRow = async function(coverageId) {
    try {
        const res = await fetch(`/api/coverages/${coverageId}/verify`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Verification failed', 'error'); return; }
        showToast(`Simulated verification -> ${data.status}`, 'success');
        window.hmsLoadAllCoverages();
    } catch (_) { showToast('Network error', 'error'); }
};

window.hmsMarkCoverageExpired = async function(coverageId) {
    try {
        const res = await fetch(`/api/coverages/${coverageId}`, {
            method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ status: 'Expired' })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { showToast(data.error || 'Failed to mark expired', 'error'); return; }
        showToast('Coverage marked Expired', 'info');
        window.hmsLoadAllCoverages();
    } catch (_) { showToast('Network error', 'error'); }
};
