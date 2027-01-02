# 교회GPT · 휘경교회 DX 1차 프로토타입

교회 담당자가 자료를 검수해 등록하고, 승인된 교인이 질문으로 문서를 찾은 뒤 근거 문단과 원본을 확인하는 웹앱입니다. 초기 자료와 인물은 모두 가상입니다. 기본값은 **DEMO MODE**입니다. 이 모드는 PostgreSQL 검색 결과를 발췌하고 금액을 직접 계산합니다. 외부 AI를 호출하지 않습니다.

## 실행할 코드 선택

| 경로 | 용도 |
| --- | --- |
| `apps/web` | 로컬 개발용 React 웹앱. 아래 Windows 실행 절차를 따릅니다. |
| `deploy/demo-site` | [배포된 교회GPT](https://hwigyeong-church-dx.sweetbowl1025.chatgpt.site/login)의 React PWA와 인증·API 요청을 전달하는 Worker |
| `apps/api` | 로컬과 Render에서 사용하는 FastAPI 서버 |
| `supabase/migrations` | PostgreSQL 스키마, RLS 정책 및 검색 함수 |

배포용 웹앱은 저장소 루트에서 `npm --prefix deploy/demo-site ci` 후 `npm --prefix deploy/demo-site run build`로 빌드합니다. GitHub에 커밋해도 운영 중인 사이트와 API는 자동으로 갱신되지 않습니다. [배포 구성과 환경 변수](deploy/README.md)를 참고하세요.

## Windows에서 시작하기

Docker Desktop을 Linux 컨테이너 모드로 실행합니다. WSL2, Node.js 22.12 이상(또는 24 LTS), npm, Python 3.12, PowerShell이 필요합니다. Supabase CLI는 프로젝트 의존성으로 설치됩니다. Docker 이미지와 볼륨을 위한 여유 공간을 확보하세요. 아래 명령은 압축 해제한 church-dx 루트에서 실행합니다.

### 1. 빈 로컬 개발 프로젝트 준비

```powershell
npm ci
npm --prefix apps/web ci
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
npx supabase start -x realtime,studio,imgproxy,mailpit,postgres-meta,edge-runtime,logflare,vector,supavisor
npx supabase status
.\.venv\Scripts\python.exe scripts/configure.py
.\.venv\Scripts\python.exe scripts/seed.py
```

- 첫 시작 때 CLI가 supabase/migrations를 시간순으로 적용합니다. 위에서 제외한 vector는 로그 수집기입니다. 데이터베이스의 pgvector 확장은 SQL에서 활성화합니다. 관리 화면이 필요하면 여유 공간이 있는 PC에서 기본 명령 `npx supabase start`를 사용합니다.
- 기존 **로컬** 인스턴스에 추가 마이그레이션만 적용할 때는 백업 후 `npx supabase migration up --local`을 사용합니다. 기존 데이터를 자동 초기화하지 않습니다. 인증과 파일은 SQL만으로 생성되지 않으므로 seed 스크립트가 필요합니다.
- configure.py는 실행 중인 로컬 CLI의 URL, anon, service_role 값을 읽고 무작위 시연 비밀번호를 포함한 루트 .env를 최초 한 번 만듭니다. 기존 파일이 있으면 중단합니다. 수동 설정 시 .env.example을 .env로 복사하고 `npx supabase status -o json`의 API_URL, ANON_KEY, SERVICE_ROLE_KEY를 아래 기준으로 넣습니다. DEMO_PASSWORD는 12자 이상입니다. 실제 비밀값을 채팅이나 저장소에 올리지 마세요.
- seed.py는 개발 환경과 정확히 http://127.0.0.1:54321 에서만 실행됩니다. Auth 6명, 프로필, 교회 2곳, 부서와 유형을 만들고 휘경교회 문서 5건(주보, 설교문, 수련회 계획서·결산서, 연탄나눔 보고서)과 타 교회 권한 검사용 1건을 등록합니다. 기존의 다른 문서는 삭제하지 않습니다. 전체 회귀 테스트용 41건이 필요하면 `scripts/seed.py --full`을 사용합니다. 같은 자료의 재실행은 시연용 메타데이터와 권한 및 본문을 초기값으로 갱신합니다. 기존 계정 비밀번호를 재설정하지 않습니다. 테스트 전용 인스턴스를 사용하세요.
- PDF 변환 프로그램이나 OpenAI 키는 데모에 필요하지 않습니다. macOS와 Linux에서는 py -3.12 대신 python3.12, .venv의 실행 파일은 .venv/bin/python을 사용합니다.

### 2. 터미널 두 개에서 실행

첫 창에서 API를 시작합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8100 --reload
```

다른 창에서 웹앱을 시작합니다.

```powershell
npm --prefix apps/web run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

브라우저에서 http://127.0.0.1:5173/login 을 엽니다. API 상태와 명세는 http://127.0.0.1:8100/health 및 http://127.0.0.1:8100/docs 에 있습니다. Vite가 /api와 /health를 8100으로 전달합니다. 서버를 종료할 때는 두 창에서 Ctrl+C를 누르고 `npx supabase stop`으로 로컬 데이터를 유지합니다. 다음 실행은 기존 옵션으로 start한 뒤 서버 두 개만 다시 엽니다.

### 3. 계정과 시연 순서

계정의 공통 **로컬 전용** 암호는 루트 .env의 DEMO_PASSWORD입니다. 다른 계정으로 확인하려면 내 설정에서 로그아웃합니다.

| 이메일 | 권한과 확인할 내용 |
|---|---|
| admin@example.test | 휘경교회 관리자. 부서, 권한, 사용자 상태, 이력 관리 |
| youth-staff@example.test | 청소년부 담당자, 찬양팀 부서원. 찬양팀 편집 불가 |
| young-adult-staff@example.test | 청년부 담당자. 청소년부 결산서 접근 불가 |
| member@example.test | 승인된 일반 교인. 교회 전체 문서와 개별 허용 문서만 열람 |
| pending@example.test | 승인 전 계정. 로그인 후 업무 화면 차단 |
| other-church@example.test | 테스트교회 전용 자료 1건만 열람 |

1. 청소년부 담당자로 로그인해 홈에서 “2026년 3월 주보를 보여줘”를 선택합니다. 주보(기본 1건, 전체 테스트 자료 5건)의 출처에서 원본을 확인합니다.
2. “청소년부 하계 수련회 예산과 실제 지출 비교”를 선택합니다. 계획서와 결산서를 열어 3,000,000원과 2,780,000원을 확인합니다. 일반 교인으로 같은 질문을 하면 차액이 나오지 않습니다.
3. 전체 테스트 자료에서 “수련회 알려줘”를 입력한 후 같은 대화에서 “청소년부 하계”로 답해 명확화 흐름을 확인합니다.
4. **문서 등록**에서 한글, Word, PDF 등 아래 지원 형식의 파일을 올립니다. 파일명과 본문 첫 부분에서 찾은 문서 유형, 부서와 공개 범위를 확인합니다. **저장**하면 담당자와 관리자가 문서함의 **검수·보관 포함**으로 찾을 수 있습니다. **검수 완료 및 게시**를 선택하면 열람 권한이 있는 사용자가 문서함과 교회GPT에서 찾을 수 있습니다.
5. 관리자가 사용자별 승인, 비활성화, 부서별 역할을 변경합니다. 문서별 권한은 관리자 → 문서 권한 관리 → 해당 문서 → 수정·검수 → 공개 범위와 추가 열람 사용자 지정에서 설정합니다. 지정 사용자는 부서 범위를 넓힐 수 있습니다. 관리자만 보려면 지정 사용자로 설정하고 추가 열람 목록을 비웁니다.

### 문서 미리보기

파일을 선택하거나 문서함에서 열면 문서가 먼저 표시됩니다. 한글 HWP 5·HWPX는 파일에 포함된 첫 장 PNG가 있으면 그림을 먼저 보여 줍니다. **전체 문서**에서 문단과 병합 셀을 포함한 표를 확인할 수 있습니다. 저장된 한글 원본을 읽을 때는 매번 사용자 권한을 확인합니다. PDF는 브라우저에서 원본을 열고, Word·Excel 등은 본문에 남은 탭과 줄바꿈, CSV는 쉼표와 따옴표를 이용해 표를 구성합니다. 확대·축소가 가능하며 넓은 표는 좌우로 스크롤합니다.

**검색용 본문 검수·수정**에서 수정한 글은 검색과 답변 근거에 사용합니다. 첫 장 그림이나 원본 파일은 바뀌지 않습니다. 첫 장 그림이 없거나 일부 표가 중첩된 경우, 글꼴·도형·사진·쪽 배치는 원본과 다를 수 있습니다. 정확한 서식은 다운로드한 파일에서 확인하세요.

### 등록 가능한 문서

| 구분 | 형식 | 검색 대상으로 추출하는 내용 |
| --- | --- | --- |
| 한글 | HWP 5, HWPX | 본문과 표 안의 텍스트 |
| 워드프로세서 | DOC(Word 97~2003), DOCX, ODT, RTF | 본문 텍스트 |
| PDF | PDF | 쪽별 텍스트. 스캔본은 직접 본문 입력 |
| 표 | XLS, XLSX, ODS, CSV, TSV | 셀의 값이나 텍스트. 수식을 실행하지 않음 |
| 발표 자료 | PPTX, ODP | 슬라이드 텍스트 |
| 일반 텍스트 | TXT, MD, MARKDOWN, LOG | UTF-8, CP949, BOM이 있는 UTF-16 |

파일은 한 번에 하나씩 등록합니다. 기본 한도는 10MiB, 본문 20만 자, PDF 100쪽입니다. 암호·배포용 보호, 매크로가 있는 파일과 일부 구형 형식은 일반 문서로 다시 저장하세요. 표 구조, 이미지, 숨긴 내용 등은 추출 결과와 다를 수 있으니 게시 전 본문과 공개 범위를 확인하세요. 외부 변환 서버에 원본을 보내지 않습니다.

### Word로 발표 흐름 확인하기

1. 배포 주소의 `/login`에서 관리자나 부서 담당자로 로그인합니다. 기존 세션이 있으면 **기존 계정으로 계속**과 계정 전환을 선택할 수 있습니다. 일반 교인은 게시된 자료를 열람합니다.
2. 가상 자료로 만든 `겨울모임 회의록.docx`의 본문이나 표에 ‘푸른별모임 장소는 교육관입니다’라는 문장을 넣습니다. 파일을 선택하고 검수한 뒤 게시합니다. 다른 교인 계정으로 검색하려면 승인된 공개 범위도 확인하세요.
3. 문서함에서 ‘푸른별모임’을 검색하거나 교회GPT에 ‘푸른별모임 장소 알려줘’라고 묻습니다. 출처의 검수 본문을 확인하고 **다운로드**로 Word 원본을 엽니다.

DOCX는 일반 본문의 문단과 표 셀을 읽어 검수용 텍스트를 만듭니다. 서식과 이미지는 원본에 남습니다. 쪽 번호는 PDF에서만 제공합니다. 외부 AI 전송은 기본으로 꺼져 있습니다.

## 앱으로 설치하기

로그인 화면이나 로그인 후 상단에서 **앱 설치**를 선택합니다. 기기의 설치 창이 뜨면 설치를 확인합니다. 버튼을 눌렀을 때 안내가 표시되면 아래 기기별 메뉴를 사용하세요.

- [컴퓨터 Chrome](https://support.google.com/chrome/answer/9658361?hl=ko&co=GENIE.Platform%3DDesktop)에서는 주소창의 설치 아이콘이나 ⋮ → 전송, 저장 및 공유 → 페이지를 앱으로 설치를 선택합니다.
- [Android Chrome](https://support.google.com/chrome/answer/9658361?hl=ko&co=GENIE.Platform%3DAndroid)에서는 ⋮ → 홈 화면에 추가 또는 설치 및 바로가기 만들기 → 설치를 선택합니다.
- [iPhone Safari](https://support.apple.com/ko-kr/guide/iphone/iphea86e5236/ios)에서는 공유 → 홈 화면에 추가를 선택합니다. 웹 앱으로 열기가 표시되면 켜고 추가합니다.

앱 아이콘은 독립 창으로 `/login`을 엽니다. 세션이 남아 있어도 로그인 화면에서 계정을 선택합니다. 앱은 연결된 상태에서 사용하며, 서비스 워커는 연결 실패 시 안내 화면만 제공합니다. 문서, 원본, 대화, 인증 API 응답은 Cache Storage에 저장하지 않습니다. 공용 기기에서는 사용 후 로그아웃하고 내려받은 파일을 정리하세요.

로컬 주소 `127.0.0.1`은 서버를 실행한 PC에서만 사용할 수 있습니다. 앱을 설치해도 웹·API·Supabase 서버는 계속 필요합니다. 휴대폰에서 사용하려면 휴대폰에서 접속 가능한 HTTPS 주소에 웹을 배포하고, 같은 사이트의 API 프록시와 Supabase 인증 주소를 설정해야 합니다. 배포 시 앱 경로의 새로고침은 `index.html`로 연결하고 `/sw.js`, `/manifest.webmanifest`, 아이콘과 `/api`는 이 규칙에서 제외합니다.

## 구성과 환경 변수

| 위치 | 담당 기능 |
|---|---|
| apps/web | React 19, TypeScript strict, Vite, Tailwind 4, shadcn/ui 방식 Button, Radix Slot, Lucide, React Router, Supabase JS Auth, Pretendard |
| apps/api/app | FastAPI 모듈형 모놀리스. Pydantic 검증, 사용자 JWT로 Auth와 PostgREST 호출, pypdf, OpenAI SDK |
| apps/api/app/storage | 원본 업로드와 인증 다운로드 어댑터. NAS 또는 S3 전환 시 SQL의 객체 존재 확인과 정책도 함께 교체 |
| supabase/migrations | PostgreSQL 17, pg_trgm, pgvector 1536차원, RLS, 비공개 버킷, 권한별 함수와 집계 |
| fixtures/catalog.py, scripts | 시연 문서 원문, Supabase Python SDK 계정 생성, 파일 등록, 브라우저 검사 |
| docs | 운영 인수인계와 검증 결과 |

| 변수 | 설정 |
|---|---|
| SUPABASE_URL / VITE_SUPABASE_URL | 동일 프로젝트의 기본 URL. 후행 슬래시 생략 |
| SUPABASE_PUBLISHABLE_KEY / VITE_SUPABASE_PUBLISHABLE_KEY | 동일 프로젝트의 publishable 또는 기존 anon 키 |
| SUPABASE_SECRET_KEY | 서버 전용 secret 또는 기존 service_role 키. 검증된 원본 저장과 개발 도구에서만 사용 |
| VITE_API_BASE_URL | 기본 공란. 운영도 같은 도메인의 /api를 FastAPI로 프록시하는 방식 권장 |
| APP_ENV / DEMO_PASSWORD | 로컬만 development 및 가상 암호. 운영은 production으로 설정하고 암호 제거 |
| AI_MODE / ALLOW_EXTERNAL_AI | 기본 demo / false |
| OPENAI_API_KEY / OPENAI_CHAT_MODEL / OPENAI_EMBEDDING_MODEL | 서버 전용. 기본 모델 gpt-4.1-mini, text-embedding-3-small |

## 테스트

먼저 별도 로컬 테스트 프로젝트에서 `.\.venv\Scripts\python.exe scripts/seed.py --full`로 전체 자료를 준비하세요. 테스트가 가상 승인을 변경하고 결산서 본문과 개별 권한을 잠시 수정한 뒤 복원합니다. 채팅과 감사 이력이 남습니다. 동일 데이터베이스에 테스트를 병렬 실행하지 마세요.

```powershell
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
.\.venv\Scripts\python.exe -m pytest apps/api/tests -q
Get-Content -Encoding utf8 -Raw supabase/tests/isolation.sql | docker exec -i supabase_db_church-dx psql -U postgres -d postgres -v ON_ERROR_STOP=1
```

PowerShell 5에서 SQL 한글이 깨지면 먼저 `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)`를 설정합니다. 브라우저 검사는 API와 웹 서버가 실행 중이어야 합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.62.0
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/browser_check.py
```

browser-results에 화면이 저장됩니다. 개발용 가상 자료만 촬영합니다. 1440×900, 768×1024, 360×800에서 설치 조건, 시작 경로, 아이콘, 로그인·계정 전환, 원본 다운로드, 연결 실패와 복귀를 검사합니다. 실제 기기 설치는 수행하지 않습니다. 빌드는 npm lock 파일과 requirements.txt를 사용합니다. 테스트 범위 및 실행 환경의 차이는 docs/verification.md를 참조하세요.

배포용 Worker까지 로컬에서 검증할 때는 API를 실행한 상태에서 `npm --prefix deploy/demo-site run build` 후 `node scripts/local_worker.mjs`를 실행합니다. 다른 PowerShell 창에서 `$env:TEST_URL="http://127.0.0.1:3000"`을 지정하고 같은 브라우저 검사를 실행합니다. 이 도구는 인증과 API 요청을 로컬로만 연결합니다.

## 실제 Supabase와 OpenAI 연결

교수 시연용으로 React와 FastAPI를 한 주소에서 제공하는 Docker 빌드와 Render 설정은 [시연용 배포 안내](deploy/README.md)를 참조하세요. 이 구성은 실행할 때 Supabase 주소와 공개 키를 웹에 전달합니다. 로컬 `.env`는 이미지에 포함되지 않습니다.

교회가 소유한 **빈 개발 프로젝트**부터 사용합니다. Auth, Storage와 storage.allow_only_operation을 지원하는 버전을 확인하세요. 대상 ref와 백업을 확인한 뒤 CLI에서 `npx supabase login`, `npx supabase link --project-ref 대상REF`, `npx supabase db push --dry-run`으로 변경을 검토합니다. 담당자 승인 후에만 `npx supabase db push`를 실행합니다. 운영과 개발의 키 및 계정을 분리합니다. .env를 바꾸고 웹을 다시 빌드합니다. 원격에는 seed.py와 로컬 테스트를 사용하지 않습니다. 첫 관리자 등록은 docs/handover.md를 따릅니다.

외부 처리 승인을 받은 경우에만 서버에 OPENAI_API_KEY를 저장하고 AI_MODE=live, ALLOW_EXTERNAL_AI=true를 지정한 뒤 API를 재시작합니다. 문서의 외부 AI 허용을 별도 설정하고 게시합니다. 관리자가 상세 화면에서 의미 검색 색인을 생성하면 공개가 허용된 본문만 1536차원으로 저장됩니다. 모델 변경 시 SQL과 재색인 계획을 먼저 검토합니다. 사용자는 질문마다 개인정보가 없음을 확인하고 동의한 후 검색 경로를 선택할 수 있습니다. 질문 허용 어휘, 실제 색인 유무, API 오류에 따라 로컬 검색으로 돌아갑니다. 화면은 실제 실행된 경로를 표시합니다. 외부 모델 응답은 제공한 문단 ID와 그 안의 인용문으로만 제한합니다. 자동 의도 분석은 한국어 규칙 기반입니다.

## 제거, 인수인계 및 한계

- 데모 전용 로컬 인스턴스를 폐기할 때 백업과 프로젝트 이름을 확인하고 서버를 종료합니다. **다른 자료가 없는 전용 인스턴스에서만** `npx supabase stop --no-backup`으로 해당 로컬 데이터를 폐기합니다. .env도 안전하게 폐기하고 다음 설치에서 새로 생성합니다. 실제 자료와 섞인 프로젝트는 일괄 폐기하지 말고 별도 복구본에서 검토합니다.
- 인수인계 순서는 교회 조직 계정 생성, 비밀 교체, 권한표 승인, 백업 복구 연습, 테스트, 운영 승인, 개발자 계정 회수입니다. 세부 절차는 docs/handover.md에 있습니다.
- 1차 범위는 사용자당 한 교회, 여러 부서입니다. HWP 3.x, 구형 PPT, OCR, Drive·SharePoint 동기화, NAS·S3 운영, 네이티브 앱, 고급 통계는 포함되지 않습니다. 설치형 웹앱(PWA)을 지원하며 문서와 대화 열람에는 서버 연결이 필요합니다.
- 최대 파일 10MiB, 암호 없는 PDF 100쪽, 추출 화면 20만 자, 저장 500문단입니다. 검색은 부분 일치와 규칙 기반이며 질문당 검색어 5개, 검색어별 후보 100건, 최종 근거 최대 10건입니다. 회계 비교는 같은 부서·행사 키와 두 문단의 명시적 금액이 필요합니다. 정밀 회계 감사 도구가 아닙니다.
- 운영 전 별도 보안 검토가 필요합니다. 외부 AI, 실사용 개인정보, 운영 프로젝트, 백업 복원과 실제 휴대기기 배포는 이 시연의 검증 대상에서 제외했습니다.
