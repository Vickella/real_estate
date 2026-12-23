from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, getdate, nowdate


def execute(filters=None):
	filters = filters or {}
	today = getdate(nowdate())
	horizon = getdate(filters.get("to_date") or add_days(today, 90))
	columns = [
		{"label": _("Lease"), "fieldname": "name", "fieldtype": "Link", "options": "Lease Agreement", "width": 150},
		{"label": _("Tenant"), "fieldname": "tenant_name", "fieldtype": "Data", "width": 170},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Unit"), "fieldname": "property_unit", "fieldtype": "Link", "options": "Property Unit", "width": 140},
		{"label": _("End Date"), "fieldname": "lease_end_date", "fieldtype": "Date", "width": 105},
		{"label": _("Days Remaining"), "fieldname": "days_remaining", "fieldtype": "Int", "width": 115},
		{"label": _("Status"), "fieldname": "lease_status", "fieldtype": "Data", "width": 100},
	]
	conds = ["docstatus = 1", "lease_status IN ('Active', 'Expiring')", "lease_end_date <= %(horizon)s"]
	params = {"horizon": horizon}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]

	rows = frappe.db.sql(
		f"""
		SELECT name, tenant_name, property, property_unit, lease_end_date, lease_status
		FROM `tabLease Agreement`
		WHERE {' AND '.join(conds)}
		ORDER BY lease_end_date ASC
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["days_remaining"] = date_diff(getdate(r.lease_end_date), today)
	return columns, rows
