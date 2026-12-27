// Serves LLM trace logs from R2 at https://terminalvalue.net/raw-traces/<session-id>/<sha256>.jsonl.gz
//
// The URL path is the R2 object key. Logs are content-addressed (named by the sha256 of
// their uncompressed bytes) and never change, so they are cached forever. Read-only.

const KEY = /^raw-traces\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/([0-9a-f]{64})\.jsonl\.gz$/;

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method Not Allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
    }
    const url = new URL(request.url);
    const key = url.pathname.slice(1);
    const match = KEY.exec(key);
    if (!match) {
      return new Response("Not Found\n", { status: 404 });
    }
    // Serve repeats from the edge cache so they cost no R2 operation. Query strings are
    // dropped from the cache key so they cannot be used to bypass it. 404s are not cached.
    const cacheKey = new Request(url.origin + url.pathname);
    if (request.method === "GET") {
      const cached = await caches.default.match(cacheKey);
      if (cached) return cached;
    }
    const object = request.method === "HEAD" ? await env.TRACES.head(key) : await env.TRACES.get(key);
    if (!object) {
      return new Response("Not Found\n", { status: 404 });
    }
    const headers = new Headers({
      "content-type": "application/gzip",
      "cache-control": "public, max-age=31536000, immutable",
      "access-control-allow-origin": "*",
      "x-log-sha256": match[1], // of the uncompressed JSONL, as in the commit trailer
      etag: object.httpEtag,
    });
    if (request.method === "HEAD") {
      return new Response(null, { headers });
    }
    const response = new Response(object.body, { headers });
    ctx.waitUntil(caches.default.put(cacheKey, response.clone()));
    return response;
  },
};

// Offline rehearsal only. Nothing in the live handler selects this export.
// Each binding is a separate fake reader. These are already assembled public
// representations; no URL, request or object can select a store.
export function releaseTrial(origins, readers, gunzip, stage) {
  if (typeof gunzip !== "function") throw new Error("offline decoder required");
  if (stage !== undefined && typeof stage !== "function") throw new Error("invalid offline staging");
  for (const name of ["legacy", "replacement"]) {
    if (origins[name]?.name !== name || typeof origins[name].read !== "function" ||
        typeof readers[name] !== "symbol" || readers[name] !== origins[name].reader ||
        readers.legacy === readers.replacement) throw new Error("isolated origins required");
  }
  const denied = new Set();
  const totals = { hits: 0, reads: 0 };
  let route, last = 0;

  function select(name, generation, approved) {
    route = undefined; // A failed switch cannot leave earlier bytes reachable.
    if (!["legacy", "replacement"].includes(name) || !Number.isSafeInteger(generation) ||
        generation <= last || !approved || typeof approved !== "object" || Array.isArray(approved)) {
      throw new Error("invalid serving generation");
    }
    const grants = new Map();
    for (const [key, entry] of Object.entries(approved)) {
      const match = KEY.exec(key);
      if (!match || entry.sha256 !== match[1] || typeof entry.encodedSha256 !== "string" ||
          !/^[a-f0-9]{64}$/.test(entry.encodedSha256) ||
          ![entry.bytes, entry.encodedBytes].every(n => Number.isSafeInteger(n) && n >= 0 &&
            n <= (stage ? 64 : 16) * 1024 * 1024) ||
          entry.encodedBytes === 0) throw new Error("invalid representation");
      grants.set(key, { ...entry });
    }
    // Even rollback requires a new generation. No earlier cache is reachable.
    last = generation;
    route = { origin: origins[name], reader: readers[name], grants, cache: new Map() };
  }

  async function fetch(request, ctx) {
    const { method } = request;
    if (method !== "GET" && method !== "HEAD") return new Response(null, { status: 405, headers: { allow: "GET, HEAD" } });
    const url = new URL(request.url);
    const key = url.pathname.slice(1); // All query aliases share one fence and one cache key.
    const active = route;
    const grant = active?.grants.get(key);
    const allowed = () => active === route && !denied.has(key);
    const missing = () => new Response(null, { status: 404 });
    if (url.origin !== "https://release.invalid" || !grant || !allowed()) return missing();
    try {
      let data = method === "GET" && active.cache.get(key);
      if (data) {
        totals.hits++;
      } else {
        totals.reads++;
        const object = await active.origin.read(active.reader, key);
        if (!allowed() || object.status === 404) return missing();
        // No following redirects, guessing another binding or trusting opaque metadata.
        if (object.status !== 200) throw new Error("invalid response");
        if (stage) {
          // The isolated bridge verifies the entire private object before returning a range reader.
          data = await stage(object.body, grant, allowed);
          if (data.sha256 !== grant.sha256 || data.bytes !== grant.bytes ||
              data.encodedSha256 !== grant.encodedSha256 || data.encodedBytes !== grant.encodedBytes ||
              typeof data.stream !== "function") throw new Error("incomplete stage");
        } else {
          if (!(object.body instanceof Uint8Array) || object.body.byteLength !== grant.encodedBytes)
            throw new Error("invalid response");
          data = new Uint8Array(object.body);
          await verifyTrialGzip(data, grant, gunzip);
        }
        if (!allowed()) return missing();
        if (method === "GET") {
          ctx.waitUntil((async () => {
            await ctx.beforeFill?.();
            if (allowed()) active.cache.set(key, data);
          })());
        }
      }
      if (stage) await ctx.beforeExpose?.();
      if (!allowed()) return missing();
      return new Response(method === "HEAD" ? null : stage ? data.stream(allowed) : data, { headers: {
        "content-type": "application/gzip", "cache-control": "no-store",
        "access-control-allow-origin": "*", "x-log-sha256": grant.sha256,
        etag: '"' + grant.encodedSha256 + '"',
      } });
    } catch {
      return allowed() ? new Response(null, { status: 503 }) : missing();
    }
  }

  return {
    select, fetch,
    deny(key) {
      if (typeof key !== "string" || !KEY.test(key)) throw new Error("invalid denial");
      denied.add(key);
    },
    purge(key) {
      if (!denied.has(key)) throw new Error("deny before purge");
      route?.cache.delete(key);
    },
    stats() { return { ...totals, cached: route?.cache.size ?? 0 }; },
  };
}

async function verifyTrialGzip(data, grant, gunzip) {
  const digest = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
    n => n.toString(16).padStart(2, "0")).join("");
  if (await digest(data) !== grant.encodedSha256) throw new Error("wrong gzip");
  // The offline decoder supports concatenated gzip members and limits expansion.
  const decoded = gunzip(data, grant.bytes);
  if (decoded.byteLength !== grant.bytes || await digest(decoded) !== grant.sha256) throw new Error("wrong prefix");
}
