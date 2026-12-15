import { expect, it } from 'vitest'

it('reports a controlled test failure when the CI probe is enabled', () => {
    expect(import.meta.env.VITE_CI_SUMMARY_FAILURE_PROBE).not.toBe('true')
})
