# import frappe
# from datetime import datetime, timedelta
# from frappe.utils import now_datetime, cint

# def combine_date_time(date, time):
#     if not date or not time:
#         return None
#     dt_str = f"{date} {time}"
#     return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


# def format_unb_datetime(dt):
#     return dt.strftime("%Y%m%d:%H%M")


# def format_dtm_datetime(dt):
#     return dt.strftime("%Y%m%d%H%M")


# def make_control_ref(dt):
#     return dt.strftime("%y%m%d%H%M")


# def make_message_ref(dt):
#     return dt.strftime("%y%m%d%H")


# # =========================================================
# # Movement helpers
# # =========================================================
# def get_in_out_and_movement(doc):
#     if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
#         in_out = "IN"
#         if getattr(doc, "container_loading", None) == "Empty":
#             movement_type = "Gate In Empty"
#         else:
#             movement_type = "Gate In Full"
#         return in_out, movement_type

#     if doc.doctype in ("CODECO OUT", "Equipment Interchange OUT"):
#         in_out = "OUT"
#         movement = (getattr(doc, "movement", "") or "").strip()
#         if movement == "To Shipper":
#             movement_type = "Release to Shipper"
#         elif movement == "To Port":
#             if getattr(doc, "container_loading", None) == "Full":
#                 movement_type = "Shuttle to Port"
#             else:
#                 movement_type = "Gate Out Empty"
#         else:
#             movement_type = None
#         return in_out, movement_type

#     return None, None


# def get_edi_format_from_setup(setup_doc):
#     if getattr(setup_doc, "export", None) == "Export .EDI":
#         return "EDI"
#     if getattr(setup_doc, "export", None) == "Export .TXT":
#         return "TXT"
#     return "EDI"


# # =========================================================
# # CODECO segment value helpers
# # =========================================================
# def _derive_status_code_raw(doc, in_out_flag):
#     status = (getattr(doc, "status", "") or "").lower()

#     if "export" in status:
#         return "2"  # shipping line supplied
#     if "import" in status:
#         return "3"  # shipper supplied
#     if "trans" in status:
#         return "4"  # terminal supplied / transshipment

#     # fallback by direction
#     if in_out_flag == "OUT":
#         return "2"
#     if in_out_flag == "IN":
#         return "3"

#     return "2"


# def derive_iso_from_size_type(size, ctype):
#     size_str = (str(size) or "").strip().upper()
#     type_str = (ctype or "").strip().upper()

#     # already ISO?
#     if len(size_str) == 4 and any(ch.isalpha() for ch in size_str):
#         return size_str

#     if size_str.startswith("20"):
#         return "22G1"

#     if size_str.startswith("40"):
#         if "HC" in type_str:
#             return "45G1"
#         return "42G1"

#     return size_str or "22G1"


# def make_container_row_from_codeco(doc, in_out_flag):
#     container_no = getattr(doc, "container", None) or getattr(doc, "container_number", None)
#     if not container_no:
#         return None

#     base_size = getattr(doc, "container_size", "") or "20"
#     ctype = getattr(doc, "container_type", "") or ""
#     iso_size = derive_iso_from_size_type(base_size, ctype)

#     loading = getattr(doc, "container_loading", None)
#     if loading == "Empty":
#         full_empty_val = "4"
#     elif loading == "Full":
#         full_empty_val = "5"
#     else:
#         return None

#     damage_yes = getattr(doc, "damage_yes", 0) or 0
#     equipment_damage = "1" if damage_yes else ""

#     event_dt = combine_date_time(
#         getattr(doc, "date", None),
#         getattr(doc, "time", None),
#     )

#     location = getattr(doc, "location", "") or "SAJED"


#     vgm_val = (
#         getattr(doc, "vgm", None)
#         or getattr(doc, "weight", None)
#         or getattr(doc, "gross_weight", None)
#         or ""
#     )

#     row = {
#         "container_no": container_no,
#         "iso_size_type": iso_size,
#         "status_code_raw": _derive_status_code_raw(doc, in_out_flag),
#         "full_empty": full_empty_val,
#         "remarks": getattr(doc, "remark", "") or "",
#         "equipment_damage": equipment_damage,
#         "booking_no": getattr(doc, "booking_no", "") or "",
#         "event_datetime": event_dt,
#         "location_unlocode": location,
#         "location_function": "165",
#         "weight_uom": "KGM",
#         "mea_purpose": str(vgm_val).strip() if vgm_val is not None else "",
#     }

#     return row


# def _get_day_range(dt):
#     start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
#     end = start + timedelta(days=1) - timedelta(seconds=1)
#     return start, end


# def _generate_bgm_reference(in_out_flag, base_dt):
#     date_str = base_dt.strftime("%Y%m%d")
#     start, end = _get_day_range(base_dt)
#     existing_count = frappe.db.count(
#         "EDI MSG",
#         filters={
#             "in_out": in_out_flag,
#             "event_datetime": ["between", (start, end)],
#         },
#     )
#     seq = existing_count + 1
#     return f"{in_out_flag}{date_str}{seq:03d}"


# def _is_release_to_shipper(msg):
#     return ((msg.in_out or "").upper() == "OUT") and ((getattr(msg, "movement", "") or "").strip() == "To Shipper")


# # =========================================================
# # Build CODECO EDI
# # =========================================================
# def build_codeco_from_msg(msg):
#     containers = msg.containers or []

#     forced_dt = getattr(msg, "codeco_forced_datetime", None)

#     base_dt = forced_dt or msg.event_datetime or getattr(msg, "unb_datetime", None) or now_datetime()
#     unb_dt_str = format_unb_datetime(base_dt)

#     control_ref = make_control_ref(base_dt)
#     msg_ref = make_message_ref(base_dt)

#     syntax = msg.unb_syntax or "UNOA:2"
#     sender = msg.unb_sender or (msg.party_id or "SENDER")
#     receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

#     app_ref = msg.unb_app_ref or "CODECO"
#     msg_type = msg.unh_type or "CODECO"

#     # ✅ Release to Shipper behavior (OUT + movement=To Shipper)
#     release_to_shipper = _is_release_to_shipper(msg)

#     # UNH version
#     version = msg.unh_version or "D:95B:UN"
#     if release_to_shipper and ":SMDG16" not in version:
#         version = "D:95B:UN:SMDG16"

#     # BGM code
#     if release_to_shipper:
#         bgm_code = "34"  # ✅ required for Release to Shipper
#     else:
#         bgm_code = "34" if (msg.in_out or "").upper() == "IN" else "36"

#     bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
#     bgm_func = msg.bgm_func or 9

#     party_id = msg.party_id or receiver
#     qual = msg.code_list_qualifier or "160"
#     agency = msg.code_list_agency or "ZZZ"

#     lines = []
#     # keeping your existing UNB style:
#     lines.append(f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'")

#     unh_index = len(lines)
#     lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")
#     lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")
#     lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

#     for c in containers:
#         status_code = (c.status_code_raw or "").strip() or "2"
#         full_empty = (c.full_empty or "").strip()
#         iso = (c.iso_size_type or "").strip()

#         lines.append(f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'")

#         # booking reference (kept)
#         if c.booking_no:
#             lines.append(f"RFF+BN:{c.booking_no}'")

#         c_dt = c.event_datetime or base_dt
#         dtm_val = format_dtm_datetime(c_dt)
#         lines.append(f"DTM+7:{dtm_val}:203'")

#         # fixed location (kept)
#         lines.append("LOC+165+SAJED:139:6'")

#         # ✅ MEA rules:
#         # - Release to Shipper: ALWAYS send MEA+AAE+VGM+KGM:<value> (even 0)
#         # - Others: keep your current logic
#         if release_to_shipper:
#             vgm_val = (str(getattr(c, "mea_purpose", "") or "").strip() or "0")
#             lines.append(f"MEA+AAE+VGM+KGM:{vgm_val}'")
#         else:
#             if (msg.in_out or "").upper() == "OUT" and full_empty == "4":
#                 lines.append("MEA+AAE+VGM+KGM:0'")
#             elif getattr(c, "mea_purpose", ""):
#                 lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

#     cnt_val = len(containers)
#     lines.append(f"CNT+16:{cnt_val}'")

#     segments_between = len(lines) - unh_index + 1
#     lines.append(f"UNT+{segments_between}+{msg_ref}'")
#     lines.append(f"UNZ+1+{control_ref}'")

#     edi_text = "\n".join(lines)
#     return edi_text, control_ref, msg_ref, cnt_val, segments_between


# def generate_and_attach_edi_file(msg):
#     edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

#     prefix = "CODECO_IN" if (msg.in_out or "").upper() == "IN" else "CODECO_OUT"
#     base_name = f"{prefix}_{control_ref}"
#     ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"

#     msg.edi_content = edi_text
#     msg.edi_file_name = f"{base_name}{ext}"

#     msg.number_of_eqdcontainers = cnt_val
#     msg.unt_count = str(unt_count)
#     msg.number_of_messages = "1"
#     msg.interchange_control_reference = control_ref
#     msg.message_ref_ii = msg_ref

#     msg.status = "EDI Generated"

#     msg.unb_control_ref = control_ref
#     msg.unh_message_ref = msg_ref

#     msg.save(ignore_permissions=True)

#     file_doc = frappe.get_doc({
#         "doctype": "File",
#         "file_name": f"{base_name}{ext}",
#         "attached_to_doctype": "EDI MSG",
#         "attached_to_name": msg.name,
#         "content": edi_text,
#         "is_private": 1,
#     })
#     file_doc.insert(ignore_permissions=True)


# # =========================================================
# # Batch message creation
# # =========================================================
# def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag, movement_label=None, fallback_datetime=None):
#     """
#     - forced_timings_of_codeco -> use it
#     - else doc_dt
#     - else fallback_datetime (pass to_dt from process_one_setup)
#     - else to_next_execution_timing
#     - else now_datetime()
#     """
#     if not codeco_docs:
#         return None

#     now = now_datetime()
#     edi_format = get_edi_format_from_setup(setup_doc)

#     first_doc = codeco_docs[0]
#     doc_dt = combine_date_time(
#         getattr(first_doc, "date", None),
#         getattr(first_doc, "time", None),
#     )

#     forced_dt = getattr(setup_doc, "forced_timings_of_codeco", None)

#     base_event_dt = (
#         forced_dt
#         or doc_dt
#         or fallback_datetime
#         or getattr(setup_doc, "to_next_execution_timing", None)
#         or now
#     )

#     # header movement type text
#     if (in_out_flag or "").upper() == "IN":
#         movement_type_header = "Gate In"
#     else:
#         movement_type_header = movement_label or "Gate Out"

#     sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
#     receivers_id = getattr(setup_doc, "receivers_id", "") or (getattr(setup_doc, "shipping_line", None) or "RECEIVER")
#     receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

#     msg = frappe.get_doc({
#         "doctype": "EDI MSG",
#         "edi_setup": setup_doc.name,
#         "shipping_line": setup_doc.shipping_line,
#         "in_out": in_out_flag,
#         "movement_type": movement_type_header,
#         "movement": movement_label or "",  # ✅ IMPORTANT (we use this in build_codeco_from_msg)
#         "source_doctype": "",
#         "source_document": "",
#         "event_datetime": base_event_dt,
#         "status": "Pending",
#         "sync_time": now,
#         "edi_file_format": edi_format,
#         "email_to": getattr(setup_doc, "email_id", None),
#         "unb_syntax": "UNOA:2",
#         "unb_datetime": base_event_dt,
#         "unb_sender": sender_id,
#         "unb_receiver": receivers_id,
#         "unb_app_ref": "CODECO",
#         "party_id": receiver_code,
#         "code_list_qualifier": "160",
#         "code_list_agency": "ZZZ",
#         # you can set default UNH version here if needed:
#         # "unh_version": "D:95B:UN",
#     })

#     if forced_dt:
#         msg.codeco_forced_datetime = forced_dt

#     for doc in codeco_docs:
#         # safety: keep only matching movement for OUT
#         if (in_out_flag or "").upper() == "OUT" and movement_label is not None:
#             if ((getattr(doc, "movement", "") or "").strip() or "") != movement_label:
#                 continue

#         child_row = make_container_row_from_codeco(doc, in_out_flag)
#         if not child_row:
#             continue
#         msg.append("containers", child_row)

#     if not msg.containers:
#         return None

#     msg.number_of_eqdcontainers = len(msg.containers or [])
#     msg.insert(ignore_permissions=True, ignore_links=True)

#     generate_and_attach_edi_file(msg)
#     return msg


# # =========================================================
# # Scheduler window logic
# # =========================================================
# def _get_interval_delta(setup_doc):
#     freq = cint(getattr(setup_doc, "custom_frequency_in_a_day", 1)) or 1
#     try:
#         hours = 24.0 / float(freq)
#     except ZeroDivisionError:
#         hours = 24.0
#     return timedelta(hours=hours)


# def process_one_setup(setup_doc):
#     now = now_datetime()
#     created_msgs = []

#     in_flag = getattr(setup_doc, "in", 0)
#     out_flag = getattr(setup_doc, "out", 0)

#     if not in_flag and not out_flag:
#         return created_msgs

#     interval = _get_interval_delta(setup_doc)
#     last_sync = getattr(setup_doc, "last_sync_time", None)

#     if last_sync:
#         from_dt = last_sync
#         to_dt = from_dt + interval
#     else:
#         to_dt = now
#         from_dt = to_dt - interval

#     if now < to_dt:
#         setup_doc.to_next_execution_timing = to_dt
#         setup_doc.save(ignore_permissions=True)
#         return created_msgs

#     filters_base = {"shipping_line": setup_doc.shipping_line}
#     in_filters = filters_base.copy()
#     out_filters = filters_base.copy()

#     date_range = [from_dt.date().isoformat(), to_dt.date().isoformat()]
#     in_filters["date"] = ["between", date_range]
#     out_filters["date"] = ["between", date_range]

#     in_rows = []
#     out_rows = []

#     if in_flag:
#         in_rows = frappe.get_all(
#             "CODECO IN",
#             filters=in_filters,
#             fields=["name"],
#             order_by="date asc, time asc",
#         )

#     if out_flag:
#         out_rows = frappe.get_all(
#             "CODECO OUT",
#             filters=out_filters,
#             fields=["name"],
#             order_by="date asc, time asc",
#         )

#     def within_window_doc(doc):
#         d = getattr(doc, "date", None)
#         t = getattr(doc, "time", None)
#         dt_val = combine_date_time(d, t)
#         if not dt_val:
#             return False
#         return from_dt <= dt_val <= to_dt

#     in_docs = []
#     if in_flag:
#         in_docs_raw = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
#         in_docs = [d for d in in_docs_raw if within_window_doc(d)]

#     if in_docs:
#         msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN", fallback_datetime=to_dt)
#         if msg_in:
#             created_msgs.append(msg_in.name)

#     out_groups = {}
#     if out_flag:
#         out_docs_raw = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]
#         out_docs_window = [d for d in out_docs_raw if within_window_doc(d)]

#         # group OUT by movement
#         for d in out_docs_window:
#             label = ((getattr(d, "movement", "") or "").strip() or "Unknown")
#             out_groups.setdefault(label, []).append(d)

#         for label, docs in out_groups.items():
#             msg_out = create_batch_edi_msg(setup_doc, docs, "OUT", movement_label=label, fallback_datetime=to_dt)
#             if msg_out:
#                 created_msgs.append(msg_out.name)

#     setup_doc.last_sync_time = to_dt
#     setup_doc.to_next_execution_timing = to_dt + interval
#     if hasattr(setup_doc, "last_execution_timing"):
#         setup_doc.last_execution_timing = from_dt
#     setup_doc.save(ignore_permissions=True)

#     debug_msg = (
#         f"EDI SYNC | Setup: {setup_doc.name} | "
#         f"window_from={from_dt} window_to={to_dt} | "
#         f"IN_flag={in_flag} OUT_flag={out_flag} | "
#         f"WIN_CODECO_IN={len(in_docs)} "
#         f"WIN_CODECO_OUT={sum(len(v) for v in (out_groups or {}).values()) if out_flag else 0}"
#     )
#     frappe.log_error(title="EDI SYNC DEBUG", message=debug_msg)

#     return created_msgs


# # =========================================================
# # Public whitelisted runners
# # =========================================================
# @frappe.whitelist()
# def run_edi_sync():
#     setups = frappe.get_all(
#         "EDI Setup Registeration",
#         filters={"custom_enable": 1},
#         fields=["name"],
#     )

#     summary = []
#     total_msgs = 0

#     for row in setups:
#         try:
#             setup_doc = frappe.get_doc("EDI Setup Registeration", row.name)
#             created = process_one_setup(setup_doc)
#             count = len(created)
#             total_msgs += count
#             summary.append(f"{row.name}: {count} EDI MSG created")

#             if count:
#                 frappe.logger("edi_sync").info(
#                     f"EDI Sync: {row.name} -> {count} EDI MSG created ({', '.join(created)})"
#                 )

#         except Exception:
#             frappe.log_error(
#                 title=f"EDI SYNC FAILED ({row.name})",
#                 message=frappe.get_traceback(),
#             )
#             summary.append(f"{row.name}: ERROR")

#     summary_msg = (
#         f"EDI SYNC RUN COMPLETE | total EDI MSG: {total_msgs}\n"
#         + "\n".join(summary)
#     )
#     frappe.log_error(title="EDI SYNC DEBUG", message=summary_msg)

#     frappe.db.commit()
#     return {"total_messages": total_msgs, "details": summary}


# @frappe.whitelist()
# def run_edi_sync_with_window():
#     return run_edi_sync()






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


# =========================================================
# Movement helpers
# =========================================================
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


# =========================================================
# CODECO segment value helpers
# =========================================================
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

    vgm_val = (
        getattr(doc, "vgm", None)
        or getattr(doc, "weight", None)
        or getattr(doc, "gross_weight", None)
        or ""
    )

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
        "mea_purpose": str(vgm_val).strip() if vgm_val is not None else "",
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


def _is_release_to_shipper(msg):
    return ((msg.in_out or "").upper() == "OUT") and ((getattr(msg, "movement", "") or "").strip() == "To Shipper")


# =========================================================
# Build CODECO EDI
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

    # ✅ Release to Shipper behavior (OUT + movement=To Shipper)
    release_to_shipper = _is_release_to_shipper(msg)

    # UNH version
    version = msg.unh_version or "D:95B:UN"
    if release_to_shipper and ":SMDG16" not in version:
        version = "D:95B:UN:SMDG16"

    # BGM code
    if release_to_shipper:
        bgm_code = "34"  # ✅ required for Release to Shipper
    else:
        bgm_code = "34" if (msg.in_out or "").upper() == "IN" else "36"

    bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
    bgm_func = msg.bgm_func or 9

    party_id = msg.party_id or receiver
    qual = msg.code_list_qualifier or "160"
    agency = msg.code_list_agency or "ZZZ"

    lines = []
    # keeping your existing UNB style:
    lines.append(f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'")

    unh_index = len(lines)
    lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")
    lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")
    lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

    # L modified: ESL special EQD format rule added (fix indentation + remove nested loop)
    is_esl = (msg.shipping_line or "").strip().upper() == "ESL"

    for c in containers:
        status_code = (c.status_code_raw or "").strip() or "2"
        full_empty = (c.full_empty or "").strip()
        iso = (c.iso_size_type or "").strip()

        # L modified: ESL IN + Empty => status blank => EQD = 5+++4
        if is_esl and (msg.in_out or "").upper() == "IN" and full_empty == "4":
            lines.append(f"EQD+CN+{c.container_no}+{iso}:102:5+++{full_empty}'")
        else:
            lines.append(f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'")

        # booking reference (kept)
        if c.booking_no:
            lines.append(f"RFF+BN:{c.booking_no}'")

        c_dt = c.event_datetime or base_dt
        dtm_val = format_dtm_datetime(c_dt)
        lines.append(f"DTM+7:{dtm_val}:203'")

        # fixed location (kept)
        lines.append("LOC+165+SAJED:139:6'")

        # ✅ MEA rules:
        # - Release to Shipper: ALWAYS send MEA+AAE+VGM+KGM:<value> (even 0)
        # - Others: keep your current logic
        if release_to_shipper:
            vgm_val = (str(getattr(c, "mea_purpose", "") or "").strip() or "0")
            lines.append(f"MEA+AAE+VGM+KGM:{vgm_val}'")
        else:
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
# Batch message creation
# =========================================================
def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag, movement_label=None, fallback_datetime=None):
    """
    - forced_timings_of_codeco -> use it
    - else doc_dt
    - else fallback_datetime (pass to_dt from process_one_setup)
    - else to_next_execution_timing
    - else now_datetime()
    """
    if not codeco_docs:
        return None

    now = now_datetime()
    edi_format = get_edi_format_from_setup(setup_doc)

    first_doc = codeco_docs[0]
    doc_dt = combine_date_time(
        getattr(first_doc, "date", None),
        getattr(first_doc, "time", None),
    )

    forced_dt = getattr(setup_doc, "forced_timings_of_codeco", None)

    base_event_dt = (
        forced_dt
        or doc_dt
        or fallback_datetime
        or getattr(setup_doc, "to_next_execution_timing", None)
        or now
    )

    # L modified: keep forced_timings_of_codeco & to_next_execution_timing always synced in THIS script
    if forced_dt:
        setup_doc.to_next_execution_timing = forced_dt
    elif getattr(setup_doc, "to_next_execution_timing", None) and not forced_dt:
        setup_doc.forced_timings_of_codeco = setup_doc.to_next_execution_timing

    # header movement type text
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
        "movement": movement_label or "",  # ✅ IMPORTANT (we use this in build_codeco_from_msg)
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
        # you can set default UNH version here if needed:
        # "unh_version": "D:95B:UN",
    })

    if forced_dt:
        msg.codeco_forced_datetime = forced_dt

    for doc in codeco_docs:
        # safety: keep only matching movement for OUT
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
    return msg


# =========================================================
# Scheduler window logic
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

    if now < to_dt:
        setup_doc.to_next_execution_timing = to_dt
        # L modified: keep forced_timings_of_codeco synced when scheduler sets to_next_execution_timing
        setup_doc.forced_timings_of_codeco = to_dt
        setup_doc.save(ignore_permissions=True)
        return created_msgs

    filters_base = {"shipping_line": setup_doc.shipping_line}
    in_filters = filters_base.copy()
    out_filters = filters_base.copy()

    date_range = [from_dt.date().isoformat(), to_dt.date().isoformat()]
    in_filters["date"] = ["between", date_range]
    out_filters["date"] = ["between", date_range]

    in_rows = []
    out_rows = []

    if in_flag:
        in_rows = frappe.get_all(
            "CODECO IN",
            filters=in_filters,
            fields=["name"],
            order_by="date asc, time asc",
        )

    if out_flag:
        out_rows = frappe.get_all(
            "CODECO OUT",
            filters=out_filters,
            fields=["name"],
            order_by="date asc, time asc",
        )

    def within_window_doc(doc):
        d = getattr(doc, "date", None)
        t = getattr(doc, "time", None)
        dt_val = combine_date_time(d, t)
        if not dt_val:
            return False
        return from_dt <= dt_val <= to_dt

    in_docs = []
    if in_flag:
        in_docs_raw = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
        in_docs = [d for d in in_docs_raw if within_window_doc(d)]

    if in_docs:
        msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN", fallback_datetime=to_dt)
        if msg_in:
            created_msgs.append(msg_in.name)

    out_groups = {}
    if out_flag:
        out_docs_raw = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]
        out_docs_window = [d for d in out_docs_raw if within_window_doc(d)]

        # group OUT by movement
        for d in out_docs_window:
            label = ((getattr(d, "movement", "") or "").strip() or "Unknown")
            out_groups.setdefault(label, []).append(d)

        for label, docs in out_groups.items():
            msg_out = create_batch_edi_msg(setup_doc, docs, "OUT", movement_label=label, fallback_datetime=to_dt)
            if msg_out:
                created_msgs.append(msg_out.name)

    setup_doc.last_sync_time = to_dt
    setup_doc.to_next_execution_timing = to_dt + interval
    # L modified: always sync forced_timings_of_codeco with to_next_execution_timing here too
    setup_doc.forced_timings_of_codeco = setup_doc.to_next_execution_timing

    if hasattr(setup_doc, "last_execution_timing"):
        setup_doc.last_execution_timing = from_dt
    setup_doc.save(ignore_permissions=True)

    debug_msg = (
        f"EDI SYNC | Setup: {setup_doc.name} | "
        f"window_from={from_dt} window_to={to_dt} | "
        f"IN_flag={in_flag} OUT_flag={out_flag} | "
        f"WIN_CODECO_IN={len(in_docs)} "
        f"WIN_CODECO_OUT={sum(len(v) for v in (out_groups or {}).values()) if out_flag else 0}"
    )
    frappe.log_error(title="EDI SYNC DEBUG", message=debug_msg)

    return created_msgs


# =========================================================
# Public whitelisted runners
# =========================================================
@frappe.whitelist()
def run_edi_sync():
    setups = frappe.get_all(
        "EDI Setup Registeration",
        filters={"custom_enable": 1},
        fields=["name"],
    )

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
            frappe.log_error(
                title=f"EDI SYNC FAILED ({row.name})",
                message=frappe.get_traceback(),
            )
            summary.append(f"{row.name}: ERROR")

    summary_msg = (
        f"EDI SYNC RUN COMPLETE | total EDI MSG: {total_msgs}\n"
        + "\n".join(summary)
    )
    frappe.log_error(title="EDI SYNC DEBUG", message=summary_msg)

    frappe.db.commit()
    return {"total_messages": total_msgs, "details": summary}


@frappe.whitelist()
def run_edi_sync_with_window():
    return run_edi_sync()
