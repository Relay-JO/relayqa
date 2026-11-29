// @vitest-environment node
// apiSchema.test.ts: the web side of the guard on the wire shapes. The Python side,
// test_the_committed_openapi_matches_the_server, keeps web/openapi.json equal to the server's description; this one keeps
// src/lib/apiSchema.ts equal to what `npm run types` makes of it. Together: a server answer changes → the first fails
// until `npm run types`; the types file edited by hand → this one fails.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

const WEB = process.cwd()
const read = (file: string) => readFileSync(join(WEB, file), 'utf-8').replaceAll('\r\n', '\n')

describe('the generated types', () => {
  it('match the description: the committed types are what the generator makes of web/openapi.json', async () => {
    // a dynamic import: generateApiSchema.mjs is a script `npm run types` runs, so the type check does not resolve it
    const { generateApiSchema } = await import(pathToFileURL(join(WEB, 'generateApiSchema.mjs')).href)
    const description = read('openapi.json')
    // a description with no schemas would be matched by an empty types file, for the wrong reason
    expect(Object.keys(JSON.parse(description).components.schemas).length).toBeGreaterThan(30)
    expect(read('src/lib/apiSchema.ts')).toBe(await generateApiSchema(description))
  })
})
