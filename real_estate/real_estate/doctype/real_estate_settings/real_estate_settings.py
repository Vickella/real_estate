from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class RealEstateSettings(Document):
	def validate(self) -> None:
		if self.default_billing_due_day is not None and not (1 <= int(self.default_billing_due_day) <= 28):
			frappe.throw(_("Default Billing Due Day must be between 1 and 28."))

		if self.default_grace_period_days is not None and int(self.default_grace_period_days) < 0:
			frappe.throw(_("Default Grace Period (Days) cannot be negative."))

		if (
			self.automatic_invoice_generation_mode == "Auto Submit"
			and not self.allow_auto_invoice_submission
		):
			frappe.throw(
				_(
					"Please check 'Allow Automatic Invoice Submission' before setting "
					"Automatic Invoice Generation Mode to Auto Submit."
				)
			)

	def on_update(self) -> None:
		frappe.clear_cache(doctype="Real Estate Settings")
