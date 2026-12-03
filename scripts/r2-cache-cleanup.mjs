/**
 * Eski build'lerin R2 incremental cache kayıtlarını siler.
 *
 * Her deploy `incremental-cache/<buildId>/` altına yeni bir set (~1,7 GB)
 * yazıyor ve eskiler kendiliğinden silinmiyor.
 *
 * DİKKAT: canlı build'in kayıtları silinirse makale sayfaları 404 verir. Bu
 * yüzden yaş tabanlı R2 lifecycle kuralı KULLANILMIYOR (uzun süre deploy
 * olmazsa canlı kayıtları da silerdi). Korunanlar:
 *   - canlı sitenin build ID'si (https://monahukuk.com/BUILD_ID) — okunamazsa
 *     hiçbir şey silinmez,
 *   - bu makinedeki son build (.open-next/assets/BUILD_ID),
 *   - --keep ile verilenler (CI: deploy'dan önce canlıda olan build),
 *   - bunların dışında en son yazılmış --keep-recent build (varsayılan 1),
 *   - son --min-age-hours saat içinde yazılmış her build (süren bir doldurma).
 *
 * Kullanım:
 *   node scripts/r2-cache-cleanup.mjs                 # yalnız raporlar
 *   node scripts/r2-cache-cleanup.mjs --apply         # siler
 *   Seçenekler: --keep <id> --keep-recent <n> --min-age-hours <n>
 *               --live-id <id> --local (yerel R2 üzerinde deneme)
 *
 * Uzak bucket için CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID (ya da
 * `wrangler login`) gerekir.
 */
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { unstable_startWorker } from "wrangler";

const BUCKET = "mona-site-cache-v2";
const LIVE_BUILD_ID_URL = "https://monahukuk.com/BUILD_ID";
const BUILD_ID = /^[A-Za-z0-9_-]{8,}$/;
// Tam bir build ~5000 kayıt yazıyor; canlı build'de bundan çok az kayıt varsa
// yanlış bucket'a bakılıyor ya da cache eksik demektir.
const MIN_LIVE_OBJECTS = 1000;

const { values: args } = parseArgs({
  options: {
    apply: { type: "boolean", default: false },
    local: { type: "boolean", default: false },
    keep: { type: "string", multiple: true, default: [] },
    "keep-recent": { type: "string", default: "1" },
    "min-age-hours": { type: "string", default: "6" },
    "live-id": { type: "string" },
  },
});

function toCount(name) {
  const n = Number(args[name]);
  if (!Number.isInteger(n) || n < 0) throw new Error(`--${name} sıfır ya da pozitif tam sayı olmalı`);
  return n;
}

async function readLiveBuildId() {
  if (args["live-id"]) return args["live-id"];
  const res = await fetch(LIVE_BUILD_ID_URL, { cache: "no-store", signal: AbortSignal.timeout(30_000) });
  if (!res.ok) throw new Error(`${LIVE_BUILD_ID_URL} → ${res.status}`);
  return (await res.text()).trim();
}

function readLocalBuildId() {
  try {
    return fs.readFileSync(".open-next/assets/BUILD_ID", "utf8").trim();
  } catch {
    return "";
  }
}

async function call(base, pathname, params, init) {
  const url = new URL(pathname, base);
  for (const [k, v] of Object.entries(params)) if (v) url.searchParams.set(k, v);
  for (let attempt = 1; ; attempt++) {
    try {
      const res = await fetch(url, { ...init, signal: AbortSignal.timeout(60_000) });
      if (!res.ok) throw new Error(`${pathname} → ${res.status}: ${(await res.text()).slice(0, 200)}`);
      return await res.json();
    } catch (e) {
      if (attempt >= 5) throw e;
      await new Promise((r) => setTimeout(r, 1000 * attempt));
    }
  }
}

async function listBuilds(base) {
  const prefixes = [];
  let cursor;
  do {
    const page = await call(base, "/builds", { cursor });
    prefixes.push(...page.prefixes);
    cursor = page.cursor;
  } while (cursor);

  // Yüzbinlerce kayıt var; build'ler birkaçı birden sayılır.
  const builds = [];
  const queue = prefixes.slice();
  async function count(prefix) {
    const build = { prefix, id: prefix.split("/")[1], count: 0, bytes: 0, newest: 0 };
    let next;
    do {
      const page = await call(base, "/stats", { prefix, cursor: next });
      build.count += page.count;
      build.bytes += page.bytes;
      build.newest = Math.max(build.newest, page.newest);
      next = page.cursor;
    } while (next);
    builds.push(build);
  }
  await Promise.all(
    Array.from({ length: 4 }, async () => {
      while (queue.length) await count(queue.shift());
    })
  );
  return builds.sort((a, b) => b.newest - a.newest);
}

const gb = (bytes) => `${(bytes / 1024 ** 3).toFixed(2)} GB`;

async function main() {
  const keepRecent = toCount("keep-recent");
  const minAgeMs = toCount("min-age-hours") * 3600_000;

  const liveId = await readLiveBuildId();
  if (!BUILD_ID.test(liveId)) throw new Error(`Canlı build ID okunamadı: "${liveId.slice(0, 60)}"`);
  const protectedIds = new Set([liveId, readLocalBuildId(), ...args.keep].filter((id) => BUILD_ID.test(id)));

  const worker = await unstable_startWorker({
    name: "mona-r2-cache-cleanup",
    config: "",
    entrypoint: fileURLToPath(new URL("./r2-cache-cleanup-worker.js", import.meta.url)),
    compatibilityDate: "2026-01-01",
    bindings: { R2: { type: "r2_bucket", bucket_name: BUCKET } },
    dev: {
      remote: !args.local,
      server: { port: 0 },
      inspector: false,
      watch: false,
      liveReload: false,
      logLevel: "none",
    },
  });

  try {
    const base = await worker.url;
    const builds = await listBuilds(base);
    const total = builds.reduce((s, b) => s + b.bytes, 0);
    console.log(`${BUCKET}: ${builds.length} build, ${gb(total)}`);

    const live = builds.find((b) => b.id === liveId);
    if (!live || live.count < MIN_LIVE_OBJECTS) {
      throw new Error(
        `Canlı build (${liveId}) bucket'ta ${live?.count ?? 0} kayıtla duruyor; güvenli değil, hiçbir şey silinmedi.`
      );
    }

    let recentLeft = keepRecent;
    const doomed = [];
    for (const b of builds) {
      let reason = "";
      if (b.id === liveId) reason = "canlı";
      else if (protectedIds.has(b.id)) reason = "korunan";
      else if (Date.now() - b.newest < minAgeMs) reason = "yeni yazılmış";
      else if (recentLeft > 0) {
        recentLeft--;
        reason = "yedek";
      }
      console.log(
        `  ${reason ? "kalır " : "silinir"}  ${b.id}  ${String(b.count).padStart(6)} kayıt  ${gb(b.bytes)}  ` +
          `${new Date(b.newest).toISOString().slice(0, 16)}${reason ? `  (${reason})` : ""}`
      );
      if (!reason) doomed.push(b);
    }

    const freed = doomed.reduce((s, b) => s + b.bytes, 0);
    console.log(`Silinecek: ${doomed.length} build, ${gb(freed)}`);
    if (!args.apply) {
      console.log("Deneme çalışması: hiçbir şey silinmedi (silmek için --apply).");
      return;
    }

    for (const b of doomed) {
      let removed = 0;
      for (;;) {
        const { deleted } = await call(base, "/delete", { prefix: b.prefix }, { method: "POST" });
        if (!deleted) break;
        removed += deleted;
      }
      console.log(`  silindi ${b.id}: ${removed} kayıt`);
    }
    console.log(`Tamam: ${doomed.length} build silindi, ${gb(freed)} boşaldı.`);
  } finally {
    await worker.dispose();
  }
}

main().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
