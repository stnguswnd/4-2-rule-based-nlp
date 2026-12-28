"""Create and validate a human review checklist without inventing approval."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


def review_status(checklist, gold_paths):
    """Verify the two annotation files against one snapshot of the checklist."""
    payload = Path(checklist).read_bytes()
    rows = list(csv.DictReader(io.StringIO(payload.decode('utf-8-sig'), newline='')))
    records = [json.loads(line) for path in gold_paths
               for line in Path(path).read_text(encoding='utf8').splitlines() if line.strip()]
    by_id = {r['id']: r for r in records}
    ids = {r['id'] for r in rows}
    if (not rows or len(by_id) != len(records) or len(ids) != len(rows)
            or ids != set(by_id) or not all(key.strip() for key in ids)):
        raise ValueError('checklist and annotation IDs must be unique and identical')
    approved = 0
    for row in rows:
        record = by_id[row['id']]
        if (row['status'] == 'approved' and row['reviewer'].strip() and row['reviewed_at'].strip()
                and record.get('human_reviewed') is True
                and record.get('reviewed_by') == row['reviewer']
                and record.get('reviewed_at') == row['reviewed_at']):
            approved += 1
    return approved, len(rows), hashlib.sha256(payload).hexdigest()


def main():
    """Require explicit human approval for every authored benchmark and challenge row."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init',action='store_true')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--file',type=Path,default=Path('local/extraction_review.csv'))
    args=parser.parse_args()
    paths = [Path('tests') / name for name in ('gold_extraction.jsonl','challenge_extraction.jsonl')]
    if args.init and not args.file.exists():
        ids=[json.loads(line)['id'] for path in paths
             for line in path.read_text(encoding='utf8').splitlines() if line]
        args.file.parent.mkdir(parents=True,exist_ok=True)
        with args.file.open('w',encoding='utf8',newline='') as handle:
            writer=csv.DictWriter(handle,fieldnames=['id','status','reviewer','reviewed_at','notes'])
            writer.writeheader()
            writer.writerows({'id':identifier,'status':'pending','reviewer':'','reviewed_at':'','notes':''} for identifier in ids)
    if args.check:
        approved, total, _ = review_status(args.file, paths)
        pending = total - approved
        print(json.dumps({'total':total,'approved':approved,'pending':pending,'state':'MANUAL' if pending else 'PASS'}))
        raise SystemExit(2 if pending else 0)
    print(f'Checklist: {args.file}')


if __name__=='__main__':
    main()
