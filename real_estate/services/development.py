"""Property development project costing and WIP capitalization/allocation service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_required_account, require_feature


def get_project_accumulated_cost(project: str, company: str) -> float:
	"""Sum eligible submitted development costs posted to GL for the given Project."""
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(debit - credit), 0) AS net_cost
		FROM `tabGL Entry`
		WHERE company = %s
		  AND project = %s
		  AND is_cancelled = 0
		""",
		(company, project),
		as_dict=True,
	)
	return flt(row[0].net_cost if row else 0.0, 2)


@frappe.whitelist()
def allocate_development_wip(
	project: str,
	company: str,
	property_name: str,
	allocation_amount: float,
	target_classification: str = "Property Inventory Held for Sale",
	posting_date: str | None = None,
) -> str:
	"""Capitalise/transfer accumulated Development WIP to Property Inventory or Investment Property."""
	require_feature("property_development", "Property Development")
	amt = flt(allocation_amount)
	if amt <= 0:
		frappe.throw(_("Allocation amount must be greater than zero."))

	accumulated = get_project_accumulated_cost(project, company)
	if amt > accumulated + 0.01:
		frappe.throw(
			_("Cannot allocate {0} because eligible accumulated Project cost is only {1}.").format(
				amt, accumulated
			)
		)

	wip_acc = get_required_account(company, "property_development_wip_account", "Property Development WIP Account")
	if target_classification == "Investment Property":
		target_acc = get_required_account(company, "investment_property_account", "Investment Property Account")
	else:
		target_acc = get_required_account(company, "property_inventory_account", "Property Inventory Account")

	je = create_journal_entry(
		company=company,
		posting_date=posting_date or nowdate(),
		user_remark=f"Development WIP Allocation for Project {project} ({property_name})",
		property_name=property_name,
		accounts=[
			{"account": target_acc, "debit_in_account_currency": amt, "project": project},
			{"account": wip_acc, "credit_in_account_currency": amt, "project": project},
		],
		submit=True,
	)
	return je.name
