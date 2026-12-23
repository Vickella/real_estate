from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate


def execute(filters=None):
	filters = filters or {}
	as_on = getdate(filters.get("as_on_date") or nowdate())
	columns = [
		{"label": _("Tenant"), "fieldname": "customer_name", "fieldtype": "Data", "width": 170},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 140},
		{"label": _("Invoice"), "fieldname": "name", "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
		{"label": _("Due Date"), "fieldname": "due_date", "fieldtype": "Date", "width": 100},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 75},
		{"label": _("Outstanding"), "fieldname": "outstanding_amount", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Current"), "fieldname": "current_amt", "fieldtype": "Currency", "options": "currency", "width": 110},
		{"label": _("1-30 Days"), "fieldname": "age_1_30", "fieldtype": "Currency", "options": "currency", "width": 110},
		{"label": _("31-60 Days"), "fieldname": "age_31_60", "fieldtype": "Currency", "options": "currency", "width": 110},
		{"label": _("61-90 Days"), "fieldname": "age_61_90", "fieldtype": "Currency", "options": "currency", "width": 110},
		{"label": _("90+ Days"), "fieldname": "age_90_plus", "fieldtype": "Currency", "options": "currency", "width": 110},
	]
	conds = ["si.docstatus = 1", "si.outstanding_amount > 0", "c.is_tenant = 1"]
	params = {}
	if filters.get("company"):
		conds.append("si.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("si.property = %(property)s")
		params["property"] = filters["property"]

	rows = frappe.db.sql(
		f"""
		SELECT si.name, si.customer_name, si.property, si.due_date, si.currency, si.outstanding_amount
		FROM `tabSales Invoice` si
		INNER JOIN `tabCustomer` c ON c.name = si.customer
		WHERE {' AND '.join(conds)}
		ORDER BY si.due_date ASC
		""",
		params,
		as_dict=True,
	)

	data = []
	for r in rows:
		days = date_diff(as_on, getdate(r.due_date))
		amt = flt(r.outstanding_amount, 2)
		row = {
			**r,
			"current_amt": amt if days <= 0 else 0.0,
			"age_1_30": amt if 1 <= days <= 30 else 0.0,
			"age_31_60": amt if 31 <= days <= 60 else 0.0,
			"age_61_90": amt if 61 <= days <= 90 else 0.0,
			"age_90_plus": amt if days > 90 else 0.0,
		}
		data.append(row)
	return columns, data
