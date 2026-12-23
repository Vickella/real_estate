from __future__ import annotations

import frappe
from frappe import _

from real_estate.permissions import get_allowed_companies_for_user


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Valuation"), "fieldname": "name", "fieldtype": "Link", "options": "Property Valuation", "width": 150},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Date"), "fieldname": "valuation_date", "fieldtype": "Date", "width": 100},
		{"label": _("Type"), "fieldname": "valuation_type", "fieldtype": "Data", "width": 160},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 75},
		{"label": _("Previous Carrying"), "fieldname": "previous_carrying_amount", "fieldtype": "Currency", "options": "currency", "width": 135},
		{"label": _("Current Fair Value"), "fieldname": "current_fair_value", "fieldtype": "Currency", "options": "currency", "width": 135},
		{"label": _("Movement"), "fieldname": "valuation_movement", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Journal Entry"), "fieldname": "linked_journal_entry", "fieldtype": "Link", "options": "Journal Entry", "width": 150},
		{"label": _("Status"), "fieldname": "approval_status", "fieldtype": "Data", "width": 100},
	]
	conds = ["docstatus = 1"]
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
	if filters.get("property"):
		conds.append("property = %(property)s")
		params["property"] = filters["property"]

	data = frappe.db.sql(
		f"""
		SELECT name, property, valuation_date, valuation_type, currency,
		       previous_carrying_amount, current_fair_value, valuation_movement,
		       linked_journal_entry, approval_status
		FROM `tabProperty Valuation`
		WHERE {' AND '.join(conds)}
		ORDER BY valuation_date DESC
		""",
		params,
		as_dict=True,
	)
	return columns, data
