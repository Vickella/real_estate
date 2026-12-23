// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property Unit", {
	property(frm) {
		if (frm.doc.property) {
			frappe.db.get_value("Property", frm.doc.property, "company", (r) => {
				if (r && r.company) {
					frm.set_value("company", r.company);
				}
			});
		}
	},
});
