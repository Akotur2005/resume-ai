const API_BASE = "http://localhost:5000";
const FRONTEND_URL = "http://localhost:5173";

/**
 * In-tab extractor function serialized directly by chrome.scripting.executeScript
 */
function extractJobPostingFromTab() {
  const host = window.location.hostname.toLowerCase();
  const path = window.location.pathname.toLowerCase();
  let title = "";
  let company = "";
  let description = "";

  const qText = (selector, parent = document) => {
    try {
      const el = parent.querySelector(selector);
      return el ? (el.innerText || el.textContent || "").trim() : "";
    } catch {
      return "";
    }
  };

  // 1. LinkedIn
  if (host.includes("linkedin.com")) {
    title = qText(".job-details-jobs-unified-top-card__job-title") ||
            qText(".jobs-unified-top-card__job-title") ||
            qText("h1.t-24") ||
            qText(".jobs-details__main-content h1") ||
            qText(".jobs-search-results-list__list-item--active .job-card-list__title") ||
            qText(".jobs-search-results-list__list-item--active h3") ||
            qText(".artdeco-entity-lockup__title");

    company = qText(".job-details-jobs-unified-top-card__company-name") ||
              qText(".jobs-unified-top-card__company-name") ||
              qText(".job-details-jobs-unified-top-card__primary-description-container a") ||
              qText(".jobs-unified-top-card__subtitle-primary-grouping a") ||
              qText("a[href*='/company/']") ||
              qText(".jobs-search-results-list__list-item--active .artdeco-entity-lockup__subtitle") ||
              qText(".artdeco-entity-lockup__subtitle");

    if (company.includes("·")) {
      company = company.split("·")[0].trim();
    }

    description = qText("#job-details") ||
                  qText(".jobs-description__content") ||
                  qText(".jobs-box__html-content") ||
                  qText(".jobs-description-content__text") ||
                  qText("article.jobs-description__container");
  }
  // 2. Indeed
  else if (host.includes("indeed.com")) {
    title = qText(".jobsearch-JobInfoHeader-title") || qText("h1[data-testid='jobsearch-JobInfoHeader-title']");
    company = qText("[data-company-name='true']") || qText("[data-testid='inlineHeader-companyName']");
    description = qText("#jobDescriptionText") || qText(".jobsearch-JobComponent-description");
  }
  // 3. Greenhouse
  else if (host.includes("greenhouse.io")) {
    title = qText(".app-title") || qText("h1.app-title");
    company = qText(".company-name");
    description = qText("#content") || qText("#main");
  }
  // 4. Lever
  else if (host.includes("lever.co")) {
    title = qText(".posting-headline h2");
    company = document.querySelector(".main-header-logo img")?.getAttribute("alt") || "";
    description = qText(".section-wrapper") || qText(".posting-page");
  }
  // 5. Workday
  else if (host.includes("myworkdayjobs.com") || host.includes("workday.com")) {
    title = qText("[data-automation-id='jobPostingHeader']") || qText("h2");
    company = qText("[data-automation-id='companyName']");
    description = qText("[data-automation-id='jobPostingDescription']");
  }
  // 6. Ashby
  else if (host.includes("ashbyhq.com")) {
    title = qText("h1");
    description = qText(".ashby-job-posting-description");
  }
  // 7. Wellfound
  else if (host.includes("wellfound.com")) {
    title = qText("h1");
    company = qText("h2");
    description = qText("[class*='styles_jobDescription']");
  }

  // Fallback for highlighted text or main article
  if (!description || description.length < 50) {
    const selected = (window.getSelection()?.toString() || "").trim();
    if (selected.length > 50) {
      description = selected;
    } else {
      const mainEl = document.querySelector("main, article, [role='main']");
      description = (mainEl ? mainEl.innerText : document.body.innerText || "").trim();
    }
  }

  if (!title) {
    title = (document.title || "").split("-")[0].split("|")[0].trim();
  }

  return {
    title: (title || "").trim(),
    company: (company || "").trim(),
    description: (description || "").trim(),
    isSearchList: path.includes("/search")
  };
}

/**
 * Builds an ATS-compliant single-column printable HTML document
 */
function buildAtsHtml(r) {
  const contact = [r.email, r.phone, r.location, ...(r.links || [])].filter(Boolean).join(" | ");
  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>${r.fullName || "Resume"}</title>
  <style>
    @page { size: letter; margin: 0.6in; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; color: #111; line-height: 1.4; font-size: 10.5pt; margin: 0.5in auto; max-width: 800px; }
    h1 { font-size: 19pt; text-align: center; text-transform: uppercase; margin: 0 0 4px 0; letter-spacing: 0.5px; }
    .contact { text-align: center; font-size: 9.5pt; color: #333; margin-bottom: 14px; }
    h2 { font-size: 11pt; border-bottom: 1.5px solid #222; margin: 12px 0 5px 0; padding-bottom: 2px; text-transform: uppercase; letter-spacing: 0.5px; }
    p { margin: 3px 0; }
    ul { margin: 3px 0 6px 18px; padding: 0; }
    li { margin-bottom: 3px; }
    .row { display: flex; justify-content: space-between; font-weight: bold; }
    .muted { font-style: italic; color: #555; }
    @media print {
      body { margin: 0; max-width: 100%; }
      .no-print { display: none; }
    }
  </style>
</head>
<body onload="window.print()">
  <h1>${r.fullName || "Your Name"}</h1>
  <p class="contact">${contact}</p>
  
  ${r.summary ? `<h2>PROFESSIONAL SUMMARY</h2><p>${r.summary}</p>` : ''}
  
  ${r.skills?.length ? `<h2>TECHNICAL SKILLS</h2><p>${r.skills.join(", ")}</p>` : ''}
  
  ${r.experience?.length ? `<h2>EXPERIENCE</h2>` + r.experience.map(e => `
    <div style="margin-bottom: 8px;">
      <div class="row">
        <span>${e.title || ''}${e.company ? `, ${e.company}` : ''}</span>
        <span>${[e.start, e.end].filter(Boolean).join(" - ")}</span>
      </div>
      ${e.location ? `<p class="muted">${e.location}</p>` : ''}
      <ul>${(e.bullets || []).filter(Boolean).map(b => `<li>${b}</li>`).join('')}</ul>
    </div>
  `).join('') : ''}
  
  ${r.projects?.length ? `<h2>PROJECTS</h2>` + r.projects.map(p => `
    <div style="margin-bottom: 6px;">
      <div class="row">
        <span>${p.name || ''}</span>
        <span>${p.tech || ''}</span>
      </div>
      <ul>${(p.bullets || []).filter(Boolean).map(b => `<li>${b}</li>`).join('')}</ul>
    </div>
  `).join('') : ''}
  
  ${r.education?.length ? `<h2>EDUCATION</h2>` + r.education.map(ed => `
    <div style="margin-bottom: 6px;">
      <div class="row">
        <span>${ed.degree || ''}</span>
        <span>${[ed.start, ed.end].filter(Boolean).join(" - ")}</span>
      </div>
      <p>${ed.school || ''}${ed.grade ? ` · ${ed.grade}` : ''}</p>
    </div>
  `).join('') : ''}
  
  ${r.certifications?.length ? `<h2>CERTIFICATIONS</h2><ul>${r.certifications.map(c => `<li>${c}</li>`).join('')}</ul>` : ''}
</body>
</html>`;
}

/**
 * Formats structured resume into clean plain text
 */
function buildAtsPlainText(r) {
  const lines = [];
  lines.push(r.fullName || "Your Name");
  lines.push([r.email, r.phone, r.location, ...(r.links || [])].filter(Boolean).join(" | "));
  lines.push("\nSUMMARY");
  lines.push(r.summary || "");
  if (r.skills?.length) {
    lines.push("\nSKILLS\n" + r.skills.join(", "));
  }
  if (r.experience?.length) {
    lines.push("\nEXPERIENCE");
    r.experience.forEach(e => {
      lines.push(`${e.title} - ${e.company} (${[e.start, e.end].filter(Boolean).join(" - ")})`);
      (e.bullets || []).forEach(b => lines.push(`* ${b}`));
    });
  }
  return lines.join("\n");
}

document.addEventListener("DOMContentLoaded", async () => {
  const baseResumeSelect = document.getElementById("baseResumeSelect");
  const uploadPdfInput = document.getElementById("uploadPdfInput");
  const baseUploadStatus = document.getElementById("baseUploadStatus");
  const targetTitleInput = document.getElementById("targetTitle");
  const companyInput = document.getElementById("company");
  const jobDescriptionInput = document.getElementById("jobDescription");
  const fullNameInput = document.getElementById("fullName");
  const pageCountSelect = document.getElementById("pageCount");
  const userNotesInput = document.getElementById("userNotes");
  const tailorBtn = document.getElementById("tailorBtn");
  const btnIcon = document.getElementById("btnIcon");
  const btnText = document.getElementById("btnText");
  const statusMsg = document.getElementById("statusMessage");
  const actionButtons = document.getElementById("actionButtons");
  const downloadDocBtn = document.getElementById("downloadDocBtn");
  const downloadPdfBtn = document.getElementById("downloadPdfBtn");
  const copyTextBtn = document.getElementById("copyTextBtn");
  const openAppBtn = document.getElementById("openAppBtn");

  let lastGeneratedResume = null;
  let savedBaseId = "";

  function triggerFileDownload(filename, content, mimeType = "application/pdf") {
    const blob = (content instanceof Blob) ? content : new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    
    if (chrome.downloads && chrome.downloads.download) {
      chrome.downloads.download({
        url: url,
        filename: filename,
        saveAs: false
      }, () => {
        if (chrome.runtime.lastError) {
          // Fallback to DOM download link
          const a = document.createElement("a");
          a.href = url;
          a.download = filename;
          document.body.appendChild(a);
          a.click();
          setTimeout(() => {
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
          }, 1000);
        }
      });
    } else {
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }, 1000);
    }
  }

  async function downloadPdfFromBackend(resume, filename) {
    try {
      const pdfRes = await fetch(`${API_BASE}/api/resumes/export-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume: resume, filename: filename })
      });
      if (pdfRes.ok) {
        const pdfBlob = await pdfRes.blob();
        triggerFileDownload(filename, pdfBlob, "application/pdf");
        return true;
      }
    } catch (e) {
      console.warn("Backend PDF export notice:", e);
    }
    // Fallback: Open print preview for Save as PDF
    const htmlContent = buildAtsHtml(resume);
    const blob = new Blob([htmlContent], { type: "text/html" });
    const blobUrl = URL.createObjectURL(blob);
    chrome.tabs.create({ url: blobUrl });
    return false;
  }

  // 1. Load saved preferences with Promise (prevents race condition)
  const getStoredPrefs = () => new Promise((resolve) => {
    if (chrome.storage && chrome.storage.local) {
      chrome.storage.local.get(["fullName", "pageCount", "userNotes", "baseResumeId"], resolve);
    } else {
      resolve({});
    }
  });

  const stored = await getStoredPrefs();
  if (stored.fullName) fullNameInput.value = stored.fullName;
  if (stored.pageCount) pageCountSelect.value = stored.pageCount;
  if (stored.userNotes) userNotesInput.value = stored.userNotes;
  if (stored.baseResumeId) savedBaseId = String(stored.baseResumeId);

  // 1b. Fetch user's saved base resumes from PostgreSQL
  try {
    const rRes = await fetch(`${API_BASE}/api/resumes`);
    if (rRes.ok) {
      const resumes = await rRes.json();
      if (Array.isArray(resumes) && resumes.length > 0 && baseResumeSelect) {
        resumes.forEach((r) => {
          const opt = document.createElement("option");
          opt.value = String(r.id);
          opt.textContent = `Use saved: ${r.title}`;
          baseResumeSelect.appendChild(opt);
        });

        // Automatically select saved preference OR the latest standard resume
        if (savedBaseId && baseResumeSelect.querySelector(`option[value="${savedBaseId}"]`)) {
          baseResumeSelect.value = savedBaseId;
        } else if (resumes.length > 0) {
          baseResumeSelect.value = String(resumes[0].id);
          if (chrome.storage && chrome.storage.local) {
            chrome.storage.local.set({ baseResumeId: String(resumes[0].id) });
          }
        }
      }
    }
  } catch (err) {
    console.warn("Could not fetch resumes from backend:", err);
  }

  // Persist dropdown change
  if (baseResumeSelect) {
    baseResumeSelect.addEventListener("change", () => {
      if (chrome.storage && chrome.storage.local) {
        chrome.storage.local.set({ baseResumeId: baseResumeSelect.value });
      }
    });
  }

  // 1c. Upload and save base PDF resume directly from extension
  if (uploadPdfInput) {
    uploadPdfInput.addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;

      baseUploadStatus.style.display = "block";
      baseUploadStatus.style.color = "#c7d2fe";
      baseUploadStatus.textContent = "⏳ Uploading, parsing & saving PDF to database...";

      const formData = new FormData();
      formData.append("resume", file);

      try {
        let data;
        const upRes = await fetch(`${API_BASE}/api/resumes/upload`, {
          method: "POST",
          body: formData
        });

        if (upRes.status === 404) {
          // Resilient fallback: uses /api/reviews/import + POST /api/resumes (exists in all backend versions)
          const importRes = await fetch(`${API_BASE}/api/reviews/import`, {
            method: "POST",
            body: formData
          });
          if (!importRes.ok) {
            const errBody = await importRes.json().catch(() => ({}));
            throw new Error(errBody.error || `Upload failed (${importRes.status})`);
          }
          const parsed = await importRes.json();
          const cleanTitle = (file.name || "My Base Resume").replace(".pdf", "");
          const saveRes = await fetch(`${API_BASE}/api/resumes`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: `${cleanTitle} (Base)`,
              data: parsed
            })
          });
          const savedRow = await saveRes.json();
          data = {
            id: savedRow.id,
            title: savedRow.title || cleanTitle,
            data: parsed
          };
        } else if (!upRes.ok) {
          const errBody = await upRes.json().catch(() => ({}));
          throw new Error(errBody.error || `Upload failed (${upRes.status})`);
        } else {
          data = await upRes.json();
        }
        const newId = data.id;
        const newTitle = data.title || file.name.replace(".pdf", "");

        // Add to dropdown and select it
        const newOpt = document.createElement("option");
        newOpt.value = newId;
        newOpt.textContent = `Use saved: ${newTitle}`;
        baseResumeSelect.appendChild(newOpt);
        baseResumeSelect.value = newId;

        // Persist selection
        if (chrome.storage && chrome.storage.local) {
          chrome.storage.local.set({ baseResumeId: newId });
        }

        // Fill candidate name if present
        if (data.data?.fullName && !fullNameInput.value) {
          fullNameInput.value = data.data.fullName;
        }

        baseUploadStatus.style.color = "#10b981";
        baseUploadStatus.innerHTML = `✅ Uploaded & saved: <strong>${newTitle}</strong>`;
      } catch (err) {
        baseUploadStatus.style.color = "#ef4444";
        baseUploadStatus.textContent = `⚠️ Error: ${err.message}`;
      }
    });
  }

  // 2. Extract job posting from current tab
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.id) {
      const results = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: extractJobPostingFromTab
      });

      const jobData = results && results[0]?.result;
      if (jobData) {
        if (jobData.title) targetTitleInput.value = jobData.title;
        if (jobData.company) companyInput.value = jobData.company;
        if (jobData.description) jobDescriptionInput.value = jobData.description;

        if (jobData.isSearchList && (!jobData.description || jobData.description.length < 100)) {
          showStatus(
            "💡 <strong>Tip:</strong> Click an individual job post on LinkedIn so the full JD loads.",
            "warning"
          );
        } else if (jobData.title && jobData.description) {
          showStatus(`Detected <strong>${jobData.title}</strong> ${jobData.company ? `at ${jobData.company}` : ''}`, "success");
        }
      }
    }
  } catch (err) {
    console.warn("Auto-extraction notice:", err);
  }

  // 3. Tailor & Build Resume
  tailorBtn.addEventListener("click", async () => {
    const fullName = fullNameInput.value.trim() || "Your Name";
    const targetTitle = targetTitleInput.value.trim();
    const company = companyInput.value.trim();
    const jobDescription = jobDescriptionInput.value.trim();
    const pageCount = parseInt(pageCountSelect.value, 10) || 1;
    const userNotes = userNotesInput.value.trim();
    const baseResumeId = baseResumeSelect?.value ? parseInt(baseResumeSelect.value, 10) : undefined;

    if (chrome.storage && chrome.storage.local) {
      chrome.storage.local.set({ fullName, pageCount, userNotes, baseResumeId: baseResumeSelect?.value || "" });
    }

    if (!jobDescription || jobDescription.length < 40) {
      showStatus("Job description is too short. Please click on a job listing or paste the JD.", "error");
      return;
    }

    tailorBtn.disabled = true;
    btnIcon.innerHTML = `<span class="spinner"></span>`;
    btnText.textContent = "Agents Tailoring...";
    showStatus(
      baseResumeId 
        ? "Adapting your real career history with target keywords and Google XYZ metrics..."
        : "Coordinating 5 builder agents (Skills, Experience, Projects, Summary, Critic)...",
      "working"
    );

    try {
      const response = await fetch(`${API_BASE}/api/resumes/ai/from-jd`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          jobDescription: jobDescription,
          fullName: fullName,
          targetTitle: targetTitle,
          title: company ? `${targetTitle || 'Role'} at ${company}` : (targetTitle || "Tailored Resume"),
          pageCount: pageCount,
          userNotes: userNotes,
          baseResumeId: baseResumeId,
          save: true
        })
      });

      if (!response.ok) {
        const errJson = await response.json().catch(() => ({}));
        throw new Error(errJson.error || `Server returned ${response.status}`);
      }

      lastGeneratedResume = await response.json();
      btnIcon.textContent = "✅";
      btnText.textContent = "Resume Tailored!";
      tailorBtn.disabled = false;

      // Clean candidate name for download filename
      const rawName = fullNameInput.value.trim() || lastGeneratedResume.fullName || "Tailored";
      const candClean = rawName.replace(/[^a-zA-Z0-9_-]/g, "_");
      const pdfFilename = `${candClean}_Tailored_Resume.pdf`;

      // AUTO-DOWNLOAD: Directly download real ATS PDF into Chrome's Downloads folder!
      await downloadPdfFromBackend(lastGeneratedResume, pdfFilename);

      showStatus(
        `🎉 <strong>Tailored & Downloaded!</strong> PDF saved to Downloads: <code>${pdfFilename}</code>.<br/>You can also click below to download as Word (.doc) or copy text.`,
        "success"
      );

      // Reveal action buttons without redirecting!
      actionButtons.style.display = "flex";

    } catch (err) {
      console.error("Tailoring error:", err);
      btnIcon.textContent = "⚠️";
      btnText.textContent = "Retry Tailoring";
      tailorBtn.disabled = false;
      showStatus(`Error (${API_BASE}): ${err.message}. Ensure Docker is running!`, "error");
    }
  });

  // 4a. Download PDF Resume
  if (downloadPdfBtn) {
    downloadPdfBtn.addEventListener("click", async () => {
      if (!lastGeneratedResume) return;
      const rawName = fullNameInput.value.trim() || lastGeneratedResume.fullName || "Tailored";
      const candClean = rawName.replace(/[^a-zA-Z0-9_-]/g, "_");
      const pdfFilename = `${candClean}_Tailored_Resume.pdf`;
      await downloadPdfFromBackend(lastGeneratedResume, pdfFilename);
      showStatus(`📥 Downloaded PDF: <code>${pdfFilename}</code> to your Downloads folder!`, "success");
    });
  }

  // 4b. Download Resume (.doc / Word)
  if (downloadDocBtn) {
    downloadDocBtn.addEventListener("click", () => {
      if (!lastGeneratedResume) return;
      const rawName = fullNameInput.value.trim() || lastGeneratedResume.fullName || "Tailored";
      const candClean = rawName.replace(/[^a-zA-Z0-9_-]/g, "_");
      const docFilename = `${candClean}_Tailored_Resume.doc`;
      const docHtml = buildAtsHtml(lastGeneratedResume);
      triggerFileDownload(docFilename, docHtml, "application/msword");
      showStatus(`📥 Downloaded: <code>${docFilename}</code> to your Downloads folder!`, "success");
    });
  }

  // 5. Copy Text to clipboard
  copyTextBtn.addEventListener("click", async () => {
    if (!lastGeneratedResume) return;
    const text = buildAtsPlainText(lastGeneratedResume);
    await navigator.clipboard.writeText(text);
    copyTextBtn.textContent = "✅ Copied to Clipboard!";
    setTimeout(() => { copyTextBtn.textContent = "📋 Copy Resume Text"; }, 2000);
  });

  // 6. Optional link to open web dashboard
  openAppBtn.addEventListener("click", () => {
    chrome.tabs.create({ url: FRONTEND_URL });
  });

  function showStatus(msg, type) {
    statusMsg.className = `status-${type}`;
    statusMsg.innerHTML = msg;
    statusMsg.style.display = "block";
  }
});
