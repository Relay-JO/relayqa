// generateApiSchema.mjs: turns web/openapi.json into web/src/lib/apiSchema.ts. `npm run types` runs it after
// tools/openapi.py; src/test/apiSchema.test.ts imports `generateApiSchema` so the guard and the command share one
// definition of what the generated file holds.
import openapiTS, { astToString } from 'openapi-typescript'
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const HEADER = `/**
 * Generated from web/openapi.json by \`npm run types\` (web/generateApiSchema.mjs, which runs openapi-typescript).
 * Do not edit by hand: web/src/test/apiSchema.test.ts fails when this file differs from what the command writes.
 */

`

/**
 * Return the text of apiSchema.ts for an OpenAPI description given as JSON text.
 *
 * @param {string} openapiText the content of web/openapi.json
 * @returns {Promise<string>} the header and the types, with LF line endings
 */
export async function generateApiSchema(openapiText) {
  const ast = await openapiTS(JSON.parse(openapiText), { defaultNonNullable: false })
  return HEADER + astToString(ast).replaceAll('\r\n', '\n')
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const out = await generateApiSchema(readFileSync('openapi.json', 'utf-8'))
  writeFileSync('src/lib/apiSchema.ts', out, 'utf-8')
  console.log(`openapi.json → src/lib/apiSchema.ts (${out.split('\n').length} lines)`)
}
