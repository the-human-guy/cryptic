// Boots the app: the JSX sources in ./js are transpiled on the fly by the service worker,
// so ./js/main.js may only be loaded once this page is controlled by the service worker.
;(function () {
  const root = document.getElementById('root')
  const mainSrc = document.currentScript.dataset.main

  function onError(err) {
    console.error('Error starting Cryptic:', err)
    root.innerText = 'Error starting Cryptic: ' + String(err)
  }

  function loadMain() {
    const script = document.createElement('script')
    script.type = 'module'
    script.src = mainSrc
    script.onerror = () => onError('failed to load ' + mainSrc)
    document.body.appendChild(script)
  }

  function waitForController(sw) {
    return new Promise((resolve) => {
      if (sw.controller) return resolve()
      sw.addEventListener('controllerchange', () => resolve(), { once: true })
    })
  }

  async function boot() {
    if (!('serviceWorker' in navigator)) {
      throw new Error('Browser does not support service workers :-(')
    }
    const sw = navigator.serviceWorker
    const reg = await sw.register('./service-worker.js', { scope: './' })
    // use `await window.serviceWorkerRegistration.unregister()` to unregister the service worker
    window.serviceWorkerRegistration = reg

    const hadController = !!sw.controller
    if (!hadController) {
      const ready = await sw.ready
      // e.g. after a hard reload the page bypasses the active service worker: ask it to claim us
      if (!sw.controller) ready.active?.postMessage('claim')
    } else if (reg.installing || reg.waiting) {
      // a new service worker version is on its way: wait for it, don't run the app on the old one
      // (if the update fails to install, carry on with the current one after a timeout)
      await Promise.race([
        new Promise((resolve) =>
          sw.addEventListener('controllerchange', resolve, { once: true }),
        ),
        new Promise((resolve) => setTimeout(resolve, 10000)),
      ])
    }
    await waitForController(sw)

    // if the service worker gets updated while the app is open, reload to run with the new one
    sw.addEventListener('controllerchange', () => window.location.reload(), {
      once: true,
    })

    loadMain()
  }

  boot().catch(onError)
})()
