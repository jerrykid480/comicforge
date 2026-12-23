import type { ComicInspection } from "./comicTypes";

const DATABASE_NAME = "comicforge-inspection-cache";
const DATABASE_VERSION = 1;
const STORE_NAME = "inspections";

function openDatabase(): Promise<IDBDatabase> {
  if (typeof indexedDB === "undefined") {
    return Promise.reject(new Error("This browser does not support disk-backed inspection storage."));
  }
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DATABASE_NAME, DATABASE_VERSION);
    request.onupgradeneeded = () => {
      const database = request.result;
      if (!database.objectStoreNames.contains(STORE_NAME)) {
        database.createObjectStore(STORE_NAME, { keyPath: "path" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("Unable to open inspection storage."));
    request.onblocked = () => reject(new Error("Inspection storage is blocked by another browser tab. Close other ComicForge tabs and retry."));
  });
}

function runTransaction<T>(
  mode: IDBTransactionMode,
  operation: (store: IDBObjectStore, transaction: IDBTransaction) => IDBRequest<T> | void,
): Promise<T | undefined> {
  return openDatabase().then((database) => new Promise<T | undefined>((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, mode);
    const store = transaction.objectStore(STORE_NAME);
    let result: T | undefined;
    let operationError: unknown;
    try {
      const request = operation(store, transaction);
      if (request) {
        request.onsuccess = () => { result = request.result; };
        request.onerror = () => { operationError = request.error; };
      }
    } catch (error) {
      operationError = error;
      transaction.abort();
    }
    transaction.oncomplete = () => {
      database.close();
      if (operationError) reject(operationError);
      else resolve(result);
    };
    transaction.onerror = () => {
      database.close();
      reject(operationError ?? transaction.error ?? new Error("Inspection storage transaction failed."));
    };
    transaction.onabort = () => {
      database.close();
      reject(operationError ?? transaction.error ?? new Error("Inspection storage transaction was aborted."));
    };
  }));
}

export type StoredInspection = { path: string; inspection: ComicInspection };

export async function storeInspections(items: StoredInspection[]): Promise<void> {
  await runTransaction("readwrite", (store) => {
    for (const item of items) store.put(item);
  });
}

export async function getStoredInspection(path: string): Promise<ComicInspection | null> {
  const value = await runTransaction<StoredInspection | undefined>("readonly", (store) => store.get(path));
  return value?.inspection ?? null;
}

export async function getStoredInspections(paths: string[]): Promise<Map<string, ComicInspection>> {
  if (!paths.length) return new Map();
  const uniquePaths = [...new Set(paths)];
  const database = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, "readonly");
    const store = transaction.objectStore(STORE_NAME);
    const found = new Map<string, ComicInspection>();
    let failed: unknown;
    for (const path of uniquePaths) {
      const request = store.get(path);
      request.onsuccess = () => {
        const value = request.result as StoredInspection | undefined;
        if (value) found.set(path, value.inspection);
      };
      request.onerror = () => { failed = request.error; };
    }
    transaction.oncomplete = () => {
      database.close();
      if (failed) reject(failed);
      else resolve(found);
    };
    transaction.onerror = () => {
      database.close();
      reject(failed ?? transaction.error ?? new Error("Inspection storage transaction failed."));
    };
    transaction.onabort = () => {
      database.close();
      reject(failed ?? transaction.error ?? new Error("Inspection storage transaction was aborted."));
    };
  });
}

export async function moveStoredInspection(oldPath: string, newPath: string): Promise<void> {
  if (oldPath === newPath) return;
  const inspection = await getStoredInspection(oldPath);
  if (!inspection) return;
  await runTransaction("readwrite", (store) => {
    store.put({ path: newPath, inspection });
    store.delete(oldPath);
  });
}

export async function clearStoredInspections(): Promise<void> {
  await runTransaction("readwrite", (store) => store.clear());
}
