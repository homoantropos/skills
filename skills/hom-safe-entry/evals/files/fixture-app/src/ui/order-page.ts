export interface Router {
	navigate(path: string): void;
}

export interface Tracker {
	track(event: string, ref: number): void;
}

export class OrderPage {
	tab = 'summary';

	constructor(
		private readonly router: Router,
		private readonly tracker: Tracker,
	) {}

	open(params: URLSearchParams): void {
		const id = Number(params.get('id'));

		if (id) {
			this.router.navigate(`/orders/${id}`);
		}

		const ref = Number(params.get('ref'));

		this.tracker.track('order_opened', ref);

		const rawTab = params.get('tab');

		this.tab = rawTab !== null && rawTab.trim() !== '' ? rawTab.trim() : 'summary';
	}
}
