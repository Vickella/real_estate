"""Property development project costing and WIP capitalization/allocation service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.services.accounting import create_journal_entry
from real_estate.services.settings import get_company_settings, get_required_account, require_feature


def get_project_cost_summary(project: str, company: str) -> dict[str, float]:
	"""Return reconciled development WIP & budget metrics restricted to the Development WIP account."""
	comp_settings = get_company_settings(company, required=False)
	wip_acc = comp_settings.property_development_wip_account if comp_settings else None
	budget = flt(frappe.db.get_value("Project", project, "re_budgeted_development_cost"))

	if wip_acc:
		row = frappe.db.sql(
			"""
			SELECT
				COALESCE(SUM(debit), 0) AS total_wip_debits,
				COALESCE(SUM(credit), 0) AS allocated_cost,
				COALESCE(SUM(debit - credit), 0) AS remaining_unallocated_wip
			FROM `tabGL Entry`
			WHERE company = %s
			  AND project = %s
			  AND account = %s
			  AND is_cancelled = 0
			""",
			(company, project, wip_acc),
			as_dict=True,
		)[0]
	else:
		row = frappe._dict({"total_wip_debits": 0.0, "allocated_cost": 0.0, "remaining_unallocated_wip": 0.0})

	return {
		"budgeted_cost": flt(budget, 2),
		"total_wip_debits": flt(row.total_wip_debits, 2),
		"allocated_cost": flt(row.allocated_cost, 2),
		"remaining_unallocated_wip": flt(row.remaining_unallocated_wip, 2),
	}


def get_project_accumulated_cost(project: str, company: str) -> float:
	"""Return remaining unallocated eligible Development WIP balance for the Project."""
	return get_project_cost_summary(project, company)["remaining_unallocated_wip"]


@frappe.whitelist()
def allocate_development_wip(
	project: str,
	company: str,
	property_name: str,
	allocation_amount: float,
	target_classification: str = "Property Inventory Held for Sale",
	posting_date: str | None = None,
	unit_allocations: list[dict] | None = None,
) -> str:
	"""Capitalise/transfer accumulated Development WIP to Property Inventory or Investment Property."""
	require_feature("property_development", "Property Development", company=company)
	user_roles = set(frappe.get_roles())
	if not (user_roles & {"Real Estate Accountant", "Real Estate Manager", "System Manager"}):
		frappe.throw(_("Only a Real Estate Accountant or Real Estate Manager may allocate Development WIP."), frappe.PermissionError)

	amt = flt(allocation_amount)
	if amt <= 0:
		frappe.throw(_("Allocation amount must be greater than zero."))

	remaining_wip = get_project_accumulated_cost(project, company)
	if amt > remaining_wip + 0.01:
		frappe.throw(
			_("Cannot allocate {0} because remaining unallocated Development WIP is only {1}.").format(
				amt, remaining_wip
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

	if unit_allocations:
		for ua in unit_allocations:
			unit_name = ua.get("property_unit")
			unit_amt = flt(ua.get("allocated_amount"))
			if unit_name and unit_amt > 0:
				curr_cost = flt(frappe.db.get_value("Property Unit", unit_name, "allocated_cost"))
				frappe.db.set_value("Property Unit", unit_name, "allocated_cost", flt(curr_cost + unit_amt, 2))

	return je.name
