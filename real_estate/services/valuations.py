"""Property Valuation and IAS 40 Fair Value accounting service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_required_account, require_feature


def post_valuation_adjustment(valuation_doc) -> str | None:
	"""Post approved Fair Value Gain/Loss Journal Entry for Investment Property (IAS 40)."""
	require_feature("property_valuation", "Property Valuation")
	if valuation_doc.valuation_type == "Indicative Market Value":
		return None
	if valuation_doc.accounting_treatment == "No Accounting Posting (Disclosure Only)":
		return None

	prop_class = frappe.db.get_value("Property", valuation_doc.property, "accounting_classification")
	if prop_class == "Property Inventory Held for Sale":
		frappe.throw(
			_("IAS 40 Fair Value Gain accounting cannot be applied to Property Inventory Held for Sale.")
		)

	movement = flt(valuation_doc.valuation_movement)
	if abs(movement) < 0.01:
		return None

	inv_prop_acc = get_required_account(
		valuation_doc.company, "investment_property_account", "Investment Property Account"
	)

	if movement > 0:
		gain_acc = get_required_account(
			valuation_doc.company, "property_fair_value_gain_account", "Property Fair Value Gain Account"
		)
		accounts = [
			{"account": inv_prop_acc, "debit_in_account_currency": movement},
			{"account": gain_acc, "credit_in_account_currency": movement},
		]
	else:
		loss_amt = abs(movement)
		loss_acc = get_required_account(
			valuation_doc.company, "property_fair_value_loss_account", "Property Fair Value Loss Account"
		)
		accounts = [
			{"account": loss_acc, "debit_in_account_currency": loss_amt},
			{"account": inv_prop_acc, "credit_in_account_currency": loss_amt},
		]

	je = create_journal_entry(
		company=valuation_doc.company,
		posting_date=valuation_doc.valuation_date or nowdate(),
		user_remark=f"Property Valuation Adjustment ({valuation_doc.name}) for {valuation_doc.property}",
		property_name=valuation_doc.property,
		property_unit=valuation_doc.property_unit,
		accounts=accounts,
		submit=True,
	)
	return je.name
