from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 170},
		{"label": _("Property Name"), "fieldname": "property_name", "fieldtype": "Data", "width": 180},
		{"label": _("Total Units"), "fieldname": "total_units", "fieldtype": "Int", "width": 100},
		{"label": _("Occupied Units"), "fieldname": "occupied_units", "fieldtype": "Int", "width": 110},
		{"label": _("Available Units"), "fieldname": "available_units", "fieldtype": "Int", "width": 110},
		{"label": _("Unit Occupancy %"), "fieldname": "unit_occupancy_pct", "fieldtype": "Percent", "width": 130},
		{"label": _("Total Area"), "fieldname": "total_area", "fieldtype": "Float", "width": 110},
		{"label": _("Occupied Area"), "fieldname": "occupied_area", "fieldtype": "Float", "width": 115},
		{"label": _("Area Occupancy %"), "fieldname": "area_occupancy_pct", "fieldtype": "Percent", "width": 130},
	]
	conds = ["pu.unit_status != 'Inactive'"]
	params = {}
	if filters.get("company"):
		conds.append("pu.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("pu.property = %(property)s")
		params["property"] = filters["property"]

	rows = frappe.db.sql(
		f"""
		SELECT
			pu.property,
			p.property_name,
			COUNT(pu.name) AS total_units,
			SUM(CASE WHEN pu.unit_status = 'Occupied' THEN 1 ELSE 0 END) AS occupied_units,
			SUM(CASE WHEN pu.unit_status = 'Available' THEN 1 ELSE 0 END) AS available_units,
			COALESCE(SUM(pu.unit_area), 0) AS total_area,
			COALESCE(SUM(CASE WHEN pu.unit_status = 'Occupied' THEN pu.unit_area ELSE 0 END), 0) AS occupied_area
		FROM `tabProperty Unit` pu
		LEFT JOIN `tabProperty` p ON p.name = pu.property
		WHERE {' AND '.join(conds)}
		GROUP BY pu.property
		ORDER BY p.property_name
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["unit_occupancy_pct"] = flt((r.occupied_units / r.total_units) * 100.0, 2) if r.total_units else 0.0
		r["area_occupancy_pct"] = flt((r.occupied_area / r.total_area) * 100.0, 2) if r.total_area else 0.0
	return columns, rows
