export interface Settings {
	theme: 'light' | 'dark';
}

export class SettingsStore {
	load(): Settings {
		const raw = localStorage.getItem('settings');

		return raw ? JSON.parse(raw) : { theme: 'light' };
	}
}
