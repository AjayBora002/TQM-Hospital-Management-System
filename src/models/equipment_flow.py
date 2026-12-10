"""
equipment_flow.py -- Equipment Lifecycle, Procurement (PO/GRN), Commissioning, Movements, Stock & Timeline.
"""
import sqlite3
from datetime import date, datetime, timedelta
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError, ConflictError


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _today_str():
    return date.today().isoformat()


def list_equipment_locations() -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT l.*, d.name AS department_name FROM equipment_locations l "
            "LEFT JOIN departments d ON l.department_id = d.department_id "
            "WHERE l.is_active = 1 ORDER BY l.location_type, l.name"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# 1. INCOMING EQUIPMENT (PURCHASE ORDERS)
# ==============================================================================

def _refresh_delayed_pos(conn):
    today = _today_str()
    conn.execute("""
        UPDATE equipment_purchase_orders
        SET status = 'Delayed', updated_at = ?
        WHERE expected_delivery_date < ?
          AND status IN ('Ordered', 'Partially Received')
    """, (_now(), today))


def list_equipment_pos() -> list:
    conn = get_connection()
    try:
        _refresh_delayed_pos(conn)
        conn.commit()
        pos = [dict(r) for r in conn.execute(
            "SELECT * FROM equipment_purchase_orders ORDER BY po_id DESC"
        ).fetchall()]
        for po in pos:
            items = conn.execute(
                "SELECT * FROM equipment_po_items WHERE po_id = ? ORDER BY item_id ASC",
                (po["po_id"],),
            ).fetchall()
            po["items"] = [dict(i) for i in items]
            po["is_delayed"] = po["status"] == "Delayed"
        return pos
    finally:
        conn.close()


def create_equipment_po(data: dict, actor: str) -> dict:
    supplier = (data.get("supplier_name") or "").strip()
    expected = (data.get("expected_delivery_date") or "").strip()[:10]
    order_date = (data.get("order_date") or _today_str()).strip()[:10]
    items = data.get("items") or []
    if not supplier or not expected or not items:
        raise ValidationError("supplier_name, expected_delivery_date, and items are required", field="supplier_name")
    try:
        date.fromisoformat(expected)
        date.fromisoformat(order_date)
    except ValueError:
        raise ValidationError("Dates must be in YYYY-MM-DD format", field="expected_delivery_date")

    po_no = (data.get("po_no") or "").strip() or f"EPO-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    now_ts = _now()
    conn = get_connection()
    try:
        cur = conn.execute("""
            INSERT INTO equipment_purchase_orders
                (po_no, supplier_name, order_date, expected_delivery_date, status, ordered_by, notes, created_at, updated_at)
            VALUES (?,?,?,?,'Ordered',?,?,?,?)
        """, (po_no, supplier, order_date, expected, actor, (data.get("notes") or "").strip(), now_ts, now_ts))
        po_id = cur.lastrowid
        for it in items:
            ename = (it.get("equipment_name") or "").strip()
            qty = int(it.get("quantity_ordered") or 0)
            if not ename or qty <= 0:
                raise ValidationError("Each PO item needs equipment_name and quantity_ordered > 0", field="items")
            cat = it.get("category") or "Other"
            cost = float(it.get("unit_cost") or 0)
            cal_int = it.get("calibration_interval_days")
            conn.execute("""
                INSERT INTO equipment_po_items
                    (po_id, equipment_name, category, quantity_ordered, quantity_received, unit_cost, calibration_interval_days)
                VALUES (?,?,?,?,0,?,?)
            """, (po_id, ename, cat, qty, cost, int(cal_int) if cal_int else None))
        log_audit(conn, "equipment_purchase_orders", po_id, "INSERT", f"Created equipment PO {po_no} ({supplier})", actor)
        conn.commit()
        return next(p for p in list_equipment_pos() if p["po_id"] == po_id)
    finally:
        conn.close()


# ==============================================================================
# 2. RECEIVING (GRN) & COMMISSIONING
# ==============================================================================

def receive_equipment_po(po_id: int, data: dict, actor: str) -> dict:
    condition = data.get("condition") or "OK"
    if condition not in ("OK", "Damaged", "Short"):
        raise ValidationError("condition must be OK, Damaged, or Short", field="condition")
    received_on = (data.get("received_on") or _today_str())[:10]
    items = data.get("items") or []
    if not items:
        raise ValidationError("items list with po_item_id and qty_received is required", field="items")

    conn = get_connection()
    try:
        po = conn.execute("SELECT * FROM equipment_purchase_orders WHERE po_id = ?", (int(po_id),)).fetchone()
        if not po:
            raise ValidationError("Equipment PO not found", field="po_id")
        if po["status"] == "Cancelled":
            raise ValidationError("Cannot receive a Cancelled PO", field="status")

        loc_id = data.get("receiving_location_id")
        if loc_id:
            loc_row = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_id = ?", (int(loc_id),)).fetchone()
        else:
            loc_row = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_type IN ('Central Store','Biomedical Store') ORDER BY location_id LIMIT 1").fetchone()
        if not loc_row:
            raise ValidationError("Receiving store location not found", field="receiving_location_id")
        rec_loc_id, rec_loc_name = loc_row["location_id"], loc_row["name"]

        now_ts = _now()
        cur = conn.execute("""
            INSERT INTO equipment_receipts
                (po_id, received_on, received_by, supplier_invoice_no, challan_no, condition, notes, receiving_location_id, created_at)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (
            int(po_id), received_on, actor,
            (data.get("supplier_invoice_no") or "").strip(),
            (data.get("challan_no") or "").strip(),
            condition, (data.get("notes") or "").strip(),
            rec_loc_id, now_ts,
        ))
        grn_id = cur.lastrowid

        created_equip_ids = []
        warranty_months = int(data.get("warranty_months") or 12)
        warranty_exp = (date.fromisoformat(received_on) + timedelta(days=30 * warranty_months)).isoformat()

        for it in items:
            po_item_id = int(it.get("po_item_id"))
            qty = int(it.get("qty_received") or 0)
            if qty <= 0:
                continue
            po_item = conn.execute("SELECT * FROM equipment_po_items WHERE item_id = ? AND po_id = ?", (po_item_id, int(po_id))).fetchone()
            if not po_item:
                raise ValidationError(f"PO item #{po_item_id} not found on PO #{po_id}", field="items")
            remaining = int(po_item["quantity_ordered"]) - int(po_item["quantity_received"])
            if qty > remaining:
                raise ValidationError(f"qty_received ({qty}) exceeds remaining ({remaining}) for {po_item['equipment_name']}", field="qty_received")

            serials = it.get("serial_numbers") or []
            if isinstance(serials, str):
                serials = [s.strip() for s in serials.split(",") if s.strip()]

            conn.execute("""
                INSERT INTO equipment_receipt_items (grn_id, po_item_id, qty_received, serial_numbers)
                VALUES (?,?,?,?)
            """, (grn_id, po_item_id, qty, ",".join(serials)))

            conn.execute(
                "UPDATE equipment_po_items SET quantity_received = quantity_received + ? WHERE item_id = ?",
                (qty, po_item_id),
            )

            cal_days = int(po_item["calibration_interval_days"] or 365)
            for idx in range(qty):
                sn = serials[idx] if idx < len(serials) else f"SN-{po['po_no']}-{po_item_id}-{po_item['quantity_received'] + idx + 1}"
                ecur = conn.execute("""
                    INSERT INTO biomedical_equipment
                        (equipment_name, model, serial_number, serial_no, department_id, location, current_location_id,
                         status, commissioning_status, purchase_date, purchase_cost, vendor, vendor_contact,
                         warranty_expiry, calibration_interval_days, criticality, po_id, grn_id)
                    VALUES (?,?,?,?,?, ?,?, 'In store', 'Pending', ?,?,?,?,?, ?, 'Medium', ?,?)
                """, (
                    po_item["equipment_name"], it.get("model") or "Standard", sn, sn, None,
                    rec_loc_name, rec_loc_id, received_on, float(po_item["unit_cost"] or 0),
                    po["supplier_name"], po["supplier_name"], warranty_exp, cal_days, int(po_id), grn_id,
                ))
                eid = ecur.lastrowid
                tag = f"AST-{eid:04d}"
                conn.execute("UPDATE biomedical_equipment SET asset_tag = ? WHERE equip_id = ?", (tag, eid))
                created_equip_ids.append(eid)
                log_audit(conn, "biomedical_equipment", eid, "INSERT", f"Received {po_item['equipment_name']} ({tag}) via GRN #{grn_id}", actor)

        # Update PO status
        po_items_after = conn.execute("SELECT quantity_ordered, quantity_received FROM equipment_po_items WHERE po_id = ?", (int(po_id),)).fetchall()
        all_done = all(int(r["quantity_received"]) >= int(r["quantity_ordered"]) for r in po_items_after)
        new_po_status = "Received" if all_done else "Partially Received"
        conn.execute("UPDATE equipment_purchase_orders SET status = ?, updated_at = ? WHERE po_id = ?", (new_po_status, now_ts, int(po_id)))
        log_audit(conn, "equipment_receipts", grn_id, "INSERT", f"GRN #{grn_id} for PO {po['po_no']} ({len(created_equip_ids)} unit(s))", actor)
        conn.commit()
        return {"grn_id": grn_id, "po_id": int(po_id), "po_status": new_po_status, "created_equipment_ids": created_equip_ids}
    finally:
        conn.close()


def commission_equipment(equip_id: int, data: dict, actor: str) -> dict:
    cstatus = data.get("commissioning_status") or "Accepted"
    if cstatus not in ("Pending", "Installed", "Accepted"):
        raise ValidationError("commissioning_status must be Pending, Installed, or Accepted", field="commissioning_status")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM biomedical_equipment WHERE equip_id = ?", (int(equip_id),)).fetchone()
        if not row:
            raise ValidationError("Equipment not found", field="equip_id")
        today = _today_str()
        cal_days = int(row["calibration_interval_days"] or 365)
        next_cal = row["next_calibration_due"] or (date.today() + timedelta(days=cal_days)).isoformat()
        conn.execute("""
            UPDATE biomedical_equipment
            SET commissioning_status = ?, commissioned_on = ?, commissioned_by = ?,
                last_calibrated_on = COALESCE(last_calibrated_on, ?),
                next_calibration_due = COALESCE(next_calibration_due, ?),
                calibration_due = COALESCE(calibration_due, ?)
            WHERE equip_id = ?
        """, (cstatus, today, actor, today if cstatus == "Accepted" else None, next_cal if cstatus == "Accepted" else None, next_cal if cstatus == "Accepted" else None, int(equip_id)))
        log_audit(conn, "biomedical_equipment", int(equip_id), "UPDATE", f"Equipment {row['asset_tag']} commissioning_status -> {cstatus}", actor)
        conn.commit()
        from models.admin_ext import get_equipment_detail
        return get_equipment_detail(equip_id)
    finally:
        conn.close()


# ==============================================================================
# 3. MOVEMENTS (ISSUE, RETURN, TRANSFER, SERVICE)
# ==============================================================================

def _resolve_equipment(conn, equip_id=None, asset_tag=None):
    if equip_id:
        row = conn.execute("SELECT * FROM biomedical_equipment WHERE equip_id = ?", (int(equip_id),)).fetchone()
    elif asset_tag:
        row = conn.execute("SELECT * FROM biomedical_equipment WHERE UPPER(asset_tag) = UPPER(?)", (str(asset_tag).strip(),)).fetchone()
    else:
        raise ValidationError("equipment_id or asset_tag is required", field="asset_tag")
    if not row:
        raise ValidationError("Equipment not found", field="asset_tag")
    return row


def issue_equipment(data: dict, actor: str, is_biomed: bool = False) -> dict:
    to_loc_id = data.get("to_location_id")
    if not to_loc_id:
        raise ValidationError("to_location_id is required", field="to_location_id")
    purpose = (data.get("purpose") or "").strip()
    expected_return_at = (data.get("expected_return_at") or "").strip() or None
    patient_id = data.get("patient_id")
    condition_out = (data.get("condition_out") or "Good").strip()
    override = bool(data.get("override"))
    override_reason = (data.get("override_reason") or "").strip()

    conn = get_connection()
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ConflictError("Equipment issue is locked by another transaction", field="equipment_id")

        eq = _resolve_equipment(conn, data.get("equipment_id"), data.get("asset_tag"))
        eid = eq["equip_id"]

        if eq["commissioning_status"] != "Accepted":
            conn.rollback()
            raise ValidationError(f"Equipment {eq['asset_tag']} is not Accepted/commissioned yet (status: {eq['commissioning_status']})", field="commissioning_status")

        # Check open issue first -> 409 Conflict
        open_iss = conn.execute(
            "SELECT move_id FROM equipment_movements WHERE equipment_id = ? AND movement_type = 'Issue' AND returned_at IS NULL",
            (eid,),
        ).fetchone()
        if open_iss or eq["status"] == "In use":
            conn.rollback()
            raise ConflictError(f"Equipment {eq['asset_tag']} is already issued (In use)", field="equipment_id")

        if eq["status"] in ("Out of service", "Under maintenance", "Under Maintenance", "Breakdown", "Condemned", "Decommissioned"):
            conn.rollback()
            raise ValidationError(f"Equipment {eq['asset_tag']} cannot be issued while status is '{eq['status']}'", field="status")

        cal_due = eq["next_calibration_due"] or eq["calibration_due"]
        if cal_due and str(cal_due)[:10] < _today_str():
            if is_biomed and override and override_reason:
                log_audit(conn, "biomedical_equipment", eid, "OVERRIDE", f"Biomed override for calibration-overdue issue ({eq['asset_tag']}): {override_reason}", actor)
            else:
                conn.rollback()
                raise ValidationError(f"Equipment {eq['asset_tag']} calibration is overdue (due {cal_due}); Biomedical Engineer override required", field="calibration_due")

        to_loc = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_id = ?", (int(to_loc_id),)).fetchone()
        if not to_loc:
            conn.rollback()
            raise ValidationError("Target location not found", field="to_location_id")

        now_ts = _now()
        try:
            cur = conn.execute("""
                INSERT INTO equipment_movements
                    (equipment_id, movement_type, from_location_id, to_location_id, moved_by, moved_at,
                     expected_return_at, purpose, patient_id, condition_out, notes)
                VALUES (?, 'Issue', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                eid, eq["current_location_id"], to_loc["location_id"], actor, now_ts,
                expected_return_at, purpose, int(patient_id) if patient_id else None,
                condition_out, (data.get("notes") or "").strip(),
            ))
        except sqlite3.IntegrityError:
            conn.rollback()
            raise ConflictError(f"Equipment {eq['asset_tag']} already has an open issue", field="equipment_id")

        move_id = cur.lastrowid
        conn.execute(
            "UPDATE biomedical_equipment SET status = 'In use', current_location_id = ?, location = ? WHERE equip_id = ?",
            (to_loc["location_id"], to_loc["name"], eid),
        )
        log_audit(conn, "equipment_movements", move_id, "INSERT", f"Issued {eq['asset_tag']} to {to_loc['name']} ({purpose or 'Clinical use'})", actor)
        conn.commit()
        return {"move_id": move_id, "equipment_id": eid, "asset_tag": eq["asset_tag"], "status": "In use", "location": to_loc["name"]}
    finally:
        conn.close()


def return_equipment(data: dict, actor: str) -> dict:
    condition_in = (data.get("condition_in") or "Good").strip()
    notes = (data.get("notes") or "").strip()
    is_damaged = "damage" in condition_in.lower() or "broken" in condition_in.lower() or "fault" in condition_in.lower()

    conn = get_connection()
    try:
        eq = _resolve_equipment(conn, data.get("equipment_id"), data.get("asset_tag"))
        eid = eq["equip_id"]
        open_iss = conn.execute(
            "SELECT * FROM equipment_movements WHERE equipment_id = ? AND movement_type = 'Issue' AND returned_at IS NULL ORDER BY move_id DESC LIMIT 1",
            (eid,),
        ).fetchone()
        if not open_iss:
            raise ValidationError(f"No open issue found for {eq['asset_tag']}", field="equipment_id")

        to_loc_id = data.get("to_location_id") or open_iss["from_location_id"]
        to_loc = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_id = ?", (int(to_loc_id),)).fetchone() if to_loc_id else None
        if not to_loc:
            to_loc = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_type IN ('Biomedical Store','Central Store') LIMIT 1").fetchone()

        now_ts = _now()
        conn.execute(
            "UPDATE equipment_movements SET returned_at = ?, received_by = ?, condition_in = ? WHERE move_id = ?",
            (now_ts, actor, condition_in, open_iss["move_id"]),
        )
        rcur = conn.execute("""
            INSERT INTO equipment_movements
                (equipment_id, movement_type, from_location_id, to_location_id, moved_by, received_by, moved_at, returned_at, condition_in, notes)
            VALUES (?, 'Return', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (eid, eq["current_location_id"], to_loc["location_id"], actor, actor, now_ts, now_ts, condition_in, notes))
        ret_move_id = rcur.lastrowid

        new_status = "Under maintenance" if is_damaged else "In store"
        conn.execute(
            "UPDATE biomedical_equipment SET status = ?, current_location_id = ?, location = ? WHERE equip_id = ?",
            (new_status, to_loc["location_id"], to_loc["name"], eid),
        )

        ticket_id = None
        if is_damaged:
            tcur = conn.execute("""
                INSERT INTO facility_tickets
                    (department_id, equipment_id, location, issue_category, description, urgency, status, reported_by, reported_at)
                VALUES (?, ?, ?, 'Electrical', ?, 'High', 'Open', ?, ?)
            """, (
                eq["department_id"], eid, to_loc["name"],
                f"Damaged return of {eq['equipment_name']} ({eq['asset_tag']}): {condition_in}. {notes}".strip(),
                actor, now_ts,
            ))
            ticket_id = tcur.lastrowid
            log_audit(conn, "facility_tickets", ticket_id, "INSERT", f"Auto-created maintenance ticket #{ticket_id} on damaged return of {eq['asset_tag']}", actor)

        log_audit(conn, "equipment_movements", ret_move_id, "INSERT", f"Returned {eq['asset_tag']} ({condition_in}) -> {new_status}", actor)
        conn.commit()
        return {"move_id": ret_move_id, "equipment_id": eid, "asset_tag": eq["asset_tag"], "status": new_status, "ticket_id": ticket_id}
    finally:
        conn.close()


def transfer_equipment(data: dict, actor: str) -> dict:
    mtype = data.get("movement_type") or "Transfer"
    if mtype not in ("Transfer", "To service", "From service"):
        raise ValidationError("movement_type must be Transfer, To service, or From service", field="movement_type")
    to_loc_id = data.get("to_location_id")
    if not to_loc_id:
        raise ValidationError("to_location_id is required", field="to_location_id")

    conn = get_connection()
    try:
        eq = _resolve_equipment(conn, data.get("equipment_id"), data.get("asset_tag"))
        to_loc = conn.execute("SELECT location_id, name FROM equipment_locations WHERE location_id = ?", (int(to_loc_id),)).fetchone()
        if not to_loc:
            raise ValidationError("Target location not found", field="to_location_id")
        now_ts = _now()
        cur = conn.execute("""
            INSERT INTO equipment_movements
                (equipment_id, movement_type, from_location_id, to_location_id, moved_by, moved_at, purpose, notes)
            VALUES (?,?,?,?,?,?,?,?)
        """, (eq["equip_id"], mtype, eq["current_location_id"], to_loc["location_id"], actor, now_ts, (data.get("purpose") or "").strip(), (data.get("notes") or "").strip()))
        new_st = eq["status"]
        if mtype == "To service":
            new_st = "Under maintenance"
        elif mtype == "From service":
            new_st = "In store"
        conn.execute(
            "UPDATE biomedical_equipment SET status = ?, current_location_id = ?, location = ? WHERE equip_id = ?",
            (new_st, to_loc["location_id"], to_loc["name"], eq["equip_id"]),
        )
        log_audit(conn, "equipment_movements", cur.lastrowid, "INSERT", f"{mtype} {eq['asset_tag']} -> {to_loc['name']}", actor)
        conn.commit()
        return {"move_id": cur.lastrowid, "equipment_id": eq["equip_id"], "status": new_st, "location": to_loc["name"]}
    finally:
        conn.close()


# ==============================================================================
# 4. STOCK, DESK, OPEN ISSUES, TIMELINE & ALERTS
# ==============================================================================

def get_equipment_stock_summary(search: str = "") -> dict:
    conn = get_connection()
    try:
        q = """
            SELECT b.*, COALESCE(l.name, b.location) AS location_name
            FROM biomedical_equipment b
            LEFT JOIN equipment_locations l ON b.current_location_id = l.location_id
            WHERE 1=1
        """
        params = []
        if search:
            like = f"%{search.strip()}%"
            q += " AND (UPPER(b.asset_tag) LIKE UPPER(?) OR UPPER(b.equipment_name) LIKE UPPER(?) OR UPPER(b.serial_number) LIKE UPPER(?))"
            params.extend([like, like, like])
        q += " ORDER BY b.equip_id DESC"
        items = [dict(r) for r in conn.execute(q, tuple(params)).fetchall()]

        counts_rows = conn.execute("""
            SELECT b.category, b.status, COALESCE(l.name, b.location) AS location_name, COUNT(*) AS cnt
            FROM biomedical_equipment b
            LEFT JOIN equipment_locations l ON b.current_location_id = l.location_id
            GROUP BY b.category, b.status, location_name
            ORDER BY b.category, b.status
        """).fetchall()
        in_store_now = sum(1 for r in items if r["status"] in ("In store", "In service", "Operational"))
        in_use_now = sum(1 for r in items if r["status"] == "In use")
        return {
            "in_store_now": in_store_now,
            "in_use_now": in_use_now,
            "breakdown": [dict(r) for r in counts_rows],
            "items": items,
        }
    finally:
        conn.close()


def list_available_for_desk(search: str = "") -> list:
    conn = get_connection()
    try:
        today = _today_str()
        q = """
            SELECT b.*, COALESCE(l.name, b.location) AS location_name
            FROM biomedical_equipment b
            LEFT JOIN equipment_locations l ON b.current_location_id = l.location_id
            WHERE b.commissioning_status = 'Accepted'
              AND b.status IN ('In store', 'In service', 'Operational')
              AND NOT EXISTS (
                  SELECT 1 FROM equipment_movements m
                  WHERE m.equipment_id = b.equip_id AND m.movement_type = 'Issue' AND m.returned_at IS NULL
              )
        """
        params = []
        if search:
            like = f"%{search.strip()}%"
            q += " AND (UPPER(b.asset_tag) LIKE UPPER(?) OR UPPER(b.equipment_name) LIKE UPPER(?))"
            params.extend([like, like])
        q += " ORDER BY b.equipment_name ASC"
        rows = [dict(r) for r in conn.execute(q, tuple(params)).fetchall()]
        for r in rows:
            due = r.get("next_calibration_due") or r.get("calibration_due")
            r["calibration_overdue"] = bool(due and str(due)[:10] < today)
        return rows
    finally:
        conn.close()


def list_open_issues() -> list:
    conn = get_connection()
    try:
        now_str = _now()
        rows = conn.execute("""
            SELECT m.*, b.asset_tag, b.equipment_name, b.category,
                   fl.name AS from_location_name, tl.name AS to_location_name,
                   p.full_name AS patient_name
            FROM equipment_movements m
            JOIN biomedical_equipment b ON m.equipment_id = b.equip_id
            LEFT JOIN equipment_locations fl ON m.from_location_id = fl.location_id
            LEFT JOIN equipment_locations tl ON m.to_location_id = tl.location_id
            LEFT JOIN patients p ON m.patient_id = p.patient_id
            WHERE m.movement_type = 'Issue' AND m.returned_at IS NULL
            ORDER BY m.moved_at DESC
        """).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            exp = d.get("expected_return_at")
            d["is_overdue"] = bool(exp and str(exp) < now_str)
            out.append(d)
        return out
    finally:
        conn.close()


def get_equipment_timeline(equip_id: int) -> dict | None:
    conn = get_connection()
    try:
        eq = conn.execute("""
            SELECT b.*, COALESCE(l.name, b.location) AS location_name
            FROM biomedical_equipment b
            LEFT JOIN equipment_locations l ON b.current_location_id = l.location_id
            WHERE b.equip_id = ?
        """, (int(equip_id),)).fetchone()
        if not eq:
            return None
        events = []
        if eq["po_id"]:
            po = conn.execute("SELECT * FROM equipment_purchase_orders WHERE po_id = ?", (eq["po_id"],)).fetchone()
            if po:
                events.append({"timestamp": po["order_date"], "event": "Ordered", "details": f"PO {po['po_no']} from {po['supplier_name']}", "actor": po["ordered_by"]})
        if eq["grn_id"]:
            grn = conn.execute("SELECT * FROM equipment_receipts WHERE grn_id = ?", (eq["grn_id"],)).fetchone()
            if grn:
                events.append({"timestamp": grn["received_on"], "event": "Received (GRN)", "details": f"GRN #{grn['grn_id']} ({grn['condition']})", "actor": grn["received_by"]})
        if eq["commissioned_on"]:
            events.append({"timestamp": eq["commissioned_on"], "event": f"Commissioned ({eq['commissioning_status']})", "details": "Biomedical acceptance check", "actor": eq["commissioned_by"]})

        moves = conn.execute("""
            SELECT m.*, fl.name AS from_name, tl.name AS to_name
            FROM equipment_movements m
            LEFT JOIN equipment_locations fl ON m.from_location_id = fl.location_id
            LEFT JOIN equipment_locations tl ON m.to_location_id = tl.location_id
            WHERE m.equipment_id = ?
            ORDER BY m.moved_at ASC, m.move_id ASC
        """, (int(equip_id),)).fetchall()
        for m in moves:
            events.append({
                "timestamp": m["moved_at"],
                "event": f"Movement: {m['movement_type']}",
                "details": f"{m['from_name'] or '-'} -> {m['to_name'] or '-'} ({m['purpose'] or m['condition_in'] or m['condition_out'] or '-'})",
                "actor": m["moved_by"],
            })

        logs = conn.execute("SELECT * FROM equipment_maintenance_log WHERE equipment_id = ? ORDER BY performed_on ASC", (int(equip_id),)).fetchall()
        for lg in logs:
            events.append({"timestamp": lg["performed_on"], "event": lg["type"], "details": lg["notes"] or lg["type"], "actor": lg["performed_by"]})

        events.sort(key=lambda x: str(x.get("timestamp") or ""))
        return {"equipment": dict(eq), "timeline": events}
    finally:
        conn.close()


def check_equipment_lifecycle_alerts(create_notifications: bool = False) -> dict:
    conn = get_connection()
    try:
        _refresh_delayed_pos(conn)
        conn.commit()
        delayed_pos = [dict(r) for r in conn.execute(
            "SELECT po_id, po_no, supplier_name, expected_delivery_date FROM equipment_purchase_orders WHERE status = 'Delayed'"
        ).fetchall()]
        overdue_returns = [o for o in list_open_issues() if o["is_overdue"]]

        if create_notifications and (delayed_pos or overdue_returns):
            today_str = _today_str()
            now_ts = _now()
            users = conn.execute(
                "SELECT user_id, role FROM users WHERE role IN ('Biomedical Engineer','Ward Manager','Hospital Manager') AND COALESCE(is_active,1)=1"
            ).fetchall()
            for po in delayed_pos:
                title = f"Delayed Equipment PO: {po['po_no']}"
                msg = f"PO {po['po_no']} ({po['supplier_name']}) expected {po['expected_delivery_date']} is overdue."
                for u in users:
                    if not conn.execute("SELECT 1 FROM notifications WHERE user_id=? AND title=? AND substr(created_at,1,10)=?", (u["user_id"], title, today_str)).fetchone():
                        conn.execute("INSERT INTO notifications (user_id, role, title, message, type, is_read, created_at) VALUES (?,?,?,?, 'WARNING', 0, ?)", (u["user_id"], u["role"], title, msg, now_ts))
            for ov in overdue_returns:
                title = f"Overdue Equipment Return: {ov['asset_tag']}"
                msg = f"{ov['equipment_name']} ({ov['asset_tag']}) issued to {ov['to_location_name']} expected back {ov['expected_return_at']}."
                for u in users:
                    if not conn.execute("SELECT 1 FROM notifications WHERE user_id=? AND title=? AND substr(created_at,1,10)=?", (u["user_id"], title, today_str)).fetchone():
                        conn.execute("INSERT INTO notifications (user_id, role, title, message, type, is_read, created_at) VALUES (?,?,?,?, 'WARNING', 0, ?)", (u["user_id"], u["role"], title, msg, now_ts))
            conn.commit()
        return {"delayed_pos": delayed_pos, "overdue_returns": overdue_returns}
    finally:
        conn.close()
