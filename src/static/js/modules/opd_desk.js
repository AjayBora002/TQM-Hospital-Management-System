/**
 * opd_desk.js -- Department OPD Token Desk UI Module
 * Handles department selection (scoped to user), appointment search, check-in,
 * sequential token issuance (<DEPT>-NNN), call-next, status changes, and live display board.
 */

let activeOpdDeptId = null;
let activeOpdDeptCode = 'ENT';

function _escape(str) {
    if (typeof window.escapeHtml === 'function') return window.escapeHtml(str);
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function _opdNotify(msg, isError = false) {
    if (typeof window.showToast === 'function') {
        window.showToast(msg, isError);
    }
}

window.hmsInitOpdDesk = async function() {
    try {
        const res = await fetch('/api/opd-desk/departments');
        if (!res.ok) return;
        const depts = await res.json();
        const select = document.getElementById('opdDeskDeptSelect');
        if (!select) return;

        select.innerHTML = '';
        if (depts.length === 0) {
            select.innerHTML = '<option value="">No assigned departments found</option>';
            return;
        }

        depts.forEach((d, idx) => {
            const opt = document.createElement('option');
            opt.value = d.department_id;
            opt.textContent = `${d.name} (${d.code}) - ${d.location || 'OPD'}`;
            opt.dataset.code = d.code;
            if (idx === 0) opt.selected = true;
            select.appendChild(opt);
        });

        activeOpdDeptId = depts[0].department_id;
        activeOpdDeptCode = depts[0].code;

        // Attach keyboard event listeners to search input
        const searchInput = document.getElementById('opdDeskSearchInput');
        if (searchInput && !searchInput.dataset.bound) {
            searchInput.dataset.bound = 'true';
            searchInput.addEventListener('keydown', function(e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    window.hmsSearchApptForCheckin();
                } else if (e.key === 'Escape') {
                    searchInput.value = '';
                    const container = document.getElementById('opdDeskSearchResults');
                    if (container) container.innerHTML = '';
                }
            });
        }

        window.hmsRefreshOpdQueue();
    } catch (err) {
        console.error('Failed to init OPD desk:', err);
    }
};

window.hmsOnDeptChange = function() {
    const select = document.getElementById('opdDeskDeptSelect');
    if (!select) return;
    activeOpdDeptId = parseInt(select.value);
    const selectedOpt = select.options[select.selectedIndex];
    if (selectedOpt && selectedOpt.dataset.code) {
        activeOpdDeptCode = selectedOpt.dataset.code;
    }
    window.hmsRefreshOpdQueue();
};

window.hmsSearchApptForCheckin = async function() {
    const input = document.getElementById('opdDeskSearchInput');
    const container = document.getElementById('opdDeskSearchResults');
    if (!input || !container) return;

    const q = input.value.trim();
    if (!q) {
        container.innerHTML = '<p style="font-size: 0.85rem; color: var(--text-muted);">Please enter a UHID, phone number, or patient name.</p>';
        return;
    }

    try {
        container.innerHTML = '<p style="font-size:0.85rem; color:var(--text-muted);">Searching today appointments...</p>';
        const url = `/api/opd-desk/search?q=${encodeURIComponent(q)}` + (activeOpdDeptId ? `&department_id=${activeOpdDeptId}` : '');
        const res = await fetch(url);
        const results = await res.json();

        if (!Array.isArray(results) || results.length === 0) {
            container.innerHTML = '<p style="font-size:0.85rem; color:var(--danger);">No matching appointment found for today in this department.</p>';
            return;
        }

        container.innerHTML = results.map(a => `
            <div style="background:#f8fafc; border:1px solid var(--border-color); border-radius:6px; padding:10px; margin-bottom:8px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <strong>${_escape(a.patient_name)}</strong> (${_escape(a.gender)}, ${_escape(a.blood_group)})<br>
                        <span style="font-size:0.8rem; color:var(--text-muted);">Appt #${a.appointment_id} · Slot: ${_escape(a.appt_time)} · Dr: ${_escape(a.doctor_name)}</span>
                    </div>
                    <div>
                        ${a.token_display ? `
                            <span class="badge badge-success" style="font-size:12px;">Token ${a.token_display} (${a.queue_status})</span>
                        ` : `
                            <div style="display:flex; gap:6px; align-items:center;">
                                <select id="priority-${a.appointment_id}" class="form-control" style="width:95px; padding:3px 6px; font-size:12px;">
                                    <option value="Normal">Normal</option>
                                    <option value="Urgent">Urgent</option>
                                    <option value="Emergency">Emergency</option>
                                </select>
                                <button type="button" class="btn btn-primary btn-sm" onclick="window.hmsCheckinPatient(${a.appointment_id}, this)">
                                    Issue Token
                                </button>
                            </div>
                        `}
                    </div>
                </div>
            </div>
        `).join('');
    } catch (err) {
        container.innerHTML = `<p style="font-size:0.85rem; color:var(--danger);">Error searching: ${_escape(err.message)}</p>`;
    }
};

window.hmsCheckinPatient = async function(apptId, btnElement) {
    const prioEl = document.getElementById(`priority-${apptId}`);
    const priority = prioEl ? prioEl.value : 'Normal';

    if (btnElement) {
        btnElement.disabled = true;
        btnElement.textContent = 'Issuing...';
    }

    try {
        const res = await fetch('/api/opd-desk/check-in', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ appointment_id: apptId, priority: priority })
        });
        const data = await res.json();
        if (!res.ok) {
            _opdNotify(`Check-in failed: ${data.error || 'Server error'}`, true);
            if (btnElement) {
                btnElement.disabled = false;
                btnElement.textContent = 'Issue Token';
            }
            return;
        }

        _opdNotify(`Token issued: ${data.token_display} (${data.priority} · Waiting)`);
        const banner = document.getElementById('opdCheckinSearchResults');
        if (banner) {
            const pName = data.patient_name || 'Patient';
            const uId = data.uhid || '';
            const docName = data.doctor_name || 'Assigned Doctor';
            const dName = data.dept_name || 'OPD';
            const rLoc = data.opd_room || data.dept_location || 'OPD Desk';
            const tStr = (data.check_in_time || '').substring(11, 16);
            banner.innerHTML = `
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; padding:10px 12px; background:var(--color-bg-subtle); border:1px solid var(--color-primary); border-radius:6px; margin-bottom:8px;">
                    <div><strong>Token Issued: ${_escape(data.token_display)}</strong> · ${_escape(pName)} → ${_escape(docName)} (${_escape(dName)} · ${_escape(rLoc)})</div>
                    <button type="button" class="btn btn-primary btn-sm" onclick="window.hmsPrintOpdToken('${_escape(data.token_display)}', '${_escape(pName).replace(/'/g, "\\'")}', '${_escape(uId)}', '${_escape(docName).replace(/'/g, "\\'")}', '${_escape(dName).replace(/'/g, "\\'")}', '${_escape(rLoc).replace(/'/g, "\\'")}', '${_escape(data.priority || priority)}', '${_escape(tStr)}')">Print Token</button>
                </div>`;
        }
        window.hmsRefreshOpdQueue();
    } catch (err) {
        _opdNotify(`Failed to check in: ${err.message}`, true);
        if (btnElement) {
            btnElement.disabled = false;
            btnElement.textContent = 'Issue Token';
        }
    }
};

window.hmsRefreshOpdQueue = async function() {
    if (!activeOpdDeptId) return;

    try {
        const res = await fetch(`/api/opd-desk/queue?department_id=${activeOpdDeptId}`);
        if (!res.ok) return;
        const queue = await res.json();

        // Update stats
        const waiting = queue.filter(q => q.status === 'Waiting');
        const serving = queue.find(q => q.status === 'Called' || q.status === 'In consultation');
        const completed = queue.filter(q => q.status === 'Completed');

        const nowServingEl = document.getElementById('opdNowServingToken');
        if (nowServingEl) {
            nowServingEl.textContent = serving ? serving.token_display : '--';
        }
        const waitingCountEl = document.getElementById('opdWaitingCount');
        if (waitingCountEl) waitingCountEl.textContent = waiting.length;
        const completedCountEl = document.getElementById('opdCompletedCount');
        if (completedCountEl) completedCountEl.textContent = completed.length;

        if (serving) {
            const docEl = document.getElementById('opdServingDoctor');
            if (docEl) docEl.textContent = serving.doctor_name || 'Dr. Assigned';
            const roomEl = document.getElementById('opdServingRoom');
            if (roomEl) roomEl.textContent = serving.room_number || 'OPD Desk';
        }

        const tbody = document.getElementById('opdDeskQueueTableBody');
        if (!tbody) return;

        if (queue.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; color:var(--text-muted);">No patients in queue today for this department.</td></tr>';
            return;
        }

        tbody.innerHTML = queue.map(q => `
            <tr>
                <td><strong>${_escape(q.token_display)}</strong></td>
                <td>${_escape(q.patient_name)}</td>
                <td><span style="font-family:monospace; font-size:11px;">${_escape(q.uhid || 'UHID-NA')}</span></td>
                <td>${_escape(q.doctor_name)}</td>
                <td><strong>${_escape(q.dept_name || 'OPD')}</strong><br><span style="font-size:11px; color:var(--text-muted);">${_escape(q.opd_room || q.dept_location || 'OPD Desk')}</span></td>
                <td><span class="badge priority-${q.priority}">${_escape(q.priority)}</span></td>
                <td>${_escape((q.check_in_time || '').substring(11, 16))}</td>
                <td><span class="badge badge-outline">${_escape(q.status)}</span></td>
                <td>
                    <div style="display:flex; gap:4px;">
                        ${q.status === 'Waiting' ? `
                            <button class="btn btn-primary btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'Called')">Call</button>
                            <button class="btn btn-secondary btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'Skipped')">Skip</button>
                        ` : ''}
                        ${q.status === 'Called' ? `
                            <button class="btn btn-primary btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'In consultation')">In Consult</button>
                            <button class="btn btn-secondary btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'No-show')">No-Show</button>
                        ` : ''}
                        ${q.status === 'In consultation' ? `
                            <button class="btn btn-success btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'Completed')">Complete</button>
                        ` : ''}
                        ${q.status === 'Skipped' || q.status === 'No-show' ? `
                            <button class="btn btn-secondary btn-xs" onclick="window.hmsUpdateQueueStatus(${q.queue_id}, 'Waiting')">Recall</button>
                        ` : ''}
                        <button type="button" class="btn btn-secondary btn-xs" onclick="window.hmsPrintOpdToken('${_escape(q.token_display)}', '${_escape(q.patient_name || '').replace(/'/g, "\\'")}', '${_escape(q.uhid || '')}', '${_escape(q.doctor_name || '').replace(/'/g, "\\'")}', '${_escape(q.dept_name || 'OPD').replace(/'/g, "\\'")}', '${_escape(q.opd_room || q.dept_location || 'OPD Desk').replace(/'/g, "\\'")}', '${_escape(q.priority || 'Normal')}', '${_escape((q.check_in_time || '').substring(11, 16))}')">Print Token</button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        console.error('Error refreshing queue:', err);
    }
};

window.hmsCallNextPatient = async function(btnElement) {
    if (!activeOpdDeptId) {
        _opdNotify('Please select a department first', true);
        return;
    }

    const origLabel = btnElement ? btnElement.textContent : 'Call next patient';
    if (btnElement) {
        btnElement.disabled = true;
        btnElement.textContent = 'Calling...';
    }

    try {
        const res = await fetch('/api/opd-desk/call-next', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ department_id: activeOpdDeptId })
        });
        const data = await res.json();
        if (!res.ok) {
            _opdNotify(data.error || 'Could not call next patient', true);
            return;
        }

        const called = data.called || data.called_patient;
        if (!called) {
            _opdNotify(data.message || 'No patients currently waiting in queue');
            return;
        }

        _opdNotify(`Called next patient: Token ${called.token_display || ''}${called.patient_name ? ` · ${called.patient_name}` : ''}`);
        window.hmsRefreshOpdQueue();
    } catch (err) {
        _opdNotify(`Failed to call next patient: ${err.message}`, true);
    } finally {
        if (btnElement) {
            btnElement.disabled = false;
            btnElement.textContent = origLabel || 'Call next patient';
        }
    }
};

window.hmsUpdateQueueStatus = async function(queueId, newStatus) {
    try {
        const res = await fetch(`/api/opd-desk/${queueId}/status`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: newStatus })
        });
        if (!res.ok) {
            const data = await res.json();
            _opdNotify(`Status update failed: ${data.error || 'Server error'}`, true);
            return;
        }
        window.hmsRefreshOpdQueue();
    } catch (err) {
        _opdNotify(`Failed to update status: ${err.message}`, true);
    }
};

window.hmsOpenDisplayBoard = function() {
    if (!activeOpdDeptCode) activeOpdDeptCode = 'ENT';
    window.open(`/display/${activeOpdDeptCode}`, '_blank');
};

window.hmsPrintOpdToken = function(tokenDisplay, patientName, uhid, doctorName, deptName, roomOrLoc, priority, checkInTime) {
    const html = `
        <div style="font-family:system-ui,sans-serif; max-width:360px; margin:20px auto; padding:18px; border:2px solid #0E4A47; border-radius:8px; text-align:center;">
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.08em; color:#555;">OPD Queue Token Slip</div>
            <div style="font-size:34px; font-weight:800; color:#0E4A47; margin:8px 0; font-family:monospace;">${_escape(tokenDisplay)}</div>
            <div style="font-size:14px; font-weight:700; margin-bottom:4px;">${_escape(patientName)}</div>
            ${uhid ? `<div style="font-size:11px; color:#555; font-family:monospace; margin-bottom:10px;">${_escape(uhid)}</div>` : ''}
            <table style="width:100%; border-collapse:collapse; font-size:12px; text-align:left; margin-top:8px;">
                <tr><td style="padding:4px 0; color:#666;">Doctor</td><td style="padding:4px 0; font-weight:600; text-align:right;">${_escape(doctorName)}</td></tr>
                <tr><td style="padding:4px 0; color:#666;">Dept &amp; Room / Floor</td><td style="padding:4px 0; font-weight:600; text-align:right;">${_escape(deptName)} · ${_escape(roomOrLoc)}</td></tr>
                <tr><td style="padding:4px 0; color:#666;">Priority</td><td style="padding:4px 0; font-weight:600; text-align:right;">${_escape(priority || 'Normal')}</td></tr>
                <tr><td style="padding:4px 0; color:#666;">Check-in Time</td><td style="padding:4px 0; font-family:monospace; text-align:right;">${_escape(checkInTime || new Date().toTimeString().slice(0,5))}</td></tr>
            </table>
        </div>`;
    if (typeof openPrintPreview === 'function') {
        openPrintPreview(html);
    } else {
        const w = window.open('', '_blank', 'width=440,height=480');
        if (w) { w.document.write(html); w.document.close(); w.print(); }
    }
};
