import test from 'node:test'
import assert from 'node:assert/strict'
import worker from '../_optional/cloudflare-pages-worker.mjs'

const xml = '<urlset><url><loc>https://primary.example/en/</loc></url><url><loc>https://primary.example/zh/guide.html</loc></url></urlset>'
for (const host of ['first.example', 'second.example:8443']) {
  test('request origin for XML and robots: ' + host, async () => {
    const assets = { fetch: async req => new Response(req.url.endsWith('.xml') ? xml : 'User-agent: *\nSitemap: https://primary.example/sitemap.xml\n') }
    for (const path of ['/sitemap.xml', '/robots.txt']) {
      const request = new Request('https://' + host + path, {headers: {'X-Forwarded-Host': 'untrusted.example'}})
      const r = await worker.fetch(request, {ASSETS: assets})
      assert.equal(r.status, 200)
      const text = await r.text()
      assert.ok(!text.includes('primary.example') && !text.includes('untrusted.example'))
      assert.ok(text.includes('https://' + host + (path === '/robots.txt' ? '/sitemap.xml' : '/zh/guide.html')))
      assert.equal(await (await worker.fetch(new Request(request, {method:'HEAD'}), {ASSETS:assets})).text(), '')
    }
  })
}
test('leave all other assets and failures untouched', async () => {
  const unchanged = new Response('original')
  assert.equal(await worker.fetch(new Request('https://host.example/guide.html'), {ASSETS: {fetch: async () => unchanged}}), unchanged)
  const missing = new Response('missing', {status:404})
  assert.equal(await worker.fetch(new Request('https://host.example/sitemap.xml'), {ASSETS:{fetch:async () => missing}}), missing)
})
