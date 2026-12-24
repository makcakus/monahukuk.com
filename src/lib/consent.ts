import { getCloudflareContext } from "@opennextjs/cloudflare";

export type ConsentRecord = {
  email: string;
  locale: string;
  ip: string | null;
  ts: string;
};

/**
 * KVKK rıza kaydını R2'ye kalıcı olarak yazar (kayıt başına bir nesne).
 * Hata fırlatmaz: kayıt yazılamazsa başvuru yine iletilsin diye yalnız loglar.
 * Loglara kişisel veri yazılmaz.
 */
export async function saveConsentRecord(record: ConsentRecord): Promise<void> {
  // ts "2026-12-24T..." biçiminde; anahtarda e-posta bilinçli olarak yok.
  const key = `consent/${record.ts.slice(0, 7)}/${record.ts}-${crypto.randomUUID()}.json`;
  try {
    // Worker dışında (next dev) context yoktur ve getCloudflareContext throw eder.
    const { env } = getCloudflareContext();
    await env.CONSENT_BUCKET.put(key, JSON.stringify(record), {
      httpMetadata: { contentType: "application/json" },
    });
  } catch (e) {
    console.error(`[Contact] consent record NOT saved key=${key}:`, e);
  }
}
