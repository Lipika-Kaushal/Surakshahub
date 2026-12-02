import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "node_modules"] },
  {
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    files: ["**/*.{ts,tsx}"],
    languageOptions: { ecmaVersion: 2022, globals: globals.browser },
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "no-restricted-properties": "off",
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "dangerouslySetInnerHTML is forbidden (docs/security-guidelines.md).",
        },
        {
          selector: "MemberExpression[object.name='localStorage']",
          message: "Do not store data in localStorage (frontend/skill.md → Auth).",
        },
      ],
      "no-restricted-globals": [
        "error",
        { name: "fetch", message: "Use api() from src/shared/api/client.ts." },
      ],
    },
  },
  {
    files: ["src/shared/api/client.ts"],
    rules: { "no-restricted-globals": "off" },
  },
  {
    files: ["src/client/**"],
    rules: {
      "no-restricted-imports": ["error", { patterns: ["**/admin/**"] }],
    },
  },
  {
    files: ["src/admin/**"],
    rules: {
      "no-restricted-imports": ["error", { patterns: ["**/client/**"] }],
    },
  },
);
