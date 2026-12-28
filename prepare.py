"""Prepare an original lexicon and deterministic disjoint NSMC evaluation/development sets."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import urllib.request

REVISION='cc0670e872d4ac27bfe36c87456783004b39ef6c'
BASE_URL=f'https://raw.githubusercontent.com/e9t/nsmc/{REVISION}/'
POSITIVE='''좋다 훌륭하다 뛰어나다 탁월하다 우수하다 멋지다 아름답다 예쁘다 귀엽다 사랑스럽다 감동적이다 재미있다 흥미롭다 즐겁다 행복하다 기쁘다 만족스럽다 유쾌하다 통쾌하다 상쾌하다 따뜻하다 훈훈하다 감미롭다 섬세하다 정교하다 완벽하다 근사하다 매력적이다 독창적이다 창의적이다 신선하다 참신하다 놀랍다 경이롭다 대단하다 진솔하다 진실하다 성실하다 친절하다 다정하다 자상하다 배려하다 공감하다 위로하다 격려하다 응원하다 존경하다 감탄하다 감사하다 고맙다 사랑하다 추천하다 칭찬하다 감명 깊이 명작 수작 걸작 최고 최상 최선 장점 보람 희망 용기 열정 정성 신뢰 믿음 평화 조화 균형 풍부하다 생생하다 자연스럽다 부드럽다 편안하다 안정적이다 안전하다 깨끗하다 깔끔하다 쾌적하다 편리하다 간편하다 빠르다 정확하다 합리적이다 저렴하다 알차다 실용적이다 유익하다 유용하다 건강하다 든든하다 넉넉하다 풍성하다 맛있다 맛나다 고소하다 향긋하다 달콤하다 신나다 설레다 반갑다 소중하다 특별하다 의미있다 인상적이다 몰입감 긴장감 흡인력 완성도 수려하다 찬란하다 빛나다 긍정적이다 호감 감격 감동 감흥 여운 재미 감성 반전 웃음 희열'''.split()
NEGATIVE='''나쁘다 형편없다 끔찍하다 최악 최저 졸작 망작 쓰레기 실패 실망하다 불만 불쾌하다 불편하다 불친절하다 무례하다 무성의하다 불성실하다 부정확하다 위험하다 불안하다 불안정하다 지루하다 따분하다 재미없다 심심하다 산만하다 어색하다 부자연스럽다 억지스럽다 유치하다 진부하다 뻔하다 식상하다 상투적이다 엉성하다 허술하다 조잡하다 촌스럽다 저급하다 천박하다 저질 답답하다 짜증 화나다 분노 증오 혐오 역겹다 불쌍하다 슬프다 우울하다 비참하다 참담하다 처참하다 비겁하다 비열하다 잔인하다 잔혹하다 폭력적이다 불법 부당하다 불공정하다 불합리하다 비싸다 아깝다 낭비 손해 후회하다 지겹다 피곤하다 지치다 괴롭다 고통스럽다 아프다 서럽다 서글프다 외롭다 쓸쓸하다 허무하다 허탈하다 허황되다 실망스럽다 부족하다 미흡하다 모자라다 빈약하다 빈곤하다 불필요하다 무의미하다 무가치하다 무익하다 무능하다 무책임하다 무질서 혼란스럽다 복잡하다 어렵다 힘들다 느리다 지연 오류 결함 문제 고장 파손 훼손 오염 더럽다 지저분하다 냄새 악취 시끄럽다 소음 거칠다 딱딱하다 차갑다 불량 불통 사기 거짓 속임수 배신 모욕 불쾌감 악몽 공포 절망 절망적이다 싫다 싫어하다 망하다 망쳤다 재미없음 불호 노잼 발연기 오글거리다 개연성없다'''.split()
DOMAIN=[('배송빠름',2,'약속보다 빠른 배송 칭찬'),('배송지연',-2,'도착 지연 불만'),('포장꼼꼼',2,'보호 포장 만족'),('포장파손',-2,'포장 손상 불만'),('반품간편',2,'간편한 반품 절차'),('반품거절',-2,'반품 대응 불만'),('환불신속',2,'빠른 환불 처리'),('환불지연',-2,'환불 대기 불만'),('응대친절',2,'상담 친절'),('응대불량',-2,'상담 태도 불만'),('상담만족',2,'상담 결과 만족'),('연결지연',-2,'상담 연결 지연'),('정품확인',2,'정품 확인 안심'),('가품의심',-2,'진품 여부 불안'),('재구매의사',2,'추가 구매 의향'),('구매후회',-2,'구매 후 부정 평가'),('가성비갑',2,'가격 대비 만족'),('가격거품',-2,'가격 대비 불만'),('사이즈정확',2,'치수 일치'),('사이즈불일치',-2,'치수 불일치'),('결제간편',2,'쉬운 결제'),('결제오류',-2,'결제 실패'),('품질만족',2,'제품 품질 칭찬'),('품질불량',-2,'제품 품질 불만'),('설치간편',2,'설치 편의'),('설치불가',-2,'설치 실패'),('쿠폰혜택',2,'혜택 만족'),('쿠폰누락',-2,'혜택 미적용'),('재고충분',2,'재고 확보'),('재고부족',-2,'구매 가능 재고 부족'),('배송완벽',2,'배송 종합 만족'),('오배송',-2,'다른 상품 배송')]


def write_tsv(path,rows,fields):
    """Write UTF-8 tab-separated data with an explicit schema."""
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=fields,delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)


def prepare_lexicon(root):
    """Write independently authored headwords; no corpus frequencies or labels are consulted."""
    rows=[{'term':term,'score':score,'reason':f'자체 사전: 일반 한국어 {polarity} 의미의 표제어'}
          for words,score,polarity in ((POSITIVE,2,'긍정'),(NEGATIVE,-2,'부정')) for term in words]
    if len({r['term'] for r in rows})!=len(rows):
        raise ValueError('duplicate base terms')
    write_tsv(root/'base_terms.tsv',rows,['term','score','reason'])
    write_tsv(root/'domain_terms.tsv',[dict(zip(['term','score','reason'],row)) for row in DOMAIN],['term','score','reason'])
    return len(rows)


def download(name,root):
    """Download a revision-pinned public source; retain SHA-256 and size for provenance."""
    path=root/'raw'/name
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        request=urllib.request.Request(BASE_URL+name,headers={'User-Agent':'RuleNLP-reproducibility/1.0'})
        with urllib.request.urlopen(request,timeout=90) as response:
            payload=response.read()
        temporary=path.with_suffix('.partial')
        temporary.write_bytes(payload)
        temporary.replace(path)
    return path,{'url':BASE_URL+name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}


def read_reviews(path):
    """Read nonempty NSMC rows; retain only unique IDs and unique texts within a split."""
    rows=[]
    ids,texts=set(),set()
    with path.open(encoding='utf8',newline='') as handle:
        for row in csv.DictReader(handle,delimiter='\t'):
            if row['document'].strip() and row['id'] not in ids and row['document'] not in texts and row['label'] in ('0','1'):
                rows.append(row)
                ids.add(row['id']);texts.add(row['document'])
    return rows


def main():
    """Create 500 fixed held-out reviews and 100 disjoint development reviews using seed 42."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexicon-only',action='store_true')
    args=parser.parse_args()
    root=Path('data')
    count=prepare_lexicon(root)
    if args.lexicon_only:
        print(f'base={count}, domain={len(DOMAIN)}');return
    train,train_source=download('ratings_train.txt',root)
    test,test_source=download('ratings_test.txt',root)
    development=random.Random(42).sample(read_reviews(train),100)
    dev_ids={r['id'] for r in development};dev_texts={r['document'] for r in development}
    candidates=[r for r in read_reviews(test) if r['id'] not in dev_ids and r['document'] not in dev_texts]
    reviews=random.Random(42).sample(candidates,500)
    write_tsv(root/'development.tsv',development,['id','document','label'])
    write_tsv(root/'reviews.tsv',reviews,['id','document','label'])
    manifest={'timestamp_utc':datetime.now(timezone.utc).isoformat(),'source':'NSMC official train/test split',
              'revision':REVISION,'seed':42,'sources':[train_source,test_source],
              'base_unique':count,'domain_new':len(DOMAIN),'development_n':len(development),'evaluation_n':len(reviews),
              'development_ids':[r['id'] for r in development],'evaluation_ids':[r['id'] for r in reviews],
              'id_overlap':len(dev_ids & {r['id'] for r in reviews}),'text_overlap':len(dev_texts & {r['document'] for r in reviews}),
              'evaluation_sha256':hashlib.sha256((root/'reviews.tsv').read_bytes()).hexdigest(),
              'zero_policy':'negative fixed before evaluation','selection':'unique nonempty official test rows; random.Random(42).sample; development from train'}
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(f'base={count}, domain={len(DOMAIN)}, evaluation={len(reviews)}, development={len(development)}, overlap=0')


if __name__=='__main__':
    main()
