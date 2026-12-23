from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.development import allocate_development_wip, get_project_accumulated_cost
from real_estate.services.settings import require_feature


class DevelopmentCostAllocation(Document):
	def validate(self) -> None:
		require_feature("property_development", "Property Development", company=self.company)
		self.available_wip = get_project_accumulated_cost(self.project, self.company)
		if self.allocation_method != "Specific Identification" and self.units and flt(self.total_allocated_amount) > 0:
			self._distribute_amounts()
		total = sum(flt(r.allocated_amount) for r in self.units)
		self.total_allocated_amount = flt(total, 2)
		if self.total_allocated_amount <= 0:
			frappe.throw(_("Total Allocated Amount must be greater than zero."))
		if self.total_allocated_amount > flt(self.available_wip) + 0.01:
			frappe.throw(
				_("Total Allocated Amount ({0}) exceeds Available Unallocated WIP ({1}).").format(
					self.total_allocated_amount, self.available_wip
				)
			)

	def _distribute_amounts(self) -> None:
		total = flt(self.total_allocated_amount)
		rows = self.units
		if self.allocation_method == "Area-Based":
			denom = sum(flt(r.land_area) for r in rows)
			weights = [flt(r.land_area) for r in rows]
		elif self.allocation_method == "Weighted":
			denom = sum(flt(r.weight or 1) for r in rows)
			weights = [flt(r.weight or 1) for r in rows]
		else:
			denom = len(rows)
			weights = [1.0 for _ in rows]

		if denom <= 0:
			denom = len(rows)
			weights = [1.0 for _ in rows]

		allocated = 0.0
		for idx, r in enumerate(rows):
			if idx == len(rows) - 1:
				r.allocated_amount = flt(total - allocated, 2)
			else:
				amt = flt(total * (weights[idx] / denom), 2)
				r.allocated_amount = amt
				allocated += amt

	def on_submit(self) -> None:
		unit_allocs = [{"property_unit": r.property_unit, "allocated_amount": r.allocated_amount} for r in self.units]
		je_name = allocate_development_wip(
			project=self.project,
			company=self.company,
			property_name=self.property,
			allocation_amount=self.total_allocated_amount,
			target_classification=self.target_classification,
			posting_date=self.posting_date,
			unit_allocations=unit_allocs,
		)
		self.db_set("journal_entry", je_name)

	def on_cancel(self) -> None:
		if self.journal_entry:
			je_status = frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus")
			if je_status == 1:
				frappe.get_doc("Journal Entry", self.journal_entry).cancel()
		for r in self.units:
			curr = flt(frappe.db.get_value("Property Unit", r.property_unit, "allocated_cost"))
			frappe.db.set_value("Property Unit", r.property_unit, "allocated_cost", max(0.0, flt(curr - flt(r.allocated_amount), 2)))
