from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 160},
		{"label": _("Unit"), "fieldname": "property_unit", "fieldtype": "Link", "options": "Property Unit", "width": 150},
		{"label": _("Tenant"), "fieldname": "tenant_name", "fieldtype": "Data", "width": 180},
		{"label": _("Lease"), "fieldname": "name", "fieldtype": "Link", "options": "Lease Agreement", "width": 150},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Rent Amount"), "fieldname": "rental_amount", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Frequency"), "fieldname": "billing_frequency", "fieldtype": "Data", "width": 100},
		{"label": _("Lease Start"), "fieldname": "lease_start_date", "fieldtype": "Date", "width": 105},
		{"label": _("Lease End"), "fieldname": "lease_end_date", "fieldtype": "Date", "width": 105},
		{"label": _("Status"), "fieldname": "lease_status", "fieldtype": "Data", "width": 100},
	]
	conds = ["docstatus = 1"]
	params = {}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("property = %(property)s")
		params["property"] = filters["property"]
	if filters.get("lease_status"):
		conds.append("lease_status = %(lease_status)s")
		params["lease_status"] = filters["lease_status"]

	data = frappe.db.sql(
		f"""
		SELECT property, property_unit, tenant_name, name, currency, rental_amount,
		       billing_frequency, lease_start_date, lease_end_date, lease_status
		FROM `tabLease Agreement`
		WHERE {' AND '.join(conds)}
		ORDER BY property, lease_start_date DESC
		""",
		params,
		as_dict=True,
	)
	return columns, data
