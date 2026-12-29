import assert from "node:assert/strict";
import test from "node:test";

import { FrameUploader } from "../frameUploader";

test("flush menunggu unggahan aktif lalu mengirim semua antrean", async () => {
  const uploader = new FrameUploader<number>();
  uploader.enqueue(1);
  let selesaikanUnggahan!: () => void;
  const unggahanAktif = uploader.flush(2, async (batch) => {
    assert.deepEqual(batch, [1]);
    await new Promise<void>((resolve) => {
      selesaikanUnggahan = resolve;
    });
  });

  uploader.enqueue(2);
  const stop = uploader.flush(2, async (batch) => {
    assert.deepEqual(batch, [2]);
  });
  let stopSelesai = false;
  void stop.then(() => {
    stopSelesai = true;
  });
  await Promise.resolve();
  assert.equal(stopSelesai, false);

  selesaikanUnggahan();
  await Promise.all([unggahanAktif, stop]);
  assert.equal(uploader.pendingCount, 0);
});

test("flush mengembalikan batch ke antrean bila unggahan gagal", async () => {
  const uploader = new FrameUploader<number>();
  uploader.enqueue(3);

  await assert.rejects(
    uploader.flush(2, async () => {
      throw new Error("offline");
    }),
    /offline/,
  );
  assert.equal(uploader.pendingCount, 1);

  const retry: number[][] = [];
  await uploader.flush(2, async (batch) => {
    retry.push([...batch]);
  });
  assert.deepEqual(retry, [[3]]);
  assert.equal(uploader.pendingCount, 0);
});
