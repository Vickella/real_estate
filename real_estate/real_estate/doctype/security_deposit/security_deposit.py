from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.services.deposits import (
	apply_deposit_to_invoice,
	collect_security_deposit,
	refund_security_deposit,
)
from real_estate.services.settings import require_feature


class SecurityDeposit(Document):
	def validate(self) -> None:
		require_feature("security_deposits", "Security Deposits")
		self.recalculate_balances()

	def recalculate_balances(self) -> None:
		received = 0.0
		refunded = 0.0
		applied = 0.0
		for row in self.get("deposit_entries") or []:
			if row.entry_type == "Collection":
				received += flt(row.amount)
			elif row.entry_type == "Refund":
				refunded += flt(row.amount)
			elif row.entry_type in ("Application to Arrears", "Deduction"):
				applied += flt(row.amount)

		self.amount_received = flt(received, 2)
		self.amount_refunded = flt(refunded, 2)
		self.amount_applied = flt(applied, 2)
		self.deposit_balance = flt(received - refunded - applied, 2)

		if self.deposit_balance < -0.001:
			frappe.throw(_("Security Deposit balance cannot become negative."))

		if self.amount_received == 0:
			self.deposit_status = "Pending"
		elif self.deposit_balance == 0 and self.amount_refunded > 0:
			self.deposit_status = "Refunded"
		elif self.deposit_balance == 0 and self.amount_applied > 0:
			self.deposit_status = "Applied"
		elif self.amount_refunded > 0:
			self.deposit_status = "Partially Refunded"
		elif flt(self.required_amount) > 0 and self.amount_received < flt(self.required_amount):
			self.deposit_status = "Partially Collected"
		else:
			self.deposit_status = "Held"

	@frappe.whitelist()
	def collect(
		self, amount: float, bank_or_cash_account: str, posting_date: str | None = None, remarks: str | None = None
	) -> str:
		return collect_security_deposit(self.name, flt(amount), bank_or_cash_account, posting_date, remarks)

	@frappe.whitelist()
	def refund(
		self, amount: float, bank_or_cash_account: str, posting_date: str | None = None, remarks: str | None = None
	) -> str:
		user_roles = set(frappe.get_roles())
		if not (
			user_roles
			& {"Real Estate Manager", "Property Manager", "Real Estate Accountant", "System Manager"}
		):
			frappe.throw(_("You are not authorised to approve Security Deposit refunds."), frappe.PermissionError)
		return refund_security_deposit(self.name, flt(amount), bank_or_cash_account, posting_date, remarks)

	@frappe.whitelist()
	def apply_to_invoice(
		self, sales_invoice: str, amount: float, posting_date: str | None = None, remarks: str | None = None
	) -> str:
		return apply_deposit_to_invoice(self.name, sales_invoice, flt(amount), posting_date, remarks)
