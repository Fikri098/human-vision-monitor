/** Antrean unggah frame terurut dengan proteksi flush konkuren dan retry aman. */

export class FrameUploader<T> {
  private queue: T[] = [];
  private activeFlush: Promise<void> | null = null;

  enqueue(item: T): void {
    this.queue.push(item);
  }

  get pendingCount(): number {
    return this.queue.length;
  }

  async flush(
    batchSize: number,
    sender: (batch: T[]) => Promise<void>,
  ): Promise<void> {
    const size = Math.max(1, Math.floor(batchSize));

    const run = async (): Promise<void> => {
      const pending = this.queue.splice(0);
      while (pending.length > 0) {
        const batch = pending.splice(0, size);
        try {
          await sender(batch);
        } catch (error) {
          this.queue = [...batch, ...pending, ...this.queue];
          throw error;
        }
      }
    };

    const previous = this.activeFlush;
    const current = previous
      ? previous.catch(() => undefined).then(run)
      : run();
    this.activeFlush = current;
    try {
      await current;
    } finally {
      if (this.activeFlush === current) {
        this.activeFlush = null;
      }
    }
  }
}
