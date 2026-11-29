import { describe, expect, it } from 'vitest'

import { linesOf, PLUGIN } from './ConnectAgent'

describe('linesOf', () => {
  const TOML = '[plugins."relayqa-mcp@relayjo-plugins".mcp_servers.qa-tools]\nenabled = false\n\n[mcp_servers.qa-tools]\n'
    + 'url = "https://qa.example.com/mcp"\nbearer_token_env_var = "RELAYQA_TOKEN"'

  it('writes Claude Code its token and the address, by setx on Windows', () => {
    expect(linesOf('claude', 'windows', 'rqa_x', 'https://qa.example.com'))
      .toEqual(['setx RELAYQA_TOKEN "rqa_x"\nsetx RELAYQA_URL "https://qa.example.com"'])
  })

  it('writes Claude Code its token and the address, by export on macOS and Linux', () => {
    expect(linesOf('claude', 'unix', 'rqa_x', 'https://qa.example.com'))
      .toEqual(['export RELAYQA_TOKEN="rqa_x"\nexport RELAYQA_URL="https://qa.example.com"'])
  })

  it("writes Codex its token, then config.toml with the address and no token, on Windows", () => {
    expect(linesOf('codex', 'windows', 'rqa_x', 'https://qa.example.com')).toEqual(['setx RELAYQA_TOKEN "rqa_x"', TOML])
  })

  it("writes Codex its token, then config.toml with the address and no token, on macOS and Linux", () => {
    expect(linesOf('codex', 'unix', 'rqa_x', 'https://qa.example.com')).toEqual(['export RELAYQA_TOKEN="rqa_x"', TOML])
  })
})

describe('PLUGIN', () => {
  it("reads the plugin's names from its own files", () => {
    expect(PLUGIN).toEqual({ id: 'relayqa-mcp@relayjo-plugins', server: 'qa-tools', tokenVar: 'RELAYQA_TOKEN', urlVar: 'RELAYQA_URL', path: '/mcp' })
  })
})
