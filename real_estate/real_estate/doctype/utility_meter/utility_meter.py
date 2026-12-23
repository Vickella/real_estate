from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from real_estate.services.settings import require_feature


class UtilityMeter(Document):
	def validate(self) -> None:
		require_feature("utility_billing", "Utility Billing")
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(_("Property {0} does not belong to Company {1}.").format(self.property, self.company))
		if self.is_new() and not self.current_reading:
			self.current_reading = self.initial_reading or 0
