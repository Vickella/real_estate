// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Property Valuation", {
	setup(frm) {
		frm.set_query("property", () => ({ filters: { company: frm.doc.company } }));
		frm.set_query("property_unit", () => ({
			filters: { company: frm.doc.company, property: frm.doc.property },
		}));
	},
});
