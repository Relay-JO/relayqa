// The TypeScript lint for names and TSDoc, for the editor, which shows each rule as you write. No test runs it, so
// each rule is a warning, never an error: nothing blocks a merge on it. The review holds names and comments
// (.claude/rules/code-style.md).
import jsdoc from 'eslint-plugin-jsdoc'
import tseslint from 'typescript-eslint'

const MODULE_LEVEL = [
  'Program > FunctionDeclaration',
  'Program > ExportNamedDeclaration > FunctionDeclaration',
  'Program > ExportDefaultDeclaration > FunctionDeclaration',
  'Program > VariableDeclaration > VariableDeclarator > ArrowFunctionExpression',
  'Program > ExportNamedDeclaration > VariableDeclaration > VariableDeclarator > ArrowFunctionExpression',
  'Program > TSTypeAliasDeclaration',
  'Program > ExportNamedDeclaration > TSTypeAliasDeclaration',
  'Program > TSInterfaceDeclaration',
  'Program > ExportNamedDeclaration > TSInterfaceDeclaration',
]

export default tseslint.config({
  files: ['src/**/*.{ts,tsx}'],
  // apiSchema.ts is generated (`npm run types`); src/test/apiSchema.test.ts guards it instead
  ignores: ['src/**/*.test.{ts,tsx}', 'src/test/**', 'src/lib/apiSchema.ts'],
  languageOptions: { parser: tseslint.parser },
  plugins: { '@typescript-eslint': tseslint.plugin, jsdoc },
  rules: {
    '@typescript-eslint/naming-convention': [
      'warn',
      { selector: 'variable', format: ['camelCase', 'UPPER_CASE', 'PascalCase'] },
      { selector: 'function', format: ['camelCase', 'PascalCase'] },
      { selector: 'typeLike', format: ['PascalCase'] },
    ],
    'jsdoc/require-jsdoc': [
      'warn',
      { publicOnly: false, require: { FunctionDeclaration: false }, contexts: MODULE_LEVEL },
    ],
  },
})
