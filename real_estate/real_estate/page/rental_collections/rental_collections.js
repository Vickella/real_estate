frappe.pages["rental-collections"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Rental Collections"),
		single_column: true,
	});

	page.main.html(`
		<div class="re-collections-container p-3">
			<div class="re-kpi-grid mb-4" id="re-collections-kpis"></div>
			<div class="frappe-card p-3">
				<div class="d-flex justify-content-between align-items-center mb-3">
					<h5 class="m-0">${__("Collection Register")}</h5>
					<button class="btn btn-sm btn-primary" id="re-btn-refresh">${__("Refresh")}</button>
				</div>
				<div class="table-responsive">
					<table class="table table-bordered table-hover table-sm" id="re-collections-table">
						<thead>
							<tr>
								<th>${__("Tenant")}</th>
								<th>${__("Property / Unit")}</th>
								<th>${__("Lease")}</th>
								<th>${__("Period")}</th>
								<th>${__("Invoice")}</th>
								<th>${__("Due Date")}</th>
								<th class="text-right">${__("Billed")}</th>
								<th class="text-right">${__("Received")}</th>
								<th class="text-right">${__("Outstanding")}</th>
								<th class="text-right">${__("Overdue (Days)")}</th>
								<th>${__("Status")}</th>
								<th>${__("Actions")}</th>
							</tr>
						</thead>
						<tbody></tbody>
					</table>
				</div>
			</div>
		</div>
	`);

	const filters = {
		company: page.add_field({ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", change: () => load_data() }),
		property: page.add_field({ fieldname: "property", label: __("Property"), fieldtype: "Link", options: "Property", change: () => load_data() }),
		tenant: page.add_field({ fieldname: "tenant", label: __("Tenant"), fieldtype: "Link", options: "Customer", change: () => load_data() }),
		status: page.add_field({ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nPaid\nPartly Paid\nUnpaid\nOverdue\nNot Invoiced", change: () => load_data() }),
	};

	function get_filter_values() {
		const out = {};
		Object.keys(filters).forEach((k) => {
			const val = filters[k].get_value();
			if (val) out[k] = val;
		});
		return out;
	}

	function load_data() {
		frappe.call({
			method: "real_estate.api.collections.get_collections_data",
			args: { filters: get_filter_values() },
			callback(r) {
				if (!r.message) return;
				render_kpis(r.message.summary || []);
				render_table(r.message.register || []);
			},
		});
	}

	function render_kpis(summaries) {
		const container = page.main.find("#re-collections-kpis");
		if (!summaries.length) {
			container.html(`<div class="text-muted">${__("No lease billing records found for the selected filters.")}</div>`);
			return;
		}
		container.html(
			summaries
				.map(
					(s) => `
			<div class="frappe-card p-3 mb-2">
				<div class="text-muted small mb-2">${frappe.utils.escape_html(s.currency)} ${__("Summary")}</div>
				<div class="row">
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Rent Due")}</div><div class="h5">${format_currency(s.total_rent_due, s.currency)}</div></div>
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Billed")}</div><div class="h5">${format_currency(s.rent_billed, s.currency)}</div></div>
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Collected")}</div><div class="h5 text-success">${format_currency(s.rent_collected, s.currency)}</div></div>
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Outstanding")}</div><div class="h5 text-warning">${format_currency(s.outstanding_rent, s.currency)}</div></div>
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Overdue")}</div><div class="h5 text-danger">${format_currency(s.overdue_rent, s.currency)}</div></div>
					<div class="col-md-2 col-6"><div class="small text-muted">${__("Collection Rate")}</div><div class="h5">${flt(s.collection_rate, 1)}%</div></div>
				</div>
			</div>`
				)
				.join("")
		);
	}

	function render_table(rows) {
		const tbody = page.main.find("#re-collections-table tbody");
		if (!rows.length) {
			tbody.html(`<tr><td colspan="12" class="text-center text-muted">${__("No records found")}</td></tr>`);
			return;
		}
		tbody.html(
			rows
				.map(
					(row, idx) => `
			<tr>
				<td><a href="/app/customer/${encodeURIComponent(row.tenant)}">${frappe.utils.escape_html(row.tenant_name)}</a></td>
				<td>${frappe.utils.escape_html(row.property_name || "")} / ${frappe.utils.escape_html(row.unit_name || "")}</td>
				<td><a href="/app/lease-agreement/${encodeURIComponent(row.lease)}">${frappe.utils.escape_html(row.lease)}</a></td>
				<td>${frappe.utils.escape_html(row.billing_period)}</td>
				<td>${row.invoice_number ? `<a href="/app/sales-invoice/${encodeURIComponent(row.invoice_number)}">${frappe.utils.escape_html(row.invoice_number)}</a>` : "-"}</td>
				<td>${frappe.datetime.str_to_user(row.due_date)}</td>
				<td class="text-right">${format_currency(row.amount_billed, row.currency)}</td>
				<td class="text-right">${format_currency(row.amount_received, row.currency)}</td>
				<td class="text-right">${format_currency(row.outstanding_amount, row.currency)}</td>
				<td class="text-right">${row.days_overdue}</td>
				<td><span class="indicator-pill ${row.status === "Paid" ? "green" : row.status === "Overdue" ? "red" : "orange"}">${frappe.utils.escape_html(row.status)}</span></td>
				<td>
					${row.invoice_number && row.outstanding_amount > 0 ? `<button class="btn btn-xs btn-primary re-receive-btn" data-idx="${idx}">${__("Receive")}</button>` : ""}
				</td>
			</tr>`
				)
				.join("")
		);

		tbody.find(".re-receive-btn").on("click", function () {
			const row = rows[$(this).data("idx")];
			frappe.prompt(
				[
					{ fieldname: "paid_amount", fieldtype: "Currency", label: __("Amount"), reqd: 1, default: row.outstanding_amount },
					{ fieldname: "mode_of_payment", fieldtype: "Link", options: "Mode of Payment", label: __("Mode of Payment") },
					{ fieldname: "posting_date", fieldtype: "Date", label: __("Receipt Date"), default: frappe.datetime.get_today(), reqd: 1 },
					{ fieldname: "reference_no", fieldtype: "Data", label: __("Reference No") },
				],
				(values) => {
					frappe.call({
						method: "real_estate.api.collections.process_rent_receipt",
						args: {
							company: row.company,
							tenant: row.tenant,
							paid_amount: values.paid_amount,
							mode_of_payment: values.mode_of_payment,
							posting_date: values.posting_date,
							reference_no: values.reference_no,
							sales_invoice: row.invoice_number,
							property_name: row.property,
							property_unit: row.unit,
						},
						callback(res) {
							if (res.message) {
								frappe.show_alert({ message: __("Payment Entry {0} created", [res.message]), indicator: "green" });
								load_data();
							}
						},
					});
				},
				__("Receive Rent Payment")
			);
		});
	}

	page.main.find("#re-btn-refresh").on("click", load_data);
	load_data();
};
