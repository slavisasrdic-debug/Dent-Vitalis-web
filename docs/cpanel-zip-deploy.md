# DentVitalis — ZIP objava kroz cPanel

Ovo je zadani postupak za redovne parcijalne statične objave. Agent
priprema produkcijski ZIP iz potvrđenog GitHub commita. Vlasnik ga učitava
u privatnu mapu u cPanelu i pokreće objavu prema README-u paketa.

## Priprema i predaja na GitHubu

1. Utvrdi aktivnu produkcijsku reviziju i početne SHA-256 vrijednosti
   svih datoteka koje izdanje mijenja. Iz provjerenog GitHub commita
   pripremi jedan produkcijski ZIP s odobrenim statičnim razlikama,
   README-om i manifestom. Manifest navodi dodavanja i zamjene,
   početnu i novu reviziju te hasheve datoteka.
2. Provjeri sadržaj, početne i završne hasheve, opseg i relevantne
   korisničke tokove. U primopredaji navedi poveznicu za preuzimanje gotovog
   ZIP-a s GitHuba, commit, točan naziv i SHA-256 paketa, revizije, mapu za
   upload, korake primjene i povratka te javne provjere izdanja.
3. Isporuči produkcijski paket kao datoteku izdanja na GitHubu. GitHubov
   **Source code (zip)** je arhiva izvornog koda. Workflow **Stage cPanel
   release** trenutačno priprema paket za razvojni pregled. Za objavu
   koristi samo ZIP i SHA-256 iz konkretne primopredaje.

## Redovna objava u cPanelu

1. **Upload.** U cPanelu otvori **File Manager**, učitaj odobreni ZIP i
   raspakiraj ga u privatnu mapu `/home2/dentvita/releases/<revizija>/`.
   Provjeri SHA-256 ZIP-a, početnu reviziju i početne hasheve. Prije
   zamjene provjeri javni web i spremi provjerenu privatnu sigurnosnu
   kopiju pogođenih datoteka. [cPanel File Manager](https://docs.cpanel.net/cpanel/files/file-manager/)
2. **Deploy.** Primijeni datoteke iz manifesta prema README-u paketa.
   Postavi `release-manifest.json` posljednji. Zadrži isti korijen
   `public_html`, aktivni `.htaccess`, `public_html/index.php` i privatni
   `application/`. Ako se početna revizija ili hash razlikuje, zaustavi
   primjenu i utvrdi razliku. Gumb **Deploy HEAD Commit** pripada
   [Git postupku](cpanel-git-deploy.md).
3. **Potvrda i povratak.** Provjeri završne hasheve, zatim novu reviziju,
   promijenjene URL-ove i obrazac do slanja na javnom webu. Ako nakon
   zamjene provjera potvrdi kvar, vrati pogođene datoteke iz privatnog
   backupa prema uputi paketa i ponovi javnu provjeru.
   [Kontrolna lista javnih provjera](cpanel-migration-runbook.md#javna-provjera-prije-i-poslije-objave)

## Pomoćni alat za ZIP — postavljanje i proba

Za izvedbu ZIP objave preko Web Diska i Cron Jobsa postoji pripremljena
skripta. Prvo potvrdi uspješnu probu na cPanelu i zabilježi rezultat.
Nakon toga se naredba iz primopredaje može koristiti za podržane ZIP pakete.

1. U cPanelu otvori **Files → Web Disk**. Pod **Create an Additional Web Disk
   Account** odaberi zasebnog korisnika, za **Directory** upiši
   `releases/deploy-inbox`, a za prava odaberi **Read-Write**. Otvori
   **Configure Client Access** i slijedi prikazanu uputu za sigurnu vezu.
   Spoji se na mapu na svojem računalu. Tu idu budući ZIP-ovi i izvještaj objave.
2. Jednom u cPanelovu File Manageru stvori privatnu mapu
   `/home2/dentvita/dv-deploy/` s pravima `0700` i učitaj
   [cpanel-zip-deploy.py](../scripts/cpanel-zip-deploy.py). Ova mapa zasebna je
   od Web Diska i javnog korijena.
3. Otvori **Advanced → Cron Jobs**. Pod **Common Settings** odaberi
   **Once Per Minute** (svih pet polja `*`). U **Command** zalijepi:

   ```bash
   /usr/bin/env python3 /home2/dentvita/dv-deploy/cpanel-zip-deploy.py --probe
   ```

4. Nakon prvog izvršenja otvori `status-deploy.txt` u Web Disk mapi. Očekuje se
   `PROBA OK` s aktivnom revizijom i svježim vremenom. Ukloni taj probni Cron
   Job. Proba traži Python 3.8 ili noviji i provjerava javni HTTPS s cPanel
   servera. Piše samo privatni izvještaj i zapis. Ako izvještaj izostane,
   pogledaj izlaz probnog Cron Joba i provjeri izvodi li se Python. Poruka
   `NEPOTVRĐENO` znači da je zaštita weba vratila provjeru preglednika.
   Za primjenu čekamo uspješnu probu s cPanel servera.
5. Prema [pravilima održavanja](cpanel-migration-runbook.md#objava-i-čišćenje-na-cpanelu)
   utvrdi gdje je aktualna privatna sigurnosna kopija PHP backenda. Potvrdi da
   obuhvaća `public_html/index.php` i aktivni `application/` s vraćenim
   obrascem i njegovim zaštitnim predlošcima. Ovo se provjerava u cPanelu jer
   statični ZIP ne sadrži podatke za obnovu backenda.

## Objava pomoću potvrđenog alata

1. **Upload.** Prebaci dobiveni ZIP u Web Disk mapu i pričekaj da se prijenos
   završi. ZIP ostaje zapakiran. Pročitaj njegov README i potvrdi aktivnu
   početnu reviziju.
2. **Deploy.** U cPanelu u Cron Jobs dodaj posao s istim rasporedom kao kod
   probe. U **Command** zalijepi naredbu iz primopredaje, s točnim nazivom
   ZIP-a i SHA-256 vrijednošću iz primopredaje. Oblik naredbe:

   ```bash
   /usr/bin/env python3 /home2/dentvita/dv-deploy/cpanel-zip-deploy.py --apply --zip NAZIV.zip --sha256 OCEKIVANI_SHA256
   ```

   Pokretanje obrađuje samo taj izričito odobreni ZIP i taj SHA-256. Izbjegni
   paralelne ručne zahvate dok traje objava. Ovisno o paketu čekaj do prve
   svježe poruke u `status-deploy.txt`.

3. **Provjera.** `OK` navodi staru i novu reviziju, broj provjerenih hashova i
   putanju privatnog backupa. `VRAĆENO` znači da je vraćena početna revizija i
   prošla javnu provjeru. Kod `STOP` ili `DATOTEKE VRAĆENE` provjeri detalje
   i javni web. Nakon rezultata ukloni taj Cron Job. U Codespaces pokreni
   [završni javni pregled](cpanel-migration-runbook.md#javna-provjera-prije-i-poslije-objave)
   za novu reviziju i relevantne promijenjene URL-ove. Pregled obrasca staje
   prije slanja. Potvrda isporuke u inbox i CRM traži zaseban test dostave.

## Što radi alat

Provjerava vanjski SHA-256, početnu reviziju, sve putanje i sadržaj iz
`patch-manifest.json` (ili pripadajućeg alternativnog manifesta). Prije
zamjene provjeri naslovnicu, javni manifest, `/form-tokens` i GET `/send`.
Kopira i provjerava izvornike u privatnoj mapi
`/home2/dentvita/backups/zip-deploy/<sha256>/`. Zapis `plan.json` tamo daje
popis putanja i hashova. Zamjenjuje datoteke pojedinačno, manifest posljednji.
Provjerava završne hashove, naslovnicu, reviziju i PHP rute. Provjerava i
promijenjeni XML cjenik te jednu promijenjenu stranicu kad su u paketu.
Ako završna provjera padne, vraća pogođene datoteke i ponavlja osnovne GET
provjere. Ako je proces prekinut usred objave, iduće izvršenje istog Cron Joba
pokušava vratiti prethodnu verziju. Završeni ZIP se ne objavljuje ponovno.

Podržane su statične stranice, asseti, sitemap, robots, XML cjenik i manifest.
Zahvati koji mijenjaju `.htaccess`, backend, blog ili brisanje prethodnih
datoteka i dalje idu prema runbooku. Za radnu kopiju i backup server mora imati
slobodnu kvotu, a privatne mape i document root moraju biti na istom datotečnom
sustavu. ZIP i backup ostaju za evidenciju. Trajni zapis je
`/home2/dentvita/dv-deploy/deploy.log`.

Ako `STOP` zahtijeva ponavljanje istog ZIP-a, prvo provjeri uzrok i je li
objava dirala javne datoteke. Tek kad je stanje razriješeno, ukloni privatnu
oznaku `/home2/dentvita/dv-deploy/<sha256>.stop` ili pripremi novi paket.
Backup i njegov `plan.json` služe za ručnu obnovu ako automatski povratak
naiđe na dodatne promjene datoteka.

- [cPanel Web Disk](https://docs.cpanel.net/cpanel/files/web-disk/)
- [cPanel Cron Jobs](https://docs.cpanel.net/cpanel/advanced/cron-jobs/)
- [cPanel Git deployment](https://docs.cpanel.net/knowledge-base/web-services/guide-to-git-deployment/)
