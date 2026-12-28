"""Load an original, versioned sentiment vocabulary and documented domain additions."""
import csv
from pathlib import Path
import unicodedata


def load_lexicon(base=None, domain=None):
    """Count unique NFC headwords; conflicting duplicates are errors; domain must be new."""
    root=Path(__file__).resolve().parents[1]
    paths=[Path(base) if base else root/'data/base_terms.tsv',Path(domain) if domain else root/'data/domain_terms.tsv']
    result={}
    counts=[]
    for path in paths:
        before=len(result)
        with path.open(encoding='utf8',newline='') as handle:
            for row in csv.DictReader(handle,delimiter='\t'):
                term=unicodedata.normalize('NFC',row['term']).strip()
                score=int(row['score'])
                if not term or score==0 or not -2<=score<=2 or not row['reason'].strip():
                    raise ValueError('invalid lexicon row')
                if term in result:
                    raise ValueError(f'duplicate/conflicting headword: {term}')
                result[term]={'score':score,'reason':row['reason'],'source':path.name}
        counts.append(len(result)-before)
    return result,{'base_unique':counts[0],'domain_new':counts[1],'total_unique':len(result),'conflicts':0}
