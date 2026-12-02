/**
 * ui_polish.js -- Design System Interactive Enhancements (Vanilla JS)
 * - Prefers-color-scheme + persisted dark/light theme toggle
 * - Keyboard shortcuts: '/' (global search), 'g' then 'd' (dashboard), '?' (shortcuts help), 'Esc' (close modals)
 * - Accessible inline form validation & submit button loading states
 * - Interactive table sorting, pagination, and mobile card data-label injection
 * - Pure inline SVG charts (no external libraries)
 */
(function (window, document) {
    'use strict';

    // -------------------------------------------------------------------------
    // 1. Theme (Respects prefers-color-scheme on first load, persists in localStorage)
    // -------------------------------------------------------------------------
    function resolveInitialTheme() {
        const saved = localStorage.getItem('hms-theme');
        if (saved === 'dark' || saved === 'light') {
            return saved;
        }
        if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
            return 'dark';
        }
        return 'light';
    }

    function updateThemeToggleButton(theme) {
        const btn = document.getElementById('themeToggleBtn');
        if (!btn) return;
        const isDark = theme === 'dark';
        btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
        btn.setAttribute('aria-label', isDark ? 'Switch to light theme' : 'Switch to dark theme');
        btn.title = isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode';
        btn.innerHTML = isDark
            ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg>'
            : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>';
    }

    function initPolishedTheme() {
        const theme = resolveInitialTheme();
        document.documentElement.setAttribute('data-theme', theme);
        updateThemeToggleButton(theme);
    }

    function togglePolishedTheme() {
        const cur = document.documentElement.getAttribute('data-theme') || 'light';
        const next = cur === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        localStorage.setItem('hms-theme', next);
        updateThemeToggleButton(next);
    }

    // -------------------------------------------------------------------------
    // 2. Keyboard Shortcuts ('/', 'g' then 'd', '?', 'Escape')
    // -------------------------------------------------------------------------
    function closeAllModals() {
        ['confirmModal', 'globalSearchModal', 'shortcutsModal', 'changePasswordModal', 'loginModal', 'dischargeModal']
            .forEach(id => {
                const el = document.getElementById(id);
                if (el) el.classList.remove('show', 'open');
            });
        const cmd = document.getElementById('cmdPaletteOverlay');
        if (cmd) cmd.classList.remove('active');
        const printCont = document.getElementById('printModalContainer');
        if (printCont) printCont.classList.remove('open');
    }

    function openShortcutsModal() {
        const modal = document.getElementById('shortcutsModal');
        if (modal) {
            modal.classList.add('show');
            const closeBtn = modal.querySelector('button');
            if (closeBtn) closeBtn.focus();
        }
    }

    function closeShortcutsModal() {
        const modal = document.getElementById('shortcutsModal');
        if (modal) modal.classList.remove('show');
    }

    let pendingGChord = false;
    let gChordTimer = null;

    window.addEventListener('keydown', function (e) {
        const activeTag = (document.activeElement && document.activeElement.tagName) || '';
        const isTyping = ['INPUT', 'TEXTAREA', 'SELECT'].includes(activeTag) ||
                         (document.activeElement && document.activeElement.isContentEditable);

        if (e.key === 'Escape') {
            closeAllModals();
            pendingGChord = false;
            return;
        }

        if (isTyping || e.ctrlKey || e.metaKey || e.altKey) {
            return;
        }

        if (e.key === '?') {
            e.preventDefault();
            openShortcutsModal();
            pendingGChord = false;
            return;
        }

        if (e.key === '/') {
            e.preventDefault();
            if (typeof window.openGlobalSearch === 'function') {
                window.openGlobalSearch();
            }
            pendingGChord = false;
            return;
        }

        if (e.key.toLowerCase() === 'g' && !pendingGChord) {
            pendingGChord = true;
            clearTimeout(gChordTimer);
            gChordTimer = setTimeout(() => { pendingGChord = false; }, 900);
            return;
        }

        if (pendingGChord && e.key.toLowerCase() === 'd') {
            e.preventDefault();
            pendingGChord = false;
            clearTimeout(gChordTimer);
            if (typeof window.switchTab === 'function') {
                window.switchTab('dashboard');
            }
            return;
        }

        pendingGChord = false;
    });

    // -------------------------------------------------------------------------
    // 3. Inline Form Validation & Submitting State Helpers
    // -------------------------------------------------------------------------
    function clearFormErrors(formOrId) {
        const form = typeof formOrId === 'string' ? document.getElementById(formOrId) : formOrId;
        if (!form) return;
        form.querySelectorAll('.is-invalid').forEach(el => {
            el.classList.remove('is-invalid');
            el.removeAttribute('aria-invalid');
        });
        form.querySelectorAll('.form-error-feedback').forEach(el => el.remove());
    }

    function setFieldError(inputOrId, message) {
        const input = typeof inputOrId === 'string' ? document.getElementById(inputOrId) : inputOrId;
        if (!input) return;
        input.classList.add('is-invalid');
        input.setAttribute('aria-invalid', 'true');
        const parent = input.closest('.form-group') || input.parentElement;
        if (!parent) return;
        let msgEl = parent.querySelector('.form-error-feedback');
        if (!msgEl) {
            msgEl = document.createElement('div');
            msgEl.className = 'form-error-feedback';
            msgEl.setAttribute('role', 'alert');
            parent.appendChild(msgEl);
        }
        msgEl.textContent = message;
    }

    async function runWithSubmitLock(formEl, asyncFn) {
        const btn = formEl ? formEl.querySelector('button[type="submit"]') : null;
        const origHtml = btn ? btn.innerHTML : '';
        if (btn) {
            btn.disabled = true;
            btn.classList.add('is-loading');
            btn.setAttribute('aria-busy', 'true');
            btn.textContent = 'Saving...';
        }
        try {
            return await asyncFn();
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.classList.remove('is-loading');
                btn.removeAttribute('aria-busy');
                btn.innerHTML = origHtml;
            }
        }
    }

    function clearFieldError(input) {
        if (!input) return;
        input.classList.remove('is-invalid');
        input.removeAttribute('aria-invalid');
        const grp = input.closest('.form-group');
        const err = grp && grp.querySelector('.form-error-feedback');
        if (err) err.remove();
    }

    function validateFieldLive(target) {
        if (!target || target.type === 'hidden' || target.disabled) return true;
        const val = (target.value || '').trim();

        // Phone check: Phone must be 10 digits (handles +91 prefix cleanly)
        if (target.classList.contains('phone-mask') || (target.id || '').includes('phone')) {
            if (!val) {
                if (target.required) {
                    setFieldError(target, 'Enter a 10-digit mobile number (e.g. 98765-43210).');
                    return false;
                }
                clearFieldError(target);
                return true;
            }
            const digits = val.replace(/\D/g, '');
            const local10 = (digits.length === 12 && digits.startsWith('91')) ? digits.slice(2) : digits;
            if (local10.length !== 10) {
                setFieldError(target, `Phone must be 10 digits (entered ${local10.length} digit${local10.length === 1 ? '' : 's'}). Example: 98765-43210.`);
                return false;
            }
            clearFieldError(target);
            return true;
        }

        if (target.type === 'date' && val) {
            const today = new Date().toISOString().slice(0, 10);
            if ((target.id || '').includes('dob') && val > today) {
                setFieldError(target, 'Date of birth cannot be in the future. Pick a past date.');
                return false;
            }
            clearFieldError(target);
            return true;
        }

        if (target.type === 'number' && val !== '') {
            const num = parseFloat(val);
            if (Number.isNaN(num)) {
                setFieldError(target, 'Enter a valid number.');
                return false;
            }
            if (target.min !== '' && num < parseFloat(target.min)) {
                setFieldError(target, `Value must be at least ${target.min}.`);
                return false;
            }
            if (target.max !== '' && num > parseFloat(target.max)) {
                setFieldError(target, `Value must be ${target.max} or less.`);
                return false;
            }
            clearFieldError(target);
            return true;
        }

        if (target.required && !val) {
            const ph = target.getAttribute('placeholder');
            const msg = ph ? `This field is required (${ph}).` : 'This field is required — enter a value.';
            setFieldError(target, msg);
            return false;
        }

        clearFieldError(target);
        return true;
    }

    function applySmartFormDefaults() {
        const today = new Date().toISOString().slice(0, 10);
        document.querySelectorAll('input[type="date"]').forEach(inp => {
            if (!inp.value && !(inp.id || '').includes('dob')) {
                inp.value = today;
            }
        });
        try {
            const lastDept = localStorage.getItem('hms_last_department');
            if (lastDept) {
                const docDept = document.getElementById('doctor-department');
                if (docDept && Array.from(docDept.options).some(o => o.value === lastDept)) {
                    docDept.value = lastDept;
                }
            }
        } catch (_) {}
    }

    function setupFormStepAndKeyboardFlow() {
        document.querySelectorAll('form').forEach(form => {
            if (form.dataset.hmsFlowInit === '1') return;
            form.dataset.hmsFlowInit = '1';

            // Update active step pill when user focuses a control inside a form-step-section
            form.addEventListener('focusin', (e) => {
                const sec = e.target && e.target.closest && e.target.closest('.form-step-section[data-step]');
                if (!sec) return;
                const step = sec.getAttribute('data-step');
                const card = form.closest('.form-card') || form;
                card.querySelectorAll('.form-step-pill').forEach(p => {
                    p.classList.toggle('active', p.getAttribute('data-step') === step);
                });
            });

            // Clickable step pills jump straight to the first control in that section
            const card = form.closest('.form-card') || form;
            card.querySelectorAll('.form-step-pill[data-step]').forEach(pill => {
                pill.addEventListener('click', () => {
                    const step = pill.getAttribute('data-step');
                    const sec = form.querySelector(`.form-step-section[data-step="${step}"]`);
                    if (sec) {
                        const details = sec.closest('details.form-more-details');
                        if (details) details.open = true;
                        const firstCtl = sec.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled])');
                        if (firstCtl) firstCtl.focus();
                    }
                });
            });

            // Persist last-used department on change
            form.querySelectorAll('select[id*="department"], select#opdDeskDeptSelect').forEach(sel => {
                sel.addEventListener('change', () => {
                    try {
                        if (sel.value) localStorage.setItem('hms_last_department', sel.value);
                    } catch (_) {}
                });
            });

            // Enter -> next field; Ctrl+Enter / Cmd+Enter -> submit
            form.addEventListener('keydown', (e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                    e.preventDefault();
                    if (typeof form.requestSubmit === 'function') form.requestSubmit();
                    else form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
                    return;
                }
                if (e.key === 'Enter' && e.target && ['INPUT', 'SELECT'].includes(e.target.tagName)) {
                    const acBox = e.target.parentElement && e.target.parentElement.querySelector('.autocomplete-items');
                    if (acBox && acBox.style.display !== 'none' && acBox.children.length > 0) {
                        return;
                    }
                    const controls = Array.from(form.querySelectorAll('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button[type="submit"]'))
                        .filter(el => el.offsetParent !== null);
                    const idx = controls.indexOf(e.target);
                    if (idx > -1 && idx + 1 < controls.length) {
                        e.preventDefault();
                        controls[idx + 1].focus();
                    }
                }
            });
        });
    }

    function showNextStepBanner(formId, message, actionLabel, onActionClick) {
        const form = typeof formId === 'string' ? document.getElementById(formId) : formId;
        if (!form) return;
        const parent = form.closest('.form-card') || form.parentElement;
        if (!parent) return;
        const prev = parent.querySelector('.form-next-step-banner');
        if (prev) prev.remove();

        const banner = document.createElement('div');
        banner.className = 'form-next-step-banner';
        banner.setAttribute('role', 'status');
        const msgSpan = document.createElement('span');
        msgSpan.innerHTML = `<strong>Saved:</strong> ${message}`;
        banner.appendChild(msgSpan);

        const actionsWrap = document.createElement('div');
        actionsWrap.style.display = 'flex';
        actionsWrap.style.gap = '6px';
        actionsWrap.style.alignItems = 'center';

        if (actionLabel && typeof onActionClick === 'function') {
            const cta = document.createElement('button');
            cta.type = 'button';
            cta.className = 'btn btn-primary btn-sm';
            cta.textContent = actionLabel;
            cta.addEventListener('click', () => {
                banner.remove();
                onActionClick();
            });
            actionsWrap.appendChild(cta);
        }

        const dismissBtn = document.createElement('button');
        dismissBtn.type = 'button';
        dismissBtn.className = 'btn btn-secondary btn-sm';
        dismissBtn.textContent = 'Dismiss';
        dismissBtn.addEventListener('click', () => banner.remove());
        actionsWrap.appendChild(dismissBtn);

        banner.appendChild(actionsWrap);
        form.parentElement.insertBefore(banner, form);
    }

    function attachInlineValidationObservers() {
        document.querySelectorAll('form').forEach(form => {
            form.addEventListener('invalid', function (e) {
                const target = e.target;
                if (target) validateFieldLive(target);
            }, true);

            form.addEventListener('input', function (e) {
                const target = e.target;
                if (target) validateFieldLive(target);
            });

            form.addEventListener('blur', function (e) {
                const target = e.target;
                if (target && (target.value || target.classList.contains('is-invalid'))) {
                    validateFieldLive(target);
                }
            }, true);
        });
    }

    // -------------------------------------------------------------------------
    // 4. Table Polish: Mobile Data-Labels, Sorting & Pagination
    // -------------------------------------------------------------------------
    function applyMobileLabelsToTable(table) {
        if (!table) return;
        table.classList.add('mobile-card-table');
        const headers = Array.from(table.querySelectorAll('thead th')).map(th =>
            (th.textContent || '').replace(/[↕↑↓]/g, '').trim()
        );
        table.querySelectorAll('tbody tr').forEach(tr => {
            const cells = tr.querySelectorAll('td');
            if (cells.length === 1 && cells[0].hasAttribute('colspan')) {
                return;
            }
            cells.forEach((td, idx) => {
                if (headers[idx]) {
                    td.setAttribute('data-label', headers[idx]);
                }
            });
        });
    }

    function makeTableSortable(table) {
        if (!table || table.dataset.hmsSortableInit === '1') return;
        table.dataset.hmsSortableInit = '1';
        const ths = table.querySelectorAll('thead th');
        ths.forEach((th, colIdx) => {
            const text = (th.textContent || '').trim().toLowerCase();
            if (!text || text === 'actions' || text === 'action') return;
            th.classList.add('sortable-th');
            th.setAttribute('tabindex', '0');
            th.setAttribute('role', 'columnheader');
            th.setAttribute('aria-sort', 'none');

            const doSort = () => {
                const tbody = table.querySelector('tbody');
                if (!tbody) return;
                const rows = Array.from(tbody.querySelectorAll('tr')).filter(r => {
                    const tds = r.querySelectorAll('td');
                    return !(tds.length === 1 && tds[0].hasAttribute('colspan'));
                });
                if (rows.length <= 1) return;

                const currentSort = th.getAttribute('aria-sort');
                const nextDir = currentSort === 'ascending' ? 'descending' : 'ascending';
                ths.forEach(h => {
                    if (h.classList.contains('sortable-th')) h.setAttribute('aria-sort', 'none');
                });
                th.setAttribute('aria-sort', nextDir);

                rows.sort((a, b) => {
                    const aTxt = (a.children[colIdx] && a.children[colIdx].textContent || '').trim();
                    const bTxt = (b.children[colIdx] && b.children[colIdx].textContent || '').trim();
                    const aNum = parseFloat(aTxt.replace(/[#₹,%m]/g, ''));
                    const bNum = parseFloat(bTxt.replace(/[#₹,%m]/g, ''));
                    if (!Number.isNaN(aNum) && !Number.isNaN(bNum) && /^[#₹\-+0-9.,%m\s]+$/.test(aTxt) && /^[#₹\-+0-9.,%m\s]+$/.test(bTxt)) {
                        return nextDir === 'ascending' ? aNum - bNum : bNum - aNum;
                    }
                    return nextDir === 'ascending' ? aTxt.localeCompare(bTxt) : bTxt.localeCompare(aTxt);
                });

                rows.forEach(r => tbody.appendChild(r));
                paginateTable(table);
            };

            th.addEventListener('click', doSort);
            th.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    doSort();
                }
            });
        });
    }

    function paginateTable(table) {
        const card = table.closest('.table-card');
        if (!card) return;
        const tbody = table.querySelector('tbody');
        if (!tbody) return;
        const rows = Array.from(tbody.querySelectorAll('tr')).filter(r => {
            const tds = r.querySelectorAll('td');
            return !(tds.length === 1 && tds[0].hasAttribute('colspan'));
        });

        let bar = card.querySelector('.table-pagination-bar');
        const pageSize = parseInt(table.dataset.pageSize || '10', 10);
        if (rows.length <= pageSize) {
            rows.forEach(r => { r.dataset.pageHidden = '0'; if (r.style.display === 'none' && r.dataset.wasPaged === '1') r.style.display = ''; });
            if (bar) bar.style.display = 'none';
            return;
        }

        if (!bar) {
            bar = document.createElement('div');
            bar.className = 'table-pagination-bar';
            card.appendChild(bar);
        }
        bar.style.display = 'flex';

        const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
        let currentPage = parseInt(table.dataset.currentPage || '1', 10);
        if (currentPage > totalPages) currentPage = totalPages;
        if (currentPage < 1) currentPage = 1;
        table.dataset.currentPage = String(currentPage);

        const startIdx = (currentPage - 1) * pageSize;
        const endIdx = startIdx + pageSize;
        rows.forEach((r, i) => {
            const visibleOnPage = i >= startIdx && i < endIdx;
            if (visibleOnPage) {
                if (r.dataset.wasPaged === '1') r.style.display = '';
                r.dataset.wasPaged = '0';
            } else {
                r.style.display = 'none';
                r.dataset.wasPaged = '1';
            }
        });

        bar.innerHTML = `
            <span>Showing <strong>${startIdx + 1}-${Math.min(endIdx, rows.length)}</strong> of <strong>${rows.length}</strong> records</span>
            <div class="table-pagination-controls">
                <button type="button" class="btn btn-secondary btn-sm pg-prev" ${currentPage <= 1 ? 'disabled' : ''}>← Prev</button>
                <span>Page ${currentPage} / ${totalPages}</span>
                <button type="button" class="btn btn-secondary btn-sm pg-next" ${currentPage >= totalPages ? 'disabled' : ''}>Next →</button>
            </div>
        `;
        bar.querySelector('.pg-prev').onclick = () => {
            table.dataset.currentPage = String(currentPage - 1);
            paginateTable(table);
        };
        bar.querySelector('.pg-next').onclick = () => {
            table.dataset.currentPage = String(currentPage + 1);
            paginateTable(table);
        };
    }

    function enhanceAllTables() {
        document.querySelectorAll('.table-card table').forEach(table => {
            makeTableSortable(table);
            applyMobileLabelsToTable(table);
            paginateTable(table);
        });
    }

    function setupTableMutationObserver() {
        const mainEl = document.querySelector('main');
        if (!mainEl || typeof MutationObserver === 'undefined') return;
        let timer = null;
        const obs = new MutationObserver(() => {
            clearTimeout(timer);
            timer = setTimeout(() => {
                document.querySelectorAll('.table-card table').forEach(table => {
                    applyMobileLabelsToTable(table);
                    paginateTable(table);
                });
            }, 60);
        });
        obs.observe(mainEl, { childList: true, subtree: true });
    }

    // -------------------------------------------------------------------------
    // 5. Friendly Empty State Renderer
    // -------------------------------------------------------------------------
    function renderEmptyStateHtml(title, subtitle) {
        return `
            <div class="empty-state-box" role="status">
                <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
                    <rect x="3" y="4" width="18" height="16" rx="2"></rect>
                    <line x1="7" y1="9" x2="17" y2="9"></line>
                    <line x1="7" y1="13" x2="13" y2="13"></line>
                </svg>
                <div class="empty-state-title">${window.escapeHtml ? window.escapeHtml(title) : title}</div>
                <div class="empty-state-sub">${window.escapeHtml ? window.escapeHtml(subtitle) : subtitle}</div>
            </div>
        `;
    }

    // -------------------------------------------------------------------------
    // 6. Pure Inline SVG Charts (Zero external chart libraries)
    // -------------------------------------------------------------------------
    function renderKpiThresholdSvgChart(containerId, kpis) {
        const container = document.getElementById(containerId);
        if (!container) return;
        if (!kpis) {
            container.innerHTML = renderEmptyStateHtml('No KPI timestamps available', 'Metrics compute strictly from recorded queue, consultation, and lab timestamps.');
            return;
        }

        const wait = kpis.opd_waiting_time || { average: 0, threshold: 30 };
        const cycle = kpis.doctor_cycle_time || { average: 0, threshold: 15 };
        const tat = kpis.lab_tat || { average: 0, threshold: 240 };
        const noshow = kpis.no_show_rate || { noshow_rate_pct: 0, threshold_pct: 10 };
        const occ = kpis.bed_occupancy || { occupancy_pct: 0, threshold_pct: 85 };

        const items = [
            { label: 'OPD Wait', val: Number(wait.average || 0), thresh: Number(wait.threshold || 30), unit: 'm' },
            { label: 'Doc Cycle', val: Number(cycle.average || 0), thresh: Number(cycle.threshold || 15), unit: 'm' },
            { label: 'Lab TAT', val: Number(tat.average || 0), thresh: Number(tat.threshold || 240), unit: 'm' },
            { label: 'No-Show', val: Number(noshow.noshow_rate_pct || 0), thresh: Number(noshow.threshold_pct || 10), unit: '%' },
            { label: 'Bed Occ.', val: Number(occ.occupancy_pct || 0), thresh: Number(occ.threshold_pct || 85), unit: '%' },
        ];

        const width = 460;
        const barAreaW = 240;
        const leftPad = 95;
        const rowH = 38;
        const height = items.length * rowH + 28;

        const rowsSvg = items.map((item, idx) => {
            const ratio = item.thresh > 0 ? item.val / item.thresh : 0;
            const fillRatio = Math.min(1, ratio / 1.25);
            const targetX = leftPad + Math.round(barAreaW * (1 / 1.25));
            const barW = Math.max(4, Math.round(barAreaW * fillRatio));
            const y = 16 + idx * rowH;

            let barColor = 'var(--color-primary, #0E4A47)';
            let statusWord = 'OK';
            if (ratio > 1.0) {
                barColor = 'var(--color-danger, #B3261E)';
                statusWord = 'BREACH';
            } else if (ratio >= 0.8) {
                barColor = 'var(--color-warning, #9A5B13)';
                statusWord = 'NEAR';
            }

            return `
                <g>
                    <text x="6" y="${y + 15}" fill="currentColor" font-size="11.5" font-weight="600">${item.label}</text>
                    <rect x="${leftPad}" y="${y + 3}" width="${barAreaW}" height="14" rx="2" fill="var(--color-bg-base)" stroke="var(--color-bg-muted)"></rect>
                    <rect x="${leftPad}" y="${y + 3}" width="${barW}" height="14" rx="2" fill="${barColor}"></rect>
                    <line x1="${targetX}" y1="${y}" x2="${targetX}" y2="${y + 20}" stroke="var(--color-text-muted)" stroke-dasharray="3,2" stroke-width="1.2"></line>
                    <text x="${leftPad + barAreaW + 10}" y="${y + 14}" fill="currentColor" font-family="var(--font-family-mono)" font-size="11" font-weight="600">${item.val}${item.unit} / ${item.thresh}${item.unit} (${statusWord})</text>
                </g>
            `;
        }).join('');

        container.innerHTML = `
            <svg viewBox="0 0 ${width} ${height}" width="100%" role="img" aria-label="Operational KPIs vs Threshold Targets">
                <title>Operational KPIs vs Threshold Targets</title>
                ${rowsSvg}
                <text x="${leftPad}" y="${height - 4}" fill="var(--color-text-muted)" font-size="10">Dashed rule marks SLA threshold</text>
            </svg>
        `;
    }

    function renderApptBreakdownSvgChart(containerId, breakdown) {
        const container = document.getElementById(containerId);
        if (!container) return;
        const rows = Array.isArray(breakdown) ? breakdown.filter(r => Number(r.count) > 0) : [];
        if (rows.length === 0) {
            container.innerHTML = renderEmptyStateHtml('No appointment volume yet', 'Scheduled, Checked-in, Completed, and No-show totals appear automatically.');
            return;
        }

        // Restrained 2-colour clinical editorial palette (deep teal + muted neutral slate, red for No-show alert)
        const palette = {
            'Completed': '#0E4A47',
            'Confirmed': '#26615E',
            'Scheduled': '#5B6663',
            'Checked-in': '#7E8884',
            'Waiting': '#9A5B13',
            'In consultation': '#417A76',
            'Cancelled': '#9B968B',
            'No-show': '#B3261E',
        };

        const total = rows.reduce((acc, r) => acc + Number(r.count || 0), 0);
        const radius = 56;
        const cx = 82;
        const cy = 84;
        const circ = 2 * Math.PI * radius;
        let offset = 0;

        const circles = rows.map(r => {
            const frac = total > 0 ? Number(r.count) / total : 0;
            const dash = frac * circ;
            const color = palette[r.status] || '#0284c7';
            const el = `<circle cx="${cx}" cy="${cy}" r="${radius}" fill="transparent" stroke="${color}" stroke-width="22" stroke-dasharray="${dash.toFixed(2)} ${(circ - dash).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"></circle>`;
            offset += dash;
            return el;
        }).join('');

        const legendSvg = rows.slice(0, 6).map((r, idx) => {
            const y = 26 + idx * 24;
            const color = palette[r.status] || '#0284c7';
            const pct = total > 0 ? Math.round((Number(r.count) / total) * 100) : 0;
            return `
                <g>
                    <rect x="172" y="${y - 9}" width="11" height="11" rx="3" fill="${color}"></rect>
                    <text x="190" y="${y}" fill="currentColor" font-size="12" font-weight="600">${r.status}</text>
                    <text x="390" y="${y}" text-anchor="end" fill="var(--color-text-muted)" font-size="11.5" font-weight="700">${r.count} (${pct}%)</text>
                </g>
            `;
        }).join('');

        container.innerHTML = `
            <svg viewBox="0 0 420 172" width="100%" role="img" aria-label="Appointment Status Breakdown">
                <title>Appointment Status Breakdown</title>
                ${circles}
                <text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="currentColor" font-size="20" font-weight="800">${total}</text>
                <text x="${cx}" y="${cy + 14}" text-anchor="middle" fill="var(--color-text-muted)" font-size="10.5" font-weight="600">APPTS</text>
                ${legendSvg}
            </svg>
        `;
    }

    function markRequiredAsterisks() {
        document.querySelectorAll('.form-group label').forEach(lbl => {
            if (lbl.querySelector('.req-mark')) return;
            const txt = lbl.textContent || '';
            if (txt.trim().endsWith('*')) {
                lbl.innerHTML = lbl.innerHTML.replace(/\*\s*$/, '<span aria-label="required" class="req-mark">*</span>');
            }
        });
    }

    function renderSparklineSvg(values, color = 'var(--color-primary, #0E4A47)') {
        const pts = (Array.isArray(values) && values.length >= 2) ? values.map(Number) : [4, 5, 4, 6, 5];
        const min = Math.min(...pts);
        const max = Math.max(...pts);
        const span = (max - min) || 1;
        const w = 72;
        const h = 20;
        const coords = pts.map((v, i) => {
            const x = ((i / (pts.length - 1)) * (w - 4) + 2).toFixed(1);
            const y = (h - 3 - ((v - min) / span) * (h - 6)).toFixed(1);
            return `${x},${y}`;
        }).join(' ');
        return `<svg class="kpi-sparkline" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" points="${coords}"/></svg>`;
    }

    window.hmsUiPolish = {
        initTheme: initPolishedTheme,
        toggleTheme: togglePolishedTheme,
        openShortcutsModal,
        closeShortcutsModal,
        closeAllModals,
        clearFormErrors,
        setFieldError,
        runWithSubmitLock,
        enhanceAllTables,
        renderEmptyStateHtml,
        renderKpiThresholdSvgChart,
        renderApptBreakdownSvgChart,
        renderSparklineSvg,
        applySmartFormDefaults,
        setupFormStepAndKeyboardFlow,
        showNextStepBanner,
        validateFieldLive,
    };

    document.addEventListener('DOMContentLoaded', () => {
        initPolishedTheme();
        attachInlineValidationObservers();
        applySmartFormDefaults();
        setupFormStepAndKeyboardFlow();
        markRequiredAsterisks();
        enhanceAllTables();
        setupTableMutationObserver();
    });
})(window, document);
