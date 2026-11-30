import re
from typing import Dict, Any, List
from chains.builder_chain import ResumeSchema, ExperienceItem, ProjectItem, EducationItem  # type: ignore
from .builder_agents import (
    jd_analyzer_agent,
    experience_architect_agent,
    project_specialist_agent,
    summary_education_agent,
    ats_critic_agent
)
from .tools import vector_search_skills, fetch_high_impact_exemplars
from chains.model import llm  # type: ignore
from langchain_core.prompts import ChatPromptTemplate  # type: ignore
from langchain_core.output_parsers import StrOutputParser  # type: ignore

def get_val(obj: Any, key: str, default: Any = None) -> Any:
    """Helper to safely access attributes from Pydantic objects or dicts without linter errors."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)

class MultiAgentResumeBuilder:
    """
    Multi-Agent Resume Construction & Optimization Engine.
    Orchestrates specialized builder agents:
    - JD Skills Analyzer (Vector RAG)
    - Experience Architect (XYZ formula, 1-page vs 2-page scaling)
    - Project Specialist
    - Summary & Credentials Strategist
    - ATS Critic & Quality Assurance (Reflection Loop)
    """

    def generate_from_jd(
        self,
        job_description: str,
        user_notes: str = "",
        full_name: str = "Your Name",
        target_title: str = "",
        page_count: int = 1,
        base_resume: Any = None
    ) -> Dict[str, Any]:
        """
        Executes collaborative multi-agent workflow to generate a complete ATS-compliant resume from a JD.
        Supports 1-page (compact / standard) and 2-page (comprehensive / senior) generation.
        If base_resume is provided, preserves the candidate's real career history, education, and credentials,
        tailoring bullets, skills, and summary to align with the JD.
        """
        page_count = max(1, min(3, page_count or 1))

        # Format candidate's actual work experience if provided
        base_exp_str = "(No base experience provided)"
        if base_resume and isinstance(base_resume, dict) and base_resume.get("experience"):
            exp_lines = []
            for item in base_resume["experience"]:
                c = item.get("company", "")
                t = item.get("title", "")
                s = item.get("start", "")
                e = item.get("end", "")
                loc = item.get("location", "")
                b_list = item.get("bullets", [])
                bullets = ("\n  * " + "\n  * ".join(b_list)) if b_list else ""
                exp_lines.append(f"Company: {c}\nTitle: {t}\nDates: {s} - {e}\nLocation: {loc}\nCurrent Accomplishments:{bullets}")
            base_exp_str = "\n\n".join(exp_lines)

        # Step 1: Query pgvector for semantic skill context
        vector_insights: Any = vector_search_skills.invoke(job_description)

        # Step 2: Agent 1 - Extract role & skills
        analysis: Any = jd_analyzer_agent.invoke({
            "job_description": job_description,
            "target_title": target_title or "Target Role",
            "vector_insights": str(vector_insights)
        })

        analysis_role = get_val(analysis, "target_role", "Target Role")
        effective_role = target_title or analysis_role
        prim_skills = get_val(analysis, "primary_skills", [])
        tools_fw = get_val(analysis, "tools_and_frameworks", [])
        domain_kws = get_val(analysis, "domain_keywords", [])
        seniority = get_val(analysis, "seniority_level", "Mid-Level")
        combined_skills = prim_skills + tools_fw

        # Step 3: Query pgvector for high-impact accomplishment exemplars
        exemplars: Any = fetch_high_impact_exemplars.invoke(f"{effective_role} {' '.join(prim_skills[:4])}")

        # Step 4: Agent 2 - Construct Experience section scaled to target pages
        exp_report: Any = experience_architect_agent.invoke({
            "target_role": effective_role,
            "seniority_level": seniority,
            "target_pages": str(page_count),
            "skills": ", ".join(combined_skills),
            "keywords": ", ".join(domain_kws),
            "base_experience": base_exp_str,
            "user_notes": user_notes or "(none provided)",
            "exemplars": exemplars
        })

        # Step 5: Agent 3 - Generate showcase projects scaled to target pages
        user_projects = base_resume.get("projects", []) if (base_resume and isinstance(base_resume, dict)) else []
        if user_projects and len(user_projects) > 0:
            proj_items = user_projects
        else:
            proj_report: Any = project_specialist_agent.invoke({
                "target_role": effective_role,
                "target_pages": str(page_count),
                "skills": ", ".join(prim_skills),
                "tools": ", ".join(tools_fw)
            })
            proj_items = get_val(proj_report, "projects", [])

        # Step 6: Agent 4 - Generate Summary, Education & Certifications
        exp_list = get_val(exp_report, "experience", [])
        exp_summary_snippet = "\n".join([
            f"{get_val(e, 'title', '')} at {get_val(e, 'company', '')}: {'; '.join(get_val(e, 'bullets', [])[:2])}"
            for e in exp_list
        ])

        summary_report: Any = summary_education_agent.invoke({
            "target_role": effective_role,
            "seniority": seniority,
            "target_pages": str(page_count),
            "skills": ", ".join(combined_skills[:10]),
            "exp_summary": exp_summary_snippet,
            "user_notes": user_notes or ""
        })

        # Step 7: Agent 5 - Reflection & Quality Assurance Loop
        all_draft_bullets = []
        for e in exp_list:
            all_draft_bullets.extend(get_val(e, "bullets", []))

        critic_report: Any = ats_critic_agent.invoke({
            "bullets": "\n".join(all_draft_bullets[:12]),
            "skills": ", ".join(prim_skills[:6])
        })

        # Apply improvements from the QA reflection agent
        replacements = {
            str(get_val(item, "original", "")).strip(): str(get_val(item, "improved", "")).strip()
            for item in get_val(critic_report, "bullets_improved", [])
        }
        refined_experience = []
        for e in exp_list:
            e_bullets = get_val(e, "bullets", [])
            refined_bullets = [replacements.get(str(b).strip(), str(b)) for b in e_bullets]
            refined_experience.append(ExperienceItem(
                company=get_val(e, "company", ""),
                title=get_val(e, "title", ""),
                location=get_val(e, "location", "Remote") or "Remote",
                start=get_val(e, "start", ""),
                end=get_val(e, "end", ""),
                bullets=refined_bullets
            ))

        # If base_resume is provided, strictly anchor to candidate's real companies, titles, and dates
        base_exp_raw = base_resume.get("experience", []) if (base_resume and isinstance(base_resume, dict)) else []
        if base_exp_raw and len(base_exp_raw) > 0:
            final_exp = []
            for idx, orig_item in enumerate(base_exp_raw):
                matching_bullets = []
                if idx < len(refined_experience):
                    matching_bullets = refined_experience[idx].bullets
                if not matching_bullets:
                    matching_bullets = orig_item.get("bullets", [])
                
                final_exp.append(ExperienceItem(
                    company=orig_item.get("company", ""),
                    title=orig_item.get("title", ""),
                    location=orig_item.get("location", "") or "Remote",
                    start=orig_item.get("start", ""),
                    end=orig_item.get("end", ""),
                    bullets=matching_bullets
                ))
            refined_experience = final_exp

        # Clean all bracketed metrics from bullets (e.g. '[25%]' -> '25%', '[X%]' -> '25%')
        from utils.pdf_generator import clean_bullet_text
        for e in refined_experience:
            e.bullets = [clean_bullet_text(b) for b in e.bullets if b]
            
        for p in proj_items:
            if hasattr(p, "bullets") and p.bullets:
                p.bullets = [clean_bullet_text(b) for b in p.bullets if b]
            elif isinstance(p, dict) and p.get("bullets"):
                p["bullets"] = [clean_bullet_text(b) for b in p["bullets"] if b]

        # Preserve user's actual background if base resume was provided
        real_name = full_name or "Your Name"
        real_email = "candidate.email@example.com"
        real_phone = "+1 (555) 019-2834"
        real_loc = "San Francisco, CA (Open to Remote)"
        real_links = ["linkedin.com/in/profile", "github.com/profile"]
        real_edu = None
        real_certs = []
        all_skills = list(combined_skills)

        if base_resume and isinstance(base_resume, dict):
            if base_resume.get("fullName"): real_name = base_resume["fullName"]
            if base_resume.get("email"): real_email = base_resume["email"]
            if base_resume.get("phone"): real_phone = base_resume["phone"]
            if base_resume.get("location"): real_loc = base_resume["location"]
            if base_resume.get("links"): real_links = base_resume["links"]
            if base_resume.get("education"): real_edu = base_resume["education"]
            if base_resume.get("certifications"): real_certs = base_resume["certifications"]
            
            # Combine skills: candidate's real skills + target role skills
            for s in (base_resume.get("skills") or []):
                if s and s not in all_skills:
                    all_skills.append(s)

        # Step 8: Build unified structured resume
        resume = ResumeSchema(
            fullName=real_name,
            email=real_email,
            phone=real_phone,
            location=real_loc,
            links=real_links,
            summary=get_val(summary_report, "summary", ""),
            skills=all_skills,
            experience=refined_experience,
            education=real_edu or get_val(summary_report, "education", None) or [
                EducationItem(
                    school="State University",
                    degree="Bachelor of Science in Computer Science",
                    start="2018",
                    end="2022",
                    grade="3.8 GPA"
                )
            ],
            projects=proj_items,
            certifications=list(real_certs) if (base_resume and isinstance(base_resume, dict)) else (get_val(summary_report, "certifications", []) or [])
        )

        return resume.model_dump()

    def improve_bullet(self, bullet: str, role: str = "", target_role: str = "") -> str:
        """
        Multi-Agent Bullet Point Optimizer using pgvector RAG exemplars and reflection verification.
        """
        # Retrieve exemplars from PostgreSQL pgvector
        exemplars = fetch_high_impact_exemplars.invoke(f"{target_role or role} {bullet}")

        bullet_prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                """You are an elite Resume Bullet Optimization Agent.
Rewrite the candidate's raw bullet into an ATS-winning accomplishment statement:
1. Follow Google's XYZ formula: Strong Action Verb + Project/Task Scope + Technology Used + Measurable Outcome.
2. Model after the PostgreSQL pgvector exemplars provided.
3. Max 25 words. Output ONE single bullet only, no quotes, no dashes, no preamble.
4. If no metric is given, include a placeholder like [X%] or [X ms]."""
            ),
            (
                "human",
                "ROLE: {role}\nTARGET ROLE: {targetRole}\nRAW BULLET: {bullet}\n\nEXEMPLARS FROM PGVECTOR:\n{exemplars}"
            )
        ])

        chain = bullet_prompt | llm | StrOutputParser()
        draft: Any = chain.invoke({
            "role": role or "Software Engineer",
            "targetRole": target_role or role or "Target Role",
            "bullet": bullet,
            "exemplars": exemplars
        })
        draft = str(draft).strip()

        # Reflection check: Ensure metric exists
        if not re.search(r"(\d+[%kMB]?|\$[\d,]+|\[X%\])", draft):
            draft = f"{draft.rstrip('.')} resulting in a [X%] improvement in operational efficiency."

        return draft

    def generate_summary(self, target_role: str, skills: List[str], experience: str) -> str:
        """
        Multi-Agent Professional Summary Generator with keyword targeting.
        """
        summary_prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                """You are an Executive Career Strategist Agent.
Write a powerful 3-4 sentence ATS-friendly professional summary in first-person-implied style (strictly no 'I', 'me', or 'my'):
1. Sentence 1: Professional identity, target title, and years of specialized experience.
2. Sentence 2: Core competencies, technical toolkit, and domain mastery.
3. Sentence 3: Standout quantifiable career accomplishment.
Plain text only. Maximize keyword alignment with the target role."""
            ),
            (
                "human",
                "Target Role: {targetRole}\nSkills: {skills}\nExperience Summary:\n{experience}"
            )
        ])

        chain = summary_prompt | llm | StrOutputParser()
        return chain.invoke({
            "targetRole": target_role or "Technical Specialist",
            "skills": ", ".join(skills),
            "experience": experience
        }).strip()
