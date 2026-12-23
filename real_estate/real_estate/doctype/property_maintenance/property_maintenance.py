from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.settings import require_feature


class PropertyMaintenance(Document):
	def validate(self) -> None:
		require_feature("property_maintenance", "Property Maintenance")
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(_("Property {0} does not belong to Company {1}.").format(self.property, self.company))
		self.sync_actual_cost()

	def sync_actual_cost(self) -> None:
		actual = 0.0
		if self.linked_purchase_invoice:
			pi = frappe.db.get_value(
				"Purchase Invoice", self.linked_purchase_invoice, ["grand_total", "docstatus"], as_dict=True
			)
			if pi and pi.docstatus == 1:
				actual += flt(pi.grand_total)
		if self.linked_stock_entry:
			se = frappe.db.get_value(
				"Stock Entry", self.linked_stock_entry, ["total_outgoing_value", "docstatus"], as_dict=True
			)
			if se and se.docstatus == 1:
				actual += flt(se.total_outgoing_value)
		self.actual_cost = flt(actual, 2)
