# 🏦 BM Assist Agent

**은행 기업금융 BM(Business Manager) 보조 에이전틱 AI 시스템**

LangGraph 기반 멀티 에이전트 아키텍처로 구축된 기업 여신 심사 보조 시스템입니다.

---

## 📋 주요 기능

| 기능 | 설명 | 데이터 소스 |
|------|------|-------------|
| **의견서 작성** | 기업 여신 심사 의견서 자동 생성 | OpenDART + KOSIS |
| **재무분석** | 3개년 재무제표 및 재무비율 분석 | OpenDART |
| **업종분석** | 업종별 경제지표 분석 | KOSIS |
| **뉴스분석** | 기업/업종 관련 최신 뉴스 분석 | SerpAPI (Google News) |
| **사업자상태조회** | 사업자등록번호 상태 확인 | 공공데이터포털 |

## 🏗️ 시스템 아키텍처

```
User Question
     ↓
Intent Agent (의도 분류)
     ↓
Company Agent (기업 정보 추출)
     ↓
┌─────────────┬──────────────┬──────────────┐
│Financial    │Sector Agent  │News Agent    │
│Agent        │(업종분석)      │(뉴스분석)     │
│(재무분석)    │              │              │
└──────┬──────┴──────┬───────┴──────────────┘
       ↓             ↓
   Opinion Agent (의견서 작성)
       ↓
      END

* General Agent: 일반 질문 시 Intent Agent에서 직접 라우팅
```

## 🛠️ 기술 스택

- **LLM**: Upstage Solar-Pro3
- **Agent Framework**: LangGraph
- **Backend**: FastAPI (Python 3.11)
- **Vector DB**: ChromaDB
- **Frontend**: HTML + Tailwind CSS + Vanilla JS
- **API**: OpenDART, KOSIS, 공공데이터포털, SerpAPI

---

## 🚀 설치 및 실행

### 1. Conda 환경 설정

```bash
conda create -n shinhan python=3.11 -y
conda activate shinhan
```

### 2. 프로젝트 디렉토리 이동

```bash
cd bm_assist_agent
```

### 3. 패키지 설치

```bash
pip install -r requirements.txt
```

### 4. 환경 변수 설정

`.env` 파일을 열고 API 키를 입력합니다:

```env
# Upstage AI Solar-Pro3 LLM
UPSTAGE_API_KEY=your_upstage_api_key_here

# OpenDART (전자공시 API)
DART_API_KEY=your_dart_api_key_here

# KOSIS (통계청 API)
KOSIS_API_KEY=your_kosis_api_key_here

# 공공데이터포털 사업자등록상태조회
BIZ_API_KEY=your_biz_api_key_here

# SerpAPI (Google News 검색)
SERPAPI_KEY=your_serpapi_key_here
```

#### API 키 발급처

| API | 발급 사이트 |
|-----|------------|
| Upstage AI | https://console.upstage.ai |
| OpenDART | https://opendart.fss.or.kr |
| KOSIS | https://kosis.kr/openapi |
| 공공데이터포털 | https://www.data.go.kr |
| SerpAPI | https://serpapi.com |

### 5. 서버 실행

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### 6. 브라우저 접속

```
http://localhost:8000
```

---

## 📁 프로젝트 구조

```
bm_assist_agent/
│
├─ backend/
│   ├─ main.py              # FastAPI 서버
│   ├─ graph.py              # LangGraph 워크플로우
│   ├─ agents/
│   │    ├─ intent_agent.py  # 의도 분류 에이전트
│   │    ├─ company_agent.py # 기업 정보 추출 에이전트
│   │    ├─ opinion_agent.py # 의견서 작성 에이전트
│   │    ├─ sector_agent.py  # 업종 분석 에이전트
│   │    ├─ financial_agent.py # 재무 분석 에이전트
│   │    ├─ news_agent.py    # 뉴스 분석 에이전트
│   │    └─ general_agent.py # 일반 응답 에이전트
│   ├─ tools/
│   │    ├─ dart_tool.py     # OpenDART API
│   │    ├─ kosis_tool.py    # KOSIS 통계청 API
│   │    ├─ biz_status_tool.py # 공공데이터포털 사업자상태
│   │    └─ serp_tool.py     # SerpAPI Google News
│
├─ frontend/
│   ├─ index.html            # 메인 UI (3단 레이아웃)
│   ├─ script.js             # 프론트엔드 로직
│   └─ mermaid-diagram.png   # 에이전트 플로우 다이어그램
│
├─ .env                      # 환경 변수 (API 키)
├─ requirements.txt          # Python 패키지
└─ README.md                 # 프로젝트 문서
```

---

## ☁️ Replit 배포

### 1. Replit 프로젝트 생성

1. [replit.com](https://replit.com)에서 새 Python Repl 생성
2. 모든 파일을 업로드하거나 GitHub에서 import

### 2. Replit 환경 설정

**Secrets 탭**에서 환경 변수 추가:
- `UPSTAGE_API_KEY`
- `DART_API_KEY`
- `KOSIS_API_KEY`
- `BIZ_API_KEY`
- `SERPAPI_KEY`

### 3. `.replit` 파일 설정

프로젝트 루트에 `.replit` 파일 생성:

```toml
run = "cd bm_assist_agent && pip install -r requirements.txt && uvicorn backend.main:app --host 0.0.0.0 --port 8000"

[nix]
channel = "stable-23_11"

[deployment]
run = ["sh", "-c", "cd bm_assist_agent && uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
```

### 4. Run 버튼 클릭

Replit에서 Run 버튼을 클릭하면 자동으로 패키지가 설치되고 서버가 실행됩니다.

---

## 💡 사용 방법

### 기본 사용

1. 채팅 입력창에 기업명과 요청사항 입력
   - 예: "삼성전자 의견서 작성해줘"
   - 예: "현대자동차 재무분석"
   - 예: "반도체 업종 경제지표 분석"

2. 빠른 버튼 사용
   - 좌측 패널에 기업 정보가 표시된 후 빠른 버튼 클릭

### DART 미등록 기업

OpenDART에서 기업을 찾을 수 없는 경우:
1. 좌측 패널에 입력 폼이 나타남
2. 기업명, 사업자등록번호, 업종명, 업종코드 직접 입력
3. 확인 버튼 클릭

---

## ⚠️ 주의사항

- 모든 API 키는 `.env` 파일 또는 Replit Secrets에 안전하게 보관하세요.
- OpenDART API는 일일 호출 횟수 제한이 있습니다.
- 본 시스템의 분석 결과는 참고용이며, 실제 여신 심사에는 전문가 판단이 필요합니다.

---

## 📄 라이선스

MIT License
