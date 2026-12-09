# Taxi Demand Advisor

서울에서 출발 지역과 이동 반경을 입력하면, 이동 범위 내 후보 중 최대 세 곳을 추천합니다. 대시보드에서 추천 순위와 근거, 최근 추천 이력, 누적 LLM 운영 지표를 확인할 수 있습니다.

[지역 데이터](resources/regions.json)의 점수는 **서비스 개발용 시뮬레이션 데이터**입니다. 실제 승객 수나 실시간 통계로 해석할 수 없습니다. 거리는 지역 대표 좌표 사이의 직선거리이며, 웹 요청은 이동 반경을 기준으로 처리합니다.

## 설치 및 실행

Python 3.11 이상에서 프로젝트의 `src` 폴더를 열고 의존성을 설치합니다.

```powershell
python -m pip install -r requirements.txt
```

로컬 설정이 필요하면 `.env.example`을 `.env`로 복사한 뒤 해당 값을 입력합니다. 이미 `.env`를 만들었다면 기존 파일을 사용합니다. `.env`는 Git에서 제외됩니다.

| 변수 | 용도 |
|---|---|
| `FACTCHAT_API_KEY` | 발급받은 ChatKHU API 키 |
| `FACTCHAT_API_URL` | 공급자가 안내한 전체 HTTPS Chat Completions 요청 주소 |
| `FACTCHAT_MODEL` | 공급자가 안내한 Chat Completions 모델 ID |
| `TAXI_DB_PATH` | SQLite 파일 경로. 기본 경로 `data/taxi.sqlite3`를 사용하려면 이 변수를 생략합니다. 변수를 설정한다면 비어 있지 않은 파일 경로를 입력합니다. |
| `APP_VERSION` | `/health`에 표시할 버전. 비워 두면 `GIT_COMMIT_SHA`를 사용하며 둘 다 없으면 `0.1.0`을 표시합니다. |

```powershell
python -m uvicorn app.main:app --env-file .env
```

브라우저에서 `http://127.0.0.1:8000`을 엽니다. `.env`를 사용하지 않는 경우 `--env-file .env`를 생략하면 됩니다. 키, URL, 모델 중 하나라도 없으면 규칙 기반 추천으로 동작합니다.

서버는 추천 요청과 결과, 요청별 호출·실패·폐기·대체 추천 횟수를 SQLite에 같은 행으로 저장합니다. 재시작 후 같은 데이터베이스 파일을 사용하면 이력과 누적 지표를 다시 읽습니다.

## 추천 처리

1. 서버가 서울 시간대의 모의 수요 점수를 선택하고, 등록된 지역 중 이동 반경 안에 있는 후보만 선별합니다.
2. ChatKHU가 설정되어 있으면 후보 ID와 모의 점수, 거리를 전달합니다. JSON 형식 오류는 한 번 재시도합니다. 검증을 통과한 추천만 최대 세 곳까지 반환합니다.
3. 키나 설정이 없거나 호출에 실패했거나, 검증을 통과한 결과가 없으면 같은 후보를 모의 수요 점수, 거리, 지역 ID 순으로 정렬해 대체 추천을 반환합니다. 후보 자체가 없으면 빈 목록과 후보 없음 상태를 반환합니다.

`GET /health`는 SQLite 접근 상태, LLM 설정 여부, 배포 버전을 반환합니다. LLM 설정이 비어 있어도 SQLite가 정상이라면 서비스는 대체 추천을 제공할 수 있습니다.

## 테스트

```powershell
python -m pytest
```

웹 통합 테스트는 임시 SQLite와 Mock LLM을 사용합니다. 실제 ChatKHU 연결을 점검하는 `scripts/smoke_llm.py`는 일반 테스트에서 실행되지 않습니다.

## Docker 및 CI/CD

```powershell
docker compose up --build -d
```

기본 접속 주소는 `http://127.0.0.1:8000`입니다. Compose는 SQLite를 `taxi_data` Named Volume에 저장합니다. `TAXI_PORT`를 바꿔 호스트 포트를 설정할 수 있습니다.

GitHub Actions의 Test와 Build는 Ubuntu GitHub-hosted runner에서, Deploy는 `taxi-deploy` 레이블이 있는 Windows x64 self-hosted runner에서 실행합니다. Deploy는 Runner 계정의 PATH에서 **미리 설치된 Python 3.11 이상**을 찾아 사용하고, Docker Desktop의 Linux 엔진에 기존 Linux 이미지를 배포합니다.

Runner를 시작하기 전에 같은 Windows 계정의 PowerShell에서 Python과 Docker에 접근할 수 있는지 확인합니다.

```powershell
Get-Command python.exe -CommandType Application | Select-Object -First 1
python --version
docker info --format '{{.OSType}}'
docker compose version
```

`python --version`은 3.11 이상, `docker info`는 `linux`를 반환해야 합니다. PATH를 갱신했다면 새 PowerShell에서 `.\run.cmd`를 다시 시작합니다. Docker Desktop이 WSL 2 엔진을 사용하더라도 별도의 Ubuntu 배포판은 필요하지 않습니다. [Docker Desktop WSL 2 안내](https://docs.docker.com/desktop/features/wsl/#enable-docker-in-a-wsl-2-distribution)

새 SHA의 Health Check가 실패하면 이전 이미지를 검증해 복구합니다. 데이터 유지를 위해 같은 Docker Desktop 엔진과 `TAXI_COMPOSE_PROJECT`를 사용합니다. [Windows Runner 설치 및 스크린샷 절차](docs/EVIDENCE.md#배포-환경-준비)
