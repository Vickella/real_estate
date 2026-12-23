"""Shared test setup helpers for VerityProperty integration tests."""

from __future__ import annotations

import frappe


def ensure_test_company_setup() -> tuple[str, dict]:
	"""Return (company_name, accounts_dict) using existing test company or creating one safely."""
	from real_estate.install import ensure_uoms

	ensure_uoms()
	company = frappe.db.get_value("Company", {"abbr": "_TC"}, "name") or frappe.db.get_value(
		"Company", {}, "name"
	)
	if not company:
		frappe.throw("No ERPNext Company found in test site.")

	abbr = frappe.db.get_value("Company", company, "abbr")
	currency = frappe.db.get_value("Company", company, "default_currency") or "USD"

	def ensure_account(name: str, parent_type: str, root_type: str, account_type: str = "") -> str:
		full_name = f"{name} - {abbr}"
		if frappe.db.exists("Account", full_name):
			return full_name
		parent = frappe.db.get_value(
			"Account",
			{"company": company, "root_type": root_type, "is_group": 1},
			"name",
			order_by="lft desc",
		)
		if not parent:
			frappe.throw(f"No group {root_type} account found for {company}")
		acc = frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": name,
				"parent_account": parent,
				"company": company,
				"account_type": account_type,
				"is_group": 0,
			}
		)
		acc.insert(ignore_permissions=True)
		return acc.name

	accounts = {
		"currency": currency,
		"cost_center": frappe.db.get_value("Cost Center", {"company": company, "is_group": 0}, "name"),
		"bank": frappe.db.get_value(
			"Account", {"company": company, "account_type": "Bank", "account_currency": currency, "is_group": 0}, "name"
		)
		or ensure_account("RE Test Bank", "Asset", "Asset", "Bank"),
		"client_bank": ensure_account("RE Client Funds Bank", "Asset", "Asset", "Bank"),
		"receivable": frappe.db.get_value(
			"Account",
			{"company": company, "account_type": "Receivable", "account_currency": currency, "is_group": 0},
			"name",
		)
		or ensure_account("RE Tenant Receivables", "Asset", "Asset", "Receivable"),
		"rental_income": ensure_account("RE Rental Income", "Income", "Income"),
		"service_income": ensure_account("RE Service Charge Income", "Income", "Income"),
		"utility_recovery": ensure_account("RE Utility Recovery", "Income", "Income"),
		"sales_revenue": ensure_account("RE Property Sales Revenue", "Income", "Income"),
		"mgmt_fee_income": ensure_account("RE Management Fee Income", "Income", "Income"),
		"fv_gain": ensure_account("RE Fair Value Gain", "Income", "Income"),
		"fv_loss": ensure_account("RE Fair Value Loss", "Expense", "Expense"),
		"cos": ensure_account("RE Property Cost of Sales", "Expense", "Expense"),
		"deposit_liability": ensure_account("RE Security Deposit Liability", "Liability", "Liability"),
		"customer_advance": ensure_account("RE Customer Advance Liability", "Liability", "Liability"),
		"landlord_payable": ensure_account("RE Landlord Funds Payable", "Liability", "Liability"),
		"wip": ensure_account("RE Development WIP", "Asset", "Asset"),
		"inventory": ensure_account("RE Property Inventory", "Asset", "Asset"),
		"investment_property": ensure_account("RE Investment Property", "Asset", "Asset"),
	}

	if not frappe.db.exists("Real Estate Company Settings", company):
		cs = frappe.get_doc({"doctype": "Real Estate Company Settings", "company": company})
	else:
		cs = frappe.get_doc("Real Estate Company Settings", company)

	cs.update(
		{
			"default_cost_center": accounts["cost_center"],
			"default_rental_item": "RE-RENT",
			"rental_income_account": accounts["rental_income"],
			"service_charge_income_account": accounts["service_income"],
			"utility_recovery_account": accounts["utility_recovery"],
			"property_sales_revenue_account": accounts["sales_revenue"],
			"property_management_fee_income_account": accounts["mgmt_fee_income"],
			"tenant_receivable_account": accounts["receivable"],
			"tenant_security_deposit_liability_account": accounts["deposit_liability"],
			"customer_advance_liability_account": accounts["customer_advance"],
			"landlord_funds_payable_account": accounts["landlord_payable"],
			"client_funds_bank_account": accounts["client_bank"],
			"property_development_wip_account": accounts["wip"],
			"property_inventory_account": accounts["inventory"],
			"investment_property_account": accounts["investment_property"],
			"property_fair_value_gain_account": accounts["fv_gain"],
			"property_fair_value_loss_account": accounts["fv_loss"],
			"property_cost_of_sales_account": accounts["cos"],
			"auto_posting_enabled": 1,
		}
	)
	cs.save(ignore_permissions=True)

	settings = frappe.get_single("Real Estate Settings")
	for flag in (
		"enable_lease_management",
		"enable_rental_collections",
		"enable_property_sales",
		"enable_stand_sales",
		"enable_property_development",
		"enable_landlord_management",
		"enable_agency_sales",
		"enable_security_deposits",
		"enable_utility_billing",
		"enable_property_maintenance",
		"enable_property_inspections",
		"enable_property_valuation",
		"enable_tenant_portal",
		"enable_landlord_portal",
		"enable_buyer_portal",
	):
		settings.set(flag, 1)
	settings.save(ignore_permissions=True)
	return company, accounts


def ensure_customer(name: str) -> str:
	if frappe.db.exists("Customer", name):
		return name
	cg = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
	terr = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
	c = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": name,
			"customer_group": cg,
			"territory": terr,
			"is_tenant": 1,
		}
	)
	c.insert(ignore_permissions=True)
	return c.name


def ensure_supplier(name: str) -> str:
	if frappe.db.exists("Supplier", name):
		return name
	sg = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
	s = frappe.get_doc({"doctype": "Supplier", "supplier_name": name, "supplier_group": sg})
	s.insert(ignore_permissions=True)
	return s.name
