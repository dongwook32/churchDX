# 교수 시연용 배포

## 현재 클라우드 구성

[교회GPT 로그인](https://hwigyeong-church-dx.sweetbowl1025.chatgpt.site/login)에서 사용합니다. PC나 Docker를 꺼도 접속할 수 있습니다. 발표 직전에 접속해서 첫 화면과 로그인을 확인하세요.

- **웹앱**은 `deploy/demo-site`의 별도 Sites 저장소에 있습니다. React PWA와 요청을 전달하는 Worker를 함께 빌드합니다. 웹앱의 `/auth/v1`은 Supabase Auth 로그인, 토큰 갱신, 사용자 조회, 로그아웃만 지원합니다. `/api`는 사용자 JWT를 그대로 FastAPI에 전달합니다. 사이트 배포 변수는 `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `CHURCH_API_URL`입니다. 서버 비밀 키는 웹앱에 넣지 않습니다.
- **FastAPI**는 Render의 `hwigyeong-church-dx-api` 서비스로 실행합니다. GitHub `dongwook32/churchDX`의 `main`에서 기존 `apps/api`만 빌드합니다. 자동 배포는 꺼져 있습니다. Supabase 접속 정보는 Render 비밀 파일 `/etc/secrets/church.env`로 제공합니다. 외부 AI 전송은 비활성화되어 있습니다. `/health`의 `demo`는 외부 AI 사용 여부를 가리킵니다.
- **Supabase** 시연 전용 프로젝트는 `hwigyeong-church-dx`입니다. 신규 공개 가입은 닫혀 있습니다. 최초 배포 시 마이그레이션 4개를 Management API로 순서대로 적용했습니다. 이력의 버전은 서버가 생성한 시각이며 이름은 원본 파일명입니다. 후속 이전 시 적용 이력과 로컬 파일명을 대조하고 이미 적용한 스키마가 재실행되지 않도록 확인하세요.
- **계정 확인**은 처음 배포한 Windows 사용자로 `deploy/Cloud-Accounts.cmd`를 실행합니다. 비밀번호는 해당 사용자의 로컬 앱 데이터에 암호화해 보관합니다. 로컬 개발용 공통 암호와 다릅니다. 다른 사람에게 관리자 계정을 공유하지 마세요. 이 환경에는 가상 자료만 등록합니다.
- **변경 반영**은 수동입니다. 웹은 `apps/web`의 변경 사항을 별도 웹앱에 반영하고 인증·연결 설정과 배포용 패치를 유지한 뒤 같은 Sites 프로젝트에 새 버전을 게시합니다. API는 Render에서 검토한 커밋을 배포합니다. 어느 쪽도 로컬 파일을 저장하는 순간에 반영되지는 않습니다.

## Word 등록을 포함하는 업데이트

기존 프로젝트에는 `supabase/migrations/20270102061506_allow_docx_originals.sql` 변경만 추가합니다. 이미 적용한 경우 다시 실행하지 않습니다. 이 변경은 기존 비공개 버킷과 문서 테이블에 DOCX 형식을 추가합니다. 새 DB를 만들거나 기존 자료를 초기화할 필요가 없습니다. 그다음 `defusedxml`을 포함한 FastAPI를 배포하고 마지막에 웹앱을 게시합니다. 검증용 업로드와 자동화 테스트는 격리된 로컬 프로젝트에서만 실행합니다.

## 한글 및 오피스 문서 지원

기존 DOCX 지원 환경에는 `supabase/migrations/20270102063710_document_formats.sql`을 추가로 적용합니다. 문서 형식 목록과 비공개 버킷을 함께 갱신하고, 같은 문서 열람 권한으로 원본의 정보 조회를 허용합니다. 목록 열람과 서명 URL 발급은 허용하지 않습니다. 변경된 requirements.txt를 설치한 API를 먼저 배포한 뒤 웹앱을 갱신합니다.

## 별도 Docker 통합 배포 방법

다음 절차는 향후 호스팅을 옮겨 통합 서비스로 구성할 때 사용합니다. 현재 클라우드에 다시 실행할 필요가 없습니다.

React PWA와 FastAPI를 하나의 Docker 서비스에서 제공합니다. 브라우저는 같은 주소의 `/api`를 호출하며 인증은 별도의 시연용 Supabase 프로젝트가 담당합니다. 웹 빌드에는 로컬 환경 파일이 필요하지 않습니다.

1. 시연 전용 Supabase 프로젝트를 준비합니다. 교회 운영 프로젝트를 사용하지 않습니다. 기존 데이터베이스를 초기화하지 않습니다. 스키마 반영은 루트 README의 원격 이전 절차를 따릅니다. 로컬 전용 `scripts/seed.py`와 테스트는 원격에서 실행하지 않습니다.
2. 시연용 계정과 소속을 등록하고 권한을 승인합니다. 첫 관리자 구성은 [인계 문서](../docs/handover.md)를 따릅니다. 관리자가 공개 가능한 가상 문서만 등록하고 게시합니다. 교수님께는 별도 일반 교인 계정을 제공합니다. 로컬 시연 계정과 비밀번호는 복제하지 않습니다.
3. Render에서 이 버전의 브랜치와 루트 `render.yaml`을 선택합니다. 단일 웹 서비스, 싱가포르, 무료 플랜과 자동 배포 해제 설정을 확인합니다.
4. Render 환경 변수에 시연 프로젝트의 HTTPS 주소 `SUPABASE_URL`, 브라우저용 `SUPABASE_PUBLISHABLE_KEY`, 서버 전용 `SUPABASE_SECRET_KEY`를 등록합니다. 비밀 키는 Git, 웹 빌드 변수, 채팅에 넣지 않습니다. 외부 AI는 꺼져 있습니다.
5. 배포 후 Supabase Auth의 Site URL에 실제 HTTPS 주소를 지정합니다. `/health`의 demo 응답과 `/login`, `/manifest.webmanifest`, `/sw.js` 제공 여부를 확인합니다. 상태 확인만으로 DB 연결이나 회원 승인을 판단할 수 없습니다.

## 로컬 빌드

저장소 루트에서 `docker build -f deploy/Dockerfile -t church-dx-present:local .`을 실행합니다. Docker에서 빌드된 웹과 API는 기본 포트 8080을 사용하며 호스팅 환경에서 제공하는 `PORT`를 우선합니다. 로컬 개발 서버 실행과 격리된 데이터 검증은 [README](../README.md)를 따릅니다.
