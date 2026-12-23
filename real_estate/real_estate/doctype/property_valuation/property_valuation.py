from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.settings import require_feature
from real_estate.services.valuations import get_reconciled_carrying_amount, post_valuation_adjustment


class PropertyValuation(Document):
	def validate(self) -> None:
		require_feature("property_valuation", "Property Valuation", company=self.company)
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(_("Property {0} does not belong to Company {1}.").format(self.property, self.company))

		# Prevent duplicate accounting valuation on same property & date
		if self.valuation_type == "Approved Accounting Valuation":
			dup = frappe.db.exists(
				"Property Valuation",
				{
					"property": self.property,
					"valuation_date": self.valuation_date,
					"valuation_type": "Approved Accounting Valuation",
					"docstatus": 1,
					"name": ["!=", self.name or ""],
				},
			)
			if dup:
				frappe.throw(_("An Approved Accounting Valuation ({0}) already exists for {1} on {2}.").format(dup, self.property, self.valuation_date))

		if not self.previous_carrying_amount:
			self.previous_carrying_amount = get_reconciled_carrying_amount(self.company, self.property)
		if not self.previous_fair_value:
			self.previous_fair_value = flt(frappe.db.get_value("Property", self.property, "current_valuation"))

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
		if self.linked_journal_entry:
			je_status = frappe.db.get_value("Journal Entry", self.linked_journal_entry, "docstatus")
			if je_status == 1:
				frappe.get_doc("Journal Entry", self.linked_journal_entry).cancel()
		self.db_set("approval_status", "Cancelled")
		# Restore Property current_valuation to previous_fair_value or latest remaining submitted valuation
		if self.valuation_type == "Approved Accounting Valuation":
			latest = frappe.db.sql(
				"""
				SELECT current_fair_value, valuation_date
				FROM `tabProperty Valuation`
				WHERE property = %s AND docstatus = 1 AND valuation_type = 'Approved Accounting Valuation' AND name != %s
				ORDER BY valuation_date DESC, creation DESC
				LIMIT 1
				""",
				(self.property, self.name),
				as_dict=True,
			)
			if latest:
				frappe.db.set_value("Property", self.property, {"current_valuation": latest[0].current_fair_value, "last_valuation_date": latest[0].valuation_date})
			else:
				frappe.db.set_value("Property", self.property, {"current_valuation": flt(self.previous_fair_value), "last_valuation_date": None})
