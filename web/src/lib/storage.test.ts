// storage.test.ts: the browser's storage is reached through storage.ts alone, and a blocked storage never breaks a read
// or a save
import { readSaved, save } from './storage'

const code = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/test/**', '!/src/lib/storage.ts'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

afterEach(() => { vi.restoreAllMocks(); localStorage.clear() })

describe('storage', () => {
  it('no file but storage.ts touches localStorage', () => {
    expect(Object.keys(code)).toContain('/src/lib/theme.ts')
    expect(Object.entries(code).filter(([, text]) => text.includes('localStorage')).map(([path]) => path)).toEqual([])
  })

  it('a value is kept under relayqa.<name> and read back by its name', () => {
    save('theme', 'dark')
    expect(localStorage.getItem('relayqa.theme')).toBe('dark')
    expect(readSaved('theme')).toBe('dark')
  })

  it('no file but storage.ts writes the prefix of the keys', () => {
    expect(Object.entries(code).filter(([, text]) => text.includes('relayqa.')).map(([path]) => path)).toEqual([])
  })

  it('a blocked storage reads as nothing saved and saves nothing, without throwing', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError') })
    expect(readSaved('theme')).toBeNull()
    expect(() => save('theme', 'light')).not.toThrow()
  })
})
