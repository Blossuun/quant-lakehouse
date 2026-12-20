# 0001 Python 프로젝트 환경

- 날짜: 2026-12-20
- 상태: 구현·해설 완료

## 이론 강의

### 이번 단위의 목표

이후 모든 코드가 돌아갈 바닥을 정합니다. 정할 것은 세 가지입니다.

1. Python 버전
2. 패키지·가상환경 관리 도구
3. 린트·포맷·테스트 도구

결과물은 `pyproject.toml`, 잠금 파일, `.python-version`, 빈 패키지 구조, 도구 설정, 그리고 ADR 0001입니다.

### 1. 개발 관점: 환경을 "재현 가능하게" 만든다는 것

- **가상환경:** 프로젝트마다 독립된 패키지 설치 공간입니다. 이 PC의 전역 Python 3.15에 바로 설치하면 다른 프로젝트(transportacle 등)와 버전이 섞입니다.
- **`pyproject.toml`(PEP 621):** 프로젝트 이름, Python 버전 범위, 의존성의 *허용 범위*(예: `duckdb>=1.4`)를 선언하는 표준 파일입니다.
- **잠금 파일:** 실제로 설치된 *정확한 버전과 해시*를 기록합니다. 범위 선언만 있으면 오늘 설치한 결과와 3개월 뒤 설치한 결과가 달라질 수 있습니다. uv는 `uv.lock`, Poetry는 `poetry.lock`을 만들고, pip은 기본 잠금 파일이 없어 `pip freeze`나 pip-tools로 흉내 냅니다.
- **의존성 그룹:** 실행에 필요한 것(yfinance, duckdb)과 개발에만 필요한 것(pytest, ruff)을 나눕니다. 나중에 Cloud Run 이미지에 개발 도구가 들어가지 않게 됩니다.
- **린트·포맷·테스트:** ruff 하나로 린트(버그 패턴 검사)와 포맷(코드 모양 통일)을 하고, 테스트는 pytest로 합니다. 둘 다 사실상 표준이라 이 부분은 실험하지 않습니다.

### 2. 금융 관점: 재현성이 곧 백테스트의 신뢰성

- 같은 코드와 같은 날짜 범위로 돌려도 라이브러리 버전이 바뀌면 결과가 바뀔 수 있습니다. 예를 들어 yfinance의 `auto_adjust` 기본값이 바뀌었다는 보고가 있습니다(0003에서 공식 문서로 확인 예정). 그 경우 코드를 한 줄도 바꾸지 않았는데 `download()`가 원주가 대신 수정주가를 돌려주고, PER 계산의 입력이 조용히 달라집니다.
- 퀀트에서 "결과를 다시 낼 수 없다"는 것은 "검증할 수 없다"는 뜻입니다. 잠금 파일은 데이터 쪽의 PIT와 같은 역할을 코드 쪽에서 합니다. 그 시점의 라이브러리 상태를 고정하는 것입니다.
- 그래서 라이브러리 업그레이드는 의도한 이벤트(별도 커밋)로만 일어나야 하고, 업그레이드 뒤에는 수집 결과를 이전과 비교해야 합니다.

### 3. 데이터 관점: Python 버전은 가장 느린 의존성이 정한다

- 이 PC의 기본 Python은 3.15.2입니다. 그런데 dbt Core 공식 호환표는 **3.14까지**(v1.12·v1.13)이고 3.15는 없습니다. 3.15로 고정하면 Phase 1 후반에 dbt를 넣을 때 막힙니다.
- pyarrow 26.0.1은 PyPI에 3.15 wheel이 있습니다. duckdb는 2.x부터 3.15를 지원한다는 기록이 있지만 제3자 미러 근거라 실험으로 확인합니다.
- 3.13은 dbt 1.11부터, 3.14는 dbt 1.12부터 지원합니다.
- 나중에 Cloud Run 컨테이너도 같은 버전을 써야 로컬과 클라우드의 결과가 같습니다.
- dbt를 수집기와 같은 환경에 넣을지 분리할지도 선택지입니다. dbt-bigquery는 google-cloud 라이브러리를 많이 끌고 와서 충돌할 수 있습니다. 이 결정은 dbt를 도입할 때로 미루지만, Python 버전은 지금부터 dbt가 지원하는 범위 안에서 고릅니다.

### 4. 선택지와 트레이드오프

**패키지 관리 도구**

| 기준 | uv | Poetry | pip + venv |
| --- | --- | --- | --- |
| 잠금 파일 | `uv.lock`(OS 공통) | `poetry.lock` | 기본 없음 |
| Python 설치 관리 | 내장(`uv python install`) | 없음 | 없음 |
| 속도 | 가장 빠름(블로그 벤치마크 기준) | 느림 | 중간 |
| 표준 | PEP 621 | 2.x부터 PEP 621 | — |
| 이 PC 상태 | 0.8.18 설치됨(2025-09 버전, 오래됨) | 미설치 | 있음 |
| 위험 | 비교적 새 도구, 일부 보안 스캐너 지원이 늦음 | 느림 | 재현성을 직접 챙겨야 함 |

**Python 버전**

| 기준 | 3.15 | 3.14 | 3.13 |
| --- | --- | --- | --- |
| dbt Core | 미지원 | 1.12 이상 | 1.11 이상 |
| 장점 | 최신, 이미 기본 설치 | 최신 기능 + dbt 지원 | 호환 범위가 가장 넓음 |
| 위험 | dbt 도입 때 막힘 | 일부 라이브러리 wheel이 늦을 수 있음 | 지원 종료가 가장 먼저 옴 |

### 5. 실험 계획(확인 후 진행)

- **브랜치:** `exp/env-uv`, `exp/env-pip`
- **방법:** 핵심 의존성(yfinance, pandas, pyarrow, duckdb, dbt-bigquery)을 Python 3.13·3.14·3.15 각각에서 설치하고 잠급니다.
- **측정:** 설치 시간(캐시 없음/있음), 잠금 재현(환경을 지우고 다시 설치했을 때 버전이 같은지), 의존성 해결 성공 여부
- **예상(실험 전 기록):**
  - 설치 시간은 uv가 가장 짧다.
  - pip은 잠금 재현을 위해 추가 작업(`pip freeze` 파일 관리)이 필요하다.
  - 3.15는 dbt-bigquery 의존성 해결에 실패하거나 소스 빌드가 필요하다.
  - 3.13·3.14는 둘 다 성공한다.
- **Poetry 제외 제안:** 새로 설치해야 하고, uv와 같은 구조(pyproject + 잠금)라 비교로 얻는 학습이 적습니다. 제외 이유는 ADR에 남깁니다.

### 참고 출처

- [uv 문서: python pin, 의존성 그룹](https://docs.astral.sh/uv/concepts/projects/dependencies/)
- [dbt: What version of Python can I use?](https://docs.getdbt.com/faqs/Core/install-python-compatibility)
- [PyPI: pyarrow](https://pypi.org/project/pyarrow)
- [duckdb-python 2.0.0 릴리스 노트(제3자 미러)](https://newreleases.io/project/pypi/duckdb/release/2.0.0)
- [Python 패키지 관리자 선택 가이드](https://pydevtools.com/handbook/explanation/which-python-package-manager-should-i-use.md)
- [pip vs Poetry vs uv 설치 시간 비교](https://towardsdatascience.com/pip-vs-poetry-vs-uv-tested-uv-wins-cached-installs-at-689-seconds/)

## 확인

**사용자 결정 (2026-12-20)**

> 이정도는 실험 안해도 될 것 같아. Python 3.13으로 호환성이 확인된 버전으로 가고, uv 사용하자. uv 업데이트 진행해.

- 브랜치 실험은 생략합니다. 공식 호환표(dbt)로 판단 근거가 충분하다는 결정입니다. ADR에 "실험 생략, 문서 근거로 결정"이라고 남깁니다.
- Python은 3.13, 패키지 관리는 uv로 정했습니다.

**uv 업데이트 과정**

- `uv self update`는 실패했습니다. 이 PC의 uv는 Python 3.12의 pip로 설치되어 있었고, self update는 공식 설치 스크립트로 설치한 uv에서만 동작합니다.
- 같은 pip로 `py -3.12 -m pip install --upgrade uv`를 실행해 0.8.18에서 0.14.0으로 올렸습니다.
- 이 PC에 설치된 3.13은 3.13.7(`C:\Python313`)과 uv가 관리하는 3.13.5입니다.

**구현 파일 목록 승인**

- 제안: `.python-version`, `pyproject.toml`, `uv.lock`, `src/quant_lakehouse/__init__.py`, ADR 0001, 이 학습 기록, CLAUDE.md 명령어 섹션. 폴더 구조는 src 레이아웃.
- 사용자 답: "이대로 구현"

## 구현

| 파일 | 내용 |
| --- | --- |
| `.python-version` | `3.13` |
| `pyproject.toml` | 프로젝트 정보, Python 범위, 빌드 백엔드, ruff·pytest 설정, 개발 의존성 그룹 |
| `uv.lock` | `uv add --dev ruff pytest`가 만든 잠금 파일 |
| `src/quant_lakehouse/__init__.py` | 패키지 설명 한 줄 |
| `docs/decisions/0001-python-env.md` | ADR 0001 |
| `CLAUDE.md` | 명령어 섹션 |

- 관련 ADR: [0001 Python 버전과 패키지 관리 도구](../decisions/0001-python-env.md)
- 설치된 버전: Python 3.13.5(uv 관리), pytest 9.2.0, ruff 0.17.8
- 확인: 패키지 import, `uv run ruff check`, `uv run ruff format --check`, `uv sync --locked` 모두 통과

**예상과 다르게 된 점**

- `uv init`을 쓰려고 했지만, 연습용 폴더에서 먼저 돌려 보니 두 가지 문제가 있었습니다. git 설정의 이메일을 `authors`에 넣고, 쓰지 않는 `main()` 예제와 실행 명령(`[project.scripts]`)을 만들었습니다. 공개 저장소에 이메일이 올라가지 않도록 파일을 직접 작성했습니다.
- Context7의 uv 문서 예시는 `uv_build>=0.13.15,<0.14`였습니다. 설치된 uv가 0.14.0이라 `uv init`이 생성한 `>=0.14.0,<0.15.0`을 따랐습니다. 문서 예시가 도구 버전보다 한 단계 늦은 경우입니다.
- 가상환경은 시스템의 3.13.7이 아니라 uv가 관리하는 3.13.5로 만들어졌습니다. `.python-version`이 `3.13`이라 범위 안의 어느 3.13이든 허용됩니다.
- `pyproject.toml`의 `>=3.13,<3.14`가 `uv.lock`에는 `==3.13.*`로 정규화되어 기록됐습니다.

## 한 줄씩 해설

### `.python-version`

```
3.13
```

- `3.13`: uv가 가상환경을 만들 때 쓸 Python 버전입니다. 패치 버전(3.13.5, 3.13.7)까지 고정하지 않았습니다. 패치 버전은 보안·버그 수정만 들어가서, 라이브러리 호환성에 영향을 주지 않기 때문입니다.

### `pyproject.toml`

```toml
[project]
```
- 프로젝트 정보를 담는 PEP 621 표준 표입니다. uv, pip, 빌드 도구가 모두 이 표를 읽습니다.

```toml
name = "quant-lakehouse"
```
- 배포 이름입니다. 하이픈을 쓰지만, import 이름은 `quant_lakehouse`(밑줄)입니다. Python 식별자에는 하이픈을 쓸 수 없어서 uv_build가 자동으로 바꿔 찾습니다.

```toml
version = "0.1.0"
```
- 프로젝트 버전입니다. 배포하지 않으므로 지금은 의미가 크지 않습니다.

```toml
description = "한·미 통합 퀀트 데이터 레이크하우스"
readme = "README.md"
```
- 한 줄 설명과 README 위치입니다. 패키지 메타데이터에 들어갑니다.

```toml
requires-python = ">=3.13,<3.14"
```
- 이 프로젝트가 허용하는 Python 범위입니다. uv는 이 범위 안의 *모든* 버전에서 동시에 맞는 잠금 파일을 만듭니다. 상한 `<3.14`가 없으면 dbt가 지원하지 않는 3.15까지 함께 맞추려 해서, 나중에 dbt를 넣을 때 의존성 해결이 막힐 수 있습니다.

```toml
dependencies = []
```
- 실행에 필요한 의존성입니다. 비어 있는 게 의도입니다. yfinance 같은 패키지는 그것을 처음 쓰는 단위에서 `uv add`로 추가합니다.

```toml
[build-system]
requires = ["uv_build>=0.14.0,<0.15.0"]
build-backend = "uv_build"
```
- 이 프로젝트를 "패키지"로 만들어 가상환경에 설치하는 도구입니다. 이 설정이 있어야 `src/quant_lakehouse`가 편집 가능 모드(editable)로 설치되고, 어디서든 `import quant_lakehouse`가 됩니다.
- 상한 `<0.15.0`은 uv_build가 크게 바뀌는 버전에서 빌드가 갑자기 깨지는 것을 막습니다.

```toml
[tool.ruff]
line-length = 100
```
- 한 줄 최대 길이입니다. 기본값 88보다 조금 길게 잡았습니다. 로그 필드나 SQL 문자열처럼 긴 줄이 자주 나올 코드라서입니다.

```toml
target-version = "py313"
```
- ruff가 "Python 3.13 문법을 써도 된다"고 판단하는 기준입니다. `UP` 규칙이 이 버전에 맞춰 옛 문법을 새 문법으로 바꾸라고 알려 줍니다.

```toml
[tool.ruff.lint]
select = ["E", "F", "UP", "B", "SIM", "I"]
```
- 켤 린트 규칙 묶음입니다. Ruff 공식 문서가 "너무 까다롭지 않은 인기 조합"으로 제시한 구성 그대로입니다.
  - `E`: 코드 스타일(pycodestyle)
  - `F`: 확실한 버그. 쓰지 않는 import, 정의되지 않은 이름 등(Pyflakes)
  - `UP`: 옛 문법 현대화(pyupgrade)
  - `B`: 버그가 되기 쉬운 패턴(flake8-bugbear). 예: 기본 인자에 가변 객체를 쓰는 것
  - `SIM`: 단순하게 쓸 수 있는 코드(flake8-simplify)
  - `I`: import 정렬(isort)
- `ALL`을 쓰지 않은 이유: ruff를 업그레이드할 때마다 새 규칙이 저절로 켜져서, 코드를 바꾸지 않았는데 검사가 실패할 수 있습니다. 앞에서 말한 재현성 원칙과 같은 이유입니다.

```toml
[tool.pytest]
minversion = "9.0"
addopts = ["-ra"]
testpaths = ["tests"]
```
- `[tool.pytest]`: pytest 9.0부터 지원하는 TOML 기본 형식입니다. 예전 `[tool.pytest.ini_options]`는 모든 값을 문자열로 다뤘지만, 이 형식은 리스트를 그대로 씁니다. 두 표를 동시에 쓸 수는 없습니다.
- `minversion = "9.0"`: 이 형식을 모르는 옛 pytest로 실행하면 설정을 무시하지 말고 바로 실패하라는 뜻입니다.
- `addopts = ["-ra"]`: 실행이 끝날 때 통과 외의 결과(실패, 건너뜀, 예상된 실패)를 요약해서 보여 줍니다.
- `testpaths = ["tests"]`: 테스트를 `tests/` 폴더에서만 찾습니다. 아직 테스트가 없어 지금 `uv run pytest`를 실행하면 "수집된 테스트 없음"(종료 코드 5)이 나옵니다.

```toml
[dependency-groups]
dev = [
    "pytest>=9.2.0",
    "ruff>=0.17.8",
]
```
- `uv add --dev`가 자동으로 추가한 개발 전용 의존성 그룹입니다(PEP 735 표준).
- `>=` 하한만 적힌 것은 허용 범위입니다. 실제 고정은 `uv.lock`이 합니다.
- `uv sync`는 기본으로 `dev` 그룹을 포함합니다. 나중에 Cloud Run 이미지를 만들 때는 `--no-dev`로 빼면 됩니다.

### `src/quant_lakehouse/__init__.py`

```python
"""한·미 통합 퀀트 데이터 레이크하우스."""
```
- 이 폴더를 Python 패키지로 만드는 파일입니다. 내용은 모듈 설명 문자열(docstring) 한 줄뿐입니다. 동작 확인 때 `quant_lakehouse.__doc__`으로 이 문자열을 출력해서, 패키지가 가상환경에 제대로 설치됐는지 확인했습니다.

### `uv.lock`

- 사람이 고치지 않는 파일입니다. 패키지 8개(pytest, ruff와 그 의존성, 이 프로젝트 자신)의 정확한 버전과 해시가 들어 있습니다.
- 맨 위의 `requires-python = "==3.13.*"`은 `pyproject.toml`의 `>=3.13,<3.14`를 uv가 같은 뜻으로 정규화한 것입니다.
- `uv sync --locked`는 이 파일과 `pyproject.toml`이 어긋나면 실패합니다. 누가 `pyproject.toml`만 고치고 잠금 파일을 갱신하지 않은 상황을 잡아냅니다.

### CLAUDE.md 명령어 섹션

- "pip로 직접 설치하지 않는다": `pip install`로 넣으면 `uv.lock`에 기록되지 않아, 다른 환경에서 재현되지 않습니다.
- `uv sync --locked`를 환경 맞추기 명령으로 둔 이유: 잠금 파일과 다르면 조용히 갱신하는 대신 실패하게 하려는 것입니다.

## 인사이트

- 이 PC의 기본 Python(3.15)이 프로젝트의 Python 버전을 정하지 않습니다. 호환표에서 가장 늦게 따라오는 의존성(dbt)이 상한을 정합니다.
- 잠금 파일은 코드 쪽의 PIT입니다. 데이터에서 "그 시점에 알 수 있었던 값"을 고정하듯, 라이브러리도 "그 시점의 버전"을 고정해야 결과를 다시 낼 수 있습니다.
- `uv self update`가 실패한 것도 재현성 문제의 한 예입니다. 같은 uv라도 어디서 설치했는지(pip, 공식 스크립트)에 따라 관리 방법이 다릅니다.
- 도구가 자동으로 만들어 주는 파일도 그대로 쓰기 전에 확인해야 합니다. `uv init`은 git 설정의 이메일을 `authors`에 넣는데, 공개 저장소라면 개인 정보가 그대로 올라갑니다.
- 린트 규칙에 `ALL`을 쓰지 않는 것은 잠금 파일과 같은 원칙입니다. 도구 업그레이드가 결과를 바꾸지 않게 하려는 것입니다.
