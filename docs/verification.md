# 1차 검증 기록

## 실행 환경

빈 작업 공간에서 시작했습니다. 참고 PDF는 제공되지 않았습니다. PostgreSQL 17.12, pgvector 0.8.0, GoTrue v2.188.1, PostgREST v14.10, Storage API v1.54.1 및 파일 백엔드를 사용했습니다. Node 24, Python 3.12, Chromium 헤드리스 환경입니다.

| 범위 | 결과 |
|---|---|
| Docker Desktop에 해당하는 단일 CLI 기동 | 실패. 8GB 클라우드에서 Docker vfs 계층 복사 중 공간 부족 |
| 로컬 구성 요소별 기동 | 성공. PostgreSQL과 실제 Supabase 서비스 실행 파일을 개별 실행하고 로컬 개발 프록시를 사용했습니다. CLI의 Kong 구성과 Docker 볼륨 재기동은 검증하지 않았습니다. |
| SQL 마이그레이션 4개 | 성공. 로컬 DB에 시간순 적용. 권한 및 교회 경계는 supabase/tests/isolation.sql로 추가 확인 |
| 시드 반복 실행 | 성공. 계정 6명, 문서 41건, 연결된 고유 원본 41건. 휘경교회 게시 39건과 검수 1건, 테스트교회 게시 1건 |
| TypeScript 검사 및 Vite 빌드, FastAPI 실행 | 성공 |
| Pytest | 18건 통과. Starlette 및 Supabase SDK 사용 중 라이브러리 폐기 예정 경고 5건 |
| Playwright | Chromium 1440×900, 360×800 통과. 로그인, 질문, 출처, 다운로드 원문 일치, 카드 검색, 새로고침, 관리 및 설정, 로그아웃과 재로그인 |
| 외부 OpenAI, 실제 벡터 검색 품질, 원격 Supabase, 실기기, Windows 네이티브 실행 | 미실행 |

외부 프로젝트와 운영 데이터에 접속하지 않았습니다. 로컬 검증 환경의 임시 게이트웨이, 키, 시연 계정 안내 및 압축 다운로드 페이지는 프로젝트에 포함되지 않습니다. 설치 시 README의 공식 Supabase CLI 경로를 사용합니다.

## 요구 시나리오별 확인 방법

| 번호 | 확인한 결과 | 재현 위치 |
|---|---|---|
| 1, 2 | 12월 13일 1건, 3월 1·8·15·22·29일 5건과 TXT 원본 일치 | test_bulletins |
| 3, 4 | 두 문서 열람 시 차액 220,000원과 두 출처. 결산서 미허용 시 차액과 출처 차단 | test_compare |
| 5, 6, 7 | 관리자 전용, 다른 부서, 타 교회 자료의 검색·집계·원본·답변 분리 | test_cross_tenant_and_review, test_rls_storage_direct, test_overview_and_permissions |
| 8, 9 | 부재 안내, 수련회 명확화 후 한 턴 연결 | test_clarification_and_absence |
| 10 | 검수 전 검색 제외, 게시 후 검색과 다운로드 | test_real_upload_and_revocation. 별도 360px 담당자 화면에서도 등록·검수·원본 보존 확인 |
| 11 | 새 JWT, 새로고침, 로그아웃·재로그인 후 DB 자료 조회 | test_real_upload_and_revocation, scripts/browser_check.py |
| 12 | 미인증·미승인과 권한 없는 사용자의 API·테이블·원본 직접 요청 거부. 일반 독자의 signed URL 발급 차단 | test_rls_storage_direct |
| 13 | 직접 역할 변경과 부서 삽입 차단, 승인 및 비활성화, 추가 열람권 회수 | test_escalation, test_admin_change, test_additional_readers |
| 14 | 문서 외부 전송 불허, 개인정보 패턴, 미동의, 실제 색인 부재 시 SDK 호출 방지 | test_external_block, test_no_fake_vectors |
| 15 | 모바일 검색, 채팅, 원본 미리보기와 다운로드 | scripts/browser_check.py |
| 16 | 결산을 2,640,000원으로 변경해 차액 360,000원과 새 출처 확인 후 복원 | test_changed_amount |
| 17 | 검수본이 검색과 답변에 나타나지 않음 | test_cross_tenant_and_review |
| 추가 | PDF 쪽 번호와 텍스트 추출, 빈 스캔 페이지 인식 | test_pdf_text, test_pdf_page |

## 후속 검증

1. 디스크 공간이 충분한 개발 PC에서 README의 신규 설치와 중지·재시작을 반복합니다. 운영과 독립된 스테이징에서 RLS와 Storage 회귀 검사를 수행합니다.
2. 교회가 승인한 무해한 가상 문서에만 AI 허용을 설정합니다. 최초 색인 전에는 기본 검색이 표시되는지 확인합니다. 실제 키로 색인한 후 허용 질문으로 의미·통합 검색의 경로와 근거를 확인합니다. 허용 해제 시 벡터가 비워지고 질의가 외부로 나가지 않는지 확인합니다.
3. 실서비스 전 악성 파일 방어, 비밀 관리, 문서 버전·감사 정책, 복구 훈련을 마친 뒤 운영 승인 여부를 결정합니다.

## 2026-12-26 설치형 웹앱 검증

Windows에서 로컬 Vite와 FastAPI, Docker Compose의 격리된 Supabase 시연 환경을 사용했습니다. 외부 AI 호출 없이 시연용 자료만 검사했습니다.

| 항목 | 기대값 및 실행 결과 | 판정 |
|---|---|---|
| 웹 빌드 | `npm.cmd --prefix apps/web run typecheck`와 `npm.cmd --prefix apps/web run build` 성공. 산출물에 manifest, 아이콘, 서비스 워커가 포함되고 서버 키와 시연 암호는 제외됨 | 통과 |
| Chrome 설치 조건 | `scripts/browser_check.py`에서 설치 조건 오류 0건, 앱 범위 `/`, 시작 경로 `/dashboard`, 독립 창 설정 및 PNG 실측 크기 확인 | 통과 |
| 브라우저 사용 흐름 | 임시 일반 Chrome 프로필에서 1440×900, 768×1024, 360×800 모두 로그인, 원본 대조, 새로고침, 재로그인 및 일반 교인 전환 성공 | 통과 |
| 설치 버튼 | 모의 설치 이벤트로 설치 요청 1회, 취소 후 안내, 완료 시 버튼 숨김 확인. 화면은 `browser-results/*-install.png`에 저장 | 통과 |
| 오프라인 처리 | 연결 차단 후 안내 화면과 503 응답 확인. 재연결 후 다시 시도 성공. Cache Storage 0개 | 통과 |
| 백엔드 회귀 검사 | Docker의 Python 환경에서 `python -B -m pytest apps/api/tests -q --tb=no --disable-warnings -p no:cacheprovider` 실행. 18건 통과, 실패·건너뜀 0건, 경고 5건. `supabase/tests/isolation.sql`도 성공. 계정 6개, 교회 2곳, 문서와 연결된 원본 각 41건 유지 | 통과 |
| 실제 설치 및 기기 | 사용자 선택에 따라 PC에 설치하지 않음. 설치 후 독립 창 실행, Android 및 iPhone 실기기는 배포 후 별도 확인 필요 | 미검증 |
