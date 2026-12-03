# DentVitalis — Update i Deploy u cPanelu

Redovne objave idu kroz **cPanel → Git Version Control → Manage → Pull or Deploy**.
Agent provjeri izdanje i pošalje commit na `main` repozitorija
[Dent-Vitalis-web](https://github.com/slavisasrdic-debug/Dent-Vitalis-web).
Vlasnik klikne **Update from Remote** i, kad **HEAD Commit** odgovara
odobrenom commitu, klikne **Deploy HEAD Commit**. Agent potvrdi javnu
reviziju, promijenjene stranice i obrazac do slanja.

## Trenutačno stanje na cPanelu

Postojeći **DentVitalis Git Deploy** nalazi se u privatnoj mapi
`/home2/dentvita/repositories/dentvitalis-deploy`. Inicijalni Git dohvat
postavio je granu `main` na `cad970c9530445b2fc3f60c90a518c0a41d2ab1b`.
Snimke zaslona pokazuju isti **HEAD Commit** i **Last Deployed SHA**.
To je bila proba privatnog zapisa. Dostavljeni prikaz kartice **Pull or
Deploy** još nema **Update from Remote**. Gumb **Update** u **Basic
Information** sprema odabir grane i naziv repozitorija.

## Jednokratno postavljanje i prihvat gumba

1. U **Git Version Control → Create** koristi **Clone a Repository** s
   URL-om `https://github.com/slavisasrdic-debug/Dent-Vitalis-web.git`.
   U polje **Repository Path** upiši `repositories/dentvitalis-pull` nakon
   zadanog prefiksa `/home2/dentvita/`. Kao naziv upiši
   **DentVitalis Pull Deploy**. Zadrži postojeći probni repozitorij.
   Na commitu `c0df86c` checkout s LFS pokazivačima zauzima oko 150 MiB
   plus Git metapodaci. Ako Git na hostingu i preuzima LFS datoteke,
   računaj oko 1,7 GiB za checkout, Git i LFS cache. Prije kloniranja
   potvrdi slobodni prostor prema ponašanju Gita na tom hostingu.
   [cPanelov postupak za Pull Deployment](https://docs.cpanel.net/knowledge-base/web-services/guide-to-git-set-up-deployment/#set-up-pull-deployment)
2. Otvori **Manage → Pull or Deploy** na novom repozitoriju. Agent pripremi
   novi probni commit. Klikni **Update from Remote** i zabilježi očekivani
   **HEAD Commit** na `main`.
3. Klikni **Deploy HEAD Commit**. Uspješna proba traži odgovarajući
   **Last Deployed SHA** i svjež zapis `PROBA OK` s istim Git SHA-om u
   `/home2/dentvita/releases/git-deploy-probe/rezultat.txt`. Probni commit
   priprema samo privatnu potvrdu. Javni manifest i produkcijske stranice
   zadržavaju aktivnu reviziju.

Do potvrde na cPanelu prihvat je otvoren. Provjeri i da cPanel iz svog
okruženja može dohvatiti javnu naslovnicu i PHP rute. Nakon ove jednokratne
provjere za svako izdanje koristi se ista kartica **Pull or Deploy**.

## Priprema produkcijskog Git izdanja

Agent pripremi statične datoteke iz provjerenog produkcijskog builda.
Izdanje je dio commita koji cPanel preuzima. Sadrži
`deploy/cpanel/release/patch-manifest.json` i točno navedene datoteke u
`deploy/cpanel/release/public_html/`. Manifest koristi `baseRevision`,
`revision` i `publicFiles`. Za svaku datoteku navodi `path`, `operation`
(`add` ili `replace`), `bytes` i `sha256`. Zamjena traži
`expectedBeforeSha256` iz aktivnog izdanja, a dodavanje koristi `null`.
Aktivnu reviziju i početne hasheve provjeri prema pouzdanoj produkcijskoj
kopiji. U izdanje uključi novu statičnu inačicu `release-manifest.json`.

`.cpanel.yml` poziva [skriptu objave](../deploy/cpanel/deploy.sh). Kad
commit sadrži izdanje, skripta provjerava aktivne datoteke backenda,
javnu početnu reviziju i SHA-256 datoteka. Sprema provjeren backup pod
`/home2/dentvita/backups/git-deploy/<commit>/` i zamjenjuje samo navedene
statične putanje, s manifestom posljednjim. Pri padu završne provjere vraća
zahvaćene datoteke. Status je u `/home2/dentvita/dv-deploy/status-git-deploy.txt`.

Zadrži korijen `public_html`, aktivni `.htaccess`, `public_html/index.php`
i privatni `application/`. Provjeri aktualnu privatnu kopiju backenda
prije odobrenja izdanja. Agent evidentira Git commit, početnu i novu
reviziju, lokaciju backupa i
[javne provjere prije i poslije objave](cpanel-migration-runbook.md#javna-provjera-prije-i-poslije-objave).
