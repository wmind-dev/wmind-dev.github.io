// Optional Cloudflare Pages advanced-mode worker. See README.md.
// ASSETS is the static Jekyll build. No external fetch or extra route list.
export default {
  async fetch(request, env) {
    const {origin, pathname} = new URL(request.url)
    if (!['GET', 'HEAD'].includes(request.method) ||
        !['/sitemap.xml', '/robots.txt'].includes(pathname)) return env.ASSETS.fetch(request)

    // A deployment's representation is not the transformed representation.
    // Read the full trusted asset (without Range, validators or credentials).
    const asset = await env.ASSETS.fetch(new Request(request.url))
    if (asset.status !== 200) return asset
    const body = await asset.text()
    const adapted = pathname === '/sitemap.xml'
      ? body.replace(/(<loc>)https?:\/\/[^/<]+(?=\/)/g, (_, tag) => tag + origin)
      : body.replace(/^(Sitemap:\s*)https?:\/\/[^/\s]+(?=\/)/gm, (_, prefix) => prefix + origin)

    return new Response(request.method === 'HEAD' ? null : adapted, {headers: {
      'Content-Type': pathname === '/sitemap.xml' ? 'application/xml; charset=utf-8' : 'text/plain; charset=utf-8',
      'Cache-Control': 'no-cache',
    }})
  },
}
