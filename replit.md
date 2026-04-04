# BM Assist Agent

## 프로젝트 개요
기업금융 여신심사 BM(Business Manager)을 위한 AI 지원 에이전트.
신용의견서, 재무분석, 산업분석, 뉴스분석, 사업자현황 조회를 자동화.

## 기술 스택
- **Backend**: FastAPI + LangGraph + Upstage Solar-Pro3 (`solar-pro3-preview`)
- **LLM**: `langchain_upstage.ChatUpstage` — `api_key` 파라미터 전달 금지 (환경변수 자동 사용)
- **Frontend**: HTML/Tailwind CSS/Vanilla JS
- **포트**: 8000

## 실행
```
cd bm_assist_agent && pip install -r requirements.txt -q && uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

## 주요 API 엔드포인트
- `POST /lookup` — 의도 분류 + 기업 정보 추출
- `POST /select-candidate` — DART 후보 중 기업 선택
- `POST /analyze` — 분석 실행 (이미 lookup된 정보 전달)
- `POST /chat` — 전체 파이프라인 단일 채팅
- `POST /biz-status` — 사업자 현황 조회 (국세청)
- `GET /health` — 상태 확인

## 프로젝트 구조
```
bm_assist_agent/
├── backend/
│   ├── main.py                 # FastAPI 앱
│   ├── graph.py                # LangGraph 워크플로우
│   ├── agents/
│   │   ├── financial_agent.py  # 재무분석 에이전트
│   │   ├── sector_agent.py     # 산업분석 에이전트
│   │   └── news_agent.py       # 뉴스분석 에이전트
│   └── tools/
│       ├── dart_tool.py        # OpenDART API + 문서 파싱
│       ├── ecos_tool.py        # 한국은행 ECOS API
│       ├── kosis_tool.py       # 통계청 KOSIS API
│       └── serp_tool.py        # SerpAPI (뉴스)
└── frontend/
    └── index.html
```

## 핵심 모듈: dart_tool.py

### 재무데이터 조회 우선순위
1. **DART 사업보고서 문서 직접 파싱** (1순위)
   - `document.xml` API로 ZIP 다운로드 → XML 파싱
   - 감사보고서 첨부 재무제표 HTML 테이블에서 추출
   - 1회 다운로드로 당기/전기 2개년 데이터 동시 추출
   - 단위 자동 감지: `(단위 : 원)`, `(단위 : 천원)`, `(단위 : 백만원)` → 원(KRW) 단위로 통일
2. **fnlttSinglAcntAll.json API** (폴백)
   - `sj_div='BS'` → 재무상태표 계정
   - `sj_div='IS'` (없으면 `'CIS'`) → 포괄손익계산서
   - OFS(개별) 우선, CFS(연결) 폴백

### DART XML 파싱 핵심 로직
- `SECTION-1` 중 테이블 수가 가장 많은 섹션 선택 (= 재무제표 첨부 섹션)
- 제목 테이블 감지: 공백 제거 후 "재무상태표", "포괄손익계산서" 포함 여부 검사
  - DART XML은 한글 사이에 공백 삽입 ("재 무 상 태 표") → `re.sub(r"\s+", "", plain)` 후 비교
- 계정명 정규화:
  - 유니코드 로마자 제거: `Ⅰ., Ⅱ.`
  - ASCII 로마자 제거 (공백 포함): `VII . → VII \.` → `r"^(?:XII|VIII|VII|...)\s*\.\s*"`
  - 아라비아 숫자 제거: `1., 2.`
  - 한글 사이 서식 공백 제거
- 금액 단위 통일: 문서 파싱값을 DART API와 동일한 원(KRW) 단위로 변환
- 테이블 셀 구조:
  - 6셀 (대형사): `[계정, 주석, 당기상세, 당기소계, 전기상세, 전기소계]`
  - 4셀 (손익계산서): `[계정, 주석, 당기, 전기]`
  - 5셀 (3기간 BS): `[계정, 주석, 당기말, 전기말, 전기초]`

### 금액 표시
- `financial_agent.py::_to_millions(value)` : 원 → 백만원 표시 (`// 1_000_000`)

## 외부 API 키
- `DART_API_KEY` — OpenDART
- `UPSTAGE_API_KEY` — Solar-Pro3 LLM
- `ECOS_API_KEY` — 한국은행 ECOS
- `KOSIS_API_KEY` — 통계청 KOSIS
- `SERPAPI_KEY` — SerpAPI (뉴스)
- `BIZ_API_KEY` — 국세청 사업자 조회

## 주요 버그 수정 이력
- `fnlttSinglAcntAll.json` SCE(자본변동표) 오염: `sj_div` 필터링으로 해결
- OFS→CFS 폴백: 개별 재무제표 없을 때 연결 사용
- 계정명 별칭 정규화: `수익(매출액)→매출액`, `영업수익→매출액` 등
- DART XML 파싱 섹션 선택: 테이블 수 기준으로 재무제표 섹션 식별
- ASCII 로마자 접두사 처리: `"VII . "` 형태 (공백+점) 지원
- 단위 통일: 문서 파싱값(백만원/원)과 API값(원) 모두 원 단위로 저장
