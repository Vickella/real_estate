// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property", {
	setup(frm) {
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("linked_asset", () => ({
			filters: { company: frm.doc.company },
		}));
		frm.set_query("linked_project", () => ({
			filters: { company: frm.doc.company },
		}));
		frm.set_query("parent_property", () => ({
			filters: { company: frm.doc.company, name: ["!=", frm.doc.name || ""] },
		}));
	},
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(
				__("Property Profitability"),
				() => {
					frappe.set_route("query-report", "Property Profitability", {
						company: frm.doc.company,
						property: frm.doc.name,
					});
				},
				__("View")
			);
		}
	},
});
