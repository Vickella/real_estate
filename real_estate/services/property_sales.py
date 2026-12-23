"""Property Sale Agreement instalment calculation, reservation expiry, and revenue recognition."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_months, flt, getdate, nowdate

from real_estate.services.accounting import create_journal_entry, create_payment_entry
from real_estate.services.settings import get_company_settings, get_required_account, is_feature_enabled, require_feature


def generate_instalment_schedule(psa_doc) -> list[dict]:
	"""Calculate instalment rows with accurate final-instalment rounding."""
	net_price = flt(psa_doc.agreed_selling_price) - flt(psa_doc.discount_amount)
	if net_price <= 0:
		frappe.throw(_("Net Selling Price must be greater than zero."))

	deposit = flt(psa_doc.deposit_required)
	balance = flt(net_price - deposit, 2)
	plan = psa_doc.payment_plan or "Cash Sale"
	start = getdate(psa_doc.agreement_date or nowdate())
	rows: list[dict] = []
	idx = 1

	if deposit > 0:
		rows.append(
			{
				"instalment_number": idx,
				"due_date": start,
				"instalment_amount": flt(deposit, 2),
				"amount_paid": 0.0,
				"outstanding_amount": flt(deposit, 2),
				"status": "Pending",
			}
		)
		idx += 1

	if plan == "Cash Sale":
		if balance > 0:
			rows.append(
				{
					"instalment_number": idx,
					"due_date": start,
					"instalment_amount": balance,
					"amount_paid": 0.0,
					"outstanding_amount": balance,
					"status": "Pending",
				}
			)
	elif plan == "Deposit and Balance":
		if balance > 0:
			rows.append(
				{
					"instalment_number": idx,
					"due_date": getdate(psa_doc.expected_completion_date or add_months(start, 3)),
					"instalment_amount": balance,
					"amount_paid": 0.0,
					"outstanding_amount": balance,
					"status": "Pending",
				}
			)
	elif plan == "Monthly Instalments":
		count = max(1, int(psa_doc.number_of_instalments or 12))
		if balance > 0:
			base_inst = flt(balance / count, 2)
			allocated = 0.0
			for i in range(count):
				amt = flt(balance - allocated, 2) if i == count - 1 else base_inst
				allocated += amt
				rows.append(
					{
						"instalment_number": idx,
						"due_date": add_months(start, i + 1),
						"instalment_amount": amt,
						"amount_paid": 0.0,
						"outstanding_amount": amt,
						"status": "Pending",
					}
				)
				idx += 1
	return rows


def record_sale_payment(
	psa_name: str,
	amount: float,
	bank_or_cash_account: str,
	posting_date: str | None = None,
	instalment_row_name: str | None = None,
	remarks: str | None = None,
) -> str:
	"""Record buyer cash receipt into Customer Advance Liability (before revenue recognition)."""
	psa = frappe.get_doc("Property Sale Agreement", psa_name)
	if not (is_feature_enabled("property_sales", company=psa.company) or is_feature_enabled("stand_sales", company=psa.company)):
		frappe.throw(_("Property Sales / Stand Sales is disabled for Company {0}.").format(psa.company))
	if psa.docstatus != 1:
		frappe.throw(_("Property Sale Agreement {0} must be submitted.").format(psa.name))
	amt = flt(amount)
	if amt <= 0:
		frappe.throw(_("Payment amount must be greater than zero."))

	# Lock agreement row to prevent concurrent over-allocation
	frappe.db.sql(
		"SELECT name FROM `tabProperty Sale Agreement` WHERE name = %s FOR UPDATE",
		(psa.name,),
	)
	psa.reload()

	net_price = flt(psa.agreed_selling_price) - flt(psa.discount_amount)
	if flt(psa.total_amount_paid) + amt > net_price + 0.01:
		frappe.throw(
			_("Payment ({0}) would exceed remaining balance ({1}).").format(
				amt, flt(net_price - flt(psa.total_amount_paid), 2)
			)
		)

	adv_acc = get_required_account(
		psa.company, "customer_advance_liability_account", "Customer Advance Liability Account"
	)

	acc_type = frappe.db.get_value("Account", adv_acc, "account_type")
	credit_row = {"account": adv_acc, "credit_in_account_currency": amt}
	if acc_type in ("Receivable", "Payable"):
		credit_row.update({"party_type": "Customer", "party": psa.buyer})

	je = create_journal_entry(
		company=psa.company,
		posting_date=posting_date or nowdate(),
		user_remark=remarks or f"Property Sale Advance Receipt for {psa.name} ({psa.property_unit})",
		property_name=psa.property,
		property_unit=psa.property_unit,
		accounts=[
			{"account": bank_or_cash_account, "debit_in_account_currency": amt},
			credit_row,
		],
		submit=True,
	)

	# Allocate payment across instalments without overwriting prior transaction history
	remaining = amt
	for row in psa.instalment_schedule:
		if instalment_row_name and row.name != instalment_row_name:
			continue
		if remaining <= 0.001:
			break
		out = flt(row.outstanding_amount)
		if out <= 0:
			continue
		alloc = min(remaining, out)
		new_paid = flt(row.amount_paid) + alloc
		new_out = flt(flt(row.instalment_amount) - new_paid, 2)
		status = "Paid" if new_out <= 0.005 else "Partially Paid"
		prev_links = [x.strip() for x in (row.linked_transaction or "").split(",") if x.strip()]
		if je.name not in prev_links:
			prev_links.append(je.name)
		frappe.db.set_value(
			"Property Sale Instalment",
			row.name,
			{
				"amount_paid": new_paid,
				"outstanding_amount": max(0.0, new_out),
				"status": status,
				"linked_transaction": ", ".join(prev_links),
			},
		)
		remaining -= alloc

	total_paid = flt(psa.total_amount_paid) + amt
	new_status = "Fully Settled" if total_paid >= net_price - 0.01 else "Payment in Progress"
	psa.db_set("total_amount_paid", total_paid)
	psa.db_set("agreement_status", new_status)
	return je.name


def recognise_property_sale_revenue(
	psa_name: str,
	posting_date: str | None = None,
	cost_of_sale_amount: float = 0.0,
) -> str:
	"""Recognise property sale revenue from Customer Advance Liability when transfer of control is approved."""
	user_roles = set(frappe.get_roles())
	if not (user_roles & {"Real Estate Accountant", "Real Estate Manager", "System Manager"}):
		frappe.throw(
			_("Only a Real Estate Accountant or Real Estate Manager may recognise property sale revenue."),
			frappe.PermissionError,
		)

	psa = frappe.get_doc("Property Sale Agreement", psa_name)
	if not (is_feature_enabled("property_sales", company=psa.company) or is_feature_enabled("stand_sales", company=psa.company)):
		frappe.throw(_("Property Sales / Stand Sales is disabled for Company {0}.").format(psa.company))
	if psa.docstatus != 1:
		frappe.throw(_("Property Sale Agreement {0} must be submitted.").format(psa.name))

	frappe.db.sql(
		"SELECT name FROM `tabProperty Sale Agreement` WHERE name = %s FOR UPDATE",
		(psa.name,),
	)
	psa.reload()

	if psa.revenue_recognised:
		frappe.throw(_("Revenue has already been recognised for {0} on {1}.").format(psa.name, psa.revenue_journal_entry))

	if not psa.transfer_of_control_approved or not psa.transfer_of_control_date:
		frappe.throw(
			_(
				"Transfer of Control must be approved with a Transfer of Control Date before recognising revenue."
			)
		)

	comp_settings = get_company_settings(psa.company, required=True)
	if comp_settings.revenue_recognition_policy == "Over Time (Percentage of Completion)":
		frappe.throw(_("Over Time (Percentage of Completion) is not supported in this release."))

	net_price = flt(psa.agreed_selling_price) - flt(psa.discount_amount)
	if comp_settings.revenue_recognition_policy == "On Full Settlement" and flt(psa.total_amount_paid) < net_price - 0.01:
		frappe.throw(
			_("Company policy requires Full Settlement before recognising property sale revenue.")
		)

	prop_class = frappe.db.get_value("Property", psa.property, "accounting_classification")
	if prop_class == "Investment Property":
		frappe.throw(
			_("Property {0} is classified as Investment Property. Use Asset Disposal accounting rather than ordinary inventory sale revenue.").format(
				psa.property
			)
		)

	adv_acc = get_required_account(
		psa.company, "customer_advance_liability_account", "Customer Advance Liability Account"
	)
	rev_acc = get_required_account(
		psa.company, "property_sales_revenue_account", "Property Sales Revenue Account"
	)
	if flt(psa.total_amount_paid) < net_price - 0.01:
		buyer_rec = get_required_account(psa.company, "tenant_receivable_account", "Buyer Receivable Account")
	else:
		buyer_rec = None

	accounts = []
	adv_used = min(flt(psa.total_amount_paid), net_price)
	if adv_used > 0:
		acc_type = frappe.db.get_value("Account", adv_acc, "account_type")
		row = {"account": adv_acc, "debit_in_account_currency": adv_used}
		if acc_type in ("Receivable", "Payable"):
			row.update({"party_type": "Customer", "party": psa.buyer})
		accounts.append(row)

	unpaid_balance = flt(net_price - adv_used, 2)
	if unpaid_balance > 0 and buyer_rec:
		accounts.append(
			{
				"account": buyer_rec,
				"debit_in_account_currency": unpaid_balance,
				"party_type": "Customer",
				"party": psa.buyer,
			}
		)

	accounts.append({"account": rev_acc, "credit_in_account_currency": net_price})

	unit_allocated_cost = flt(frappe.db.get_value("Property Unit", psa.property_unit, "allocated_cost"))
	cos_amt = unit_allocated_cost if unit_allocated_cost > 0 else flt(cost_of_sale_amount)

	if cos_amt > 0:
		cos_acc = get_required_account(psa.company, "property_cost_of_sales_account", "Property Cost of Sales Account")
		inv_acc = get_required_account(psa.company, "property_inventory_account", "Property Inventory Account")
		accounts.append({"account": cos_acc, "debit_in_account_currency": cos_amt})
		accounts.append({"account": inv_acc, "credit_in_account_currency": cos_amt})

	je = create_journal_entry(
		company=psa.company,
		posting_date=posting_date or psa.transfer_of_control_date or nowdate(),
		user_remark=f"Property Sale Revenue Recognition for {psa.name} ({psa.property_unit})",
		property_name=psa.property,
		property_unit=psa.property_unit,
		accounts=accounts,
		submit=True,
	)

	psa.db_set("derived_inventory_cost", cos_amt)
	psa.db_set("revenue_recognised", 1)
	psa.db_set("revenue_journal_entry", je.name)
	return je.name


def release_expired_reservations() -> int:
	"""Scheduled job: release Reserved units whose draft reservation expired."""
	if not is_feature_enabled("property_sales") and not is_feature_enabled("stand_sales"):
		return 0
	today = getdate(nowdate())
	expired = frappe.get_all(
		"Property Sale Agreement",
		filters={
			"docstatus": 0,
			"agreement_status": "Reserved",
			"reservation_expiry_date": ["<", today],
		},
		fields=["name", "property_unit"],
	)
	released = 0
	for rec in expired:
		frappe.db.set_value("Property Sale Agreement", rec.name, "agreement_status", "Reservation Expired")
		active_exists = frappe.db.exists(
			"Property Sale Agreement",
			{"property_unit": rec.property_unit, "docstatus": 1, "agreement_status": ["not in", ["Cancelled", "Reservation Expired"]]},
		)
		if not active_exists and rec.property_unit:
			frappe.db.set_value("Property Unit", rec.property_unit, "unit_status", "Available")
			released += 1
	return released
