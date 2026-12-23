frappe.pages["real-estate-calendar"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Real Estate Calendar"),
		single_column: true,
	});

	let current_view = "month";
	let anchor_date = frappe.datetime.get_today();

	page.main.html(`
		<div class="re-calendar-wrapper p-3">
			<div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
				<div class="btn-group" role="group">
					<button class="btn btn-sm btn-default" id="re-cal-prev">&larr;</button>
					<button class="btn btn-sm btn-default" id="re-cal-today">${__("Today")}</button>
					<button class="btn btn-sm btn-default" id="re-cal-next">&rarr;</button>
				</div>
				<h5 class="m-0" id="re-cal-heading"></h5>
				<div class="btn-group" role="group">
					<button class="btn btn-sm btn-primary re-cal-view" data-view="month">${__("Month")}</button>
					<button class="btn btn-sm btn-default re-cal-view" data-view="week">${__("Week")}</button>
					<button class="btn btn-sm btn-default re-cal-view" data-view="day">${__("Day")}</button>
				</div>
			</div>
			<div id="re-cal-body" class="frappe-card p-3"></div>
		</div>
	`);

	const filters = {
		company: page.add_field({ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", change: load_events }),
		property: page.add_field({ fieldname: "property", label: __("Property"), fieldtype: "Link", options: "Property", change: load_events }),
		event_type: page.add_field({
			fieldname: "event_type",
			label: __("Event Type"),
			fieldtype: "Select",
			options: "\nLease Start\nLease Expiry\nRent Due\nInstalment Due\nInspection\nMaintenance\nInsurance Renewal",
			change: load_events,
		}),
	};

	function get_range() {
		const m = moment(anchor_date);
		if (current_view === "month") {
			return { start: m.clone().startOf("month").format("YYYY-MM-DD"), end: m.clone().endOf("month").format("YYYY-MM-DD"), label: m.format("MMMM YYYY") };
		}
		if (current_view === "week") {
			return { start: m.clone().startOf("week").format("YYYY-MM-DD"), end: m.clone().endOf("week").format("YYYY-MM-DD"), label: `${m.clone().startOf("week").format("MMM D")} - ${m.clone().endOf("week").format("MMM D, YYYY")}` };
		}
		return { start: m.format("YYYY-MM-DD"), end: m.format("YYYY-MM-DD"), label: m.format("dddd, MMM D, YYYY") };
	}

	function load_events() {
		const range = get_range();
		page.main.find("#re-cal-heading").text(range.label);
		const f = {};
		Object.keys(filters).forEach((k) => {
			const v = filters[k].get_value();
			if (v) f[k] = v;
		});
		frappe.call({
			method: "real_estate.api.calendar.get_calendar_events",
			args: { start: range.start, end: range.end, filters: f },
			callback(r) {
				render_events(r.message || []);
			},
		});
	}

	function render_events(events) {
		const body = page.main.find("#re-cal-body");
		if (!events.length) {
			body.html(`<div class="text-muted text-center py-4">${__("No real estate events scheduled in this period.")}</div>`);
			return;
		}
		const grouped = {};
		events.forEach((ev) => {
			grouped[ev.start] = grouped[ev.start] || [];
			grouped[ev.start].push(ev);
		});
		const dates = Object.keys(grouped).sort();
		body.html(
			dates
				.map(
					(dt) => `
			<div class="mb-3 pb-2 border-bottom">
				<div class="font-weight-bold mb-2">${frappe.datetime.str_to_user(dt)}</div>
				<div class="d-flex flex-wrap gap-2">
					${grouped[dt]
						.map(
							(ev) => `
						<a href="/app/${frappe.router.slug(ev.doctype)}/${encodeURIComponent(ev.docname)}"
						   class="badge p-2 text-white"
						   style="background-color: ${ev.color}; font-size: 12px;">
						   [${frappe.utils.escape_html(ev.event_type)}] ${frappe.utils.escape_html(ev.title)}
						</a>`
						)
						.join("")}
				</div>
			</div>`
				)
				.join("")
		);
	}

	page.main.find("#re-cal-prev").on("click", () => {
		anchor_date = moment(anchor_date).subtract(1, current_view).format("YYYY-MM-DD");
		load_events();
	});
	page.main.find("#re-cal-next").on("click", () => {
		anchor_date = moment(anchor_date).add(1, current_view).format("YYYY-MM-DD");
		load_events();
	});
	page.main.find("#re-cal-today").on("click", () => {
		anchor_date = frappe.datetime.get_today();
		load_events();
	});
	page.main.find(".re-cal-view").on("click", function () {
		current_view = $(this).data("view");
		page.main.find(".re-cal-view").removeClass("btn-primary").addClass("btn-default");
		$(this).removeClass("btn-default").addClass("btn-primary");
		load_events();
	});

	load_events();
};
