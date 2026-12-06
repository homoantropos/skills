import { DraftStore } from '../storage/draft-store';

export class DraftPanel {
	private readonly title = 'Drafts';

	constructor(private readonly store: DraftStore) {}

	render(): string {
		const drafts = this.store.load();

		let total = 0;

		for (const draft of drafts) {
			total += draft.items.length;
		}

		return `${this.title}: ${total} items`;
	}
}
