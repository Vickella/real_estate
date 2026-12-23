from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.property_sales import (
	generate_instalment_schedule,
	recognise_property_sale_revenue,
	record_sale_payment,
)
from real_estate.services.settings import is_feature_enabled


class PropertySaleAgreement(Document):
	def validate(self) -> None:
		if not (
			is_feature_enabled("property_sales", company=self.company)
			or is_feature_enabled("stand_sales", company=self.company)
		):
			frappe.throw(
				_("Property Sales and Stand Sales are currently disabled for Company {0}.").format(self.company)
			)
		self.validate_unit_eligibility()
		self.validate_concurrent_sales()
		if self.property_unit:
			self.derived_inventory_cost = flt(
				frappe.db.get_value("Property Unit", self.property_unit, "allocated_cost")
			)

	def validate_unit_eligibility(self) -> None:
		unit_data = frappe.db.get_value(
			"Property Unit",
			self.property_unit,
			["company", "property", "available_for", "unit_status"],
			as_dict=True,
		)
		if not unit_data:
			frappe.throw(_("Property Unit {0} does not exist.").format(self.property_unit))
		if unit_data.company != self.company or unit_data.property != self.property:
			frappe.throw(_("Property Unit {0} does not belong to {1} / {2}.").format(self.property_unit, self.company, self.property))
		if unit_data.available_for not in ("Sale", "Both"):
			frappe.throw(_("Property Unit {0} is not authorised for Sale.").format(self.property_unit))
		if self.is_new() and unit_data.unit_status in ("Sold", "Inactive"):
			frappe.throw(_("Property Unit {0} is {1} and cannot be sold.").format(self.property_unit, unit_data.unit_status))

	def validate_concurrent_sales(self) -> None:
		existing = frappe.db.sql(
			"""
			SELECT name, agreement_status
			FROM `tabProperty Sale Agreement`
			WHERE name != %s
			  AND property_unit = %s
			  AND docstatus < 2
			  AND agreement_status IN ('Reserved', 'Agreement Approved', 'Payment in Progress', 'Fully Settled', 'Transfer in Progress', 'Completed')
			LIMIT 1
			""",
			(self.name or "", self.property_unit),
			as_dict=True,
		)
		if existing:
			frappe.throw(
				_("Property Unit {0} already has an active reservation or sale agreement ({1}).").format(
					self.property_unit, existing[0].name
				)
			)

	def before_submit(self) -> None:
		if not self.instalment_schedule:
			rows = generate_instalment_schedule(self)
			for r in rows:
				self.append("instalment_schedule", r)

	def on_submit(self) -> None:
		self.db_set("agreement_status", "Agreement Approved")
		frappe.db.set_value("Property Unit", self.property_unit, "unit_status", "Sale in Progress")

	def on_cancel(self) -> None:
		if self.revenue_recognised and self.revenue_journal_entry:
			je_status = frappe.db.get_value("Journal Entry", self.revenue_journal_entry, "docstatus")
			if je_status == 1:
				frappe.get_doc("Journal Entry", self.revenue_journal_entry).cancel()
		self.db_set("revenue_recognised", 0)
		self.db_set("agreement_status", "Cancelled")
		frappe.db.set_value("Property Unit", self.property_unit, "unit_status", "Available")

	@frappe.whitelist()
	def reserve_unit(self) -> str:
		if self.docstatus != 0:
			frappe.throw(_("Only draft agreements can be marked as Reserved."))
		self.db_set("is_reservation", 1)
		self.db_set("agreement_status", "Reserved")
		frappe.db.set_value("Property Unit", self.property_unit, "unit_status", "Reserved")
		return "Reserved"

	@frappe.whitelist()
	def generate_instalments(self) -> int:
		rows = generate_instalment_schedule(self)
		self.set("instalment_schedule", [])
		for r in rows:
			self.append("instalment_schedule", r)
		self.save()
		return len(rows)

	@frappe.whitelist()
	def receive_payment(
		self, amount: float, bank_or_cash_account: str, posting_date: str | None = None, remarks: str | None = None
	) -> str:
		return record_sale_payment(self.name, flt(amount), bank_or_cash_account, posting_date, remarks=remarks)

	@frappe.whitelist()
	def recognise_revenue(self, posting_date: str | None = None, cost_of_sale_amount: float = 0.0) -> str:
		return recognise_property_sale_revenue(self.name, posting_date, flt(cost_of_sale_amount))

	@frappe.whitelist()
	def complete_transfer(self) -> str:
		if self.docstatus != 1:
			frappe.throw(_("Only submitted agreements can complete ownership transfer."))
		self.db_set("ownership_transfer_status", "Transferred")
		self.db_set("agreement_status", "Completed")
		frappe.db.set_value(
			"Property Unit",
			self.property_unit,
			{"unit_status": "Sold", "ownership_transfer_status": "Transferred"},
		)
		return "Completed"
