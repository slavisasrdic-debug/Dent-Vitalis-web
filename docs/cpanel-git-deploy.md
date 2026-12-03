# DentVitalis — Update i Deploy u cPanelu

Redovne objave idu kroz **cPanel → Git Version Control → Manage → Pull or Deploy**.
Agent provjeri izdanje i pošalje commit na `main` repozitorija
[Dent-Vitalis-web](https://github.com/slavisasrdic-debug/Dent-Vitalis-web).
Vlasnik klikne **Update from Remote** i, kad **HEAD Commit** odgovara
odobrenom commitu, klikne **Deploy HEAD Commit**. Agent potvrdi javnu
reviziju, promijenjene stranice i obrazac do slanja.

## Trenutačno stanje na cPanelu

Vlasnik je 3. prosinca 2026. ponovno registrirao **DentVitalis Git Deploy**
iz postojeće privatne mape `/home2/dentvita/repositories/dentvitalis-deploy`.
cPanel je prikazao GitHub kao **Remote URL** i omogućio oba gumba.
**Update from Remote** uspješno je povukao `main` s `cad970c` na
`efd4d17`, a **Deploy HEAD Commit** upisao je isti
`efd4d17edc86de21cfbf78e2ac0fc961567bd08f` pod **Last Deployed SHA**.
Dokaz su snimke koraka iz vlasnikove cPanel sesije.

Commit je probni i sadrži samo zadatak za privatni zapis. Privatna
datoteka `rezultat.txt` nije zasebno očitana na serveru. Provjera PHP
ruta iz Codespacesa nakon probe ostala je nepotvrđena zbog ograničenja
pristupa. Prvo izdanje s javnim datotekama prolazi produkcijske provjere
iz runbooka.

## Jednokratno postavljanje i prihvat gumba

1. Ako **Update from Remote** i dalje nedostaje, ponovno registriraj
   postojeću privatnu Git mapu. U **Git Version Control** odaberi **Remove**
   samo za redak **DentVitalis Git Deploy** na
   `/home2/dentvita/repositories/dentvitalis-deploy`. cPanel uklanja
   stavku iz svog popisa i zadržava mapu s Git podacima.
   Zatim odaberi **Create**, ostavi **Clone a Repository** isključeno i
   upiši `repositories/dentvitalis-deploy` nakon zadanog prefiksa
   `/home2/dentvita/`. Naziv je **DentVitalis Git Deploy**.
   [cPanelova uputa za registraciju postojeće mape](https://docs.cpanel.net/cpanel/files/git-version-control/#create-a-repository).
2. Otvori **Manage → Pull or Deploy**, potvrdi da **Remote URL** pokazuje
   na `https://github.com/slavisasrdic-debug/Dent-Vitalis-web.git` i klikni
   **Update from Remote**. Usporedi **HEAD Commit** na `main` s odobrenim
   probnim commitom. Ako gumb i dalje nedostaje, zabilježi prikaz kartice i
   zaustavi probu prije objave.
3. Klikni **Deploy HEAD Commit**. Uspješna proba traži odgovarajući
   **Last Deployed SHA** i svjež zapis `PROBA OK` s istim Git SHA-om u
   `/home2/dentvita/releases/git-deploy-probe/rezultat.txt`. Probni commit
   priprema samo privatnu potvrdu. Javni manifest i produkcijske stranice
   zadržavaju aktivnu reviziju.

Na razvojnom računalu ista parcijalna Git konfiguracija povukla je s
GitHuba `cad970c → 6053be6` i upisala privatnu potvrdu. Kopija je zauzela
0,9 MiB. cPanel je naknadno potvrdio povlačenje i deploy prema gore
navedenim snimkama.

Ako je potrebna nova kopija kroz **Clone a Repository**, na commitu
`c0df86c` puni checkout s LFS pokazivačima zauzima oko 150 MiB plus Git
metapodaci. Ako hosting i preuzima LFS datoteke, računaj oko 1,7 GiB za
checkout, Git i LFS cache. Najprije potvrdi raspoloživu kvotu.
[cPanelov postupak za Pull Deployment](https://docs.cpanel.net/knowledge-base/web-services/guide-to-git-set-up-deployment/#set-up-pull-deployment).

Provjeri i da cPanel iz svog okruženja može dohvatiti javnu naslovnicu i
PHP rute. Nakon jednokratne provjere za svako izdanje koristi se ista
kartica **Pull or Deploy**.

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
