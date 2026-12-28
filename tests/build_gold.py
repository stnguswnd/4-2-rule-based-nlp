"""Independent AI-authored extraction annotations; never import or call the extractor.

All addresses use reserved example domains and all phone strings are fictional
specification fixtures. The generated drafts never imply human approval.
"""
import json
from pathlib import Path


def record(identifier,text,entities,subset='benchmark'):
    """Locate explicitly authored raw strings; normalized targets are supplied independently."""
    annotations=[]
    previous={}
    for kind,raw,value,currency in entities:
        start=text.index(raw,previous.get(raw,0))
        previous[raw]=start+len(raw)
        annotations.append({'type':kind,'start':start,'end':start+len(raw),'raw':raw,'normalized':value,'currency':currency})
    return {'id':identifier,'text':text,'entities':sorted(annotations,key=lambda r:r['start']),
            'subset':subset,'annotation_source':'AI-authored independent specification examples','human_reviewed':False}


def build(folder=None):
    """Write 50 unique single-type positives plus mixed/negative cases and a separate challenge set."""
    rows=[]
    groups={
      'email': [('a@example.com','a@example.com'),('Kim.Name+shop@EXAMPLE.COM','Kim.Name+shop@example.com'),('Help@A.B.Example.ORG','Help@a.b.example.org'),('demo_42@example.net','demo_42@example.net'),('first-last@example.com','first-last@example.com'),('x+y@example.co.kr','x+y@example.co.kr'),('A.B@sub.example.org','A.B@sub.example.org'),('team99@example.net','team99@example.net'),('case.TEST@example.com','case.TEST@example.com'),('notify@service.example.org','notify@service.example.org')],
      'phone': [('010-1234-5678','010-1234-5678'),('02-123-4567','02-123-4567'),('031-1234-5678','031-1234-5678'),('01012345678','010-1234-5678'),('021234567','02-123-4567'),('03112345678','031-1234-5678'),('02-1234-5678','02-1234-5678'),('051-123-4567','051-123-4567'),('07012345678','070-1234-5678'),('064-123-4567','064-123-4567')],
      'date': [('2024년 1월 15일','2024-01-15'),('2024/01/15','2024-01-15'),('2024-01-15','2024-01-15'),('2024년 2월 29일','2024-02-29'),('2020/2/29','2020-02-29'),('2025-12-31','2025-12-31'),('2000년 2월 29일','2000-02-29'),('2026/1/1','2026-01-01'),('2023-02-28','2023-02-28'),('2024년12월1일','2024-12-01')],
      'amount': [('10,000원','10000'),('1억 2천만원','120000000'),('$100','100'),('1000원','1000'),('2만원','20000'),('3억 5만원','300050000'),('$1,234.50','1234.5'),('2천원','2000'),('1만 2천원','12000'),('0원','0')],
      'url': [('http://EXAMPLE.COM','http://example.com'),('https://EXAMPLE.COM/Aa?Q=Hi','https://example.com/Aa?Q=Hi'),('www.Example.org/Help','https://www.example.org/Help'),('https://a.b.example.com/x','https://a.b.example.com/x'),('https://example.com:443/a','https://example.com:443/a'),('https://example.com/wiki/Foo_(bar)','https://example.com/wiki/Foo_(bar)'),('http://example.com/a?date=2024-01-15','http://example.com/a?date=2024-01-15'),('https://example.com/?email=a@example.com','https://example.com/?email=a@example.com'),('https://example.com/A#Top','https://example.com/A#Top'),('www.example.net/path?x=1&y=2','https://www.example.net/path?x=1&y=2')]}
    for kind,examples in groups.items():
        for index,(raw,normalized) in enumerate(examples,1):
            text=f'가상 {kind} 예제 {index}: {raw} 확인 바랍니다.'
            currency=('USD' if raw.startswith('$') else 'KRW') if kind=='amount' else None
            rows.append(record(f'{kind}-{index:02d}',text,[(kind,raw,normalized,currency)]))
    negatives=['잘못된 윤년은 2023년 2월 29일입니다.','1900-02-29는 없는 날입니다.','2024/13/01은 틀립니다.',
               '금액 10,00원은 쉼표 오류입니다.','금액 1,000,00원도 틀립니다.','번호 001012345678999는 너무 깁니다.',
               '번호 010-123-4567은 휴대폰 길이 오류입니다.','메일 a..b@example.com은 지원하지 않습니다.',
               '주문이 아주 좋습니다.','문의 내용은 없습니다.','날짜 2024-04-31은 불가능합니다.',
               '서로 다른 구분자 2024/01-15는 오류입니다.']
    rows.extend(record(f'negative-{i:02d}',text,[]) for i,text in enumerate(negatives,1))
    rows.append(record('repeat-01','https://example.com 다시 https://example.com', [('url','https://example.com','https://example.com',None)]*2))
    rows.append(record('mixed-01','문의는 a@example.com, 일정 2024/01/15, 비용 10,000원입니다.', [('email','a@example.com','a@example.com',None),('date','2024/01/15','2024-01-15',None),('amount','10,000원','10000','KRW')]))
    rows.append(record('bracket-01','링크(https://example.com/A).', [('url','https://example.com/A','https://example.com/A',None)]))
    challenge=[('국제전화 +82-10-1234-5678 안내',[('phone','+82-10-1234-5678','010-1234-5678',None)]),
               ('공백 번호 010 1234 5678 안내',[('phone','010 1234 5678','010-1234-5678',None)]),
               ('예약일 2024.01.15 안내',[('date','2024.01.15','2024-01-15',None)]),
               ('금액 일억 이천만원 안내',[('amount','일억 이천만원','120000000','KRW')]),
               ('비용 £100 안내',[('amount','£100','100','GBP')]),
               ('국제화 링크 https://예시.한국/path 안내',[('url','https://예시.한국/path','https://예시.한국/path',None)]),
               ('메일 "a b"@example.com 안내',[('email','"a b"@example.com','"a b"@example.com',None)])]
    folder=Path(__file__).resolve().parent if folder is None else Path(folder)
    for name in ('gold_extraction.jsonl','challenge_extraction.jsonl'):
        path = folder/name
        if path.exists() and any(json.loads(line).get('human_reviewed')
                                 for line in path.read_text(encoding='utf8').splitlines() if line.strip()):
            raise FileExistsError('refusing to overwrite reviewed annotations')
    for name,items in [('gold_extraction.jsonl',rows),('challenge_extraction.jsonl',[record(f'challenge-{i:02d}',text,entities,'challenge') for i,(text,entities) in enumerate(challenge,1)])]:
        (folder/name).write_text('\n'.join(json.dumps(row,ensure_ascii=False) for row in items)+'\n',encoding='utf8')
    print(f'independent AI-authored benchmark={len(rows)}, challenge={len(challenge)}, human_reviewed=False')


if __name__=='__main__':
    build()
