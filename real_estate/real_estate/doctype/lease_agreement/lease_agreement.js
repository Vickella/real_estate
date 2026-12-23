// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Lease Agreement", {
	setup(frm) {
		frm.set_query("property", () => ({
			filters: { company: frm.doc.company },
		}));
		frm.set_query("property_unit", () => ({
			filters: {
				company: frm.doc.company,
				property: frm.doc.property,
				available_for: ["in", ["Rent", "Both"]],
			},
		}));
		frm.set_query("property_unit", "lease_units", () => ({
			filters: {
				company: frm.doc.company,
				property: frm.doc.property,
				available_for: ["in", ["Rent", "Both"]],
			},
		}));
	},

	property_unit(frm) {
		if (frm.doc.property_unit && !frm.doc.rental_amount) {
			frappe.db.get_value(
				"Property Unit",
				frm.doc.property_unit,
				["standard_rental_amount", "rental_currency", "billing_frequency", "standard_security_deposit"],
				(r) => {
					if (!r) return;
					if (r.rental_currency) frm.set_value("currency", r.rental_currency);
					if (r.standard_rental_amount) frm.set_value("rental_amount", r.standard_rental_amount);
					if (r.billing_frequency) frm.set_value("billing_frequency", r.billing_frequency);
					if (r.standard_security_deposit)
						frm.set_value("security_deposit_required", r.standard_security_deposit);
				}
			);
		}
	},

	refresh(frm) {
		if (frm.is_new()) return;

		if (frm.doc.docstatus < 2) {
			frm.add_custom_button(
				__("Generate Billing Schedule"),
				() => {
					frm.call("generate_billing_schedule_action").then(() => frm.reload_doc());
				},
				__("Actions")
			);
		}

		if (frm.doc.docstatus === 1) {
			if (frm.doc.lease_status === "Scheduled") {
				frm.add_custom_button(
					__("Activate Lease"),
					() => frm.call("activate_lease").then(() => frm.reload_doc()),
					__("Actions")
				);
			}

			if (["Active", "Expiring"].includes(frm.doc.lease_status)) {
				frm.add_custom_button(
					__("Generate Rental Invoice"),
					() => {
						frm.call("generate_rental_invoice").then((r) => {
							if (r.message) {
								frappe.show_alert({
									message: __("Sales Invoice {0} created", [r.message]),
									indicator: "green",
								});
								frm.reload_doc();
							}
						});
					},
					__("Actions")
				);

				frm.add_custom_button(
					__("Receive Security Deposit"),
					() => {
						frappe.new_doc("Security Deposit", {
							company: frm.doc.company,
							lease_agreement: frm.doc.name,
							tenant: frm.doc.tenant,
							property: frm.doc.property,
							property_unit: frm.doc.property_unit,
							currency: frm.doc.currency,
							required_amount: frm.doc.security_deposit_required,
						});
					},
					__("Actions")
				);

				frm.add_custom_button(
					__("Renew Lease"),
					() => {
						frappe.prompt(
							[
								{
									fieldname: "new_start_date",
									fieldtype: "Date",
									label: __("New Start Date"),
									reqd: 1,
									default: frappe.datetime.add_days(frm.doc.lease_end_date, 1),
								},
								{
									fieldname: "new_end_date",
									fieldtype: "Date",
									label: __("New End Date"),
									reqd: 1,
									default: frappe.datetime.add_months(frm.doc.lease_end_date, 12),
								},
								{
									fieldname: "new_rental_amount",
									fieldtype: "Currency",
									label: __("New Rental Amount"),
									default: frm.doc.rental_amount,
								},
							],
							(values) => {
								frm.call("renew_lease", values).then((r) => {
									if (r.message) {
										frappe.set_route("Form", "Lease Agreement", r.message);
									}
								});
							},
							__("Renew Lease Agreement")
						);
					},
					__("Actions")
				);

				frm.add_custom_button(
					__("Terminate Lease"),
					() => {
						frappe.prompt(
							[
								{
									fieldname: "termination_date",
									fieldtype: "Date",
									label: __("Termination Date"),
									reqd: 1,
									default: frappe.datetime.get_today(),
								},
								{
									fieldname: "reason",
									fieldtype: "Small Text",
									label: __("Termination Reason"),
								},
							],
							(values) => {
								frm.call("terminate_lease", values).then(() => frm.reload_doc());
							},
							__("Terminate Lease Agreement")
						);
					},
					__("Actions")
				);
			}

			frm.add_custom_button(
				__("Tenant Statement"),
				() => {
					frappe.set_route("query-report", "Tenant Statement", {
						company: frm.doc.company,
						tenant: frm.doc.tenant,
					});
				},
				__("View")
			);
		}
	},
});
