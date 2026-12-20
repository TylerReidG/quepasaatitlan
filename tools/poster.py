#!/usr/bin/env python3
"""Qué Pasa: turns one downloaded poster picture into a small, safe JPEG for the site.

    python3 -I tools/poster.py <downloaded file> <repository root> <Drive file id>

Writes posters/<id with only letters, digits and hyphens>.jpg (longest side 1000 px) and prints that path, or prints
"SKIP <why>" and exits 1 when the file is not a JPEG, PNG or WebP picture, is larger than 12 MB, or is tiny.
"""
import os, re, sys
from PIL import Image


def main():
    src, root, fid = sys.argv[1], sys.argv[2], sys.argv[3]
    safe = re.sub(r'[^A-Za-z0-9-]', '', fid)
    if not safe:
        print('SKIP no usable id'); sys.exit(1)
    try:
        if os.path.getsize(src) > 12_000_000:
            raise ValueError('larger than 12 MB')
        im = Image.open(src); im.load()
        if im.format not in ('JPEG', 'PNG', 'WEBP'):
            raise ValueError('not a JPEG, PNG or WebP picture')
        if im.width < 200 or im.height < 200:
            raise ValueError('too small')
        im = im.convert('RGB'); im.thumbnail((1000, 1000))
        os.makedirs(os.path.join(root, 'posters'), exist_ok=True)
        out = 'posters/' + safe + '.jpg'
        im.save(os.path.join(root, out), 'JPEG', quality=80)
        print(out)
    except Exception as e:
        print('SKIP', e); sys.exit(1)


if __name__ == '__main__':
    main()
