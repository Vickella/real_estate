"""Native ERPNext accounting integration helpers for VerityProperty.

All financial postings MUST go through validated ERPNext accounting documents
(Sales Invoice, Purchase Invoice, Payment Entry, Journal Entry). Never directly
insert, update, or delete GL Entry or Payment Ledger Entry rows.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from real_estate.services.settings import get_company_settings, is_feature_enabled


def apply_property_dimensions(
	doc: frappe.model.document.Document,
	property_name: str | None = None,
	property_unit: str | None = None,
) -> None:
	"""Populate Property (and optional Property Unit) accounting dimensions on header and child rows."""
	if property_name and doc.meta.has_field("property"):
		doc.set("property", property_name)

	use_unit_dim = is_feature_enabled("use_property_unit_dimension")
	if use_unit_dim and property_unit and doc.meta.has_field("property_unit"):
		doc.set("property_unit", property_unit)

	for child_df in doc.meta.get_table_fields():
		rows = doc.get(child_df.fieldname) or []
		for row in rows:
			if property_name and row.meta.has_field("property"):
				row.set("property", property_name)
			if use_unit_dim and property_unit and row.meta.has_field("property_unit"):
				row.set("property_unit", property_unit)


def get_property_cost_center(property_name: str | None, company: str) -> str | None:
	"""Resolve Cost Center from Property first, then Real Estate Company Settings, then Company default."""
	if property_name:
		cc = frappe.db.get_value("Property", property_name, "cost_center")
		if cc:
			return cc
	settings = get_company_settings(company, required=False)
	if settings and settings.get("default_cost_center"):
		return settings.default_cost_center
	return frappe.db.get_value("Company", company, "cost_center")


def create_journal_entry(
	*,
	company: str,
	posting_date: str | None = None,
	voucher_type: str = "Journal Entry",
	user_remark: str = "",
	accounts: list[dict],
	property_name: str | None = None,
	property_unit: str | None = None,
	submit: bool = True,
) -> frappe.model.document.Document:
	"""Create and optionally submit a balanced native Journal Entry (validated in company currency)."""
	from erpnext.setup.utils import get_exchange_rate

	if not accounts or len(accounts) < 2:
		frappe.throw(_("Journal Entry requires at least two account rows."))

	post_dt = getdate(posting_date or nowdate())
	company_currency = frappe.db.get_value("Company", company, "default_currency")
	cost_center = get_property_cost_center(property_name, company)

	je = frappe.new_doc("Journal Entry")
	je.company = company
	je.posting_date = post_dt
	je.voucher_type = voucher_type
	je.user_remark = user_remark

	total_base_debit = 0.0
	total_base_credit = 0.0

	for row in accounts:
		entry = dict(row)
		if cost_center and not entry.get("cost_center"):
			entry["cost_center"] = cost_center

		acc_curr = frappe.db.get_value("Account", entry["account"], "account_currency") or company_currency
		if acc_curr != company_currency:
			je.multi_currency = 1
			ex_rate = flt(entry.get("exchange_rate")) or flt(
				get_exchange_rate(acc_curr, company_currency, post_dt)
			) or 1.0
		else:
			ex_rate = 1.0

		entry["account_currency"] = acc_curr
		entry["exchange_rate"] = ex_rate

		dr_acc = flt(entry.get("debit_in_account_currency"))
		cr_acc = flt(entry.get("credit_in_account_currency"))
		dr_base = flt(dr_acc * ex_rate, 2)
		cr_base = flt(cr_acc * ex_rate, 2)
		entry["debit"] = dr_base
		entry["credit"] = cr_base
		total_base_debit += dr_base
		total_base_credit += cr_base

		je.append("accounts", entry)

	if abs(total_base_debit - total_base_credit) > 0.05:
		frappe.throw(
			_("Journal Entry is not balanced in company currency ({0}): Debit {1} != Credit {2}.").format(
				company_currency, total_base_debit, total_base_credit
			)
		)

	apply_property_dimensions(je, property_name=property_name, property_unit=property_unit)
	je.insert()
	if submit:
		je.submit()
	return je


def create_payment_entry(
	*,
	company: str,
	payment_type: str,
	party_type: str,
	party: str,
	paid_amount: float,
	posting_date: str | None = None,
	mode_of_payment: str | None = None,
	paid_from: str | None = None,
	paid_to: str | None = None,
	reference_no: str | None = None,
	reference_date: str | None = None,
	references: list[dict] | None = None,
	property_name: str | None = None,
	property_unit: str | None = None,
	remarks: str | None = None,
	submit: bool = True,
) -> frappe.model.document.Document:
	"""Create a native ERPNext Payment Entry using erpnext's own defaults and exchange rates."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	if references and len(references) == 1 and references[0].get("reference_doctype") in (
		"Sales Invoice",
		"Purchase Invoice",
	):
		ref = references[0]
		pe = get_payment_entry(
			ref["reference_doctype"],
			ref["reference_name"],
			party_amount=flt(paid_amount),
		)
	else:
		pe = frappe.new_doc("Payment Entry")
		pe.payment_type = payment_type
		pe.company = company
		pe.party_type = party_type
		pe.party = party
		pe.posting_date = getdate(posting_date or nowdate())
		pe.paid_amount = flt(paid_amount)
		pe.received_amount = flt(paid_amount)
		if paid_from:
			pe.paid_from = paid_from
		if paid_to:
			pe.paid_to = paid_to
		pe.setup_party_account_field()
		pe.set_missing_values()
		if references:
			for ref in references:
				pe.append("references", ref)

	pe.posting_date = getdate(posting_date or nowdate())
	if mode_of_payment:
		pe.mode_of_payment = mode_of_payment
		if not paid_to and payment_type == "Receive":
			mop_acc = frappe.db.get_value(
				"Mode of Payment Account",
				{"parent": mode_of_payment, "company": company},
				"default_account",
			)
			if mop_acc:
				pe.paid_to = mop_acc
		elif not paid_from and payment_type == "Pay":
			mop_acc = frappe.db.get_value(
				"Mode of Payment Account",
				{"parent": mode_of_payment, "company": company},
				"default_account",
			)
			if mop_acc:
				pe.paid_from = mop_acc

	if paid_from:
		pe.paid_from = paid_from
	if paid_to:
		pe.paid_to = paid_to
	if reference_no:
		pe.reference_no = reference_no
	if reference_date:
		pe.reference_date = getdate(reference_date)
	elif not pe.reference_date:
		pe.reference_date = pe.posting_date
	if remarks:
		pe.remarks = remarks

	cost_center = get_property_cost_center(property_name, company)
	if cost_center and pe.meta.has_field("cost_center"):
		pe.cost_center = cost_center

	apply_property_dimensions(pe, property_name=property_name, property_unit=property_unit)
	pe.set_amounts()
	pe.insert()
	if submit:
		pe.submit()
	return pe
