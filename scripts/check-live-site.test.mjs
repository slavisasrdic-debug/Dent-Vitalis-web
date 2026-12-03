import assert from 'node:assert/strict';
import test from 'node:test';
import { formatReport, inspectSite, origin } from './check-live-site.mjs';

const revision = 'test-revision';
const csrf = 'secret-csrf-example';
const gct = 'secret-gct-example';
const session = 'secret-session-example';

function fixture(overrides = {}) {
  const calls = [];
  const languages = new Map([
    ['/hr/kontakt', 'hr'],
    ['/contatti', 'it'],
    ['/en/contact', 'en'],
    ['/de/kontakt', 'de'],
    ['/si/stik-z-nami', 'sl'],
  ]);
  const fetchPage = async (url, options) => {
    const { pathname: path, origin: host } = new URL(url);
    assert.equal(host, origin);
    assert.equal(options.method, 'GET');
    assert.equal(options.redirect, 'manual');
    calls.push({ path, cookie: options.headers.Cookie });
    if (overrides[path]) return overrides[path]();
    const response = (body, contentType, extra = {}) =>
      new Response(body, {
        headers: { 'Content-Type': contentType, ...extra },
      });
    if (path === '/form-tokens') {
      return response(JSON.stringify({ csrf, gct }), 'application/json', {
        'Cache-Control': 'private, no-store, max-age=0',
        'Set-Cookie': 'session=' + session + '; Secure; HttpOnly; Path=/',
      });
    }
    if (path === '/gct') return response(gct, 'text/plain');
    if (path === '/release-manifest.json')
      return response(JSON.stringify({ revision }), 'application/json');
    if (path === '/send')
      return response('', 'text/html', { 'Cache-Control': 'no-store' });
    if (path === '/robots.txt')
      return response(
        'User-agent: *\nAllow: /\nSitemap: ' + origin + '/sitemap-index.xml',
        'text/plain',
      );
    if (path === '/sitemap-index.xml')
      return response(
        '<sitemapindex><sitemap><loc>' +
          origin +
          '/sitemap-0.xml</loc></sitemap></sitemapindex>',
        'application/xml',
      );
    if (path === '/cjenici/aktualni.xml')
      return response(
        '<Cjenik><Usluga><bazna_cijena>1</bazna_cijena></Usluga></Cjenik>',
        'application/xml',
      );
    return response(
      `<html lang="${languages.get(path) ?? 'it'}"><main>DentVitalis<form data-contact-form><input name="form_agreement"></form></main></html>`,
      'text/html',
    );
  };
  return { fetchPage, calls };
}

test('live inspection uses one site and only GET, and keeps token values out of the report', async () => {
  const { fetchPage, calls } = fixture();
  const report = await inspectSite({
    fetchPage,
    expectedRevision: revision,
    paths: ['/hr/cjenik', '/hr/cjenik'],
  });
  assert.equal(report.status, 'OK');
  assert.equal(
    calls.find((call) => call.path === '/gct').cookie,
    'session=' + session,
  );
  assert(
    calls.filter((call) => call.path !== '/gct').every((call) => !call.cookie),
  );
  assert.equal(calls.filter((call) => call.path === '/hr/cjenik').length, 1);
  const output = formatReport(report, false);
  for (const value of [csrf, gct, session]) assert(!output.includes(value));
});

test('the reported incident fails despite a working homepage when form-tokens returns 404', async () => {
  const { fetchPage } = fixture({
    '/form-tokens': () => new Response('', { status: 404 }),
  });
  const result = await inspectSite({ fetchPage });
  assert.equal(result.checks.find((check) => check.path === '/').status, 'OK');
  assert.equal(
    result.checks.find((check) => check.path.startsWith('/form-tokens')).status,
    'PAD',
  );
  assert.equal(result.status, 'PAD');
});

test('quick inspection checks only the homepage and PHP form routes', async () => {
  const { fetchPage, calls } = fixture();
  const result = await inspectSite({ fetchPage, quick: true });
  assert.equal(result.status, 'OK');
  assert.deepEqual(calls.map(({ path }) => path).sort(), [
    '/',
    '/form-tokens',
    '/gct',
    '/send',
  ]);
  assert.match(formatReport(result, false), /brza provjera — OK/);
  const blocked = fixture({
    '/form-tokens': () => new Response('', { status: 404 }),
  });
  const failure = await inspectSite({
    fetchPage: blocked.fetchPage,
    quick: true,
  });
  assert.equal(failure.checks.find((check) => check.path === '/').status, 'OK');
  assert.equal(failure.status, 'PAD');
  assert.match(formatReport(failure, false), /HTTP 404/);
});

test('a 200 bot challenge produces an unconfirmed result, not a healthy check', async () => {
  const { fetchPage } = fixture({
    '/form-tokens': () => new Response('<title>One moment, please...</title>'),
  });
  assert.equal((await inspectSite({ fetchPage })).status, 'NEPOTVRĐENO');
});

test('token caching, session mismatch and a wrong deployed revision fail independently', async () => {
  let { fetchPage } = fixture({
    '/form-tokens': () =>
      new Response(JSON.stringify({ csrf, gct }), {
        headers: {
          'Content-Type': 'application/json',
          'Cache-Control': 'public',
        },
      }),
  });
  assert.match(
    (await inspectSite({ fetchPage })).checks.find((check) =>
      check.path.startsWith('/form-tokens'),
    ).detail,
    /no-store/,
  );
  ({ fetchPage } = fixture({
    '/gct': () => new Response('different secret string'),
  }));
  const result = await inspectSite({
    fetchPage,
    expectedRevision: 'different-revision',
  });
  assert.equal(
    result.checks.find((check) => check.path.startsWith('/form-tokens')).status,
    'PAD',
  );
  assert.equal(
    result.checks.find((check) => check.path === '/release-manifest.json')
      .status,
    'PAD',
  );
  assert(!formatReport(result, false).includes('different secret string'));
});

test('an unavailable browser does not mark the full report healthy', async () => {
  const { fetchPage } = fixture();
  const result = await inspectSite({
    fetchPage,
    browserCheck: async () => 'unavailable',
  });
  assert.equal(result.status, 'NEPOTVRĐENO');
});
