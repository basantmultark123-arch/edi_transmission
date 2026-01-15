# // just for testing now  now later
import frappe
from frappe.utils import now_datetime


def _split_emails(val):
    if not val:
        return []
    s = str(val).replace("\n", ",")
    return [x.strip() for x in s.split(",") if x.strip()]


def _get_attachment(msg):
    if msg.edi_file_name:
        f = frappe.db.get_value(
            "File",
            {
                "attached_to_doctype": "EDI MSG",
                "attached_to_name": msg.name,
                "file_name": msg.edi_file_name,
            },
            ["file_url", "file_name"],
            as_dict=True,
        )
        if f:
            return f

    return frappe.db.get_value(
        "File",
        {"attached_to_doctype": "EDI MSG", "attached_to_name": msg.name},
        ["file_url", "file_name"],
        order_by="creation desc",
        as_dict=True,
    )


def send_edi_email_and_notify(msg):
    """🔥 AUTO EMAIL + NOTIFICATION"""

    if not msg.edi_setup:
        return

    setup = frappe.get_doc("EDI Setup Registeration", msg.edi_setup)

    to_emails = _split_emails(setup.email_id)
    cc_emails = _split_emails(getattr(setup, "cc_email", None))
    bcc_emails = _split_emails(getattr(setup, "bcc_email", None))

    # minimum requirement
    if not to_emails:
        return

    subject = (setup.subject_email or "").strip()
    body = (setup.body_email or "").strip()

    # defaults allowed
    if not subject:
        subject = f"CODECO {msg.in_out} | {msg.edi_file_name or msg.name}"

    if not body:
        body = f"""
Dear Team,<br><br>

Please find attached CODECO file.<br><br>

<b>EDI MSG:</b> {msg.name}<br>
<b>Movement:</b> {msg.movement_type}<br>
<b>Event Time:</b> {msg.event_datetime}<br><br>

Regards,<br>
EDI System
"""

    attachment = _get_attachment(msg)
    attachments = []
    if attachment and attachment.file_url:
        attachments.append({
            "file_url": attachment.file_url,
            "fname": attachment.file_name
        })

    # SEND MAIL
    frappe.sendmail(
        recipients=to_emails,
        cc=cc_emails or None,
        bcc=bcc_emails or None,
        subject=subject,
        message=body,
        attachments=attachments or None,
        reference_doctype="EDI MSG",
        reference_name=msg.name,
        now=True,
    )

    # NOTIFICATION
    frappe.get_doc({
        "doctype": "Notification Log",
        "subject": f"EDI Email Sent | {msg.edi_file_name or msg.name}",
        "type": "Alert",
        "document_type": "EDI MSG",
        "document_name": msg.name,
        "from_user": "Administrator",
    }).insert(ignore_permissions=True)

    # optional tracking
    msg.db_set("last_email_sent_on", now_datetime())


def after_insert(doc, method=None):
    """
    ✅ THIS IS THE MAGIC
    Automatically runs when EDI MSG is created
    """
    if doc.status == "EDI Generated":
        send_edi_email_and_notify(doc)
