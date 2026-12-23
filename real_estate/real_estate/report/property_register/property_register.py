from __future__ import annotations

import frappe
from frappe import _

from real_estate.permissions import get_allowed_companies_for_user


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Property"), "fieldname": "name", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Property Name"), "fieldname": "property_name", "fieldtype": "Data", "width": 180},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 140},
		{"label": _("Type"), "fieldname": "property_type", "fieldtype": "Data", "width": 120},
		{"label": _("Ownership"), "fieldname": "ownership_type", "fieldtype": "Data", "width": 130},
		{"label": _("Classification"), "fieldname": "accounting_classification", "fieldtype": "Data", "width": 160},
		{"label": _("Units"), "fieldname": "number_of_units", "fieldtype": "Int", "width": 80},
		{"label": _("Purchase Cost"), "fieldname": "purchase_cost", "fieldtype": "Currency", "width": 130},
		{"label": _("Current Valuation"), "fieldname": "current_valuation", "fieldtype": "Currency", "width": 130},
		{"label": _("Status"), "fieldname": "property_status", "fieldtype": "Data", "width": 100},
	]
	conds = ["1=1"]
	params = {}
	allowed = get_allowed_companies_for_user()
	if filters.get("company"):
		if allowed and filters["company"] not in allowed:
			frappe.throw(_("Unauthorised Company filter."), frappe.PermissionError)
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	elif allowed:
		conds.append("company IN %(allowed)s")
		params["allowed"] = tuple(allowed)

	data = frappe.db.sql(
		f"""
		SELECT name, property_name, company, property_type, ownership_type,
		       accounting_classification, number_of_units, purchase_cost, current_valuation, property_status
		FROM `tabProperty`
		WHERE {' AND '.join(conds)}
		ORDER BY company, property_name
		""",
		params,
		as_dict=True,
	)
	return columns, data
