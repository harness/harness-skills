#!/bin/sh
set -eu

# Run only inside the isolated FME environment. Environment update promotes a
# new snapshot only after every installation and smoke check succeeds.

python3 - <<'PY'
import hashlib
import os
import pathlib
import shutil
import tarfile
import tempfile
import urllib.request

artifacts = [
    (
        'https://github.com/harness/cli/releases/download/v3.16.0/harness-core_3.16.0_linux_amd64.tar.gz',
        '58139b20990cf18d194ee519bdabff323bf908d170c6cbbe71a439fecdcf1fe5',
        'harness',
    ),
    (
        'https://artifacts.augmentcode.com/s/SBwZfvhChJk9SqkzJ5iBK4EVji7XpzDcUGN9Yh1R5j4/codepulse-linux-amd64.tar.gz',
        '6fd6bf917e6cef66fea4f23e61ffa74301c07c6cc48700671ca2992e2c583b5f',
        'codepulse',
    ),
    (
        'https://artifacts.augmentcode.com/s/cvMNq7JI1DXFfXwqD1IcBJ2BwlW8w4l8Lz5UZd-jymY/codepulse-wiki-linux-amd64.tar.gz',
        'e268bb16163827d70beebb4b0aee509a999aef94b1364cbe44081e4f62368354',
        'codepulse-wiki',
    ),
    (
        'https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz',
        '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb',
        'gitleaks',
    ),
]

work = pathlib.Path(tempfile.mkdtemp(prefix='fme-isolated-tools-'))
try:
    staged = work / 'staged'
    staged.mkdir()
    for url, expected_sha, member_name in artifacts:
        request = urllib.request.Request(url, headers={'User-Agent': 'curl/8.0'})
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = response.read()
        actual_sha = hashlib.sha256(payload).hexdigest()
        if actual_sha != expected_sha:
            raise SystemExit(f'checksum mismatch for {member_name}: {actual_sha}')
        archive_path = work / f'{member_name}.tar.gz'
        archive_path.write_bytes(payload)
        with tarfile.open(archive_path, mode='r:gz') as archive:
            source = archive.extractfile(archive.getmember(member_name))
            if source is None:
                raise SystemExit(f'cannot extract {member_name}')
            target = staged / member_name
            with target.open('wb') as output:
                output.write(source.read())
        target.chmod(0o755)
        print(f'verified {member_name} sha256={actual_sha}')

    for member_name in ['harness', 'codepulse', 'codepulse-wiki', 'gitleaks']:
        destination = pathlib.Path('/usr/local/bin') / member_name
        temporary = destination.with_name(destination.name + f'.{os.getpid()}.tmp')
        shutil.copyfile(staged / member_name, temporary)
        temporary.chmod(0o755)
        os.replace(temporary, destination)
finally:
    shutil.rmtree(work)
PY

harness --version | grep 'harness version 3.16.0'
test "$(codepulse --version)" = 'v2026.12.19'
test "$(codepulse-wiki version)" = 'v2026.12.19'
gitleaks version | grep '8.30.1'

npm install --global @playwright/test@1.66.1
playwright install chromium
playwright --version | grep '1.66.1'

NODE_PATH="$(npm root -g)" node <<'JS'
const { chromium } = require('@playwright/test');
(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage();
    await page.setContent('<html><body><div id="result">isolated-browser-ok</div></body></html>');
    const text = await page.textContent('#result');
    if (text !== 'isolated-browser-ok') throw new Error(`unexpected rendered text: ${text}`);
    console.log(`chromium smoke passed: ${browser.version()}`);
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
JS
