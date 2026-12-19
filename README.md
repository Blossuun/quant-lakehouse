# quant-lakehouse

미국(나스닥)과 한국(코스피·코스닥)의 10년 치 일봉, 기업 공시, 거시경제 데이터를 하나의 파이프라인으로 수집·정제해, 퀀트 백테스팅에 바로 쓸 수 있는 데이터 마트를 만드는 GCP 레이크하우스 프로젝트입니다.

## 목표

- **장애에 강한 수집:** 끊겨도 이어받고, 소스가 막히면 교체
- **정합성:** 미래 참조 편향(Look-ahead Bias) 차단, 생존 편향(Survivorship Bias) 대응
- **한·미 통합:** 회계 기준(US-GAAP ↔ K-IFRS) 핵심 항목 매핑, 거래 세션·환율 정렬
- **저비용 운영:** 크레딧 종료 후 Free Tier 중심 월 $20 이하

## 아키텍처

```
Sources ──▶ Cloud Run Jobs ──▶ GCS (Bronze) ──▶ BigQuery + dbt (Silver · Gold)
                    ▲
          Airflow on GCE VM (Cloud Scheduler가 기동, 완료 후 자체 종료)
```

| 시장 | 시세 | 공시·재무 | 거시 |
| --- | --- | --- | --- |
| 미국 | yfinance | SEC EDGAR | FRED |
| 한국 | pykrx / FinanceDataReader | OpenDART | ECOS |

## 진행 상황

- [ ] Phase 1 (MVP): 기반 세팅, 미국 시장 수집·PIT 마트
- [ ] Phase 2 (MVP): Airflow 자동화, 데이터 품질 테스트, BigQuery 벤치마크
- [ ] Phase 3: 한국 시장 통합
- [ ] Phase 4: 백테스트 검증, 대시보드

## 문서

- [기획서](docs/plan.md)
- 설계 결정 기록(ADR): `docs/decisions/`

## 한계

무료 소스를 쓰므로 상장폐지 종목 시세가 없어 생존 편향이 남고, 공시는 접수일 다음 거래일(T+1)부터 반영합니다. 자세한 내용은 [기획서 §6](docs/plan.md#6-알려진-한계와-대응)을 참고하세요. 데이터는 개인·비상업 용도로만 사용하며 원본은 재배포하지 않습니다.
