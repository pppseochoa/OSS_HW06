# STEP 9 제출 증빙 및 배포 절차

## 확인한 저장소와 실행 기록

| 항목 | 확인 결과 |
|---|---|
| GitHub 저장소 | [pppseochoa/OSS_HW06](https://github.com/pppseochoa/OSS_HW06). GitHub 연동으로 기본 브랜치가 `main`이고 Merge commit 방식이 허용됨을 확인했다. |
| 로컬 브랜치 및 기준점 | 작업 시작 시 로컬 `main`은 `b7eba33`, 로컬의 `origin/main` 추적 참조는 `3e86238`이었다. GitHub에서 이름이 `main`인 브랜치를 확인했다. |
| PR URL | 미생성. 승인 후 Feature branch를 Push하고 생성한다. |
| Actions Run URL | 미확인. 원격 추적 커밋 `3e86238`의 push 이벤트를 조회했으나 실행 기록이 없었다. |
| Branch Protection | 규칙 내용 미확인. 저장소의 Merge commit 허용 여부와 브랜치 보호 규칙은 별도로 확인한다. |
| 서비스 URL 및 Version A/B | 미확인. 배포 주소, runner 상태, 운영 컨테이너가 아직 확인되지 않았다. |

## 제출 전 점검

| 요구사항 | 상태 및 증빙 |
|---|---|
| 전체 테스트 및 오프라인 실행 | 시작 시 52개 통과, 10개 RED였다. 로컬 GREEN 반영 후 외부 HTTP를 차단한 전체 pytest에서 62개 통과했다. Mock LLM과 임시 SQLite를 사용했다. |
| 최소 3개 핵심 규칙 TDD 이력 | 위치 `eaf68a3` → `fbb0957`, 거리 `c87f0c3` → `bf07e29`, 이동 시간 `892eaf1` → `1d26156`, 후보 없음 `5438f6c` → `00ffaa7`. 거리 테스트 커밋 제목에는 위치라고 적혀 있지만 실제 변경은 `tests/test_distance.py`다. |
| 리뷰 후 test → fix | RED 커밋 `b7eba33` 확인. GREEN 수정은 작업 폴더에서 검증했으며, 사용자 fix 커밋은 아직 없다. |
| AGENTS.md, 개발 계획, README | `AGENTS.md`와 `docs/PLAN.md`가 기능 커밋보다 먼저 존재한다. [README](../README.md)에 설치·환경 변수·실행 명령이 있으며 실제 커밋에 포함해야 한다. |
| Secret | `.env`의 Git 제외 및 미추적 상태를 확인했다. 로컬에서 도달 가능한 Git 객체 111개와 Git에 포함될 수 있는 작업 파일을 대상으로 검사한 현재 키 값과 공급자 토큰 패턴의 일치는 0건이었다. [STEP 8-1 리뷰](REVIEW.md)에서 기록한 노출 키의 폐기·교체 여부는 미확인이다. |
| Docker와 Workflow | 예시 환경으로 Compose 설정을 렌더링했다. 로컬 테스트에서 PR 테스트, Test → Build → Deploy 의존성, Secret 범위 및 Rollback 계약을 확인했다. 실패 실험은 전용 브랜치 Push로 실행하도록 구성했다. Fake Docker CLI는 잘못된 SHA를 거부하고 이전 이미지로 돌아가면서 볼륨 삭제 명령을 사용하지 않았다. 실제 Docker 엔진 및 원격 Workflow 실행은 미확인이다. |
| Working Tree | 변경·미추적 파일이 있다. 새 Workflow, Docker 파일, 앱 구현과 의존성은 사용자 커밋 전에는 runner가 읽을 수 없다. |

전용 브랜치 Push 방식으로 변경한 뒤에는 Workflow 계약 테스트를 포함해 전체 pytest **63개가 통과**했다. 이 변경에 대한 원격 Actions 실행과 실패 커밋 Push는 아직 수행하지 않았다.

Windows Runner 전환은 로컬 Workflow 계약과 전체 pytest로 검증했다. 접근이 허용된 로컬 Docker Desktop 엔진의 운영체제는 `linux`였다. Windows runner 등록 및 원격 Deploy 재실행은 아직 확인하지 않았다.

## PR 설명 초안

**제목** `Taxi Demand Advisor 웹 서비스와 CI/CD 통합`

서울 택시 기사가 현재 위치와 이동 반경을 입력하면 시간대별 **모의 수요 점수**와 거리를 이용해 최대 3개 지역을 추천한다. FastAPI 대시보드, SQLite 추천 이력 및 운영 지표, Health Check를 제공한다.

위치, 거리, 이동 시간, 후보 없음 규칙을 test → feat로 개발했다. LLM은 선별된 후보의 JSON 응답을 검증하고 JSON 형식 오류는 한 번 재시도한다. 호출 실패나 유효한 결과 없음 상태에서는 같은 후보를 이용해 규칙 기반 추천을 반환한다.

PR에서는 Test가 실행된다. 허용된 `main` 실행에서는 Test 성공 후 SHA 태그 이미지를 Build하고, Build 성공 후 Deploy한다. Deploy는 HTTP 상태, 서비스·DB 상태, 예상 SHA를 확인하며 검증에 실패하면 이전 이미지로 복구한다. SQLite는 같은 Compose Named Volume을 유지한다.

독립 Subagent 세 개가 [리뷰 Finding 9개](REVIEW.md)를 기록했다. 로컬 GREEN에서는 Test Gate와 Rollback을 구현하고, DB에 이미 쓰기 잠금이 있을 때 LLM 호출 전 요청을 중단하도록 수정했다. 외부 HTTP를 차단한 전체 pytest는 **62개 통과**였다. 원격 Checks와 운영 서비스 검증은 실제 실행 후 기록한다.

## PR 및 최초 배포 절차

1. `git switch -c feature/taxi-cicd`로 현재 변경을 유지한 채 로컬 브랜치를 만든다. `git status --short` 및 `git diff`를 확인하고 앱·테스트·Workflow·Docker·의존성·문서를 사용자 커밋에 포함한다. `.env`, SQLite 파일, 로컬 IDE 설정은 제외한다. 이미 커밋된 RED `b7eba33`과 GREEN fix를 각각 남긴다.
2. GitHub의 `Settings → Rules → Rulesets` 및 `Settings → Branches`에서 `main` 보호와 필수 Checks를 확인한다. Merge commit 사용이 해당 규칙과 함께 허용되는지 확인한다.
3. 별도 승인 후 `git push -u origin feature/taxi-cicd`를 실행한다. GitHub Pull requests에서 base `main`, compare `feature/taxi-cicd`를 선택하고 위 설명을 사용한다. CLI가 설치·인증된 환경에서는 `gh pr create --base main --head feature/taxi-cicd --body-file <PR_설명_파일>`로 생성할 수 있다.
4. PR Test가 통과하면 별도 병합 승인을 받는다. GitHub의 **Create a merge commit**을 사용해 test → feat 및 test → fix 이력을 보존한다. CLI에서는 `gh pr checks <PR번호> --watch`와 `gh pr merge <PR번호> --merge`를 쓸 수 있다.
5. 첫 정상 main 배포의 Actions에서 Test·Build·Deploy 성공을 확인한다. `/health`의 `status=ok`, `database=ok`, `version=<해당 실행의 전체 SHA>`를 확인해야 **Version A**로 기록할 수 있다.
6. 대시보드에서 강남역·반경 6km 등의 예시 요청을 실행한다. 요청 ID, 출발 지역, 추천 결과, 당시 `/api/history`와 `/api/stats` 값을 보관한다. 배포 호스트에서 web 컨테이너가 `/var/lib/taxi`에 마운트한 Named Volume 이름도 기록한다.

Git에 반영하지 않은 파일을 포함해야 하므로, 먼저 로컬에서 브랜치를 만든 뒤 다음처럼 테스트와 구현을 분리할 수 있다. 이미 커밋된 RED 파일은 다시 커밋할 필요가 없다.

```powershell
git switch -c feature/taxi-cicd
git add -- tests/test_fallback.py tests/test_llm.py tests/test_llm_metrics.py tests/test_validation.py
git commit -m "test: record LLM fallback and metrics contracts"
git add -- app scripts Dockerfile compose.yml .dockerignore .gitignore .env.example .github/workflows/ci-cd.yml requirements.txt README.md docs/PLAN.md docs/REVIEW.md docs/EVIDENCE.md
git diff --cached --check
git diff --cached --name-only
git commit -m "fix: complete reviewed web and deployment changes"
```

서비스 주소가 확인되면 아래와 같이 읽기 전용 증빙을 얻는다. 버전 A·B로 재배포할 때 같은 요청 ID와 같은 볼륨을 확인한다.

```powershell
$service = '<확인한 서비스 기본 URL>'
curl.exe -fsS "$service/health"
curl.exe -fsS "$service/api/history"
curl.exe -fsS "$service/api/stats"
```

배포 PC의 PowerShell에서 같은 Compose 프로젝트로 실행한다. `TAXI_COMPOSE_PROJECT`를 변경해 배포했다면 이 PowerShell에도 같은 값을 설정한다.

```powershell
$containerId = docker compose ps -q web
$mounts = docker inspect --format '{{json .Mounts}}' $containerId | ConvertFrom-Json
$mounts | Where-Object { $_.Destination -eq '/var/lib/taxi' } | Select-Object -ExpandProperty Name
```

### 배포 환경 준비

- 저장소 Actions secrets에 `DOCKERHUB_USERNAME`과 이미지 push/pull 권한이 있는 `DOCKERHUB_TOKEN`을 등록한다. Actions variables의 `DOCKERHUB_REPOSITORY`에는 계정 접두어를 뺀 Docker Hub Repository 이름을 등록한다.
- `production` Environment의 **Deployment branches and tags**에서 `main`만 허용한다. `FACTCHAT_API_KEY`를 해당 Environment의 Secret에, `FACTCHAT_API_URL`과 `FACTCHAT_MODEL`을 Variables에 등록한다. 키를 비워 둔 환경은 Fallback으로 동작한다. 필요한 경우 `production` 승인자를 설정한다.
- 같은 Docker Desktop 엔진과 같은 `TAXI_COMPOSE_PROJECT`로 재배포한다. 기본 프로젝트 이름은 `taxi-demand-advisor`, 기본 바인딩은 `127.0.0.1:8000`이다. 실제 접근 주소는 배포 PC의 포트나 프록시 설정으로 확인한다. Compose가 컨테이너의 `/var/lib/taxi`에 기존 Named Volume을 다시 연결한다. 볼륨 삭제 명령은 사용하지 않는다.

#### Windows x64 Runner 설치

1. Docker Desktop을 시작하고 Runner에 사용할 Windows 계정의 PowerShell에서 아래 명령을 실행한다. PATH에서 사전 설치된 Python 3.11 이상을 찾을 수 있어야 한다. 엔진이 `windows`라면 Docker Desktop 메뉴에서 **Switch to Linux containers**를 선택한다. WSL 2 엔진을 사용하더라도 별도 Ubuntu 배포판은 필요 없다. [Docker Desktop 안내](https://docs.docker.com/desktop/features/wsl/#enable-docker-in-a-wsl-2-distribution)

   ```powershell
   Get-Command python.exe -CommandType Application | Select-Object -First 1
   python --version
   docker info --format '{{.OSType}}'
   docker compose version
   ```

2. GitHub 저장소의 **Settings → Actions → Runners → New self-hosted runner**에서 **Windows / x64**를 선택하고 화면에 표시된 최신 Runner ZIP을 받는다. 실제 다운로드 파일명과 해당 화면의 일회용 등록 토큰을 사용한다. Runner 설치 폴더는 저장소 밖에 둔다. [GitHub Runner 설치 안내](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)

   ```powershell
   $runnerDir = Join-Path $env:USERPROFILE 'actions-runner-taxi'
   $runnerZip = Join-Path $env:USERPROFILE 'Downloads\actions-runner-win-x64-<version>.zip'
   New-Item -ItemType Directory -Path $runnerDir -Force | Out-Null
   Expand-Archive -LiteralPath $runnerZip -DestinationPath $runnerDir
   Set-Location $runnerDir
   .\config.cmd --url https://github.com/pppseochoa/OSS_HW06 --token '<등록 토큰>' --labels taxi-deploy
   .\run.cmd
   ```

3. 등록 중 서비스 설치를 묻는 경우 이번 로컬 배포는 Docker Desktop을 실행한 같은 Windows 계정의 PowerShell에서 `run.cmd`를 직접 실행한다. 창을 열어 두고 터미널의 `Listening for Jobs`와 GitHub의 Runner `Idle` 상태를 확인한다. 레이블은 `self-hosted`, `windows`, `x64`, `taxi-deploy`가 표시되어야 한다.
4. Deploy의 **Verify installed Python** 단계가 실행 파일과 버전을 확인한다. Python이 없거나 3.11 미만이면 Docker Hub 인증 전에 오류를 표시한다. 성공하면 확인한 실행 파일로 `scripts.deploy`를 실행한다. Runner 계정의 PATH를 수정했다면 새 PowerShell에서 `.\run.cmd`를 다시 시작한다.

#### Windows에서 정상 배포 확인

1. 정상 변경이 `main`에 반영되면 **Actions → Taxi CI/CD**에서 해당 SHA의 Test·Build·Deploy가 모두 성공했는지 확인한다. Deploy 로그의 Docker Linux 엔진 검사와 `Verified deployment revision`을 확인한다.
2. 배포한 Windows PC에서 PowerShell 명령을 실행한다. 호스트 포트를 변경했다면 `8000`을 실제 `TAXI_PORT`로 바꾼다. Health Check의 서비스·DB 상태와 전체 SHA가 Actions 실행과 일치하는지 확인한다.

   ```powershell
   curl.exe -fsS http://127.0.0.1:8000/health
   Start-Process 'http://127.0.0.1:8000'
   ```

3. 브라우저에서 강남역과 반경 6km 등으로 추천을 요청한다. 추천 결과를 화면에 표시한 뒤 아래 스크린샷 체크리스트에 따라 확보한다.

## 의도적 실패 실험, 복구 및 영속성 확인

**업데이트된 Workflow로 Version A가 배포됐고 기준 이력·지표·볼륨 이름을 확보한 다음에만 실행한다.** 원격 실험 전에 `production` Environment가 `main`만 허용하는지 확인하고 `ci/test-gate` Push를 별도로 승인받는다. 브랜치 보호 규칙은 그대로 적용한다.

1. Version A의 전체 SHA에서 `ci/test-gate` 브랜치를 만든다. 테스트 파일 한 개로 실패 커밋을 작성하고, 승인 후 그 브랜치에만 Push한다.

   ```powershell
   git switch -c ci/test-gate <Version_A_SHA>
   @'
   def test_intentional_ci_gate_failure():
       assert False, "Intentional deployment gate drill"
   '@ | Set-Content -LiteralPath tests/test_ci_gate_experiment.py -Encoding UTF8
   python -m pytest tests/test_ci_gate_experiment.py
   git add -- tests/test_ci_gate_experiment.py
   git commit -m "test: intentionally fail deployment gate drill"
   git push -u origin ci/test-gate
   ```

2. GitHub Actions에서 이 **push** 실행과 실패 커밋 SHA를 연다. `ci/test-gate`는 Build·Deploy의 Job 조건을 만족하므로 정상적인 실험에서는 Test **Failure**, Build·Deploy **Skipped**가 단계 의존성으로 나타난다. 실패 로그에 `Intentional deployment gate drill`이 있는지 확인한다. Test가 예상과 달리 통과하면 Build 첫 단계에서 이미지 게시 전에 중단한다.
3. 실험 직후 `/health`가 계속 Version A의 SHA인지 확인하고, 기준 이력·지표와 Named Volume이 그대로인지 비교한다. 실패 커밋을 `main`에 병합하지 않는다.
4. `ci/test-gate`에서 `git revert <실패_커밋_SHA>`로 실패 테스트를 제거한다. 실험 브랜치의 복구 커밋을 원격에 반영할 때도 승인을 받는다. 이 브랜치에서 Test가 다시 통과하면 안전 장치가 Build의 이미지 게시를 차단한다.
5. **Version B**는 실험 결과를 증빙 문서에 기록하는 정상 PR을 `main`에 병합해 배포한다. 승인 후 Push·병합하고, 새 main 실행에서 Test·Build·Deploy 성공과 새 `/health` SHA를 확인한다. 새 추천을 생성하기 전에 Version A와 같은 요청 ID의 이력, 누적 지표와 `/var/lib/taxi` Named Volume 이름을 비교한다.

## 스크린샷 체크리스트

| 증빙 | 촬영할 화면 |
|---|---|
| 필수 1. Test 실패 및 Build/Deploy Skipped | 승인한 `ci/test-gate` Push의 Actions Summary, 실패 커밋 SHA와 의도된 테스트 실패 로그. 같은 시점의 Version A Health Check도 보관한다. |
| 필수 2. Test/Build/Deploy 성공 | 정상 main 배포의 Actions Summary. 세 Job의 상태와 실행 SHA가 보이도록 한다. |
| 필수 3. 실제 웹 서비스 | 배포 URL과 추천이 표시된 대시보드. 시뮬레이션 데이터 표시와 추천 출처를 함께 캡처한다. |
| PR 및 TDD | PR Checks와 Merge 화면, test → feat 및 test → fix Git 이력. |
| LLM 및 Fallback | 실제 LLM 추천 출처. 키 없는 Fallback은 별도의 로컬 컨테이너나 테스트 환경에서 확인해 운영 Secret을 유지한다. |
| 버전 및 데이터 | A/B의 Health Check SHA, 같은 요청 ID의 이력, 누적 지표 및 동일 Named Volume. |

촬영 시 API 키·토큰과 환경 변수 출력은 포함하지 않는다. 실제 PR·Run·서비스 URL은 동작을 확인한 뒤 이 문서에 추가한다.

Windows에서는 각 화면을 열고 `Win+Shift+S`로 Actions 상태와 SHA가 보이는 영역을 캡처한다. 실제 서비스 화면은 주소창, 추천 결과, 추천 출처와 시뮬레이션 데이터 안내가 한 화면에 보이도록 캡처한다.

## Test Gate 실험 기록 양식

- 실험 브랜치: ci/test-gate
- 실패 커밋: [실제 실패 커밋 SHA]
- 기대 결과: Test Failure, Build Skipped, Deploy Skipped
- 배포 버전: [실험 전후에 확인한 SHA]
- Actions Run URL: [실제 실행 기록 URL]
- 실패 테스트 제거 및 전체 pytest: [확인 결과]
