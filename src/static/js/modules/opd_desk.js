/**
 * opd_desk.js -- Department OPD Token Desk UI Module
 * Handles department selection (scoped to user), appointment search, check-in,
 * sequential token issuance (<DEPT>-NNN), call-next, status changes, and live display board.
 */

let activeOpdDeptId = null;
let activeOpdDeptCode = 'ENT';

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
                        <strong>${escapeHtml(a.patient_name)}</strong> (${escapeHtml(a.gender)}, ${escapeHtml(a.blood_group)})<br>
                        <span style="font-size:0.8rem; color:var(--text-muted);">Appt #${a.appointment_id} · Slot: ${escapeHtml(a.appt_time)} · Dr: ${escapeHtml(a.doctor_name)}</span>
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
                                <button type="button" class="btn btn-primary btn-sm" onclick="window.hmsCheckinPatient(${a.appointment_id})">
                                    Issue Token
                                </button>
                            </div>
                        `}
                    </div>
                </div>
            </div>
        `).join('');
    } catch (err) {
        container.innerHTML = `<p style="font-size:0.85rem; color:var(--danger);">Error searching: ${err.message}</p>`;
    }
};

window.hmsCheckinPatient = async function(apptId) {
    const prioEl = document.getElementById(`priority-${apptId}`);
    const priority = prioEl ? prioEl.value : 'Normal';

    try {
        const res = await fetch('/api/opd-desk/check-in', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ appointment_id: apptId, priority: priority })
        });
        const data = await res.json();
        if (!res.ok) {
            alert(`Check-in failed: ${data.error || 'Server error'}`);
            return;
        }

        alert(`✅ Token Issued: ${data.token_display}\nPriority: ${data.priority}\nStatus: Waiting`);
        window.hmsSearchApptForCheckin();
        window.hmsRefreshOpdQueue();
    } catch (err) {
        alert(`Failed to check in: ${err.message}`);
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
            document.getElementById('opdServingDoctor').textContent = serving.doctor_name || 'Dr. Assigned';
            document.getElementById('opdServingRoom').textContent = serving.room_number || 'OPD Desk';
        }

        const tbody = document.getElementById('opdDeskQueueTableBody');
        if (!tbody) return;

        if (queue.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" style="text-align:center; color:var(--text-muted);">No patients in queue today for this department.</td></tr>';
            return;
        }

        tbody.innerHTML = queue.map(q => `
            <tr>
                <td><strong>${escapeHtml(q.token_display)}</strong></td>
                <td>${escapeHtml(q.patient_name)}</td>
                <td><span style="font-family:monospace; font-size:11px;">${escapeHtml(q.uhid || 'UHID-NA')}</span></td>
                <td>${escapeHtml(q.doctor_name)}</td>
                <td><span class="badge priority-${q.priority}">${escapeHtml(q.priority)}</span></td>
                <td>${escapeHtml((q.check_in_time || '').substring(11, 16))}</td>
                <td><span class="badge badge-outline">${escapeHtml(q.status)}</span></td>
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
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        console.error('Error refreshing queue:', err);
    }
};

window.hmsCallNextPatient = async function() {
    if (!activeOpdDeptId) {
        alert('Please select a department first');
        return;
    }

    try {
        const res = await fetch('/api/opd-desk/call-next', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ department_id: activeOpdDeptId })
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.error || 'No waiting patients in queue');
            return;
        }

        alert(`📢 Called Next Patient:\nToken: ${data.called_patient.token_display}\nPatient: ${data.called_patient.patient_name}`);
        window.hmsRefreshOpdQueue();
    } catch (err) {
        alert(`Failed to call next patient: ${err.message}`);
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
            alert(`Status update failed: ${data.error || 'Server error'}`);
            return;
        }
        window.hmsRefreshOpdQueue();
    } catch (err) {
        alert(`Failed to update status: ${err.message}`);
    }
};

window.hmsOpenDisplayBoard = function() {
    if (!activeOpdDeptCode) activeOpdDeptCode = 'ENT';
    window.open(`/display/${activeOpdDeptCode}`, '_blank');
};
