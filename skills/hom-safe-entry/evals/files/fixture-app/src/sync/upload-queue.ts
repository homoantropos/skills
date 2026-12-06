export interface UploadFile {
	uuid: string;
	name: string;
}

export class UploadQueue {
	pending: UploadFile[] = [];

	restore(): void {
		const raw = localStorage.getItem('uploads');

		this.pending = raw ? JSON.parse(raw) : [];
	}

	enqueue(files: UploadFile[]): void {
		this.pending = this.uniqueByUuid([...this.pending, ...files]);
	}

	uniqueByUuid(files: UploadFile[]): UploadFile[] {
		const byUuid = new Map<string, UploadFile>();

		for (const file of files) {
			byUuid.set(file.uuid, file);
		}

		return [...byUuid.values()];
	}
}
