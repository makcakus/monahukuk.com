import type { CSSProperties } from "react";
import Image from "next/image";
import { setRequestLocale, getTranslations } from "next-intl/server";
import { PageHero } from "@/components/PageHero";
import { BrandText } from "@/components/Wordmark";
import { Link } from "@/i18n/navigation";
import { ArrowRight } from "lucide-react";
import { pageMetadata } from "@/lib/seo";
import { TEAM, pick } from "@/lib/team";
import { authorSlug } from "@/lib/author";
import { JsonLd } from "@/components/JsonLd";
import { personSchema } from "@/lib/schema";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "about" });
  return pageMetadata({
    locale,
    path: "/about",
    title: t("title"),
    description: t("lead"),
  });
}

export default async function AboutPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("about");
  const tCta = await getTranslations("cta");
  const tTeam = await getTranslations("team");

  const founder = TEAM[0]; // Av. Mustafa AKÇAKUŞ
  const founderSlug = authorSlug(founder.name);

  return (
    <>
      <PageHero title={<BrandText text={t("title")} />} lead={t("lead")} />

      {/* Body / Intro */}
      <section className="mx-auto max-w-3xl px-6 py-16">
        <div className="sd prose-legal">
          {t("body").split("\n\n").map((para, i) => (
            <p key={i}>{para}</p>
          ))}
        </div>
      </section>

      {/* Founder / Author profile — E-E-A-T */}
      <section
        id={founderSlug}
        className="border-t border-cream-200 scroll-mt-24"
      >
        <div className="mx-auto max-w-5xl px-6 py-20 grid gap-10 md:grid-cols-3 items-start">
          <div className="sd sd-settle md:col-span-1">
            <div className="relative aspect-square overflow-hidden rounded-sm bg-cream-100">
              <Image
                src="/team/mustafa-akcakus-hd.jpeg"
                alt={founder.name}
                fill
                sizes="(max-width: 768px) 100vw, 33vw"
                quality={90}
                className="object-cover"
                priority={false}
              />
            </div>
          </div>
          <div className="sd sd-soft md:col-span-2">
            <p className="text-xs uppercase tracking-[0.18em] text-gold-700 mb-3">
              {t("founderTitle")}
            </p>
            <h2 className="font-display text-2xl md:text-3xl text-navy-900 leading-tight">
              {founder.name}
            </h2>
            <span className="gold-divider sd-draw mt-5" />
            <p className="mt-5 text-sm text-ink-mute italic max-w-xl">
              {t("founderLead")}
            </p>
            <p className="mt-5 text-ink-soft leading-relaxed">
              {pick(founder.bio, locale)}
            </p>

            <dl className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-4 text-sm">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-ink-mute">
                  {tTeam("labelEducation")}
                </dt>
                <dd className="mt-0.5 text-ink-soft">{founder.education}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-ink-mute">
                  {tTeam("labelBar")}
                </dt>
                <dd className="mt-0.5 text-ink-soft">{founder.bar}</dd>
              </div>
            </dl>

            <Link
              href="/team"
              className="mt-6 inline-flex items-center gap-1 text-sm font-medium text-navy-900 hover:text-gold-700 transition-colors"
            >
              {t("founderViewProfile")}
              <ArrowRight size={14} className="rtl:rotate-180" />
            </Link>
          </div>
        </div>

        {/* Person JSON-LD for E-E-A-T */}
        <JsonLd data={personSchema(founder, locale)} />
      </section>

      {/* CTA */}
      <section className="border-t border-cream-200">
        <div className="mx-auto max-w-6xl px-6 py-20 grid gap-8 md:grid-cols-12 items-center">
          <div className="sd md:col-span-8">
            <h2 className="font-display text-3xl md:text-4xl text-navy-900">
              {t("ctaTitle")}
            </h2>
            <p className="mt-4 text-ink-soft text-lg max-w-2xl">
              {t("ctaBody")}
            </p>
          </div>
          <div className="sd sd-soft md:col-span-4 md:text-end" style={{ "--sd-step": "6%" } as CSSProperties}>
            <Link
              href="/contact"
              className="inline-flex items-center justify-center gap-2 rounded-sm bg-gold-400 px-6 text-sm font-medium text-navy-950 hover:bg-gold-500 transition-colors whitespace-nowrap w-full sm:w-auto h-[48px] flex-shrink-0"
            >
              <span className="block text-center">{tCta("consult")}</span>
              <ArrowRight size={16} className="shrink-0 rtl:rotate-180" />
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
