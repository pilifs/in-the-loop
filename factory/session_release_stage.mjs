// Read-only, anonymous descriptors inherited from the disposable release caller.
// No file names, origin URLs or response payloads cross this control channel.
import { createHash } from "node:crypto";
import { fstatSync, readSync, writeSync } from "node:fs";
import { Readable } from "node:stream";
import { createGunzip, gzipSync } from "node:zlib";

const block = 64 * 1024;
const sum = () => createHash("sha256");
const hash = data => sum().update(data).digest("hex");
function require(ok) { if (!ok) throw new Error("incomplete staged release"); }

function origin(name, objects) {
  const reader = Symbol(name);
  return {
    name, reader,
    read(identity, key) {
      require(identity === reader);
      return objects.has(key) ? { status: 200, body: objects.get(key) } : { status: 404 };
    },
  };
}

function start(trial, legacy, replacement, renew) {
  return trial({ legacy, replacement }, { legacy: legacy.reader, replacement: replacement.reader },
    () => { throw new Error("staging required"); },
    (body, grant, allowed) => verify(body, grant, allowed, renew));
}

async function verify(body, grant, allowed, renew) {
  const compressed = sum(), plain = sum(), chunks = [];
  let encodedBytes = 0, bytes = 0;
  require(body.size === grant.encodedBytes && body.size > 0 && grant.bytes > 0);
  function* read() {
    while (encodedBytes < body.size) {
      require(allowed());
      const width = Math.min(block, body.size - encodedBytes);
      const data = body.read(encodedBytes, width);
      require(data.length === width);
      if (!encodedBytes) require(data[0] === 31 && data[1] === 139 && data[2] === 8);
      compressed.update(data);
      chunks.push(hash(data));
      encodedBytes += data.length;
      yield data;
    }
  }
  const input = Readable.from(read(), { objectMode: false, highWaterMark: block });
  const decoder = createGunzip({ chunkSize: block, highWaterMark: block });
  input.on("error", error => decoder.destroy(error));
  try {
    for await (const data of input.pipe(decoder)) {
      bytes += data.length;
      require(allowed() && bytes <= grant.bytes);
      plain.update(data);
    }
    // Node otherwise accepts a valid member followed by zero padding.
    require(decoder.bytesWritten === encodedBytes && encodedBytes === body.size);
  } finally {
    input.destroy();
    decoder.destroy();
  }
  return {
    bytes, encodedBytes, sha256: plain.digest("hex"), encodedSha256: compressed.digest("hex"),
    stream(live) {
      let offset = 0;
      return new ReadableStream({
        pull(controller) {
          if (offset === encodedBytes) return controller.close();
          if (offset % (16 * block) === 0) renew();
          require(live());
          const width = Math.min(block, encodedBytes - offset);
          const data = body.read(offset, width);
          require(data.length === width && hash(data) === chunks[offset / block] && live());
          offset += width;
          controller.enqueue(data);
        },
      }, { highWaterMark: 0 });
    },
  };
}

function readExact(size) {
  const data = Buffer.alloc(size);
  for (let offset = 0; offset < size;) {
    const n = readSync(0, data, offset, size - offset, null);
    require(n > 0);
    offset += n;
  }
  return data;
}

function renew() {
  require(writeSync(1, "?\n") === 2 && readExact(1)[0] === 49);
}

function descriptor(fd) {
  require(Number.isSafeInteger(fd) && fd >= 3);
  const info = fstatSync(fd, { bigint: true });
  require(info.isFile() && info.nlink === 0n);
  return {
    size: Number(info.size),
    read(offset, width) {
      const now = fstatSync(fd, { bigint: true });
      require(["dev", "ino", "size", "mtimeNs", "ctimeNs"].every(k => now[k] === info[k]));
      const data = Buffer.alloc(width);
      require(readSync(fd, data, 0, width, offset) === width);
      return data;
    },
  };
}

async function consume(response, method, grant) {
  require(response.status === 200 && response.headers.get("x-log-sha256") === grant.sha256 &&
    response.headers.get("etag") === '"' + grant.encodedSha256 + '"' &&
    response.headers.get("content-type") === "application/gzip" && !response.headers.has("content-encoding"));
  if (method === "HEAD") {
    require(response.body === null);
    return 0;
  }
  const encoded = sum();
  let count = 0;
  for await (const chunk of response.body) {
    count += chunk.length;
    require(chunk.length <= block && count <= grant.encodedBytes);
    encoded.update(chunk);
  }
  require(count === grant.encodedBytes && encoded.digest("hex") === grant.encodedSha256);
  return count;
}

export async function bridge(trial, ask) {
  const width = readExact(4).readUInt32BE();
  require(width > 0 && width <= block);
  const { selected, generation, entries } = JSON.parse(readExact(width).toString("utf8"));
  require(Array.isArray(entries) && entries.length > 0 && entries.length <= 32);
  const files = new Map(), approved = Object.create(null);
  let total = 0;
  for (const [key, fd, grant] of entries) {
    require(!files.has(key));
    const file = descriptor(fd);
    total += file.size;
    require(total <= 128 * 1024 * 1024);
    files.set(key, file);
    approved[key] = grant;
  }
  const worker = start(trial, origin("legacy", selected === "legacy" ? files : new Map()),
    origin("replacement", selected === "replacement" ? files : new Map()), renew);
  worker.select(selected, generation, approved);
  let transferred = 0, responses = 0;
  for (const [key, grant] of Object.entries(approved)) {
    for (const [method, query] of [["HEAD", ""], ["GET", ""], ["GET", "?a"], ["GET", "?b"]]) {
      const pending = [];
      renew();
      const response = await ask(worker, key, method, query, {
        waitUntil: promise => pending.push(promise), beforeExpose: renew,
      });
      transferred += await consume(response, method, grant);
      await Promise.all(pending);
      responses++;
    }
  }
  renew();
  return { responses, transferred, controlBytes: width, peakKiB: process.resourceUsage().maxRSS, ...worker.stats() };
}

export async function controls(trial, ask) {
  // Two physical encodings of the same approved decoded prefix, each with its own route grant.
  const data = Buffer.from("first\nsecond\n");
  const key = "raw-traces/00000000-0000-4000-8000-000000000123/" + hash(data) + ".jsonl.gz";
  const a = gzipSync(data), b = Buffer.concat([gzipSync("first\n"), gzipSync("second\n")]);
  const staged = bytes => ({ size: bytes.length, read: (start, size) => bytes.subarray(start, start + size) });
  const grant = bytes => ({ sha256: hash(data), bytes: data.length, encodedSha256: hash(bytes), encodedBytes: bytes.length });
  const selected = body => ({ [key]: grant(body) });
  const left = new Map([[key, staged(a)]]), right = new Map();
  const legacy = origin("legacy", left), replacement = origin("replacement", right);
  const worker = start(trial, legacy, replacement, () => {});
  let checked = 0;
  async function expect(reply, status, body, method = "GET") {
    const response = await reply;
    require(response.status === status);
    if (status === 200) await consume(response, method, grant(body));
    else require(!response.headers.has("x-log-sha256") && !response.body);
    checked++;
  }
  const idle = start(trial, legacy, replacement, () => {});
  idle.deny(key);
  idle.purge(key);
  idle.select("legacy", 1, selected(a));
  let refused = false;
  try { idle.select("legacy", 1, selected(a)); } catch { refused = true; }
  require(refused);
  idle.purge(key);
  await expect(ask(idle, key), 404);
  // A denied response alone is insufficient to demonstrate origin absence.
  const empty = [origin("legacy", new Map()), origin("replacement", new Map())];
  const missing = start(trial, ...empty, () => {});
  for (const [n, store] of empty.entries()) {
    require(store.read(store.reader, key).status === 404);
    missing.select(store.name, n + 1, selected(a));
    await expect(ask(missing, key), 404);
    await expect(ask(missing, key, "HEAD"), 404);
    await expect(ask(missing, key, "GET", "?alias"), 404);
  }
  worker.select("legacy", 1, selected(a));
  let resume, delayed;
  const pause = new Promise(done => { resume = done; });
  await expect(ask(worker, key, "GET", "", { beforeFill: () => pause, waitUntil: p => { delayed = p; } }), 200, a);
  require(delayed && !worker.stats().cached);
  await expect(ask(worker, key), 200, a);
  await expect(ask(worker, key, "GET", "?warm=1"), 200, a);
  require(worker.stats().hits === 1);
  worker.select("replacement", 2, selected(b));
  resume();
  await delayed;
  require(!worker.stats().cached && replacement.read(replacement.reader, key).status === 404);
  await expect(ask(worker, key), 404);
  await expect(ask(worker, key, "HEAD"), 404);
  right.set(key, { size: b.length, read: () => b.subarray(0, b.length - 1) });
  await expect(ask(worker, key), 503);
  right.set(key, staged(a));
  await expect(ask(worker, key, "HEAD"), 503);
  const altered = Buffer.from(b);
  altered[4] ^= 1;
  right.set(key, staged(altered));
  await expect(ask(worker, key), 503);
  right.set(key, staged(b));
  await expect(ask(worker, key), 200, b);
  await expect(ask(worker, key, "HEAD"), 200, b, "HEAD");
  const inFlight = await ask(worker, key);
  worker.select("legacy", 3, selected(a));
  let stopped = false;
  try { await inFlight.body.getReader().read(); } catch { stopped = true; }
  require(stopped);
  await expect(ask(worker, key), 200, a);
  await expect(ask(worker, key, "GET", "?late", { beforeExpose: () => worker.deny(key) }), 404);
  worker.purge(key);
  worker.select("replacement", 4, selected(b));
  await expect(ask(worker, key), 404);
  await expect(ask(worker, key, "HEAD"), 404);
  require(!worker.stats().cached);
  let generation = 4;
  const bad = start(trial, legacy, replacement, () => {});
  for (const body of [data, gzipSync("changed text\n"), b.subarray(0, -3), Buffer.concat([a, Buffer.alloc(3)])]) {
    right.set(key, staged(body));
    bad.select("replacement", ++generation, selected(body));
    await expect(ask(bad, key), 503);
  }
  right.set(key, staged(b));
  for (const bytes of [data.length - 1, data.length + 1]) {
    bad.select("replacement", ++generation, { [key]: { ...grant(b), bytes } });
    await expect(ask(bad, key, "HEAD"), 503);
  }
  const pending = ask(bad, key, "HEAD");
  bad.deny(key);
  await expect(pending, 404);
  const late = start(trial, legacy, replacement, () => {});
  late.select("replacement", 1, selected(b));
  const waiting = new Promise(done => { resume = done; });
  await expect(ask(late, key, "GET", "", { beforeFill: () => waiting, waitUntil: p => { delayed = p; } }), 200, b);
  late.deny(key);
  late.purge(key);
  resume();
  await delayed;
  require(!late.stats().cached);
  await expect(ask(late, key, "GET", "?later"), 404);
  return { checked, ...worker.stats() };
}
