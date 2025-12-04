import frappe

def create_codeco_in(doc, method):
    # Get Shipping Line Doc
    shipping_line = frappe.get_doc("Shipping Line", doc.shipping_line)

    # Execute only when EDI Active
    if shipping_line.custom_edi_active:

        codeco = frappe.new_doc("CODECO IN")

        # BASIC FIELDS
        codeco.naming_series = doc.naming_series
        codeco.shipping_line = doc.shipping_line
        codeco.date = doc.date
        codeco.without_inbound = doc.without_inbound
        codeco.customer = doc.customer
        codeco.time = doc.time

        # CONTAINER FIELDS
        codeco.container = doc.container
        codeco.container_size = doc.container_size
        codeco.container_type = doc.container_type
        codeco.voyage = doc.voyage
        codeco.vessel = doc.vessel
        codeco.status = doc.status
        codeco.container_loading = doc.container_loading
        codeco.inbound_mainfest = doc.inbound_mainfest
        codeco.booking_no = doc.booking_no
        codeco.consignee = doc.consignee

        # VEHICLE & DRIVER
        codeco.vehicle_owner = doc.vehicle_owner
        codeco.our_vehicle = doc.our_vehicle
        codeco.transporter = doc.transporter
        codeco.truck_no = doc.truck_no
        codeco.driver = doc.driver
        codeco.t_driver = doc.t_driver
        codeco.driver_mobile_no = doc.driver_mobile_no
        codeco.driver_iqama_no = doc.driver_iqama_no

        # OTHER INFO
        codeco.remark = doc.remark
        codeco.location = doc.location

        # DAMAGE TABLE COPY
        for d in doc.damage_details:
            row = codeco.append("damage_details", {})
            row.damage_id = d.damage_id
            row.damage_type = d.damage_type
            row.damage_yes = d.damage_yes
            row.damage_remark = d.damage_remark

        # SAVE RECORD
        codeco.save(ignore_permissions=True)

        frappe.msgprint(f"<b>CODECO IN created successfully!</b><br>Container: <b>{doc.container}</b>")
