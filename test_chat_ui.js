"use strict";

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class Element {
  constructor() {
    this.children = [];
    this.events = {};
    this.value = "";
    this.hidden = false;
  }
  get childElementCount() { return this.children.length; }
  get lastElementChild() { return this.children.at(-1); }
  setAttribute() {}
  querySelectorAll() { return []; }
  scrollIntoView() {}
  focus() {}
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.events[name] = handler; }
}

test("order selection precedes handoff and an ordinary FAQ has no staff prompt", async () => {
  const html = readFileSync(join(__dirname, "static", "index.html"), "utf8");
  const ids = Object.fromEntries(Array.from(html.matchAll(/id="([^"]+)"/g), (match) => [
    match[1], new Element(),
  ]));
  ids.handoff.hidden = /id="handoff"[^>]* hidden(?: |>)/.test(html);
  ids["order-choices"].hidden = /id="order-choices"[^>]* hidden(?: |>)/.test(html);
  assert.equal(ids.language, undefined);
  const requests = [];
  const fetch = async (path, options) => {
    let data;
    if (path === "/api/chat/start") data = { chat: "demo-chat", reference: "RJ-SAMPLE" };
    if (path === "/api/product") data = { product: "Pebble Pantry", profiles: [], products: [],
      languages: { en: "English" }, suggestions: [] };
    if (path === "/api/chat") {
      const payload = JSON.parse(options.body);
      requests.push(payload);
      if (payload.handoff) data = { ticket: "demo-ticket", reference: "RJ-SAMPLE", answer: "Sent" };
      else if (payload.message === "My order never arrived" && !payload.topic) {
        data = { answer: "Which order?", order_choices: [{ reference: "PP-1042", product: "Oat Bites",
          ordered_on: "2026-11-20", status: "Shipped" }] };
      } else if (payload.message === "My order never arrived") {
        data = { answer: "Sorry about your order.", handoff_available: true };
      } else data = { answer: "We sell oat bites.", reply_engine: "catalog" };
    }
    if (path === "/api/reply") data = { answer: "Local safety notice", reply_language: "hi-Latn" };
    if (path.startsWith("/api/conversation?")) {
      data = { reference: "RJ-SAMPLE", closed: 0, assigned: false, messages: [] };
    }
    assert.ok(data, path);
    return { ok: true, json: async () => data };
  };
  vm.runInNewContext(readFileSync(join(__dirname, "static", "app.js"), "utf8"), {
    document: {
      getElementById: (id) => ids[id] || null,
      createElement: () => new Element(),
      createTextNode: (text) => text,
    },
    sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    AbortController, fetch, setTimeout, clearTimeout, setInterval() {}, Option: Element,
  });
  assert.equal(ids.handoff.hidden, true);
  const submit = async (message) => {
    ids.question.value = message;
    await ids["chat-form"].events.submit({ preventDefault() {} });
  };
  await submit("What snacks do you sell?");
  assert.equal(ids.messages.lastElementChild.children[0].textContent, "Reply Bot · Catalog");
  assert.equal(ids.handoff.hidden, true);
  assert.equal(ids["order-choices"].hidden, true);
  await submit("My order never arrived");
  assert.equal(ids.handoff.hidden, true);
  assert.equal(ids["order-choices"].hidden, false);
  assert.match(ids["order-choices"].children[0].textContent, /2026-11-20.*Shipped/);
  await ids["order-choices"].children[0].events.click();
  assert.equal(ids.handoff.hidden, false);
  assert.equal(ids["order-choices"].hidden, true);
  assert.deepEqual(requests.map((r) => r.handoff), [false, false, false]);
  await ids.handoff.events.click();
  assert.deepEqual(requests.map((r) => r.handoff), [false, false, false, true]);
  assert.equal(requests.at(-1).message, "My order never arrived");
  assert.equal(requests.at(-1).topic, "PP-1042");
  assert.equal(ids.handoff.hidden, true);
  await submit("Synthetic safety question");
  assert.match(html, /id="safety-notice"[^>]+role="alert"/);
  assert.equal(ids["safety-notice"].textContent, "Local safety notice");
  assert.equal(ids["safety-notice"].lang, "hi-Latn");
});

test("a delayed reply cannot restore a replaced customer chat", async () => {
  const html = readFileSync(join(__dirname, "static", "index.html"), "utf8");
  const ids = Object.fromEntries(Array.from(html.matchAll(/id="([^"]+)"/g), (match) => [
    match[1], new Element(),
  ]));
  let starts = 0;
  let completeReply;
  let startReply;
  const started = new Promise((resolve) => { startReply = resolve; });
  const fetch = async (path) => {
    let data;
    if (path === "/api/chat/start") {
      starts += 1;
      data = { chat: "chat-" + starts, reference: "ref-" + starts };
    }
    if (path === "/api/product") data = { product: "Sample shop", profiles: [], products: [], suggestions: [] };
    if (path === "/api/chat") {
      startReply();
      data = await new Promise((resolve) => { completeReply = resolve; });
    }
    assert.ok(data, path);
    return { ok: true, json: async () => data };
  };
  vm.runInNewContext(readFileSync(join(__dirname, "static", "app.js"), "utf8"), {
    document: {
      getElementById: (id) => ids[id] || null,
      createElement: () => new Element(),
      createTextNode: (text) => text,
    },
    sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    AbortController, fetch, setTimeout, clearTimeout, setInterval() {}, Option: Element,
  });
  ids.question.value = "The fictional parcel is missing";
  const pending = ids["chat-form"].events.submit({ preventDefault() {} });
  await started;
  ids["new-chat"].events.click();
  completeReply({ answer: "A stale reply", handoff_available: true });
  await pending;
  assert.equal(starts, 2);
  assert.equal(ids["chat-reference"].textContent, "Chat reference ref-2");
  assert.equal(ids.messages.childElementCount, 0);
  assert.equal(ids.handoff.hidden, true);
});

test("switching conversations clears a draft and inbox navigation uses server offsets", async () => {
  const html = readFileSync(join(__dirname, "static", "staff.html"), "utf8");
  const ids = Object.fromEntries(Array.from(html.matchAll(/id="([^"]+)"/g), (match) => [
    match[1], new Element(),
  ]));
  const requests = [];
  let expired = false;
  const rows = [{ id: "first", reference: "demo-first" }, { id: "second", reference: "demo-second" }];
  const fetch = async (path) => {
    requests.push(path);
    if (expired) return { ok: false, status: 401, json: async () => ({ error: "Sign in as staff" }) };
    let data;
    if (path === "/api/staff/inbox") data = { staff: "fixture", tickets: rows, next_offset: 100 };
    if (path === "/api/staff/inbox?offset=100") data = { staff: "fixture", tickets: [], next_offset: null };
    if (path.startsWith("/api/staff/conversation")) {
      data = { reference: "fictional", language_name: "English", assignee: "fixture", messages: [] };
    }
    assert.ok(data, path);
    return { ok: true, json: async () => data };
  };
  vm.runInNewContext(readFileSync(join(__dirname, "static", "app.js"), "utf8"), {
    document: {
      getElementById: (id) => ids[id] || null,
      createElement: () => new Element(),
      createTextNode: (text) => text,
    },
    AbortController, fetch, setTimeout, clearTimeout,
  });
  const settle = () => new Promise((resolve) => setImmediate(resolve));
  await settle();
  ids.tickets.children[0].children[0].events.click();
  await settle();
  ids.reply.value = "Reply intended for the first ticket";
  ids.tickets.children[1].children[0].events.click();
  await settle();
  assert.equal(ids.reply.value, "");
  assert.equal(ids["staff-reply"].hidden, false);
  await ids["inbox-next"].events.click();
  assert.ok(requests.includes("/api/staff/inbox?offset=100"));
  assert.equal(ids["inbox-next"].disabled, true);
  assert.equal(ids["inbox-prev"].disabled, false);
  ids.reply.value = "An expired draft";
  expired = true;
  await ids.refresh.events.click();
  assert.equal(ids.login.hidden, false);
  assert.equal(ids.inbox.hidden, true);
  assert.equal(ids.messages.childElementCount, 0);
  assert.equal(ids.reply.value, "");
  assert.match(ids.status.textContent, /session ended/);
});
