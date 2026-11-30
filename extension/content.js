/**
 * Content extractor for Resume AI
 * Identifies the job board and extracts clean job title, company, and description.
 */
function extractJobPosting() {
  const host = window.location.hostname.toLowerCase();
  let title = "";
  let company = "";
  let description = "";

  // 1. LinkedIn
  if (host.includes("linkedin.com")) {
    title = document.querySelector(".job-details-jobs-unified-top-card__job-title, .jobs-unified-top-card__job-title, h1.t-24")?.innerText || "";
    company = document.querySelector(".job-details-jobs-unified-top-card__company-name, .jobs-unified-top-card__company-name, .jobs-unified-top-card__subtitle-primary-grouping a")?.innerText || "";
    description = document.querySelector(".jobs-description__content, #job-details, .jobs-box__html-content")?.innerText || "";
  }
  // 2. Indeed
  else if (host.includes("indeed.com")) {
    title = document.querySelector(".jobsearch-JobInfoHeader-title, h1[data-testid='jobsearch-JobInfoHeader-title']")?.innerText || "";
    company = document.querySelector("[data-company-name='true'], [data-testid='inlineHeader-companyName']")?.innerText || "";
    description = document.querySelector("#jobDescriptionText, .jobsearch-JobComponent-description")?.innerText || "";
  }
  // 3. Greenhouse
  else if (host.includes("greenhouse.io")) {
    title = document.querySelector(".app-title, h1.app-title")?.innerText || "";
    company = document.querySelector(".company-name")?.innerText || "";
    description = document.querySelector("#content, #main")?.innerText || "";
  }
  // 4. Lever
  else if (host.includes("lever.co")) {
    title = document.querySelector(".posting-headline h2")?.innerText || "";
    company = document.querySelector(".main-header-logo img")?.getAttribute("alt") || "";
    description = document.querySelector(".section-wrapper, .posting-page")?.innerText || "";
  }
  // 5. Workday
  else if (host.includes("myworkdayjobs.com") || host.includes("workday.com")) {
    title = document.querySelector("[data-automation-id='jobPostingHeader'], h2")?.innerText || "";
    company = document.querySelector("[data-automation-id='companyName']")?.innerText || "";
    description = document.querySelector("[data-automation-id='jobPostingDescription']")?.innerText || "";
  }
  // 6. Ashby
  else if (host.includes("ashbyhq.com")) {
    title = document.querySelector("h1")?.innerText || "";
    description = document.querySelector(".ashby-job-posting-description")?.innerText || "";
  }
  // 7. Wellfound (AngelList)
  else if (host.includes("wellfound.com")) {
    title = document.querySelector("h1")?.innerText || "";
    company = document.querySelector("h2")?.innerText || "";
    description = document.querySelector("[class*='styles_jobDescription']")?.innerText || "";
  }

  // Fallback if specific selectors didn't find the description:
  if (!description || description.trim().length < 50) {
    const selected = window.getSelection()?.toString().trim();
    if (selected && selected.length > 50) {
      description = selected;
    } else {
      const mainEl = document.querySelector("main, article, [role='main']");
      description = mainEl ? mainEl.innerText : document.body.innerText;
    }
  }

  if (!title) {
    title = document.title.split("-")[0].split("|")[0].trim();
  }

  return {
    title: (title || "").trim(),
    company: (company || "").trim(),
    description: (description || "").trim(),
    url: window.location.href
  };
}

// Make available for executeScript
extractJobPosting;
