"""Create and validate a human review checklist without inventing approval."""
import argparse
import csv
import json
from pathlib import Path


def main():
    """Require explicit human approval for every authored benchmark and challenge row."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init',action='store_true')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--file',type=Path,default=Path('local/extraction_review.csv'))
    args=parser.parse_args()
    ids=[json.loads(line)['id'] for name in ('gold_extraction.jsonl','challenge_extraction.jsonl')
         for line in (Path('tests')/name).read_text(encoding='utf8').splitlines() if line]
    if args.init and not args.file.exists():
        args.file.parent.mkdir(parents=True,exist_ok=True)
        with args.file.open('w',encoding='utf8',newline='') as handle:
            writer=csv.DictWriter(handle,fieldnames=['id','status','reviewer','reviewed_at','notes'])
            writer.writeheader()
            writer.writerows({'id':identifier,'status':'pending','reviewer':'','reviewed_at':'','notes':''} for identifier in ids)
    if args.check:
        with args.file.open(encoding='utf8',newline='') as handle:rows=list(csv.DictReader(handle))
        if len(rows)!=len(ids) or {r['id'] for r in rows}!=set(ids):
            raise SystemExit('FAIL: checklist IDs differ from benchmark/challenge')
        pending=[r['id'] for r in rows if r['status']!='approved' or not r['reviewer'].strip() or not r['reviewed_at'].strip()]
        print(json.dumps({'total':len(rows),'approved':len(rows)-len(pending),'pending':len(pending),'state':'MANUAL' if pending else 'PASS'}))
        raise SystemExit(2 if pending else 0)
    print(f'Checklist: {args.file}')


if __name__=='__main__':
    main()
