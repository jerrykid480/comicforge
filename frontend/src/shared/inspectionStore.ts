const DATABASE_NAME = "comicforge-inspection-cache";
const DATABASE_VERSION = 1;
const STORE_NAME = "pageNames";

type StoredPages = { path: string; pages: string[] };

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

export async function storePageNames(items: StoredPages[]): Promise<void> {
  if (!items.length) return;
  const database = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, "readwrite");
    const store = transaction.objectStore(STORE_NAME);
    for (const item of items) store.put(item);
    transaction.oncomplete = () => { database.close(); resolve(); };
    transaction.onerror = () => { database.close(); reject(transaction.error ?? new Error("Unable to store comic page names.")); };
    transaction.onabort = () => { database.close(); reject(transaction.error ?? new Error("Comic page storage was aborted.")); };
  });
}

export async function getPageNames(path: string): Promise<string[]> {
  const database = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, "readonly");
    const request = transaction.objectStore(STORE_NAME).get(path);
    let pages: string[] = [];
    request.onsuccess = () => { pages = (request.result as StoredPages | undefined)?.pages ?? []; };
    transaction.oncomplete = () => { database.close(); resolve(pages); };
    transaction.onerror = () => { database.close(); reject(transaction.error ?? new Error("Unable to load comic page names.")); };
    transaction.onabort = () => { database.close(); reject(transaction.error ?? new Error("Comic page lookup was aborted.")); };
  });
}

export async function movePageNames(oldPath: string, newPath: string): Promise<void> {
  if (oldPath === newPath) return;
  const database = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, "readwrite");
    const store = transaction.objectStore(STORE_NAME);
    const request = store.get(oldPath);
    request.onsuccess = () => {
      const value = request.result as StoredPages | undefined;
      if (value) store.put({ ...value, path: newPath });
      store.delete(oldPath);
    };
    transaction.oncomplete = () => { database.close(); resolve(); };
    transaction.onerror = () => { database.close(); reject(transaction.error ?? new Error("Unable to move comic page names.")); };
    transaction.onabort = () => { database.close(); reject(transaction.error ?? new Error("Comic page move was aborted.")); };
  });
}

export async function clearPageNames(): Promise<void> {
  const database = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, "readwrite");
    transaction.objectStore(STORE_NAME).clear();
    transaction.oncomplete = () => { database.close(); resolve(); };
    transaction.onerror = () => { database.close(); reject(transaction.error ?? new Error("Unable to clear comic page names.")); };
    transaction.onabort = () => { database.close(); reject(transaction.error ?? new Error("Comic page cleanup was aborted.")); };
  });
}
