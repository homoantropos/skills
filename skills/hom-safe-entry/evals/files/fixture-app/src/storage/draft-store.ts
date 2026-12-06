export interface Draft {
	id: string;
	items: string[];
}

export class DraftStore {
	load(): Draft[] {
		return JSON.parse(localStorage.getItem('drafts') ?? 'null') || [];
	}
}
