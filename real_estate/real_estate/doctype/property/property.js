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
			frm.add_custom_button(
				__("Bulk Create Units / Stands"),
				() => {
					frappe.prompt(
						[
							{ fieldname: "prefix", fieldtype: "Data", label: __("Name Prefix"), default: "Stand ", reqd: 1 },
							{ fieldname: "start_number", fieldtype: "Int", label: __("Start Number"), default: 1, reqd: 1 },
							{ fieldname: "end_number", fieldtype: "Int", label: __("End Number"), default: 10, reqd: 1 },
							{
								fieldname: "unit_type",
								fieldtype: "Select",
								label: __("Unit Type"),
								options: "Shop\nOffice\nApartment\nHouse\nWarehouse\nParking Space\nResidential Stand\nCommercial Stand\nIndustrial Stand\nOther",
								default: "Residential Stand",
							},
							{
								fieldname: "available_for",
								fieldtype: "Select",
								label: __("Available For"),
								options: "Rent\nSale\nBoth\nInternal Use",
								default: "Sale",
							},
							{ fieldname: "selling_price", fieldtype: "Currency", label: __("Selling Price"), default: 0 },
							{ fieldname: "standard_rental_amount", fieldtype: "Currency", label: __("Standard Rental"), default: 0 },
						],
						(values) => {
							frm.call("create_bulk_units", values).then((r) => {
								frappe.show_alert({
									message: __("Created {0} units", [(r.message || []).length]),
									indicator: "green",
								});
								frm.reload_doc();
							});
						},
						__("Bulk Create Property Units / Stands")
					);
				},
				__("Actions")
			);
		}
	},
});
