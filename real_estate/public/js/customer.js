// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Customer", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.is_tenant) {
			frm.add_custom_button(
				__("Tenant Statement"),
				() => {
					frappe.set_route("query-report", "Tenant Statement", {
						tenant: frm.doc.name,
					});
				},
				__("Real Estate")
			);
		}
	},
});
