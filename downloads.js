// “Latest” belongs to Web. Match each distribution independently, never use
// a repository-wide version, and do not trust arbitrary URLs from the API.
const releases = 'https://github.com/wmind-dev/wmind/releases'
const api = 'https://api.github.com/repos/wmind-dev/wmind/releases?per_page=20'
const stable = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/

function findRelease(list, prefix, current, filenames) {
  let best
  for (const item of list) {
    if (item?.draft !== false || item.prerelease !== false || typeof item.tag_name !== 'string'
      || !item.tag_name.startsWith(prefix) || !Array.isArray(item.assets)) continue
    const version = item.tag_name.slice(prefix.length)
    if (!stable.test(version) || !version.split('.').map(Number).every(Number.isSafeInteger)
      || version.localeCompare(best?.version ?? current, 'en', { numeric: true }) <= 0) continue
    const files = filenames(version)
    const urls = files.map(file => `${releases}/download/${item.tag_name}/${file}`)
    if (files.every((file, i) => item.assets.some(asset =>
      asset?.name === file && asset.state === 'uploaded' && Number.isSafeInteger(asset.size)
      && asset.size > 0 && asset.browser_download_url === urls[i]
    ))) best = { version, urls, href: `${releases}/tag/${item.tag_name}` }
  }
  return best
}

async function refreshDownloads() {
  const response = await fetch(api, {
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    signal: AbortSignal.timeout(5500)
  })
  if (!response.ok) return

  const list = await response.json()
  if (!Array.isArray(list)) return
  const label = document.querySelector('#release')
  const links = Array.from(document.querySelectorAll('.platforms a'))
  const current = label.href.split('desktop-v').at(-1)
  const desktop = findRelease(list, 'desktop-v', current, version =>
    links.map(link => link.href.split('/').at(-1).replace(current, version))
  )
  if (desktop) {
    links.forEach((link, i) => { link.href = desktop.urls[i] })
    label.href = desktop.href
    label.textContent = label.textContent.replace(current, desktop.version)
  }

  // Keep the verified static mobile baseline when the API is unavailable or
  // omits this release; only switch to a newer complete official mobile release.
  const mobileDownloads = document.querySelector('#android-downloads')
  const currentMobile = mobileDownloads.dataset.mobileVersion
  if (!stable.test(currentMobile)) return
  const mobile = findRelease(list, 'mobile-v', currentMobile, version => [
    ...['release', 'arm64-v8a', 'armeabi-v7a'].map(abi => `Wmind-${version}-android-${abi}.apk`),
    'SHA256SUMS'
  ])
  const zh = document.documentElement.lang.startsWith('zh')
  const status = document.querySelector('#android-status')
  if (!mobile) return
  const names = [zh ? '下载通用 APK' : 'Universal APK', 'ARM64', 'ARMv7', 'SHA256SUMS', 'Android v' + mobile.version]
  const anchors = [...mobile.urls, mobile.href].map((url, i) => {
    const anchor = document.createElement('a')
    anchor.href = url
    const id = ['android-apk', 'android-arm64', 'android-armv7'][i]
    if (id) anchor.id = id
    anchor.textContent = names[i]
    return anchor
  })
  mobileDownloads.replaceChildren(...anchors)
  mobileDownloads.dataset.mobileVersion = mobile.version
  status.textContent = zh ? '安装前请用同版 SHA256SUMS 核对文件。' : 'Verify your download against SHA256SUMS from the same release.'
}

if (location.protocol === 'https:') {
  refreshDownloads().catch(() => { /* Offline, unsupported browser or API rate limit: use HTML. */ })
}
