"""Agency accounting and Landlord Settlement service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_required_account, require_feature


def _supplier_party_fields(account: str, supplier: str) -> dict:
	acc_type = frappe.db.get_value("Account", account, "account_type")
	if acc_type in ("Receivable", "Payable"):
		return {"party_type": "Supplier", "party": supplier}
	return {}


def populate_settlement_lines(settlement_doc) -> list[dict]:
	"""Gather unsettled agency collections and approved maintenance for a Landlord Settlement."""
	pma = frappe.get_doc("Property Management Agreement", settlement_doc.management_agreement)
	properties = [r.property for r in pma.properties_covered if r.active]
	if not properties:
		return []

	already_settled = set(
		frappe.db.sql_list(
			"""
			SELECT lsl.reference_name
			FROM `tabLandlord Settlement Line` lsl
			INNER JOIN `tabLandlord Settlement` ls ON ls.name = lsl.parent
			WHERE ls.docstatus = 1
			  AND ls.name != %s
			  AND lsl.reference_name IS NOT NULL
			""",
			(settlement_doc.name or "",),
		)
	)

	lines: list[dict] = []
	# Paid agency invoices in period
	invoices = frappe.db.sql(
		"""
		SELECT DISTINCT si.name, si.posting_date, si.grand_total, si.outstanding_amount, si.property
		FROM `tabSales Invoice` si
		WHERE si.company = %s
		  AND si.docstatus = 1
		  AND si.property IN %s
		  AND si.posting_date BETWEEN %s AND %s
		""",
		(settlement_doc.company, tuple(properties), settlement_doc.period_start, settlement_doc.period_end),
		as_dict=True,
	)

	total_collected = 0.0
	for inv in invoices:
		if inv.name in already_settled:
			continue
		collected = flt(inv.grand_total) - flt(inv.outstanding_amount)
		if collected <= 0:
			continue
		total_collected += collected
		lines.append(
			{
				"line_type": "Rental Collection",
				"reference_doctype": "Sales Invoice",
				"reference_name": inv.name,
				"property": inv.property,
				"posting_date": inv.posting_date,
				"amount": flt(collected, 2),
				"remarks": f"Collected on {inv.name}",
			}
		)

	# Approved landlord-borne maintenance
	maints = frappe.db.sql(
		"""
		SELECT name, property, actual_completion_date, actual_cost
		FROM `tabProperty Maintenance`
		WHERE company = %s
		  AND property IN %s
		  AND approved_by_landlord = 1
		  AND maintenance_status = 'Completed'
		  AND actual_cost > 0
		  AND actual_completion_date BETWEEN %s AND %s
		""",
		(settlement_doc.company, tuple(properties), settlement_doc.period_start, settlement_doc.period_end),
		as_dict=True,
	)
	for m in maints:
		if m.name in already_settled:
			continue
		lines.append(
			{
				"line_type": "Approved Maintenance",
				"reference_doctype": "Property Maintenance",
				"reference_name": m.name,
				"property": m.property,
				"posting_date": m.actual_completion_date,
				"amount": flt(m.actual_cost, 2),
				"remarks": f"Approved maintenance {m.name}",
			}
		)

	# Management Fee
	fee_amt = 0.0
	if pma.fee_calculation_method in ("Percentage of Eligible Rent Collected", "Combination"):
		fee_amt += flt(total_collected * flt(pma.management_fee_percentage) / 100.0, 2)
	if pma.fee_calculation_method in ("Fixed Monthly Management Fee", "Combination"):
		fee_amt += flt(pma.fixed_management_fee, 2)

	if fee_amt > 0:
		lines.append(
			{
				"line_type": "Management Fee",
				"reference_doctype": "Property Management Agreement",
				"reference_name": f"{pma.name}:{settlement_doc.period_start}:{settlement_doc.period_end}",
				"property": properties[0],
				"posting_date": settlement_doc.period_end,
				"amount": flt(fee_amt, 2),
				"remarks": f"Management fee ({pma.fee_calculation_method})",
			}
		)

	return lines


def post_landlord_settlement(settlement_doc, payout_amount: float | None = None) -> dict[str, str]:
	"""Post management fee recognition and landlord payout via native Journal Entries."""
	require_feature("landlord_management", "Landlord Management")
	payable_acc = get_required_account(
		settlement_doc.company, "landlord_funds_payable_account", "Landlord Funds Payable Account"
	)
	client_bank = get_required_account(
		settlement_doc.company, "client_funds_bank_account", "Client Funds Bank Account"
	)
	fee_income_acc = get_required_account(
		settlement_doc.company, "property_management_fee_income_account", "Property Management Fee Income Account"
	)

	result: dict[str, str] = {}
	fee_amt = flt(settlement_doc.management_fees)
	if fee_amt > 0 and not settlement_doc.fee_journal_entry:
		fee_je = create_journal_entry(
			company=settlement_doc.company,
			posting_date=settlement_doc.settlement_date or nowdate(),
			user_remark=f"Management Fee for Landlord Settlement {settlement_doc.name}",
			accounts=[
				{
					"account": payable_acc,
					"debit_in_account_currency": fee_amt,
					**_supplier_party_fields(payable_acc, settlement_doc.landlord),
				},
				{"account": fee_income_acc, "credit_in_account_currency": fee_amt},
			],
			submit=True,
		)
		result["fee_journal_entry"] = fee_je.name

	pay_amt = flt(payout_amount if payout_amount is not None else settlement_doc.amount_payable)
	if pay_amt > flt(settlement_doc.amount_payable) + 0.01:
		frappe.throw(_("Payout amount ({0}) cannot exceed Amount Payable ({1}).").format(pay_amt, settlement_doc.amount_payable))

	if pay_amt > 0:
		payout_je = create_journal_entry(
			company=settlement_doc.company,
			posting_date=settlement_doc.settlement_date or nowdate(),
			user_remark=f"Landlord Payout for Settlement {settlement_doc.name}",
			accounts=[
				{
					"account": payable_acc,
					"debit_in_account_currency": pay_amt,
					**_supplier_party_fields(payable_acc, settlement_doc.landlord),
				},
				{"account": client_bank, "credit_in_account_currency": pay_amt},
			],
			submit=True,
		)
		result["payout_journal_entry"] = payout_je.name

	return result
