"""Security Deposit collection, refund, and arrears application via native ERPNext accounting."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_required_account, require_feature


def _maybe_party_fields(account: str, party: str) -> dict:
	"""Return party_type/party dict only if the ERPNext Account type supports party tracking."""
	acc_type = frappe.db.get_value("Account", account, "account_type")
	if acc_type in ("Receivable", "Payable"):
		return {"party_type": "Customer", "party": party}
	return {}


def collect_security_deposit(
	deposit_name: str,
	amount: float,
	bank_or_cash_account: str,
	posting_date: str | None = None,
	remarks: str | None = None,
) -> str:
	"""Record receipt of a refundable security deposit as a liability (never rental revenue)."""
	require_feature("security_deposits", "Security Deposits")
	dep = frappe.get_doc("Security Deposit", deposit_name)
	amt = flt(amount)
	if amt <= 0:
		frappe.throw(_("Collection amount must be greater than zero."))

	liability_acc = get_required_account(
		dep.company, "tenant_security_deposit_liability_account", "Tenant Security Deposit Liability Account"
	)
	bank_company = frappe.db.get_value("Account", bank_or_cash_account, "company")
	if bank_company != dep.company:
		frappe.throw(_("Bank/Cash account {0} must belong to Company {1}.").format(bank_or_cash_account, dep.company))

	je = create_journal_entry(
		company=dep.company,
		posting_date=posting_date or nowdate(),
		user_remark=remarks or f"Security Deposit Collection for {dep.name} (Lease {dep.lease_agreement})",
		property_name=dep.property,
		property_unit=dep.property_unit,
		accounts=[
			{"account": bank_or_cash_account, "debit_in_account_currency": amt},
			{
				"account": liability_acc,
				"credit_in_account_currency": amt,
				**_maybe_party_fields(liability_acc, dep.tenant),
			},
		],
		submit=True,
	)

	dep.append(
		"deposit_entries",
		{
			"entry_type": "Collection",
			"posting_date": getdate(posting_date or nowdate()),
			"amount": amt,
			"bank_or_cash_account": bank_or_cash_account,
			"journal_entry": je.name,
			"remarks": remarks or "Deposit collected",
		},
	)
	dep.recalculate_balances()
	dep.save()
	return je.name


def on_journal_entry_cancel(doc, method=None) -> None:
	"""When a Journal Entry linked to a Security Deposit is cancelled, remove the entry and recalculate balances."""
	linked_rows = frappe.get_all(
		"Security Deposit Entry",
		filters={"journal_entry": doc.name},
		fields=["name", "parent"],
	)
	if not linked_rows:
		return
	for lr in linked_rows:
		dep = frappe.get_doc("Security Deposit", lr.parent)
		dep.deposit_entries = [r for r in dep.deposit_entries if r.name != lr.name]
		dep.recalculate_balances()
		dep.save(ignore_permissions=True)


def refund_security_deposit(
	deposit_name: str,
	amount: float,
	bank_or_cash_account: str,
	posting_date: str | None = None,
	remarks: str | None = None,
) -> str:
	"""Refund part or all of a held security deposit, validating against available balance."""
	dep = frappe.get_doc("Security Deposit", deposit_name)
	require_feature("security_deposits", "Security Deposits", company=dep.company)
	frappe.db.sql("SELECT name FROM `tabSecurity Deposit` WHERE name = %s FOR UPDATE", (dep.name,))
	dep.reload()
	dep.recalculate_balances()
	amt = flt(amount)
	if amt <= 0:
		frappe.throw(_("Refund amount must be greater than zero."))
	if amt > flt(dep.deposit_balance) + 0.001:
		frappe.throw(
			_("Refund amount ({0}) exceeds available Security Deposit balance ({1}).").format(
				amt, dep.deposit_balance
			)
		)

	liability_acc = get_required_account(
		dep.company, "tenant_security_deposit_liability_account", "Tenant Security Deposit Liability Account"
	)

	je = create_journal_entry(
		company=dep.company,
		posting_date=posting_date or nowdate(),
		user_remark=remarks or f"Security Deposit Refund for {dep.name} (Lease {dep.lease_agreement})",
		property_name=dep.property,
		property_unit=dep.property_unit,
		accounts=[
			{
				"account": liability_acc,
				"debit_in_account_currency": amt,
				**_maybe_party_fields(liability_acc, dep.tenant),
			},
			{"account": bank_or_cash_account, "credit_in_account_currency": amt},
		],
		submit=True,
	)

	dep.append(
		"deposit_entries",
		{
			"entry_type": "Refund",
			"posting_date": getdate(posting_date or nowdate()),
			"amount": amt,
			"bank_or_cash_account": bank_or_cash_account,
			"journal_entry": je.name,
			"remarks": remarks or "Deposit refunded",
		},
	)
	dep.recalculate_balances()
	dep.save()
	return je.name


def on_journal_entry_cancel(doc, method=None) -> None:
	"""When a Journal Entry linked to a Security Deposit is cancelled, remove the entry and recalculate balances."""
	linked_rows = frappe.get_all(
		"Security Deposit Entry",
		filters={"journal_entry": doc.name},
		fields=["name", "parent"],
	)
	if not linked_rows:
		return
	for lr in linked_rows:
		dep = frappe.get_doc("Security Deposit", lr.parent)
		dep.deposit_entries = [r for r in dep.deposit_entries if r.name != lr.name]
		dep.recalculate_balances()
		dep.save(ignore_permissions=True)


def apply_deposit_to_invoice(
	deposit_name: str,
	sales_invoice: str,
	amount: float,
	posting_date: str | None = None,
	remarks: str | None = None,
) -> str:
	"""Apply available security deposit against an outstanding Sales Invoice via native Journal Entry."""
	dep = frappe.get_doc("Security Deposit", deposit_name)
	require_feature("security_deposits", "Security Deposits", company=dep.company)
	frappe.db.sql("SELECT name FROM `tabSecurity Deposit` WHERE name = %s FOR UPDATE", (dep.name,))
	dep.reload()
	dep.recalculate_balances()
	amt = flt(amount)
	if amt <= 0:
		frappe.throw(_("Application amount must be greater than zero."))
	if amt > flt(dep.deposit_balance) + 0.001:
		frappe.throw(
			_("Application amount ({0}) exceeds available Security Deposit balance ({1}).").format(
				amt, dep.deposit_balance
			)
		)

	inv = frappe.db.get_value(
		"Sales Invoice",
		sales_invoice,
		["company", "customer", "debit_to", "outstanding_amount", "docstatus"],
		as_dict=True,
	)
	if not inv or inv.docstatus != 1:
		frappe.throw(_("Sales Invoice {0} must be submitted.").format(sales_invoice))
	if inv.company != dep.company or inv.customer != dep.tenant:
		frappe.throw(_("Sales Invoice {0} does not match Security Deposit company/tenant.").format(sales_invoice))
	if amt > flt(inv.outstanding_amount) + 0.001:
		frappe.throw(
			_("Application amount ({0}) exceeds Sales Invoice {1} outstanding amount ({2}).").format(
				amt, sales_invoice, inv.outstanding_amount
			)
		)

	liability_acc = get_required_account(
		dep.company, "tenant_security_deposit_liability_account", "Tenant Security Deposit Liability Account"
	)

	je = create_journal_entry(
		company=dep.company,
		posting_date=posting_date or nowdate(),
		user_remark=remarks or f"Security Deposit {dep.name} applied to {sales_invoice}",
		property_name=dep.property,
		property_unit=dep.property_unit,
		accounts=[
			{
				"account": liability_acc,
				"debit_in_account_currency": amt,
				**_maybe_party_fields(liability_acc, dep.tenant),
			},
			{
				"account": inv.debit_to,
				"credit_in_account_currency": amt,
				"party_type": "Customer",
				"party": dep.tenant,
				"reference_type": "Sales Invoice",
				"reference_name": sales_invoice,
			},
		],
		submit=True,
	)

	dep.append(
		"deposit_entries",
		{
			"entry_type": "Application to Arrears",
			"posting_date": getdate(posting_date or nowdate()),
			"amount": amt,
			"sales_invoice": sales_invoice,
			"journal_entry": je.name,
			"remarks": remarks or f"Applied to {sales_invoice}",
		},
	)
	dep.recalculate_balances()
	dep.save()
	return je.name


def on_journal_entry_cancel(doc, method=None) -> None:
	"""When a Journal Entry linked to a Security Deposit is cancelled, remove the entry and recalculate balances."""
	linked_rows = frappe.get_all(
		"Security Deposit Entry",
		filters={"journal_entry": doc.name},
		fields=["name", "parent"],
	)
	if not linked_rows:
		return
	for lr in linked_rows:
		dep = frappe.get_doc("Security Deposit", lr.parent)
		dep.deposit_entries = [r for r in dep.deposit_entries if r.name != lr.name]
		dep.recalculate_balances()
		dep.save(ignore_permissions=True)
