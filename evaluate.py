"""Evaluate fixed extraction gold and held-out sentiment data without tuning on evaluation labels."""
import argparse
from collections import Counter
import csv
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import platform

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from src.extract import extract,redact
from src.lexicon import load_lexicon
from src.sentiment import SentimentAnalyzer
from review import review_status

TYPES=('email','phone','date','amount','url')
STAGES=('lexicon','negation','emphasis','double')


def identity(entity):
    """Match type, [start,end), normalized value and currency one-to-one, including repeats."""
    return tuple(entity[key] for key in ('type','start','end','normalized','currency'))


def extraction_metrics(path):
    """Compute per-type TP/FP/FN; undefined precision/recall are 0 with denominator recorded."""
    counts={kind:Counter(TP=0,FP=0,FN=0) for kind in TYPES}
    rows=[json.loads(line) for line in Path(path).read_text(encoding='utf8').splitlines() if line]
    # A repeated annotation must not inflate either sentence or per-type coverage.
    for field in ('id', 'text'):
        values={row[field].strip() for row in rows}
        if '' in values or len(values)!=len(rows):
            raise ValueError(f'extraction {field} values must be nonempty and unique')
    failures=[]
    positive={kind:0 for kind in TYPES}
    for row in rows:
        text=row['text']
        for expected in row['entities']:
            if text[expected['start']:expected['end']]!=expected['raw']:
                raise ValueError('gold offsets do not equal raw text')
        predicted=extract(text)
        gold=Counter(map(identity,row['entities']))
        pred=Counter(map(identity,predicted))
        intersection=gold & pred
        for kind in TYPES:
            counts[kind]['TP']+=sum(n for key,n in intersection.items() if key[0]==kind)
            counts[kind]['FP']+=sum(n for key,n in (pred-gold).items() if key[0]==kind)
            counts[kind]['FN']+=sum(n for key,n in (gold-pred).items() if key[0]==kind)
            positive[kind]+=int(any(e['type']==kind for e in row['entities']))
        if gold!=pred:
            failures.append({'id':row['id'],'text':redact(text),'expected':row['entities'],'predicted':predicted,
                             'missing_types':[key[0] for key in (gold-pred)],'extra_types':[key[0] for key in (pred-gold)]})
    for kind,count in counts.items():
        count['precision_denominator']=count['TP']+count['FP']
        count['recall_denominator']=count['TP']+count['FN']
        count['precision']=count['TP']/count['precision_denominator'] if count['precision_denominator'] else 0.
        count['recall']=count['TP']/count['recall_denominator'] if count['recall_denominator'] else 0.
    return {'n':len(rows),'unique_sentences':len({r['text'] for r in rows}),'positive_sentences':positive,
            'metrics':counts,'failures':failures,'zero_denominator_policy':0.,
            'annotation_source':'independent AI-authored; not human-verified','human_reviewed':False,
            'gold_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def apply_review(extraction, challenge, paths, checklist):
    """Attach aggregate approval evidence only for a fully matching pair of files."""
    if not Path(checklist).is_file():
        return
    approved, total, digest = review_status(checklist, paths)
    if approved != total:
        return
    for result, path in zip((extraction, challenge), paths):
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != result['gold_sha256']:
            raise ValueError('annotations changed during evaluation')
    for result in (extraction, challenge):
        result.update(human_reviewed=True, human_review_checklist_sha256=digest,
                      annotation_source='independent AI-authored; human checklist approved')


def classification_metrics(actual,predicted):
    """Calculate binary accuracy and macro-F1 directly from per-class confusion counts."""
    if len(actual)!=len(predicted) or not actual:
        raise ValueError('matching nonempty labels required')
    confusion=[[0,0],[0,0]]
    for truth,pred in zip(actual,predicted):
        if truth not in (0,1) or pred not in (0,1): raise ValueError('binary labels required')
        confusion[truth][pred]+=1
    f1=[]
    for label in (0,1):
        tp=confusion[label][label];fp=confusion[1-label][label];fn=confusion[label][1-label]
        denominator=2*tp+fp+fn
        f1.append(2*tp/denominator if denominator else 0.)
    return {'n':len(actual),'accuracy':sum(a==b for a,b in zip(actual,predicted))/len(actual),
            'macro_f1':sum(f1)/2,'class_f1':f1,'confusion_actual_rows_predicted_columns':confusion}


def sentiment_metrics(path):
    """Evaluate all ablations on identical IDs; zero->negative was fixed before evaluation."""
    with Path(path).open(encoding='utf8',newline='') as handle:
        rows=list(csv.DictReader(handle,delimiter='\t'))
    if len({row['id'] for row in rows})!=len(rows): raise ValueError('duplicate review IDs')
    analyzer=SentimentAnalyzer()
    results={stage:[analyzer.analyze(row['document'],stage) for row in rows] for stage in STAGES}
    truth=[int(row['label']) for row in rows]
    stages={}
    for stage,values in results.items():
        metrics=classification_metrics(truth,[r['label'] for r in values])
        metrics['zero_count']=sum(r['score']==0 for r in values)
        metrics['zero_rate']=metrics['zero_count']/len(rows)
        metrics['no_terms_count']=sum(r['matched_terms']==0 for r in values)
        metrics['zero_actual_label_counts']=dict(Counter(str(t) for t,r in zip(truth,values) if r['score']==0))
        stages[stage]=metrics
    failures=[]
    for row,actual,value in zip(rows,truth,results['double']):
        if actual!=value['label']:
            reason='unregistered_or_unmatched_inflection' if value['matched_terms']==0 else 'scope_irony_or_mixed_sentiment_requires_review'
            failures.append({'id':row['id'],'text':redact(row['document']),'actual_label':actual,'predicted_label':value['label'],
                             'score':value['score'],'trace':value['trace'],'analysis_status':'AI diagnostic draft',
                             'possible_cause':reason})
    transitions=[]
    for i,row in enumerate(rows):
        labels={stage:results[stage][i]['label'] for stage in STAGES}
        if len(set(labels.values()))>1:
            transitions.append({'id':row['id'],'text':redact(row['document']),'actual_label':truth[i],
                                'labels':labels,'scores':{stage:results[stage][i]['score'] for stage in STAGES}})
    # Fixed multiplier sensitivity is descriptive and never selects a multiplier from test labels.
    factor_one=[analyzer.analyze(row['document'],'double',emphasis_factor=1.) for row in rows]
    sensitivity={'comparison':'fixed 1.0 vs predeclared 1.5; no test-set model selection',
                 'score_changed':sum(a['score']!=b['score'] for a,b in zip(factor_one,results['double'])),
                 'label_changed':sum(a['label']!=b['label'] for a,b in zip(factor_one,results['double']))}
    return {'source':'NSMC official held-out test; fixed seed 42 selection','n':len(rows),'stages':stages,
            'zero_policy':'negative','failures':failures[:20],'failure_count':len(failures),'transitions':transitions,
            'multiplier_sensitivity':sensitivity,'review_ids':[r['id'] for r in rows],
            'reviews_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def visualize(extraction,sentiment,folder):
    """Draw per-type exact-match precision/recall and identical-sample ablation metrics."""
    fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout='constrained')
    x=list(range(len(TYPES)))
    axes[0].bar([i-.17 for i in x],[extraction['metrics'][kind]['precision'] for kind in TYPES],width=.32,label='Precision')
    axes[0].bar([i+.17 for i in x],[extraction['metrics'][kind]['recall'] for kind in TYPES],width=.32,label='Recall')
    axes[0].set(xticks=x,xticklabels=TYPES,ylim=(0,1.1),ylabel='Exact-match score',title='AI-authored specification benchmark')
    axes[0].legend()
    axes[1].plot(STAGES,[sentiment['stages'][s]['accuracy'] for s in STAGES],'o-',label='Accuracy')
    axes[1].plot(STAGES,[sentiment['stages'][s]['macro_f1'] for s in STAGES],'s-',label='Macro F1')
    axes[1].set(ylim=(0,1),ylabel='Score',title=f"NSMC held-out evaluation (n={sentiment['n']})")
    axes[1].legend();axes[1].grid(alpha=.25)
    fig.savefig(folder/'evaluation.png',dpi=140,bbox_inches='tight');plt.close(fig)


def main():
    """Validate input sizes and persist full metric denominators plus separate failure sets."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gold',default='tests/gold_extraction.jsonl')
    parser.add_argument('--reviews',default='data/reviews.tsv')
    parser.add_argument('--output',type=Path,default=Path('reports'))
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    extraction=extraction_metrics(args.gold)
    challenge_path = Path('tests/challenge_extraction.jsonl')
    challenge=extraction_metrics(challenge_path)
    if Path(args.gold).resolve() == Path('tests/gold_extraction.jsonl').resolve():
        apply_review(extraction, challenge, (args.gold, challenge_path), 'local/extraction_review.csv')
    sentiment=sentiment_metrics(args.reviews)
    _,lexicon=load_lexicon()
    if extraction['n']<50 or any(n<10 for n in extraction['positive_sentences'].values()) or sentiment['n']<100:
        raise ValueError('required evaluation sample count not met')
    if lexicon['base_unique']<200 or lexicon['domain_new']<30:
        raise ValueError('required lexicon coverage not met')
    extraction['challenge_separate']=challenge
    manifest=json.loads(Path('data/manifest.json').read_text(encoding='utf8'))
    if sentiment['reviews_sha256']!=manifest['evaluation_sha256'] or manifest['id_overlap'] or manifest['text_overlap']:
        raise ValueError('provenance/split mismatch')
    context={'timestamp_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
             'seed':42,'lexicon':lexicon,'id_overlap':manifest['id_overlap'],'text_overlap':manifest['text_overlap']}
    for name,result in [('extraction',extraction),('sentiment',sentiment)]:
        (args.output/(name+'.json')).write_text(json.dumps({**context,**result},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    visualize(extraction,sentiment,args.output)
    print(json.dumps({'extraction_n':extraction['n'],'extraction_failures':len(extraction['failures']),
                      'challenge_failures':len(challenge['failures']),'sentiment_n':sentiment['n'],
                      'stages':sentiment['stages'],'lexicon':lexicon},indent=2))


if __name__=='__main__':
    main()
