from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from real_estate.services.settings import require_feature


class PropertyManagementAgreement(Document):
	def validate(self) -> None:
		require_feature("landlord_management", "Landlord Management")
		if getdate(self.agreement_end_date) < getdate(self.agreement_start_date):
			frappe.throw(_("Agreement End Date cannot be before Agreement Start Date."))
		for row in self.get("properties_covered") or []:
			prop_company = frappe.db.get_value("Property", row.property, "company")
			if prop_company != self.company:
				frappe.throw(_("Property {0} does not belong to Company {1}.").format(row.property, self.company))

	def on_submit(self) -> None:
		self.db_set("agreement_status", "Active")

	def on_cancel(self) -> None:
		self.db_set("agreement_status", "Cancelled")
