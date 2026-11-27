#!/usr/bin/env python3
"""Migrate personal CCT/CNI instrument IDs to the upstream catalogue, offline.

Chip-data signatures identify the engine independently of its old numeric ID.
Only Type lines change; FX are serialized by name. No runtime compatibility
mode is installed. ZIP samples and other members remain byte-identical.
"""
import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

SECTION = re.compile(rb'(?m)^### Instrument [^\r\n]*\r?\n')
TYPE = re.compile(rb'(?m)^- Type: ([0-9]+)(\r?\n|$)')
ENGINES = ((b'- SQ80 identity: ', {28, 34}, 34, 'SQ80'),
           (b'- Sound bank: ', {28, 30}, 28, 'SoundFont'),
           (b'- Input source: ', {30, 31}, 30, 'Audio In'),
           (b'- Layer: ', {31, 32}, 31, 'Layer'))
SUFFIXES = {'.cct', '.cni', '.zip'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def migrate_text(data):
    if not re.match(rb'# (?:ChooChooTracker|ChipNomad) (?:Module|Instrument)(?: |\r?\n)', data):
        raise ValueError('Not a recognized tracker song or instrument')
    edits = []
    sections = list(SECTION.finditer(data))
    for section in sections:
        start = section.end()
        end_match = re.search(rb'(?m)^#{1,3} ', data[start:])
        end = start + end_match.start() if end_match else len(data)
        block = data[start:end]
        types = list(TYPE.finditer(block))
        if len(types) != 1:
            raise ValueError('Instrument section must have exactly one Type')
        old = int(types[0][1])
        signatures = [(allowed, new, name) for sig, allowed, new, name in ENGINES
                      if re.search(rb'(?m)^' + re.escape(sig), block)]
        if len(signatures) > 1:
            raise ValueError('Ambiguous instrument chip-data signatures')
        if not signatures:
            if old == 34:
                raise ValueError('Type 34 lacks an SQ80 signature')
            continue
        allowed, new, name = signatures[0]
        if old not in allowed:
            raise ValueError('Unexpected %s instrument ID %d' % (name, old))
        if old != new:
            match = types[0]
            edits.append({'start': start + match.start(1), 'end': start + match.end(1),
                          'before': old, 'after': new, 'engine': name})
    result = data
    for edit in reversed(edits):
        result = result[:edit['start']] + str(edit['after']).encode() + result[edit['end']:]
    return result, edits

def migrate_bytes(data, depth=0):
    if not data.startswith(b'PK'):
        return migrate_text(data)
    if depth > 4:
        raise ValueError('Nested archive depth exceeded')
    changes = []
    replacements = {}
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        entries = source.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)) or any(e.flag_bits & 1 for e in entries):
            raise ValueError('Duplicate or encrypted archive members')
        for entry in entries:
            suffix = Path(entry.filename).suffix.lower()
            if entry.is_dir() or suffix not in {'.cct', '.cni'}:
                continue
            original = source.read(entry)
            converted, edits = migrate_bytes(original, depth + 1)
            if edits:
                replacements[entry.filename] = converted
                changes.append({'member': entry.filename, 'edits': edits})
        if not changes:
            return data, []
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as target:
            target.comment = source.comment
            for entry in entries:
                target.writestr(copy.copy(entry), replacements.get(entry.filename, source.read(entry)))
        result = output.getvalue()
        with zipfile.ZipFile(io.BytesIO(result)) as check:
            if check.namelist() != names or check.testzip() is not None:
                raise ValueError('Archive verification failed')
            for entry in entries:
                expected = replacements.get(entry.filename, source.read(entry))
                if check.read(entry.filename) != expected:
                    raise ValueError('Unrelated archive data changed')
        return result, changes

def paths(roots):
    seen = set()
    for root in roots:
        root = Path(root)
        candidates = [root] if root.is_file() else root.rglob('*')
        for path in candidates:
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SUFFIXES:
                continue
            if any(part in {'.git', 'OFFformat'} for part in path.parts):
                continue
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            if path.suffix.lower() == '.zip':
                try:
                    with zipfile.ZipFile(path) as archive:
                        if not any(Path(n).suffix.lower() in {'.cct', '.cni'} for n in archive.namelist()):
                            continue
                except zipfile.BadZipFile:
                    continue
            yield path.resolve()

def scan(roots):
    report = {'format': 'upstream-1.0.26-sq80-34', 'scanned': 0, 'changes': [], 'errors': []}
    for path in paths(roots):
        report['scanned'] += 1
        try:
            original = path.read_bytes()
            converted, edits = migrate_bytes(original)
            if edits:
                report['changes'].append({'path': str(path), 'before': sha(original),
                                          'after': sha(converted), 'edits': edits})
        except Exception as error:
            report['errors'].append({'path': str(path), 'error': str(error)})
    return report

def apply(report, rollback):
    if report['errors']:
        raise ValueError('Resolve scan errors before applying')
    rollback = Path(rollback)
    rollback.mkdir(parents=True, exist_ok=False)
    prepared = []
    for index, item in enumerate(report['changes']):
        path = Path(item['path'])
        original = path.read_bytes()
        if sha(original) != item['before']:
            raise ValueError('File changed after scan: ' + str(path))
        converted, edits = migrate_bytes(original)
        if sha(converted) != item['after'] or edits != item['edits']:
            raise ValueError('Migration differs from reviewed plan')
        backup = rollback / ('%05d%s' % (index, path.suffix))
        shutil.copy2(path, backup)
        if sha(backup.read_bytes()) != item['before']:
            raise ValueError('Rollback hash mismatch')
        item['rollback'] = backup.name
        prepared.append((path, converted, item))
    (rollback / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    for path, converted, item in prepared:
        if sha(path.read_bytes()) != item['before']:
            raise ValueError('File changed during migration')
        temporary = path.with_name(path.name + '.format-update')
        with temporary.open('xb') as output:
            output.write(converted)
            output.flush()
            os.fsync(output.fileno())
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
        if sha(path.read_bytes()) != item['after']:
            raise ValueError('Installed migration hash mismatch')
    (rollback / 'complete.json').write_text(json.dumps({'files': len(prepared), 'verified': True})+'\n')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roots', nargs='*', type=Path)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--rollback', type=Path)
    args = parser.parse_args()
    if args.apply:
        if not args.rollback or args.roots:
            parser.error('--apply requires --rollback and an existing report, without roots')
        report = json.loads(args.report.read_text())
        apply(report, args.rollback)
    else:
        report = scan(args.roots)
        args.report.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'scanned':report['scanned'],'changed_files':len(report['changes']),
                      'errors':report['errors'],'applied':args.apply}))

if __name__ == '__main__':
    main()
