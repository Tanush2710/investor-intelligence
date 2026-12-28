const keyField = document.getElementById("geminiKey");
const keyStatus = document.getElementById("key-state");
const keySlot = "investor.geminiKey";

function syncKey() {
  const key = keyField.value.trim();
  const valid = /^[A-Za-z0-9_.-]{16,256}$/.test(key);
  try {
    sessionStorage.removeItem(keySlot);
    if (valid) sessionStorage.setItem(keySlot, key);
    keyStatus.textContent = valid
      ? "Key set for this tab"
      : key
        ? "Check the key format"
        : "Key required for AI features";
  } catch {
    keyStatus.textContent = "Tab storage unavailable. Re-enter after reload.";
  }
}
try {
  keyField.value = sessionStorage.getItem(keySlot) || "";
} catch {
  keyField.value = "";
}
syncKey();
keyField.addEventListener("input", syncKey);
document.getElementById("clearKey").addEventListener("click", () => {
  keyField.value = "";
  syncKey();
  keyField.focus();
});

function visitorKey() {
  const key = keyField.value.trim();
  if (/^[A-Za-z0-9_.-]{16,256}$/.test(key)) return key;
  keyField.focus();
  showToast(
    "Gemini key required",
    "Enter your Gemini API key in the sidebar.",
    "error",
  );
  return null;
}

document.addEventListener("DOMContentLoaded", () => {
  // ----------------------------------------------------
  // 1. Dynamic Bar Width Calculations
  // ----------------------------------------------------
  function parseNumericValue(valStr) {
    if (!valStr) return 0;
    let cleaned = valStr.replace(/[$,\s]/g, "");
    let isNegative = false;
    if (cleaned.startsWith("(") && cleaned.endsWith(")")) {
      isNegative = true;
      cleaned = cleaned.slice(1, -1);
    }
    let num = parseFloat(cleaned);
    return isNaN(num) ? 0 : isNegative ? -num : num;
  }

  const cards = document.querySelectorAll(".kpi-card");
  cards.forEach((card) => {
    const rows = card.querySelectorAll(".kpi-value-row");
    let maxVal = 0;

    const parsedVals = [];
    rows.forEach((row) => {
      const valText = row.querySelector(".kpi-val-number").textContent.trim();
      const num = parseNumericValue(valText);
      parsedVals.push(num);
      if (Math.abs(num) > maxVal) {
        maxVal = Math.abs(num);
      }
    });

    rows.forEach((row, idx) => {
      const num = parsedVals[idx];
      const barFill = row.querySelector(".kpi-compare-bar-fill");
      if (barFill) {
        let pct = maxVal > 0 ? (Math.abs(num) / maxVal) * 100 : 10;
        barFill.style.width = `${pct}%`;

        if (num < 0) {
          barFill.style.background =
            "linear-gradient(to right, var(--accent-red), rgba(244,63,94,0.4))";
        } else {
          const cardIndex = Array.from(cards).indexOf(card);
          const colors = [
            "var(--accent-blue)",
            "var(--accent-green)",
            "var(--accent-amber)",
            "var(--accent-purple)",
            "#06b6d4",
            "var(--accent-red)",
          ];
          const selectedColor = colors[cardIndex % colors.length];
          barFill.style.background = `linear-gradient(to right, ${selectedColor}, rgba(255,255,255,0.03))`;
        }
      }
    });
  });

  // ----------------------------------------------------
  // 2. Company Switch Selector Setup
  // ----------------------------------------------------
  const selector = document.getElementById("companySelect");
  if (selector && selector.options.length > 0) {
    switchCompany(selector.options[0].value);
  }

  // ----------------------------------------------------
  // 3. Document Drag and Drop Upload System
  // ----------------------------------------------------
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  const progressContainer = document.getElementById("progressContainer");
  const progressBarFill = document.getElementById("progressBarFill");
  const progressStatus = document.getElementById("progressStatus");
  const progressPercent = document.getElementById("progressPercent");

  if (dropzone) {
    ["dragenter", "dragover"].forEach((eventName) => {
      dropzone.addEventListener(
        eventName,
        (e) => {
          e.preventDefault();
          dropzone.classList.add("dragover");
        },
        false,
      );
    });

    ["dragleave", "drop"].forEach((eventName) => {
      dropzone.addEventListener(
        eventName,
        (e) => {
          e.preventDefault();
          dropzone.classList.remove("dragover");
        },
        false,
      );
    });

    dropzone.addEventListener("drop", (e) => {
      const dt = e.dataTransfer;
      const files = dt.files;
      if (files.length > 0) {
        handleUpload(files[0]);
      }
    });

    fileInput.addEventListener("change", (e) => {
      if (fileInput.files.length > 0) {
        handleUpload(fileInput.files[0]);
      }
    });
  }

  function handleUpload(file) {
    fileInput.value = "";
    const key = visitorKey();
    if (!key) return;
    if (file.size > 32000000) { showToast("File too large", "Please use a PDF up to 32 MB.", "error"); return; }
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showToast(
        "Invalid File Type",
        "Please upload a PDF financial report.",
        "error",
      );
      return;
    }

    progressContainer.style.display = "block";
    progressStatus.textContent = "Uploading report...";
    progressBarFill.style.width = "0%";
    progressPercent.textContent = "0%";

    const formData = new FormData();
    formData.append("file", file);
    formData.append("company_hint", document.getElementById("companyHint").value.trim());
    formData.append("year_hint", document.getElementById("yearHint").value.trim());

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload", true);

    xhr.setRequestHeader("X-Gemini-Key", key);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        const percent = Math.round((e.loaded / e.total) * 100);
        progressBarFill.style.width = `${percent}%`;
        progressPercent.textContent = `${percent}%`;
      }
    };

    xhr.upload.onload = () => {
      progressStatus.textContent = "Reading the report…";
      progressPercent.textContent = "";
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        window.location.reload();
      } else {
        progressBarFill.style.width = "0%";
        progressContainer.style.display = "none";
        try {
          const res = JSON.parse(xhr.responseText);
          showToast(
            "Ingestion Failed",
            res.detail || res.message || "Error processing report.",
            "error",
          );
        } catch (e) {
          showToast(
            "Ingestion Failed",
            "Internal server error occurred.",
            "error",
          );
        }
      }
    };

    xhr.onerror = () => {
      progressBarFill.style.width = "0%";
      progressContainer.style.display = "none";
      showToast(
        "Connection Error",
        "Failed to communicate with ingestion service.",
        "error",
      );
    };

    xhr.send(formData);
  }

  // ----------------------------------------------------
  // 4. Chat Input – Enter key support
  // ----------------------------------------------------
  const chatInput = document.getElementById("chatInput");
  document.querySelectorAll("[data-question]").forEach(button=>button.addEventListener("click",()=>{chatInput.value=button.dataset.question; sendMessage();}));
  document.getElementById("chatMode").addEventListener("change",e=>{document.getElementById("chatCompanySelect").disabled=e.target.value==="general";});
  if (chatInput) {
    chatInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });
  }
});

// Switch company in inspector view
function switchCompany(companyName) {
  const data = companyData[companyName];
  if (!data) return;

  // Update Meta
  document.getElementById("inspectorCompanyName").textContent = companyName;
  document.getElementById("inspectorYear").textContent =
    data.year ? `Report year ${data.year}` : "Report year not identified";
  renderAnalysis(data);

  // Update Growth Drivers
  const driversList = document.getElementById("growthDriversList");
  driversList.innerHTML = "";
  if (data.growth_analysis?.length || data.numeric_growth?.length) {
    renderFactors(driversList,data.growth_analysis,data.numeric_growth);
  } else if (
    data.growth_drivers &&
    data.growth_drivers.length > 0 &&
    data.growth_drivers[0].trim() !== ""
  ) {
    data.growth_drivers.forEach((driver) => {
      const item = document.createElement("div");
      item.className = "qual-item";
      item.innerHTML = `
                <div class="qual-item-icon driver-item-icon">
                    <svg viewBox="0 0 24 24"><path d="M5 13l4 4L19 7" stroke="currentColor"/></svg>
                </div>
                <div>${escapeHtml(String(driver))}</div>
            `;
      driversList.appendChild(item);
    });
  } else {
    driversList.innerHTML = `
            <div class="no-qualitative">
                <svg viewBox="0 0 24 24"><path d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0012 18.75c-.304 0-.603-.04-.896-.12l-.548-.547z"/></svg>
                <span>No growth drivers parsed for this report.</span>
            </div>`;
  }

  // Update Risk Factors
  const risksList = document.getElementById("riskFactorsList");
  risksList.innerHTML = "";
  if (data.risk_analysis?.length || data.numeric_risks?.length) {
    renderFactors(risksList,data.risk_analysis,data.numeric_risks);
  } else if (
    data.risk_factors &&
    data.risk_factors.length > 0 &&
    data.risk_factors[0].trim() !== ""
  ) {
    data.risk_factors.forEach((risk) => {
      const item = document.createElement("div");
      item.className = "qual-item";
      item.innerHTML = `
                <div class="qual-item-icon risk-item-icon">
                    <svg viewBox="0 0 24 24"><path d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" stroke="currentColor"/></svg>
                </div>
                <div>${escapeHtml(String(risk))}</div>
            `;
      risksList.appendChild(item);
    });
  } else {
    risksList.innerHTML = `
            <div class="no-qualitative">
                <svg viewBox="0 0 24 24"><path d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
                <span>No risk factors were extracted; this does not mean the issuer has no risks.</span>
            </div>`;
  }
}

// ----------------------------------------------------
// Chat Panel – Toggle, Send, Render
// ----------------------------------------------------
function toggleChatPanel() {
  const panel = document.getElementById("chatPanel");
  const tab = document.getElementById("chatCollapsedTab");
  const wrapper = document.querySelector(".dashboard-wrapper");

  panel.classList.toggle("collapsed");

  if (panel.classList.contains("collapsed")) {
    wrapper.classList.add("chat-collapsed");
    tab.classList.add("visible");
  } else {
    wrapper.classList.remove("chat-collapsed");
    tab.classList.remove("visible");
  }
}

const conversation = [];
let sending = false;
async function sendMessage() {
  const input = document.getElementById("chatInput");
  const question = input.value.trim();
  if (!question || sending) return;
  const key = visitorKey();
  if (!key) return;

  const companySelect = document.getElementById("chatCompanySelect");
  const selectedCompany = companySelect ? companySelect.value : "";

  // Determine year from companyData if a company is selected
  let selectedYear = null;
  if (selectedCompany && companyData[selectedCompany]) {
    selectedYear = parseInt(companyData[selectedCompany].year) || null;
  }

  sending = true;
  document.getElementById("sendBtn").disabled = true;
  // Add user message to chat
  appendMessage("user", question);
  input.value = "";
  input.focus();

  // Show typing indicator
  const typingId = showTypingIndicator();

  try {
    const payload = {
      question: question,
      history: conversation.slice(-8),
      mode: document.getElementById("chatMode").value,
    };
    if (selectedCompany && payload.mode !== "general") {
      payload.company = companyData[selectedCompany].company;
    }
    if (selectedYear && payload.mode !== "general") {
      payload.year = selectedYear;
    }

    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Gemini-Key": key },
      body: JSON.stringify(payload),
    });

    removeTypingIndicator(typingId);

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const errorMsg = errorData.detail || `Server error (${response.status})`;
      appendMessage("bot", `Sorry, I encountered an error: ${errorMsg}`);
      return;
    }

    const data = await response.json();
    const answer = data.answer || "No response received.";
    appendMessage("bot", answer);
    conversation.push({role:"user",content:question},{role:"assistant",content:answer.slice(0,4000)});
    if (conversation.length > 8) conversation.splice(0, conversation.length-8);
  } catch (err) {
    removeTypingIndicator(typingId);
    appendMessage(
      "bot",
      `Connection error: ${err.message}. Please make sure the server is running.`,
    );
  } finally { sending = false; document.getElementById("sendBtn").disabled = false; }
}

function appendMessage(role, text) {
  const container = document.getElementById("chatMessages");
  const msgDiv = document.createElement("div");
  msgDiv.className = `chat-msg ${role}-msg`;

  const avatarSvg =
    role === "user"
      ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/></svg>`
      : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456zM16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z"/></svg>`;

  msgDiv.innerHTML = `
        <div class="chat-avatar ${role}-avatar">${avatarSvg}</div>
        <div class="chat-bubble ${role}-bubble">
            <p>${escapeHtml(text)}</p>
        </div>
    `;

  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

let typingCounter = 0;
function showTypingIndicator() {
  const container = document.getElementById("chatMessages");
  const id = `typing-${++typingCounter}`;
  const typingDiv = document.createElement("div");
  typingDiv.className = "chat-msg bot-msg";
  typingDiv.id = id;
  typingDiv.innerHTML = `
        <div class="chat-avatar bot-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/></svg>
        </div>
        <div class="chat-bubble bot-bubble typing-bubble">
            <div class="typing-dots">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
  container.appendChild(typingDiv);
  container.scrollTop = container.scrollHeight;
  return id;
}

function removeTypingIndicator(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

// Global Toast display helper
function showToast(title, message, type = "success") {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;

  const icon =
    type === "success"
      ? `<svg viewBox="0 0 24 24"><path d="M5 13l4 4L19 7" stroke="currentColor"/></svg>`
      : `<svg viewBox="0 0 24 24"><path d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" stroke="currentColor"/></svg>`;

  toast.innerHTML = `
        <div class="toast-icon">${icon}</div>
        <div class="toast-content">
            <div class="toast-title">${escapeHtml(String(title))}</div>
            <div class="toast-message">${escapeHtml(String(message))}</div>
        </div>
        <div class="toast-close" onclick="this.parentElement.remove()">
            <svg viewBox="0 0 24 24"><path d="M6 18L18 6M6 6l12 12" stroke="currentColor"/></svg>
        </div>
    `;

  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add("show");
  }, 10);

  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => {
      toast.remove();
    }, 400);
  }, 5000);
}

function renderFactors(area,disclosed=[],numeric=[]) {
  for (const [label,items] of [["Report disclosures",disclosed],["Calculated signals",numeric]]) {
    if (!items?.length) continue;
    const title=document.createElement("h4"); title.textContent=label; area.append(title);
    for (const factor of items) {
      const card=document.createElement("article"); card.className="analysis-insight factor-card";
      for (const [tag,value,cls] of [["strong",factor.category,""],["p",factor.evidence,""],["p",factor.implication,"analysis-muted"],["small","PDF pages "+factor.source_pages.join(", "),"analysis-muted"]]) {
        const e=document.createElement(tag); e.textContent=value; if(cls)e.className=cls; card.append(e);
      }
      area.append(card);
    }
  }
}
function renderAnalysis(data) {
  const area = document.getElementById("ipoAnalysis");
  if (!area) return;
  area.replaceChildren();
  const node=(tag,txt,parent,cls)=>{const e=document.createElement(tag);e.textContent=txt;if(cls)e.className=cls;parent.append(e);return e;};
  node("h3", data.document_type || "Report intelligence", area);
  if (data.summary) node("p",data.summary,area,"report-summary");
  if (data.source_filename) node("p",data.source_filename+" · "+data.page_count+" text pages",area,"analysis-muted");
  if (data.ipo_facts?.length) {
    node("h4","IPO terms & disclosures",area);
    const ul=node("ul","",area,"analysis-list");
    for (const fact of data.ipo_facts) node("li",fact,ul);
  }
  if (data.valuation_analysis?.length) {
    node("h4","Valuation & peer disclosures",area);
    renderFactors(area,data.valuation_analysis,[]);
  }
  if (data.financials?.length) {
    node("h4","Reported financials by period",area);
    const wrap=node("div","",area,"analysis-table-wrap");
    const table=node("table","",wrap,"analysis-table");
    const cols=[["year","Year"],["period","Period"],["basis","Basis"],["unit","Unit"],["revenue","Revenue"],["net_income","Net profit"],["operating_income","Operating profit"],["ebitda","EBITDA"],["cash_flow","Operating cash flow"],["total_assets","Assets"],["total_liabilities","Liabilities"],["total_debt","Debt"],["equity","Equity"],["current_assets","Current assets"],["current_liabilities","Current liabilities"],["cash_equivalents","Cash equivalents"],["capex","Capex"],["interest_expense","Interest expense"],["source_pages","PDF pages"]];
    const head=node("tr","",node("thead","",table));
    for (const [k,label] of cols) node("th",label,head);
    const body=node("tbody","",table);
    for (const p of data.financials) {
      const tr=node("tr","",body);
      for (const [k,label] of cols) {
        const value=p[k];
        node("td",value==null?"—":Array.isArray(value)?value.join(", "):typeof value==="number"?value.toLocaleString("en-IN",{maximumFractionDigits:3}):String(value).replaceAll("_"," "),tr);
      }
    }
  }
  node("h4","Calculated financial insights",area);
  if (data.insights?.length) {
    const cards=node("div","",area,"analysis-insights");
    for (const item of data.insights) {
      const card=node("article","",cards,"analysis-insight");
      node("span",item.label,card,"analysis-muted");
      node("strong",item.value,card);
      node("p",item.interpretation,card);
      node("small","PDF pages "+item.source_pages.join(", "),card,"analysis-muted");
    }
  } else node("p","No comparable labeled full-year figures were extracted. Upload a clearer financial table or check the source.",area,"analysis-muted");
  if (data.analysis_note) node("p",data.analysis_note,area,"analysis-muted");
}
