import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage"] },
  js.configs.recommended,
  tseslint.configs.strict,
  reactHooks.configs.flat.recommended,
  {
    // Components are given what they need as props. Only main.tsx connects them to HTTP.
    files: ["src/quotes/*.tsx"],
    ignores: ["**/*.test.tsx"],
    rules: {
      "no-restricted-imports": [
        "error",
        { patterns: [{ group: ["**/httpGenerateQuote"], message: "Pass it in as a prop." }] },
      ],
      "no-restricted-globals": ["error", "fetch"],
    },
  },
);
