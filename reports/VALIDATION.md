# 검증 명령과 실제 결과

실행일 2026-12-28. Python 3.13.5, seed42. 계산 규칙은 표준 re/표준 라이브러리, 그림은 Matplotlib3.10.3이다. 파일에 기록하는 텍스트는 UTF-8이다.

| 명령·요구 | 기대값 | 실제·증빙 |
|---|---|---|
| `python prepare.py` | 기본≥200, 신규≥30, 감성평가≥100 | exit0; 264+32, 평가500/개발100; data/manifest.json |
| 개발·평가 분리 | ID·문장 중복0 | 각각0; 공식 train/test, 고정revision/seed42 |
| `python tests/build_gold.py` | 서로 다른 문장≥50, 유형별 양성≥10 | exit0; AI독립작성65문장·56엔티티, 각10이상; 별도도전7 |
| `python -m unittest discover -s tests -v` | 모든 검사 통과 | exit0, 26/26; 작은 fixture이며 제출성적과 구분 |
| `python main.py --text "참가비 1억 2천만원, 응대가 정말 좋지 않았어요"` | 120000000 KRW, 감성−3 | exit0, [4,11), score−3/label0 |
| `python evaluate.py --gold tests/gold_extraction.jsonl --reviews data/reviews.tsv` | 건수·정확한분모·실패보존 | exit0; 추출TP56/FP0/FN0, 별도도전7실패; reports/extraction.json |
| 동일500건 감성4단계 | ID 동일·macroF1·0점비율 | Accuracy .638/.640/.642/.642; macroF1 .621299/.623721/.626135/.626135; sentiment.json |
| 실패분석 | 추출≥5, 감성≥10 | 별도도전7건, 실제NSMC12건 분석·20건원로그; FAILURE_ANALYSIS.md |
| `python review.py --init` | 빈 사람검토양식 | exit0, 72행 pending; 기존양식 보존 |
| `python review.py --check` | 미승인시 MANUAL | exit2, approved0/pending72; 사람검토 미완료를 PASS로 숨기지 않음 |

## 원본·검토 기록

NSMC 원본 다운로드 성공, 원본 SHA-256과 평가 표본 SHA-256을 manifest에 기록했다. 테스트·사전·규칙은 평가 결과를 보기 전에 구현했다. 실제 NSMC 실패를 분석한 뒤 단어·부정규칙·배율을 해당 표본에 맞춰 수정하지 않았다.

코드 점검에서 문장 끝 `$100.`의 마침표를 후보에 포함해 유효성 검사에서 거부하는 문제를 발견했다. 달러 후보의 마지막 문장 마침표 한 개만 제거하는 최소 수정과 별도 회귀 검사(유효 `$100.`, 거부 `$100..`)를 추가했다. 전체26개 테스트 및 추출/감성 평가를 다시 실행해 기존 평가 수치가 동일함을 확인했다. 이는 평가셋 기반 감성 튜닝과 별개의 입력 경계 수정이다.

`reports/evaluation.png`를 실제로 열었다. 왼쪽의 AI 작성 추출 표본과 오른쪽의 실제 NSMC500건을 제목으로 구분했고, 축 범위·유형명·단계명·범례와 잘림을 확인했다. 성능 변화가 작으므로 전체0~1 범위를 유지해 과장하지 않았다.

`test_ablation_mutation`은 후행 부정을 끈 후보를 격리해 +2와 정상−2의 차이를 확인한다. 실제 운영 코드에 고의 결함을 남기지 않았다.

## 남은 검토와 재현

추출65+도전7 정답은 AI 초안이며 사람 독립 검토가 남는다. 실패 원인·사전 점수 역시 AI 설명임을 표시했다. 원격 origin은 미설정이고 push하지 않았다. 최종HEAD local clone의 새 .venv 설치·다운로드·테스트·CLI·평가 재현 결과는 상위 `.codex-run/4-2.md`, 상세 stdout/stderr는 `4-2-clone.json`에 별도 보존한다. 개인 평가17문항과 검토 양식은 local/로 Git 제외한다.
