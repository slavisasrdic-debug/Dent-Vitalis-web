const {
  MONITOR_MAILBOX: mailbox,
  MONITOR_ENTRA_TENANT_ID: tenantId,
  MONITOR_ENTRA_CLIENT_ID: clientId,
  ACTIONS_ID_TOKEN_REQUEST_URL: oidcUrl,
  ACTIONS_ID_TOKEN_REQUEST_TOKEN: oidcToken,
  REPORT_BASE64: encodedReport,
} = process.env;

const guid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
if (
  !guid.test(tenantId ?? '') ||
  !guid.test(clientId ?? '') ||
  !/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(mailbox ?? '') ||
  !oidcUrl ||
  !oidcToken
) {
  console.error(
    'Dostava nije konfigurirana. Provjeri Microsoft 365 aplikaciju i sandučić.',
  );
  process.exit(2);
}

class DeliveryError extends Error {}

async function request(url, options, step) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      redirect: 'error',
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new DeliveryError(`${step} — veza nije uspjela.`);
  }
  if (!response.ok)
    throw new DeliveryError(`${step} — HTTP ${response.status}.`);
  return response;
}

try {
  const credentialUrl = new URL(oidcUrl);
  credentialUrl.searchParams.set('audience', 'api://AzureADTokenExchange');
  const role = await request(
    credentialUrl,
    { headers: { Authorization: `Bearer ${oidcToken}` } },
    'Identitet GitHub Actionsa',
  );
  const { value: assertion } = await role.json();
  if (typeof assertion !== 'string' || !assertion)
    throw new DeliveryError('GitHub nije izdao vjerodajnicu.');

  const authorization = await request(
    `https://login.microsoftonline.com/${tenantId}/oauth2/v2.0/token`,
    {
      method: 'POST',
      body: new URLSearchParams({
        client_id: clientId,
        scope: 'https://graph.microsoft.com/.default',
        grant_type: 'client_credentials',
        client_assertion_type:
          'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',
        client_assertion: assertion,
      }),
    },
    'Microsoft 365 autorizacija',
  );
  const { access_token: graphToken } = await authorization.json();
  if (typeof graphToken !== 'string' || !graphToken)
    throw new DeliveryError('Microsoft nije izdao vjerodajnicu.');

  const text = encodedReport
    ? Buffer.from(encodedReport, 'base64').toString('utf8')
    : 'DentVitalis — NEPOTVRĐENO\nDnevna provjera nije proizvela izvještaj. Provjeri zapis GitHub Actionsa.';
  await request(
    `https://graph.microsoft.com/v1.0/users/${encodeURIComponent(mailbox)}/sendMail`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${graphToken}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        message: {
          subject: text.split('\n', 1)[0],
          body: { contentType: 'Text', content: text },
          toRecipients: [{ emailAddress: { address: mailbox } }],
        },
      }),
    },
    'Dostava izvještaja',
  );
  console.log('Microsoft 365 prihvatio je izvještaj za dostavu.');
} catch (error) {
  console.error(
    error instanceof DeliveryError
      ? error.message
      : 'Slanje izvještaja nije dovršeno.',
  );
  process.exitCode = 1;
}
