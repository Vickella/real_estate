from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from real_estate.permissions import get_allowed_companies_for_user


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 160},
		{"label": _("Unrecognised Buyer Advances (Ops)"), "fieldname": "operational_advances", "fieldtype": "Currency", "width": 200},
		{"label": _("Customer Advance Liability (GL)"), "fieldname": "gl_balance", "fieldtype": "Currency", "width": 200},
		{"label": _("Difference"), "fieldname": "difference", "fieldtype": "Currency", "width": 140},
	]
	conds = ["docstatus = 1", "revenue_recognised = 0"]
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

	rows = frappe.db.sql(
		f"""
		SELECT company, COALESCE(SUM(total_amount_paid), 0) AS operational_advances
		FROM `tabProperty Sale Agreement`
		WHERE {' AND '.join(conds)}
		GROUP BY company
		""",
		params,
		as_dict=True,
	)
	data = []
	for r in rows:
		adv_acc = frappe.db.get_value("Real Estate Company Settings", r.company, "customer_advance_liability_account")
		gl_bal = 0.0
		if adv_acc:
			gl = frappe.db.sql(
				"SELECT COALESCE(SUM(credit - debit), 0) AS bal FROM `tabGL Entry` WHERE company=%s AND account=%s AND is_cancelled=0",
				(r.company, adv_acc),
				as_dict=True,
			)
			gl_bal = flt(gl[0].bal if gl else 0.0, 2)
		op = flt(r.operational_advances, 2)
		data.append({"company": r.company, "operational_advances": op, "gl_balance": gl_bal, "difference": flt(op - gl_bal, 2)})
	return columns, data
