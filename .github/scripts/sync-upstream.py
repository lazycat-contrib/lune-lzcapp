"""Promote a published LUNE release to a tagged LazyCat package."""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen


UPSTREAM = 'ca-x/lune'
RELEASE_REPO = 'ca-x/lune-web'
REPOSITORY = 'lazycat-contrib/lune-lzcapp'
PACKAGE = Path('package.yml')
DOCKERFILE = Path('runtime/Dockerfile')
CACHE_DOCKERFILE = Path('cache/Dockerfile')
MANIFEST = Path('lzc-manifest.yml')
VERSION = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
PACKAGE_VERSION = re.compile(r'^version: ([^\n]+)$', re.MULTILINE)
DIGEST = r'sha256:[0-9a-f]{64}'
LAZYCAT_IMAGE = r'registry\.lazycat\.cloud/(?:[a-z0-9._-]+/)*[a-z0-9._-]+(?::[\w.-]+)?(?:@' + DIGEST + r')?'
ARCHIVES = {'lune-linux-amd64.tar.gz', 'lune-linux-arm64.tar.gz'}
PLUGIN_PAGES = 'lune-plugin-pages.tar.gz'
MANIFEST_TYPES = ('application/vnd.oci.image.index.v1+json, '
                  'application/vnd.docker.distribution.manifest.list.v2+json')


def invoke(*args, timeout=120):
    return subprocess.check_output(args, timeout=timeout)


def copy_image(source):
    copier = Path(os.environ['RUNNER_TEMP']) / 'lune-copy-image'
    image = invoke(copier, source, timeout=510).decode('ascii').strip()
    if not re.fullmatch(LAZYCAT_IMAGE, image, re.ASCII):
        raise ValueError(f'Unexpected LazyCat registry reference for {source}')
    return image


def set_service_image(manifest, service, image):
    image_line = rf'(^  {re.escape(service)}:\n    image: )[^\n]+$'
    updated, count = re.subn(image_line, lambda match: match[1] + image, manifest,
                             flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f'Expected one image for the {service} service')
    return updated


def version(value):
    if not isinstance(value, str) or len(value) > 127 or not re.fullmatch(VERSION, value):
        raise ValueError('Expected a stable semantic version')
    return tuple(map(int, value.split('.')))


def latest_release():
    release = json.loads(invoke('gh', 'api', f'repos/{RELEASE_REPO}/releases/latest'))
    tag = release['tag_name']
    if not tag.startswith('v') or release['draft'] or release['prerelease'] or not release['published_at']:
        raise ValueError('Expected a published stable upstream release')
    version(tag[1:])
    expected_tag = os.environ.get('EXPECTED_TAG', '')
    if expected_tag and tag != expected_tag:
        raise ValueError(f'Latest upstream release is {tag}, expected {expected_tag}')
    return release


def verify_release_assets(release):
    names = ARCHIVES | {'SHA256SUMS'}
    if any(asset['name'] == PLUGIN_PAGES for asset in release['assets']):
        names.add(PLUGIN_PAGES)
    assets = [asset for asset in release['assets'] if asset['name'] in names]
    if len(assets) != len(names) or {asset['name'] for asset in assets} != names:
        raise ValueError('Expected the upstream checksums and both Linux archives')
    for asset in assets:
        if asset['state'] != 'uploaded' or not re.fullmatch(DIGEST, asset['digest'] or ''):
            raise ValueError('An upstream release asset is incomplete')
    digests = {asset['name']: asset['digest'] for asset in assets}
    text = invoke('gh', 'release', 'download', release['tag_name'], '--repo', RELEASE_REPO,
                  '--pattern', 'SHA256SUMS', '--output', '-')
    if digests['SHA256SUMS'] != 'sha256:' + hashlib.sha256(text).hexdigest():
        raise ValueError('Upstream checksum file differs from its GitHub digest')
    checksums = {f"{digests[name].removeprefix('sha256:')}  {name}" for name in names - {'SHA256SUMS'}}
    if sorted(text.decode('ascii').splitlines()) != sorted(checksums):
        raise ValueError('Upstream archive checksums differ from their GitHub digests')


def image_digest(tag):
    with urlopen(f'https://ghcr.io/token?scope=repository:{UPSTREAM}:pull', timeout=20) as response:
        token = json.load(response)['token']
    digests = set()
    for alias in (tag, tag[1:]):
        url = f'https://ghcr.io/v2/{UPSTREAM}/manifests/{alias}'
        with urlopen(Request(url, headers={
            'Accept': MANIFEST_TYPES, 'Authorization': f'Bearer {token}',
        }), timeout=20) as response:
            raw = response.read(256 * 1024 + 1)
            digest = 'sha256:' + hashlib.sha256(raw).hexdigest()
            if len(raw) > 256 * 1024 or digest != response.headers.get('Docker-Content-Digest'):
                raise ValueError('The GHCR image index failed digest verification')
        platforms = {(entry['platform']['os'], entry['platform']['architecture'])
                     for entry in json.loads(raw)['manifests']}
        if not {('linux', 'amd64'), ('linux', 'arm64')} <= platforms:
            raise ValueError('Expected both Linux architectures in the GHCR image index')
        digests.add(digest)
    if len(digests) != 1:
        raise ValueError('The GHCR version aliases point to different image indexes')
    return digests.pop()


def tagged(tag):
    result = subprocess.run(['git', 'ls-remote', '--exit-code', 'origin', f'refs/tags/{tag}'],
                            stdout=subprocess.DEVNULL, timeout=90)
    if result.returncode == 2:
        return False
    result.check_returncode()
    return True


def dispatch(tag):
    runs = json.loads(invoke('gh', 'run', 'list', '--repo', REPOSITORY, '--workflow', 'lazycat.yml',
                             '--branch', tag, '--limit', '10', '--json', 'headBranch,status,conclusion,databaseId'))
    runs = [run for run in runs if run['headBranch'] == tag]
    if any(run['status'] != 'completed' or run['conclusion'] == 'success' for run in runs):
        print(f'The publisher for {tag} is running or has already succeeded.')
    elif not runs:
        invoke('gh', 'workflow', 'run', 'lazycat.yml', '--repo', REPOSITORY, '--ref', tag)
        print(f'Dispatched the LazyCat publisher for {tag}.')
    elif runs[0]['conclusion'] == 'failure':
        run = str(runs[0]['databaseId'])
        detail = json.loads(invoke('gh', 'api', f'repos/{REPOSITORY}/actions/runs/{run}'))
        if detail['run_attempt'] == 1:
            invoke('gh', 'run', 'rerun', run, '--repo', REPOSITORY, '--failed')
            print(f'Retried the failed LazyCat jobs for {tag}.')
        else:
            print(f'The publisher for {tag} still needs attention after its retry.')
    else:
        print(f'The publisher for {tag} ended with {runs[0]["conclusion"]}.')


def sync():
    release = latest_release()
    tag = release['tag_name']
    candidate = tag[1:]
    package = PACKAGE.read_text()
    versions = PACKAGE_VERSION.findall(package)
    if len(versions) != 1:
        raise ValueError('Expected one package version')
    current = version(versions[0])
    latest = version(candidate)
    if latest < current:
        print(f'The LazyCat package version {versions[0]} is already newer than {tag}.')
        return

    pin = DOCKERFILE.read_text()
    image = re.fullmatch(rf'FROM ghcr\.io/{UPSTREAM}:({VERSION})@{DIGEST}\n', pin)
    if not image:
        raise ValueError('Expected a versioned and digest-pinned LUNE runtime image')
    exists = tagged(tag)
    if latest == current:
        if not exists or candidate != image[1]:
            print(f'The LazyCat package already uses version {candidate}.')
            return
        invoke('git', 'fetch', '--depth=1', 'origin', f'refs/tags/{tag}')
        tagged_package = invoke('git', 'show', f'FETCH_HEAD:{PACKAGE}').decode()
        if (PACKAGE_VERSION.findall(tagged_package) != [candidate] or
                invoke('git', 'show', f'FETCH_HEAD:{DOCKERFILE}').decode() != pin):
            raise ValueError('The existing tag and default branch have different release pins')
    else:
        if exists:
            raise ValueError(f'The LazyCat tag {tag} is already in use')
        verify_release_assets(release)
        digest = image_digest(tag)
        runtime_source = f'ghcr.io/{UPSTREAM}:{candidate}@{digest}'
        cache_pin = re.fullmatch(rf'FROM apache/kvrocks:{VERSION}@({DIGEST})\n',
                                 CACHE_DOCKERFILE.read_text())
        if not cache_pin:
            raise ValueError('Expected a versioned and digest-pinned Kvrocks image')
        manifest = MANIFEST.read_text()
        manifest = set_service_image(manifest, 'lune', copy_image(f'ghcr.io/{UPSTREAM}@{digest}'))
        manifest = set_service_image(manifest, 'lune-kvrocks',
                                     copy_image(f'docker.io/apache/kvrocks@{cache_pin[1]}'))
        PACKAGE.write_text(PACKAGE_VERSION.sub(f'version: {candidate}', package))
        DOCKERFILE.write_text(f'FROM {runtime_source}\n')
        MANIFEST.write_text(manifest)
        invoke('git', 'add', str(PACKAGE), str(DOCKERFILE), str(MANIFEST))
        invoke('git', 'commit', '-m', f'Publish LUNE {candidate} for LazyCat')
        invoke('git', 'tag', '-a', tag, '-m', f'LazyCat package for LUNE {candidate}')
        invoke('git', 'push', '--atomic', 'origin', 'HEAD:refs/heads/main', f'refs/tags/{tag}')
        print(f'Pinned {tag} to {digest} and pushed the package tag.')
    dispatch(tag)


if __name__ == '__main__':
    try:
        sync()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
