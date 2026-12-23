from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class Property(Document):
	def validate(self) -> None:
		self.validate_parent_property()
		self.validate_company_links()
		self.validate_ownership_and_classification()

	def validate_parent_property(self) -> None:
		if self.parent_property and self.parent_property == self.name:
			frappe.throw(_("A Property cannot be its own Parent Property."))

	def validate_company_links(self) -> None:
		if self.cost_center:
			cc_company = frappe.db.get_value("Cost Center", self.cost_center, "company")
			if cc_company != self.company:
				frappe.throw(
					_("Cost Center {0} belongs to Company {1}, not {2}.").format(
						frappe.bold(self.cost_center), frappe.bold(cc_company), frappe.bold(self.company)
					)
				)

		if self.linked_asset:
			asset_company = frappe.db.get_value("Asset", self.linked_asset, "company")
			if asset_company != self.company:
				frappe.throw(
					_("Asset {0} belongs to Company {1}, not {2}.").format(
						frappe.bold(self.linked_asset), frappe.bold(asset_company), frappe.bold(self.company)
					)
				)

		if self.linked_project:
			proj_company = frappe.db.get_value("Project", self.linked_project, "company")
			if proj_company and proj_company != self.company:
				frappe.throw(
					_("Project {0} belongs to Company {1}, not {2}.").format(
						frappe.bold(self.linked_project), frappe.bold(proj_company), frappe.bold(self.company)
					)
				)

	def validate_ownership_and_classification(self) -> None:
		if self.ownership_type == "Third-Party Managed" and not self.landlord:
			frappe.throw(_("Landlord is required for Third-Party Managed properties."))

		if (
			self.ownership_type == "Third-Party Managed"
			and self.accounting_classification != "Third-Party Managed Property"
		):
			self.accounting_classification = "Third-Party Managed Property"

		if self.land_area and self.land_area < 0:
			frappe.throw(_("Land Area cannot be negative."))
		if self.building_area and self.building_area < 0:
			frappe.throw(_("Building Area cannot be negative."))
		if self.purchase_cost and self.purchase_cost < 0:
			frappe.throw(_("Purchase Cost cannot be negative."))

	def update_unit_count(self) -> None:
		count = frappe.db.count("Property Unit", {"property": self.name})
		self.db_set("number_of_units", count, update_modified=False)
