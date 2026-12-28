# 사람 검토가 남은 항목

추출 정답 65문장과 도전 7문장은 추출기 출력을 정답으로 복사하지 않고 `tests/build_gold.py`의 별도 리터럴 주석으로 작성했다. 다만 작성자는 AI이며 사람의 독립 판정으로 인증된 자료가 아니다. 각 행에 `human_reviewed:false`를 보존했고 전체 상태를 MANUAL로 남긴다. 원문 위치는 명시한 raw 문자열의 위치로만 계산하며 `src.extract`를 import하지 않는다.

1. `tests/gold_extraction.jsonl`과 `tests/challenge_extraction.jsonl`의 원문·유형·[start,end)·정규값·통화를 확인한다. 가상 연락처 fixture와 reserved example 도메인만 포함했다.
2. `python review.py --init`로 생성한 `local/extraction_review.csv`의 72행에 실제 검토자가 status/reviewer/reviewed_at/notes를 기록한다. 기존 양식은 덮어쓰지 않는다.
3. 수정이 있으면 정답 JSONL을 먼저 고친다. Test에 맞춰 규칙을 바꾸려면 기존 성적을 보존하고 새 개발 데이터와 별도 최종 평가를 마련한다.
4. `python review.py --check` 실행 후 `python evaluate.py --gold tests/gold_extraction.jsonl --reviews data/reviews.tsv`로 다시 계산한다. 미승인 행이 있으면 검토기는 종료 코드2와 MANUAL을 반환한다.

자체 감성사전의 의미·점수와 `FAILURE_ANALYSIS.md`의 원인 설명도 AI 초안이다. 사람이 검토했다고 표시하지 않는다. NSMC 감성 정답은 공개 레이블 자료에서 가져온 별점 기반 이진 라벨이며 본 작업에서 새로 사람 태깅한 자료가 아니다. 원격 origin은 미설정이며 push하지 않았다.
