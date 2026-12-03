/**
 * scripts/r2-cache-cleanup.mjs'in geçici worker'ı. Canlıya deploy edilmez;
 * script çalıştığı sürece R2 binding'ine erişmek için açılır.
 *
 * Yalnızca tek bir build'in klasörü (incremental-cache/<buildId>/) üzerinde
 * işlem yapar; daha geniş bir önek silme isteği reddedilir.
 */
const ROOT = "incremental-cache/";
const BUILD_PREFIX = /^incremental-cache\/[A-Za-z0-9_-]{8,}\/$/;

const worker = {
  async fetch(request, env) {
    const url = new URL(request.url);
    const prefix = url.searchParams.get("prefix") ?? "";
    const cursor = url.searchParams.get("cursor") ?? undefined;

    if (url.pathname === "/builds") {
      const listed = await env.R2.list({ prefix: ROOT, delimiter: "/", cursor });
      return Response.json({
        prefixes: listed.delimitedPrefixes,
        cursor: listed.truncated ? listed.cursor : null,
      });
    }

    if (!BUILD_PREFIX.test(prefix)) {
      return new Response(`Geçersiz önek: ${prefix}`, { status: 400 });
    }

    if (url.pathname === "/stats") {
      const listed = await env.R2.list({ prefix, cursor });
      let bytes = 0;
      let newest = 0;
      for (const o of listed.objects) {
        bytes += o.size;
        newest = Math.max(newest, o.uploaded.getTime());
      }
      return Response.json({
        count: listed.objects.length,
        bytes,
        newest,
        cursor: listed.truncated ? listed.cursor : null,
      });
    }

    if (url.pathname === "/delete" && request.method === "POST") {
      // Her istekte baştan listelenir: silinen kayıtlar listeden düştüğü için
      // imleç tutmaya gerek yok.
      const listed = await env.R2.list({ prefix, limit: 1000 });
      const keys = listed.objects.map((o) => o.key);
      if (keys.length) await env.R2.delete(keys);
      return Response.json({ deleted: keys.length });
    }

    return new Response("Not found", { status: 404 });
  },
};

export default worker;
