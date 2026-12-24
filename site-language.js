(() => {
  'use strict'
  const key = 'wmind.siteLanguage'
  const zhEntry = document.currentScript.dataset.autoZh

  // Only neutral URLs negotiate. Links to /en/ and /zh/ always win.
  if (zhEntry) {
    let preferred
    try { preferred = localStorage.getItem(key) } catch { /* storage is optional */ }
    if (preferred !== 'en' && preferred !== 'zh') {
      const languages = navigator.languages?.length ? navigator.languages : [navigator.language]
      preferred = languages.map(tag => (tag || '').split('-')[0].toLowerCase())
        .find(lang => lang === 'en' || lang === 'zh') || 'en'
    }
    if (preferred === 'zh') {
      const to = new URL(zhEntry, location.href)
      to.search = location.search
      to.hash = location.hash
      location.replace(to.href)
      return
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    const link = document.querySelector('a.language[hreflang]')
    if (!link) return
    const translated = new URL(link.href)
    const syncLink = () => {
      translated.search = location.search
      translated.hash = location.hash
      link.href = translated.href
    }
    syncLink()
    window.addEventListener('hashchange', syncLink)
    link.addEventListener('click', event => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey ||
          event.ctrlKey || event.altKey || event.shiftKey) return
      const language = link.hreflang === 'zh-CN' ? 'zh' : 'en'
      try { localStorage.setItem(key, language) } catch { /* explicit URL still works */ }
    })
  })
})()
