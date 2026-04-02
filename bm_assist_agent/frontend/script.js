/**
 * BM Assist Agent - Frontend Script
 * Two-step flow: /lookup (fast) → /analyze (full)
 */

const API_BASE = "";
let isLoading = false;
let lastCompanyName = "";
let pendingOverrideMessage = "";
let pendingIntent = "";

// ===== KSIC 11차 업종코드 대분류-중분류 매핑 =====
const KSIC_MAJOR = {
    A: "농업, 임업 및 어업", B: "광업", C: "제조업",
    D: "전기, 가스, 증기 및 공기조절 공급업", E: "수도, 하수 및 폐기물 처리, 원료 재생업",
    F: "건설업", G: "도매 및 소매업", H: "운수 및 창고업",
    I: "숙박 및 음식점업", J: "정보통신업", K: "금융 및 보험업",
    L: "부동산업", M: "전문, 과학 및 기술 서비스업",
    N: "사업시설 관리, 사업 지원 및 임대 서비스업",
    O: "공공행정, 국방 및 사회보장 행정", P: "교육 서비스업",
    Q: "보건업 및 사회복지 서비스업", R: "예술, 스포츠 및 여가관련 서비스업",
    S: "협회 및 단체, 수리 및 기타 개인 서비스업",
    T: "가구 내 고용활동 및 달리 분류되지 않은 자가소비 생산활동",
    U: "국제 및 외국기관",
};

const KSIC_MEDIUM = {
    "01":"농업","02":"임업","03":"어업",
    "05":"석탄, 원유 및 천연가스 광업","06":"금속 광업","07":"비금속광물 광업","08":"광업 지원 서비스업",
    "10":"식료품 제조업","11":"음료 제조업","12":"담배 제조업",
    "13":"섬유제품 제조업","14":"의복, 의복 액세서리 및 모피제품 제조업",
    "15":"가죽, 가방 및 신발 제조업","16":"목재 및 나무제품 제조업",
    "17":"펄프, 종이 및 종이제품 제조업","18":"인쇄 및 기록매체 복제업",
    "19":"코크스, 연탄 및 석유정제품 제조업","20":"화학물질 및 화학제품 제조업",
    "21":"의료용 물질 및 의약품 제조업","22":"고무 및 플라스틱제품 제조업",
    "23":"비금속 광물제품 제조업","24":"1차 금속 제조업",
    "25":"금속 가공제품 제조업","26":"전자부품, 컴퓨터, 영상, 음향 및 통신장비 제조업",
    "27":"의료, 정밀, 광학기기 및 시계 제조업","28":"전기장비 제조업",
    "29":"기타 기계 및 장비 제조업","30":"자동차 및 트레일러 제조업",
    "31":"기타 운송장비 제조업","32":"가구 제조업","33":"기타 제품 제조업",
    "34":"산업용 기계 및 장비 수리업",
    "35":"전기, 가스, 증기 및 공기조절 공급업",
    "36":"수도업","37":"하수, 폐수 및 분뇨 처리업",
    "38":"폐기물 수집, 운반, 처리 및 원료 재생업","39":"환경 정화 및 복원업",
    "41":"종합 건설업","42":"전문직별 공사업",
    "45":"자동차 및 부품 판매업","46":"도매 및 상품 중개업","47":"소매업",
    "49":"육상운송 및 파이프라인 운송업","50":"수상 운송업","51":"항공 운송업",
    "52":"창고 및 운송관련 서비스업","53":"우편 및 소화물 운송업",
    "55":"숙박업","56":"음식점 및 주점업",
    "58":"출판업","59":"영상·오디오 기록물 제작 및 배급업",
    "60":"방송업","61":"통신업","62":"컴퓨터 프로그래밍, 시스템 통합 및 관리업",
    "63":"정보서비스업",
    "64":"금융업","65":"보험 및 연금업","66":"금융 및 보험 관련 서비스업",
    "68":"부동산업",
    "70":"연구개발업","71":"전문 서비스업",
    "72":"건축기술, 엔지니어링 및 기타 과학기술 서비스업",
    "73":"기타 전문, 과학 및 기술 서비스업",
    "74":"사업시설 관리 및 조경 서비스업","75":"사업지원 서비스업","76":"임대업",
    "84":"공공행정, 국방 및 사회보장 행정","85":"교육 서비스업",
    "86":"보건업","87":"사회복지 서비스업",
    "90":"창작, 예술 및 여가관련 서비스업","91":"스포츠 및 오락관련 서비스업",
    "94":"협회 및 단체","95":"개인 및 소비용품 수리업","96":"기타 개인 서비스업",
    "97":"가구 내 고용활동","98":"자가소비 생산활동","99":"국제 및 외국기관",
};

const MEDIUM_TO_MAJOR = {
    "01":"A","02":"A","03":"A",
    "05":"B","06":"B","07":"B","08":"B",
    "10":"C","11":"C","12":"C","13":"C","14":"C","15":"C","16":"C","17":"C","18":"C",
    "19":"C","20":"C","21":"C","22":"C","23":"C","24":"C","25":"C","26":"C","27":"C",
    "28":"C","29":"C","30":"C","31":"C","32":"C","33":"C","34":"C",
    "35":"D","36":"E","37":"E","38":"E","39":"E",
    "41":"F","42":"F","45":"G","46":"G","47":"G",
    "49":"H","50":"H","51":"H","52":"H","53":"H",
    "55":"I","56":"I",
    "58":"J","59":"J","60":"J","61":"J","62":"J","63":"J",
    "64":"K","65":"K","66":"K","68":"L",
    "70":"M","71":"M","72":"M","73":"M",
    "74":"N","75":"N","76":"N",
    "84":"O","85":"P","86":"Q","87":"Q",
    "90":"R","91":"R","94":"S","95":"S","96":"S",
    "97":"T","98":"T","99":"U",
};

function lookupKSIC(code) {
    if (!code) return { medium: "-", major: "-", majorCode: "" };
    const clean = code.toString().replace(/\D/g, "");
    const mid = clean.substring(0, 2);
    const mediumName = KSIC_MEDIUM[mid] || "-";
    const majorCode = MEDIUM_TO_MAJOR[mid] || "";
    const majorName = majorCode ? `${majorCode}. ${KSIC_MAJOR[majorCode]}` : "-";
    return { medium: mediumName, major: majorName, majorCode };
}

// ===== Two-Step Chat Flow =====

async function sendMessage() {
    const input = document.getElementById("chatInput");
    const message = input.value.trim();
    if (!message || isLoading) return;

    input.value = "";
    addChatBubble(message, "user");
    setLoading(true);
    resetAgentFlow();

    try {
        // Step 1: 빠른 조회 (/lookup) → intent + company info
        const lookupResp = await fetch(`${API_BASE}/lookup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message }),
        });
        if (!lookupResp.ok) throw new Error(`Lookup HTTP ${lookupResp.status}`);
        const lookupData = await lookupResp.json();

        // 기업정보 즉시 표시 + agent flow 하이라이트
        updateLeftPanel(lookupData.company_info || {});
        markAgentsUsed(lookupData.agent_path || []);

        // DART 미등록 → 수동 입력 요청
        if (lookupData.need_company_input) {
            const companyName = lookupData.company_info?.company_name || "";
            addChatBubble(`'${companyName}'을(를) DART에서 찾을 수 없습니다. 왼쪽 패널에서 기업 정보를 직접 입력해주세요.`, "system");
            showCompanyInputForm(companyName);
            pendingOverrideMessage = message;
            pendingIntent = lookupData.intent;
            setLoading(false);
            return;
        }

        // Step 2: 분석 실행 (/analyze)
        const analyzeResp = await fetch(`${API_BASE}/analyze`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                message,
                intent: lookupData.intent,
                company_info: lookupData.company_info || {},
            }),
        });
        if (!analyzeResp.ok) throw new Error(`Analyze HTTP ${analyzeResp.status}`);
        const analyzeData = await analyzeResp.json();

        handleAnalysisResponse(analyzeData);
    } catch (err) {
        addChatBubble(`오류가 발생했습니다: ${err.message}`, "error");
    } finally {
        setLoading(false);
    }
}

function quickAction(action) {
    const companyName = document.getElementById("companyName").textContent;
    const msg = (companyName && companyName !== "-") ? `${companyName} ${action}` : action;
    document.getElementById("chatInput").value = msg;
    document.getElementById("chatInput").focus();
}

async function submitCompanyOverride() {
    const name = document.getElementById("inputCompanyName").value.trim();
    const bizNo = document.getElementById("inputBizNumber").value.trim();
    const indName = document.getElementById("inputIndustryName").value.trim();
    const indCode = document.getElementById("inputIndustryCode").value.trim();

    if (!name) { alert("기업명을 입력해주세요."); return; }

    const override = { company_name: name, biz_number: bizNo, industry_name: indName, industry_code: indCode, dart_found: false };
    document.getElementById("companyInputForm").classList.add("hidden");
    updateLeftPanel(override);
    setLoading(true);

    try {
        const msg = pendingOverrideMessage || `${name} 의견서작성`;
        const intent = pendingIntent || "opinion";
        const resp = await fetch(`${API_BASE}/analyze`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: msg, intent, company_info: override }),
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        handleAnalysisResponse(data);
    } catch (err) {
        addChatBubble(`오류가 발생했습니다: ${err.message}`, "error");
    } finally {
        setLoading(false);
        pendingOverrideMessage = "";
        pendingIntent = "";
    }
}

// ===== Response Handler =====

function handleAnalysisResponse(data) {
    updateLeftPanel(data.company_info || {});
    highlightAgentPath(data.agent_path || []);
    addChatBubble(getSummaryForChat(data), "assistant");
    updateResultPanel(data);
}

function getSummaryForChat(data) {
    const intentLabel = { opinion:"의견서 작성", financial:"재무분석", sector:"업종분석", news:"뉴스분석", general:"일반 응답" };
    const company = data.company_info?.company_name || "";
    const label = intentLabel[data.intent] || "응답";
    const pathStr = (data.agent_path || []).join(" → ");
    let msg = `**${label}** 완료`;
    if (company) msg += ` | ${company}`;
    msg += `\n\nAgent 경로: ${pathStr}`;
    return msg;
}

// ===== UI Update =====

function updateLeftPanel(info) {
    if (!info || !info.company_name) return;

    document.getElementById("companyName").textContent = info.company_name || "-";
    document.getElementById("bizNumber").textContent = formatBizNumber(info.biz_number);

    const code = info.industry_code || "";
    document.getElementById("industryCode").textContent = code || "-";

    const ksic = lookupKSIC(code);
    const displayName = info.industry_name || ksic.medium;
    document.getElementById("industryName").textContent = displayName !== "-" ? displayName : ksic.medium;
    document.getElementById("industryMajor").textContent = ksic.major;

    const status = info.biz_status || {};
    document.getElementById("bizStatusDot").className = `w-2.5 h-2.5 rounded-full inline-block status-${status.color || "black"}`;
    document.getElementById("bizStatusLabel").textContent = status.label || "미조회";

    const bizBtn = document.getElementById("bizRefreshBtn");
    if (info.biz_number) {
        bizBtn.classList.remove("hidden");
    } else {
        bizBtn.classList.add("hidden");
    }

    if (info.ceo_nm || info.est_dt || info.adres) {
        document.getElementById("extraInfo").classList.remove("hidden");
        document.getElementById("ceoName").textContent = info.ceo_nm || "-";
        document.getElementById("estDate").textContent = formatDate(info.est_dt || "");
        document.getElementById("address").textContent = info.adres || "-";
    }

    lastCompanyName = info.company_name;
}

function updateResultPanel(data) {
    const area = document.getElementById("resultArea");
    const html = marked.parse(data.response || "결과가 없습니다.");
    area.innerHTML = `<div class="markdown-body fade-in-up">${html}</div>`;
    area.scrollTop = 0;
}

function showCompanyInputForm(defaultName) {
    document.getElementById("companyInputForm").classList.remove("hidden");
    document.getElementById("inputCompanyName").value = defaultName || "";
    document.getElementById("inputBizNumber").value = "";
    document.getElementById("inputIndustryName").value = "";
    document.getElementById("inputIndustryCode").value = "";
}

// ===== Agent Flow: 기본 회색 → 사용된 agent 파란색 =====

function resetAgentFlow() {
    document.querySelectorAll(".agent-node").forEach(n => {
        n.classList.remove("agent-active", "agent-used");
    });
}

function markAgentsUsed(path) {
    if (!path || !path.length) return;
    let delay = 0;
    for (const name of path) {
        const node = document.querySelector(`[data-agent="${name}"]`);
        if (node) {
            setTimeout(() => {
                node.classList.add("agent-active");
                setTimeout(() => {
                    node.classList.remove("agent-active");
                    node.classList.add("agent-used");
                }, 2800);
            }, delay);
            delay += 300;
        }
    }
}

function highlightAgentPath(path) {
    if (!path || !path.length) return;
    let delay = 0;
    for (const name of path) {
        const node = document.querySelector(`[data-agent="${name}"]`);
        if (node) {
            if (!node.classList.contains("agent-used")) {
                setTimeout(() => {
                    node.classList.add("agent-active");
                    setTimeout(() => {
                        node.classList.remove("agent-active");
                        node.classList.add("agent-used");
                    }, 2800);
                }, delay);
                delay += 300;
            }
        }
    }
}

// ===== Chat Bubble =====

function addChatBubble(message, type) {
    const area = document.getElementById("chatArea");
    const div = document.createElement("div");
    div.className = `flex ${type === "user" ? "justify-end" : "justify-start"} fade-in-up`;

    const styles = {
        user:      { bg: "bg-blue-100 border border-blue-200 text-blue-900" },
        assistant: { bg: "bg-gray-100 border border-gray-200 text-gray-800" },
        system:    { bg: "bg-amber-50 border border-amber-200 text-amber-800" },
        error:     { bg: "bg-red-50 border border-red-200 text-red-700" },
    };
    const s = styles[type] || styles.assistant;
    const parsed = marked.parse(message);

    div.innerHTML = `<div class="max-w-[85%] ${s.bg} rounded-2xl px-4 py-2.5"><div class="text-sm leading-relaxed markdown-body">${parsed}</div></div>`;
    area.appendChild(div);
    area.scrollTop = area.scrollHeight;
}

// ===== Loading =====

function setLoading(loading) {
    isLoading = loading;
    document.getElementById("sendBtn").disabled = loading;
    document.getElementById("chatInput").disabled = loading;
    if (loading) addLoadingIndicator(); else removeLoadingIndicator();
}

function addLoadingIndicator() {
    const area = document.getElementById("chatArea");
    if (document.getElementById("loadingIndicator")) return;
    const div = document.createElement("div");
    div.id = "loadingIndicator";
    div.className = "flex justify-start fade-in-up";
    div.innerHTML = `<div class="bg-gray-100 border border-gray-200 rounded-2xl px-4 py-2.5"><div class="flex items-center gap-2"><div class="loading-dots flex gap-1"><span class="w-1.5 h-1.5 bg-blue-400 rounded-full inline-block"></span><span class="w-1.5 h-1.5 bg-blue-400 rounded-full inline-block"></span><span class="w-1.5 h-1.5 bg-blue-400 rounded-full inline-block"></span></div><span class="text-xs text-gray-400 ml-1">분석 중...</span></div></div>`;
    area.appendChild(div);
    area.scrollTop = area.scrollHeight;
}

function removeLoadingIndicator() {
    const el = document.getElementById("loadingIndicator");
    if (el) el.remove();
}

// ===== Copy =====

function copyResult() {
    const area = document.getElementById("resultArea");
    const text = area.innerText || "";
    if (!text.trim() || text.includes("질문을 입력하면")) { alert("복사할 내용이 없습니다."); return; }

    navigator.clipboard.writeText(text).then(() => {
        const btn = document.getElementById("copyBtn");
        const orig = btn.innerHTML;
        btn.innerHTML = `<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg> 완료`;
        btn.classList.add("bg-green-100", "text-green-700", "border-green-200");
        setTimeout(() => { btn.innerHTML = orig; btn.classList.remove("bg-green-100", "text-green-700", "border-green-200"); }, 1500);
    }).catch(() => {
        const range = document.createRange();
        range.selectNodeContents(area);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand("copy");
        sel.removeAllRanges();
    });
}

// ===== Biz Status Re-check =====

async function recheckBizStatus() {
    const bizText = document.getElementById("bizNumber").textContent;
    const rawBizNo = bizText.replace(/\D/g, "");
    if (!rawBizNo || rawBizNo.length !== 10) {
        alert("유효한 사업자등록번호가 없습니다.");
        return;
    }

    const btn = document.getElementById("bizRefreshBtn");
    btn.disabled = true;
    btn.classList.add("animate-spin");
    document.getElementById("bizStatusLabel").textContent = "조회 중...";

    try {
        const resp = await fetch(`${API_BASE}/biz-status`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ biz_number: rawBizNo }),
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const result = await resp.json();

        document.getElementById("bizStatusDot").className = `w-2.5 h-2.5 rounded-full inline-block status-${result.color || "black"}`;
        document.getElementById("bizStatusLabel").textContent = result.label || "조회실패";
    } catch (err) {
        document.getElementById("bizStatusLabel").textContent = "조회실패";
    } finally {
        btn.disabled = false;
        btn.classList.remove("animate-spin");
    }
}

// ===== Reset Left Panel =====

function resetLeftPanel() {
    document.getElementById("companyName").textContent = "-";
    document.getElementById("bizNumber").textContent = "-";
    document.getElementById("bizRefreshBtn").classList.add("hidden");
    document.getElementById("bizStatusDot").className = "w-2.5 h-2.5 rounded-full inline-block status-black";
    document.getElementById("bizStatusLabel").textContent = "미조회";
    document.getElementById("industryCode").textContent = "-";
    document.getElementById("industryName").textContent = "-";
    document.getElementById("industryMajor").textContent = "-";
    document.getElementById("extraInfo").classList.add("hidden");
    document.getElementById("ceoName").textContent = "-";
    document.getElementById("estDate").textContent = "-";
    document.getElementById("address").textContent = "-";
    document.getElementById("companyInputForm").classList.add("hidden");
    lastCompanyName = "";
}

// ===== Utility =====

function formatDate(s) {
    if (!s || s.length !== 8) return s || "-";
    return `${s.slice(0,4)}-${s.slice(4,6)}-${s.slice(6,8)}`;
}

function formatBizNumber(s) {
    if (!s) return "-";
    const clean = s.toString().replace(/\D/g, "");
    if (clean.length !== 10) return s;
    return `${clean.slice(0,3)}-${clean.slice(3,5)}-${clean.slice(5,10)}`;
}
