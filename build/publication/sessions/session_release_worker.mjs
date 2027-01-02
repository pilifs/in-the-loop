// One synthetic public inventory, two in-memory origins, no network or persistent state.
import { readFileSync } from "node:fs";
import { createHash, webcrypto } from "node:crypto";
import { gzipSync, gunzipSync } from "node:zlib";

const limit = 64 * 1024 * 1024;
function require(ok) { if (!ok) throw new Error("invalid rehearsal"); }
globalThis.fetch = () => { throw new Error("no network"); };
globalThis.crypto ??= webcrypto;
// Load exactly the Worker's module bytes, even where .js normally means CommonJS.
const source = readFileSync(new URL("../../../llm-dlc/infra/cdn/src/worker.js", import.meta.url));
const { releaseTrial } = await import("data:text/javascript;base64," + source.toString("base64"));

function shape(row, names) {
  require(row && typeof row === "object" && !Array.isArray(row));
  if (names) require(Object.keys(row).length === names.split(" ").length && names.split(" ").every(k => Object.hasOwn(row, k)));
}

function bucket(name, objects) {
  const reader = Symbol(name);
  return {
    name, reader,
    read(identity, key) {
      require(identity === reader);
      return objects.has(key) ? { status: 200, body: objects.get(key) } : { status: 404 };
    },
  };
}

function start(legacy, replacement) {
  return releaseTrial({ legacy, replacement }, { legacy: legacy.reader, replacement: replacement.reader },
    (data, length) => gunzipSync(data, { maxOutputLength: Math.max(1, length) }));
}

function ask(worker, key, method = "GET", query = "", context = { waitUntil() {} }) {
  require(typeof key === "string" && typeof query === "string" && (!query || query.startsWith("?")));
  const request = new Request("https://release.invalid/" + key + query, { method, redirect: "manual" });
  require(new URL(request.url).pathname === "/" + key);
  return worker.fetch(request, context);
}

async function bridge(input) {
  shape(input, "approved denied generation origins requests selected");
  shape(input.origins, "legacy replacement");
  shape(input.approved);
  for (const entry of Object.values(input.approved)) shape(entry, "bytes encodedBytes encodedSha256 sha256");
  require(Array.isArray(input.denied) && Array.isArray(input.requests) && input.requests.length <= 4096);
  function load(name) {
    const objects = new Map();
    shape(input.origins[name]);
    for (const [key, value] of Object.entries(input.origins[name])) {
      require(typeof value === "string");
      const data = Buffer.from(value, "base64");
      require(data.length <= limit / 4 && data.toString("base64") === value);
      objects.set(key, data);
    }
    return bucket(name, objects);
  }
  const worker = start(load("legacy"), load("replacement"));
  worker.select(input.selected, input.generation, input.approved);
  for (const key of input.denied) worker.deny(key);
  const responses = [];
  let remaining = limit;
  for (const request of input.requests) {
    shape(request, Object.hasOwn(request, "query") ? "key method query" : "key method");
    require(request.method === "GET" || request.method === "HEAD");
    const pending = [];
    const result = await ask(worker, request.key, request.method, request.query, { waitUntil: p => pending.push(p) });
    await Promise.all(pending);
    const body = Buffer.from(await result.arrayBuffer()).toString("base64");
    remaining -= body.length;
    require(remaining >= 0);
    responses.push({ status: result.status, body, digest: result.headers.get("x-log-sha256") });
  }
  const { hits, reads } = worker.stats();
  return { responses, hits, reads };
}

async function exercise() {
  const hash = body => createHash("sha256").update(body).digest("hex");
  const data = Buffer.from("first\nsecond\n");
  const key = "raw-traces/00000000-0000-4000-8000-000000000001/" + hash(data) + ".jsonl.gz";
  const old = gzipSync(data);
  const parts = Buffer.concat([gzipSync("first\n"), gzipSync("second\n")]);
  const rights = body => ({ [key]: { sha256: hash(data), bytes: data.length, encodedSha256: hash(body), encodedBytes: body.length } });
  const files = new Map();
  const legacy = bucket("legacy", new Map([[key, old]]));
  const replacement = bucket("replacement", files);
  const worker = start(legacy, replacement);
  let checked = 0;
  async function expect(response, status, body) {
    const r = await response;
    require(r.status === status && Buffer.from(await r.arrayBuffer()).equals(body ?? Buffer.alloc(0)));
    require(r.headers.get("x-log-sha256") === (status === 200 ? hash(data) : null));
    if (status === 200) require(!r.headers.has("content-encoding") && r.headers.get("content-type") === "application/gzip");
    checked++;
  }
  function rejected(call) {
    try { call(); } catch { checked++; return; }
    throw new Error("configuration accepted");
  }
  const idle = start(legacy, replacement);
  idle.deny(key);
  idle.purge(key);
  idle.select("legacy", 1, rights(old));
  rejected(() => idle.select("legacy", 1, rights(old)));
  idle.purge(key);
  await expect(ask(idle, key), 404);

  rejected(() => start(legacy, legacy));
  rejected(() => releaseTrial({ legacy, replacement }, { legacy: replacement.reader, replacement: legacy.reader }, gunzipSync));
  rejected(() => worker.select("legacy", undefined, rights(old)));
  rejected(() => worker.select("other", 1, rights(old)));
  worker.select("legacy", 1, rights(old));
  await expect(ask(worker, key), 200, old);
  await expect(ask(worker, key, "GET", "?alias=1"), 200, old);
  await expect(ask(worker, key, "HEAD"), 200);
  require(worker.stats().hits === 1 && worker.stats().reads === 2);
  rejected(() => worker.select("replacement", 1, rights(parts)));
  await expect(ask(worker, key), 404);
  worker.select("legacy", 2, rights(old));
  await expect(ask(worker, key), 200, old);
  worker.select("replacement", 3, rights(parts));
  await expect(ask(worker, key, "GET", "?alias=1"), 404);
  await expect(ask(worker, key, "HEAD"), 404);
  const altered = Buffer.from(parts);
  altered[4] ^= 1; // Same decoded bytes, different gzip timestamp.
  files.set(key, altered);
  await expect(ask(worker, key), 503);
  await expect(ask(worker, key, "HEAD"), 503);
  const read = replacement.read;
  for (const target of [200, 404]) {
    let followed = 0;
    replacement.read = (_, path) => {
      if (path === key) return { status: 302, location: "/stand-in", body: parts };
      followed++;
      return { status: target, body: parts };
    };
    await expect(ask(worker, key), 503);
    await expect(ask(worker, key, "HEAD"), 503);
    require(!followed);
  }
  replacement.read = () => { throw new Error("timed out"); };
  await expect(ask(worker, key), 503);
  replacement.read = read;
  files.set(key, parts);
  await expect(ask(worker, key), 200, parts);
  await expect(ask(worker, key, "HEAD"), 200);
  await expect(ask(worker, "parts/" + hash(parts)), 404);
  await expect(ask(worker, key, "POST"), 405);

  // Matching encoded bytes do not waive the length and digest of the decoded prefix.
  const changed = gzipSync("first\nSECOND\n");
  files.set(key, changed);
  worker.select("replacement", 4, rights(changed));
  await expect(ask(worker, key), 503);
  const short = rights(parts);
  short[key].bytes--;
  files.set(key, parts);
  worker.select("replacement", 5, short);
  await expect(ask(worker, key, "HEAD"), 503);

  // Retire the replacement generation and refill the legacy cache under a new grant.
  worker.select("legacy", 6, rights(old));
  let resume, delayed;
  const pause = new Promise(done => { resume = done; });
  await expect(ask(worker, key, "GET", "", { beforeFill: () => pause, waitUntil: p => { delayed = p; } }), 200, old);
  require(delayed && !worker.stats().cached);
  await expect(ask(worker, key), 200, old);
  require(worker.stats().cached === 1);
  const before = worker.stats();
  const pendingHead = ask(worker, key, "HEAD");
  worker.deny(key);
  await expect(pendingHead, 404);
  await expect(ask(worker, key, "GET", "?alias=2"), 404);
  await expect(ask(worker, key, "HEAD"), 404);
  require(worker.stats().reads === before.reads + 1 && worker.stats().hits === before.hits);
  worker.purge(key);
  resume();
  await delayed;
  require(worker.stats().cached === 0);
  worker.select("replacement", 7, rights(parts));
  await expect(ask(worker, key), 404);
  return { passed: true, checked, ...worker.stats() };
}

try {
  const args = process.argv.slice(2);
  require(!args.length || args.length === 1 && ["--exercise", "--staged", "--stage-controls"].includes(args[0]));
  let result;
  if (args[0] === "--staged" || args[0] === "--stage-controls") {
    const staged = await import("./session_release_stage.mjs");
    result = await (args[0] === "--staged" ? staged.bridge : staged.controls)(releaseTrial, ask);
  } else if (args.length) result = await exercise();
  else {
    const chunks = [];
    let length = 0;
    for await (const chunk of process.stdin) {
      length += chunk.length;
      require(length <= limit);
      chunks.push(chunk);
    }
    const data = Buffer.concat(chunks);
    result = await bridge(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(data)));
  }
  process.stdout.write(JSON.stringify(result) + "\n");
} catch {
  process.stderr.write("Invalid release rehearsal\n");
  process.exitCode = 1;
}
