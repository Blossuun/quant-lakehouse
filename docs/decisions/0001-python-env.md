# 0001 Python 버전과 패키지 관리 도구

- 날짜: 2026-12-20
- 상태: 결정
- 학습 기록: [docs/learning/0001-python-env.md](../learning/0001-python-env.md)

## 맥락

이후 모든 코드(수집기, 검증, dbt)가 돌아갈 Python 버전과 패키지 관리 도구를 정해야 한다. 퀀트 결과를 다시 낼 수 있으려면 라이브러리 버전을 고정해야 한다. 또 dbt처럼 Python 지원이 늦게 따라오는 의존성이 버전 상한을 정한다. 이 PC의 기본 Python은 3.15.2다.

## 선택지와 트레이드오프

**패키지 관리 도구**

| 기준 | uv | Poetry | pip + venv |
| --- | --- | --- | --- |
| 잠금 파일 | `uv.lock`(OS 공통) | `poetry.lock` | 기본 없음 |
| Python 설치 관리 | 내장 | 없음 | 없음 |
| 속도 | 가장 빠름(블로그 벤치마크 기준) | 느림 | 중간 |
| 위험 | 비교적 새 도구, 일부 보안 스캐너 지원이 늦음 | 느림 | 재현성을 직접 챙겨야 함 |

**Python 버전**

| 기준 | 3.15 | 3.14 | 3.13 |
| --- | --- | --- | --- |
| dbt Core 지원 | 없음 | 1.12 이상 | 1.11 이상 |
| 위험 | dbt 도입 때 막힘 | 일부 라이브러리 wheel이 늦을 수 있음 | 지원 종료가 가장 먼저 옴 |

## 예상

브랜치 실험(`exp/env-uv`, `exp/env-pip`)을 계획했고, 예상은 다음과 같았다.

- 설치 시간은 uv가 가장 짧다.
- 3.15는 dbt-bigquery 의존성 해결에 실패한다.
- 3.13·3.14는 성공한다.

## 실험 방법과 결과

**실험은 생략했다.** dbt 공식 호환표만으로 Python 버전을 판단할 근거가 충분하고, 패키지 관리자는 학습과 운영 모두에서 uv의 장점이 분명하다는 사용자 결정이다.

구현 후 확인한 것:

- `uv add --dev ruff pytest`로 잠금 파일을 만들었다. 설치된 버전은 Python 3.13.5(uv 관리), pytest 9.2.0, ruff 0.17.8이다.
- `uv sync --locked`가 잠금 파일과 일치하는 상태로 통과했다.
- 패키지 import와 `ruff check`, `ruff format --check`가 모두 통과했다.

## 결정과 이유

- **Python 3.13** (`.python-version`, `requires-python = ">=3.13,<3.14"`): dbt Core 1.11 이상이 지원하고 호환 범위가 가장 넓다. 상한을 둔 이유는 uv가 범위 안의 모든 버전을 동시에 만족하는 잠금 파일을 만들기 때문이다. 상한이 없으면 dbt가 지원하지 않는 3.15까지 함께 맞추려다 의존성 해결이 막힐 수 있다.
- **uv**: 잠금 파일, Python 버전 설치, 의존성 그룹을 도구 하나로 처리한다. 빌드 백엔드도 uv_build를 쓴다.
- **src 레이아웃**: 설치된 패키지만 import되게 해서 로컬과 Cloud Run 이미지에서 같은 방식으로 동작하게 한다.
- **ruff(린트·포맷), pytest(테스트)**: 사실상 표준이라 비교하지 않았다. 둘 다 개발 의존성 그룹(`dev`)에만 넣는다.
- **Poetry는 검토만 했다**: 새로 설치해야 하고 uv와 구조가 같아 비교로 얻는 것이 적었다.

## 다시 볼 조건

- dbt를 도입할 때 dbt-bigquery가 수집기 의존성과 충돌하면, dbt 환경을 분리할지 새 ADR로 정한다.
- dbt가 지원하는 Python 범위가 넓어지거나 3.13 지원 종료가 다가오면 버전 상향을 검토한다.

## 출처

- [dbt: What version of Python can I use?](https://docs.getdbt.com/faqs/Core/install-python-compatibility)
- [uv: 의존성 그룹](https://docs.astral.sh/uv/concepts/projects/dependencies/)
- [uv: 빌드 백엔드](https://docs.astral.sh/uv/concepts/build-backend/)
- [Ruff: 규칙 선택 가이드](https://docs.astral.sh/ruff/linter/)
- [pytest: pyproject.toml 설정](https://docs.pytest.org/en/stable/reference/customize.html)
