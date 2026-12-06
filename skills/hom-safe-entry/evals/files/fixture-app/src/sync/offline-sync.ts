import { UploadFile, UploadQueue } from './upload-queue';

export class OfflineSync {
	constructor(private readonly queue: UploadQueue) {}

	storeRequest(files: UploadFile[]): void {
		this.queue.enqueue(files);
	}

	handleOffline(files: UploadFile[]): void {
		this.storeRequest(files);
	}

	onSyncTick(batch: UploadFile[]): void {
		this.handleOffline(batch);
	}
}
