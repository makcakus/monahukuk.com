import type { MetadataRoute } from "next";

function esc(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/**
 * Next'in metadata sitemap çıktısıyla aynı biçim (xhtml:link alternates dahil).
 * Dosya-tabanlı sitemap.ts, /sitemap.xml indeksiyle aynı yolu paylaşamadığı
 * için parçalar route handler olarak üretiliyor.
 */
export function renderUrlset(entries: MetadataRoute.Sitemap): string {
  const rows = entries.map((e) => {
    const parts = [`    <loc>${esc(e.url)}</loc>`];
    for (const [lang, href] of Object.entries(e.alternates?.languages ?? {})) {
      parts.push(
        `    <xhtml:link rel="alternate" hreflang="${esc(lang)}" href="${esc(String(href))}" />`
      );
    }
    if (e.lastModified) {
      parts.push(`    <lastmod>${new Date(e.lastModified).toISOString()}</lastmod>`);
    }
    if (e.changeFrequency) parts.push(`    <changefreq>${e.changeFrequency}</changefreq>`);
    if (e.priority !== undefined) parts.push(`    <priority>${e.priority}</priority>`);
    return `  <url>\n${parts.join("\n")}\n  </url>`;
  });
  return (
    `<?xml version="1.0" encoding="UTF-8"?>\n` +
    `<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n` +
    rows.join("\n") +
    `\n</urlset>\n`
  );
}
