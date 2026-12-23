from __future__ import annotations

import frappe
from frappe import _

from real_estate.permissions import get_allowed_companies_for_user
from real_estate.services.development import get_project_cost_summary


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Project"), "fieldname": "name", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 140},
		{"label": _("Property"), "fieldname": "re_property", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Budgeted Cost"), "fieldname": "budgeted_cost", "fieldtype": "Currency", "width": 130},
		{"label": _("Total WIP Debits"), "fieldname": "total_wip_debits", "fieldtype": "Currency", "width": 140},
		{"label": _("Allocated Out"), "fieldname": "allocated_cost", "fieldtype": "Currency", "width": 130},
		{"label": _("Remaining Unallocated WIP"), "fieldname": "remaining_unallocated_wip", "fieldtype": "Currency", "width": 160},
	]
	proj_filters = {"is_real_estate_project": 1}
	allowed = get_allowed_companies_for_user()
	if filters.get("company"):
		if allowed and filters["company"] not in allowed:
			frappe.throw(_("Unauthorised Company filter."), frappe.PermissionError)
		proj_filters["company"] = filters["company"]
	elif allowed:
		proj_filters["company"] = ["in", allowed]

	projects = frappe.get_all("Project", filters=proj_filters, fields=["name", "company", "re_property"])
	data = []
	for p in projects:
		s = get_project_cost_summary(p.name, p.company)
		data.append({**p, **s})
	return columns, data
