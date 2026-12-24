// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
frappe.ui.form.on("Property Maintenance", {
	setup(frm) {
		frm.set_query("property", () => ({ filters: { company: frm.doc.company } }));
		frm.set_query("property_unit", () => ({
			filters: { company: frm.doc.company, property: frm.doc.property },
		}));
		frm.set_query("lease_agreement", () => ({
			filters: { company: frm.doc.company, property: frm.doc.property, docstatus: 1 },
		}));
	},
});
