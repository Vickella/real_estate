from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 160},
		{"label": _("Landlord Funds Payable Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 220},
		{"label": _("GL Liability Balance"), "fieldname": "gl_balance", "fieldtype": "Currency", "width": 160},
		{"label": _("Client Bank Balance"), "fieldname": "client_bank_balance", "fieldtype": "Currency", "width": 160},
	]
	comp_filters = {"company": filters["company"]} if filters.get("company") else {}
	settings_list = frappe.get_all(
		"Real Estate Company Settings",
		filters=comp_filters,
		fields=["company", "landlord_funds_payable_account", "client_funds_bank_account"],
	)
	data = []
	for s in settings_list:
		if not s.landlord_funds_payable_account:
			continue
		gl_liab = frappe.db.sql(
			"SELECT COALESCE(SUM(credit - debit), 0) AS bal FROM `tabGL Entry` WHERE company=%s AND account=%s AND is_cancelled=0",
			(s.company, s.landlord_funds_payable_account),
			as_dict=True,
		)
		gl_bank = 0.0
		if s.client_funds_bank_account:
			bank_res = frappe.db.sql(
				"SELECT COALESCE(SUM(debit - credit), 0) AS bal FROM `tabGL Entry` WHERE company=%s AND account=%s AND is_cancelled=0",
				(s.company, s.client_funds_bank_account),
				as_dict=True,
			)
			gl_bank = flt(bank_res[0].bal if bank_res else 0.0, 2)
		data.append(
			{
				"company": s.company,
				"account": s.landlord_funds_payable_account,
				"gl_balance": flt(gl_liab[0].bal if gl_liab else 0.0, 2),
				"client_bank_balance": gl_bank,
			}
		)
	return columns, data
