// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property Sale Agreement", {
	setup(frm) {
		frm.set_query("property", () => ({ filters: { company: frm.doc.company } }));
		frm.set_query("property_unit", () => ({
			filters: { company: frm.doc.company, property: frm.doc.property, available_for: ["in", ["Sale", "Both"]] },
		}));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Reserve Unit"), () => frm.call("reserve_unit").then(() => frm.reload_doc()), __("Actions"));
			frm.add_custom_button(__("Generate Instalments"), () => frm.call("generate_instalments").then(() => frm.reload_doc()), __("Actions"));
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(
				__("Record Payment"),
				() => {
					frappe.prompt(
						[
							{ fieldname: "amount", fieldtype: "Currency", label: __("Amount"), reqd: 1 },
							{
								fieldname: "bank_or_cash_account",
								fieldtype: "Link",
								options: "Account",
								label: __("Bank / Cash Account"),
								reqd: 1,
								get_query: () => ({ filters: { company: frm.doc.company, account_type: ["in", ["Bank", "Cash"]], is_group: 0 } }),
							},
							{ fieldname: "posting_date", fieldtype: "Date", label: __("Posting Date"), default: frappe.datetime.get_today() },
						],
						(values) => frm.call("receive_payment", values).then(() => frm.reload_doc()),
						__("Record Sale Payment")
					);
				},
				__("Actions")
			);
			if (!frm.doc.revenue_recognised) {
				frm.add_custom_button(
					__("Recognise Revenue"),
					() => {
						frappe.prompt(
							[
								{ fieldname: "posting_date", fieldtype: "Date", label: __("Posting Date"), default: frappe.datetime.get_today() },
								{ fieldname: "cost_of_sale_amount", fieldtype: "Currency", label: __("Cost of Sale (Inventory)"), default: 0 },
							],
							(values) => frm.call("recognise_revenue", values).then(() => frm.reload_doc()),
							__("Recognise Property Sale Revenue")
						);
					},
					__("Accounting")
				);
			}
		}
	},
});
