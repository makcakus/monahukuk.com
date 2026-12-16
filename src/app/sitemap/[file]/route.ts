import { buildSitemap, getSitemapIds } from "@/lib/sitemap-data";
import { renderUrlset } from "@/lib/sitemap-xml";

// /sitemap/{id}.xml — tür ve dile göre bölünmüş sitemap parçaları.
// İndeks: /sitemap.xml (bkz. src/app/sitemap.xml/route.ts).
export const dynamicParams = false;

export function generateStaticParams() {
  return getSitemapIds().map((id) => ({ file: `${id}.xml` }));
}

export async function GET(
  _request: Request,
  ctx: { params: Promise<{ file: string }> }
) {
  const { file } = await ctx.params;
  const id = file.replace(/\.xml$/, "");
  if (!getSitemapIds().includes(id)) {
    return new Response("Not found", { status: 404 });
  }
  const entries = await buildSitemap(id);
  return new Response(renderUrlset(entries), {
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600, s-maxage=3600",
    },
  });
}
