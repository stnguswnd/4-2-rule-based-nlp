# 한국어 규칙 기반 정보 추출과 감성 분석

표준 `re`로 이메일·전화·날짜·금액·URL을 후보 매칭하고 별도 유효성 검사로 정규화한다. 자체 감성사전 **기본 264개 + 신규 도메인 32개**에 부정·강조·지원 이중부정 규칙을 적용한다. 실제 NSMC **500건**의 최종 Accuracy는 **0.642**, macro F1은 **0.626135**다. 추출 정답은 독립적으로 작성한 **AI 초안**이므로 사람 검토는 남아 있다.

## 새 clone 설치와 실행

Python 3.10 이상. 실제 검증은 Python 3.13.5, NumPy 2.2.6, Matplotlib 3.10.3이다. 형태소 분석기·통계 분류기는 사용하지 않았다. NumPy와 Matplotlib은 평가 그림에 필요한 의존성이다.

```powershell
git clone <이-저장소의-로컬-경로-또는-URL> rule-nlp
cd rule-nlp
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe prepare.py
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe main.py --text "참가비 1억 2천만원, 응대가 정말 좋지 않았어요"
.venv/Scripts/python.exe evaluate.py --gold tests/gold_extraction.jsonl --reviews data/reviews.tsv
```

macOS/Linux는 `.venv/Scripts/python.exe` 대신 `.venv/bin/python`을 사용한다. 활성화 후에는 명세의 `python prepare.py`, `python main.py`, `python evaluate.py` 그대로 실행할 수 있다. 네트워크가 없으면 `python prepare.py --lexicon-only`로 사전을 준비해 단위 검사를 실행할 수 있다. 감성 실평가에는 아래 고정 URL의 원본 파일을 `data/raw/`에 공급해야 한다. 검토 양식은 `python review.py --init`, 검토 완료 검사는 `python review.py --check`다.

예제의 금액 레코드는 `type=amount,start=4,end=11,raw='1억 2천만원',normalized='120000000',currency='KRW'`다. 감성은 좋다 기본 +2 × 후행부정 −1 × 정말 1.5 = **−3**, 이진 라벨0이다. CLI는 사용자가 넘긴 텍스트 결과만 stdout에 표시하고 별도 연락처 로그를 저장하지 않는다.

## 데이터와 재현성

[NSMC 공식 저장소](https://github.com/e9t/nsmc)는 영화 리뷰의 공식 train/test와 0=부정, 1=긍정 레이블을 제공한다. `prepare.py`는 revision `cc0670e872d4ac27bfe36c87456783004b39ef6c`의 `ratings_train.txt`, `ratings_test.txt`를 다운로드한다. 예를 들어 [고정 Test 원본](https://raw.githubusercontent.com/e9t/nsmc/cc0670e872d4ac27bfe36c87456783004b39ef6c/ratings_test.txt)을 사용한다. 내용이 같은 리뷰와 중복 ID, 빈 문장을 제외한 뒤 seed42로 공식 Train에서 개발용100건, 공식 Test에서 평가500건을 고정한다. 개발/평가 ID와 문장 교집합은 모두 **0건**이다.

개발100건은 별도로 보존했으며 본 실행에서 데이터 기반 학습이나 파라미터 선택을 하지 않았다. 사전·배율1.5·0점 음성 매핑을 평가 전에 정했다. 실제 실패를 읽은 뒤 Test에 맞춰 단어·부정 규칙을 추가하지 않았다. 출처 URL, 파일 SHA-256, 평가 TSV SHA-256, 선택 ID는 [data/manifest.json](data/manifest.json)에 있다. 원문 파일과 표본 TSV는 Git 제외이며 prepare로 재생성한다. 공개 자료의 레이블을 사람이 이번에 새로 판정한 정답으로 표현하지 않는다.

추출은 서로 다른 **65문장**, 각 유형 최소10개 양성 문장과 12개 음성, 혼합/반복/괄호 사례다. 윤년·잘못된 쉼표·긴 숫자·한글 숫자는 본 평가 또는 별도 도전 세트에 있다. [정답 JSONL](tests/gold_extraction.jsonl)은 [독립 작성 스크립트](tests/build_gold.py)의 명시적 raw·정규값 주석으로 만들었다. 추출기의 출력으로 정답을 만들지 않는다. 별도 [확장 도전 7문장](tests/challenge_extraction.jsonl)을 본 성적에 섞지 않는다. **두 파일 모두 AI 작성이고 사람 미검토**다. [사람 검토 절차](reports/REVIEW_REQUIRED.md)를 별도로 남겼다.

## 추출 설계와 실측

`extract(text)`는 원문 순서로 `type,start,end,raw,normalized,currency`를 반환한다. 위치는 Python Unicode 문자 단위의 반열린 구간 `[start,end)`다. 정규화된 문자열만으로 원래 대소문자·구분자를 복구할 수 없으므로 raw와 위치를 같이 보존한다.

| 유형 | 처리 | TP/FP/FN | Precision / Recall |
|---|---|---:|---:|
| email | 점·플러스·하위 도메인; 계정 보존, 도메인만 소문자 | 11/0/0 | 1 / 1 |
| phone | 국내 02/3자리 국번·휴대폰, 하이픈/연속형, 긴 부분매칭 거부 | 10/0/0 | 1 / 1 |
| date | 년월일·슬래시·하이픈 후 datetime.date 검증 | 11/0/0 | 1 / 1 |
| amount | 억/만 소계 합산, 쉼표 검증, KRW/USD 분리 | 11/0/0 | 1 / 1 |
| url | scheme/host 소문자, 경로·query 대소문자 보존, 괄호 균형 | 13/0/0 | 1 / 1 |

위 수치는 작은 AI 작성 명세 표본에서의 측정이며 실사용 정확도나 사람 인증 성적이 아니다. 전체 **56개 정답 엔티티**를 일대일 대응했다. 타입·위치·정규값·통화가 모두 같아야 TP다. 분모0은0으로 보고하며 분모도 JSON에 저장한다. 중복 표현을 제거하지 않고 발생 위치별로 유지한다.

긴 URL이 해당 범위를 소유하므로 그 내부 날짜·금액·이메일을 별도 추출하지 않는다. 우선순위는 URL→email→date→phone→amount다. 정규식은 후보만 찾고 `src/normalize.py`가 검증한다. IDN·국제전화·점 날짜·한글 수사·quoted 이메일·GBP는 현재 지원 범위 밖이다. 별도 도전7건 모두 누락되었고 [실패 원인과 확장 부작용](reports/FAILURE_ANALYSIS.md)에 공개했다.

## 감성 사전과 규칙

[base_terms.tsv](data/base_terms.tsv)는 자체 작성한 일반 표제어264개다. [domain_terms.tsv](data/domain_terms.tsv)는 배송·결제·환불 등의 신규32개와 점수·선정 근거다. NFC 정규화 후 중복·점수 충돌은 오류로 처리하며 도메인 단어는 기본 사전과 차집합이다. 같은 어근의 활용형 alias는 개수에 추가하지 않는다. 형태소 분석기 대신 제한된 어간/alias를 사용하므로 '대단한' 같은 활용형을 놓칠 수 있다.

토큰과 절의 위치를 보존하고 긴 표제어/다단어를 먼저 매치한다. 단계는 사전 합산→인접 안/못·후행 지 않다 반전→매우/정말1.5배→지원 이중부정이다. 부정이 구두점이나 대조 접속 경계를 넘지 않는다. '좋지 않은 것은 아니다'는 긴 패턴을 먼저 소비해 한 번만 처리하고 완곡함을 반영해 +2×0.5=+1로 둔다. 이 0.5는 언어학적으로 보편 타당하다는 주장이 아니라 공개한 설계값이다.

각 trace는 표제어, 원문 위치, 절 범위, 기본점수, 부정 부호, 배율, 적용 규칙, 최종 기여를 기록한다. 0점은 사전 미매치와 양·음 상쇄를 구분하고, 이진 평가에서는 사전에 정한 **음성0**으로 매핑한다.

| 동일500건 단계 | Accuracy | macro F1 | 0점 수·비율 |
|---|---:|---:|---:|
| 사전만 | .638 | .621299 | 292 / 58.4% |
| 부정 추가 | .640 | .623721 | 291 / 58.2% |
| 강조 추가 | .642 | .626135 | 290 / 58.0% |
| 이중부정까지 | .642 | .626135 | 290 / 58.0% |

최종 혼동행렬(행=실제0/1, 열=예측0/1)은 `[[212,33],[146,109]]`, 정답321/500이다. 최종0점290건 중 실제 음성151/양성139이며, 감성어 매치가 전혀 없는 경우는281건이다. 이중부정 기능은 단위검사에서 확인했지만 이번 표본의 추가 성능 이득은 없었다. 강조 배율1.0→1.5에서 점수14건·판정1건이 변했다. 테스트를 보고 최적 배율을 선택하지 않았다.

[sentiment.json](reports/sentiment.json)은 전체 수치, 오분류179건 중20건, 규칙 경로, 바뀐 동일 ID를 담는다. [실패 분석](reports/FAILURE_ANALYSIS.md)은 실제12건의 구체적 원인과 부작용을 설명한다. 실제 연락처를 로그에 남기지 않도록 리뷰 저장 전 이메일·URL·전화 후보를 마스킹했다.

## 검증, 한계와 제출

26개 단위 검사를 직접 통과했다. 윤년, 긴 숫자 경계, 쉼표 오류, 괄호 URL, 반복위치, 통화, 문장말 USD, 부정/강조 −3, 절 분리, 이중부정 +1, 독립 혼동행렬 계산, 규칙 비활성화 격리 검사가 포함된다. [평가 그림](reports/evaluation.png)을 직접 열어 축·범례·표본구분과 잘림을 확인했다. 사람 검토는 [별도 양식](reports/REVIEW_REQUIRED.md)에 남아 있어 전체를 PASS로 표시하지 않는다.

규칙은 고정 형식의 위치·값·근거를 설명해야 할 때 적합하다. TF-IDF 분류기는 충분한 학습 레이블이 있고 다양한 표현을 통계적으로 다뤄야 할 때 유리하다. 여기에는 TF-IDF 비교를 실행하지 않았고, 반어·반문·복합 감성·띄어쓰기·미등록 활용형을 해결했다고 주장하지 않는다. 통계 분류, 추가 식별정보 마스킹, 속성별 감성은 선택 확장으로 미수행이다.

명세에 필요한 코드·실험·실패 분석은 작성했다. 사람의 정답 검수와 AI 원인 분석 확인은 남았다. 개인 평가 답안17개는 `local/EVALUATION.md`로 작성하고 Git에서 제외했다. 독립 저장소의 기능별 로컬 커밋만 수행하며 원격 origin은 미설정이다. push·PR·외부 제출은 하지 않았다. 최종 HEAD의 새 local clone에서 신규 .venv 설치, prepare 다운로드, 테스트·CLI·평가를 재현하고 상위 `.codex-run/4-2.md`에 기록한다.
