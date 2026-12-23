// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Security Deposit", {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button(
			__("Collect Deposit"),
			() => {
				frappe.prompt(
					[
						{
							fieldname: "amount",
							fieldtype: "Currency",
							label: __("Amount"),
							reqd: 1,
							default: Math.max(0, (frm.doc.required_amount || 0) - (frm.doc.amount_received || 0)),
						},
						{
							fieldname: "bank_or_cash_account",
							fieldtype: "Link",
							options: "Account",
							label: __("Bank / Cash Account"),
							reqd: 1,
							get_query: () => ({
								filters: { company: frm.doc.company, account_type: ["in", ["Bank", "Cash"]], is_group: 0 },
							}),
						},
						{ fieldname: "posting_date", fieldtype: "Date", label: __("Posting Date"), default: frappe.datetime.get_today() },
						{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
					],
					(values) => frm.call("collect", values).then(() => frm.reload_doc()),
					__("Collect Security Deposit")
				);
			},
			__("Actions")
		);

		if ((frm.doc.deposit_balance || 0) > 0) {
			frm.add_custom_button(
				__("Refund Deposit"),
				() => {
					frappe.prompt(
						[
							{
								fieldname: "amount",
								fieldtype: "Currency",
								label: __("Refund Amount"),
								reqd: 1,
								default: frm.doc.deposit_balance,
							},
							{
								fieldname: "bank_or_cash_account",
								fieldtype: "Link",
								options: "Account",
								label: __("Bank / Cash Account"),
								reqd: 1,
								get_query: () => ({
									filters: { company: frm.doc.company, account_type: ["in", ["Bank", "Cash"]], is_group: 0 },
								}),
							},
							{ fieldname: "posting_date", fieldtype: "Date", label: __("Posting Date"), default: frappe.datetime.get_today() },
							{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
						],
						(values) => frm.call("refund", values).then(() => frm.reload_doc()),
						__("Refund Security Deposit")
					);
				},
				__("Actions")
			);

			frm.add_custom_button(
				__("Apply to Arrears"),
				() => {
					frappe.prompt(
						[
							{
								fieldname: "sales_invoice",
								fieldtype: "Link",
								options: "Sales Invoice",
								label: __("Sales Invoice"),
								reqd: 1,
								get_query: () => ({
									filters: {
										company: frm.doc.company,
										customer: frm.doc.tenant,
										docstatus: 1,
										outstanding_amount: [">", 0],
									},
								}),
							},
							{
								fieldname: "amount",
								fieldtype: "Currency",
								label: __("Amount to Apply"),
								reqd: 1,
								default: frm.doc.deposit_balance,
							},
							{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
						],
						(values) => frm.call("apply_to_invoice", values).then(() => frm.reload_doc()),
						__("Apply Deposit to Invoice")
					);
				},
				__("Actions")
			);
		}
	},
});
