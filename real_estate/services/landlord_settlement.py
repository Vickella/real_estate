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
	"""Gather unsettled agency receipt allocations (by Payment Entry posting date) and approved maintenance."""
	require_feature("landlord_management", "Landlord Management", company=settlement_doc.company)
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

	# 1. Submitted Payment Entry Allocations against agency property Sales Invoices in the period
	receipt_allocs = frappe.db.sql(
		"""
		SELECT
			per.name AS alloc_id,
			pe.name AS payment_entry,
			pe.posting_date,
			per.allocated_amount,
			si.name AS sales_invoice,
			si.property
		FROM `tabPayment Entry Reference` per
		INNER JOIN `tabPayment Entry` pe ON pe.name = per.parent
		INNER JOIN `tabSales Invoice` si ON si.name = per.reference_name
		WHERE pe.company = %s
		  AND pe.docstatus = 1
		  AND pe.payment_type = 'Receive'
		  AND per.reference_doctype = 'Sales Invoice'
		  AND si.docstatus = 1
		  AND si.property IN %s
		  AND pe.posting_date BETWEEN %s AND %s
		ORDER BY pe.posting_date ASC, pe.name ASC
		""",
		(settlement_doc.company, tuple(properties), settlement_doc.period_start, settlement_doc.period_end),
		as_dict=True,
	)

	total_collected = 0.0
	for alloc in receipt_allocs:
		if alloc.alloc_id in already_settled:
			continue
		amt = flt(alloc.allocated_amount)
		if amt <= 0:
			continue
		total_collected += amt
		lines.append(
			{
				"line_type": "Rental Collection",
				"reference_doctype": "Payment Entry Reference",
				"reference_name": alloc.alloc_id,
				"property": alloc.property,
				"posting_date": alloc.posting_date,
				"amount": flt(amt, 2),
				"remarks": f"Receipt {alloc.payment_entry} allocated to {alloc.sales_invoice}",
			}
		)

	# 2. Approved landlord-borne maintenance (reconciled to actual Purchase Invoice / Stock Entry)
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

	# 3. Management Fee (deduplicated per agreement + period)
	fee_ref = f"{pma.name}:{settlement_doc.period_start}:{settlement_doc.period_end}"
	if fee_ref not in already_settled:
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
					"reference_name": fee_ref,
					"property": properties[0],
					"posting_date": settlement_doc.period_end,
					"amount": flt(fee_amt, 2),
					"remarks": f"Management fee ({pma.fee_calculation_method})",
				}
			)

	return lines


def post_landlord_settlement(settlement_doc, payout_amount: float | None = None) -> dict[str, str]:
	"""Post management fee recognition and landlord payout via native Journal Entries with concurrency lock."""
	require_feature("landlord_management", "Landlord Management", company=settlement_doc.company)
	user_roles = set(frappe.get_roles())
	if not (user_roles & {"Real Estate Accountant", "Real Estate Manager", "System Manager"}):
		frappe.throw(
			_("Only a Real Estate Accountant or Real Estate Manager may approve and post Landlord Settlements."),
			frappe.PermissionError,
		)

	# Lock settlement row to prevent concurrent double payouts
	frappe.db.sql("SELECT name FROM `tabLandlord Settlement` WHERE name = %s FOR UPDATE", (settlement_doc.name,))
	settlement_doc.reload()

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

	remaining_payable = flt(flt(settlement_doc.amount_payable) - flt(settlement_doc.amount_paid), 2)
	pay_amt = flt(payout_amount if payout_amount is not None else remaining_payable)
	if pay_amt <= 0:
		frappe.throw(_("Payout amount must be greater than zero."))
	if pay_amt > remaining_payable + 0.01:
		frappe.throw(
			_("Payout amount ({0}) exceeds remaining unpaid settlement balance ({1}).").format(
				pay_amt, remaining_payable
			)
		)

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
