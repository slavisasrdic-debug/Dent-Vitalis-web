#!/usr/bin/env python3
"""Apply a manifest-scoped static DentVitalis release."""

import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import urllib.request
import uuid
import zipfile
from pathlib import Path, PurePosixPath

SITE = 'https://www.dentvitalis.com'
MANIFEST = 'release-manifest.json'
SHA = re.compile(r'[a-f0-9]{64}')
NAME = re.compile(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*')
PATCH = re.compile(r'patch-manifest(?:-[A-Za-z0-9_-]+)?\.json')
CHALLENGE = re.compile(
    rb'<title>\s*(?:one moment|just a moment|attention required|access denied)|Checking your browser',
    re.I,
)
ROOT_FILES = {MANIFEST, 'index.html', '404.html', 'robots.txt',
              'sitemap.xml', 'sitemap-0.xml', 'sitemap-index.xml', 'page-routes.json'}
ASSETS = {'.css', '.js', '.webp', '.avif', '.jpg', '.jpeg', '.png', '.gif',
          '.svg', '.ico', '.woff', '.woff2', '.mp4', '.webm', '.pdf'}
COMMIT = re.compile(r'[a-f0-9]{40}')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as file:
        sha = hashlib.sha256()
        for block in iter(lambda: file.read(1024 * 1024), b''):
            sha.update(block)
    return sha.hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def write_text(path, text):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(text.encode())
            file.flush()
            os.fsync(file.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def safe_path(root, relative):
    current = root
    for part in PurePosixPath(relative).parts:
        current /= part
        require(not current.is_symlink(), f'Simbolička poveznica: {current}')
    return current


def static_path(path):
    parts = path.split('/')
    require(all(NAME.fullmatch(part) for part in parts), 'Neispravna putanja u manifestu.')
    suffix = PurePosixPath(path).suffix.lower()
    require(
        path in ROOT_FILES
        or (parts[0] == '_pages' and len(parts) > 1 and suffix == '.html')
        or (parts[0] in ('_astro', 'assets') and len(parts) > 1 and suffix in ASSETS)
        or (parts[0] == 'cjenici' and len(parts) > 1 and suffix == '.xml'),
        f'Putanja izvan opsega statične objave: {path}',
    )
    require(not any(re.search(r'\.(?:php\d*|phtml|phar|cgi|pl)(?:\.|$)', part, re.I)
                    for part in parts), f'Izvršna putanja: {path}')


def patch_plan(archive, active):
    members = {}
    for entry in archive.infolist():
        name = entry.filename.rstrip('/')
        require(all(NAME.fullmatch(part) for part in name.split('/')), 'Neispravan ZIP zapis.')
        mode = stat.S_IFMT(entry.external_attr >> 16)
        require(mode in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),
                f'Poseban ZIP zapis: {name}')
        if not entry.is_dir():
            require(name not in members, f'Dupliciran ZIP zapis: {name}')
            members[name] = entry
    expected = {}
    candidates = []
    revisions = set()
    metadata = {'README.txt'}
    for name in members:
        if not PATCH.fullmatch(name):
            continue
        metadata.add(name)
        patch = json.loads(archive.read(name))
        revisions.add(patch['revision'])
        paths = set()
        for file in patch['publicFiles']:
            path = file['path']
            static_path(path)
            require(path not in paths, f'Duplicirana putanja: {path}')
            paths.add(path)
            require(file['operation'] in ('add', 'replace'), f'Nepodržana operacija: {path}')
            if file['operation'] == 'replace':
                require(SHA.fullmatch(file['expectedBeforeSha256']), f'Nedostaje početni SHA-256: {path}')
            else:
                require(file.get('expectedBeforeSha256') is None, f'Dodavanje ima početni SHA-256: {path}')
            key = 'public_html/' + path
            payload = (file['sha256'], file['bytes'])
            require(SHA.fullmatch(payload[0]) and members[key].file_size == payload[1],
                    f'Neispravna veličina ili SHA-256: {path}')
            require(expected.setdefault(key, payload) == payload, f'Različit sadržaj za istu putanju: {path}')
        require(MANIFEST in paths, 'Paket nema završni manifest.')
        if patch['baseRevision'] == active:
            candidates.append(patch)
    require(set(members) - metadata == set(expected), 'ZIP sadrži datoteke izvan manifesta.')
    require(len(candidates) == 1 and len(revisions) == 1 and active not in revisions,
            f'Nema jednoznačne nadogradnje iz aktivne revizije {active}.')
    result = candidates[0]
    result['publicFiles'].sort(key=lambda file: file['path'] == MANIFEST)
    return result, expected


def health(revision, files=()):
    def get(path):
        url = SITE + path
        request = urllib.request.Request(
            url + '?dv-deploy-check=' + uuid.uuid4().hex,
            headers={'Cache-Control': 'no-cache', 'User-Agent': 'DentVitalis Public Health Check'},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            require(response.status == 200 and response.url == request.full_url, f'Javna provjera: {path}')
            body = response.read(8 * 1024 * 1024 + 1)
            require(len(body) <= 8 * 1024 * 1024, f'Prevelik odgovor javne provjere: {path}')
            require(not CHALLENGE.search(body[:1800]), f'NEPOTVRĐENO | zaštita weba blokira GET {path}')
            return body, response.headers

    home, headers = get('/')
    require(headers.get_content_type() == 'text/html' and b'dentvitalis' in home.lower()
            and re.search(rb'<main\b', home, re.I), 'Naslovnica nema očekivani sadržaj.')
    manifest, _ = get('/' + MANIFEST)
    require(json.loads(manifest)['revision'] == revision, 'Javna revizija nije očekivana.')
    body, headers = get('/form-tokens')
    tokens = json.loads(body)
    require(headers.get_content_type() == 'application/json'
            and 'no-store' in headers.get('Cache-Control', '').lower()
            and all(isinstance(tokens.get(key), str) and tokens[key].strip() for key in ('csrf', 'gct')),
            '/form-tokens mora vratiti oba polja i no-store.')
    body, headers = get('/send')
    require(not body.strip() and 'no-store' in headers.get('Cache-Control', '').lower(), 'GET /send nije ispravan.')
    for file in files:
        path = file['path']
        if path.startswith('cjenici/'):
            body, _ = get('/' + path)
            require(hashlib.sha256(body).hexdigest() == file['sha256'], f'Javni XML se razlikuje: {path}')
    page = next((file for file in files if file['path'].startswith('_pages/')), None)
    if page:
        route = '/' + page['path'][len('_pages/'):-len('.html')]
        body, headers = get(route)
        require(headers.get_content_type() == 'text/html' and b'dentvitalis' in body.lower(),
                f'Javna stranica nema očekivani sadržaj: {route}')


def stage_files(archive, expected, stage, plan, web, backup):
    selected = {'public_html/' + file['path'] for file in plan['publicFiles']}
    for name, (sha, _) in expected.items():
        if name in selected:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination)
            require(digest(target) == sha, f'SHA-256 sadržaja: {name}')
            target.chmod(0o644)
        else:
            require(hashlib.sha256(archive.read(name)).hexdigest() == sha, f'SHA-256 sadržaja: {name}')
    backup_files(stage, plan, web, backup)


def backup_files(stage, plan, web, backup):
    require(read_json(stage / 'public_html' / MANIFEST)['revision'] == plan['revision'],
            'Revizija završnog manifesta ne odgovara paketu.')
    for file in plan['publicFiles']:
        path = file['path']
        live = safe_path(web, path)
        if file['operation'] == 'add':
            require(not live.exists(), f'Datoteka za dodavanje već postoji: {path}')
            continue
        before = file['expectedBeforeSha256']
        require(live.is_file() and digest(live) == before, f'Početni SHA-256: {path}')
        saved = backup / 'files' / path
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(live, saved)
        require(digest(saved) == before, f'SHA-256 sigurnosne kopije: {path}')
        target = stage / 'public_html' / path
        live_group = live.stat().st_gid
        for copy in (target, saved):
            if copy.stat().st_gid != live_group:
                os.chown(copy, -1, live_group)


def replace(source, target):
    temporary = target.parent / ('dv-deploy-' + uuid.uuid4().hex + '.tmp')
    try:
        os.link(source, temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def rollback(web, backup, plan):
    for file in plan['publicFiles']:
        path = file['path']
        live = safe_path(web, path)
        current = digest(live) if live.exists() else None
        before = file.get('expectedBeforeSha256')
        if current == before:
            continue
        require(current == file['sha256'], f'Povratak zahtijeva ručnu provjeru: {path}')
        if file['operation'] == 'add':
            live.unlink()
        else:
            saved = backup / 'files' / path
            require(digest(saved) == before, f'SHA-256 kopije za povratak: {path}')
            replace(saved, live)
            require(digest(live) == before, f'SHA-256 nakon povratka: {path}')
    for path in plan['newDirectories']:
        directory = safe_path(web, path)
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def restore(web, backup, plan, reason):
    rollback(web, backup, plan)
    write_text(backup / 'stanje', 'VRACENO')
    try:
        health(plan['baseRevision'])
    except Exception as error:
        return f'DATOTEKE VRAĆENE | javna provjera pala ({type(error).__name__}) | {backup}'
    return f'VRAĆENO | {plan["baseRevision"]} | {reason} | {backup}'


def live_revision(home, web):
    require(safe_path(web, 'index.php').is_file() and safe_path(web, '.htaccess').is_file()
            and safe_path(home, 'application/view/template/form-tokens.phtml').is_file()
            and safe_path(home, 'application/view/template/form-request-guard.php').is_file(),
            'Nedostaju datoteke aktivnog backenda.')
    revision = read_json(safe_path(web, MANIFEST))['revision']
    health(revision)
    return revision


def activate(stage, web, backup, plan, revision):
    state = backup / 'stanje'
    missing = set()
    for file in plan['publicFiles']:
        parent = safe_path(web, file['path']).parent
        while not parent.exists():
            missing.add(parent.relative_to(web).as_posix())
            parent = parent.parent
        require(parent.is_dir() and parent.stat().st_dev == stage.stat().st_dev,
                f'Neispravna odredišna mapa: {parent}')
    plan['newDirectories'] = sorted(missing, key=lambda path: (-path.count('/'), path))
    write_text(backup / 'plan.json', json.dumps(plan, indent=2))
    write_text(state, 'OBJAVA')
    try:
        for path in reversed(plan['newDirectories']):
            (web / path).mkdir(mode=0o755)
            (web / path).chmod(0o755)
        for file in plan['publicFiles']:
            path = file['path']
            live = safe_path(web, path)
            before = file.get('expectedBeforeSha256')
            require((digest(live) if live.exists() else None) == before,
                    f'Datoteka se promijenila tijekom pripreme: {path}')
            replace(stage / 'public_html' / path, live)
            require(digest(live) == file['sha256'], f'Završni SHA-256: {path}')
        health(plan['revision'], plan['publicFiles'])
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) else type(error).__name__
        return restore(web, backup, plan, reason)
    write_text(state, 'OK')
    return f'OK | {revision} → {plan["revision"]} | {len(plan["publicFiles"])} SHA-256 | {backup}'


def git_plan(release, revision, manifest_sha256):
    manifest = safe_path(release, 'patch-manifest.json').read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == manifest_sha256,
            'Manifest se razlikuje od commita odabranog za Git objavu.')
    plan = json.loads(manifest)
    require(plan['baseRevision'] == revision, f'Git izdanje ne odgovara aktivnoj reviziji {revision}.')
    require(NAME.fullmatch(plan['revision']) and plan['revision'] != revision,
            'Git izdanje nema valjanu novu reviziju.')
    payload = safe_path(release, 'public_html')
    paths = set()
    for record in plan['publicFiles']:
        path = record['path']
        static_path(path)
        require(path not in paths, f'Duplicirana putanja: {path}')
        paths.add(path)
        operation = record['operation']
        before = record.get('expectedBeforeSha256')
        require(operation in ('add', 'replace'), f'Nepodržana operacija: {path}')
        require((operation == 'add' and before is None)
                or (operation == 'replace' and isinstance(before, str) and SHA.fullmatch(before)),
                f'Neispravan početni SHA-256: {path}')
        require(type(record['bytes']) is int and record['bytes'] >= 0
                and SHA.fullmatch(record['sha256']), f'Neispravan završni zapis: {path}')
        source = safe_path(payload, path)
        require(source.is_file() and source.stat().st_size == record['bytes'],
                f'Git datoteka nedostaje ili joj veličina ne odgovara: {path}')
    require(any(record['path'] == MANIFEST and record['operation'] == 'replace'
                for record in plan['publicFiles']), 'Izdanje mora zamijeniti završni manifest.')
    files = set()
    for entry in payload.rglob('*'):
        require(not entry.is_symlink() and (entry.is_dir() or entry.is_file()),
                'Git izdanje sadrži simboličku poveznicu ili poseban zapis.')
        if entry.is_file():
            files.add(entry.relative_to(payload).as_posix())
    require(files == paths, 'Git izdanje sadrži datoteke izvan manifesta.')
    plan['publicFiles'].sort(key=lambda record: record['path'] == MANIFEST)
    return plan


def apply_git(home, private, web, release, commit, manifest_sha256):
    backups = safe_path(home, 'backups/git-deploy')
    backup = safe_path(backups, commit)
    state = safe_path(backup, 'stanje')
    if state.exists():
        previous = state.read_text()
        if previous == 'OBJAVA':
            return restore(web, backup, read_json(backup / 'plan.json'), 'prekinuta objava')
        require(previous == 'OK', 'Prethodni pokušaj ovog commita zahtijeva provjeru.')
        plan = read_json(backup / 'plan.json')
        require(live_revision(home, web) == plan['revision'], 'Aktivna revizija se promijenila.')
        require(all(digest(safe_path(web, file['path'])) == file['sha256']
                    for file in plan['publicFiles']), 'Aktivne datoteke se razlikuju.')
        return f'OK | već objavljeno {plan["revision"]} | {backup}'

    for pending in backups.glob('*/stanje'):
        require(not pending.is_symlink() and not pending.parent.is_symlink()
                and pending.read_text() != 'OBJAVA',
                f'Prethodna Git objava još nije zaključena: {pending.parent.name}')
    revision = live_revision(home, web)
    plan = git_plan(release, revision, manifest_sha256)
    backup.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=private, prefix='git-staging-') as tmp:
        stage = Path(tmp)
        require(web.stat().st_dev == backup.stat().st_dev == stage.stat().st_dev,
                'Privatne mape i document root moraju biti na istom datotečnom sustavu.')
        for record in plan['publicFiles']:
            name = 'public_html/' + record['path']
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(safe_path(release, name), target)
            require(digest(target) == record['sha256'], f'SHA-256 sadržaja: {name}')
            target.chmod(0o644)
        backup_files(stage, plan, web, backup)
        return activate(stage, web, backup, plan, revision)


def git_main(repository, commit, manifest_sha256):
    require(isinstance(commit, str) and COMMIT.fullmatch(commit), 'Nedostaje točan Git commit.')
    require(isinstance(manifest_sha256, str) and SHA.fullmatch(manifest_sha256),
            'Nedostaje SHA-256 manifesta iz Git commita.')
    home = Path.home().resolve()
    repository = Path(repository)
    require(repository.parent == safe_path(home, 'repositories')
            and repository.is_dir() and not repository.is_symlink(), 'Repozitorij mora biti izvan javnog korijena.')
    release = safe_path(repository, 'deploy/cpanel/release')
    private = safe_path(home, 'dv-deploy')
    private.mkdir(mode=0o700, exist_ok=True)
    with safe_path(private, 'deploy.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = apply_git(home, private, safe_path(home, 'public_html'), release, commit, manifest_sha256)
        except BlockingIOError:
            result = 'STOP | drugo objavljivanje je u tijeku.'
        except ValueError as error:
            result = f'STOP | {error}'
        except (OSError, KeyError, TypeError) as error:
            result = f'STOP | {type(error).__name__} | provjeri Git izdanje, pristup i mrežnu vezu'
        timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
        message = f'{timestamp} | {commit} | {result}\n'
        print(message, end='')
        if result != 'STOP | drugo objavljivanje je u tijeku.':
            with safe_path(private, 'git-deploy.log').open('a') as log:
                log.write(message)
            write_text(safe_path(private, 'status-git-deploy.txt'), message)
        return 0 if result.startswith('OK | ') else 1


def transaction(home, inbox, web, args, backup=None):
    if backup is not None:
        state = backup / 'stanje'
        if state.exists():
            if state.read_text() != 'OBJAVA':
                return None
            return restore(web, backup, read_json(backup / 'plan.json'), 'prekinuta objava')

    revision = live_revision(home, web)
    if args.probe:
        return f'PROBA OK | {revision} | naslovnica, manifest, form-tokens, send'

    source = safe_path(inbox, args.zip)
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent, prefix='staging-') as tmp:
        stage = Path(tmp)
        local_zip = stage / 'release.zip'
        shutil.copyfile(source, local_zip)
        require(digest(local_zip) == args.sha256, 'SHA-256 ZIP-a ne odgovara odobrenoj vrijednosti.')
        backup.mkdir(parents=True, exist_ok=True)
        require(web.stat().st_dev == backup.stat().st_dev == stage.stat().st_dev,
                'Privatne mape i document root moraju biti na istom datotečnom sustavu.')
        with zipfile.ZipFile(local_zip) as archive:
            plan, expected = patch_plan(archive, revision)
            stage_files(archive, expected, stage, plan, web, backup)
        return activate(stage, web, backup, plan, revision)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--probe', action='store_true')
    action.add_argument('--apply', action='store_true')
    action.add_argument('--apply-git', metavar='REPOSITORY')
    parser.add_argument('--commit')
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--zip')
    parser.add_argument('--sha256')
    args = parser.parse_args()
    if args.apply:
        require(args.zip and NAME.fullmatch(args.zip) and args.zip.endswith('.zip')
                and args.sha256 and SHA.fullmatch(args.sha256),
                '--apply zahtijeva naziv ZIP-a i odobreni SHA-256.')
    os.umask(0o077)
    if args.apply_git:
        return git_main(args.apply_git, args.commit, args.manifest_sha256)
    private = Path(__file__).absolute().parent
    home = private.parent
    require(private.name == 'dv-deploy' and not private.is_symlink(), 'Skripta mora biti u privatnoj mapi dv-deploy.')
    inbox = safe_path(home, 'releases/deploy-inbox')
    web = safe_path(home, 'public_html')
    with (private / 'deploy.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        backup = safe_path(home, f'backups/zip-deploy/{args.sha256}') if args.apply else None
        stop = private / f'{args.sha256}.stop' if args.apply else None
        if stop is not None and stop.exists():
            return
        failed = False
        try:
            result = transaction(home, inbox, web, args, backup)
        except ValueError as error:
            # JSONDecodeError text contains locations, never the received body.
            result = f'STOP | {error}'
            failed = True
        except (OSError, KeyError, TypeError, zipfile.BadZipFile) as error:
            result = f'STOP | {type(error).__name__} | provjeri ZIP, pristup i mrežnu vezu'
            failed = True
        if result is not None:
            timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            message = f'{timestamp} | {result}\n'
            with (private / 'deploy.log').open('a') as log:
                log.write(message)
            report = inbox / 'status-deploy.txt'
            write_text(report, message)
            report.chmod(0o644)
            if failed and stop is not None:
                write_text(stop, message)


if __name__ == '__main__':
    raise SystemExit(main())
