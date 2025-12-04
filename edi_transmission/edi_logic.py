# import frappe
# from datetime import datetime
# from frappe.utils import now_datetime


# # ----------------- helpers: datetime ----------------- #

# def combine_date_time(date, time):
#     """CODECO date (Date) + time (Time) -> single Python datetime"""
#     if not date or not time:
#         return None
#     dt_str = f"{date} {time}"
#     # Frappe date = YYYY-MM-DD, time = HH:MM:SS
#     return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


# def format_unb_datetime(dt):
#     """UNB me CCYYMMDD:HHMM format"""
#     return dt.strftime("%Y%m%d:%H%M")


# def format_dtm_datetime(dt):
#     """DTM+7 me CCYYMMDDHHMM format"""
#     return dt.strftime("%Y%m%d%H%M")


# # ----------------- helpers: mapping ----------------- #

# def get_in_out_and_movement(doc):
#     """
#     Return tuple: (in_out, movement_type)
#     in_out: "IN" or "OUT"
#     movement_type: basic text for info
#     Works for: CODECO IN / CODECO OUT (ya future me EIR, agar chaho)
#     """

#     # GATE IN
#     if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
#         in_out = "IN"
#         if getattr(doc, "container_loading", None) == "Empty":
#             movement_type = "Gate In Empty"
#         else:
#             movement_type = "Gate In Full"
#         return in_out, movement_type

#     # GATE OUT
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
#     """EDI Setup Registeration ke export field se .edi /.txt decide"""
#     if setup_doc.export == "Export .EDI":
#         return "EDI"
#     if setup_doc.export == "Export .TXT":
#         return "TXT"
#     return "EDI"


# # ---------- child row builder: CODECO IN/OUT -> Container List row ---------- #

# def _derive_status_code_raw(doc, in_out_flag):
#     """
#     Container List description:
#       2 = Export
#       3 = Import
#       4 = Transshipment
#     Try to derive from doc.status ya direction se.
#     """
#     status = (getattr(doc, "status", "") or "").lower()

#     if "export" in status:
#         return "2"
#     if "import" in status:
#         return "3"
#     if "trans" in status:
#         return "4"

#     # fallback by direction
#     if in_out_flag == "OUT":
#         return "2"     # export / gate-out
#     if in_out_flag == "IN":
#         return "3"     # import / gate-in

#     return "2"


# def make_container_row_from_codeco(doc, in_out_flag):
#     """
#     Map CODECO IN / CODECO OUT -> Container List child row fields.
#     Safe mapping: agar mandatory values nahi milti to None return karega.
#     """

#     # container_no mandatory hai
#     container_no = getattr(doc, "container", None)
#     if not container_no:
#         return None

#     # ISO size: Container List me required hai
#     iso_size = getattr(doc, "container_size", "") or "20"

#     # full / empty indicator: 4 = Empty, 5 = Full
#     loading = getattr(doc, "container_loading", None)
#     if loading == "Empty":
#         full_empty_val = "4"
#     elif loading == "Full":
#         full_empty_val = "5"
#     else:
#         # mandatory field hai, value nahi mili to skip row
#         return None

#     # damage flag: 1 if any damage present
#     damage_yes = getattr(doc, "damage_yes", 0) or 0
#     equipment_damage = "1" if damage_yes else ""

#     # CODECO IN/OUT pe date + time se event dt
#     event_dt = combine_date_time(
#         getattr(doc, "date", None),
#         getattr(doc, "time", None),
#     )

#     # location: CODECO IN me 'location' field hai, OUT me ho sakta hai ya nahi
#     location = getattr(doc, "location", "") or ""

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
#         "location_function": "165",  # Activity Location
#         "weight_uom": "KGM",
#         # mea_qualifier default VGM (doctype me hi default hai)
#         # VGM (mea_purpose) agar kisi field se mile to yaha map kar sakte ho
#         "mea_purpose": "",
#     }

#     return row


# # ----------------- CODECO builder ----------------- #

# def build_codeco_from_msg(msg):
#     """
#     EDI MSG + child containers -> CODECO string
#     Returns: (edi_text, control_ref, msg_ref, cnt_value, unt_count)
#     """

#     containers = msg.containers or []

#     # UNB datetime
#     base_dt = msg.unb_datetime or msg.event_datetime or now_datetime()
#     unb_dt_str = format_unb_datetime(base_dt)

#     # defaults / fallbacks
#     syntax = msg.unb_syntax or "UNOA:2"

#     # sender/receiver:
#     #  - sender: msg.unb_sender OR party_id OR "SENDER"
#     #  - receiver: msg.unb_receiver OR shipping_line OR "RECEIVER"
#     sender = msg.unb_sender or (msg.party_id or "SENDER")
#     receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

#     control_ref = msg.unb_control_ref or msg.name
#     app_ref = msg.unb_app_ref or "CODECO"

#     msg_ref = msg.unh_message_ref or msg.name
#     msg_type = msg.unh_type or "CODECO"
#     version = msg.unh_version or "D:95B:UN"

#     # BGM code from IN/OUT agar field blank hai
#     bgm_code = msg.bgm_code
#     if not bgm_code:
#         bgm_code = "34" if msg.in_out == "IN" else "36"
#     bgm_ref = msg.bgm_ref or msg.source_document or msg.name
#     bgm_func = msg.bgm_func or 9

#     party_id = msg.party_id or sender
#     qual = msg.code_list_qualifier or "160"
#     agency = msg.code_list_agency or "ZZZ"

#     lines = []

#     # UNB
#     lines.append(
#         f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'"
#     )

#     unh_index = len(lines)  # UNH ka position remember for UNT count

#     # UNH
#     lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")

#     # BGM
#     lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")

#     # NAD
#     lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

#     # Containers (EQD/DTM/LOC/MEA/RFF)
#     for c in containers:
#         status_code = (c.status_code_raw or "").strip() or "2"
#         full_empty = (c.full_empty or "").strip()
#         iso = (c.iso_size_type or "").strip()

#         # EQD
#         eqd = f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'"
#         lines.append(eqd)

#         # RFF only if booking no and container full
#         if c.booking_no and full_empty == "5":
#             lines.append(f"RFF+BN:{c.booking_no}'")

#         # DTM
#         c_dt = c.event_datetime or msg.event_datetime or base_dt
#         dtm_val = format_dtm_datetime(c_dt)
#         lines.append(f"DTM+7:{dtm_val}:203'")

#         # LOC
#         if c.location_unlocode:
#             lines.append(f"LOC+165+{c.location_unlocode}:139:6'")

#         # MEA (VGM) if weight provided
#         if c.mea_purpose:
#             lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

#     # CNT
#     cnt_val = len(containers)
#     lines.append(f"CNT+16:{cnt_val}'")

#     # UNT – segments from UNH to UNT inclusive
#     segments_between = len(lines) - unh_index + 1  # +1 UNT itself
#     lines.append(f"UNT+{segments_between}+{msg_ref}'")

#     # UNZ
#     lines.append(f"UNZ+1+{control_ref}'")

#     edi_text = "\n".join(lines)
#     return edi_text, control_ref, msg_ref, cnt_val, segments_between


# def generate_and_attach_edi_file(msg):
#     """
#     - build CODECO text
#     - update EDI MSG meta fields
#     - create File attachment on EDI MSG
#     """

#     edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

#     # update EDI MSG fields
#     msg.edi_content = edi_text
#     ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"
#     msg.edi_file_name = f"{msg.name}{ext}"

#     msg.number_of_eqdcontainers = cnt_val
#     msg.unt_count = str(unt_count)
#     msg.number_of_messages = "1"
#     msg.interchange_control_reference = control_ref
#     msg.message_ref_ii = msg_ref

#     msg.status = "EDI Generated"

#     # ensure UNB/UNH meta saved back
#     if not msg.unb_control_ref:
#         msg.unb_control_ref = control_ref
#     if not msg.unh_message_ref:
#         msg.unh_message_ref = msg_ref

#     msg.save(ignore_permissions=True)

#     # File attachment
#     file_doc = frappe.get_doc({
#         "doctype": "File",
#         "file_name": msg.edi_file_name,
#         "attached_to_doctype": "EDI MSG",
#         "attached_to_name": msg.name,
#         "content": edi_text,
#         "is_private": 1,
#     })
#     file_doc.insert(ignore_permissions=True)


# # ---------- core: ek EDI MSG (batch) banao & containers append karo ---------- #

# def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag):
#     """
#     Given:
#       - setup_doc: EDI Setup Registeration
#       - codeco_docs: list of CODECO IN / CODECO OUT docs (all IN or all OUT)
#       - in_out_flag: "IN" or "OUT"
#     Create ONE EDI MSG and append all containers as child rows.
#     Then generate CODECO text + attachment.
#     """

#     if not codeco_docs:
#         return None

#     now = now_datetime()
#     edi_format = get_edi_format_from_setup(setup_doc)

#     # Header movement type generic rakh rahe hain
#     movement_type_header = None
#     if in_out_flag == "IN":
#         movement_type_header = "Gate In Full"
#     elif in_out_flag == "OUT":
#         movement_type_header = "Gate Out Full"

#     msg = frappe.get_doc({
#         "doctype": "EDI MSG",

#         "edi_setup": setup_doc.name,
#         "shipping_line": setup_doc.shipping_line,
#         "in_out": in_out_flag,
#         "movement_type": movement_type_header,

#         "source_doctype": "",
#         "source_document": "",
#         "event_datetime": now,

#         "status": "Pending",
#         "sync_time": now,
#         "edi_file_format": edi_format,
#         "email_to": setup_doc.email_id,
#     })

#     # child rows append
#     for doc in codeco_docs:
#         child_row = make_container_row_from_codeco(doc, in_out_flag)
#         if not child_row:
#             continue  # mandatory data missing => skip this CODECO row
#         msg.append("containers", child_row)

#     # agar valid containers hi nahi bane to EDI MSG banana ka fayda nahi
#     if not msg.containers:
#         return None

#     # CNT ke liye count (also stored in doc)
#     msg.number_of_eqdcontainers = len(msg.containers or [])

#     # ⬇⬇ IMPORTANT CHANGE: ignore_links=True to skip Container link validation ⬇⬇
#     msg.insert(ignore_permissions=True, ignore_links=True)
#     generate_and_attach_edi_file(msg)

#     return msg


# # ---------- STEP: process ONE setup row ---------- #

# def process_one_setup(setup_doc):
#     """
#     - given one EDI Setup Registeration doc
#     - us shipping_line ke saare *naye* CODECO IN/OUT nikaalo (last_sync_time ke baad)
#     - IN ke liye ek EDI MSG, OUT ke liye ek EDI MSG (max 2 per run)
#     - har EDI MSG ke containers table me saare containers daalo
#     - CODECO generate + attach karo
#     - last_sync_time update karo
#     """

#     now = now_datetime()
#     created_msgs = []

#     # yaha docstatus filter HATA diya – ab Draft & Submitted dono uthenge
#     base_filters = {
#         "shipping_line": setup_doc.shipping_line,
#     }

#     in_filters = base_filters.copy()
#     out_filters = base_filters.copy()

#     # last_sync_time filter (duplicates avoid) – agar clear karoge to sab uthega
#     if setup_doc.last_sync_time:
#         extra = (">", setup_doc.last_sync_time)
#         in_filters["modified"] = extra
#         out_filters["modified"] = extra

#     # CODECO IN / CODECO OUT se data uthao
#     in_rows = frappe.get_all(
#         "CODECO IN",
#         filters=in_filters,
#         fields=["name"],
#         order_by="modified asc",
#     )

#     out_rows = frappe.get_all(
#         "CODECO OUT",
#         filters=out_filters,
#         fields=["name"],
#         order_by="modified asc",
#     )

#     # Debug log – short title, long message
#     debug_msg = (
#         f"EDI SYNC | Setup: {setup_doc.name} | "
#         f"last_sync_time={setup_doc.last_sync_time} | "
#         f"filters={base_filters} | "
#         f"CODECO IN: {len(in_rows)} | CODECO OUT: {len(out_rows)}"
#     )
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=debug_msg,
#     )

#     # docs load
#     in_docs = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
#     out_docs = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]

#     # IN batch -> one EDI MSG
#     if in_docs:
#         msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN")
#         if msg_in:
#             created_msgs.append(msg_in.name)

#     # OUT batch -> one EDI MSG
#     if out_docs:
#         msg_out = create_batch_edi_msg(setup_doc, out_docs, "OUT")
#         if msg_out:
#             created_msgs.append(msg_out.name)

#     # last_sync_time update
#     setup_doc.last_sync_time = now
#     setup_doc.save(ignore_permissions=True)

#     return created_msgs


# # ---------- MAIN: called by scheduler / server script ---------- #

# @frappe.whitelist()
# def run_edi_sync():
#     setups = frappe.get_all("EDI Setup Registeration", fields=["name"])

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
#             # traceback as message, fixed short title
#             frappe.log_error(
#                 title=f"EDI SYNC FAILED ({row.name})",
#                 message=frappe.get_traceback(),
#             )
#             summary.append(f"{row.name}: ERROR")

#     # overall summary log
#     summary_msg = (
#         f"EDI SYNC RUN COMPLETE | total EDI MSG: {total_msgs}\n"
#         + "\n".join(summary)
#     )
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=summary_msg,
#     )

#     frappe.db.commit()
#     return {"total_messages": total_msgs, "details": summary}












# SECOND ------------

# edi_file_generation/edi_file_generation/edi_sync.py

# import frappe
# from datetime import datetime, timedelta
# from frappe.utils import now_datetime


# # ----------------- helpers: datetime ----------------- #

# def combine_date_time(date, time):
#     """CODECO date (Date) + time (Time) -> single Python datetime"""
#     if not date or not time:
#         return None
#     dt_str = f"{date} {time}"          # Frappe date = YYYY-MM-DD, time = HH:MM:SS
#     return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


# def format_unb_datetime(dt):
#     """UNB me CCYYMMDD:HHMM format"""
#     return dt.strftime("%Y%m%d:%H%M")


# def format_dtm_datetime(dt):
#     """DTM+7 me CCYYMMDDHHMM format"""
#     return dt.strftime("%Y%m%d%H%M")


# def make_control_ref(dt):
#     """UNB / UNZ reference: YYMMDDHHMM (10 digits)"""
#     return dt.strftime("%y%m%d%H%M")


# def make_message_ref(dt):
#     """UNH / UNT reference: YYMMDDHH (8 digits)"""
#     return dt.strftime("%y%m%d%H")


# # ----------------- helpers: mapping ----------------- #

# def get_in_out_and_movement(doc):
#     """
#     Return tuple: (in_out, movement_type)
#     in_out: "IN" or "OUT"
#     movement_type: basic text for info
#     Works for: CODECO IN / CODECO OUT (ya future me EIR, agar chaho)
#     """

#     # GATE IN
#     if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
#         in_out = "IN"
#         if getattr(doc, "container_loading", None) == "Empty":
#             movement_type = "Gate In Empty"
#         else:
#             movement_type = "Gate In Full"
#         return in_out, movement_type

#     # GATE OUT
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
#     """EDI Setup Registeration ke export field se .edi /.txt decide"""
#     if setup_doc.export == "Export .EDI":
#         return "EDI"
#     if setup_doc.export == "Export .TXT":
#         return "TXT"
#     return "EDI"


# # ---------- child row builder: CODECO IN/OUT -> Container List row ---------- #

# def _derive_status_code_raw(doc, in_out_flag):
#     """
#     Container List description:
#       2 = Export
#       3 = Import
#       4 = Transshipment
#     Try to derive from doc.status ya direction se.
#     """
#     status = (getattr(doc, "status", "") or "").lower()

#     if "export" in status:
#         return "2"
#     if "import" in status:
#         return "3"
#     if "trans" in status:
#         return "4"

#     # fallback by direction
#     if in_out_flag == "OUT":
#         return "2"     # export / gate-out
#     if in_out_flag == "IN":
#         return "3"     # import / gate-in

#     return "2"


# def _get_iso_code_from_container(container_no, fallback_iso):
#     """
#     Container master se ISO code try karenge.
#     Agar nahi mila to fallback_iso return.
#     """
#     if not container_no:
#         return fallback_iso

#     candidates = ["iso_code", "iso_size_type", "container_iso_code", "size", "container_size"]

#     try:
#         values = frappe.db.get_value("Container", container_no, candidates, as_dict=True)
#         if values:
#             for key in candidates:
#                 val = values.get(key)
#                 if val:
#                     return str(val)
#     except Exception:
#         pass

#     return fallback_iso


# def make_container_row_from_codeco(doc, in_out_flag):
#     """
#     Map CODECO IN / CODECO OUT -> Container List child row fields.
#     Safe mapping: agar mandatory values nahi milti to None return karega.
#     """

#     # container_no mandatory hai
#     container_no = getattr(doc, "container", None)
#     if not container_no:
#         return None

#     # ISO: first attempt from codeco container_size, then try Container master
#     base_iso = getattr(doc, "container_size", "") or "20"
#     iso_size = _get_iso_code_from_container(container_no, base_iso)

#     # full / empty indicator: 4 = Empty, 5 = Full
#     loading = getattr(doc, "container_loading", None)
#     if loading == "Empty":
#         full_empty_val = "4"
#     elif loading == "Full":
#         full_empty_val = "5"
#     else:
#         # mandatory field hai, value nahi mili to skip row
#         return None

#     # damage flag: 1 if any damage present
#     damage_yes = getattr(doc, "damage_yes", 0) or 0
#     equipment_damage = "1" if damage_yes else ""

#     # CODECO IN/OUT pe date + time se event dt
#     event_dt = combine_date_time(
#         getattr(doc, "date", None),
#         getattr(doc, "time", None),
#     )

#     # location: spec ke hisaab se constant SAJED
#     location = getattr(doc, "location", "") or "SAJED"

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
#         "location_function": "165",  # Activity Location
#         "weight_uom": "KGM",
#         "mea_purpose": "",
#     }

#     return row


# # ----------------- CODECO builder ----------------- #

# def _get_day_range(dt):
#     """given datetime -> (start_of_day, end_of_day)"""
#     start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
#     end = start + timedelta(days=1) - timedelta(seconds=1)
#     return start, end


# def _generate_bgm_reference(in_out_flag, base_dt):
#     """
#     BGM reference: <direction><YYYYMMDD><sequence>
#     Example: OUT20251202001
#     """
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


# def build_codeco_from_msg(msg):
#     """
#     EDI MSG + child containers -> CODECO string
#     Returns: (edi_text, control_ref, msg_ref, cnt_value, unt_count)
#     """

#     containers = msg.containers or []

#     # UNB / BGM datetime
#     base_dt = msg.event_datetime or now_datetime()
#     unb_dt_str = format_unb_datetime(base_dt)

#     # --------- refs from datetime as per spec --------- #
#     control_ref = make_control_ref(base_dt)   # YYMMDDHHMM
#     msg_ref = make_message_ref(base_dt)       # YYMMDDHH

#     # defaults / fallbacks
#     syntax = msg.unb_syntax or "UNOA:2"

#     # sender/receiver from EDI MSG (which came from Setup)
#     sender = msg.unb_sender or (msg.party_id or "SENDER")
#     receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

#     app_ref = msg.unb_app_ref or "CODECO"

#     msg_type = msg.unh_type or "CODECO"
#     version = msg.unh_version or "D:95B:UN"

#     # BGM code from IN/OUT agar field blank hai (34 = IN, 36 = OUT)
#     bgm_code = msg.bgm_code
#     if not bgm_code:
#         bgm_code = "34" if msg.in_out == "IN" else "36"

#     # BGM reference: OUT20251202001 etc.
#     bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
#     bgm_func = msg.bgm_func or 9

#     # NAD party id: receiver_code use kar rahe
#     party_id = msg.party_id or receiver
#     qual = msg.code_list_qualifier or "160"
#     agency = msg.code_list_agency or "ZZZ"

#     lines = []

#     # UNB
#     lines.append(
#         f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'"
#     )

#     unh_index = len(lines)  # UNH ka position remember for UNT count

#     # UNH
#     lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")

#     # BGM
#     lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")

#     # NAD
#     lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

#     # Containers (EQD/DTM/LOC/MEA/RFF)
#     for c in containers:
#         status_code = (c.status_code_raw or "").strip() or "2"
#         full_empty = (c.full_empty or "").strip()
#         iso = (c.iso_size_type or "").strip()

#         # EQD
#         eqd = f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'"
#         lines.append(eqd)

#         # RFF : booking number agar present
#         if c.booking_no:
#             lines.append(f"RFF+BN:{c.booking_no}'")

#         # DTM – container event datetime
#         c_dt = c.event_datetime or base_dt
#         dtm_val = format_dtm_datetime(c_dt)
#         lines.append(f"DTM+7:{dtm_val}:203'")

#         # LOC – constant SAJED:139:6
#         lines.append("LOC+165+SAJED:139:6'")

#         # MEA:
#         #  - OUT & Empty => VGM 0
#         #  - otherwise, agar mea_purpose set ho to use karo
#         if msg.in_out == "OUT" and full_empty == "4":
#             lines.append("MEA+AAE+VGM+KGM:0'")
#         elif getattr(c, "mea_purpose", ""):
#             lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

#     # CNT
#     cnt_val = len(containers)
#     lines.append(f"CNT+16:{cnt_val}'")

#     # UNT – segments from UNH to UNT inclusive
#     segments_between = len(lines) - unh_index + 1  # +1 UNT itself
#     lines.append(f"UNT+{segments_between}+{msg_ref}'")

#     # UNZ
#     lines.append(f"UNZ+1+{control_ref}'")

#     edi_text = "\n".join(lines)
#     return edi_text, control_ref, msg_ref, cnt_val, segments_between


# def generate_and_attach_edi_file(msg):
#     """
#     - build CODECO text
#     - update EDI MSG meta fields
#     - create File attachment on EDI MSG
#     """

#     edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

#     # update EDI MSG fields
#     msg.edi_content = edi_text
#     ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"
#     msg.edi_file_name = f"{msg.name}{ext}"

#     msg.number_of_eqdcontainers = cnt_val
#     msg.unt_count = str(unt_count)
#     msg.number_of_messages = "1"
#     msg.interchange_control_reference = control_ref
#     msg.message_ref_ii = msg_ref

#     msg.status = "EDI Generated"

#     # ensure UNB/UNH meta saved back
#     msg.unb_control_ref = control_ref
#     msg.unh_message_ref = msg_ref

#     msg.save(ignore_permissions=True)

#     # File attachment
#     file_doc = frappe.get_doc({
#         "doctype": "File",
#         "file_name": msg.edi_file_name,
#         "attached_to_doctype": "EDI MSG",
#         "attached_to_name": msg.name,
#         "content": edi_text,
#         "is_private": 1,
#     })
#     file_doc.insert(ignore_permissions=True)


# # ---------- core: ek EDI MSG (batch) banao & containers append karo ---------- #

# def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag):
#     """
#     Given:
#       - setup_doc: EDI Setup Registeration
#       - codeco_docs: list of CODECO IN / CODECO OUT docs (all IN or all OUT)
#       - in_out_flag: "IN" or "OUT"
#     Create ONE EDI MSG and append all containers as child rows.
#     Then generate CODECO text + attachment.
#     """

#     if not codeco_docs:
#         return None

#     now = now_datetime()
#     edi_format = get_edi_format_from_setup(setup_doc)

#     # base event datetime from first CODECO row
#     first_doc = codeco_docs[0]
#     base_event_dt = combine_date_time(
#         getattr(first_doc, "date", None),
#         getattr(first_doc, "time", None),
#     ) or now

#     # Header movement type generic rakh rahe hain
#     movement_type_header = "Gate In Full" if in_out_flag == "IN" else "Gate Out Full"

#     # Setup se UNB/NAD mapping
#     sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
#     receivers_id = getattr(setup_doc, "receivers_id", "") or (setup_doc.shipping_line or "RECEIVER")
#     receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

#     msg = frappe.get_doc({
#         "doctype": "EDI MSG",

#         # Setup & context
#         "edi_setup": setup_doc.name,
#         "shipping_line": setup_doc.shipping_line,
#         "in_out": in_out_flag,
#         "movement_type": movement_type_header,

#         "source_doctype": "",
#         "source_document": "",
#         "event_datetime": base_event_dt,

#         "status": "Pending",
#         "sync_time": now,
#         "edi_file_format": edi_format,
#         "email_to": setup_doc.email_id,

#         # UNB header fields
#         "unb_syntax": "UNOA:2",
#         "unb_datetime": base_event_dt,
#         "unb_sender": sender_id,
#         "unb_receiver": receivers_id,
#         "unb_app_ref": "CODECO",

#         # NAD fields
#         "party_id": receiver_code,
#         "code_list_qualifier": "160",
#         "code_list_agency": "ZZZ",
#     })

#     # child rows append
#     for doc in codeco_docs:
#         child_row = make_container_row_from_codeco(doc, in_out_flag)
#         if not child_row:
#             continue  # mandatory data missing => skip this CODECO row
#         msg.append("containers", child_row)

#     # agar valid containers hi nahi bane to EDI MSG banana ka fayda nahi
#     if not msg.containers:
#         return None

#     # CNT ke liye count (also stored in doc)
#     msg.number_of_eqdcontainers = len(msg.containers or [])

#     # insert first, then generate EDI + attachment
#     msg.insert(ignore_permissions=True, ignore_links=True)
#     generate_and_attach_edi_file(msg)

#     return msg


# # ---------- STEP: process ONE setup row ---------- #

# def process_one_setup(setup_doc):
#     """
#     - given one EDI Setup Registeration doc
#     - us shipping_line ke saare *naye* CODECO IN/OUT nikaalo (last_sync_time ke baad)
#     - agar setup.in = 1 -> IN ke liye ek EDI MSG
#     - agar setup.out = 1 -> OUT ke liye ek EDI MSG
#     - CODECO generate + attach karo
#     - last_sync_time update karo
#     """

#     now = now_datetime()
#     created_msgs = []

#     # flags safely (because 'in' keyword hai)
#     in_flag = getattr(setup_doc, "in", 0)
#     out_flag = getattr(setup_doc, "out", 0)

#     base_filters = {
#         "shipping_line": setup_doc.shipping_line,
#     }

#     in_filters = base_filters.copy()
#     out_filters = base_filters.copy()

#     # last_sync_time filter (duplicates avoid)
#     if setup_doc.last_sync_time:
#         extra = (">", setup_doc.last_sync_time)
#         in_filters["modified"] = extra
#         out_filters["modified"] = extra

#     # CODECO IN / CODECO OUT se data uthao sirf jab flag ON ho
#     in_rows = []
#     out_rows = []

#     if in_flag:
#         in_rows = frappe.get_all(
#             "CODECO IN",
#             filters=in_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     if out_flag:
#         out_rows = frappe.get_all(
#             "CODECO OUT",
#             filters=out_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     # Debug log – short title, long message
#     debug_msg = (
#         f"EDI SYNC | Setup: {setup_doc.name} | last_sync_time={setup_doc.last_sync_time} | "
#         f"filters={base_filters} | IN_flag={in_flag} OUT_flag={out_flag} | "
#         f"CODECO IN: {len(in_rows)} | CODECO OUT: {len(out_rows)}"
#     )
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=debug_msg,
#     )

#     # docs load
#     in_docs = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
#     out_docs = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]

#     # IN batch -> one EDI MSG
#     if in_docs:
#         msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN")
#         if msg_in:
#             created_msgs.append(msg_in.name)

#     # OUT batch -> one EDI MSG
#     if out_docs:
#         msg_out = create_batch_edi_msg(setup_doc, out_docs, "OUT")
#         if msg_out:
#             created_msgs.append(msg_out.name)

#     # last_sync_time update
#     setup_doc.last_sync_time = now
#     setup_doc.save(ignore_permissions=True)

#     return created_msgs


# # ---------- MAIN: called by scheduler / server script ---------- #

# @frappe.whitelist()
# def run_edi_sync():
#     setups = frappe.get_all("EDI Setup Registeration", fields=["name"])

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
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=summary_msg,
#     )

#     frappe.db.commit()
#     return {"total_messages": total_msgs, "details": summary}






















# # third 

# # edi_file_generation/edi_file_generation/edi_sync.py

# import frappe
# from datetime import datetime, timedelta
# from frappe.utils import now_datetime


# # ----------------- helpers: datetime ----------------- #

# def combine_date_time(date, time):
#     """CODECO date (Date) + time (Time) -> single Python datetime"""
#     if not date or not time:
#         return None
#     dt_str = f"{date} {time}"          # Frappe date = YYYY-MM-DD, time = HH:MM:SS
#     return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


# def format_unb_datetime(dt):
#     """UNB me CCYYMMDD:HHMM format"""
#     return dt.strftime("%Y%m%d:%H%M")


# def format_dtm_datetime(dt):
#     """DTM+7 me CCYYMMDDHHMM format"""
#     return dt.strftime("%Y%m%d%H%M")


# def make_control_ref(dt):
#     """UNB / UNZ reference: YYMMDDHHMM (10 digits)"""
#     return dt.strftime("%y%m%d%H%M")


# def make_message_ref(dt):
#     """UNH / UNT reference: YYMMDDHH (8 digits)"""
#     return dt.strftime("%y%m%d%H")


# # ----------------- helpers: mapping ----------------- #

# def get_in_out_and_movement(doc):
#     """
#     Return tuple: (in_out, movement_type)
#     in_out: "IN" or "OUT"
#     movement_type: basic text for info
#     Works for: CODECO IN / CODECO OUT (ya future me EIR, agar chaho)
#     """

#     # GATE IN
#     if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
#         in_out = "IN"
#         if getattr(doc, "container_loading", None) == "Empty":
#             movement_type = "Gate In Empty"
#         else:
#             movement_type = "Gate In Full"
#         return in_out, movement_type

#     # GATE OUT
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
#     """EDI Setup Registeration ke export field se .edi /.txt decide"""
#     if setup_doc.export == "Export .EDI":
#         return "EDI"
#     if setup_doc.export == "Export .TXT":
#         return "TXT"
#     return "EDI"


# # ---------- child row builder: CODECO IN/OUT -> Container List row ---------- #

# def _derive_status_code_raw(doc, in_out_flag):
#     """
#     Container List description:
#       2 = Export
#       3 = Import
#       4 = Transshipment
#     Try to derive from doc.status ya direction se.
#     """
#     status = (getattr(doc, "status", "") or "").lower()

#     if "export" in status:
#         return "2"
#     if "import" in status:
#         return "3"
#     if "trans" in status:
#         return "4"

#     # fallback by direction
#     if in_out_flag == "OUT":
#         return "2"     # export / gate-out
#     if in_out_flag == "IN":
#         return "3"     # import / gate-in

#     return "2"


# def derive_iso_from_size_type(size, ctype):
#     """
#     container_size (20 / 40 / 40HC etc) + container_type (GP / HC)
#     se standard ISO code banayenge:

#       20' GP  -> 22G1
#       40' GP  -> 42G1
#       40' HC  -> 45G1
#     agar already ISO format (4 chars, letter included) hai to use hi use karenge.
#     """
#     size_str = (str(size) or "").strip().upper()
#     type_str = (ctype or "").strip().upper()

#     # Agar already ISO jaisa lag raha hai (22G1, 45R1 etc) -> direct return
#     if len(size_str) == 4 and any(ch.isalpha() for ch in size_str):
#         return size_str

#     # Common mappings
#     if size_str.startswith("20"):
#         # 20GP / 20HC – shipping side tum mostly 22G1 use kar rahe ho
#         return "22G1"

#     if size_str.startswith("40"):
#         if "HC" in type_str:
#             return "45G1"   # 40 High Cube dry
#         # default 40GP
#         return "42G1"

#     # fallback – jo diya hai wahi
#     return size_str or "22G1"


# def make_container_row_from_codeco(doc, in_out_flag):
#     """
#     Map CODECO IN / CODECO OUT -> Container List child row fields.
#     Safe mapping: agar mandatory values nahi milti to None return karega.
#     """

#     # container_no mandatory hai
#     container_no = getattr(doc, "container", None)
#     if not container_no:
#         return None

#     # ISO: CODECO ke container_size + container_type se derive
#     base_size = getattr(doc, "container_size", "") or "20"
#     ctype = getattr(doc, "container_type", "") or ""
#     iso_size = derive_iso_from_size_type(base_size, ctype)

#     # full / empty indicator: 4 = Empty, 5 = Full
#     loading = getattr(doc, "container_loading", None)
#     if loading == "Empty":
#         full_empty_val = "4"
#     elif loading == "Full":
#         full_empty_val = "5"
#     else:
#         # mandatory field hai, value nahi mili to skip row
#         return None

#     # damage flag: 1 if any damage present
#     damage_yes = getattr(doc, "damage_yes", 0) or 0
#     equipment_damage = "1" if damage_yes else ""

#     # CODECO IN/OUT pe date + time se event dt
#     event_dt = combine_date_time(
#         getattr(doc, "date", None),
#         getattr(doc, "time", None),
#     )

#     # location: spec ke hisaab se constant SAJED
#     location = getattr(doc, "location", "") or "SAJED"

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
#         "location_function": "165",  # Activity Location
#         "weight_uom": "KGM",
#         "mea_purpose": "",
#     }

#     return row


# # ----------------- CODECO builder ----------------- #

# def _get_day_range(dt):
#     """given datetime -> (start_of_day, end_of_day)"""
#     start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
#     end = start + timedelta(days=1) - timedelta(seconds=1)
#     return start, end


# def _generate_bgm_reference(in_out_flag, base_dt):
#     """
#     BGM reference: <direction><YYYYMMDD><sequence>
#     Example: OUT20251202001
#     """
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


# def build_codeco_from_msg(msg):
#     """
#     EDI MSG + child containers -> CODECO string
#     Returns: (edi_text, control_ref, msg_ref, cnt_value, unt_count)
#     """

#     containers = msg.containers or []

#     # UNB / BGM datetime
#     base_dt = msg.event_datetime or now_datetime()
#     unb_dt_str = format_unb_datetime(base_dt)

#     # --------- refs from datetime as per spec --------- #
#     control_ref = make_control_ref(base_dt)   # YYMMDDHHMM
#     msg_ref = make_message_ref(base_dt)       # YYMMDDHH

#     # defaults / fallbacks
#     syntax = msg.unb_syntax or "UNOA:2"

#     # sender/receiver from EDI MSG (which came from Setup)
#     sender = msg.unb_sender or (msg.party_id or "SENDER")
#     receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

#     app_ref = msg.unb_app_ref or "CODECO"

#     msg_type = msg.unh_type or "CODECO"
#     version = msg.unh_version or "D:95B:UN"

#     # BGM code from IN/OUT agar field blank hai (34 = IN, 36 = OUT)
#     bgm_code = msg.bgm_code
#     if not bgm_code:
#         bgm_code = "34" if msg.in_out == "IN" else "36"

#     # BGM reference: OUT20251202001 etc.
#     bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
#     bgm_func = msg.bgm_func or 9

#     # NAD party id: receiver_code use kar rahe
#     party_id = msg.party_id or receiver
#     qual = msg.code_list_qualifier or "160"
#     agency = msg.code_list_agency or "ZZZ"

#     lines = []

#     # UNB
#     lines.append(
#         f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'"
#     )

#     unh_index = len(lines)  # UNH ka position remember for UNT count

#     # UNH
#     lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")

#     # BGM
#     lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")

#     # NAD
#     lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

#     # Containers (EQD/DTM/LOC/MEA/RFF)
#     for c in containers:
#         status_code = (c.status_code_raw or "").strip() or "2"
#         full_empty = (c.full_empty or "").strip()
#         iso = (c.iso_size_type or "").strip()

#         # EQD – now with proper ISO
#         eqd = f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'"
#         lines.append(eqd)

#         # RFF : booking number agar present
#         if c.booking_no:
#             lines.append(f"RFF+BN:{c.booking_no}'")

#         # DTM – container event datetime
#         c_dt = c.event_datetime or base_dt
#         dtm_val = format_dtm_datetime(c_dt)
#         lines.append(f"DTM+7:{dtm_val}:203'")

#         # LOC – constant SAJED:139:6
#         lines.append("LOC+165+SAJED:139:6'")

#         # MEA:
#         #  - OUT & Empty => VGM 0
#         #  - otherwise, agar mea_purpose set ho to use karo
#         if msg.in_out == "OUT" and full_empty == "4":
#             lines.append("MEA+AAE+VGM+KGM:0'")
#         elif getattr(c, "mea_purpose", ""):
#             lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

#     # CNT
#     cnt_val = len(containers)
#     lines.append(f"CNT+16:{cnt_val}'")

#     # UNT – segments from UNH to UNT inclusive
#     segments_between = len(lines) - unh_index + 1  # +1 UNT itself
#     lines.append(f"UNT+{segments_between}+{msg_ref}'")

#     # UNZ
#     lines.append(f"UNZ+1+{control_ref}'")

#     edi_text = "\n".join(lines)
#     return edi_text, control_ref, msg_ref, cnt_val, segments_between


# def generate_and_attach_edi_file(msg):
#     """
#     - build CODECO text
#     - update EDI MSG meta fields
#     - create File attachment on EDI MSG
#     """

#     edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

#     # file naming based on in_out + CODECO timing (control_ref)
#     prefix = "CODECO_IN" if msg.in_out == "IN" else "CODECO_OUT"
#     base_name = f"{prefix}_{control_ref}"
#     ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"

#     # update EDI MSG fields
#     msg.edi_content = edi_text
#     msg.edi_file_name = f"{base_name}{ext}"

#     msg.number_of_eqdcontainers = cnt_val
#     msg.unt_count = str(unt_count)
#     msg.number_of_messages = "1"
#     msg.interchange_control_reference = control_ref
#     msg.message_ref_ii = msg_ref

#     msg.status = "EDI Generated"

#     # ensure UNB/UNH meta saved back
#     msg.unb_control_ref = control_ref
#     msg.unh_message_ref = msg_ref

#     msg.save(ignore_permissions=True)

#     # File attachment
#     file_doc = frappe.get_doc({
#         "doctype": "File",
#         "file_name": f"{base_name}{ext}",
#         "attached_to_doctype": "EDI MSG",
#         "attached_to_name": msg.name,
#         "content": edi_text,
#         "is_private": 1,
#     })
#     file_doc.insert(ignore_permissions=True)


# # ---------- core: ek EDI MSG (batch) banao & containers append karo ---------- #

# def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag):
#     """
#     Given:
#       - setup_doc: EDI Setup Registeration
#       - codeco_docs: list of CODECO IN / CODECO OUT docs (all IN or all OUT)
#       - in_out_flag: "IN" or "OUT"
#     Create ONE EDI MSG and append all containers as child rows.
#     Then generate CODECO text + attachment.
#     """

#     if not codeco_docs:
#         return None

#     now = now_datetime()
#     edi_format = get_edi_format_from_setup(setup_doc)

#     # base event datetime from first CODECO row
#     first_doc = codeco_docs[0]
#     base_event_dt = combine_date_time(
#         getattr(first_doc, "date", None),
#         getattr(first_doc, "time", None),
#     ) or now

#     # Header movement type generic rakh rahe hain
#     movement_type_header = "Gate In Full" if in_out_flag == "IN" else "Gate Out Full"

#     # Setup se UNB/NAD mapping
#     sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
#     receivers_id = getattr(setup_doc, "receivers_id", "") or (setup_doc.shipping_line or "RECEIVER")
#     receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

#     msg = frappe.get_doc({
#         "doctype": "EDI MSG",

#         # Setup & context
#         "edi_setup": setup_doc.name,
#         "shipping_line": setup_doc.shipping_line,
#         "in_out": in_out_flag,
#         "movement_type": movement_type_header,

#         "source_doctype": "",
#         "source_document": "",
#         "event_datetime": base_event_dt,

#         "status": "Pending",
#         "sync_time": now,
#         "edi_file_format": edi_format,
#         "email_to": setup_doc.email_id,

#         # UNB header fields
#         "unb_syntax": "UNOA:2",
#         "unb_datetime": base_event_dt,
#         "unb_sender": sender_id,
#         "unb_receiver": receivers_id,
#         "unb_app_ref": "CODECO",

#         # NAD fields
#         "party_id": receiver_code,
#         "code_list_qualifier": "160",
#         "code_list_agency": "ZZZ",
#     })

#     # child rows append
#     for doc in codeco_docs:
#         child_row = make_container_row_from_codeco(doc, in_out_flag)
#         if not child_row:
#             continue  # mandatory data missing => skip this CODECO row
#         msg.append("containers", child_row)

#     # agar valid containers hi nahi bane to EDI MSG banana ka fayda nahi
#     if not msg.containers:
#         return None

#     # CNT ke liye count (also stored in doc)
#     msg.number_of_eqdcontainers = len(msg.containers or [])

#     # insert first, then generate EDI + attachment
#     msg.insert(ignore_permissions=True, ignore_links=True)
#     generate_and_attach_edi_file(msg)

#     return msg


# # ---------- STEP: process ONE setup row ---------- #

# def process_one_setup(setup_doc):
#     """
#     - given one EDI Setup Registeration doc
#     - us shipping_line ke saare *naye* CODECO IN/OUT nikaalo (last_sync_time ke baad)
#     - agar setup.in = 1 -> IN ke liye ek EDI MSG
#     - agar setup.out = 1 -> OUT ke liye ek EDI MSG
#     - CODECO generate + attach karo
#     - last_sync_time update karo
#     """

#     now = now_datetime()
#     created_msgs = []

#     # flags safely (because 'in' keyword hai)
#     in_flag = getattr(setup_doc, "in", 0)
#     out_flag = getattr(setup_doc, "out", 0)

#     base_filters = {
#         "shipping_line": setup_doc.shipping_line,
#     }

#     in_filters = base_filters.copy()
#     out_filters = base_filters.copy()

#     # last_sync_time filter (duplicates avoid)
#     if setup_doc.last_sync_time:
#         extra = (">", setup_doc.last_sync_time)
#         in_filters["modified"] = extra
#         out_filters["modified"] = extra

#     # CODECO IN / CODECO OUT se data uthao sirf jab flag ON ho
#     in_rows = []
#     out_rows = []

#     if in_flag:
#         in_rows = frappe.get_all(
#             "CODECO IN",
#             filters=in_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     if out_flag:
#         out_rows = frappe.get_all(
#             "CODECO OUT",
#             filters=out_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     # Debug log – short title, long message
#     debug_msg = (
#         f"EDI SYNC | Setup: {setup_doc.name} | last_sync_time={setup_doc.last_sync_time} | "
#         f"filters={base_filters} | IN_flag={in_flag} OUT_flag={out_flag} | "
#         f"CODECO IN: {len(in_rows)} | CODECO OUT: {len(out_rows)}"
#     )
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=debug_msg,
#     )

#     # docs load
#     in_docs = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
#     out_docs = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]

#     # IN batch -> one EDI MSG
#     if in_docs:
#         msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN")
#         if msg_in:
#             created_msgs.append(msg_in.name)

#     # OUT batch -> one EDI MSG
#     if out_docs:
#         msg_out = create_batch_edi_msg(setup_doc, out_docs, "OUT")
#         if msg_out:
#             created_msgs.append(msg_out.name)

#     # last_sync_time update
#     setup_doc.last_sync_time = now
#     setup_doc.save(ignore_permissions=True)

#     return created_msgs


# # ---------- MAIN: called by scheduler / server script ---------- #

# @frappe.whitelist()
# def run_edi_sync():
#     setups = frappe.get_all("EDI Setup Registeration", fields=["name"])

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
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=summary_msg,
#     )

#     frappe.db.commit()
#     return {"total_messages": total_msgs, "details": summary}



















# FOURTH ---------
# edi_file_generation/edi_file_generation/edi_sync.py

# import frappe
# from datetime import datetime, timedelta
# from frappe.utils import now_datetime


# # ----------------- helpers: datetime ----------------- #

# def combine_date_time(date, time):
#     """CODECO date (Date) + time (Time) -> single Python datetime"""
#     if not date or not time:
#         return None
#     dt_str = f"{date} {time}"          # Frappe date = YYYY-MM-DD, time = HH:MM:SS
#     return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


# def format_unb_datetime(dt):
#     """UNB me CCYYMMDD:HHMM format"""
#     return dt.strftime("%Y%m%d:%H%M")


# def format_dtm_datetime(dt):
#     """DTM+7 me CCYYMMDDHHMM format"""
#     return dt.strftime("%Y%m%d%H%M")


# def make_control_ref(dt):
#     """UNB / UNZ reference: YYMMDDHHMM (10 digits)"""
#     return dt.strftime("%y%m%d%H%M")


# def make_message_ref(dt):
#     """UNH / UNT reference: YYMMDDHH (8 digits)"""
#     return dt.strftime("%y%m%d%H")


# # ----------------- helpers: mapping ----------------- #

# def get_in_out_and_movement(doc):
#     """
#     Return tuple: (in_out, movement_type)
#     in_out: "IN" or "OUT"
#     movement_type: basic text for info
#     Works for: CODECO IN / CODECO OUT (ya future me EIR, agar chaho)
#     """

#     # GATE IN
#     if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
#         in_out = "IN"
#         if getattr(doc, "container_loading", None) == "Empty":
#             movement_type = "Gate In Empty"
#         else:
#             movement_type = "Gate In Full"
#         return in_out, movement_type

#     # GATE OUT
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
#     """EDI Setup Registeration ke export field se .edi /.txt decide"""
#     if setup_doc.export == "Export .EDI":
#         return "EDI"
#     if setup_doc.export == "Export .TXT":
#         return "TXT"
#     return "EDI"


# # ---------- child row builder: CODECO IN/OUT -> Container List row ---------- #

# def _derive_status_code_raw(doc, in_out_flag):
#     """
#     Container List description:
#       2 = Export
#       3 = Import
#       4 = Transshipment
#     Try to derive from doc.status ya direction se.
#     """
#     status = (getattr(doc, "status", "") or "").lower()

#     if "export" in status:
#         return "2"
#     if "import" in status:
#         return "3"
#     if "trans" in status:
#         return "4"

#     # fallback by direction
#     if in_out_flag == "OUT":
#         return "2"     # export / gate-out
#     if in_out_flag == "IN":
#         return "3"     # import / gate-in

#     return "2"


# def derive_iso_from_size_type(size, ctype):
#     """
#     container_size (20 / 40 / 40HC etc) + container_type (GP / HC)
#     se standard ISO code banayenge:

#       20' GP  -> 22G1
#       40' GP  -> 42G1
#       40' HC  -> 45G1

#     agar already ISO format (4 chars, letter included) hai to use hi use karenge.
#     """
#     size_str = (str(size) or "").strip().upper()
#     type_str = (ctype or "").strip().upper()

#     # Agar already ISO jaisa lag raha hai (22G1, 45R1 etc) -> direct return
#     if len(size_str) == 4 and any(ch.isalpha() for ch in size_str):
#         return size_str

#     # Common mappings
#     if size_str.startswith("20"):
#         # 20GP / 20HC – shipping side tum mostly 22G1 use kar rahe ho
#         return "22G1"

#     if size_str.startswith("40"):
#         if "HC" in type_str:
#             return "45G1"   # 40 High Cube dry
#         # default 40GP
#         return "42G1"

#     # fallback – jo diya hai wahi
#     return size_str or "22G1"


# def make_container_row_from_codeco(doc, in_out_flag):
#     """
#     Map CODECO IN / CODECO OUT -> Container List child row fields.
#     Safe mapping: agar mandatory values nahi milti to None return karega.
#     """

#     # container_no mandatory hai
#     container_no = getattr(doc, "container", None)
#     if not container_no:
#         return None

#     # ISO: CODECO ke container_size + container_type se derive
#     base_size = getattr(doc, "container_size", "") or "20"
#     ctype = getattr(doc, "container_type", "") or ""
#     iso_size = derive_iso_from_size_type(base_size, ctype)

#     # full / empty indicator: 4 = Empty, 5 = Full
#     loading = getattr(doc, "container_loading", None)
#     if loading == "Empty":
#         full_empty_val = "4"
#     elif loading == "Full":
#         full_empty_val = "5"
#     else:
#         # mandatory field hai, value nahi mili to skip row
#         return None

#     # damage flag: 1 if any damage present
#     damage_yes = getattr(doc, "damage_yes", 0) or 0
#     equipment_damage = "1" if damage_yes else ""

#     # CODECO IN/OUT pe date + time se event dt
#     event_dt = combine_date_time(
#         getattr(doc, "date", None),
#         getattr(doc, "time", None),
#     )

#     # location: spec ke hisaab se constant SAJED (ya field se)
#     location = getattr(doc, "location", "") or "SAJED"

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
#         "location_function": "165",  # Activity Location
#         "weight_uom": "KGM",
#         "mea_purpose": "",
#     }

#     return row


# # ----------------- CODECO builder ----------------- #

# def _get_day_range(dt):
#     """given datetime -> (start_of_day, end_of_day)"""
#     start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
#     end = start + timedelta(days=1) - timedelta(seconds=1)
#     return start, end


# def _generate_bgm_reference(in_out_flag, base_dt):
#     """
#     BGM reference: <direction><YYYYMMDD><sequence>
#     Example: OUT20251202001
#     """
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


# def build_codeco_from_msg(msg):
#     """
#     EDI MSG + child containers -> CODECO string
#     Returns: (edi_text, control_ref, msg_ref, cnt_value, unt_count)
#     """

#     containers = msg.containers or []

#     # 🔹 forced timing (if set on this msg) – highest priority everywhere time use hota hai
#     forced_dt = getattr(msg, "codeco_forced_datetime", None)

#     # UNB / BGM / control refs base datetime
#     base_dt = forced_dt or msg.event_datetime or now_datetime()
#     unb_dt_str = format_unb_datetime(base_dt)

#     # --------- refs from datetime as per spec --------- #
#     control_ref = make_control_ref(base_dt)   # YYMMDDHHMM  -> UNB/UNZ & file name
#     msg_ref = make_message_ref(base_dt)       # YYMMDDHH    -> UNH/UNT

#     # defaults / fallbacks
#     syntax = msg.unb_syntax or "UNOA:2"

#     # sender/receiver from EDI MSG (which came from Setup)
#     sender = msg.unb_sender or (msg.party_id or "SENDER")
#     receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

#     app_ref = msg.unb_app_ref or "CODECO"

#     msg_type = msg.unh_type or "CODECO"
#     version = msg.unh_version or "D:95B:UN"

#     # BGM code from IN/OUT agar field blank hai (34 = IN, 36 = OUT)
#     bgm_code = msg.bgm_code
#     if not bgm_code:
#         bgm_code = "34" if msg.in_out == "IN" else "36"

#     # BGM reference: OUT20251202001 etc.
#     bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
#     bgm_func = msg.bgm_func or 9

#     # NAD party id: receiver_code use kar rahe
#     party_id = msg.party_id or receiver
#     qual = msg.code_list_qualifier or "160"
#     agency = msg.code_list_agency or "ZZZ"

#     lines = []

#     # UNB
#     lines.append(
#         f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'"
#     )

#     unh_index = len(lines)  # UNH ka position remember for UNT count

#     # UNH
#     lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")

#     # BGM
#     lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")

#     # NAD
#     lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

#     # Containers (EQD/DTM/LOC/MEA/RFF)
#     for c in containers:
#         status_code = (c.status_code_raw or "").strip() or "2"
#         full_empty = (c.full_empty or "").strip()
#         iso = (c.iso_size_type or "").strip()

#         # EQD – with proper ISO
#         eqd = f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'"
#         lines.append(eqd)

#         # RFF : booking number agar present
#         if c.booking_no:
#             lines.append(f"RFF+BN:{c.booking_no}'")

#         # DTM – priority: forced_dt > container event dt > base_dt
#         c_dt = forced_dt or c.event_datetime or base_dt
#         dtm_val = format_dtm_datetime(c_dt)
#         lines.append(f"DTM+7:{dtm_val}:203'")

#         # LOC – constant SAJED:139:6
#         lines.append("LOC+165+SAJED:139:6'")

#         # MEA:
#         #  - OUT & Empty => VGM 0
#         #  - otherwise, agar mea_purpose set ho to use karo
#         if msg.in_out == "OUT" and full_empty == "4":
#             lines.append("MEA+AAE+VGM+KGM:0'")
#         elif getattr(c, "mea_purpose", ""):
#             lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

#     # CNT
#     cnt_val = len(containers)
#     lines.append(f"CNT+16:{cnt_val}'")

#     # UNT – segments from UNH to UNT inclusive
#     segments_between = len(lines) - unh_index + 1  # +1 UNT itself
#     lines.append(f"UNT+{segments_between}+{msg_ref}'")

#     # UNZ
#     lines.append(f"UNZ+1+{control_ref}'")

#     edi_text = "\n".join(lines)
#     return edi_text, control_ref, msg_ref, cnt_val, segments_between


# def generate_and_attach_edi_file(msg):
#     """
#     - build CODECO text
#     - update EDI MSG meta fields
#     - create File attachment on EDI MSG
#     """

#     edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

#     # file naming based on in_out + CODECO timing (control_ref)
#     prefix = "CODECO_IN" if msg.in_out == "IN" else "CODECO_OUT"
#     base_name = f"{prefix}_{control_ref}"
#     ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"

#     # update EDI MSG fields
#     msg.edi_content = edi_text
#     msg.edi_file_name = f"{base_name}{ext}"

#     msg.number_of_eqdcontainers = cnt_val
#     msg.unt_count = str(unt_count)
#     msg.number_of_messages = "1"
#     msg.interchange_control_reference = control_ref
#     msg.message_ref_ii = msg_ref

#     msg.status = "EDI Generated"

#     # ensure UNB/UNH meta saved back
#     msg.unb_control_ref = control_ref
#     msg.unh_message_ref = msg_ref

#     msg.save(ignore_permissions=True)

#     # File attachment
#     file_doc = frappe.get_doc({
#         "doctype": "File",
#         "file_name": f"{base_name}{ext}",
#         "attached_to_doctype": "EDI MSG",
#         "attached_to_name": msg.name,
#         "content": edi_text,
#         "is_private": 1,
#     })
#     file_doc.insert(ignore_permissions=True)


# # ---------- core: ek EDI MSG (batch) banao & containers append karo ---------- #

# def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag):
#     """
#     Given:
#       - setup_doc: EDI Setup Registeration
#       - codeco_docs: list of CODECO IN / CODECO OUT docs (all IN or all OUT)
#       - in_out_flag: "IN" or "OUT"
#     Create ONE EDI MSG and append all containers as child rows.
#     Then generate CODECO text + attachment.
#     """

#     if not codeco_docs:
#         return None

#     now = now_datetime()
#     edi_format = get_edi_format_from_setup(setup_doc)

#     # base event datetime:
#     #   1) agar forced_timings_of_codeco set hai -> use that
#     #   2) else first CODECO row date+time
#     #   3) else now()
#     first_doc = codeco_docs[0]
#     doc_dt = combine_date_time(
#         getattr(first_doc, "date", None),
#         getattr(first_doc, "time", None),
#     )

#     forced_dt = getattr(setup_doc, "forced_timings_of_codeco", None)
#     base_event_dt = forced_dt or doc_dt or now

#     # Header movement type generic rakh rahe hain
#     movement_type_header = "Gate In Full" if in_out_flag == "IN" else "Gate Out Full"

#     # Setup se UNB/NAD mapping
#     sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
#     receivers_id = getattr(setup_doc, "receivers_id", "") or (setup_doc.shipping_line or "RECEIVER")
#     receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

#     msg = frappe.get_doc({
#         "doctype": "EDI MSG",

#         # Setup & context
#         "edi_setup": setup_doc.name,
#         "shipping_line": setup_doc.shipping_line,
#         "in_out": in_out_flag,
#         "movement_type": movement_type_header,

#         "source_doctype": "",
#         "source_document": "",
#         "event_datetime": base_event_dt,

#         "status": "Pending",
#         "sync_time": now,
#         "edi_file_format": edi_format,
#         "email_to": setup_doc.email_id,

#         # UNB header fields
#         "unb_syntax": "UNOA:2",
#         "unb_datetime": base_event_dt,
#         "unb_sender": sender_id,
#         "unb_receiver": receivers_id,
#         "unb_app_ref": "CODECO",

#         # NAD fields
#         "party_id": receiver_code,
#         "code_list_qualifier": "160",
#         "code_list_agency": "ZZZ",
#     })

#     # 🔹 store forced_dt as transient attribute (for build_codeco_from_msg)
#     if forced_dt:
#         msg.codeco_forced_datetime = forced_dt

#     # child rows append
#     for doc in codeco_docs:
#         child_row = make_container_row_from_codeco(doc, in_out_flag)
#         if not child_row:
#             continue  # mandatory data missing => skip this CODECO row
#         msg.append("containers", child_row)

#     # agar valid containers hi nahi bane to EDI MSG banana ka fayda nahi
#     if not msg.containers:
#         return None

#     # CNT ke liye count (also stored in doc)
#     msg.number_of_eqdcontainers = len(msg.containers or [])

#     # insert first, then generate EDI + attachment
#     msg.insert(ignore_permissions=True, ignore_links=True)
#     generate_and_attach_edi_file(msg)

#     return msg


# # ---------- STEP: process ONE setup row ---------- #

# def process_one_setup(setup_doc):
#     """
#     - given one EDI Setup Registeration doc
#     - us shipping_line ke saare *naye* CODECO IN/OUT nikaalo (last_sync_time ke baad)
#     - agar setup.in = 1 -> IN ke liye ek EDI MSG
#     - agar setup.out = 1 -> OUT ke liye ek EDI MSG
#     - CODECO generate + attach karo
#     - last_sync_time update karo
#     """

#     now = now_datetime()
#     created_msgs = []

#     # flags safely (because 'in' keyword hai)
#     in_flag = getattr(setup_doc, "in", 0)
#     out_flag = getattr(setup_doc, "out", 0)

#     base_filters = {
#         "shipping_line": setup_doc.shipping_line,
#     }

#     in_filters = base_filters.copy()
#     out_filters = base_filters.copy()

#     # last_sync_time filter (duplicates avoid)
#     if setup_doc.last_sync_time:
#         extra = (">", setup_doc.last_sync_time)
#         in_filters["modified"] = extra
#         out_filters["modified"] = extra

#     # CODECO IN / CODECO OUT se data uthao sirf jab flag ON ho
#     in_rows = []
#     out_rows = []

#     if in_flag:
#         in_rows = frappe.get_all(
#             "CODECO IN",
#             filters=in_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     if out_flag:
#         out_rows = frappe.get_all(
#             "CODECO OUT",
#             filters=out_filters,
#             fields=["name"],
#             order_by="modified asc",
#         )

#     # Debug log – short title, long message
#     debug_msg = (
#         f"EDI SYNC | Setup: {setup_doc.name} | last_sync_time={setup_doc.last_sync_time} | "
#         f"filters={base_filters} | IN_flag={in_flag} OUT_flag={out_flag} | "
#         f"CODECO IN: {len(in_rows)} | CODECO OUT: {len(out_rows)}"
#     )
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=debug_msg,
#     )

#     # docs load
#     in_docs = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
#     out_docs = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]

#     # IN batch -> one EDI MSG
#     if in_docs:
#         msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN")
#         if msg_in:
#             created_msgs.append(msg_in.name)

#     # OUT batch -> one EDI MSG
#     if out_docs:
#         msg_out = create_batch_edi_msg(setup_doc, out_docs, "OUT")
#         if msg_out:
#             created_msgs.append(msg_out.name)

#     # last_sync_time update
#     setup_doc.last_sync_time = now
#     setup_doc.save(ignore_permissions=True)

#     return created_msgs


# # ---------- MAIN: called by scheduler / server script ---------- #

# @frappe.whitelist()
# def run_edi_sync():
#     setups = frappe.get_all("EDI Setup Registeration", fields=["name"])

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
#     frappe.log_error(
#         title="EDI SYNC DEBUG",
#         message=summary_msg,
#     )

#     frappe.db.commit()
#     return {"total_messages": total_msgs, "details": summary}
























# FIFTH ===
import frappe
from datetime import datetime, timedelta
from frappe.utils import now_datetime


# ----------------- helpers: datetime ----------------- #

def combine_date_time(date, time):
    """CODECO date (Date) + time (Time) -> single Python datetime"""
    if not date or not time:
        return None
    dt_str = f"{date} {time}"          # Frappe date = YYYY-MM-DD, time = HH:MM:SS
    return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


def format_unb_datetime(dt):
    """UNB me CCYYMMDD:HHMM format"""
    return dt.strftime("%Y%m%d:%H%M")


def format_dtm_datetime(dt):
    """DTM+7 me CCYYMMDDHHMM format"""
    return dt.strftime("%Y%m%d%H%M")


def make_control_ref(dt):
    """UNB / UNZ reference: YYMMDDHHMM (10 digits)"""
    return dt.strftime("%y%m%d%H%M")


def make_message_ref(dt):
    """UNH / UNT reference: YYMMDDHH (8 digits)"""
    return dt.strftime("%y%m%d%H")


# ----------------- helpers: mapping ----------------- #

def get_in_out_and_movement(doc):
    """
    Return tuple: (in_out, movement_type)
    in_out: "IN" or "OUT"
    movement_type: basic text for info
    Works for: CODECO IN / CODECO OUT (ya future me EIR, agar chaho)
    """

    # GATE IN
    if doc.doctype in ("CODECO IN", "Equipment Interchange IN"):
        in_out = "IN"
        if getattr(doc, "container_loading", None) == "Empty":
            movement_type = "Gate In Empty"
        else:
            movement_type = "Gate In Full"
        return in_out, movement_type

    # GATE OUT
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
    """EDI Setup Registeration ke export field se .edi /.txt decide"""
    if setup_doc.export == "Export .EDI":
        return "EDI"
    if setup_doc.export == "Export .TXT":
        return "TXT"
    return "EDI"


# ---------- child row builder: CODECO IN/OUT -> Container List row ---------- #

def _derive_status_code_raw(doc, in_out_flag):
    """
    Container List description:
      2 = Export
      3 = Import
      4 = Transshipment
    Try to derive from doc.status ya direction se.
    """
    status = (getattr(doc, "status", "") or "").lower()

    if "export" in status:
        return "2"
    if "import" in status:
        return "3"
    if "trans" in status:
        return "4"

    # fallback by direction
    if in_out_flag == "OUT":
        return "2"     # export / gate-out
    if in_out_flag == "IN":
        return "3"     # import / gate-in

    return "2"


def derive_iso_from_size_type(size, ctype):
    """
    container_size (20 / 40 / 40HC etc) + container_type (GP / HC)
    se standard ISO code banayenge:

      20' GP  -> 22G1
      40' GP  -> 42G1
      40' HC  -> 45G1

    agar already ISO format (4 chars, letter included) hai to use hi use karenge.
    """
    size_str = (str(size) or "").strip().upper()
    type_str = (ctype or "").strip().upper()

    # Agar already ISO jaisa lag raha hai (22G1, 45R1 etc) -> direct return
    if len(size_str) == 4 and any(ch.isalpha() for ch in size_str):
        return size_str

    # Common mappings
    if size_str.startswith("20"):
        # 20GP / 20HC – shipping side tum mostly 22G1 use kar rahe ho
        return "22G1"

    if size_str.startswith("40"):
        if "HC" in type_str:
            return "45G1"   # 40 High Cube dry
        # default 40GP
        return "42G1"

    # fallback – jo diya hai wahi
    return size_str or "22G1"


def make_container_row_from_codeco(doc, in_out_flag):
    """
    Map CODECO IN / CODECO OUT -> Container List child row fields.
    Safe mapping: agar mandatory values nahi milti to None return karega.
    """

    # container_no mandatory hai
    container_no = getattr(doc, "container", None)
    if not container_no:
        return None

    # ISO: CODECO ke container_size + container_type se derive
    base_size = getattr(doc, "container_size", "") or "20"
    ctype = getattr(doc, "container_type", "") or ""
    iso_size = derive_iso_from_size_type(base_size, ctype)

    # full / empty indicator: 4 = Empty, 5 = Full
    loading = getattr(doc, "container_loading", None)
    if loading == "Empty":
        full_empty_val = "4"
    elif loading == "Full":
        full_empty_val = "5"
    else:
        # mandatory field hai, value nahi mili to skip row
        return None

    # damage flag: 1 if any damage present
    damage_yes = getattr(doc, "damage_yes", 0) or 0
    equipment_damage = "1" if damage_yes else ""

    # CODECO IN/OUT pe date + time se event dt
    event_dt = combine_date_time(
        getattr(doc, "date", None),
        getattr(doc, "time", None),
    )

    # location: spec ke hisaab se constant SAJED (ya field se)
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
        "location_function": "165",  # Activity Location
        "weight_uom": "KGM",
        "mea_purpose": "",
    }

    return row


# ----------------- CODECO builder ----------------- #

def _get_day_range(dt):
    """given datetime -> (start_of_day, end_of_day)"""
    start = datetime(dt.year, dt.month, dt.day, 0, 0, 0)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return start, end


def _generate_bgm_reference(in_out_flag, base_dt):
    """
    BGM reference: <direction><YYYYMMDD><sequence>
    Example: OUT20251202001
    """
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


def build_codeco_from_msg(msg):
    """
    EDI MSG + child containers -> CODECO string
    Returns: (edi_text, control_ref, msg_ref, cnt_value, unt_count)
    """

    containers = msg.containers or []

    # 🔹 forced timing (if set on this msg) – UNB/UNH/BGM/UNT/UNZ/file ke liye
    forced_dt = getattr(msg, "codeco_forced_datetime", None)

    # UNB / BGM / control refs base datetime
    base_dt = forced_dt or msg.event_datetime or now_datetime()
    unb_dt_str = format_unb_datetime(base_dt)

    # --------- refs from datetime as per spec --------- #
    control_ref = make_control_ref(base_dt)   # YYMMDDHHMM  -> UNB/UNZ & file name
    msg_ref = make_message_ref(base_dt)       # YYMMDDHH    -> UNH/UNT

    # defaults / fallbacks
    syntax = msg.unb_syntax or "UNOA:2"

    # sender/receiver from EDI MSG (which came from Setup)
    sender = msg.unb_sender or (msg.party_id or "SENDER")
    receiver = msg.unb_receiver or (msg.shipping_line or "RECEIVER")

    app_ref = msg.unb_app_ref or "CODECO"

    msg_type = msg.unh_type or "CODECO"
    version = msg.unh_version or "D:95B:UN"

    # BGM code from IN/OUT agar field blank hai (34 = IN, 36 = OUT)
    bgm_code = msg.bgm_code
    if not bgm_code:
        bgm_code = "34" if msg.in_out == "IN" else "36"

    # BGM reference: OUT20251202001 etc.
    bgm_ref = _generate_bgm_reference(msg.in_out, base_dt)
    bgm_func = msg.bgm_func or 9

    # NAD party id: receiver_code use kar rahe
    party_id = msg.party_id or receiver
    qual = msg.code_list_qualifier or "160"
    agency = msg.code_list_agency or "ZZZ"

    lines = []

    # UNB
    lines.append(
        f"UNB+{syntax}+{sender}+{receiver}+{unb_dt_str}+{control_ref}++{app_ref}'"
    )

    unh_index = len(lines)  # UNH ka position remember for UNT count

    # UNH
    lines.append(f"UNH+{msg_ref}+{msg_type}:{version}'")

    # BGM
    lines.append(f"BGM+{bgm_code}+{bgm_ref}+{bgm_func}'")

    # NAD
    lines.append(f"NAD+CF+{party_id}:{qual}:{agency}'")

    # Containers (EQD/DTM/LOC/MEA/RFF)
    for c in containers:
        status_code = (c.status_code_raw or "").strip() or "2"
        full_empty = (c.full_empty or "").strip()
        iso = (c.iso_size_type or "").strip()

        # EQD – with proper ISO
        eqd = f"EQD+CN+{c.container_no}+{iso}:102:5++{status_code}+{full_empty}'"
        lines.append(eqd)

        # RFF : booking number agar present
        if c.booking_no:
            lines.append(f"RFF+BN:{c.booking_no}'")

        # 🔴 DTM – ab yaha **sirf** CODECO row ka date+time (event_datetime) use hoga
        # priority: c.event_datetime (CODECO date+time), warna base_dt
        c_dt = c.event_datetime or base_dt
        dtm_val = format_dtm_datetime(c_dt)
        lines.append(f"DTM+7:{dtm_val}:203'")

        # LOC – constant SAJED:139:6
        lines.append("LOC+165+SAJED:139:6'")

        # MEA:
        #  - OUT & Empty => VGM 0
        #  - otherwise, agar mea_purpose set ho to use karo
        if msg.in_out == "OUT" and full_empty == "4":
            lines.append("MEA+AAE+VGM+KGM:0'")
        elif getattr(c, "mea_purpose", ""):
            lines.append(f"MEA+AAE+VGM+KGM:{c.mea_purpose}'")

    # CNT
    cnt_val = len(containers)
    lines.append(f"CNT+16:{cnt_val}'")

    # UNT – segments from UNH to UNT inclusive
    segments_between = len(lines) - unh_index + 1  # +1 UNT itself
    lines.append(f"UNT+{segments_between}+{msg_ref}'")

    # UNZ
    lines.append(f"UNZ+1+{control_ref}'")

    edi_text = "\n".join(lines)
    return edi_text, control_ref, msg_ref, cnt_val, segments_between


def generate_and_attach_edi_file(msg):
    """
    - build CODECO text
    - update EDI MSG meta fields
    - create File attachment on EDI MSG
    """

    edi_text, control_ref, msg_ref, cnt_val, unt_count = build_codeco_from_msg(msg)

    # file naming based on in_out + CODECO timing (control_ref)
    prefix = "CODECO_IN" if msg.in_out == "IN" else "CODECO_OUT"
    base_name = f"{prefix}_{control_ref}"
    ext = ".edi" if msg.edi_file_format == "EDI" else ".txt"

    # update EDI MSG fields
    msg.edi_content = edi_text
    msg.edi_file_name = f"{base_name}{ext}"

    msg.number_of_eqdcontainers = cnt_val
    msg.unt_count = str(unt_count)
    msg.number_of_messages = "1"
    msg.interchange_control_reference = control_ref
    msg.message_ref_ii = msg_ref

    msg.status = "EDI Generated"

    # ensure UNB/UNH meta saved back
    msg.unb_control_ref = control_ref
    msg.unh_message_ref = msg_ref

    msg.save(ignore_permissions=True)

    # File attachment
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": f"{base_name}{ext}",
        "attached_to_doctype": "EDI MSG",
        "attached_to_name": msg.name,
        "content": edi_text,
        "is_private": 1,
    })
    file_doc.insert(ignore_permissions=True)


# ---------- core: ek EDI MSG (batch) banao & containers append karo ---------- #

def create_batch_edi_msg(setup_doc, codeco_docs, in_out_flag):
    """
    Given:
      - setup_doc: EDI Setup Registeration
      - codeco_docs: list of CODECO IN / CODECO OUT docs (all IN or all OUT)
      - in_out_flag: "IN" or "OUT"
    Create ONE EDI MSG and append all containers as child rows.
    Then generate CODECO text + attachment.
    """

    if not codeco_docs:
        return None

    now = now_datetime()
    edi_format = get_edi_format_from_setup(setup_doc)

    # base event datetime:
    #   1) agar forced_timings_of_codeco set hai -> use that
    #   2) else first CODECO row date+time
    #   3) else now()
    first_doc = codeco_docs[0]
    doc_dt = combine_date_time(
        getattr(first_doc, "date", None),
        getattr(first_doc, "time", None),
    )

    forced_dt = getattr(setup_doc, "forced_timings_of_codeco", None)
    base_event_dt = forced_dt or doc_dt or now

    # Header movement type generic rakh rahe hain
    movement_type_header = "Gate In Full" if in_out_flag == "IN" else "Gate Out Full"

    # Setup se UNB/NAD mapping
    sender_id = getattr(setup_doc, "sender_id", "") or "SENDER"
    receivers_id = getattr(setup_doc, "receivers_id", "") or (setup_doc.shipping_line or "RECEIVER")
    receiver_code = getattr(setup_doc, "receiver_code", "") or receivers_id

    msg = frappe.get_doc({
        "doctype": "EDI MSG",

        # Setup & context
        "edi_setup": setup_doc.name,
        "shipping_line": setup_doc.shipping_line,
        "in_out": in_out_flag,
        "movement_type": movement_type_header,

        "source_doctype": "",
        "source_document": "",
        "event_datetime": base_event_dt,

        "status": "Pending",
        "sync_time": now,
        "edi_file_format": edi_format,
        "email_to": setup_doc.email_id,

        # UNB header fields
        "unb_syntax": "UNOA:2",
        "unb_datetime": base_event_dt,
        "unb_sender": sender_id,
        "unb_receiver": receivers_id,
        "unb_app_ref": "CODECO",

        # NAD fields
        "party_id": receiver_code,
        "code_list_qualifier": "160",
        "code_list_agency": "ZZZ",
    })

    # 🔹 store forced_dt as transient attribute (for build_codeco_from_msg)
    if forced_dt:
        msg.codeco_forced_datetime = forced_dt

    # child rows append
    for doc in codeco_docs:
        child_row = make_container_row_from_codeco(doc, in_out_flag)
        if not child_row:
            continue  # mandatory data missing => skip this CODECO row
        msg.append("containers", child_row)

    # agar valid containers hi nahi bane to EDI MSG banana ka fayda nahi
    if not msg.containers:
        return None

    # CNT ke liye count (also stored in doc)
    msg.number_of_eqdcontainers = len(msg.containers or [])

    # insert first, then generate EDI + attachment
    msg.insert(ignore_permissions=True, ignore_links=True)
    generate_and_attach_edi_file(msg)

    return msg


# ---------- STEP: process ONE setup row ---------- #

def process_one_setup(setup_doc):
    """
    - given one EDI Setup Registeration doc
    - us shipping_line ke saare *naye* CODECO IN/OUT nikaalo (last_sync_time ke baad)
    - agar setup.in = 1 -> IN ke liye ek EDI MSG
    - agar setup.out = 1 -> OUT ke liye ek EDI MSG
    - CODECO generate + attach karo
    - last_sync_time update karo
    """

    now = now_datetime()
    created_msgs = []

    # flags safely (because 'in' keyword hai)
    in_flag = getattr(setup_doc, "in", 0)
    out_flag = getattr(setup_doc, "out", 0)

    base_filters = {
        "shipping_line": setup_doc.shipping_line,
    }

    in_filters = base_filters.copy()
    out_filters = base_filters.copy()

    # last_sync_time filter (duplicates avoid)
    if setup_doc.last_sync_time:
        extra = (">", setup_doc.last_sync_time)
        in_filters["modified"] = extra
        out_filters["modified"] = extra

    # CODECO IN / CODECO OUT se data uthao sirf jab flag ON ho
    in_rows = []
    out_rows = []

    if in_flag:
        in_rows = frappe.get_all(
            "CODECO IN",
            filters=in_filters,
            fields=["name"],
            order_by="modified asc",
        )

    if out_flag:
        out_rows = frappe.get_all(
            "CODECO OUT",
            filters=out_filters,
            fields=["name"],
            order_by="modified asc",
        )

    # Debug log – short title, long message
    debug_msg = (
        f"EDI SYNC | Setup: {setup_doc.name} | last_sync_time={setup_doc.last_sync_time} | "
        f"filters={base_filters} | IN_flag={in_flag} OUT_flag={out_flag} | "
        f"CODECO IN: {len(in_rows)} | CODECO OUT: {len(out_rows)}"
    )
    frappe.log_error(
        title="EDI SYNC DEBUG",
        message=debug_msg,
    )

    # docs load
    in_docs = [frappe.get_doc("CODECO IN", r.name) for r in in_rows]
    out_docs = [frappe.get_doc("CODECO OUT", r.name) for r in out_rows]

    # IN batch -> one EDI MSG
    if in_docs:
        msg_in = create_batch_edi_msg(setup_doc, in_docs, "IN")
        if msg_in:
            created_msgs.append(msg_in.name)

    # OUT batch -> one EDI MSG
    if out_docs:
        msg_out = create_batch_edi_msg(setup_doc, out_docs, "OUT")
        if msg_out:
            created_msgs.append(msg_out.name)

    # last_sync_time update
    setup_doc.last_sync_time = now
    setup_doc.save(ignore_permissions=True)

    return created_msgs


# ---------- MAIN: called by scheduler / server script ---------- #

@frappe.whitelist()
def run_edi_sync():
    setups = frappe.get_all("EDI Setup Registeration", fields=["name"])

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
    frappe.log_error(
        title="EDI SYNC DEBUG",
        message=summary_msg,
    )

    frappe.db.commit()
    return {"total_messages": total_msgs, "details": summary}
