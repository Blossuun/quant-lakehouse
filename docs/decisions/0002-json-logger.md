# 0002 공통 JSON 로거 구현 방식

- 날짜: 2026-12-20
- 상태: 결정
- 학습 기록: [docs/learning/0002-json-logger.md](../learning/0002-json-logger.md)
- 설계 기준: [plan.md §2④](../plan.md)

## 맥락

모든 모듈(수집기, 품질 검사, 이후 dbt 실행기)과 외부 라이브러리의 로그를 같은 JSON 형식으로 남기고, 로컬에서는 DuckDB로, 클라우드에서는 Cloud Logging + Log Analytics로 분석해야 한다. 필수 필드는 `timestamp`, `severity`, `message`, `component`, `run_id`, `event`이고, API 키는 어떤 경로로 들어와도 기록 전에 가려야 한다. FRED·OpenDART는 키를 URL 쿼리에, ECOS는 URL 경로에 넣는 것으로 알려져 있다.

## 선택지와 트레이드오프

| 기준 | A. 표준 logging + 직접 만든 Formatter | B. 표준 logging + python-json-logger | C. structlog |
| --- | --- | --- | --- |
| 추가 의존성 | 없음 | 1개 | 1개 |
| 필드 이름 통제 | 완전히 직접 정함 | 설정으로 바꿈 | 프로세서로 바꿈 |
| 외부 라이브러리 로그 | 루트 핸들러로 자동 | 자동 | `ProcessorFormatter` 설정 필요 |
| 호출 방식 | `extra={...}` | 같음 | `key=value`로 간결 |
| 위험 | 직접 만든 코드의 버그 | 라이브러리 유지보수 | 설정이 두 겹 |

`google-cloud-logging` 클라이언트는 제외했다. Cloud Run이 표준 출력을 자동 수집하고, 로컬에서 GCP 인증을 요구하게 되기 때문이다.

## 예상

- A는 50~80줄 정도로 모든 요구사항을 충족한다.
- `run_id`는 `contextvars`로 전달한다.

## 실험 방법과 결과

브랜치 비교 실험은 하지 않았다(사용자 결정). 대신 A 구현을 아래 시나리오로 확인했다.

| 시나리오 | 결과 |
| --- | --- |
| `extra`로 넘긴 필드(`event`, `source`, `entity`, `rows`) | JSON 최상위 필드로 출력 |
| 외부 라이브러리 로거(`urllib3.connectionpool`)의 경고 | 같은 JSON 형식, `event: "log"` |
| `warnings.warn` (FutureWarning) | `py.warnings` 로거로 JSON 출력 |
| `LOG_LEVEL` 기본값(INFO)에서 DEBUG 로그 | 출력되지 않음 |
| 환경변수 키가 든 URL로 예외 발생 | 메시지·traceback 모두 `api_key=***`, 파일 전체에서 키 0건 |
| 등록되지 않은 값의 `crtfc_key=` | 파라미터 규칙으로 `***` |
| Airflow 형식 run_id(`:`·`+` 포함) | 파일 이름만 안전한 문자로 바꾸고, 로그 안의 `run_id`는 원래 값 유지 |
| DuckDB `read_json_auto`로 파일 읽기 | 모든 줄이 테이블로 읽힘 |
| 새 스레드에서 `contextvars` 값 | 메인에서 설정한 값이 아니라 **기본값**이 보임(Python 3.13) |

**예상과 달랐던 점:** `run_id`를 `contextvars`로 전달하면 새 스레드에서 사라진다. `run_id`와 `component`는 프로세스 전체에서 하나인 값이므로 모듈 변수에 두도록 바꿨다. 종목 같은 작업 단위 값을 자동으로 붙여야 할 때(병렬 수집) `contextvars`를 다시 검토한다.

## 결정과 이유

- **A. 표준 logging + 직접 만든 `JsonFormatter`** (`src/quant_lakehouse/log.py`)
  - plan.md의 필드 스키마를 정확히 통제한다.
  - 의존성이 없어 재현성 원칙(ADR 0001)과 맞다.
  - 루트 로거에 핸들러를 달아 외부 라이브러리와 `warnings`까지 같은 형식으로 나온다.
  - 마스킹을 JSON 문자열이 만들어진 직후 한 곳에서 해서, 메시지·예외·traceback·`extra` 어디로 들어온 키도 가린다.
- **마스킹 두 겹:** 비밀값 *값* 치환(이름이 `_KEY`·`_TOKEN`·`_SECRET`·`_PASSWORD`로 끝나는 환경변수, `register_secret()`으로 추가한 값) + 키 *파라미터* 패턴(`api_key=` 등). 8자 미만 값은 등록하지 않는다(짧은 값이 로그의 일반 문자열까지 가리는 것을 막기 위해).
- **로컬 파일 출력:** `LOG_DIR`(기본 `logs`)에 `<run_id>.jsonl`. 클라우드에서는 `LOG_DIR=""`로 끈다.

## 다시 볼 조건

- 병렬 수집으로 작업 단위 필드를 자동으로 붙여야 할 때: `contextvars` + 스레드 컨텍스트 복사, 또는 structlog 재검토.
- 로그 호출이 많아져 `extra={...}` 문법이 부담될 때: structlog 재검토.
- Phase 3에서 ECOS 키 위치를 공식 문서로 확인하고, 값 기반 마스킹으로 충분한지 점검한다.

## 출처

- [Cloud Logging: 구조화 로그](https://docs.cloud.google.com/logging/docs/structured-logging)
- [Cloud Run: 로깅](https://docs.cloud.google.com/run/docs/logging)
- [structlog: 표준 logging과 함께 쓰기](https://www.structlog.org/en/stable/standard-library.html)
- [Python 토론: thread_inherit_context 기본값](https://discuss.python.org/t/enabling-thread-inherit-context-and-context-aware-warnings-by-default-on-both-builds/108205)
