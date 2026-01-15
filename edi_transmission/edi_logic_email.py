# ///edi msg creation +email 

import frappe
from datetime import datetime, timedelta
from frappe.utils import now_datetime, cint

def combine_date_time(date, time):
    if not date or not time:
        return None
    dt_str = f"{date} {time}"
    return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


def format_unb_datetime(dt):
    return dt.strftime("%Y%m%d:%H%M")


def format_dtm_datetime(dt):
    return dt.strftime("%Y%m%d%H%M")


def make_control_ref(dt):
    return dt.strftime("%y%m%d%H%M")


def make_message_ref(dt):
    return dt.strftime("%y%m%d%H")


def get_in_out_and_movement(doc):
    if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
        in_out = "IN"
        if getattr(doc, "container_loading", None) == "Empty":
            movement_type = "Gate In Empty"
        else:
            movement_type = "Gate In Full"
        return in_out, movement_type

    if doc.doctype in ("CODECO OUT", "Equipment Interchange OUT"):
        in_out = "OUT"
        movement = (getattr(doc, "movement", "") or "").strip()
        if movement == "To Shipper":
            movement_type = "Release to Shipper"
        elif movement == "To Port":
            if getattr(doc, "container_loading", None) == "Full":
                movement_type = "Shuttle to Port"
            else:
                movement_type = "Gate Out Empty"
        else:
            movement_type = None
        return in_out, movement_type

    return None, None


def get_edi_format_from_setup(setup_doc):
    if getattr(setup_doc, "export", None) == "Export .EDI":
        return "EDI"
    if getattr(setup_doc, "export", None) == "Export .TXT":
        return "TXT"
    return "EDI"


def _derive_status_code_raw(doc, in_out_flag):
    status = (getattr(doc, "status", "") or "").lower()

    if "export" in status:
        return "2"  # shipping line supplied
    if "import" in status:
        return "3"  # shipper supplied
    if "trans" in status:
        return "4"  # terminal supplied / transshipment

    # fallback by direction
    if in_out_flag == "OUT":
        return "2"
    if in_out_flag == "IN":
        return "3"

    return "2"


def derive_iso_from_size_type(size, ctype):
    size_str = (str(size) or "").strip().upper()
    type_str = (ctype or "").strip().upper()

    # already ISO?
    if len(size_str) == 4 and any(ch.isalpha() for ch in size_str):
        return size_str

    if size_str.startswith("20"):
        return "22G1"

    if size_str.startswith("40"):
        if "HC" in type_str:
            return "45G1"
        return "42G1"

    return size_str or "22G1"


def make_container_row_from_codeco(doc, in_out_flag):
    container_no = getattr(doc, "container", None) or getattr(doc, "container_number", None)
    if not container_no:
        return None

    base_size = getattr(doc, "container_size", "") or "20"
    ctype = getattr(doc, "container_type", "") or ""
    iso_size = derive_iso_from_size_type(base_size, ctype)

    loading = getattr(doc, "container_loading", None)
    if loading == "Empty":
        full_empty_val = "4"
    elif loading == "Full":
        full_empty_val = "5"
    else:
        return None

    damage_yes = getattr(doc, "damage_yes", 0) or 0
    equipment_damage = "1" if damage_yes else ""

    event_dt = combine_date_time(
        getattr(doc, "date", None),
        getattr(doc, "time", None),
    )

    location = getattr(doc, "location", "") or "SAJED"

    row = {
        "container_no": container_no,
        "iso_size_type": iso_size,
        "status_code_raw": _derive_status_code_raw(doc, in_out_flag),
        "full_empty": full_empty_val,
        "remarks": getattr(doc, "remark", "") or "",
        "equipment_damage": equipment_damage,
        "booking_no": getattr(doc, "booking_no", "") or "",
        "event_datetime": event_dt,
        "location_unlocode": location,
        "location_function": "165",
        "weight_uom": "KGM",
        "mea_purpose": "",  
    }

    return row


def _get_day_range(dt):
    start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return start, end


def _generate_bgm_reference(in_out_flag, base_dt):
    date_str = base_dt.strftime("%Y%m%d")
    start, end = _get_day_range(base_dt)
    existing_count = frappe.db.count(
        "EDI MSG",
        filters={
            "in_out": in_out_flag,
            "event_datetime": ["between", (start, end)],
        },
    )
    seq = existing_count + 1
    return f"{in_out_flag}{date_str}{seq:03d}"


# =========================================================
# Build CODECO from EDI MSG
# =========================================================

def build_codeco_from_msg(msg):
    containers = msg.containers or []

    forced_dt = getattr(msg, "codeco_forced_datetime", None)


    base_dt = forced_dt or msg.event_datetime or getattr(msg, "unb_datetime", None) or now_datetime()
    unb_dt_str = format_unb_datetime(base_dt)

    control_ref = make_control_ref(base_dt)
    msg_ref = make_message_ref(base_dt)

    syntax = msg.unb_syntax or "UNOA:2"

    sender = msg.unb_sender or (msg.party_id or "SENDER")
    receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

    app_ref = msg.unb_app_ref or "CODECO"

    msg_type = msg.unh_type or "CODECO"
    version = msg.unh_version or "D:95B:UN"

    # Force per direction: IN->34, OUT->36
    bgm_code = "34" if (msg.in_out or "").upper() == "IN" else "36"

    bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
    bgm_func = msg.bgm_func or 9

    party_id = msg.party_id or receiver
    qual = msg.code_list_qualifier or "160"
    agency = msg.code_list_agency or "ZZZ"

    lines = []
    lines.append(f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'")

    unh_index = len(lines)
    lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")
    lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")
    lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

    for c in containers:
        status_code = (c.status_code_raw or "").strip() or "2"
        full_empty = (c.full_empty or "").strip()
        iso = (c.iso_size_type or "").strip()

        lines.append(f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'")

        if c.booking_no:
            lines.append(f"RFF+BN:{c.booking_no}'")

        c_dt = c.event_datetime or base_dt
        lines.append(f"DTM+7:{format_dtm_datetime(c_dt)}:203'")


        lines.append("LOC+165+SAJED:139:6'")


        if (msg.in_out or "").upper() == "OUT" and full_empty == "4":
            lines.append("MEA+AAE+VGM+KGM:0'")
        elif getattr(c, "mea_purpose", ""):
            lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

    cnt_val = len(containers)
    lines.append(f"CNT+16:{cnt_val}'")

    segments_between = len(lines) - unh_index + 1
    lines.append(f"UNT+{segments_between}+{msg_ref}'")
    lines.append(f"UNZ+1+{control_ref}'")

    edi_text = "\n".join(lines)
    return edi_text, control_ref, msg_ref, cnt_val, segments_between


def generate_and_attach_edi_file(msg):
    edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

    prefix = "CODECO_IN" if (msg.in_out or "").upper() == "IN" else "CODECO_OUT"
    base_name = f"{prefix}_{control_ref}"
    ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"

    msg.edi_content = edi_text
    msg.edi_file_name = f"{base_name}{ext}"

    msg.number_of_eqdcontainers = cnt_val
    msg.unt_count = str(unt_count)
    msg.number_of_messages = "1"
    msg.interchange_control_reference = control_ref
    msg.message_ref_ii = msg_ref

    msg.status = "EDI Generated"


    msg.unb_control_ref = control_ref
    msg.unh_message_ref = msg_ref

    msg.save(ignore_permissions=True)


    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": f"{base_name}{ext}",
        "attached_to_doctype": "EDI MSG",
        "attached_to_name": msg.name,
        "content": edi_text,
        "is_private": 1,
    })
    file_doc.insert(ignore_permissions=True)


# =========================================================
# Email Trigger (To/CC/BCC/Subject/Body + binary attachments)
# =========================================================

def _split_emails(val):
    if not val:
        return []
    if isinstance(val, (list, tuple)):
        return [v.strip() for v in val if v and v.strip()]
    return [x.strip() for x in str(val).replace(";", ",").replace("\n", ",").split(",") if x.strip()]


def _sanitize_email_html(html):
    # Fix premailer/css parser error for 8-digit hex colors like #0000001a
    if not html:
        return html
    return (html
            .replace("#0000001a", "rgba(0,0,0,0.1)")
            .replace("box-shadow:0 3px 6px #0000001a", "box-shadow:0 3px 6px rgba(0,0,0,0.1)")
            )


def send_edi_email_and_notify(msg):
    """
    ✅ Reads EDI Setup Registeration fields:
      - email_id, cc_email, bcc_email, subject_email, body_email
    ✅ Attaches private files as REAL binary attachments (so public/private URL problem is gone)
    ✅ now=False so API won't crash if SMTP is down (email stays queued)
    ✅ Creates Notification Log
    """
    setup = None
    if getattr(msg, "edi_setup", None):
        setup = frappe.get_doc("EDI Setup Registeration", msg.edi_setup)

    to_emails = _split_emails(getattr(setup, "email_id", None) if setup else getattr(msg, "email_to", None))
    cc_emails = _split_emails(getattr(setup, "cc_email", None) if setup else None)
    bcc_emails = _split_emails(getattr(setup, "bcc_email", None) if setup else None)

    if not to_emails:
        frappe.get_doc({
            "doctype": "Notification Log",
            "subject": f"EDI Email Skipped (No Recipients) | {msg.edi_file_name or msg.name}",
            "type": "Alert",
            "document_type": "EDI MSG",
            "document_name": msg.name,
            "from_user": "Administrator",
        }).insert(ignore_permissions=True)
        return {"ok": False, "reason": "no_recipients"}

    subject = (getattr(setup, "subject_email", None) if setup else None) or (msg.edi_file_name or msg.name or "EDI Message")
    body = (getattr(setup, "body_email", None) if setup else None) or "Please find the attached EDI file."
    body = _sanitize_email_html(body)

    # Build binary attachments from all files attached to this EDI MSG
    attachments = []
    try:
        file_rows = frappe.get_all(
            "File",
            filters={"attached_to_doctype": "EDI MSG", "attached_to_name": msg.name},
            fields=["name"],
            order_by="creation desc",
        )
        for f in file_rows:
            fdoc = frappe.get_doc("File", f.name)
            attachments.append({
                "fname": fdoc.file_name,
                "fcontent": fdoc.get_content(),
            })
    except Exception:
        frappe.log_error(frappe.get_traceback(), "EDI EMAIL ATTACHMENT BUILD FAILED")

    # Queue email (no immediate SMTP connect)
    frappe.sendmail(
        recipients=to_emails,
        cc=cc_emails or None,
        bcc=bcc_emails or None,
        subject=subject,
        message=body,
        attachments=attachments or None,
        reference_doctype="EDI MSG",
        reference_name=msg.name,
        now=False,              # ✅ IMPORTANT
        with_container=False,   # ✅ reduces premailer/css issues
    )

    frappe.get_doc({
        "doctype": "Notification Log",
        "subject": f"EDI Email Queued | {msg.edi_file_name or msg.name}",
        "type": "Alert",
        "document_type": "EDI MSG",
        "document_name": msg.name,
        "from_user": "Administrator",
    }).insert(ignore_permissions=True)

    return {"ok": True, "queued": True}


# =========================================================
# Create EDI MSG batch (IN/OUT) + attach file + email trigger
# =========================================================

def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag, movement_label=None, fallback_datetime=None):
    """
    ✅ Behavior:
    - If forced_timings_of_codeco is set -> use it
    - Else if doc_dt exists -> use it
    - Else -> use fallback_datetime (from process_one_setup)
    - Else -> setup_doc.to_next_execution_timing
    - Else -> now_datetime()
    """
    if not codeco_docs:
        return None

    now = now_datetime()
    edi_format = get_edi_format_from_setup(setup_doc)

    first_doc = codeco_docs[0]
    doc_dt = combine_date_time(getattr(first_doc, "date", None), getattr(first_doc, "time", None))

    forced_dt = getattr(setup_doc, "forced_timings_of_codeco", None)

    base_event_dt = (
        forced_dt
        or getattr(setup_doc, "to_next_execution_timing", None)
        or fallback_datetime
        or now
    )

    if (in_out_flag or "").upper() == "IN":
        movement_type_header = "Gate In"
    else:
        movement_type_header = movement_label or "Gate Out"

    sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
    receivers_id = getattr(setup_doc, "receivers_id", "") or (getattr(setup_doc, "shipping_line", None) or "RECEIVER")
    receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

    msg = frappe.get_doc({
        "doctype": "EDI MSG",
        "edi_setup": setup_doc.name,
        "shipping_line": setup_doc.shipping_line,
        "in_out": in_out_flag,
        "movement_type": movement_type_header,
        "movement": movement_label or "",
        "source_doctype": "",
        "source_document": "",
        "event_datetime": base_event_dt,
        "status": "Pending",
        "sync_time": now,
        "edi_file_format": edi_format,
        "email_to": getattr(setup_doc, "email_id", None),

        "unb_syntax": "UNOA:2",
        "unb_datetime": base_event_dt,
        "unb_sender": sender_id,
        "unb_receiver": receivers_id,
        "unb_app_ref": "CODECO",

        "party_id": receiver_code,
        "code_list_qualifier": "160",
        "code_list_agency": "ZZZ",
    })

    if forced_dt:
        msg.codeco_forced_datetime = forced_dt

    for doc in codeco_docs:
        # OUT + movement_label => include only matching rows
        if (in_out_flag or "").upper() == "OUT" and movement_label is not None:
            if ((getattr(doc, "movement", "") or "").strip() or "") != movement_label:
                continue

        child_row = make_container_row_from_codeco(doc, in_out_flag)
        if not child_row:
            continue

        msg.append("containers", child_row)

    if not msg.containers:
        return None

    msg.number_of_eqdcontainers = len(msg.containers or [])
    msg.insert(ignore_permissions=True, ignore_links=True)

    generate_and_attach_edi_file(msg)

    # ✅ Trigger email automatically
    try:
        send_edi_email_and_notify(msg)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "EDI EMAIL TRIGGER FAILED")

    return msg


# =========================================================
# Scheduler Window Logic
# =========================================================

def _get_interval_delta(setup_doc):
    freq = cint(getattr(setup_doc, "custom_frequency_in_a_day", 1)) or 1
    try:
        hours = 24.0 / float(freq)
    except ZeroDivisionError:
        hours = 24.0
    return timedelta(hours=hours)


def process_one_setup(setup_doc):
    now = now_datetime()
    created_msgs = []

    in_flag = getattr(setup_doc, "in", 0)
    out_flag = getattr(setup_doc, "out", 0)

    if not in_flag and not out_flag:
        return created_msgs

    interval = _get_interval_delta(setup_doc)
    last_sync = getattr(setup_doc, "last_sync_time", None)

    if last_sync:
        from_dt = last_sync
        to_dt = from_dt + interval
    else:
        to_dt = now
        from_dt = to_dt - interval

    # not yet time
    if now < to_dt:
        setup_doc.to_next_execution_timing = to_dt
        setup_doc.save(ignore_permissions=True)
        return created_msgs

    filters_base = {"shipping_line": setup_doc.shipping_line}
    in_filters = filters_base.copy()
    out_filters = filters_base.copy()

    # date filter (broad), then time-window filter precisely
    date_range = [from_dt.date().isoformat(), to_dt.date().isoformat()]
    in_filters["date"] = ["between", date_range]
    out_filters["date"] = ["between", date_range]

    in_rows = []
    out_rows = []

    if in_flag:
        in_rows = frappe.get_all("CODECO IN", filters=in_filters, fields=["name"], order_by="date asc, time asc")
    if out_flag:
        out_rows = frappe.get_all("CODECO OUT", filters=out_filters, fields=["name"], order_by="date asc, time asc")

    def within_window_doc(doc):
        dt_val = combine_date_time(getattr(doc, "date", None), getattr(doc, "time", None))
        if not dt_val:
            return False
        return from_dt <= dt_val <= to_dt

    # IN docs
    in_docs = []
    if in_flag:
        in_docs_raw = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
        in_docs = [d for d in in_docs_raw if within_window_doc(d)]

    if in_docs:
        msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN", fallback_datetime=to_dt)
        if msg_in:
            created_msgs.append(msg_in.name)

    # OUT docs grouped by movement
    if out_flag:
        out_docs_raw = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]
        out_docs_window = [d for d in out_docs_raw if within_window_doc(d)]

        out_groups = {}
        for d in out_docs_window:
            label = ((getattr(d, "movement", "") or "").strip() or "Unknown")
            out_groups.setdefault(label, []).append(d)

        for label, docs in out_groups.items():
            msg_out = create_batch_edi_msg(setup_doc, docs, "OUT", movement_label=label, fallback_datetime=to_dt)
            if msg_out:
                created_msgs.append(msg_out.name)

    # update sync timings
    setup_doc.last_sync_time = to_dt
    setup_doc.to_next_execution_timing = to_dt + interval
    if hasattr(setup_doc, "last_execution_timing"):
        setup_doc.last_execution_timing = from_dt
    setup_doc.save(ignore_permissions=True)

    frappe.log_error(
        title="EDI SYNC DEBUG",
        message=(
            f"EDI SYNC | Setup: {setup_doc.name} | "
            f"window_from={from_dt} window_to={to_dt} | "
            f"IN_flag={in_flag} OUT_flag={out_flag} | "
            f"CREATED={len(created_msgs)}"
        ),
    )

    return created_msgs


# =========================================================
# ONE MASTER API (Scheduler + Manual + API)
# =========================================================

@frappe.whitelist()
def run_edi_sync():
    setups = frappe.get_all("EDI Setup Registeration", filters={"custom_enable": 1}, fields=["name"])

    summary = []
    total_msgs = 0

    for row in setups:
        try:
            setup_doc = frappe.get_doc("EDI Setup Registeration", row.name)
            created = process_one_setup(setup_doc)
            count = len(created)
            total_msgs += count
            summary.append(f"{row.name}: {count} EDI MSG created")

            if count:
                frappe.logger("edi_sync").info(
                    f"EDI Sync: {row.name} -> {count} EDI MSG created ({', '.join(created)})"
                )

        except Exception:
            frappe.log_error(title=f"EDI SYNC FAILED ({row.name})", message=frappe.get_traceback())
            summary.append(f"{row.name}: ERROR")

    frappe.log_error(
        title="EDI SYNC RUN COMPLETE",
        message=f"Total EDI MSG: {total_msgs}\n" + "\n".join(summary),
    )

    frappe.db.commit()
    return {"total_messages": total_msgs, "details": summary}


@frappe.whitelist()
def run_edi_sync_master():

    return run_edi_sync()


@frappe.whitelist()
def run_edi_sync_with_window():

    return run_edi_sync_master()
