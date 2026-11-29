import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    // /riders/<slug> est servi par rider.php (gabarit unique) et non par une route Next pré-rendue :
    // ces liens sont volontairement des <a>.
    rules: { "@next/next/no-html-link-for-pages": "off" },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    "public/**", // scripts statiques servis tels quels (ex. uci-iconic-tour.js)
  ]),
]);

export default eslintConfig;
