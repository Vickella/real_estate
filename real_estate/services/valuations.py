"""Property Valuation and IAS 40 Fair Value accounting service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_company_settings, get_required_account, require_feature


def get_reconciled_carrying_amount(company: str, property_name: str) -> float:
	"""Return GL carrying amount for an Investment Property, falling back to purchase_cost if no GL exists."""
	comp_settings = get_company_settings(company, required=False)
	inv_acc = comp_settings.investment_property_account if comp_settings else None
	if inv_acc:
		gl = frappe.db.sql(
			"""
			SELECT COALESCE(SUM(debit - credit), 0) AS bal
			FROM `tabGL Entry`
			WHERE company = %s AND property = %s AND account = %s AND is_cancelled = 0
			""",
			(company, property_name, inv_acc),
			as_dict=True,
		)
		if gl and flt(gl[0].bal) > 0:
			return flt(gl[0].bal, 2)

	prop = frappe.db.get_value("Property", property_name, ["current_valuation", "purchase_cost"], as_dict=True)
	if prop:
		return flt(prop.current_valuation or prop.purchase_cost, 2)
	return 0.0


def post_valuation_adjustment(valuation_doc) -> str | None:
	"""Post approved Fair Value Gain/Loss Journal Entry for Investment Property (IAS 40)."""
	require_feature("property_valuation", "Property Valuation", company=valuation_doc.company)
	user_roles = set(frappe.get_roles())
	if not (user_roles & {"Real Estate Accountant", "Real Estate Manager", "System Manager"}):
		frappe.throw(
			_("Only a Real Estate Accountant or Real Estate Manager may post accounting valuations."),
			frappe.PermissionError,
		)

	if valuation_doc.valuation_type == "Indicative Market Value":
		return None
	if valuation_doc.accounting_treatment == "No Accounting Posting (Disclosure Only)":
		return None

	prop = frappe.db.get_value(
		"Property",
		valuation_doc.property,
		["accounting_classification", "ownership_type", "applicable_valuation_policy"],
		as_dict=True,
	)
	if not prop:
		frappe.throw(_("Property {0} not found.").format(valuation_doc.property))

	if prop.ownership_type == "Third-Party Managed" or prop.accounting_classification != "Investment Property":
		frappe.throw(
			_("IAS 40 Fair Value accounting applies only to company-owned Investment Property, not {0}.").format(
				prop.accounting_classification
			)
		)

	comp_settings = get_company_settings(valuation_doc.company, required=True)
	effective_policy = (
		comp_settings.valuation_policy
		if prop.applicable_valuation_policy in (None, "", "Company Default")
		else prop.applicable_valuation_policy
	)
	if effective_policy != "Fair Value Model (IAS 40)":
		frappe.throw(
			_("Property {0} uses '{1}'. IAS 40 Fair Value postings require 'Fair Value Model (IAS 40)'.").format(
				valuation_doc.property, effective_policy
			)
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
