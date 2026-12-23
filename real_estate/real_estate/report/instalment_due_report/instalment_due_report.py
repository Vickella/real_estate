from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Agreement"), "fieldname": "agreement", "fieldtype": "Link", "options": "Property Sale Agreement", "width": 150},
		{"label": _("Buyer"), "fieldname": "buyer_name", "fieldtype": "Data", "width": 170},
		{"label": _("Unit / Stand"), "fieldname": "property_unit", "fieldtype": "Link", "options": "Property Unit", "width": 140},
		{"label": _("Inst. No"), "fieldname": "instalment_number", "fieldtype": "Int", "width": 80},
		{"label": _("Due Date"), "fieldname": "due_date", "fieldtype": "Date", "width": 105},
		{"label": _("Currency"), "fieldname": "selling_currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Instalment"), "fieldname": "instalment_amount", "fieldtype": "Currency", "options": "selling_currency", "width": 120},
		{"label": _("Paid"), "fieldname": "amount_paid", "fieldtype": "Currency", "options": "selling_currency", "width": 110},
		{"label": _("Outstanding"), "fieldname": "outstanding_amount", "fieldtype": "Currency", "options": "selling_currency", "width": 120},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
	]
	conds = ["psa.docstatus = 1", "psi.outstanding_amount > 0"]
	params = {}
	if filters.get("company"):
		conds.append("psa.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("to_date"):
		conds.append("psi.due_date <= %(to_date)s")
		params["to_date"] = filters["to_date"]

	data = frappe.db.sql(
		f"""
		SELECT psa.name AS agreement, psa.buyer_name, psa.property_unit, psi.instalment_number,
		       psi.due_date, psa.selling_currency, psi.instalment_amount, psi.amount_paid,
		       psi.outstanding_amount, psi.status
		FROM `tabProperty Sale Instalment` psi
		INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
		WHERE {' AND '.join(conds)}
		ORDER BY psi.due_date ASC
		""",
		params,
		as_dict=True,
	)
	return columns, data
