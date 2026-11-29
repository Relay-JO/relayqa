// The docs site in Arabic: its menus and its theme's own words. It lives with the Arabic pages, so the frame
// (`docs/.vitepress/config.mts`) holds no Arabic.
import type { DefaultTheme, LocaleSpecificConfig } from "vitepress";
import product from "../../web/src/lib/product.json";

const repo = product.sourceCode;

/** A row of the side menu that opens a page written in English alone, and says so. */
const english = (text: string, link: string) => ({ text: `${text} (بالإنجليزية)`, link });

export const arabic: LocaleSpecificConfig<DefaultTheme.Config> & { label: string; link: string } = {
  label: "العربية",
  link: "/ar/",
  lang: "ar",
  dir: "rtl",
  description: "أداة لإدارة الفحوصات تستضيفها على خادمك، والوكيل البرمجي فيها زميل في الفريق.",
  themeConfig: {
    nav: [
      { text: "الدليل", link: "/ar/guide/quickstart" },
      english("المرجع", "/reference/mcp-tools"),
      { text: `v${product.version}`, link: `${repo}/releases` },
    ],
    sidebar: [
      {
        text: "الدليل",
        items: [
          { text: "الصفحة الرئيسية", link: "/ar/" },
          { text: "البدء السريع", link: "/ar/guide/quickstart" },
          { text: "الدرس التطبيقي", link: "/ar/guide/tutorial" },
          { text: "كيف تعمل الأداة", link: "/ar/guide/how-the-tool-works" },
          english("دليل الفاحص", "/guide/tester"),
          english("دليل مالك المشروع", "/guide/project-owner"),
          english("ربط وكيل", "/guide/agent"),
          english("التثبيت وأول مشروع", "/guide/install"),
          english("تشغيل الأداة", "/guide/run-the-tool"),
        ],
      },
      {
        text: "المرجع",
        items: [english("أدوات MCP", "/reference/mcp-tools"), english("REST", "/reference/rest")],
      },
    ],
    editLink: { pattern: `${repo}/edit/main/docs/:path`, text: "عدّل هذه الصفحة على GitHub" },
    docFooter: { prev: "السابق", next: "التالي" },
    outline: { label: "في هذه الصفحة" },
    sidebarMenuLabel: "القائمة",
    returnToTopLabel: "إلى الأعلى",
    langMenuLabel: "غيّر اللغة",
    darkModeSwitchLabel: "المظهر",
    lightModeSwitchTitle: "المظهر الفاتح",
    darkModeSwitchTitle: "المظهر الداكن",
    skipToContentLabel: "انتقل إلى المحتوى",
    notFound: {
      title: "الصفحة غير موجودة",
      quote: "",
      linkLabel: "إلى الصفحة الرئيسية",
      linkText: "إلى الصفحة الرئيسية",
    },
  },
};

/**
 * The page the build writes under `ar/` for a page written in English alone, where the language menu leads.
 *
 * @param english - the English page's address.
 * @param home - the Arabic home's address.
 */
export const englishOnly = (english: string, home: string) => `<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${product.first}${product.second}</title><link rel="canonical" href="${english}"><meta name="robots" content="noindex"></head>
<body style="font-family: system-ui, sans-serif; max-width: 40rem; margin: 4rem auto; padding: 0 1rem; line-height: 1.7">
<p>هذه الصفحة بالإنجليزية فقط.</p>
<p><a href="${english}">افتحها بالإنجليزية</a> · <a href="${home}">الصفحة الرئيسية بالعربية</a></p>
</body></html>
`;

/** The words of the site's search box in Arabic. */
export const arabicSearch: DefaultTheme.LocalSearchTranslations = {
  button: { buttonText: "بحث", buttonAriaLabel: "بحث" },
  modal: {
    displayDetails: "اعرض التفاصيل",
    resetButtonTitle: "امسح البحث",
    backButtonTitle: "أغلق البحث",
    noResultsText: "لا نتائج لـ",
    footer: { selectText: "للاختيار", navigateText: "للتنقل", closeText: "للإغلاق" },
  },
};
