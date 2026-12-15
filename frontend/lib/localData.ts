/**
 * What this browser remembers between visits, and who it belongs to.
 *
 * The assistant chat (it holds answers made from your career data) and the practice
 * progress live in localStorage under fixed names. Without care, the next person to log in
 * on the same browser would see the previous person's chat. So:
 *  - logging out wipes the chat;
 *  - logging in or signing up wipes the chat AND the practice progress unless it is the
 *    same account as last time (an expired session, or closing the tab without logging
 *    out, skips the logout step, so this check is the safety net).
 * Plain functions over a storage object (no React), so tests/localData.test.mjs runs them
 * with Node and a fake storage.
 */

export const CHAT_KEY = "career-ai-chat-v1";
export const PRACTICE_RAG_KEY = "career-ai-practice-v1";
export const PRACTICE_JOBS_KEY = "career-ai-practice-jobs-v1";
const LAST_USER_KEY = "career-ai-last-user-v1";

export type Store = Pick<Storage, "getItem" | "setItem" | "removeItem">;

function browserStore(): Store | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null; // storage blocked: nothing is remembered, so nothing can leak
  }
}

function remove(store: Store, keys: string[]): void {
  for (const key of keys) {
    try {
      store.removeItem(key);
    } catch {
      // blocked: nothing to clean
    }
  }
}

/** Logging out: the chat goes. (Practice progress holds no career data, and stays for the same account.) */
export function forgetOnLogout(store: Store | null = browserStore()): void {
  if (store) remove(store, [CHAT_KEY]);
}

/** Logging in or signing up as `userId`: a different account than last time starts clean. */
export function rememberUser(userId: number, store: Store | null = browserStore()): void {
  if (!store) return;
  try {
    if (store.getItem(LAST_USER_KEY) !== String(userId)) {
      remove(store, [CHAT_KEY, PRACTICE_RAG_KEY, PRACTICE_JOBS_KEY]);
    }
    store.setItem(LAST_USER_KEY, String(userId));
  } catch {
    remove(store, [CHAT_KEY, PRACTICE_RAG_KEY, PRACTICE_JOBS_KEY]); // can't tell who it was: start clean
  }
}
