from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from real_estate.services.settings import require_feature


class PropertyInspection(Document):
	def validate(self) -> None:
		require_feature("property_inspections", "Property Inspections")
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(_("Property {0} does not belong to Company {1}.").format(self.property, self.company))
		if self.property_unit:
			unit_prop = frappe.db.get_value("Property Unit", self.property_unit, "property")
			if unit_prop != self.property:
				frappe.throw(_("Property Unit {0} does not belong to Property {1}.").format(self.property_unit, self.property))

	@frappe.whitelist()
	def create_maintenance_requests(self) -> list[str]:
		"""Create Property Maintenance records for checklist items with Required Action."""
		require_feature("property_maintenance", "Property Maintenance")
		created = []
		for item in self.get("checklist_items") or []:
			if item.required_action:
				maint = frappe.get_doc(
					{
						"doctype": "Property Maintenance",
						"company": self.company,
						"property": self.property,
						"property_unit": self.property_unit,
						"lease_agreement": self.lease_agreement,
						"tenant": self.tenant,
						"maintenance_category": "Inspection Follow-Up",
						"description": f"[{item.inspection_area}] {item.observation or ''} — Action: {item.required_action}",
						"estimated_cost": item.estimated_cost,
						"related_inspection": self.name,
						"assigned_person": item.responsible_person,
					}
				)
				maint.insert()
				created.append(maint.name)
		return created
