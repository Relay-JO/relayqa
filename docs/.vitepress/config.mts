// The docs site's frame: its menu, its search and its links. The site's and the repo's addresses, the name, the one line
// and the tool version come from the product's one source, `web/src/lib/product.json`; no address is written here.
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import postcssRtlcss from "postcss-rtlcss";
import { defineConfig } from "vitepress";
import product from "../../web/src/lib/product.json";
import { arabic, arabicSearch, englishOnly } from "../ar/config.mts";

const name = product.first + product.second;
const repo = product.sourceCode;

export default defineConfig({
  title: name,
  description: product.description,
  // the path the site is served under, from its address (GitHub Pages serves a project's site under the repo's name)
  base: new URL(product.docs).pathname,
  // the contributors' docs and the data file are read on GitHub; a part is a page's piece, and the diagrams' source is
  // cut into images by `npm run screenshots`
  srcExclude: ["adr/**", "design-system.md", "server-map.md", "parts/**", "diagrams/**"],
  cleanUrls: true,
  lastUpdated: false,
  // English at the root, and Arabic, right to left, under `ar/` (`docs/ar/config.mts`)
  locales: { root: { label: "English", lang: "en" }, ar: arabic },
  // the theme's styles are written left to right: this writes each side's rules under its direction, as VitePress's
  // guide to right-to-left sites asks
  vite: {
    css: {
      postcss: {
        plugins: [postcssRtlcss({ ltrPrefix: ':where([dir="ltr"])', rtlPrefix: ':where([dir="rtl"])' })],
      },
    },
  },
  // the tool's tokens follow `data-theme`: set it from VitePress's dark mode before the first paint
  head: [
    ["script", {}, "document.documentElement.dataset.theme = document.documentElement.classList.contains('dark') ? 'dark' : 'light'"],
    // the card a shared link shows, drawn by `npm run screenshots`; an address in full, as the card's readers need
    ["meta", { property: "og:image", content: new URL("social-preview.png", product.docs).href }],
    ["meta", { name: "twitter:card", content: "summary_large_image" }],
  ],
  // The language menu opens a page's own address under `ar/`; a page written in English alone has none there, so the
  // build writes one that links the English page and the Arabic home.
  buildEnd(site) {
    for (const page of site.pages) {
      if (page.startsWith("ar/") || site.pages.includes(`ar/${page}`)) continue;
      const route = page.replace(/\.md$/, "");
      const file = path.join(site.outDir, "ar", `${route}.html`);
      mkdirSync(path.dirname(file), { recursive: true });
      writeFileSync(file, englishOnly(`${site.site.base}${route}`, `${site.site.base}ar/`));
    }
  },
  markdown: {
    config(md) {
      // A page links a file outside `docs/` relatively, as on GitHub (`../../plugin/README.md`); on the site that link
      // opens the file on GitHub, at the repo `sourceCode` names.
      md.core.ruler.push("outside-docs", (state) => {
        const page = path.posix.dirname(state.env.relativePath as string);
        for (const token of state.tokens.flatMap((block) => block.children ?? [])) {
          const href = token.type === "link_open" ? token.attrGet("href") : null;
          if (!href || /^([a-z]+:|#|\/)/i.test(href)) continue;
          const target = path.posix.normalize(path.posix.join("docs", page, href));
          if (!target.startsWith("docs/")) token.attrSet("href", `${repo}/blob/main/${target}`);
        }
      });
    },
  },
  themeConfig: {
    // the theme draws the wordmark in its place
    siteTitle: false,
    nav: [
      { text: "Guide", link: "/guide/quickstart" },
      { text: "Reference", link: "/reference/mcp-tools" },
      { text: `v${product.version}`, link: `${repo}/releases` },
    ],
    sidebar: [
      {
        text: "Guide",
        items: [
          { text: "Quickstart", link: "/guide/quickstart" },
          { text: "Tutorial", link: "/guide/tutorial" },
          { text: "How the tool works", link: "/guide/how-the-tool-works" },
          { text: "The tester's guide", link: "/guide/tester" },
          { text: "The project owner's guide", link: "/guide/project-owner" },
          { text: "Connect an agent", link: "/guide/agent" },
          { text: "Install and the first project", link: "/guide/install" },
          { text: "Run the tool", link: "/guide/run-the-tool" },
        ],
      },
      {
        text: "Reference",
        items: [
          { text: "The MCP tools", link: "/reference/mcp-tools" },
          { text: "REST", link: "/reference/rest" },
        ],
      },
    ],
    search: { provider: "local", options: { locales: { ar: { translations: arabicSearch } } } },
    socialLinks: [{ icon: "github", link: repo }],
    editLink: { pattern: `${repo}/edit/main/docs/:path`, text: "Edit this page on GitHub" },
  },
});
