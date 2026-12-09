import { defineConfig } from "vite";
import vinext from "vinext";
import { cloudflare } from "@cloudflare/vite-plugin";
import { staticAssetsAdapter } from "@vinext/cloudflare/cache/static-assets-adapter";

// vinext: Next.js on Vite, run in workerd by the Cloudflare Vite plugin (reads cloudflare.config.ts).
// Every page is prerendered at build time and served read-only from Workers Static Assets: pages read
// content/recipes with fs, which the Worker has not got. No ISR: a new recipe needs a rebuild.
export default defineConfig({
  plugins: [
    vinext({
      cache: { cdn: staticAssetsAdapter() },
      prerender: { routes: "*" },
    }),
    cloudflare({
      viteEnvironment: {
        name: "rsc",
        childEnvironments: ["ssr"],
      },
    }),
  ],
});
