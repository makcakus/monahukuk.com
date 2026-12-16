#!/usr/bin/env node
/**
 * Çeviri tutarlılık scripti — TR merkezli kontrol.
 *
 * Mantık:
 *   - TR makalelerini tarar, her birinin `translationKey` alanını okur.
 *   - Her translationKey için EN/DE/RU klasörlerinde aynı key.mdx var mı kontrol eder.
 *   - Eksik olanları raporlar.
 *
 * Çıktı:
 *   ✗ [EN EKSİK] translationKey: ...
 *   ✓ Tamam: ... (tr/en/de/ru hepsi var)
 *   ...
 *   ÖZET:
 *   Toplam: N makale
 *   Eksiksiz: M
 *   EN eksik: X
 *   DE eksik: Y
 *   RU eksik: Z
 *
 * Exit code:
 *   0 — tüm çeviriler tamamsa
 *   1 — en az bir eksik varsa (CI build fail için)
 *
 * Kullanım:
 *   node scripts/validate-translations.mjs
 */

import { readdirSync, readFileSync, existsSync } from "node:fs";
import { join, basename } from "node:path";

/**
 * Minimalist YAML frontmatter ayrıştırıcı — gray-matter bağımlılığı olmadan.
 * Sadece `key: value` biçimindeki düz alanları okur.
 */
function parseFrontmatter(raw) {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!match) return {};
  const yaml = match[1];
  const data = {};
  for (const line of yaml.split(/\r?\n/)) {
    const m = line.match(/^(\w[\w-]*):\s*"?([^"]*)"?\s*$/);
    if (m) data[m[1].trim()] = m[2].trim();
  }
  return data;
}

const CONTENT_DIR = join(process.cwd(), "content", "articles");
const TARGET_LOCALES = ["en", "de", "ru", "ar", "es", "fr"];
// Bu locale'lerde eksikler build'i engellemez (sadece uyarı verir)
const WARN_ONLY_LOCALES = new Set(["fr"]);
// "Kademeli çeviri" istisnası: önce sadece İngilizceye çevrilip DE/RU/AR/ES/ZH'si
// sonraya bırakılan seriler, build'i kilitlememek için translationKey soneklerine
// göre çeviri kontrolünden tamamen muaf tutulur (warn-only değil, hiç sayılmaz).
//
// 2026-09-09: liste boşaltıldı. Muafiyetteki dört seri — TCK (-turkish-penal-code),
// CMK (-turkish-criminal-procedure-code), İş Hukuku (-turkish-labour-law) ve TTK
// (-turkish-commercial-code), toplam 379 makale — bu tarihte yedi dilin tamamında
// tamamlandı. Muafiyet sürseydi bu serilerdeki yeni bir eksik CI'da görünmezdi;
// nitekim tek eksik kalan makale (salvage-claim-interest-and-payment-time-…) tam
// da bu yüzden fark edilmemişti.
//
// Yeni bir kademeli seri başlatılırsa sonek buraya eklenir ve seri tamamlanınca
// yine çıkarılır.
// 2026-09-11: "Yargı Paketleri" serisi kalıcı olarak yalnızca Türkçe yayımlanır.
// Kademeli çeviri değil, bilinçli bir editoryal tercih: paketler Türk yargı
// mevzuatındaki değişiklikleri madde madde izliyor ve hedef kitlesi Türkiye'de
// uygulama yapan hukukçular. Bu sonek listeden ÇIKARILMAMALIDIR.
const TR_ONLY_KEY_SUFFIXES = ["-yargi-paketi"];
// 2026-10-16: TCK suç tipleri serisinin 62 makalesi bilinçli olarak yalnızca
// Türkçe yayımlandı (editoryal karar). Anahtarları scripts/tr-only-keys.json'da
// tutulur; bir makale başka dillere çevrildiğinde anahtarı o listeden çıkarın.
const TR_ONLY_KEYS = new Set(
  JSON.parse(readFileSync(join(process.cwd(), "scripts", "tr-only-keys.json"), "utf8"))
);
// 2026-12-16: Trafik getirmeyen yabancı dil şerh çevirileri bilinçli olarak
// kaldırıldı (bkz. scripts/removed-translations.json). Bu (anahtar, dil)
// çiftlerinin eksikliği hata sayılmaz; istek EN sürüme 308 yönlendirilir.
const REMOVED_TRANSLATIONS = JSON.parse(
  readFileSync(join(process.cwd(), "scripts", "removed-translations.json"), "utf8")
).keys;
function isTrOnly(translationKey) {
  return (
    TR_ONLY_KEYS.has(translationKey) ||
    TR_ONLY_KEY_SUFFIXES.some((suf) => translationKey.endsWith(suf))
  );
}

// TR makalelerini oku
const trDir = join(CONTENT_DIR, "tr");
const trFiles = readdirSync(trDir).filter(
  (f) => f.endsWith(".mdx") || f.endsWith(".md")
);

// Her locale için mevcut dosyaları Set olarak tut (slug → true)
const localeSlugs = {};
for (const locale of TARGET_LOCALES) {
  const dir = join(CONTENT_DIR, locale);
  if (!existsSync(dir)) {
    localeSlugs[locale] = new Set();
    continue;
  }
  const files = readdirSync(dir).filter(
    (f) => f.endsWith(".mdx") || f.endsWith(".md")
  );
  localeSlugs[locale] = new Set(
    files.map((f) => f.replace(/\.mdx?$/, ""))
  );
}

// Sayaçlar
let total = 0;
let fullyCovered = 0;
const missingCount = Object.fromEntries(TARGET_LOCALES.map((l) => [l, 0]));
const results = [];

for (const file of trFiles) {
  const raw = readFileSync(join(trDir, file), "utf8");
  const data = parseFrontmatter(raw);
  const slug = basename(file).replace(/\.mdx?$/, "");
  const translationKey = (data.translationKey || slug).toString();

  if (isTrOnly(translationKey)) continue;

  total++;

  const removed = REMOVED_TRANSLATIONS[translationKey] ?? [];
  const missing = TARGET_LOCALES.filter(
    (locale) =>
      !localeSlugs[locale].has(translationKey) && !removed.includes(locale)
  );

  if (missing.length === 0) {
    fullyCovered++;
    results.push({ ok: true, key: translationKey });
  } else {
    for (const locale of missing) {
      missingCount[locale]++;
    }
    results.push({ ok: false, key: translationKey, missing });
  }
}

// Çıktı
for (const r of results) {
  if (r.ok) {
    console.log(
      `✓ Tamam: ${r.key} (tr/${TARGET_LOCALES.join("/")} hepsi var)`
    );
  } else {
    for (const locale of r.missing) {
      console.log(
        `✗ [${locale.toUpperCase()} EKSİK] translationKey: ${r.key}`
      );
    }
  }
}

// Özet
// Sadece zorunlu locale'lerde eksik varsa build fail
const anyBlockingMissing = TARGET_LOCALES
  .filter((l) => !WARN_ONLY_LOCALES.has(l))
  .some((l) => missingCount[l] > 0);

console.log("");
console.log("ÖZET:");
console.log(`Toplam: ${total} makale`);
console.log(`Eksiksiz: ${fullyCovered}`);
for (const locale of TARGET_LOCALES) {
  const count = missingCount[locale];
  const isWarnOnly = WARN_ONLY_LOCALES.has(locale);
  const suffix = count > 0 ? (isWarnOnly ? " ⚠️ (warn-only, build engellenmez)" : " ❌") : "";
  console.log(`${locale.toUpperCase()} eksik: ${count}${suffix}`);
}

if (anyBlockingMissing) {
  process.exit(1);
} else {
  process.exit(0);
}
