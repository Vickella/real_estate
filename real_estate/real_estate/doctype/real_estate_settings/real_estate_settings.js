// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Real Estate Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Company Accounting Settings"), () => {
			frappe.set_route("List", "Real Estate Company Settings");
		});
	},
});
