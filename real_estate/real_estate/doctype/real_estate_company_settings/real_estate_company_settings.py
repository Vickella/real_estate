from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

ACCOUNT_RULES: dict[str, dict[str, object]] = {
	"rental_income_account": {"root_types": ("Income",)},
	"service_charge_income_account": {"root_types": ("Income",)},
	"utility_recovery_account": {"root_types": ("Income", "Expense")},
	"property_sales_revenue_account": {"root_types": ("Income",)},
	"property_management_fee_income_account": {"root_types": ("Income",)},
	"commission_income_account": {"root_types": ("Income",)},
	"tenant_receivable_account": {"root_types": ("Asset",), "account_types": ("Receivable",)},
	"tenant_security_deposit_liability_account": {"root_types": ("Liability",)},
	"customer_advance_liability_account": {"root_types": ("Liability",)},
	"rental_income_received_in_advance_account": {"root_types": ("Liability",)},
	"landlord_funds_payable_account": {"root_types": ("Liability",)},
	"client_funds_bank_account": {"root_types": ("Asset",), "account_types": ("Bank", "Cash")},
	"landlord_fee_receivable_account": {"root_types": ("Asset",), "account_types": ("Receivable",)},
	"property_development_wip_account": {"root_types": ("Asset",)},
	"property_inventory_account": {"root_types": ("Asset",)},
	"investment_property_account": {"root_types": ("Asset",)},
	"property_fair_value_gain_account": {"root_types": ("Income",)},
	"property_fair_value_loss_account": {"root_types": ("Expense",)},
	"property_cost_of_sales_account": {"root_types": ("Expense",)},
}


class RealEstateCompanySettings(Document):
	def validate(self) -> None:
		self.validate_company_defaults()
		self.validate_accounts()
		self.validate_auto_posting_readiness()

	def validate_company_defaults(self) -> None:
		if self.default_cost_center:
			cc_company = frappe.db.get_value("Cost Center", self.default_cost_center, "company")
			if cc_company != self.company:
				frappe.throw(
					_("Cost Center {0} does not belong to Company {1}.").format(
						frappe.bold(self.default_cost_center), frappe.bold(self.company)
					)
				)

		if self.default_sales_tax_template:
			tax_company = frappe.db.get_value(
				"Sales Taxes and Charges Template", self.default_sales_tax_template, "company"
			)
			if tax_company != self.company:
				frappe.throw(
					_("Sales Tax Template {0} does not belong to Company {1}.").format(
						frappe.bold(self.default_sales_tax_template), frappe.bold(self.company)
					)
				)

		if self.default_purchase_tax_template:
			tax_company = frappe.db.get_value(
				"Purchase Taxes and Charges Template", self.default_purchase_tax_template, "company"
			)
			if tax_company != self.company:
				frappe.throw(
					_("Purchase Tax Template {0} does not belong to Company {1}.").format(
						frappe.bold(self.default_purchase_tax_template), frappe.bold(self.company)
					)
				)

	def validate_accounts(self) -> None:
		for fieldname, rules in ACCOUNT_RULES.items():
			account = self.get(fieldname)
			if not account:
				continue

			acc_data = frappe.db.get_value(
				"Account",
				account,
				["company", "is_group", "root_type", "account_type", "account_currency"],
				as_dict=True,
			)
			if not acc_data:
				frappe.throw(_("Account {0} does not exist.").format(frappe.bold(account)))

			if acc_data.company != self.company:
				frappe.throw(
					_("Account {0} belongs to Company {1}, not {2}.").format(
						frappe.bold(account), frappe.bold(acc_data.company), frappe.bold(self.company)
					)
				)

			if acc_data.is_group:
				frappe.throw(
					_("Account {0} is a Group account. Please select a ledger account.").format(
						frappe.bold(account)
					)
				)

			allowed_roots = rules.get("root_types", ())
			if allowed_roots and acc_data.root_type not in allowed_roots:
				frappe.throw(
					_("Account {0} has root type {1}, expected {2}.").format(
						frappe.bold(account),
						frappe.bold(acc_data.root_type),
						", ".join(allowed_roots),
					)
				)

			allowed_types = rules.get("account_types", ())
			if allowed_types and acc_data.account_type not in allowed_types:
				frappe.throw(
					_("Account {0} has account type {1}, expected {2}.").format(
						frappe.bold(account),
						frappe.bold(acc_data.account_type or "None"),
						", ".join(allowed_types),
					)
				)

	def validate_auto_posting_readiness(self) -> None:
		if not self.auto_posting_enabled:
			return
		required_core = [
			"rental_income_account",
			"tenant_receivable_account",
			"default_cost_center",
		]
		missing = [f for f in required_core if not self.get(f)]
		if missing:
			frappe.throw(
				_(
					"Cannot enable Automatic Financial Posting until core accounts are configured: {0}"
				).format(", ".join(missing))
			)

	def on_update(self) -> None:
		frappe.clear_cache(doctype="Real Estate Company Settings")
		if self.revenue_recognition_policy == "Over Time (Percentage of Completion)":
			frappe.throw(
				_(
					"Over Time (Percentage of Completion) revenue recognition is not supported in this release. "
					"Please select 'On Transfer of Control' or 'On Full Settlement'."
				)
			)
