from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Reading"), "fieldname": "name", "fieldtype": "Link", "options": "Meter Reading", "width": 140},
		{"label": _("Date"), "fieldname": "reading_date", "fieldtype": "Date", "width": 100},
		{"label": _("Meter"), "fieldname": "meter", "fieldtype": "Link", "options": "Utility Meter", "width": 130},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 140},
		{"label": _("Previous"), "fieldname": "previous_reading", "fieldtype": "Float", "width": 95},
		{"label": _("Current"), "fieldname": "current_reading", "fieldtype": "Float", "width": 95},
		{"label": _("Consumption"), "fieldname": "consumption", "fieldtype": "Float", "width": 105},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 75},
		{"label": _("Charge"), "fieldname": "charge_amount", "fieldtype": "Currency", "options": "currency", "width": 115},
		{"label": _("Billing Status"), "fieldname": "billing_status", "fieldtype": "Data", "width": 110},
	]
	conds = ["docstatus = 1"]
	params = {}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("billing_status"):
		conds.append("billing_status = %(billing_status)s")
		params["billing_status"] = filters["billing_status"]

	data = frappe.db.sql(
		f"""
		SELECT name, reading_date, meter, property, previous_reading, current_reading,
		       consumption, currency, charge_amount, billing_status
		FROM `tabMeter Reading`
		WHERE {' AND '.join(conds)}
		ORDER BY reading_date DESC
		""",
		params,
		as_dict=True,
	)
	return columns, data
