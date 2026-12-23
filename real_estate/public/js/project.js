// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Project", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.is_real_estate_project) {
			frm.add_custom_button(
				__("Development Budget vs Actual"),
				() => {
					frappe.set_route("query-report", "Development Budget vs Actual", {
						company: frm.doc.company,
					});
				},
				__("Real Estate")
			);
		}
	},
});
