// What a browser remembers must not leak to the next account that logs in on it.

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  CHAT_KEY,
  PRACTICE_JOBS_KEY,
  PRACTICE_RAG_KEY,
  forgetOnLogout,
  rememberUser,
} from "../lib/localData.ts";

function fakeStore(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => void data.set(key, String(value)),
    removeItem: (key) => void data.delete(key),
    keys: () => [...data.keys()],
  };
}

const FULL = { [CHAT_KEY]: "[chat]", [PRACTICE_RAG_KEY]: "{p}", [PRACTICE_JOBS_KEY]: "{j}" };

test("logging out wipes the chat but keeps practice progress", () => {
  const store = fakeStore(FULL);
  forgetOnLogout(store);
  assert.equal(store.getItem(CHAT_KEY), null);
  assert.equal(store.getItem(PRACTICE_RAG_KEY), "{p}");
});

test("a different account starts with a clean chat and clean practice", () => {
  const store = fakeStore({ ...FULL, "career-ai-last-user-v1": "1" });
  rememberUser(2, store);
  assert.equal(store.getItem(CHAT_KEY), null);
  assert.equal(store.getItem(PRACTICE_RAG_KEY), null);
  assert.equal(store.getItem(PRACTICE_JOBS_KEY), null);
  assert.equal(store.getItem("career-ai-last-user-v1"), "2");
});

test("the same account keeps what it had (an expired session is not a new person)", () => {
  const store = fakeStore({ ...FULL, "career-ai-last-user-v1": "1" });
  rememberUser(1, store);
  assert.equal(store.getItem(CHAT_KEY), "[chat]");
  assert.equal(store.getItem(PRACTICE_RAG_KEY), "{p}");
});

test("data from before this check (no remembered account) is wiped once, to be safe", () => {
  const store = fakeStore(FULL);
  rememberUser(7, store);
  assert.deepEqual(store.keys(), ["career-ai-last-user-v1"]);
});

test("blocked storage never throws", () => {
  const blocked = {
    getItem: () => { throw new Error("blocked"); },
    setItem: () => { throw new Error("blocked"); },
    removeItem: () => { throw new Error("blocked"); },
  };
  assert.doesNotThrow(() => rememberUser(1, blocked));
  assert.doesNotThrow(() => forgetOnLogout(blocked));
  assert.doesNotThrow(() => rememberUser(1, null));
});
