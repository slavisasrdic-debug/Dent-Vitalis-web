# DentVitalis — Update i Deploy u cPanelu

Redovne statične objave idu po [ZIP postupku](cpanel-zip-deploy.md).
Ovaj dokument bilježi zasebnu probu objave Git commita kroz cPanel.

Ciljani postupak koristi postojeći GitHub repozitorij
[Dent-Vitalis-web](https://github.com/slavisasrdic-debug/Dent-Vitalis-web),
granu `main` i **Git Version Control → Manage → Pull or Deploy**. Izdanje
se prvo preuzima klikom na **Update from Remote**, a zatim objavljuje klikom
na **Deploy HEAD Commit**.

## Zapis postavljanja — 3. prosinca 2026.

- **DentVitalis Git Deploy** registriran je u cPanelu u privatnoj mapi
  `/home2/dentvita/repositories/dentvitalis-deploy`.
- Jednokratni Cron Job i [skripta povezivanja](../deploy/cpanel/prepare-checkout.sh)
  dovukli su probni commit `cad970c9530445b2fc3f60c90a518c0a41d2ab1b` iz
  GitHuba. cPanel je prikazao očekivani **HEAD Commit** na grani `main`.
- **Deploy HEAD Commit** potvrđen je zapisom **Last Deployed SHA** s tim
  commitom na dostavljenoj snimci cPanela. Probne upute obuhvaćaju samo
  privatnu potvrdu `/home2/dentvita/releases/git-deploy-probe/rezultat.txt`.
  Sadržaj potvrde nije zasebno pregledan.
- **Update from Remote** nije prikazan na kartici **Pull or Deploy**. Prvi
  dohvat kroz Cron Job potvrđuje pristup GitHubu, a dohvat kroz cPanelov
  gumb ostaje otvoren. Postupak u dva klika još nije prihvaćen za produkciju.

## Prihvat postupka u dva klika

Dokumentirani postupak u cPanelu registrira postojeći GitHub izvor kroz
**Clone a Repository**. Probu tog postupka izvesti u zasebnoj privatnoj
mapi. Prije punog kloniranja provjeriti slobodan prostor i hoće li hosting
preuzimati Git LFS sadržaj. Samo redovne datoteke u radnoj kopiji zauzimaju
oko 150 MiB izvan Git metapodataka, a LFS sadržaj je znatno veći.

Prihvat zabilježiti kada vrijedi oboje:

1. **Update from Remote** preuzeo je novi, unaprijed poznat probni commit s
   GitHuba, a cPanel ga prikazuje kao **HEAD Commit**.
2. **Deploy HEAD Commit** prikazuje isti **Last Deployed SHA**, uz svjež
   `PROBA OK` u privatnoj datoteci potvrde.

U zapis unijeti datum, GitHub izvor, granu, putanju cPanel repozitorija,
SHA probnog commita i rezultat oba koraka. Produkcijsko izdanje dobiva
zaseban zapis i provjere iz runbooka.

## Uvjeti za buduću Git objavu

Nakon prihvata oba koraka buduće izdanje mora uključiti pregledane upute za objavu
u `.cpanel.yml`. Na cPanelu se zatim svaki put koristi **Update from Remote
→ Deploy HEAD Commit**. Nakon svakog klika provedu se
[provjere iz runbooka](cpanel-migration-runbook.md#javna-provjera-prije-i-poslije-objave).
Git repozitorij ostaje u privatnom direktoriju `repositories/`, a objava
konkretne statične revizije obuhvaća samo putanje iz njezina manifesta.

[cPanel Git Version Control](https://docs.cpanel.net/cpanel/files/git-version-control/) ·
[cPanel Git deployment](https://docs.cpanel.net/knowledge-base/web-services/guide-to-git-deployment/)
