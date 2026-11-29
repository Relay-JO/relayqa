// thirdPartyNotices.mjs: writes the UI's third-party notices to the standard output: every package package-lock.json
// marks as not dev, with its license's name and the text of its license files. The Dockerfile's `web` stage runs it
// after `npm ci`, so the list is what the image's build holds and never drifts. No dependency: Node alone.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

// A file that carries a license or a notice, by the names packages use for it.
const LICENSE_FILE = /^(licen[sc]e|copying|notice)/i
const DIVIDER = `\n${'='.repeat(78)}\n`

/**
 * Return one package's notice: its name, version, license's name, and the full text of each license file.
 *
 * @param {string} path the package's folder in the lock, such as `node_modules/@scope/name`, relative to the folder the script runs in
 * @param {{ version: string, license?: string }} entry the package's row in the lock
 * @returns {string} the notice
 */
function notice(path, entry) {
  const name = path.slice(path.lastIndexOf('node_modules/') + 'node_modules/'.length)
  // a package that names no license in the lock may name it in its own package.json
  const named = entry.license ?? JSON.parse(readFileSync(join(path, 'package.json'), 'utf-8')).license
  const texts = readdirSync(path, { withFileTypes: true })
    .filter((file) => file.isFile() && LICENSE_FILE.test(file.name))
    .map((file) => file.name)
    .sort()
    .map((file) => readFileSync(join(path, file), 'utf-8').trim())
  const body = texts.length ? texts.join('\n\n') : 'no license file in the package'
  return `${name} ${entry.version}\nLicense: ${named ?? 'not named in the package'}\n\n${body}`
}

/**
 * Return the notices of every package of a lock that is not dev, sorted by name and divided by a line.
 *
 * @param {string} lockText the content of package-lock.json
 * @returns {string} the notices
 */
function notices(lockText) {
  const packages = Object.entries(JSON.parse(lockText).packages).filter(([path, entry]) => path && !entry.dev)
  return packages.map(([path, entry]) => notice(path, entry)).sort().join(DIVIDER) + '\n'
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  process.stdout.write(notices(readFileSync('package-lock.json', 'utf-8')))
}
