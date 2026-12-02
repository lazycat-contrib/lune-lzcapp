"""Reconcile the latest LUNE Release with the LazyCat review queue and public store."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PACKAGE = 'community.lazycat.app.lune'
APP_ID = 7305
REPO = 'lazycat-contrib/lune-lzcapp'
STABLE = r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def github(path, *args):
    data = subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}', *args], timeout=90)
    return json.loads(data)


def get_optional(url, headers=()):
    # curl retries transient HTTP errors. Only a final 404 denotes absence.
    response = subprocess.check_output(['curl', '-qsS', '--proto', '=https', '--retry', '2',
                                        '--max-time', '25', '--header', '@-', '--write-out', '\n%{http_code}', url],
                                       input=''.join(line + '\n' for line in headers).encode(), timeout=90)
    body, code = response.rsplit(b'\n', 1)
    if code == b'404':
        return None
    require(code == b'200', f'GET {url} returned HTTP {code.decode()}')
    return json.loads(body)


def developer_headers():
    token = os.environ['LZC_API_TOKEN']
    require(token.strip() and '\n' not in token, 'Missing or invalid developer API token')
    return [f'X-API-Token: {token}']


def application_exists():
    response = get_optional('https://appstore.api.lazycat.cloud/sdk/v3/developer/app/check/exist?package=' + PACKAGE,
                            developer_headers())
    require(isinstance(response, dict), 'Application existence check returned no record')
    if 'errorCode' in response:
        require(type(response['errorCode']) is int and response['errorCode'] == 0, 'Developer API existence check failed')
    data = response.get('data', response)
    require(isinstance(data, dict) and type(data.get('exist')) is bool, 'Expected explicit developer existence flag')
    return data['exist']


def waiting_review():
    response = get_optional(f'https://appstore.api.lazycat.cloud/sdk/v3/developer/app/{PACKAGE}/review/waiting',
                            developer_headers())
    if response is None:
        return None
    data = response['data']
    require(type(response['errorCode']) is int and response['errorCode'] == 0 and type(data['app_id']) is int and data['app_id'] > 0
            and data['version'].get('package', PACKAGE if data['app_id'] == APP_ID else None) == PACKAGE
            and type(data['id']) is int and data['id'] > 0, 'Unexpected application or review ID')
    version = data['version']['name']
    require(isinstance(version, str) and re.fullmatch(r'[0-9A-Za-z.\-+]+', version), 'Invalid waiting version')
    result = {'application_id': data['app_id'], 'review_id': data['id'], 'pending_version': version}
    sha = data['version'].get('pkg_hash')
    if sha:
        require(re.fullmatch(r'[0-9a-fA-F]{64}', sha), 'Invalid pending package hash')
        result['pending_digest'] = 'sha256:' + sha.lower()
    return result


def public_release():
    app = get_optional(f'https://dl.lazycat.cloud/appstore/metarepo/zh/v3/app_{PACKAGE}.json')
    if app is None:
        return None
    version = app['version']
    require(type(app['id']) is int and app['id'] > 0 and app['package'] == version['package'] == PACKAGE
            and version['app_id'] == app['id'] and re.fullmatch(STABLE, version['name'])
            and re.fullmatch(r'[0-9a-fA-F]{64}', version['pkg_hash']), 'Unexpected public app identity, version or hash')
    return {'application_id': app['id'], 'version': version['name'], 'digest': 'sha256:' + version['pkg_hash'].lower()}


def latest():
    release = github('releases/latest')
    tag = release['tag_name']
    require(not release['draft'] and not release['prerelease'] and re.fullmatch('v' + STABLE, tag),
            'Expected a stable published Release')
    name = f'{PACKAGE}-{tag}.lpk'
    url = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
    assets = [a for a in release['assets'] if a['name'] == name and a['browser_download_url'] == url]
    require(len(assets) == 1 and re.fullmatch(r'sha256:[0-9a-f]{64}', assets[0]['digest']), 'Invalid Release asset')
    commit = github('commits/' + tag)['sha']
    require(re.fullmatch(r'[0-9a-f]{40}', commit), 'Invalid release commit')
    return tag, commit, assets[0]['digest']


def context(tag):
    return f'lazycat/official-submission/{tag}'


def has_receipt(tag, commit, digest):
    pages = github(f'commits/{commit}/statuses?per_page=100', '--paginate', '--slurp')
    matches = [s for page in pages for s in page if s['context'] == context(tag)]
    for status in matches:
        require(status['description'] == digest and status['state'] == 'success',
                'Stored submission receipt conflicts with the Release asset')
    return bool(matches)


def record(tag, commit, digest):
    # A commit status survives run/log expiry and also works with immutable Releases.
    if has_receipt(tag, commit, digest):
        return
    url = f'https://github.com/{REPO}/actions/runs/' + os.environ['GITHUB_RUN_ID']
    status = github(f'statuses/{commit}', '-f', 'state=success', '-f', 'context=' + context(tag),
                    '-f', 'description=' + digest, '-f', 'target_url=' + url)
    require(status['context'] == context(tag) and status['description'] == digest and status['state'] == 'success',
            'Failed to persist submission receipt')


def verdict(tag, requested, review, online, recorded):
    version = tag[1:]
    if requested and requested != tag:
        return 'superseded'
    if online == version:
        return 'online'
    if online and tuple(map(int, online.split('.'))) > tuple(map(int, version.split('.'))):
        return 'newer-online'
    if review and review['pending_version'] == version:
        return 'in-review'
    if recorded:
        return 'submitted'
    if review:
        return 'awaiting-submission'
    if tag == 'v0.1.0':
        return 'historical'
    return 'ready'


def summary(data):
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    print(text)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a') as report:
            print(f'`{text}`\n', file=report)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('review', 'inspect', 'record', 'exists'))
    args = parser.parse_args()
    if args.operation == 'exists':
        exists = application_exists()
        summary({'package': PACKAGE, 'developer_application_exists': exists})
        with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
            print('exists=' + str(exists).lower(), file=output)
        return
    if args.operation == 'record':
        tag, commit, digest = (os.environ[key] for key in ('TAG', 'COMMIT', 'DIGEST'))
        require(re.fullmatch('v' + STABLE, tag) and re.fullmatch(r'[0-9a-f]{40}', commit)
                and re.fullmatch(r'sha256:[0-9a-f]{64}', digest), 'Invalid receipt identifiers')
        record(tag, commit, digest)
        summary({'package': PACKAGE, 'version': tag[1:], 'state': 'submitted', 'sha256': digest})
        return
    review = waiting_review()
    if args.operation == 'review':
        summary({'package': PACKAGE, 'historical_application_id': APP_ID, 'pending_version': None, **(review or {})})
        return
    tag, commit, digest = latest()
    if os.getenv('REQUESTED_TAG') == tag and 'EXPECTED_COMMIT' in os.environ:
        require((commit, digest) == (os.environ['EXPECTED_COMMIT'], os.environ['EXPECTED_DIGEST']),
                'Latest tag or asset changed during verification')
    public = public_release()
    online = public['version'] if public else None
    if online == tag[1:]:
        require(public['digest'] == digest, 'Official catalog hash differs for the same Release version')
    if review and review['pending_version'] == tag[1:] and 'pending_digest' in review:
        require(review['pending_digest'] == digest, 'Official review hash differs for the same Release version')
    recorded = has_receipt(tag, commit, digest)
    state = verdict(tag, os.getenv('REQUESTED_TAG'), review, online, recorded)
    # Seeing this exact version already in the queue is independent evidence of submission.
    if state == 'in-review' and not recorded and tag != 'v0.1.0':
        record(tag, commit, digest)
        recorded = True
    summary({'package': PACKAGE, 'historical_application_id': APP_ID, 'online_application_id': public['application_id'] if public else None,
             'latest': tag, 'sha256': digest,
             'online_version': online, 'online_digest': public['digest'] if public else None,
             'receipt': recorded, 'state': state, **(review or {})})
    if 'GITHUB_OUTPUT' in os.environ:
        with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
            print(f'state={state}\ntag={tag}\ncommit={commit}\ndigest={digest}', file=output)


if __name__ == '__main__':
    try:
        run()
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
