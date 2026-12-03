import { appendFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

export const origin = 'https://www.dentvitalis.com';
const contacts = [
  ['/hr/kontakt', 'hr'],
  ['/contatti', 'it'],
  ['/en/contact', 'en'],
  ['/de/kontakt', 'de'],
  ['/si/stik-z-nami', 'sl'],
];
const validRevision = /^[a-zA-Z0-9._-]{1,120}$/;
const botPage =
  /<title>\s*(?:one moment|just a moment|attention required|access denied)|Checking your browser|ERR_BLOCKED_BY_CLIENT/i;
const xmlMime = /^(?:application|text)\/xml\b/i;
const jsonMime = /^application\/json\b/i;
const noStore = (response) =>
  /(?:^|,)\s*no-store\s*(?:,|$)/i.test(
    response.headers.get('cache-control') ?? '',
  );

class CheckError extends Error {
  constructor(message, status = 'PAD') {
    super(message);
    this.status = status;
  }
}

function ensure(condition, message) {
  if (!condition) throw new CheckError(message);
}

function parseJson(body) {
  try {
    return JSON.parse(body);
  } catch {
    throw new CheckError('Neispravan JSON.');
  }
}

export async function inspectSite({
  fetchPage = fetch,
  browserCheck,
  expectedRevision,
  paths = [],
  quick = false,
} = {}) {
  const started = new Date();
  const cookies = new Map();

  async function get(path, { session = false } = {}) {
    const headers = {
      'Cache-Control': 'no-cache',
      'User-Agent': 'DentVitalis Public Health Check',
    };
    if (path === '/form-tokens') headers.Accept = 'application/json';
    if (session && cookies.size) {
      headers.Cookie = [...cookies]
        .map(([key, value]) => `${key}=${value}`)
        .join('; ');
    }
    const response = await fetchPage(origin + path, {
      method: 'GET',
      redirect: 'manual',
      signal: AbortSignal.timeout(8000),
      headers,
    });
    const body = await response.text();
    if (
      botPage.test(body.slice(0, 1800)) ||
      [403, 429].includes(response.status)
    ) {
      throw new CheckError(
        'Zaštita ili ograničenje pristupa blokirali su provjeru.',
        'NEPOTVRĐENO',
      );
    }
    ensure(response.status === 200, `HTTP ${response.status} umjesto 200.`);
    if (session) {
      for (const header of response.headers.getSetCookie()) {
        const pair = header.split(';', 1)[0];
        const divider = pair.indexOf('=');
        if (divider > 0)
          cookies.set(pair.slice(0, divider), pair.slice(divider + 1));
      }
    }
    return { response, body, type: response.headers.get('content-type') ?? '' };
  }

  async function report(label, path, operation) {
    try {
      return { label, path, status: 'OK', detail: await operation() };
    } catch (error) {
      if (error instanceof CheckError) {
        return { label, path, status: error.status, detail: error.message };
      }
      return {
        label,
        path,
        status: 'PAD',
        detail: 'Provjera nije dovršena zbog mrežne ili izvršne greške.',
      };
    }
  }

  async function html(path) {
    const { type, body } = await get(path);
    ensure(
      /^text\/html\b/i.test(type) &&
        /DentVitalis/i.test(body) &&
        /<main\b/i.test(body),
      'Odgovor ne sadrži očekivanu stranicu DentVitalisa.',
    );
    return body;
  }

  let revision;
  const pending = [
    report('Naslovnica i HTTPS', '/', async () => {
      const body = await html('/');
      ensure(
        !/<meta\s+name="robots"\s+content="[^"]*noindex/i.test(body),
        'Naslovnica je označena kao noindex.',
      );
      return 'HTTP 200 i sadržaj DentVitalisa.';
    }),
    report('Tokeni obrasca i sesija', '/form-tokens, /gct', async () => {
      const result = await get('/form-tokens', { session: true });
      ensure(jsonMime.test(result.type), 'Odgovor tokena nije JSON.');
      ensure(noStore(result.response), 'Odgovor tokena nema no-store.');
      const tokens = parseJson(result.body);
      ensure(
        [tokens?.csrf, tokens?.gct].every(
          (value) => typeof value === 'string' && value.trim(),
        ),
        'Nedostaje CSRF ili GCT.',
      );
      const gct = await get('/gct', { session: true });
      const value = jsonMime.test(gct.type)
        ? parseJson(gct.body)
        : gct.body.trim();
      ensure(
        (typeof value === 'string' ? value : value?.gct) === tokens.gct,
        'GCT se ne podudara unutar iste sesije.',
      );
      return 'HTTP 200, oba polja prisutna, no-store i GCT u istoj sesiji.';
    }),
    report('PHP ruta obrasca prije slanja', '/send', async () => {
      const { response, body } = await get('/send');
      ensure(
        noStore(response) && !body.trim(),
        'GET /send ima neočekivan sadržaj ili nedostaje no-store.',
      );
      return 'HTTP 200 i no-store.';
    }),
  ];
  if (!quick)
    pending.push(
      report('Aktivna revizija', '/release-manifest.json', async () => {
        const { body, type } = await get('/release-manifest.json');
        ensure(jsonMime.test(type), 'Manifest nema JSON sadržaj.');
        const value = parseJson(body)?.revision;
        ensure(
          typeof value === 'string' && validRevision.test(value),
          'Manifest nema valjanu reviziju.',
        );
        revision = value;
        ensure(
          !expectedRevision || revision === expectedRevision,
          `Očekivana revizija ${expectedRevision}.`,
        );
        return revision;
      }),
      ...contacts.map(([path, lang]) =>
        report(`Kontakt i obrazac (${lang.toUpperCase()})`, path, async () => {
          const body = await html(path);
          ensure(
            new RegExp(`<html[^>]+lang="${lang}"`, 'i').test(body) &&
              /<form\b[^>]*\bdata-contact-form\b/i.test(body) &&
              /name="form_agreement"/i.test(body),
            'Nedostaje jezična stranica, obrazac ili polje privole.',
          );
          return 'Kontaktna stranica i obrazac prisutni.';
        }),
      ),
      report('Upute tražilicama', '/robots.txt', async () => {
        const { body, type } = await get('/robots.txt');
        ensure(
          /^text\/plain\b/i.test(type) &&
            /^sitemap:\s*https:\/\/www\.dentvitalis\.com\//im.test(body) &&
            !/^\s*disallow:\s*\/\s*$/im.test(body),
          'Nedostaje sitemap ili robots.txt blokira cijelu stranicu.',
        );
        return 'Sitemap je naveden, stranica nije u cijelosti blokirana.';
      }),
      report('Sitemap', '/sitemap-index.xml', async () => {
        const { body, type } = await get('/sitemap-index.xml');
        ensure(
          xmlMime.test(type) &&
            /<sitemapindex\b/i.test(body) &&
            /<loc>https:\/\/www\.dentvitalis\.com\//i.test(body),
          'Sitemap nije valjan XML s javnim adresama.',
        );
        return 'XML indeks s adresama DentVitalisa.';
      }),
      report('Hrvatski XML cjenik', '/cjenici/aktualni.xml', async () => {
        const { body, type } = await get('/cjenici/aktualni.xml');
        ensure(
          xmlMime.test(type) &&
            /<Cjenik[\s>]/.test(body) &&
            /<Usluga[\s>]/.test(body) &&
            /<bazna_cijena>[^<]+<\/bazna_cijena>/.test(body),
          'XML cjenik ili bazne cijene nedostaju.',
        );
        return 'XML cjenik s baznim cijenama.';
      }),
      ...[...new Set(paths)]
        .filter(
          (path) => !contacts.some(([known]) => known === path) && path !== '/',
        )
        .map((path) =>
          report('Stranica iz objave', path, async () => {
            await html(path);
            return 'HTTP 200 i očekivani sadržaj.';
          }),
        ),
    );
  const checks = await Promise.all(pending);

  if (!quick && browserCheck) {
    for (const [label, path, width, popup] of [
      ['Obrazac na desktopu', '/hr/kontakt', 1440, false],
      ['Kontaktni popup na mobitelu', '/hr', 390, true],
    ]) {
      checks.push(
        await report(label, path, async () => {
          const result = await browserCheck({ origin, path, width, popup });
          if (result === 'blocked')
            throw new CheckError(
              'Preglednik je zaustavljen na provjeri pristupa.',
              'NEPOTVRĐENO',
            );
          if (result === 'unavailable')
            throw new CheckError(
              'Preglednički test nije dostupan.',
              'NEPOTVRĐENO',
            );
          ensure(
            result === 'ok',
            'Obrazac nije prošao provjeru popunjavanja do slanja.',
          );
          return 'Unos, privola i gumb za slanje provjereni.';
        }),
      );
    }
  }

  const status = checks.some((result) => result.status === 'PAD')
    ? 'PAD'
    : checks.some((result) => result.status === 'NEPOTVRĐENO')
      ? 'NEPOTVRĐENO'
      : 'OK';
  return { status, revision, checks, started, quick };
}

export function formatReport(report, browser) {
  const localTime = new Intl.DateTimeFormat('hr-HR', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Europe/Zagreb',
  }).format(report.started);
  return [
    `DentVitalis${report.quick ? ' — brza provjera' : ''} — ${report.status}`,
    `Provjereno ${localTime} (Rijeka)`,
    ...(report.quick
      ? []
      : [`Aktivna revizija ${report.revision ?? 'nepotvrđena'}`]),
    '',
    ...report.checks.map(
      (item) =>
        `- ${item.status} | ${item.label} (${item.path}) — ${item.detail}`,
    ),
    '',
    ...(browser || report.quick
      ? []
      : ['Pregledničko popunjavanje obrasca nije pokrenuto.']),
    'Provjera staje prije slanja upita. Dostava u inbox i CRM nije dio ovog izvještaja.',
    '',
  ].join('\n');
}

async function main() {
  const { values } = parseArgs({
    options: {
      browser: { type: 'boolean' },
      quick: { type: 'boolean' },
      'expected-revision': { type: 'string' },
      path: { type: 'string', multiple: true },
      output: { type: 'string' },
    },
  });
  const expectedRevision = values['expected-revision'];
  const paths = values.path ?? [];
  if (
    (expectedRevision !== undefined && !validRevision.test(expectedRevision)) ||
    paths.some((path) => !/^\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]*$/.test(path))
  ) {
    console.error(
      'Koristi valjanu reviziju i javnu relativnu putanju bez parametara.',
    );
    process.exitCode = 2;
    return;
  }
  if (values.quick && (values.browser || expectedRevision || paths.length)) {
    console.error(
      'Za provjeru preglednika, revizije ili dodatnih stranica koristi puni pregled.',
    );
    process.exitCode = 2;
    return;
  }
  const browserCheck = values.browser
    ? (await import('./probe-live-contact.mjs')).probeLiveContact
    : undefined;
  const report = await inspectSite({
    browserCheck,
    expectedRevision,
    paths,
    quick: values.quick,
  });
  const text = formatReport(report, values.browser);
  console.log(text);
  if (values.output) await writeFile(values.output, text);
  if (process.env.GITHUB_STEP_SUMMARY)
    await appendFile(process.env.GITHUB_STEP_SUMMARY, text);
  if (process.env.GITHUB_OUTPUT)
    await appendFile(
      process.env.GITHUB_OUTPUT,
      `report=${Buffer.from(JSON.stringify(report)).toString('base64')}\n`,
    );
  if (report.status !== 'OK') process.exitCode = 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  await main();
