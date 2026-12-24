"""Build both installation formats with their license notices, using only Python."""
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'nbchem-exam-design'


def build():
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    files = {path.relative_to(SKILL).as_posix(): path for path in SKILL.rglob('*')
             if path.is_file() and not path.is_symlink()
             and path.suffix in {'.md', '.py', '.swift', '.png', '.csv', '.json',
                                 '.yaml', '.docx', '.sh'}
             and not any(p.startswith('.') for p in path.relative_to(SKILL).parts)}
    for name in ('LICENSE', 'LICENSES/MIT.txt', 'LICENSES/CC-BY-4.0.txt'):
        files[name] = ROOT / name
    if 'SKILL.md' not in files:
        raise FileNotFoundError(SKILL / 'SKILL.md')
    archive = output / (SKILL.name + '.skill')
    with ZipFile(archive, 'w') as z:
        for name, path in sorted(files.items()):
            info = ZipInfo(f'{SKILL.name}/{name}', (2026, 12, 24, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if path.suffix == '.sh' else 0o100644) << 16
            z.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    data = archive.read_bytes()
    copy = archive.with_suffix('.zip')
    copy.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    checksums = ''.join(f'{digest}  {file.name}\n' for file in (archive, copy))
    (output / 'SHA256SUMS').write_text(checksums, encoding='ascii')
    print(checksums, end='')


if __name__ == '__main__':
    build()
