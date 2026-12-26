"""Build one NBchem skill and its byte-identical .skill alias from the public file list."""
import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from stat import S_IFREG
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills' / 'nbchem-exam-design'
MANIFEST = ROOT / 'tools' / 'skill-files.txt'
EXECUTABLES = ROOT / 'tools' / 'skill-executables.txt'


def files():
    """Never collect teachers' local papers, caches or credentials by walking the folder."""
    names = MANIFEST.read_text(encoding='utf-8').splitlines()
    if 'SKILL.md' not in names or len(set(n.casefold() for n in names)) != len(names):
        raise ValueError('Missing SKILL.md or duplicate path in skill-files.txt')
    # Keep the upstream ZIP entry order and modes even on a Windows checkout.
    executable = set(EXECUTABLES.read_text(encoding='utf-8').splitlines())
    if not executable.issubset(names):
        raise ValueError('Executable path not present in skill-files.txt')
    for name in names:
        p = PurePosixPath(name)
        if (not p.parts or p.is_absolute() or p.as_posix() != name
                or any(part.startswith('.') for part in p.parts)
                or any(c in name for c in '\\:*?"<>|')):
            raise ValueError(f'Invalid package path {name!r}')
        f = SKILL / name
        if not f.is_file() or f.resolve() != SKILL.resolve() / name:
            raise ValueError(f'Missing or redirected source {name!r}')
        yield name, f, 0o755 if name in executable else 0o644


def build():
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        temp = Path(temp)
        archive = temp / (SKILL.name + '.zip')
        with ZipFile(archive, 'w') as z:
            for name, path, mode in files():
                entry = ZipInfo(f'{SKILL.name}/{name}', (2026, 12, 26, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = (S_IFREG | mode) << 16
                z.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=6)
        with ZipFile(archive) as z:
            if z.testzip() is not None:
                raise ValueError('Invalid archive')
        data = archive.read_bytes()
        alias = archive.with_suffix('.skill')
        alias.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        sums = ''.join(f'{digest}  {p.name}\n' for p in [alias, archive])
        checksum = temp / 'SHA256SUMS'
        checksum.write_bytes(sums.encode('ascii'))
        version = re.search(r'^VERSION = "([0-9]+[.][0-9]+[.][0-9]+)"$', (SKILL / "scripts/nbflow/__init__.py").read_text(encoding="utf-8"), re.M)
        if not version:
            raise ValueError("Missing stable package version")
        meta = temp / "version.json"
        info = {"name": SKILL.name, "version": version[1], "sha256": digest}
        meta.write_bytes((json.dumps(info, separators=(",", ":")) + "\n").encode("ascii"))
        for p in [alias, archive, checksum, meta]:
            p.replace(output / p.name)
        print(sums, end='')


if __name__ == '__main__':
    build()
