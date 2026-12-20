# 한·미 통합 퀀트 데이터 레이크하우스 기획서 v3.1

2026년 12월 20일 · @Sunwoo

## 변경 내역

v3.1은 PIT 정합성의 빈틈 3가지(SEC 접수 시각 근거, 재보고 값, 분기 누적값), Bronze 보존 방식, 크레딧 만료일을 바로잡았습니다. v3는 구현 단계의 함정 4가지(VM 종료, 상장폐지 소스, 공시 시각, 벤치마크 설계)를 보완했습니다. v2는 비용 전제, 데이터 소스 리스크, PIT 기준, 범위를 바로잡았습니다.

| 버전 | 문제 | 수정 내용 |
| --- | --- | --- |
| v3.1 | v3는 "SEC는 접수일 날짜만 있어 공시 시각을 쓸 수 없다"고 했지만, submissions API에는 접수 시각(acceptanceDateTime)이 있어 accn으로 연결할 수 있음 | T+1 규칙은 유지하되 근거를 "한·미 규칙 통일과 보수적 반영을 위한 의도된 선택"으로 변경 |
| v3.1 | companyfacts에는 같은 기간 값이 이후 공시에서 반복·재보고되고, frames API는 가장 마지막에 공시된 값을 골라 PIT에 쓰면 미래 참조가 됨 | 팩트를 (CIK, 항목, 기간, 공시일) 단위로 보존하고 as-of 시점까지 공시된 값만 사용. frames API는 쓰지 않음 |
| v3.1 | 10-Q 손익·현금흐름은 연초 누적(YTD) 값이고 4분기는 별도 공시가 없음 | 분기 단독값·4분기·TTM 계산 규칙을 처음부터 정의 |
| v3.1 | 수정주가는 새 배당·분할이 생기면 과거 값이 소급 변경되는데, Bronze를 파티션 덮어쓰기하면 받은 원본 이력이 사라짐 | Bronze는 수집일 경로로 추가만 하고, 멱등 덮어쓰기는 Silver에서 수행 |
| v3.1 | 모듈별 로그 형식과 분석 위치가 정해지지 않아, 장애 원인 추적과 수집 성능 분석을 한곳에서 할 수 없음 | 공통 JSON 로그 형식·run_id를 정의하고, 로컬은 DuckDB, 클라우드는 Cloud Logging + Log Analytics로 중앙 분석(§2④) |
| v3.1 | 크레딧은 이미 사용 중인데 만료일이 적혀 있지 않아 백필 일정의 기준이 없음 | 만료일 2027-03-10을 명시하고, 10년 백필을 그 전에 끝내는 것을 일정 기준으로 삼음 |
| v3 | DAG가 실패하거나 멈춰 종료 태스크에 닿지 못하면 VM이 계속 켜져 과금됨. 부팅 직후 외부 트리거는 Airflow 워밍업 때문에 타이밍이 꼬임 | 종료 태스크에 trigger\_rule=all\_done, GCE max\_run\_duration 2시간으로 하드 컷오프. 외부 트리거 대신 부팅 후 catchup으로 Airflow가 스스로 실행 |
| v3 | 상장폐지 종목 일봉을 무료로 주는 미국 시세 소스는 사실상 없어 탐색에 시간만 낭비됨 | 소스 탐색 단계를 없애고 생존 편향을 한계로 명시. 유니버스 스키마만 확장 가능하게 설계 |
| v3 | SEC companyfacts의 filed와 DART의 rcept\_dt는 날짜만 있어 v2의 "공시 시각 저장" 설계를 구현할 수 없음 | 모든 공시를 접수일 다음 거래일(T+1)부터 반영하는 규칙으로 통일 |
| v3 | 약 800만 행의 일봉 단순 조회로는 파티셔닝 전후 차이가 거의 드러나지 않음 | 시세 × XBRL 팩트 PIT as-of 조인, dbt full refresh vs incremental 비교로 벤치마크 대상 변경. 파티션 단위 선택 근거도 기록 |
| v2 | GCP $300 크레딧은 90일이 지나면 만료되어 "월 $20\~40로 $300 방어"라는 목표가 성립하지 않음 | 크레딧은 90일 안에 백필·초기 실험에 쓰고, 비용 목표를 "크레딧 종료 후 Free Tier 중심으로 월 $20 이하"로 변경 |
| v2 | yfinance는 대량 요청 시 rate limit 차단이 잦아 나스닥 전 종목 10년 백필이 불안정 | 수집기에 속도 제한·지수 백오프·체크포인트를 넣고, 소스를 어댑터로 분리해 대체 소스로 교체 가능하게 설계 |
| v2 | 상장폐지 종목이 빠지면 생존 편향이 생겨 백테스트 결과가 부풀려짐 | 종목 마스터를 일자별 유니버스로 관리, 해결 못 하면 한계로 명시 |
| v2 | KRX 데이터 조회에 로그인이 필요해져 무인 자동화가 깨질 수 있음 | 자격증명은 Secret Manager로 관리하고 세션 만료 시 재로그인, FinanceDataReader를 대체 경로로 준비 |
| v2 | PIT의 "공시일" 기준이 날짜 단위라 장중·장 마감 후 공시를 구분하지 못함 | 공시 시각 기준 반영 규칙 도입(v3에서 T+1 규칙으로 대체) |
| v2 | 한·미 시차 때문에 "전날 미국"의 조인 기준이 모호함 | 미국 종가 시각(UTC) 이후 처음 열리는 한국 거래 세션과 짝짓는 규칙으로 정의 |
| v2 | US-GAAP↔K-IFRS 전체 매핑은 범위가 끝없이 커짐 | 핵심 10개 이내 항목만 매핑하고, 매핑 표는 dbt seed로 버전 관리 |
| v2 | Airflow VM을 하루 몇 시간만 켜면 꺼진 동안 스케줄러도 멈춤 | Cloud Scheduler가 VM을 켜고, DAG 완료 후 VM이 스스로 꺼지는 흐름으로 설계 |
| v2 | 소스 6개·마트 3개·알림·벤치마크를 혼자 하기엔 범위가 큼 | MVP를 "미국 + 운영 자동화·품질·벤치마크"로 정의하고, 자동화를 한국 통합보다 먼저 진행. 이상 탐지 알림은 마지막 순위 |

## 1. 어떤 프로젝트인가

미국(나스닥)과 한국(코스피·코스닥)의 10년 치 일봉, 기업 공시, 거시경제 데이터를 하나의 파이프라인으로 수집·정제해, 바로 분석하거나 퀀트 백테스팅에 쓸 수 있는 데이터 마트를 만듭니다.

**취업용 어필 포인트**

- 대용량 시계열 처리와 장애에 강한 수집(이어받기, 속도 제한, 소스 교체)
- 서로 다른 국가·회계 기준 데이터의 통합
- 금융 데이터 정합성: 미래 참조 오류(Look-ahead Bias) 차단, 생존 편향(Survivorship Bias) 대응
- 크레딧이 끝난 뒤에도 유지 가능한 저비용 아키텍처(FinOps)

**확장성:** 취업 후에도 이 데이터 마트 위에 백테스팅 코드만 얹어 개인 퀀트 기반으로 계속 쓸 수 있습니다.

## 2. 핵심 구현 내용

목표는 세 가지입니다. 끊겨도 이어서 받는 수집, 미래 정보와 생존 편향이 섞이지 않는 정제, 바로 쓸 수 있는 Gold 마트입니다.

### ① 무료 데이터 소스 6개 수집

| 시장 | 데이터 | 소스 | 주의점 |
| --- | --- | --- | --- |
| 미국 | 나스닥 전 종목 10년 일봉 | yfinance(1차 후보), 대체 소스 검토 | rate limit 차단, 상장폐지 종목 누락 |
| 미국 | 재무제표, 내부자 거래(Form 4) | SEC EDGAR API | 요청 속도 제한, User-Agent 필수 |
| 미국 | 거시지표 | FRED API | API 키 필요 |
| 한국 | 코스피·코스닥 전 종목 10년 일봉 | KRX(pykrx), FinanceDataReader(대체) | KRX 로그인 필요 |
| 한국 | 재무제표, 주요 공시 | OpenDART API | 일일 호출 한도 |
| 한국 | 환율, 금리 | 한국은행 ECOS API | API 키 필요 |

수집기 공통 설계:

- **어댑터 구조:** 소스마다 같은 인터페이스(fetch → validate → write)를 구현해, 소스가 막히면 어댑터만 바꿉니다.
- **이어받기:** 종목·기간 단위 체크포인트를 저장해 중단 지점부터 재개합니다.
- **속도 제한:** 소스별 요청 속도 상한과 지수 백오프를 적용합니다.
- **원본 보존:** 받은 원본은 GCS Bronze에 수집일 경로(`ingest_date=YYYY-MM-DD/`)로 추가만 하고 덮어쓰지 않습니다. 소스가 과거 값을 고쳐도(수정주가 소급 변경, 재보고) "언제 무엇을 받았는지"가 남아 재처리할 수 있습니다.
- **멱등 적재:** Silver부터는 같은 날짜를 다시 처리해도 결과가 같도록 파티션 단위로 덮어씁니다.
- **자격증명:** API 키와 KRX 계정은 Secret Manager에서 읽습니다.

### ② 데이터 정제 및 통합

- **한·미 회계 기준 통합:** 매출, 영업이익, 순이익, 자산, 부채, 자본 등 핵심 10개 이내 항목만 공통 스키마로 맞춥니다. US-GAAP 태그 ↔ K-IFRS 계정 매핑 표는 dbt seed로 관리합니다.
- **Point-in-Time(PIT) 조인:** 결산일이 아니라 공시일을 기준으로 조인합니다. 모든 공시는 접수일 다음 거래일(T+1)부터 반영합니다.
  - **T+1을 고른 이유:** SEC는 submissions API의 acceptanceDateTime으로 접수 시각을 알 수 있지만, DART의 rcept\_dt는 날짜만 있습니다. 한·미 규칙을 하나로 통일하고 미래 참조를 확실히 막기 위해, 장중 공시 몇 시간의 정보는 의도적으로 포기합니다.
  - **재보고·정정:** companyfacts에는 같은 기간 값이 이후 공시(다음 해 10-K, 정정공시)에서 반복·재보고됩니다. 팩트를 (CIK, 항목, 기간, 공시일·accn) 단위로 모두 보존하고, as-of 시점까지 공시된 값 중 가장 최근 값을 씁니다. frames API는 마지막에 공시된 값만 주므로 PIT에 쓰지 않습니다.
  - **분기 값:** 10-Q의 손익·현금흐름은 연초 누적(YTD) 값이고 4분기는 별도 공시가 없습니다. 분기 단독값은 누적값의 차이로, 4분기는 연간(10-K) − 9개월 누적(3분기 10-Q)으로 구하고, TTM은 최근 4개 분기 단독값의 합으로 계산합니다. 4분기 값의 공시일은 10-K 공시일입니다. 실제 기업 데이터로 이 규칙을 먼저 검증합니다.
  - **주가 기준:** 수익률·모멘텀은 수정주가로, PER·PBR 같은 밸류에이션은 원주가 × 그 시점까지 공시된 주식 수로 계산합니다. 수정주가에 공시 주식 수를 곱하면 분할 전후로 값이 틀어집니다.
- **생존 편향 대응:** 무료 시세 소스에는 상장폐지 종목의 과거 일봉이 사실상 없어, 데이터 수준에서 완전히 제거할 수는 없습니다. 종목 마스터만 일자별 유니버스(상장일·상장폐지일 포함) 스키마로 설계해 나중에 데이터를 붙일 수 있게 하고, 한계로 명시합니다.
- **글로벌 캘린더·환율 정렬:** 미국 서머타임, 양국 휴장일, 주말 환율 결측을 보정합니다.

### ③ Gold 마트 3종

1. **통합 팩터 마트:** `(날짜, 시장, 종목)` 기준 일별 주가, 재무 지표(PER·PBR 등), 모멘텀, 변동성.
2. **한·미 선행지표 마트:** 미국 빅테크·반도체 움직임이 한국 관련주 시가·변동성에 미치는 영향. 미국 종가 시각(UTC) 이후 처음 열리는 한국 거래 세션과 짝짓습니다.
3. **이상 탐지·내부자 거래 알림(후순위):** 임원 자사주 집중 매수, 거래량·변동성 급등을 감지해 Slack으로 알립니다.

### ④ 로깅과 중앙 분석

모든 모듈(수집기, dbt, Airflow, 품질 테스트)이 같은 형식의 자세한 로그를 남기고, 한곳에서 SQL로 분석할 수 있게 합니다. 로컬과 클라우드에서 같은 형식을 써서 로컬에서 만든 분석 쿼리를 그대로 옮깁니다.

**로그 형식:** 한 줄에 JSON 하나(JSON Lines)를 표준 출력으로 씁니다. Cloud Run은 표준 출력의 JSON을 자동으로 구조화 로그(`jsonPayload`)로 수집하고, `severity`·`message` 필드는 로그 항목의 심각도·본문으로 인식합니다.

| 필드 | 내용 | 예 |
| --- | --- | --- |
| `timestamp`, `severity`, `message` | 시각(UTC), 수준, 본문 | `INFO` |
| `component` | 모듈 이름 | `collector.yfinance`, `dbt`, `dq` |
| `run_id` | 한 번의 배치 실행 ID. Airflow `run_id`를 Cloud Run Job 환경변수로 넘겨 모든 모듈이 공유 | `scheduled__2027-01-05` |
| `event` | 정해진 이벤트 이름 | `fetch_start`, `fetch_ok`, `retry`, `fetch_fail`, `write_ok`, `dq_fail` |
| `source`, `entity`, `as_of` | 데이터 소스, 종목(CIK·종목코드), 대상 날짜 | `sec`, `0000320193` |
| `rows`, `bytes`, `duration_ms`, `attempt` | 처리량·소요 시간·재시도 횟수 | |
| `error_type`, `error` | 예외 종류와 메시지(실패 시) | `HTTPError` |

- **수준:** 요청 단위 상세는 `DEBUG`, 종목·파티션 단위 결과는 `INFO`, 재시도는 `WARNING`, 최종 실패는 `ERROR`. 기본 수준은 환경변수 `LOG_LEVEL`로 바꿉니다.
- **비밀값 마스킹:** FRED·ECOS·OpenDART는 API 키를 URL 쿼리에 넣으므로, URL·헤더·예외 메시지를 로그에 쓰기 전에 키를 가립니다.
- **dbt:** `--log-format json`으로 같은 방식의 JSON 로그를 남깁니다.

**중앙 분석 위치**

| 단계 | 수집 | 분석 |
| --- | --- | --- |
| 로컬 | 실행마다 `logs/<run_id>.jsonl` 파일 | DuckDB `read_json_auto('logs/*.jsonl')`로 SQL 분석 |
| 클라우드 | Cloud Run은 표준 출력이 자동 수집됨. Airflow VM은 Ops Agent의 files 수신기 + JSON 파싱으로 Cloud Logging에 보냄 | Log Analytics로 업그레이드한 로그 버킷에서 SQL 분석. 시세·품질 테이블과 조인할 때만 linked BigQuery dataset 사용 |

| 선택지 | 비용 | 장점 | 단점 |
| --- | --- | --- | --- |
| Cloud Logging + Log Analytics (기본안) | 프로젝트당 월 50GiB까지 수집 무료, Log Analytics 쿼리 추가 과금 없음, 30일 보존 포함 | 설정이 거의 없음, Cloud Run 자동 연동 | 30일 넘게 보존하면 과금 |
| 로그 싱크로 BigQuery 테이블에 적재 | BigQuery 저장·쿼리 과금 | 파이프라인 데이터와 자유롭게 조인, 장기 보존 | 싱크·스키마 관리 필요 |
| 자체 구축(Loki·ELK 등) | 상시 VM 비용 | 도구 선택 자유 | 상시 클러스터를 쓰지 않는 비용 원칙과 충돌 |

클라우드 이전 시 기본안으로 시작하고, 보존 기간이나 조인 요구가 생기면 ADR로 다시 판단합니다. linked dataset을 BigQuery 엔진으로 조회할 때의 과금 방식은 공식 문서에서 확인하지 못해, 사용 전에 확인합니다.

**분석 예:** 소스별 실패율·재시도 횟수, 종목별 수집 소요 시간 분포, run별 처리 행 수 추이, 품질 테스트 실패 목록.

## 3. 비용 전략

크레딧이 끝난 뒤에도 Free Tier 중심으로 월 $20 이하에서 운영하는 것이 목표입니다. 목표 금액은 Phase 1 실측 후 확정합니다.

- **$300 크레딧(사용 중, 2027-03-10 만료, 일시 중지·연장 불가):** 10년 치 백필, 초기 실험처럼 한 번에 비용이 큰 작업에 집중해서 씁니다. 10년 백필은 만료일 전에 끝냅니다. 90일이 끝나기 전에 유료 계정으로 전환해야 리소스가 중지되지 않습니다.
- **크레딧 종료 후:** 일 배치만 Free Tier 범위 안에서 돌리고, 넘는 부분을 월 비용으로 측정해 README에 기록합니다.

| 구성 요소 | 역할 | 비용 통제 방법 |
| --- | --- | --- |
| Cloud Run Jobs | 수집기 실행 | 실행 시간만 과금 |
| GCS | Bronze 원본 저장 | 수명 주기 규칙으로 오래된 원본은 저렴한 등급으로 이동 |
| BigQuery + dbt | Silver·Gold 변환, 마트 | 파티셔닝·클러스터링·증분 적재, 쿼리 최대 청구 바이트 제한 |
| GCE VM + Airflow | 일·주 배치 오케스트레이션 | Cloud Scheduler가 VM 기동 → 종료 태스크(trigger\_rule=all\_done)로 자체 종료 + max\_run\_duration 2시간 하드 컷오프 |
| Cloud Billing | 예산 관리 | 예산 알림(50%·90%·100%) |

상시 클러스터(Cloud Composer, Dataproc)는 쓰지 않습니다. Airflow를 VM으로 직접 운영하는 이유(비용)와 대안(Cloud Scheduler + Cloud Run Jobs만 쓰는 구조)의 트레이드오프는 README에 기록합니다.

## 4. 단계별 할 일

Phase 1과 2만 끝내도 완결된 포트폴리오(MVP)가 됩니다. 한국 통합과 퀀트 검증은 확장 단계입니다.

### Phase 1 (MVP): 기반 세팅과 미국 시장

- GCP 프로젝트에 예산 알림·쿼리 최대 청구 바이트 제한 설정
- Terraform으로 GCS, BigQuery, Cloud Run, Secret Manager 구성
- 미국 시세 소스 선정: rate limit 테스트(상장폐지 종목 소스는 찾지 않고 한계로 명시)
- 나스닥 시세 + SEC EDGAR + FRED 수집기(어댑터·체크포인트·속도 제한) 구현
- 10년 치 백필(크레딧 기간 안에 완료)
- 일자별 종목 유니버스와 미국 단독 PIT 조인 마트 완성

### Phase 2 (MVP): 운영 자동화와 품질·성능 증명

- GCE VM에 Airflow 구축: Cloud Scheduler로 기동하고, 부팅 후 catchup으로 밀린 실행을 스스로 처리. 종료 태스크(trigger\_rule=all\_done)와 max\_run\_duration으로 이중 종료
- 데이터 품질 테스트: 결측치, 음수 가격, 공시일 역전, 상장폐지 이후 시세 존재
- 깨진 데이터는 격리 테이블(DLQ)로 보내고 Slack 알림
- BigQuery 튜닝 벤치마크: 시세 × SEC XBRL 팩트 테이블의 PIT as-of 조인, dbt full refresh vs incremental 배치의 스캔 용량·실행 시간 비교. 테이블 크기에 맞춘 파티션 단위(일·월)와 클러스터링 선택 근거도 수치로 기록
- 크레딧 종료 후 월 비용 실측

### Phase 3 (확장): 한국 시장 통합

- KRX 시세(대체: FinanceDataReader) + OpenDART + ECOS 수집기 추가, 10년 치 백필
- 핵심 항목 US-GAAP ↔ K-IFRS 매핑(dbt seed), 통합 재무 테이블 구축
- 한·미 거래 세션 캘린더와 환율 테이블로 한·미 선행지표 마트 완성

### Phase 4 (확장): 퀀트 검증과 마무리

- 팩터 마트로 간단한 백테스트를 돌려 미래 참조·생존 편향이 없는지 검증
- Looker Studio 대시보드 연결
- 이상 탐지·내부자 거래 알림(시간이 남으면)
- README: 아키텍처, 비용 실측치, 트레이드오프, 트러블슈팅, 벤치마크 수치

## 5. 개발 진행 방식

설계는 완성형으로 두고, 개발은 작게 시작해 문제가 생길 때 설계 요소를 하나씩 채웁니다. 문제를 겪고 해결한 과정이 README의 트러블슈팅 소재가 됩니다.

**처음부터 넣을 것 (나중에 고치면 비싸거나 사고가 나는 것)**

- 예산 알림, BigQuery 쿼리 최대 청구 바이트 제한, VM max\_run\_duration
- API 키는 코드에 넣지 않기: 로컬은 .env, 클라우드는 Secret Manager
- Bronze는 수집일 경로로 추가만, Silver부터 멱등 적재
- 공시 T+1 반영 규칙: 나중에 바꾸면 마트 전체를 다시 계산해야 함
- 재보고 값 보존, 분기 단독값·4분기·TTM 계산 규칙, 수정주가·원주가 사용 기준: 위와 같은 이유
- 공통 JSON 로그 형식과 run_id, 비밀값 마스킹: 모듈이 늘어난 뒤 바꾸면 모든 모듈과 분석 쿼리를 고쳐야 함

**필요해질 때 넣을 것**

- 어댑터 구조: 소스가 실제로 막힐 때 분리
- 체크포인트·백오프: 백필 중 끊김을 겪은 뒤
- DLQ, Slack 알림, Airflow: 수동 실행이 번거로워질 때(Airflow VM의 Ops Agent 로그 수집도 이때)
- Terraform: 리소스 구성이 어느 정도 굳은 뒤

**첫 걸음**

1. 로컬 Python으로 나스닥 10\~20개 종목, 1년 치 일봉을 받아 Parquet로 저장
2. 같은 종목의 SEC 재무 데이터를 받아 로컬 DuckDB로 PIT 조인 검증
3. 결과가 맞으면 GCS와 BigQuery로 이전(크레딧 만료일 2027-03-10 전에 10년 백필 완료)
4. 종목 수와 기간을 늘리며 생기는 문제(rate limit, 끊김)를 해결하고 기록

## 6. 알려진 한계와 대응

무료 소스에 기대는 만큼, 해결하지 못한 한계는 숨기지 않고 README에 명시합니다.

| 한계 | 대응 |
| --- | --- |
| 무료 시세 소스의 차단·사양 변경 | 어댑터 교체, 원본 GCS 보존, 수집 실패 알림 |
| 무료 시세 소스에 상장폐지 종목이 없어 생존 편향이 남음 | 유니버스 스키마로 확장 여지를 두고, 백테스트 결과 해석 시 한계로 명시 |
| 공시를 T+1로 반영해 장중 공시 정보 일부를 포기함 | 미래 참조 오류 차단을 우선한 의도된 트레이드오프로 명시 |
| 회계 기준 매핑은 핵심 항목에 한정된 근사치 | 매핑 표와 기준을 dbt seed·문서로 공개 |
| 소스별 수정주가 계산 방식 차이 | 원주가와 수정주가를 따로 저장하고 방식을 명시 |
| 데이터 제공처 약관 | 개인·비상업 포트폴리오 용도로만 사용, 원본 데이터는 재배포하지 않음 |

## 출처

- [Google Cloud 무료 기능 및 무료 체험](https://docs.cloud.google.com/free): $300 크레딧 90일 조건
- [Google Cloud Free Trial FAQ](https://cloud.google.com/signup-faqs?hl=en): 가입 즉시 90일 시작, 일시 중지·연장 불가
- [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces): submissions·companyfacts·frames API, frames는 마지막 공시 값 집계
- [Cloud Run 로깅](https://docs.cloud.google.com/run/docs/logging): 표준 출력 JSON의 구조화 로그 수집
- [Cloud Logging 구조화 로그](https://docs.cloud.google.com/logging/docs/structured-logging): severity·message 등 특수 필드
- [Google Cloud Observability 가격](https://cloud.google.com/products/observability/pricing?hl=en): 월 50GiB 무료, Log Analytics 쿼리 무료, 30일 보존
- [Log Analytics linked dataset](https://docs.cloud.google.com/logging/docs/analyze/query-linked-dataset): BigQuery에서 로그 조회
- [Ops Agent 구성](https://docs.cloud.google.com/monitoring/agent/ops-agent/configuration): VM 로그 파일 수집
- [yfinance Price Repair](https://ranaroussi.github.io/yfinance/advanced/price_repair.html): 수정주가 조정 누락 사례
- [Compute Engine VM 실행 시간 제한](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime): max\_run\_duration으로 VM 자동 중지
- [pykrx GitHub](https://github.com/sharebook-kr/pykrx): KRX 로그인 환경변수 필요
- [yfinance rate limit 이슈](https://github.com/ranaroussi/yfinance/discussions/2431): 장시간 차단 사례
