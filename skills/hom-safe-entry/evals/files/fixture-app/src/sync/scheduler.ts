import { UploadFile } from './upload-queue';
import { OfflineSync } from './offline-sync';

export class Scheduler {
	constructor(private readonly sync: OfflineSync) {}

	tick(next: () => UploadFile[]): void {
		this.sync.onSyncTick(next());
	}
}
