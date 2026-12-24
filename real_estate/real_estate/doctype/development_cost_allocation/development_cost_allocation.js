// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Development Cost Allocation", {
	setup(frm) {
		frm.set_query("project", () => ({
			filters: { company: frm.doc.company, is_real_estate_project: 1 },
		}));
		frm.set_query("property", () => ({ filters: { company: frm.doc.company } }));
		frm.set_query("property_unit", "units", () => ({
			filters: { company: frm.doc.company, property: frm.doc.property },
		}));
	},
});
