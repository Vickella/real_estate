from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 160},
		{"label": _("Unit / Stand"), "fieldname": "name", "fieldtype": "Link", "options": "Property Unit", "width": 150},
		{"label": _("Stand Number"), "fieldname": "stand_number", "fieldtype": "Data", "width": 110},
		{"label": _("Unit Type"), "fieldname": "unit_type", "fieldtype": "Data", "width": 130},
		{"label": _("Land Area"), "fieldname": "land_area", "fieldtype": "Float", "width": 100},
		{"label": _("Servicing Status"), "fieldname": "servicing_status", "fieldtype": "Data", "width": 130},
		{"label": _("Status"), "fieldname": "unit_status", "fieldtype": "Data", "width": 110},
		{"label": _("Currency"), "fieldname": "selling_currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Selling Price"), "fieldname": "selling_price", "fieldtype": "Currency", "options": "selling_currency", "width": 130},
	]
	conds = ["available_for IN ('Sale', 'Both')"]
	params = {}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("property = %(property)s")
		params["property"] = filters["property"]
	if filters.get("unit_status"):
		conds.append("unit_status = %(unit_status)s")
		params["unit_status"] = filters["unit_status"]

	data = frappe.db.sql(
		f"""
		SELECT property, name, stand_number, unit_type, land_area, servicing_status,
		       unit_status, selling_currency, selling_price
		FROM `tabProperty Unit`
		WHERE {' AND '.join(conds)}
		ORDER BY property, stand_number, unit_name
		""",
		params,
		as_dict=True,
	)
	return columns, data
