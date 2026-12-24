// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Landlord Settlement", {
	setup(frm) {
		frm.set_query("management_agreement", () => ({
			filters: { company: frm.doc.company, docstatus: 1 },
		}));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(
				__("Fetch Unsettled Transactions"),
				() => frm.call("fetch_unsettled_transactions").then(() => frm.reload_doc()),
				__("Actions")
			);
		}
		if (frm.doc.docstatus === 1 && ["Approved", "Partially Settled"].includes(frm.doc.settlement_status)) {
			frm.add_custom_button(
				__("Post Fees & Payout"),
				() => {
					frappe.prompt(
						[
							{
								fieldname: "payout_amount",
								fieldtype: "Currency",
								label: __("Payout Amount"),
								reqd: 1,
								default: Math.max(0, (frm.doc.amount_payable || 0) - (frm.doc.amount_paid || 0)),
							},
						],
						(values) => frm.call("execute_payout", values).then(() => frm.reload_doc()),
						__("Post Landlord Settlement")
					);
				},
				__("Actions")
			);
		}
	},
});
