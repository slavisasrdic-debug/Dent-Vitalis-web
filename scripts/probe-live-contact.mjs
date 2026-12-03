export async function probeLiveContact({ origin, path, width, popup }) {
  let browser;
  try {
    const { chromium } = await import('playwright');
    browser = await chromium.launch();
  } catch {
    return 'unavailable';
  }

  try {
    const page = await browser.newPage({
      viewport: { width, height: 900 },
      isMobile: popup,
      hasTouch: popup,
      reducedMotion: 'reduce',
      serviceWorkers: 'block',
    });
    let mutationAttempt = false;
    await page.route('**/*', (route) => {
      const request = route.request();
      if (new URL(request.url()).origin !== origin) return route.abort();
      if (!['GET', 'HEAD'].includes(request.method())) {
        mutationAttempt = true;
        return route.abort();
      }
      return route.continue();
    });

    const response = await page.goto(origin + path, {
      waitUntil: 'domcontentloaded',
      timeout: 12000,
    });
    if (
      [403, 429].includes(response?.status()) ||
      /One moment, please|Just a moment/i.test(await page.title())
    )
      return 'blocked';
    if (response?.status() !== 200 || page.url() !== origin + path)
      return 'failed';

    if (popup)
      await page
        .locator('.mobile-contact [data-contact-trigger]')
        .click({ timeout: 4500 });
    const form = page.locator(
      popup
        ? '[data-inquiry-dialog][open] [data-contact-form]'
        : 'section.contact [data-contact-form]',
    );
    await form.waitFor({ state: 'visible', timeout: 4500 });
    await form.locator('[name=name]').fill('Provjera obrasca');
    await form.locator('[name=email]').fill('provjera@example.invalid');
    await form.locator('[name=phone]').fill('+385 00 000 000');
    await form.locator('input[type=checkbox][name=form_agreement]').check();
    const ready = await form.evaluate((element) => element.checkValidity());
    const enabled = await form.locator('[data-submit]').isEnabled();
    return ready && enabled && !mutationAttempt ? 'ok' : 'failed';
  } catch {
    return 'failed';
  } finally {
    await browser.close();
  }
}
