from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from real_estate.services.development import get_project_accumulated_cost


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Project"), "fieldname": "name", "fieldtype": "Link", "options": "Project", "width": 160},
		{"label": _("Project Name"), "fieldname": "project_name", "fieldtype": "Data", "width": 180},
		{"label": _("Property"), "fieldname": "re_property", "fieldtype": "Link", "options": "Property", "width": 150},
		{"label": _("Status"), "fieldname": "re_development_status", "fieldtype": "Data", "width": 110},
		{"label": _("Budgeted Cost"), "fieldname": "re_budgeted_development_cost", "fieldtype": "Currency", "width": 140},
		{"label": _("Actual GL Cost"), "fieldname": "actual_cost", "fieldtype": "Currency", "width": 140},
		{"label": _("Variance"), "fieldname": "variance", "fieldtype": "Currency", "width": 130},
	]
	proj_filters = {"is_real_estate_project": 1}
	if filters.get("company"):
		proj_filters["company"] = filters["company"]

	projects = frappe.get_all(
		"Project",
		filters=proj_filters,
		fields=["name", "project_name", "company", "re_property", "re_development_status", "re_budgeted_development_cost"],
	)
	data = []
	for p in projects:
		actual = get_project_accumulated_cost(p.name, p.company)
		budget = flt(p.re_budgeted_development_cost)
		data.append(
			{
				**p,
				"actual_cost": actual,
				"variance": flt(budget - actual, 2),
			}
		)
	return columns, data
