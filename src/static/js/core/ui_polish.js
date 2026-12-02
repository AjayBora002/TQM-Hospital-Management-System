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
        ['confirmModal', 'globalSearchModal', 'shortcutsModal', 'changePasswordModal', 'loginModal', 'dischargeModal', 'labResultEntryModal']
            .forEach(id => {
                const el = document.getElementById(id);
                if (el) el.classList.remove('show', 'open');
            });
        const cmd = document.getElementById('cmdPaletteOverlay');
        if (cmd) cmd.classList.remove('active');
        const printCont = document.getElementById('printModalContainer');
        if (printCont) printCont.classList.remove('open');
        if (typeof window.hmsCloseDetailDrawer === 'function') window.hmsCloseDetailDrawer();
        if (typeof window.hmsClosePageHelp === 'function') window.hmsClosePageHelp();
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
        document.querySelectorAll('form input[type="date"]').forEach(inp => {
            if (!inp.value && !(inp.id || '').includes('dob') && !inp.classList.contains('table-filter-date')) {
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
    function _getDataRows(tbody) {
        if (!tbody) return [];
        return Array.from(tbody.querySelectorAll('tr')).filter(r => {
            if (r.classList.contains('hms-filter-empty-row')) return false;
            const tds = r.querySelectorAll('td');
            return !(tds.length === 1 && tds[0].hasAttribute('colspan'));
        });
    }

    function _getColKey(table) {
        const tbody = table.querySelector('tbody');
        const id = (tbody && tbody.id) || table.id || 'tbl';
        return `hms_cols_${id}`;
    }

    function _syncTableColumnVisibility(table, visibleMap) {
        const ths = Array.from(table.querySelectorAll('thead th:not(.col-bulk)'));
        ths.forEach((th, idx) => {
            const show = visibleMap[idx] !== false;
            th.classList.toggle('col-hidden', !show);
        });
        table.querySelectorAll('tbody tr').forEach(tr => {
            if (tr.classList.contains('hms-filter-empty-row')) return;
            const tds = Array.from(tr.querySelectorAll('td:not(.col-bulk)'));
            if (tds.length === 1 && tds[0].hasAttribute('colspan')) return;
            tds.forEach((td, idx) => {
                const show = visibleMap[idx] !== false;
                td.classList.toggle('col-hidden', !show);
            });
        });
    }

    function _buildDefaultColMap(table) {
        const ths = Array.from(table.querySelectorAll('thead th:not(.col-bulk)'));
        const total = ths.length;
        const map = {};
        if (total <= 6) {
            ths.forEach((_, idx) => { map[idx] = true; });
            return map;
        }
        try {
            const saved = localStorage.getItem(_getColKey(table));
            if (saved) {
                const parsed = JSON.parse(saved);
                if (parsed && typeof parsed === 'object') return parsed;
            }
        } catch (_) {}
        ths.forEach((_, idx) => {
            map[idx] = (idx < 5 || idx === total - 1);
        });
        return map;
    }

    function _refreshFilterBarOptionsAndCounts(table) {
        const card = table.closest('.table-card');
        if (!card) return;
        const bar = card.querySelector('.table-filter-bar');
        const tbody = table.querySelector('tbody');
        if (!bar || !tbody) return;
        const rows = _getDataRows(tbody);

        // Refresh Status dropdown choices
        const statusSel = bar.querySelector('.table-filter-select');
        if (statusSel) {
            const cur = statusSel.value;
            const statuses = new Set();
            rows.forEach(r => {
                const badge = r.querySelector('.badge');
                const st = r.getAttribute('data-status') || (badge ? badge.textContent.trim() : '');
                if (st && st.length <= 28) statuses.add(st);
            });
            const opts = ['<option value="">All statuses</option>'].concat(
                Array.from(statuses).map(s => `<option value="${s.replace(/"/g, '&quot;')}">${s}</option>`)
            );
            statusSel.innerHTML = opts.join('');
            if (cur && Array.from(statuses).includes(cur)) statusSel.value = cur;
        }

        // Apply active filters
        const searchVal = (bar.querySelector('.hms-bar-search')?.value || '').trim().toLowerCase();
        const statusVal = (statusSel?.value || '').trim().toLowerCase();
        const dateVal = (bar.querySelector('.table-filter-date')?.value || '').trim();

        let matchedCount = 0;
        rows.forEach(r => {
            const txt = (r.textContent || '').toLowerCase();
            const rStatus = (r.getAttribute('data-status') || r.querySelector('.badge')?.textContent || '').trim().toLowerCase();
            const rDate = r.getAttribute('data-date') || '';
            const okSearch = !searchVal || txt.includes(searchVal);
            const okStatus = !statusVal || rStatus === statusVal || txt.includes(statusVal);
            const okDate = !dateVal || rDate === dateVal || txt.includes(dateVal);
            const visible = okSearch && okStatus && okDate;
            r.dataset.filterHidden = visible ? '0' : '1';
            if (!visible) {
                r.style.display = 'none';
            } else {
                if (r.dataset.wasPaged !== '1') r.style.display = '';
                matchedCount += 1;
            }
        });

        // Empty-filter friendly state
        const existingEmpty = tbody.querySelector('.hms-filter-empty-row');
        if (rows.length > 0 && matchedCount === 0) {
            if (!existingEmpty) {
                const colSpan = table.querySelectorAll('thead th').length || 6;
                const tr = document.createElement('tr');
                tr.className = 'hms-filter-empty-row';
                tr.innerHTML = `<td colspan="${colSpan}">${renderEmptyStateHtml('No matching records', 'Try widening your search, changing status, or clearing filters.', 'Clear filters', '')}</td>`;
                const btn = tr.querySelector('.empty-state-cta');
                if (btn) btn.addEventListener('click', () => {
                    bar.querySelector('.hms-clear-filters-btn')?.click();
                });
                tbody.appendChild(tr);
            }
        } else if (existingEmpty) {
            existingEmpty.remove();
        }

        const countEl = bar.querySelector('.filter-result-count');
        if (countEl) {
            countEl.textContent = rows.length === matchedCount
                ? `${rows.length} ${rows.length === 1 ? 'record' : 'records'}`
                : `Showing ${matchedCount} of ${rows.length}`;
        }
    }

    function ensureStickyFilterBar(table) {
        if (!table || table.dataset.hmsFilterInit === '1') return;
        const tbody = table.querySelector('tbody');
        const tbodyId = (tbody && tbody.id) || '';
        if (['dashboard-audit-body', 'backupsTableBody'].includes(tbodyId)) return;
        if (table.closest('#roleDashboardContainer') || table.closest('.chart-card')) return;
        const card = table.closest('.table-card');
        if (!card) return;
        const ths = Array.from(table.querySelectorAll('thead th:not(.col-bulk)'));
        if (ths.length < 4) return;
        table.dataset.hmsFilterInit = '1';

        const bar = document.createElement('div');
        bar.className = 'table-filter-bar';

        const existingSearch = card.querySelector('.table-header .search-input');
        const searchInp = document.createElement('input');
        searchInp.type = 'text';
        searchInp.className = 'search-input hms-bar-search';
        searchInp.placeholder = (existingSearch && existingSearch.placeholder) || 'Filter rows...';
        searchInp.setAttribute('aria-label', searchInp.placeholder);
        searchInp.addEventListener('input', () => {
            if (existingSearch && existingSearch.value !== searchInp.value) {
                existingSearch.value = searchInp.value;
            }
            table.dataset.currentPage = '1';
            _refreshFilterBarOptionsAndCounts(table);
            paginateTable(table);
        });
        if (existingSearch) {
            existingSearch.addEventListener('input', () => {
                searchInp.value = existingSearch.value;
                table.dataset.currentPage = '1';
                _refreshFilterBarOptionsAndCounts(table);
                paginateTable(table);
            });
        }

        const statusSel = document.createElement('select');
        statusSel.className = 'table-filter-select';
        statusSel.setAttribute('aria-label', 'Filter by status');
        statusSel.innerHTML = '<option value="">All statuses</option>';
        statusSel.addEventListener('change', () => {
            table.dataset.currentPage = '1';
            _refreshFilterBarOptionsAndCounts(table);
            paginateTable(table);
        });

        const dateInp = document.createElement('input');
        dateInp.type = 'date';
        dateInp.className = 'table-filter-date';
        dateInp.setAttribute('aria-label', 'Filter by date');
        dateInp.addEventListener('change', () => {
            table.dataset.currentPage = '1';
            _refreshFilterBarOptionsAndCounts(table);
            paginateTable(table);
        });

        const clearBtn = document.createElement('button');
        clearBtn.type = 'button';
        clearBtn.className = 'btn btn-secondary btn-sm hms-clear-filters-btn';
        clearBtn.textContent = 'Clear filters';
        clearBtn.addEventListener('click', () => {
            searchInp.value = '';
            if (existingSearch) {
                existingSearch.value = '';
                existingSearch.dispatchEvent(new Event('input', { bubbles: true }));
            }
            statusSel.value = '';
            dateInp.value = '';
            table.dataset.currentPage = '1';
            _refreshFilterBarOptionsAndCounts(table);
            paginateTable(table);
        });

        // Columns toggle menu
        const colWrap = document.createElement('div');
        colWrap.className = 'columns-menu-wrap';
        const colBtn = document.createElement('button');
        colBtn.type = 'button';
        colBtn.className = 'btn btn-secondary btn-sm';
        colBtn.textContent = 'Columns';
        const colDd = document.createElement('div');
        colDd.className = 'columns-dropdown';
        const colMap = _buildDefaultColMap(table);
        ths.forEach((th, idx) => {
            const labelTxt = (th.textContent || '').replace(/[↕↑↓]/g, '').trim() || `Col ${idx + 1}`;
            const opt = document.createElement('label');
            opt.className = 'columns-option';
            const cb = document.createElement('input');
            cb.type = 'checkbox';
            cb.checked = colMap[idx] !== false;
            cb.addEventListener('change', () => {
                colMap[idx] = cb.checked;
                try { localStorage.setItem(_getColKey(table), JSON.stringify(colMap)); } catch (_) {}
                _syncTableColumnVisibility(table, colMap);
            });
            opt.appendChild(cb);
            opt.appendChild(document.createTextNode(labelTxt));
            colDd.appendChild(opt);
        });
        colBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            document.querySelectorAll('.columns-dropdown.open').forEach(d => { if (d !== colDd) d.classList.remove('open'); });
            colDd.classList.toggle('open');
        });
        colWrap.appendChild(colBtn);
        colWrap.appendChild(colDd);

        const countSpan = document.createElement('span');
        countSpan.className = 'filter-result-count';
        countSpan.textContent = '0 records';

        bar.appendChild(searchInp);
        bar.appendChild(statusSel);
        bar.appendChild(dateInp);
        bar.appendChild(clearBtn);
        if (ths.length > 6) bar.appendChild(colWrap);
        bar.appendChild(countSpan);

        const headerEl = card.querySelector('.table-header');
        if (headerEl && headerEl.nextSibling) {
            card.insertBefore(bar, headerEl.nextSibling);
        } else {
            card.insertBefore(bar, card.firstChild);
        }

        _syncTableColumnVisibility(table, colMap);
    }

    function ensureBulkActions(table) {
        const tbody = table.querySelector('tbody');
        const tbodyId = (tbody && tbody.id) || '';
        if (!['appts-table-body', 'bills-table-body', 'labTableBody'].includes(tbodyId)) return;
        const card = table.closest('.table-card');
        if (!card) return;

        // Add header checkbox once
        const headRow = table.querySelector('thead tr');
        if (headRow && !headRow.querySelector('th.col-bulk')) {
            const th = document.createElement('th');
            th.className = 'col-bulk';
            th.style.width = '34px';
            const selectAll = document.createElement('input');
            selectAll.type = 'checkbox';
            selectAll.setAttribute('aria-label', 'Select all visible rows');
            selectAll.addEventListener('change', () => {
                _getDataRows(tbody).forEach(r => {
                    if (r.style.display === 'none') return;
                    const cb = r.querySelector('.hms-row-cb');
                    if (cb) cb.checked = selectAll.checked;
                });
                _updateBulkBar(card, tbody);
            });
            th.appendChild(selectAll);
            headRow.insertBefore(th, headRow.firstChild);
        }

        // Ensure bulk bar exists
        if (!card.querySelector('.bulk-action-bar')) {
            const bar = document.createElement('div');
            bar.className = 'bulk-action-bar';
            const label = document.createElement('span');
            label.className = 'bulk-count-label';
            const btns = document.createElement('div');
            btns.style.display = 'flex';
            btns.style.gap = '8px';

            const actionBtn = document.createElement('button');
            actionBtn.type = 'button';
            actionBtn.className = 'btn btn-primary btn-sm hms-bulk-exec-btn';
            actionBtn.textContent = tbodyId === 'bills-table-body' ? 'Mark selected paid'
                : tbodyId === 'appts-table-body' ? 'Cancel selected' : 'Verify / Clear';
            actionBtn.addEventListener('click', () => _runBulkAction(tbodyId, card, tbody));

            const clearSel = document.createElement('button');
            clearSel.type = 'button';
            clearSel.className = 'btn btn-secondary btn-sm';
            clearSel.textContent = 'Deselect';
            clearSel.addEventListener('click', () => {
                tbody.querySelectorAll('.hms-row-cb').forEach(c => { c.checked = false; });
                const sa = headRow && headRow.querySelector('.col-bulk input');
                if (sa) sa.checked = false;
                _updateBulkBar(card, tbody);
            });

            btns.appendChild(actionBtn);
            btns.appendChild(clearSel);
            bar.appendChild(label);
            bar.appendChild(btns);
            const tableResp = card.querySelector('.table-responsive');
            if (tableResp) card.insertBefore(bar, tableResp);
        }

        // Inject checkbox per data row
        _getDataRows(tbody).forEach(r => {
            if (!r.querySelector('td.col-bulk')) {
                const td = document.createElement('td');
                td.className = 'col-bulk';
                const cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.className = 'hms-row-cb';
                cb.setAttribute('aria-label', 'Select row');
                cb.addEventListener('click', e => e.stopPropagation());
                cb.addEventListener('change', () => _updateBulkBar(card, tbody));
                td.appendChild(cb);
                r.insertBefore(td, r.firstChild);
            }
        });
        _updateBulkBar(card, tbody);
    }

    function _updateBulkBar(card, tbody) {
        const bar = card.querySelector('.bulk-action-bar');
        if (!bar) return;
        const checked = Array.from(tbody.querySelectorAll('.hms-row-cb:checked'));
        bar.classList.toggle('visible', checked.length > 0);
        const lbl = bar.querySelector('.bulk-count-label');
        if (lbl) lbl.textContent = `${checked.length} row${checked.length === 1 ? '' : 's'} selected`;
    }

    function _runBulkAction(tbodyId, card, tbody) {
        const checkedRows = Array.from(tbody.querySelectorAll('.hms-row-cb:checked')).map(cb => cb.closest('tr')).filter(Boolean);
        if (!checkedRows.length) return;
        const names = checkedRows.slice(0, 3).map(r => r.getAttribute('data-record-name') || ('#' + r.getAttribute('data-record-id'))).join(', ');
        const suffix = checkedRows.length > 3 ? ` +${checkedRows.length - 3} more` : '';
        const actionDesc = tbodyId === 'bills-table-body' ? `Mark ${checkedRows.length} bill(s) as Paid (${names}${suffix})?`
            : tbodyId === 'appts-table-body' ? `Cancel ${checkedRows.length} selected appointment(s) (${names}${suffix})?`
            : `Process ${checkedRows.length} selected lab order(s) (${names}${suffix})?`;

        if (typeof window.openConfirmModal !== 'function') return;
        window.openConfirmModal('Confirm Bulk Action', actionDesc, async () => {
            for (const row of checkedRows) {
                const id = row.getAttribute('data-record-id');
                if (!id) continue;
                if (tbodyId === 'bills-table-body') {
                    await fetch(`/api/bills/${id}/status`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ payment_status: 'Paid' }) });
                } else if (tbodyId === 'appts-table-body') {
                    await fetch(`/api/appointments/${id}/status`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: 'Cancelled', reason: 'Bulk cancellation' }) });
                } else if (tbodyId === 'labTableBody') {
                    await fetch(`/api/lab-tests/${id}/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
                }
            }
            if (typeof window.showToast === 'function') window.showToast(`Updated ${checkedRows.length} selected records.`);
            if (tbodyId === 'bills-table-body' && typeof window.loadBills === 'function') window.loadBills();
            if (tbodyId === 'appts-table-body' && typeof window.loadAppointments === 'function') window.loadAppointments();
            if (tbodyId === 'labTableBody' && typeof window.hmsLoadLab === 'function') window.hmsLoadLab();
        });
    }

    function openDetailDrawerForRow(table, row) {
        const drawer = document.getElementById('recordDetailDrawer');
        const overlay = document.getElementById('detailDrawerOverlay');
        if (!drawer || !overlay) return;

        const headers = Array.from(table.querySelectorAll('thead th:not(.col-bulk)')).map(th =>
            (th.textContent || '').replace(/[↕↑↓]/g, '').trim()
        );
        const cells = Array.from(row.querySelectorAll('td:not(.col-bulk)'));

        const titleEl = document.getElementById('drawerTitle');
        const subEl = document.getElementById('drawerSubtitle');
        const crumbEl = document.getElementById('drawerBreadcrumb');
        const bodyEl = document.getElementById('drawerBody');
        const footerEl = document.getElementById('drawerActions');

        const activeBc = document.getElementById('currentBreadcrumb')?.textContent?.trim() || 'Records';
        const recName = row.getAttribute('data-record-name') || (cells[1] ? cells[1].textContent.trim() : 'Record');
        const recId = row.getAttribute('data-record-id') || (cells[0] ? cells[0].textContent.trim() : '');

        if (titleEl) titleEl.textContent = recName;
        if (subEl) subEl.textContent = recId ? `Reference #${recId}` : `${activeBc} record summary`;
        if (crumbEl) crumbEl.textContent = `${activeBc} / Details`;

        if (typeof window.recordRecentItem === 'function' && recName) {
            window.recordRecentItem({
                type: row.getAttribute('data-record-type') || 'record',
                id: recId,
                label: recName,
                sub: activeBc,
                tab: window.currentTab || 'patients'
            });
        }

        if (bodyEl) {
            const rowsHtml = headers.map((h, i) => {
                if (!h || ['action', 'actions'].includes(h.toLowerCase())) return '';
                const valHtml = cells[i] ? cells[i].innerHTML : '-';
                return `<div class="detail-row"><dt>${window.escapeHtml ? window.escapeHtml(h) : h}</dt><dd>${valHtml}</dd></div>`;
            }).join('');
            bodyEl.innerHTML = `<dl class="detail-dl">${rowsHtml}</dl>`;
        }

        if (footerEl) {
            footerEl.innerHTML = '';
            const lastCell = cells[cells.length - 1];
            if (lastCell) {
                const actionBtns = lastCell.querySelectorAll('button, a');
                actionBtns.forEach(srcBtn => {
                    const clone = srcBtn.cloneNode(true);
                    clone.addEventListener('click', (e) => {
                        e.preventDefault();
                        window.hmsCloseDetailDrawer();
                        srcBtn.click();
                    });
                    footerEl.appendChild(clone);
                });
            }
            const backBtn = document.createElement('button');
            backBtn.type = 'button';
            backBtn.className = 'btn btn-secondary btn-sm';
            backBtn.textContent = 'Back to list';
            backBtn.style.marginLeft = 'auto';
            backBtn.onclick = window.hmsCloseDetailDrawer;
            footerEl.appendChild(backBtn);
        }

        overlay.hidden = false;
        drawer.hidden = false;
        document.getElementById('drawerBackBtn')?.focus();
    }

    window.hmsCloseDetailDrawer = function () {
        const drawer = document.getElementById('recordDetailDrawer');
        const overlay = document.getElementById('detailDrawerOverlay');
        if (drawer) drawer.hidden = true;
        if (overlay) overlay.hidden = true;
    };

    function attachRowClickDrawer(table) {
        const tbody = table.querySelector('tbody');
        if (!tbody || tbody.dataset.hmsDrawerBound === '1') return;
        tbody.dataset.hmsDrawerBound = '1';
        tbody.addEventListener('click', (e) => {
            if (e.target.closest('button, a, input, select, label, .col-bulk')) return;
            const tr = e.target.closest('tr');
            if (!tr || tr.classList.contains('hms-filter-empty-row')) return;
            const tds = tr.querySelectorAll('td');
            if (tds.length === 1 && tds[0].hasAttribute('colspan')) return;
            openDetailDrawerForRow(table, tr);
        });
    }

    function makeTableSortable(table) {
        if (!table || table.dataset.hmsSortableInit === '1') return;
        table.dataset.hmsSortableInit = '1';
        const ths = table.querySelectorAll('thead th:not(.col-bulk)');
        ths.forEach((th) => {
            const text = (th.textContent || '').trim().toLowerCase();
            if (!text || text === 'actions' || text === 'action') return;
            th.classList.add('sortable-th');
            th.setAttribute('tabindex', '0');
            th.setAttribute('role', 'columnheader');
            th.setAttribute('aria-sort', 'none');

            const doSort = () => {
                const tbody = table.querySelector('tbody');
                if (!tbody) return;
                const rows = _getDataRows(tbody);
                if (rows.length <= 1) return;

                const colIdx = Array.from(th.parentElement.children).indexOf(th);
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

    function applyMobileLabelsToTable(table) {
        if (!table) return;
        table.classList.add('mobile-card-table');
        const headers = Array.from(table.querySelectorAll('thead th:not(.col-bulk)')).map(th =>
            (th.textContent || '').replace(/[↕↑↓]/g, '').trim()
        );
        table.querySelectorAll('tbody tr').forEach(tr => {
            if (tr.classList.contains('hms-filter-empty-row')) return;
            const cells = Array.from(tr.querySelectorAll('td:not(.col-bulk)'));
            if (cells.length === 1 && cells[0].hasAttribute('colspan')) {
                return;
            }
            tr.classList.add('hms-clickable-row');
            cells.forEach((td, idx) => {
                if (headers[idx]) {
                    td.setAttribute('data-label', headers[idx]);
                }
            });
        });
    }

    function paginateTable(table) {
        const card = table.closest('.table-card');
        if (!card) return;
        const tbody = table.querySelector('tbody');
        if (!tbody) return;
        const rows = _getDataRows(tbody).filter(r => r.dataset.filterHidden !== '1');

        let bar = card.querySelector('.table-pagination-bar');
        const pageSize = parseInt(table.dataset.pageSize || '10', 10);
        if (rows.length <= pageSize) {
            rows.forEach(r => { r.dataset.wasPaged = '0'; r.style.display = ''; });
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
                r.style.display = '';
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

    function enhanceSingleTable(table) {
        if (!table) return;
        makeTableSortable(table);
        ensureStickyFilterBar(table);
        ensureBulkActions(table);
        _syncTableColumnVisibility(table, _buildDefaultColMap(table));
        applyMobileLabelsToTable(table);
        attachRowClickDrawer(table);
        _refreshFilterBarOptionsAndCounts(table);
        paginateTable(table);
    }

    function enhanceAllTables() {
        document.querySelectorAll('.table-card table').forEach(enhanceSingleTable);
    }

    window.addEventListener('click', (e) => {
        if (!e.target.closest('.columns-menu-wrap')) {
            document.querySelectorAll('.columns-dropdown.open').forEach(d => d.classList.remove('open'));
        }
    });

    function setupTableMutationObserver() {
        const mainEl = document.querySelector('main');
        if (!mainEl || typeof MutationObserver === 'undefined') return;
        let timer = null;
        const obs = new MutationObserver(() => {
            clearTimeout(timer);
            timer = setTimeout(() => {
                obs.disconnect();
                try {
                    document.querySelectorAll('.table-card table').forEach(enhanceSingleTable);
                } finally {
                    obs.observe(mainEl, { childList: true, subtree: true });
                }
            }, 60);
        });
        obs.observe(mainEl, { childList: true, subtree: true });
    }

    // -------------------------------------------------------------------------
    // 5. Friendly Empty State Renderer
    // -------------------------------------------------------------------------
    function renderEmptyStateHtml(title, subtitle, ctaLabel = '', ctaOnClick = '') {
        const ctaBtn = ctaLabel
            ? `<button type="button" class="btn btn-primary btn-sm empty-state-cta" style="margin-top:8px;" ${ctaOnClick ? `onclick="${ctaOnClick}"` : ''}>${window.escapeHtml ? window.escapeHtml(ctaLabel) : ctaLabel}</button>`
            : '';
        return `
            <div class="empty-state-box" role="status">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
                    <rect x="3" y="4" width="18" height="16" rx="2"></rect>
                    <line x1="7" y1="9" x2="17" y2="9"></line>
                    <line x1="7" y1="13" x2="13" y2="13"></line>
                </svg>
                <div class="empty-state-title">${window.escapeHtml ? window.escapeHtml(title) : title}</div>
                <div class="empty-state-sub">${window.escapeHtml ? window.escapeHtml(subtitle) : subtitle}</div>
                ${ctaBtn}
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
