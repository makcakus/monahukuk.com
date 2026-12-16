import type { MetadataRoute } from "next";
import { routing } from "@/i18n/routing";
import { getAllArticles } from "@/lib/articles";
import { getAllGazettePosts, getLegalNewsLocaleSlugs } from "@/lib/hukuki-haberler";
import { PRACTICE_AREAS } from "@/lib/practice-areas";
import { SITE } from "@/lib/site";

/**
 * Sitemap tür ve dile göre bölünür; Search Console her sitemap için ayrı
 * "dizine eklenen / eklenmeyen" sayısı gösterdiğinden hangi dilde ve hangi
 * içerik türünde dizinlenme sorunu olduğu görünür hale gelir.
 *
 *   pages                       → sabit sayfalar + çalışma alanları (7 dil)
 *   news                        → hukuki haber bültenleri (7 dil)
 *   articles-{locale}-general   → genel/yabancılara dönük makaleler
 *   articles-{locale}-series    → kanun maddesi serileri (TTK, TCK, CMK, İK, HUAK, TBK…)
 *
 * /sitemap.xml bunların hepsini listeleyen sitemap indeksidir
 * (bkz. src/app/sitemap.xml/route.ts).
 */

type Entry = MetadataRoute.Sitemap[number];

const STATIC_PATHS: { path: string; changeFrequency: Entry["changeFrequency"]; priority: number }[] = [
  { path: "", changeFrequency: "weekly", priority: 1.0 },
  { path: "/about", changeFrequency: "monthly", priority: 0.8 },
  { path: "/practice-areas", changeFrequency: "monthly", priority: 0.9 },
  { path: "/remote-representation", changeFrequency: "monthly", priority: 0.8 },
  { path: "/team", changeFrequency: "monthly", priority: 0.6 },
  { path: "/articles", changeFrequency: "weekly", priority: 0.9 },
  { path: "/contact", changeFrequency: "yearly", priority: 0.7 },
  { path: "/privacy-policy", changeFrequency: "yearly", priority: 0.3 },
];

/** legal-news tüm 7 dilde yayınlanıyor (content/hukuki-haberler/{locale}/ mevcut). */
const LEGAL_NEWS_LOCALES = routing.locales;

/**
 * Kanun maddesi serisi: TR slug'ı "...-ttk-959", "...-tck-76" gibi biter.
 * Seri üyeliği TR slug'ından belirlenir ve translationKey ile diğer dillere
 * taşınır (yabancı dillerde slug İngilizcedir, kalıp taşımaz).
 */
const SERIES_SLUG = /-(ttk|tck|cmk|hmk|tbk|iik|huak|ik)-\d+/i;

export type SitemapKind = "general" | "series";

/** Verilen locale listesi için alternate languages objesi üretir. */
function altLanguages(p: string, locales: readonly string[] = routing.locales): Record<string, string> {
  const out: Record<string, string> = {};
  for (const l of locales) {
    out[l] = `${SITE.url}/${l}${p}`;
  }
  // x-default: TR (site'nin ana dili)
  out["x-default"] = `${SITE.url}/tr${p}`;
  return out;
}

// translationKey → { locale: slug } haritası ve seri üyeliği. Tüm sitemap
// parçaları aynı veriyi kullandığından build'de bir kez hesaplanır.
interface ArticleIndex {
  tkMap: Map<string, Record<string, string>>;
  tkDate: Map<string, Date>;
  seriesKeys: Set<string>;
  byLocale: Map<string, Awaited<ReturnType<typeof getAllArticles>>>;
}

let articleIndexPromise: Promise<ArticleIndex> | null = null;

function loadArticleIndex(): Promise<ArticleIndex> {
  if (!articleIndexPromise) {
    articleIndexPromise = (async () => {
      const tkMap = new Map<string, Record<string, string>>();
      const tkDate = new Map<string, Date>();
      const byLocale: ArticleIndex["byLocale"] = new Map();

      for (const locale of routing.locales) {
        const articles = await getAllArticles(locale);
        byLocale.set(locale, articles);
        for (const a of articles) {
          const tk = a.translationKey ?? a.slug;
          if (!tkMap.has(tk)) tkMap.set(tk, {});
          tkMap.get(tk)![locale] = a.slug;
          // En geç tarihi sakla (lastModified için)
          const d = new Date(a.date);
          if (!tkDate.has(tk) || d > tkDate.get(tk)!) tkDate.set(tk, d);
        }
      }

      const seriesKeys = new Set<string>();
      for (const [tk, slugs] of tkMap) {
        if (SERIES_SLUG.test(slugs["tr"] ?? tk)) seriesKeys.add(tk);
      }
      return { tkMap, tkDate, seriesKeys, byLocale };
    })();
  }
  return articleIndexPromise;
}

/** Tüm sitemap parçalarının id'leri (generateSitemaps ve indeks tarafından kullanılır). */
export function getSitemapIds(): string[] {
  const ids = ["pages", "news"];
  for (const locale of routing.locales) {
    ids.push(`articles-${locale}-general`, `articles-${locale}-series`);
  }
  return ids;
}

function pagesEntries(): MetadataRoute.Sitemap {
  const now = new Date();
  const entries: MetadataRoute.Sitemap = [];
  for (const locale of routing.locales) {
    for (const { path, changeFrequency, priority } of STATIC_PATHS) {
      entries.push({
        url: `${SITE.url}/${locale}${path}`,
        lastModified: now,
        changeFrequency,
        priority,
        alternates: { languages: altLanguages(path) },
      });
    }
    for (const area of PRACTICE_AREAS) {
      const p = `/practice-areas/${area.slug}`;
      entries.push({
        url: `${SITE.url}/${locale}${p}`,
        lastModified: now,
        changeFrequency: "monthly",
        priority: 0.85,
        alternates: { languages: altLanguages(p) },
      });
    }
  }
  return entries;
}

async function newsEntries(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const entries: MetadataRoute.Sitemap = [];
  for (const locale of LEGAL_NEWS_LOCALES) {
    // Liste sayfası
    entries.push({
      url: `${SITE.url}/${locale}/legal-news`,
      lastModified: now,
      changeFrequency: "weekly",
      priority: 0.8,
      alternates: { languages: altLanguages("/legal-news", LEGAL_NEWS_LOCALES) },
    });
    // Tekil haberler
    // Not: gazette slug konvansiyonu locale'e göre farklı (TR "-hukuki-haberler",
    // diğerleri "-legal-news"), bu yüzden alternate URL'leri post.slug'ı tüm
    // locale'lere kopyalayarak değil, her locale'in kendi gerçek slug'ını
    // bularak (getLegalNewsLocaleSlugs, date eşleştirmesi) oluşturuyoruz.
    const posts = await getAllGazettePosts(locale);
    for (const post of posts) {
      const localeSlugs = await getLegalNewsLocaleSlugs(locale, post.slug);
      const languages: Record<string, string> = {};
      for (const [loc, slug] of Object.entries(localeSlugs)) {
        languages[loc] = `${SITE.url}/${loc}/legal-news/${slug}`;
      }
      const xDefaultSlug = localeSlugs["en"] ?? localeSlugs["tr"];
      if (xDefaultSlug) {
        const xDefaultLocale = localeSlugs["en"] ? "en" : "tr";
        languages["x-default"] = `${SITE.url}/${xDefaultLocale}/legal-news/${xDefaultSlug}`;
      }

      entries.push({
        url: `${SITE.url}/${locale}/legal-news/${post.slug}`,
        lastModified: new Date(post.date),
        changeFrequency: "yearly",
        priority: 0.6,
        alternates: { languages },
      });
    }
  }
  return entries;
}

// Makaleler: translationKey ile doğru çapraz-dil URL'leri.
//
// TR makaleleri Türkçe slug kullanır (örn. aile-ikamet-izni-turk-vatandasi-es).
// EN/DE/RU/AR makaleleri İngilizce slug kullanır (family-residence-permit-...).
// translationKey her dil versiyonunda aynıdır ve EN slug'a eşittir. Bu
// nedenle her makale için alternate URL'leri locale'e özgü slug ile oluşturuyoruz.
async function articleEntries(locale: string, kind: SitemapKind): Promise<MetadataRoute.Sitemap> {
  const { tkMap, tkDate, seriesKeys, byLocale } = await loadArticleIndex();
  const entries: MetadataRoute.Sitemap = [];

  for (const a of byLocale.get(locale) ?? []) {
    const tk = a.translationKey ?? a.slug;
    const isSeries = seriesKeys.has(tk);
    if ((kind === "series") !== isSeries) continue;

    const slugsByLocale = tkMap.get(tk) ?? {};

    // Sadece gerçekten var olan dilleri alternate olarak yaz
    const languages: Record<string, string> = {};
    for (const [loc, slug] of Object.entries(slugsByLocale)) {
      languages[loc] = `${SITE.url}/${loc}/articles/${slug}`;
    }
    // x-default → EN versiyonu (varsa), yoksa TR
    const xDefaultSlug = slugsByLocale["en"] ?? slugsByLocale["tr"];
    if (xDefaultSlug) {
      const xDefaultLocale = slugsByLocale["en"] ? "en" : "tr";
      languages["x-default"] = `${SITE.url}/${xDefaultLocale}/articles/${xDefaultSlug}`;
    }

    entries.push({
      url: `${SITE.url}/${locale}/articles/${a.slug}`,
      lastModified: tkDate.get(tk) ?? new Date(a.date),
      changeFrequency: "yearly",
      priority: 0.7,
      alternates: { languages },
    });
  }
  return entries;
}

/** Bir sitemap parçasının girdileri; bilinmeyen id boş döner. */
export async function buildSitemap(id: string): Promise<MetadataRoute.Sitemap> {
  if (id === "pages") return pagesEntries();
  if (id === "news") return newsEntries();
  const m = id.match(/^articles-([a-z]{2})-(general|series)$/);
  if (m && (routing.locales as readonly string[]).includes(m[1])) {
    return articleEntries(m[1], m[2] as SitemapKind);
  }
  return [];
}
