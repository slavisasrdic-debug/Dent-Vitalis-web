import { readFile } from 'node:fs/promises';

const {
  RESEND_API_KEY: apiKey,
  MONITOR_MAIL_FROM: from,
  MONITOR_MAIL_TO: to,
} = process.env;
const missing = [
  ['RESEND_API_KEY', apiKey],
  ['MONITOR_MAIL_FROM', from],
  ['MONITOR_MAIL_TO', to],
]
  .filter(([, value]) => !value?.trim())
  .map(([name]) => name);
if (missing.length) {
  console.error(`Dostava nije konfigurirana. Nedostaje ${missing.join(', ')}.`);
  process.exit(2);
}
if (!/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(to.trim())) {
  console.error('MONITOR_MAIL_TO mora sadržavati samo jednu adresu.');
  process.exit(2);
}

let text;
try {
  text = await readFile(process.argv[2], 'utf8');
} catch {
  text =
    'DentVitalis — NEPOTVRĐENO\nDnevna provjera nije proizvela izvještaj. Provjeri zapis GitHub Actionsa.';
}

try {
  const response = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    redirect: 'error',
    signal: AbortSignal.timeout(10000),
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
      'User-Agent': 'DentVitalis Report',
    },
    body: JSON.stringify({
      from,
      to: [to.trim()],
      subject: text.split('\n', 1)[0],
      text,
    }),
  });
  if (!response.ok) {
    console.error(
      `Usluga za slanje nije prihvatila izvještaj (HTTP ${response.status}).`,
    );
    process.exitCode = 1;
  } else {
    console.log('Usluga za slanje prihvatila je izvještaj.');
  }
} catch {
  console.error('Veza s uslugom za slanje izvještaja nije uspjela.');
  process.exitCode = 1;
}
