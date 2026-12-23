from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("ID"), "fieldname": "name", "fieldtype": "Link", "options": "Property Maintenance", "width": 140},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Unit"), "fieldname": "property_unit", "fieldtype": "Link", "options": "Property Unit", "width": 130},
		{"label": _("Category"), "fieldname": "maintenance_category", "fieldtype": "Data", "width": 120},
		{"label": _("Priority"), "fieldname": "priority", "fieldtype": "Data", "width": 90},
		{"label": _("Status"), "fieldname": "maintenance_status", "fieldtype": "Data", "width": 110},
		{"label": _("Reported"), "fieldname": "reported_date", "fieldtype": "Date", "width": 100},
		{"label": _("Estimated Cost"), "fieldname": "estimated_cost", "fieldtype": "Currency", "width": 120},
		{"label": _("Actual Cost"), "fieldname": "actual_cost", "fieldtype": "Currency", "width": 120},
	]
	conds = ["1=1"]
	params = {}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("property = %(property)s")
		params["property"] = filters["property"]
	if filters.get("maintenance_status"):
		conds.append("maintenance_status = %(maintenance_status)s")
		params["maintenance_status"] = filters["maintenance_status"]

	data = frappe.db.sql(
		f"""
		SELECT name, property, property_unit, maintenance_category, priority,
		       maintenance_status, reported_date, estimated_cost, actual_cost
		FROM `tabProperty Maintenance`
		WHERE {' AND '.join(conds)}
		ORDER BY reported_date DESC
		""",
		params,
		as_dict=True,
	)
	return columns, data
