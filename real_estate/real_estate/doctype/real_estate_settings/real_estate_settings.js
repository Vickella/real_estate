// Copyright (c) 2026, VerityCore Consultancy (Private) Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Real Estate Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Company Accounting Settings"), () => {
			frappe.set_route("List", "Real Estate Company Settings");
		});

		frm.add_custom_button(
			__("Apply Recommended Configuration"),
			() => {
				frappe.call({
					method: "real_estate.services.workspace.apply_recommended_configuration",
					args: { force_users: 0 },
					callback(r) {
						if (r.message) {
							frappe.show_alert({
								message: __("VerityProperty workspace & module visibility applied."),
								indicator: "green",
							});
							frm.reload_doc();
						}
					},
				});
			},
			__("Workspace & Visibility")
		);

		frm.add_custom_button(
			__("Restore Original Module Visibility"),
			() => {
				frappe.confirm(
					__("Restore all ERPNext workspaces to their pre-VerityProperty visibility?"),
					() => {
						frappe.call({
							method: "real_estate.services.workspace.restore_original_module_visibility",
							callback() {
								frappe.show_alert({
									message: __("Original module visibility restored."),
									indicator: "blue",
								});
							},
						});
					}
				);
			},
			__("Workspace & Visibility")
		);

		frm.add_custom_button(
			__("Refresh VerityProperty Workspace"),
			() => {
				frappe.call({
					method: "real_estate.services.workspace.refresh_verityproperty_workspace",
					callback() {
						frappe.show_alert({
							message: __("VerityProperty workspace refreshed."),
							indicator: "green",
						});
					},
				});
			},
			__("Workspace & Visibility")
		);
	},
});
