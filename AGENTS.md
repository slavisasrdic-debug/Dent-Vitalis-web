# DentVitalis projektna načela

Ove upute vrijede za cijeli repozitorij.

Za svaki zadatak obvezno pročitati i primjenjivati [pravila učinkovitog rada uz prioritet kvalitete](docs/rules/quality-and-efficiency.md). To su korisnikove trajne projektne upute, ne samo smjernice jedne sesije. Ne ukidaju postojeće sigurnosne, sadržajne i validacijske obveze.

## Kriterij završetka

- Krenuti od toga što posjetitelj treba moći napraviti na webu. Za zahvat provjeriti relevantan korisnički tok, a nakon objave ponoviti ga na javnoj domeni. Za promjene obrasca ili objave provjeriti stvarnu naslovnicu i kontaktni obrazac do slanja, uključujući `/form-tokens`, prema runbooku.
- Blokadu koja utječe na ishod odmah javiti korisniku. Navesti što je zapelo, konkretan razlog potkrijepljen dokazom, učinak i što točno omogućuje nastavak. Iskoristiti dostupne odobrene načine oporavka i dovršiti neovisne dijelove posla.
- U predaji navesti stvarni status svakog traženog ishoda, okruženje i dokaz. Ako nešto ostaje otvoreno, navesti razlog i tko može ukloniti blokadu. Uspjeh objave potvrditi tek nakon uspješne javne provjere.
- Kod čišćenja dokumentacije jasno označiti važeći postupak i datirati povijesne zapise. Upute trebaju voditi do provjere stvarnog ishoda i sačuvati dokaze o incidentima.

## Projektna ograničenja

- GitHub repozitorij je jedini izvor istine. Sve izmjene moraju biti jasne, pregledive i commitane.
- Binarne datoteke prema `.gitattributes` verzioniraju se kroz Git LFS. Prije rada u novom checkoutu izvršiti `git lfs pull`; prije pusha provjeriti LFS objekte i izuzeće izvornih ZIP-ova. Raspakirane reference ne ignorirati niti mijenjati njihove bajtove. Postupak obnove je u `docs/source-versioning-proposal.md`.
- Codespaces je razvojno okruženje. Ne pretpostavljati produkcijske pristupe, zaporke, API ključeve, DNS, hosting ili deployment.
- Ne izmišljati medicinske podatke, cijene, kontakte, bankovne podatke, kvalifikacije liječnika, recenzije, reference, fotografije ni prijevode.
- Ne kopirati Webflow HTML, CSS i JavaScript u produkcijski kod.
- Prije većih odluka o sadržaju, SEO-u, URL-ovima, schema podacima ili redirekcijama iznijeti pretpostavku i tražiti potvrdu.
- Vizualna vjernost Webflow referenci je obvezna, ali kod mora ostati čist, komponentan i održiv.
- Svaka nova komponenta mora imati jasnu odgovornost i ne smije duplicirati sadržaj ili poslovna pravila.

## Obvezni početak sesije

- Prije ostalog rada izvršiti `npm run preview:ensure`: jedan server na `0.0.0.0:4321`, samo odobreni port 4321 public, lokalni i vanjski HTTP 200 + stvarni DentVitalis `noindex` sadržaj. Odmah dati korisniku funkcionalni link i ostaviti preview aktivnim.
- Ako skripta ne uspije ili se mijenja startup/Dev Container, pročitati cijeli `docs/rules/preview.md` i odgovarajući README postupak. Ne pokretati drugu instancu, ne prebacivati port i ne gasiti tuđi proces. Rebuild postojećeg Codespacea nije automatski obavljen commitom.
- Pregledati `git status --short`; očuvati postojeći rad. Pravilo o spremanju rada ne daje ovlasti za produkcijsku objavu.

## Učitaj samo pravila potrebna za zadatak

Ove povezane datoteke dio su obveznih projektnih uputa, ne opcionalna dokumentacija. Prije relevantne izmjene pročitati cijelu odgovarajuću datoteku; ako se zadatak proširi, prvo učitati dodatna pravila.

| Zadatak                                                                              | Obvezno pročitati                                                                                    |
| ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| Komponente, stil, responsive prikaz, slike/fontovi/video, interakcije ili UI testovi | `docs/rules/frontend.md`; relevantne postojeće komponente iz `docs/astro-component-map.md`           |
| Tekstovi, jezici, URL-ovi, prevoditeljski izvori, SEO/schema/redirecti               | `docs/rules/content-and-seo.md`                                                                      |
| Hrvatski sadržaj i hrvatske putanje                                                  | Dodatno `docs/croatian-content-intake.md` — potvrđeni izvor, izuzeća i status odluka                 |
| Problem s portom, lifecycle automatizacija ili Dev Container                         | `docs/rules/preview.md`                                                                              |
| Git/LFS, backup ili obnova                                                           | `docs/source-versioning-proposal.md` — primijenjena odluka ima prednost pred arhiviranim prijedlogom |
| Produkcijska objava, obnova backenda ili čišćenje na cPanelu                         | Aktualni status i pravila održavanja na vrhu `docs/cpanel-migration-runbook.md`                      |

Za redovne statične objave agent priprema i provjerava jedan [produkcijski ZIP](docs/cpanel-zip-deploy.md) iz potvrđenog GitHub commita, uz početnu i novu reviziju, SHA-256 paketa i točne upute. Vlasnik učitava ZIP i pokreće objavu u cPanelu. Agent izvodi i evidentira [javne provjere prije i poslije objave](docs/cpanel-migration-runbook.md#javna-provjera-prije-i-poslije-objave). Dnevni javni nadzor ima vlastiti raspored.

Za probni Git postupak kroz cPanel pročitati [zapis postavljanja i uvjete prihvata](docs/cpanel-git-deploy.md).

## Brz i ponovljiv rad

- Ne ponavljati završeni prihvat niti čitati velike exporte/izvještaje od početka. Prvo provjeriti status, ciljane datoteke i postojeći sažetak; puni snapshot čitati samo za konkretan nedostajući dokaz.
- Izvore dohvatiti jednom po auditu; usporediti SHA-256. Ako se referenca nije promijenila, ponovno koristiti postojeći inventar/komponentnu mapu i vizualne baselineove. Promjenu ne miješati neprimjetno s prihvaćenom verzijom.
- Za tekstualni audit koristiti `npm run audit:copy:it`, za DOCX `npm run content:extract:hr`. Konzola prikazuje sažetak i različite stavke, ne cijele HTML/JSON dokumente. Raw mrežni cache ostaje u `.astro/audits/`, izvan builda i Gita; trajni nalazi u `docs/`.
- Hrvatski unos dohvaća tekst po stabilnom DOCX ID-u; ne ručno pretipkavati cijele odlomke niti automatski poravnavati stupce po rednom broju kada se razlikuju. Sačuvati žute oznake, napomene i izuzeća; ne objavljivati uredničke upute kao sadržaj.
- Prije predaje lokalizacije pokrenuti `npm run test:hr`: izvorni odlomci moraju postojati na namijenjenim stranicama, uz lokalizirane alt/ARIA/SEO podatke i stvarne jezične parove. Nelogičnosti izvora voditi u jednoj listi za vlasnika, ne samovoljno ispravljati medicinske, pravne ili poslovne podatke.
- Najprije ciljane provjere izmijenjenih potrošača. Jedan završni zajednički test prolaz, bez paralelnog rebuilda/HMR regeneracije; zadano najviše dva Playwright workera. Ne ponavljati veliku screenshot matricu kad promjena ne utječe na geometriju.
- Uspješan build nije vizualna potvrda; UI izmjene provjeriti u browseru na relevantnom desktop/mobile prikazu i promijenjenim interakcijama. Štednja ne preskače integritet teksta, pristupačnost, responsive razlike ili sigurnosne provjere.
- Ne rješavati blokade nagađanjem. Bilježiti što traži odluku i nastaviti samo neovisni posao koji je unutar odobrenog opsega.
