from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.landlord_settlement import populate_settlement_lines, post_landlord_settlement
from real_estate.services.settings import require_feature


class LandlordSettlement(Document):
	def validate(self) -> None:
		require_feature("landlord_management", "Landlord Management")
		self.recalculate_totals()

	def recalculate_totals(self) -> None:
		rental = 0.0
		other_col = 0.0
		fees = 0.0
		maint = 0.0
		other_ded = 0.0

		for row in self.get("settlement_lines") or []:
			if row.line_type == "Rental Collection":
				rental += flt(row.amount)
			elif row.line_type == "Other Collection":
				other_col += flt(row.amount)
			elif row.line_type == "Management Fee":
				fees += flt(row.amount)
			elif row.line_type == "Approved Maintenance":
				maint += flt(row.amount)
			elif row.line_type == "Other Deduction":
				other_ded += flt(row.amount)

		self.rental_collections = flt(rental, 2)
		self.other_collections = flt(other_col, 2)
		self.management_fees = flt(fees, 2)
		self.approved_maintenance_expenses = flt(maint, 2)
		self.other_approved_deductions = flt(other_ded, 2)

		self.amount_payable = flt(
			flt(self.opening_balance)
			+ self.rental_collections
			+ self.other_collections
			- self.management_fees
			- self.approved_maintenance_expenses
			- self.other_approved_deductions
			- flt(self.previous_settlements),
			2,
		)

	def on_submit(self) -> None:
		self.db_set("settlement_status", "Approved")

	def on_cancel(self) -> None:
		self.db_set("settlement_status", "Cancelled")

	@frappe.whitelist()
	def fetch_unsettled_transactions(self) -> int:
		lines = populate_settlement_lines(self)
		self.set("settlement_lines", [])
		for l in lines:
			self.append("settlement_lines", l)
		self.recalculate_totals()
		self.save()
		return len(lines)

	@frappe.whitelist()
	def execute_payout(self, payout_amount: float | None = None) -> dict[str, str]:
		if self.docstatus != 1:
			frappe.throw(_("Landlord Settlement must be submitted before executing payout."))
		amt = flt(payout_amount if payout_amount is not None else self.amount_payable)
		res = post_landlord_settlement(self, payout_amount=amt)
		if res.get("fee_journal_entry"):
			self.db_set("fee_journal_entry", res["fee_journal_entry"])
		if res.get("payout_journal_entry"):
			prev = [x.strip() for x in (self.payout_journal_entry or "").split(",") if x.strip()]
			if res["payout_journal_entry"] not in prev:
				prev.append(res["payout_journal_entry"])
			self.db_set("payout_journal_entry", ", ".join(prev))
			new_paid = flt(self.amount_paid) + amt
			self.db_set("amount_paid", new_paid)
			status = "Settled" if new_paid >= flt(self.amount_payable) - 0.01 else "Partially Settled"
			self.db_set("settlement_status", status)
		return res
