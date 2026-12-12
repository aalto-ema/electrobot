"""Run from the checkout using the project Python environment."""
import json
import os
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from electrobot.rectangular_rack import export
from preview import preview


def main():
    d = json.loads((HERE/'dimensions.json').read_text(encoding='utf-8'))
    holder = json.loads((HERE.parent/'fixed-contact-prototype/dimensions.json').read_text(encoding='utf-8'))
    manifest = export(d, holder, HERE)
    preview(HERE, d, holder, manifest)
    files = [*manifest['files'], 'dimensions.json', 'manifest.json', 'assembly-preview.png', 'README.md']
    with zipfile.ZipFile(HERE.parent/'rectangular-rack-print-files.zip', 'w') as archive:
        for name in sorted(files):
            entry = zipfile.ZipInfo(f'{HERE.name}/{name}')
            archive.writestr(entry, (HERE/name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    print(manifest['geometry_id'], *manifest['files'])


if __name__ == '__main__':
    main()
