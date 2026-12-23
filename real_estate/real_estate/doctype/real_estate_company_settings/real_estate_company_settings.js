// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Real Estate Company Settings", {
	setup(frm) {
		const company_filter = () => ({
			filters: {
				company: frm.doc.company,
				is_group: 0,
			},
		});
		const account_fields = [
			"rental_income_account",
			"service_charge_income_account",
			"utility_recovery_account",
			"property_sales_revenue_account",
			"property_management_fee_income_account",
			"commission_income_account",
			"tenant_receivable_account",
			"tenant_security_deposit_liability_account",
			"customer_advance_liability_account",
			"rental_income_received_in_advance_account",
			"landlord_funds_payable_account",
			"client_funds_bank_account",
			"landlord_fee_receivable_account",
			"property_development_wip_account",
			"property_inventory_account",
			"investment_property_account",
			"property_fair_value_gain_account",
			"property_fair_value_loss_account",
			"property_cost_of_sales_account",
		];
		account_fields.forEach((f) => frm.set_query(f, company_filter));
		frm.set_query("default_cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("default_sales_tax_template", () => ({
			filters: { company: frm.doc.company },
		}));
		frm.set_query("default_purchase_tax_template", () => ({
			filters: { company: frm.doc.company },
		}));
	},
});
