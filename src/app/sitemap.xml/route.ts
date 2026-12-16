import { getSitemapIds } from "@/lib/sitemap-data";
import { SITE } from "@/lib/site";

// Sitemap indeksi: /sitemap.xml adresi robots.txt ve Search Console'da
// kayıtlı olduğu için aynı kalır; altında tür ve dile göre bölünmüş
// parçalar listelenir (bkz. src/lib/sitemap-data.ts).
export const dynamic = "force-static";

export function GET() {
  const lastmod = new Date().toISOString();
  const body =
    `<?xml version="1.0" encoding="UTF-8"?>\n` +
    `<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
    getSitemapIds()
      .map(
        (id) =>
          `  <sitemap>\n    <loc>${SITE.url}/sitemap/${id}.xml</loc>\n    <lastmod>${lastmod}</lastmod>\n  </sitemap>`
      )
      .join("\n") +
    `\n</sitemapindex>\n`;

  return new Response(body, {
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600, s-maxage=3600",
    },
  });
}
