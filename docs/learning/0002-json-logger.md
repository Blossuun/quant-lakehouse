# 0002 공통 JSON 로거

- 날짜: 2026-12-20
- 상태: 구현·해설 완료
- 설계 기준: [plan.md §2④ 로깅과 중앙 분석](../plan.md)

## 이론 강의

### 이번 단위의 목표

모든 모듈이 import해서 쓰는 로깅 설정 모듈 하나를 만듭니다. 이 모듈이 지켜야 할 조건은 다음과 같습니다(plan.md §2④).

1. 한 줄에 JSON 하나를 표준 출력에 씁니다. 로컬에서는 `logs/<run_id>.jsonl` 파일에도 씁니다.
2. 필수 필드는 `timestamp`, `severity`, `message`, `component`, `run_id`, `event`입니다.
3. `run_id`는 한 번 설정하면 그 실행의 모든 로그에 자동으로 붙습니다.
4. API 키는 어떤 경로로 들어오든 기록되기 전에 가려집니다.
5. yfinance·urllib3 같은 외부 라이브러리가 남기는 로그도 같은 JSON 형식으로 나옵니다.

### 1. 개발 관점: Python logging의 구조

- **Logger:** 로그를 만드는 쪽입니다. 모듈마다 `logging.getLogger(__name__)`으로 얻고, 이름의 점(`.`)을 따라 부모-자식 계층이 생깁니다. `quant_lakehouse.collector.yfinance`의 로그는 `quant_lakehouse`를 거쳐 루트(root) 로거까지 올라갑니다(propagation).
- **Handler:** 로그를 어디로 보낼지 정합니다. 표준 출력이면 `StreamHandler`, 파일이면 `FileHandler`입니다. 루트 로거에 핸들러를 달면 외부 라이브러리 로그까지 모두 같은 출구를 지납니다.
- **Formatter:** 로그 한 건(`LogRecord`)을 문자열로 바꿉니다. JSON 한 줄로 바꾸는 곳이 여기입니다.
- **Filter:** 기록 전에 로그를 검사하거나 고칩니다. 비밀값 마스킹과 `run_id` 주입에 쓸 수 있습니다.
- **설정은 진입점에서 한 번만:** 라이브러리 코드(수집기 모듈)는 로거를 얻어 쓰기만 하고, 핸들러 설정은 실행 진입점(스크립트, Cloud Run Job의 main)에서 한 번만 합니다. 모듈마다 설정하면 같은 로그가 여러 번 찍힙니다.
- **`contextvars`:** 실행 단위의 값(`run_id`)을 담는 표준 라이브러리 기능입니다. 전역 변수와 달리 스레드나 비동기 작업마다 값이 섞이지 않습니다. 나중에 여러 종목을 병렬로 받을 때 중요해집니다.

### 2. 금융 관점: 로그는 데이터 완결성의 증거

- 수집 실패는 무작위로 일어나지 않습니다. 거래가 적은 종목, 상장폐지를 앞둔 종목, 티커가 바뀐 종목에서 더 자주 실패합니다. 실패한 종목이 조용히 빠지면 생존 편향과 같은 방향의 편향이 데이터에 들어갑니다.
- 그래서 `fetch_fail` 이벤트를 `entity`(종목), `as_of`(날짜)와 함께 남기면 "어느 종목의 어느 날짜가 비어 있는지"를 SQL로 셀 수 있습니다. 백테스트 결과를 해석할 때 데이터 커버리지를 수치로 말할 수 있게 됩니다.
- 로그는 감사 추적(audit trail) 역할도 합니다. "이 수정주가는 언제 받은 값인가"는 Bronze의 `ingest_date`와 그 실행의 `run_id` 로그로 답합니다.
- **비밀값 노출 경로:** FRED와 OpenDART는 API 키를 URL 쿼리 파라미터(`api_key=`, `crtfc_key=`)에 넣습니다. ECOS는 키를 URL 경로 안에 넣는 형식으로 알고 있습니다(Phase 3에서 공식 문서로 확인). HTTP 라이브러리가 남기는 디버그 로그나 예외 메시지에는 요청 URL이 그대로 들어갑니다. 그래서 마스킹은 "파라미터 이름으로 찾기"만으로는 부족하고, **실제 키 값 자체를 찾아 가리는 방식**이 필요합니다.

### 3. 데이터 관점: 로그도 스키마가 있는 데이터

- **JSON Lines:** 한 줄에 JSON 객체 하나입니다. 파일 중간이 깨져도 나머지 줄은 읽을 수 있고, DuckDB `read_json_auto('logs/*.jsonl')`로 바로 테이블이 됩니다.
- **스키마 안정성:** `event` 값을 정해진 목록(`fetch_start`, `fetch_ok`, `retry`, `fetch_fail`, `write_ok`, `dq_fail` 등)으로 고정해야 집계 쿼리가 깨지지 않습니다. 자유 문장은 `message`에만 씁니다.
- **Cloud Logging 특수 필드:** Cloud Run은 표준 출력의 JSON 한 줄을 `jsonPayload`로 수집합니다. 이때 `severity`, `message`, `time` 또는 `timestamp` 같은 특수 필드는 `jsonPayload`에서 빠져 로그 항목(LogEntry)의 해당 필드로 옮겨집니다. 그래서 로컬(DuckDB)과 클라우드(Log Analytics)의 쿼리는 시각·수준 컬럼 이름이 조금 다릅니다. 나머지 사용자 필드(`run_id`, `event` 등)는 양쪽에서 같습니다.
- **시각은 UTC, ISO 8601:** 한·미 시장 데이터를 함께 다루므로 로그 시각은 반드시 UTC로 남깁니다. 로컬 시각(KST)으로 남기면 미국 장 마감 시각과 비교할 때 헷갈립니다.
- **양:** 요청 단위 `DEBUG` 로그는 백필할 때 수백만 줄이 될 수 있습니다. Cloud Logging 무료 수집량은 프로젝트당 월 50GiB라 일 배치는 여유가 있지만, 백필할 때는 `LOG_LEVEL=INFO`로 실행합니다.

### 4. 선택지와 트레이드오프

| 기준 | A. 표준 logging + 직접 만든 JSON Formatter | B. 표준 logging + python-json-logger | C. structlog (+ ProcessorFormatter) |
| --- | --- | --- | --- |
| 추가 의존성 | 없음 | 1개 | 1개 |
| 필드 이름 통제 | 완전히 직접 정함 | 설정으로 바꿈 | 프로세서로 바꿈 |
| `run_id` 자동 부착 | `contextvars` + Filter 직접 구현 | 같음(직접 구현) | `bind_contextvars` 내장 |
| 외부 라이브러리 로그 JSON화 | 루트 핸들러로 자동 | 같음 | `ProcessorFormatter` 설정 필요 |
| 코드 양 | 50~80줄 정도 예상 | 30줄 정도 예상 | 40줄 정도 예상, 개념(프로세서 체인)이 추가됨 |
| 호출 방식 | `log.info("msg", extra={...})` | 같음 | `log.info("msg", key=value)`로 더 간결 |
| 학습 가치 | logging 내부 구조를 직접 이해 | 낮음 | 구조화 로깅 패턴(프로세서) 학습 |
| 위험 | 직접 만든 코드의 버그 | 라이브러리 유지보수 | 설정이 두 겹(structlog + logging)이라 처음엔 헷갈림 |

- 표준 logging이 쓰기 속도는 가장 빠르다는 벤치마크가 있지만, 이 프로젝트의 병목은 네트워크 요청이라 차이가 의미 없습니다.
- `google-cloud-logging` 클라이언트 라이브러리도 있지만 제외합니다. Cloud Run은 표준 출력을 자동 수집하므로 필요 없고, 로컬에서 GCP 인증을 요구하게 됩니다.

### 5. 제안

- **A(표준 logging + 직접 만든 Formatter)를 추천합니다.**
  - 필드 이름(plan.md §2④의 스키마)을 정확히 통제할 수 있습니다.
  - 의존성이 없어서 0001의 재현성 원칙과 맞습니다.
  - 외부 라이브러리 로그가 추가 설정 없이 같은 형식으로 나옵니다.
  - 마스킹을 Formatter의 마지막 단계(문자열이 된 직후) 한 곳에 두어, 어떤 경로로 들어온 키도 놓치지 않습니다.
- C(structlog)는 호출 문법이 더 깔끔해서, 로그를 많이 쓰게 되면 다시 검토할 가치가 있습니다.
- 실험을 한다면: `exp/logger-stdlib`, `exp/logger-structlog` 브랜치에서 같은 시나리오(`run_id` 부착, 외부 라이브러리 경고, 키가 든 URL 예외)를 돌려 출력과 코드 양을 비교합니다. 예상은 "둘 다 요구사항을 충족하고, 코드 양은 비슷하며, structlog는 설정 코드가 더 길다"입니다.

### 6. 만들 모듈의 모양(제안)

```python
from quant_lakehouse.log import configure_logging, get_logger

configure_logging(component="collector.yfinance")  # 진입점에서 한 번. run_id가 없으면 새로 만듦
log = get_logger(__name__)
log.info(
    "download ok", extra={"event": "fetch_ok", "source": "yfinance", "entity": "AAPL", "rows": 252}
)
```

- 모듈 이름을 `logging`이 아니라 `log`로 한 이유: `quant_lakehouse/logging.py`도 동작은 하지만, 코드를 읽을 때 표준 라이브러리 `logging`과 헷갈립니다.
- `run_id`: 환경변수 `RUN_ID`가 있으면 그 값(나중에 Airflow가 넘김), 없으면 UTC 시각 기반으로 새로 만듭니다.
- 비밀값: 환경변수 중 이름이 `_KEY`, `_TOKEN`, `_SECRET`, `_PASSWORD`로 끝나는 값을 모아 두고, 로그 문자열에 그 값이 나오면 `***`로 바꿉니다. 여기에 `api_key=`, `crtfc_key=` 같은 파라미터 패턴도 함께 가립니다.
- 확인 방법: 테스트 파일은 요청이 있을 때만 만듭니다. 대신 키가 든 URL로 예외를 일부러 일으켜, 출력에 키가 없는지를 직접 실행해서 보여 드립니다.

### 참고 출처

- [Cloud Logging: 구조화 로그와 특수 JSON 필드](https://docs.cloud.google.com/logging/docs/structured-logging)
- [Cloud Run: 로깅](https://docs.cloud.google.com/run/docs/logging)
- [structlog: 표준 logging과 함께 쓰기(ProcessorFormatter)](https://www.structlog.org/en/stable/standard-library.html)
- [structlog: contextvars](https://www.structlog.org/en/stable/contextvars.html)
- [structlog: 로깅 모범 사례](https://www.structlog.org/en/stable/logging-best-practices.html)
- [structlog vs 표준 logging 비교(2026)](https://docs.bswen.com/blog/2026-04-29-structlog-vs-stdlib-logging)
- [logging vs loguru vs structlog 속도 벤치마크](https://dev.to/tildalice/logging-vs-loguru-vs-structlog-speed-api-benchmarks-44ah)

## 확인

**사용자 결정 (2026-12-20)**

> A안으로 진행

- 표준 logging + 직접 만든 JSON Formatter로 정했습니다. 브랜치 실험은 하지 않습니다.

**구현 파일 목록 승인**

- 제안: `src/quant_lakehouse/log.py`, `docs/decisions/0002-json-logger.md`, 이 학습 기록
- 사용자 답: "이대로 구현"

## 구현

| 파일 | 내용 |
| --- | --- |
| `src/quant_lakehouse/log.py` | `configure_logging`, `get_logger`, `register_secret`, `mask`, `JsonFormatter` |
| `docs/decisions/0002-json-logger.md` | ADR 0002 |

- 관련 ADR: [0002 공통 JSON 로거 구현 방식](../decisions/0002-json-logger.md)
- 확인: 임시 스크립트(저장소 밖)로 시나리오 9개를 실행했습니다. 결과 표는 ADR에 있습니다. 가짜 키를 넣은 예외에서 파일 전체의 키 노출 0건, DuckDB `read_json_auto`로 모든 줄을 읽음, `ruff check`·`ruff format --check` 통과.
- DuckDB는 `uv run --with duckdb`로 일회성으로만 썼습니다. 프로젝트 의존성과 `uv.lock`은 바뀌지 않았습니다.

**예상과 다르게 된 점**

- **`run_id`를 `contextvars`에 두지 않았습니다.** 강의에서는 `contextvars`로 전달한다고 설명했지만, Python 3.13에서 새 스레드를 만들어 확인해 보니 메인에서 설정한 값이 아니라 기본값이 보였습니다. 공식 문서에서 3.13 동작을 명확히 찾지 못해 직접 실험으로 확인했습니다. `run_id`와 `component`는 프로세스 전체에서 하나인 값이라 모듈 변수가 더 맞습니다. `contextvars`는 작업마다 다른 값(병렬 수집 때의 종목 등)에 쓰는 도구입니다.
- **ruff 0.17은 Markdown 안의 Python 코드 블록도 포맷합니다.** `ruff format --check`가 이 학습 기록의 예시 코드를 지적해, 예시를 ruff 형식으로 고쳤습니다. 앞으로 학습 기록과 ADR의 코드 예시도 ruff 검사 대상입니다.
- `warnings.warn`의 메시지에는 경고가 난 파일의 전체 경로가 들어갑니다. Cloud Run에서는 컨테이너 안 경로라 문제가 없지만, 로컬 로그에는 PC 경로가 남습니다.

## 한 줄씩 해설

### 모듈 설명과 import

```python
"""모든 모듈이 공유하는 JSON 로깅 설정.

진입점에서 configure_logging()을 한 번 호출하고, 각 모듈은 get_logger(__name__)로 로거를 얻는다.
로그 형식과 필드는 docs/plan.md §2④를 따른다.
"""
```
- 이 모듈의 사용 규칙(진입점에서 한 번 설정, 모듈은 로거만 얻기)과 필드 기준 문서를 적었습니다.

```python
import json
import logging
import os
import re
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
```
- 모두 표준 라이브러리입니다. A안을 고른 이유(의존성 없음)가 여기서 드러납니다.
- `UTC`는 Python 3.11부터 생긴 `timezone.utc`의 별칭입니다. ruff의 `UP` 규칙이 이 형태를 권장합니다.

### 상수

```python
_MASK = "***"
```
- 비밀값 자리에 넣을 문자열입니다.

```python
_MIN_SECRET_LENGTH = 8
```
- 이보다 짧은 값은 마스킹 대상으로 등록하지 않습니다. 예를 들어 `RETRY_KEY=1` 같은 환경변수가 있으면, 로그의 모든 `1`이 `***`가 되어 로그가 망가지기 때문입니다.

```python
_SECRET_ENV_SUFFIXES = ("_KEY", "_TOKEN", "_SECRET", "_PASSWORD")
```
- 이름이 이렇게 끝나는 환경변수의 값을 비밀값으로 봅니다. `FRED_API_KEY`, `DART_API_KEY` 같은 이름을 쓰면 자동으로 가려집니다. 앞으로 비밀값 환경변수 이름은 이 규칙을 따라야 합니다.

```python
_SECRET_PARAM = re.compile(
    r"(?i)\b(api_?key|crtfc_key|access_token|token|password|secret)=([^&\s\"'\\]+)"
)
```
- 두 번째 방어선입니다. 값이 등록되지 않았어도 `api_key=...` 같은 모양이면 값 부분을 가립니다.
- `(?i)`: 대소문자 무시. `\b`: 단어 경계(예: `my_token=`의 `token`이 아니라 단어 시작부터 맞춤).
- `api_?key`: `apikey`와 `api_key`를 모두 잡습니다. `crtfc_key`는 OpenDART의 인증키 파라미터 이름입니다.
- `([^&\s\"'\\]+)`: 값은 `&`(다음 파라미터), 공백, 따옴표, 백슬래시 전까지입니다. 백슬래시를 넣은 이유는 JSON 문자열 안에서 따옴표가 `\"`로 바뀌어 있기 때문입니다.

```python
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}
```
- `LogRecord`가 기본으로 가진 속성 이름(`name`, `levelno`, `pathname`, `lineno` 등)의 집합입니다. 빈 `LogRecord`를 하나 만들어 속성을 뽑았습니다.
- `extra={...}`로 넘긴 값은 `LogRecord`의 속성으로 붙습니다. 이 집합에 없는 속성만 골라내면 사용자가 넘긴 필드만 남습니다.
- `message`, `asctime`은 포맷 과정에서 나중에 생기는 속성이라 따로 더했습니다.

### 상태

```python
_secrets: set[str] = set()
```
- 등록된 비밀값 모음입니다. 집합이라 같은 값이 두 번 들어가지 않습니다.

```python
_context = {"run_id": "unset", "component": "unset"}
```
- 이번 실행의 `run_id`와 `component`입니다. 모듈 변수라 모든 스레드에서 같은 값이 보입니다. `configure_logging`을 부르기 전에 로그가 찍히면 `"unset"`으로 나와서, 설정을 빠뜨렸다는 것을 로그에서 바로 알 수 있습니다.

### `register_secret`

```python
def register_secret(value: str) -> None:
    """환경변수 밖에서 얻은 비밀값(예: Secret Manager)을 마스킹 대상에 추가한다."""
    if len(value) >= _MIN_SECRET_LENGTH:
        _secrets.add(value)
        _secrets.add(json.dumps(value)[1:-1])
```
- 클라우드에서는 키를 Secret Manager에서 읽어 오므로 환경변수에 없을 수 있습니다. 그때 이 함수로 등록합니다.
- `json.dumps(value)[1:-1]`: 값을 JSON 문자열로 바꿨을 때의 모양입니다. 마스킹은 JSON 한 줄이 만들어진 *뒤*에 하므로, 키에 따옴표나 백슬래시가 있으면 `\"`, `\\`로 바뀌어 원래 값과 모양이 달라집니다. 두 모양을 모두 등록해 둡니다. `[1:-1]`은 앞뒤 큰따옴표를 뗍니다.

### `mask`

```python
def mask(text: str) -> str:
    """등록된 비밀값과 URL의 키 파라미터 값을 가린다."""
    for secret in sorted(_secrets, key=len, reverse=True):
        text = text.replace(secret, _MASK)
    return _SECRET_PARAM.sub(lambda m: f"{m.group(1)}={_MASK}", text)
```
- 긴 값부터 바꿉니다. 한 비밀값이 다른 비밀값을 포함할 때, 짧은 것을 먼저 바꾸면 긴 값의 일부가 남을 수 있기 때문입니다.
- 마지막 줄은 파라미터 패턴의 값 부분(`m.group(2)`)을 버리고, 이름(`m.group(1)`)과 `=***`만 남깁니다.

### `JsonFormatter`

```python
class JsonFormatter(logging.Formatter):
    """LogRecord 하나를 JSON 한 줄로 바꾸고, 비밀값을 가린다."""

    def format(self, record: logging.LogRecord) -> str:
```
- 표준 `Formatter`를 상속해 `format`만 바꿨습니다. 핸들러가 로그를 쓰기 직전에 이 메서드를 부릅니다.

```python
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
```
- `record.created`는 로그가 만들어진 시각(유닉스 초)입니다. UTC로 바꿔 밀리초까지의 ISO 8601 문자열로 씁니다. 예: `2026-12-20T04:43:08.593+00:00`.
- 필드 이름 `timestamp`는 Cloud Logging이 특수 필드로 인식해 로그 항목의 시각으로 씁니다.

```python
            "severity": record.levelname,
```
- `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`입니다. Cloud Logging의 심각도 이름과 같아서 그대로 인식됩니다.

```python
            "message": record.getMessage(),
```
- `log.info("rows=%s", 252)`처럼 인자를 넘긴 경우 `getMessage()`가 합쳐 줍니다.

```python
            "component": _context["component"],
            "run_id": _context["run_id"],
```
- 모듈 변수에서 꺼내므로 어느 스레드에서 찍든 같은 값입니다.

```python
            "event": "log",
```
- 기본값입니다. 외부 라이브러리 로그처럼 `event`를 넘기지 않은 로그는 `"log"`가 됩니다. 집계 쿼리에서 `event = 'log'`로 "분류되지 않은 로그"를 따로 볼 수 있습니다.

```python
            "logger": record.name,
        }
```
- 로그를 만든 로거 이름입니다. `urllib3.connectionpool`, `py.warnings`처럼 어느 라이브러리에서 왔는지 알 수 있습니다. plan.md 스키마에는 없던 필드라 추가했습니다.

```python
        entry.update({k: v for k, v in vars(record).items() if k not in _RESERVED})
```
- `extra`로 넘긴 필드만 골라 덮어씁니다. 그래서 `extra={"event": "fetch_ok"}`가 기본값 `"log"`를 대신합니다.

```python
        if record.exc_info and record.exc_info[0] is not None:
```
- `log.exception(...)`이나 `exc_info=True`로 찍은 로그만 처리합니다. 두 번째 조건은 예외가 없는 곳에서 `exc_info=True`를 쓰면 `(None, None, None)`이 들어오기 때문에 넣었습니다.

```python
            exc_type, exc, _ = record.exc_info
            entry.setdefault("error_type", exc_type.__name__)
            entry.setdefault("error", str(exc))
```
- plan.md 스키마의 `error_type`, `error` 필드입니다. `setdefault`라서 호출하는 쪽이 `extra`로 직접 넣은 값이 있으면 그것을 존중합니다.

```python
            entry["traceback"] = self.formatException(record.exc_info)
```
- 전체 호출 스택 문자열입니다. 여러 줄이지만 JSON 안에서는 `\n`으로 들어가 한 줄을 유지합니다.

```python
        return mask(json.dumps(entry, ensure_ascii=False, default=str))
```
- `ensure_ascii=False`: 한글 메시지를 `\uXXXX`로 바꾸지 않고 그대로 씁니다.
- `default=str`: `datetime`이나 `Path`처럼 JSON이 모르는 값이 `extra`로 들어와도 문자열로 바꿔 로그가 실패하지 않게 합니다.
- `mask(...)`를 맨 마지막에 둔 것이 핵심입니다. 메시지, 예외, traceback, `extra`가 모두 합쳐진 최종 문자열을 한 번에 검사하므로, 키가 어느 경로로 들어와도 놓치지 않습니다.

### `configure_logging`

```python
def configure_logging(
    component: str,
    *,
    run_id: str | None = None,
    level: str | None = None,
    log_dir: str | None = None,
) -> str:
```
- `*` 뒤의 인자는 이름을 붙여야만 넘길 수 있습니다. `configure_logging("x", "INFO")`처럼 순서를 헷갈려 잘못 넘기는 일을 막습니다.
- `run_id`를 돌려주는 이유는 진입점이 그 값을 Bronze 경로나 다음 작업에 넘길 수 있게 하려는 것입니다.

```python
    run_id = run_id or os.environ.get("RUN_ID") or _new_run_id()
```
- 우선순위는 인자 → 환경변수 `RUN_ID`(나중에 Airflow가 Cloud Run Job에 넘김) → 새로 만들기 순입니다.

```python
    _context["run_id"] = run_id
    _context["component"] = component
```
- 포매터가 읽을 모듈 변수에 저장합니다.

```python
    for name, value in os.environ.items():
        if name.upper().endswith(_SECRET_ENV_SUFFIXES):
            register_secret(value)
```
- 환경변수를 훑어 비밀값을 등록합니다. `endswith`에 튜플을 넘기면 여러 접미사 중 하나라도 맞으면 참입니다.
- 주의: `.env`를 읽어 환경변수에 올리는 작업은 이 함수보다 *먼저* 해야 합니다.

```python
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
```
- 표준 출력 핸들러입니다. 기본 `StreamHandler()`는 표준 에러(stderr)로 씁니다. Cloud Run은 둘 다 수집하지만, 표준 출력으로 통일하면 로컬에서 파이프로 넘기기 쉽습니다.

```python
    log_dir = os.environ.get("LOG_DIR", "logs") if log_dir is None else log_dir
    if log_dir:
```
- 인자가 없으면 환경변수 `LOG_DIR`, 그것도 없으면 `logs`입니다. 빈 문자열이면 파일 출력을 끕니다(클라우드용). `logs/`는 `.gitignore`에 이미 들어 있습니다.

```python
        path = Path(log_dir) / f"{_safe_filename(run_id)}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path, encoding="utf-8"))
```
- 실행마다 파일 하나입니다. Airflow의 `run_id`에는 `:`와 `+`가 들어가는데 Windows 파일 이름에는 `:`를 쓸 수 없어서, 파일 이름만 안전한 문자로 바꿉니다. 로그 안의 `run_id` 값은 원래 그대로입니다.
- `encoding="utf-8"`이 없으면 Windows에서는 기본 인코딩(cp949)으로 써서 한글 로그가 깨질 수 있습니다.

```python
    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        handler.close()
```
- 루트 로거의 기존 핸들러를 모두 떼고 닫습니다. 이 함수를 두 번 불러도 로그가 두 번 찍히지 않게 하려는 것입니다(멱등성). `[:]`로 복사본을 도는 이유는 도는 중에 원본 리스트에서 항목을 빼기 때문입니다.

```python
    formatter = JsonFormatter()
    for handler in handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)
```
- 두 핸들러에 같은 포매터를 붙여 루트 로거에 답니다. 루트에 달았기 때문에 `urllib3`, `yfinance` 같은 외부 라이브러리 로그도 여기로 모입니다.

```python
    root.setLevel((level or os.environ.get("LOG_LEVEL", "INFO")).upper())
```
- 수준은 인자 → `LOG_LEVEL` → `INFO` 순입니다. `.upper()`로 `info`처럼 소문자로 넘겨도 동작합니다.

```python
    logging.captureWarnings(True)
    return run_id
```
- `warnings.warn(...)`으로 나오는 경고(라이브러리의 FutureWarning 등)를 `py.warnings` 로거로 보내 JSON으로 남깁니다. 이게 없으면 경고는 형식 없는 텍스트로 표준 에러에 따로 찍힙니다. 앞에서 말한 yfinance 기본값 변경 같은 신호가 이 경로로 들어옵니다.

### `get_logger`와 보조 함수

```python
def get_logger(name: str) -> logging.Logger:
    """모듈용 로거. 설정은 하지 않고 루트 로거로 전달만 한다."""
    return logging.getLogger(name)
```
- 지금은 `logging.getLogger`와 같습니다. 그래도 둔 이유는 모든 모듈이 이 모듈에서 로거를 얻게 해 두면, 나중에 structlog로 바꾸더라도 호출하는 쪽을 고치지 않아도 되기 때문입니다.

```python
def _new_run_id() -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
```
- 예: `20261220T044308Z-3fa9c1`. 앞부분은 UTC 시각이라 파일을 이름순으로 정렬하면 시간순이 됩니다. 뒤의 무작위 6자리는 같은 초에 두 실행이 시작돼도 겹치지 않게 합니다.

```python
def _safe_filename(run_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", run_id)
```
- 영문, 숫자, `.`, `_`, `-` 외의 문자를 `_`로 바꿉니다. 예: `scheduled__2027-01-05T00:00:00+00:00` → `scheduled__2027-01-05T00_00_00_00_00`.

## 인사이트

- 수집 실패 로그는 운영 기록이면서 동시에 데이터 품질 지표입니다. 실패가 특정 종류의 종목에 몰리면 편향이 되므로, `entity`·`as_of`와 함께 남겨야 나중에 측정할 수 있습니다.
- 비밀값 마스킹은 "키가 어디에 들어가는가"를 모르면 설계할 수 없습니다. 파라미터 이름 기반 마스킹은 URL 경로에 키를 넣는 API에서 뚫리므로, 값 기반 마스킹이 기본이 되어야 합니다.
- 마스킹 위치가 결과를 정합니다. 메시지에서만 가리면 예외 메시지와 traceback으로 키가 샙니다. 최종 JSON 문자열 한 곳에서 가려야 모든 경로를 막을 수 있습니다.
- 값의 범위가 도구를 정합니다. `contextvars`는 "작업마다 다른 값"용이고, `run_id`처럼 "프로세스 전체에 하나인 값"은 모듈 변수가 맞습니다. 강의 때의 설명이 실험으로 바로잡힌 사례입니다.
