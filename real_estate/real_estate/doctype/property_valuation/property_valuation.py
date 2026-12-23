from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.settings import require_feature
from real_estate.services.valuations import post_valuation_adjustment


class PropertyValuation(Document):
	def validate(self) -> None:
		require_feature("property_valuation", "Property Valuation")
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(_("Property {0} does not belong to Company {1}.").format(self.property, self.company))

		if not self.previous_fair_value and not self.previous_carrying_amount:
			prev = frappe.db.get_value("Property", self.property, ["current_valuation", "purchase_cost"], as_dict=True)
			if prev:
				self.previous_fair_value = flt(prev.current_valuation)
				self.previous_carrying_amount = flt(prev.current_valuation or prev.purchase_cost)

		base = flt(self.previous_carrying_amount or self.previous_fair_value)
		self.valuation_movement = flt(flt(self.current_fair_value) - base, 2)

		if (
			self.valuation_type == "Indicative Market Value"
			and self.accounting_treatment != "No Accounting Posting (Disclosure Only)"
		):
			frappe.throw(_("Indicative Market Value cannot generate accounting postings."))

	def on_submit(self) -> None:
		if self.valuation_type == "Approved Accounting Valuation":
			je_name = post_valuation_adjustment(self)
			if je_name:
				self.db_set("linked_journal_entry", je_name)
				self.db_set("approval_status", "Posted")
			else:
				self.db_set("approval_status", "Approved")
			frappe.db.set_value(
				"Property",
				self.property,
				{"current_valuation": flt(self.current_fair_value), "last_valuation_date": self.valuation_date},
			)
		else:
			self.db_set("approval_status", "Approved")

	def on_cancel(self) -> None:
		self.db_set("approval_status", "Cancelled")
