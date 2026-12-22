export type BatchOutcome<TItem, TValue> =
  | { item: TItem; ok: true; value: TValue }
  | { item: TItem; ok: false; error: string };

/** Run a batch sequentially, isolating each item's failure from the rest. */
export async function runBatch<TItem, TValue>(
  items: TItem[],
  processItem: (item: TItem, index: number) => Promise<TValue>,
  onProgress?: (completed: number, outcomes: BatchOutcome<TItem, TValue>[]) => void,
  shouldContinue?: () => boolean,
): Promise<BatchOutcome<TItem, TValue>[]> {
  const outcomes: BatchOutcome<TItem, TValue>[] = [];
  for (let index = 0; index < items.length; index += 1) {
    if (shouldContinue && !shouldContinue()) break;
    const item = items[index];
    try {
      outcomes.push({ item, ok: true, value: await processItem(item, index) });
    } catch (reason) {
      outcomes.push({
        item,
        ok: false,
        error: reason instanceof Error ? reason.message : "This item could not be processed.",
      });
    }
    onProgress?.(index + 1, [...outcomes]);
  }
  return outcomes;
}
