# DentVitalis — Update i Deploy u cPanelu

Objava ide iz GitHuba kroz **Git Version Control → Manage → Pull or Deploy**.
Upravljanje ostaje u cPanelu. Trenutačna `.cpanel.yml` izvršava samo probu.
Zapisuje privatni rezultat u
`/home2/dentvita/releases/git-deploy-probe/rezultat.txt`.

## Jednokratno postavljanje

1. U **Git Version Control** klikni **Create**. Isključi **Clone a Repository**.
   U **Repository Path** upiši `repositories/dentvitalis-deploy` i u
   **Repository Name** upiši `DentVitalis Deploy`. Klikni **Create**.
2. U **Advanced → Cron Jobs** odaberi **Once Per Minute** i zalijepi jednokratnu
   naredbu iz primopredaje u **Command**. Ona pokreće
   [skriptu povezivanja](../deploy/cpanel/prepare-checkout.sh) iz navedene
   GitHub revizije. Skripta povezuje prazan repozitorij s GitHubom, prati
   `main` i preuzima samo datoteke potrebne za cPanel. Račun mora moći
   dohvatiti javni GitHub HTTPS i pokrenuti Git iz Cron Joba.
3. Vrati se u **Git Version Control → DentVitalis Deploy → Manage**. Kada se
   prikaže **Remote URL** za `Dent-Vitalis-web.git` i **HEAD Commit**, ukloni
   taj jednokratni Cron Job. Ako se commit izostavi, rezultat postavljanja
   potraži u privatnoj datoteci
   `/home2/dentvita/releases/git-checkout-setup.txt`.
4. U **Pull or Deploy** klikni **Update from Remote**, zatim
   **Deploy HEAD Commit**. Prihvat je uspješna poruka cPanela i svjež zapis
   `PROBA OK` s UTC vremenom u privatnoj datoteci potvrde. Ako cPanel onemogući
   karticu ili gumbe, zabilježi njegovu poruku. Dostupnost ovisi o mogućnostima
   ovog računa.

## Iduća objava

Nakon uspješne probe buduće izdanje mora uključiti pregledane upute za objavu
u `.cpanel.yml`. Na cPanelu se zatim svaki put koristi **Update from Remote
→ Deploy HEAD Commit**. Prije produkcijske objave primijeni
[pravila održavanja i javne provjere](cpanel-migration-runbook.md#objava-i-čišćenje-na-cpanelu).
Git repozitorij ostaje u privatnom direktoriju `repositories/`, a objava
konkretne statične revizije obuhvaća samo putanje iz njezina manifesta.

[cPanel Git Version Control](https://docs.cpanel.net/cpanel/files/git-version-control/) ·
[cPanel Git deployment](https://docs.cpanel.net/knowledge-base/web-services/guide-to-git-deployment/)
