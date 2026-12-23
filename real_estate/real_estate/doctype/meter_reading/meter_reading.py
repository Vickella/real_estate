from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.settings import require_feature
from real_estate.services.utilities import bill_meter_reading


class MeterReading(Document):
	def validate(self) -> None:
		require_feature("utility_billing", "Utility Billing")
		meter_doc = frappe.get_doc("Utility Meter", self.meter)
		if self.previous_reading is None:
			self.previous_reading = flt(meter_doc.current_reading)
		if self.reading_type != "Meter Reset / Replacement" and flt(self.current_reading) < flt(self.previous_reading):
			frappe.throw(
				_("Current Reading ({0}) cannot be less than Previous Reading ({1}) unless Reading Type is 'Meter Reset / Replacement'.").format(
					self.current_reading, self.previous_reading
				)
			)
		if self.reading_type == "Meter Reset / Replacement":
			self.consumption = max(0.0, flt(self.current_reading))
		else:
			self.consumption = flt(flt(self.current_reading) - flt(self.previous_reading), 3)

		if self.applicable_rate is None:
			self.applicable_rate = flt(meter_doc.applicable_rate)
		self.charge_amount = flt(flt(self.consumption) * flt(self.applicable_rate), 2)

		if not self.lease_reference and self.property_unit:
			self.lease_reference = frappe.db.get_value("Property Unit", self.property_unit, "current_lease")

	def on_submit(self) -> None:
		frappe.db.set_value("Utility Meter", self.meter, "current_reading", flt(self.current_reading))

	@frappe.whitelist()
	def generate_utility_invoice(self, submit: int = 0) -> str:
		return bill_meter_reading(self.name, submit=bool(int(submit)))
