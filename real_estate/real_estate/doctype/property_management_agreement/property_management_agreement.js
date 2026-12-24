// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Property Management Agreement", {
	setup(frm) {
		frm.set_query("property", "properties_covered", () => ({
			filters: { company: frm.doc.company, ownership_type: "Third-Party Managed" },
		}));
	},
});
