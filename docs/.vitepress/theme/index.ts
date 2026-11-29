// The docs site's theme: VitePress's default, drawn with the tool's own tokens and its wordmark.
import { defineComponent, h, watch } from "vue";
import { useData, withBase, type EnhanceAppContext } from "vitepress";
import DefaultTheme from "vitepress/theme";
// the tool's Arabic font, from the same package the tool bundles; a browser fetches it only for Arabic text
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-500.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-700.css";
import Wordmark from "./Wordmark.vue";
import "./style.css";

// the Arabic pages, read from their files, as the paths the site serves them at
const ARABIC_PAGES = new Set(Object.keys(import.meta.glob("../../ar/**/*.md"))
  .map((file) => file.replace("../../", "/").replace(/(index)?\.md$/, "")));

export default {
  extends: DefaultTheme,
  enhanceApp({ router }: EnhanceAppContext) {
    // the language switch keeps the page's path, and most English pages have no Arabic one: the Arabic home takes them
    router.onBeforeRouteChange = (to) => {
      const path = new URL(to, "http://site").pathname;
      if (!path.startsWith(withBase("/ar/"))) return;
      const page = path.slice(withBase("/").length - 1).replace(/(index)?(\.html)?$/, "");
      if (ARABIC_PAGES.has(page)) return;
      router.go(withBase("/ar/"));
      return false;
    };
  },
  Layout: defineComponent({
    setup() {
      const { isDark } = useData();
      // the tool's tokens follow `data-theme` on <html>; the site's switch sets VitePress's dark mode (the first paint is
      // set by the script in config.mts's `head`)
      if (typeof document !== "undefined") {
        watch(isDark, (dark) => { document.documentElement.dataset.theme = dark ? "dark" : "light"; }, { immediate: true });
      }
      return () => h(DefaultTheme.Layout, null, {
        "nav-bar-title-after": () => h(Wordmark),
        "home-hero-info-before": () => h("p", { class: "hero-wordmark" }, [h(Wordmark)]),
      });
    },
  }),
};
