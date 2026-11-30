import json
from flask import Blueprint, request, jsonify, Response  # type: ignore
from psycopg2.extras import Json  # type: ignore
from db import query
from chains.builder_chain import bullet_chain, summary_chain, generate_from_jd_chain, parse_chain, parse_resume_adaptively
from utils.pdf_utils import extract_text_from_pdf
from utils.pdf_generator import generate_ats_pdf

resumes_bp = Blueprint("resumes", __name__, url_prefix="/api/resumes")

def format_row(row):
    """Format row for JSON response, converting datetime to ISO string."""
    if not row:
        return None
    d = dict(row)
    if hasattr(d.get("created_at"), "isoformat"):
        d["created_at"] = d["created_at"].isoformat()
    if hasattr(d.get("updated_at"), "isoformat"):
        d["updated_at"] = d["updated_at"].isoformat()
    return d

# List saved resumes
@resumes_bp.route("", methods=["GET"])
@resumes_bp.route("/", methods=["GET"])
def list_resumes():
    rows = query(
        "SELECT id, title, updated_at FROM resumes ORDER BY updated_at DESC",
        fetch_all=True
    )
    return jsonify([format_row(r) for r in (rows or [])])

# Get one resume
@resumes_bp.route("/<int:resume_id>", methods=["GET"])
def get_resume(resume_id):
    row = query(
        "SELECT * FROM resumes WHERE id = %s",
        [resume_id],
        fetch_one=True
    )
    if not row:
        return jsonify({"error": "Not found"}), 404
    return jsonify(format_row(row))

# Create resume
@resumes_bp.route("", methods=["POST"])
@resumes_bp.route("/", methods=["POST"])
def create_resume():
    body = request.get_json(silent=True) or {}
    title = body.get("title", "My Resume")
    data = body.get("data")
    if not data:
        return jsonify({"error": "data is required"}), 400

    row = query(
        "INSERT INTO resumes (title, data) VALUES (%s, %s) RETURNING *",
        [title, Json(data)],
        fetch_one=True,
        commit=True
    )
    return jsonify(format_row(row)), 201

# Update resume
@resumes_bp.route("/<int:resume_id>", methods=["PUT"])
def update_resume(resume_id):
    body = request.get_json(silent=True) or {}
    title = body.get("title")
    data = body.get("data")
    
    row = query(
        """UPDATE resumes SET 
             title = COALESCE(%s, title), 
             data = COALESCE(%s, data), 
             updated_at = NOW()
           WHERE id = %s RETURNING *""",
        [title, Json(data) if data is not None else None, resume_id],
        fetch_one=True,
        commit=True
    )
    if not row:
        return jsonify({"error": "Not found"}), 404
    return jsonify(format_row(row))

# Delete resume
@resumes_bp.route("/<int:resume_id>", methods=["DELETE"])
def delete_resume(resume_id):
    query("DELETE FROM resumes WHERE id = %s", [resume_id], commit=True)
    return "", 204

# Upload and directly save an existing PDF resume as a base resume
@resumes_bp.route("/upload", methods=["POST", "OPTIONS"])
@resumes_bp.route("/upload/", methods=["POST", "OPTIONS"])
def upload_base_resume():
    if request.method == "OPTIONS":
        return "", 204
    if "resume" not in request.files:
        return jsonify({"error": "Attach a PDF as 'resume'"}), 400
    file = request.files["resume"]
    filename = getattr(file, "filename", None) or "Base Resume"
    if not filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported"}), 400
        
    text = ""
    raw_bytes = b""
    try:
        try:
            file.seek(0)
        except Exception:
            pass
        raw_bytes = file.read()
        if not raw_bytes or len(raw_bytes) < 20:
            return jsonify({"error": "The uploaded PDF file is empty."}), 400
        text = extract_text_from_pdf(raw_bytes)
    except Exception as e:
        print(f"[Upload] PDF text extraction notice: {e}, falling back to adaptive parsing")
        
    # Adaptively parse with text parser or multimodal vision fallback
    result = parse_resume_adaptively(raw_bytes=raw_bytes, text=text)
    
    clean_title = filename.rsplit(".", 1)[0].strip() or "My Base Resume"
    if not result.get("fullName") and clean_title:
        result["fullName"] = clean_title

    row = None
    try:
        row = query(
            "INSERT INTO resumes (title, data) VALUES (%s, %s) RETURNING id, title, updated_at",
            [clean_title, Json(result)],
            fetch_one=True,
            commit=True
        )
    except Exception as db_err:
        print(f"[Upload] Database notice: {db_err}")

    res_id = 1
    res_title = clean_title
    if isinstance(row, dict):
        res_id = row.get("id", 1)
        res_title = row.get("title", clean_title)

    return jsonify({
        "id": res_id,
        "title": res_title,
        "data": result,
        "message": "Resume uploaded and parsed successfully"
    }), 201

# ---- AI helpers used by the builder form ----
@resumes_bp.route("/ai/bullet", methods=["POST"])
def ai_bullet():
    body = request.get_json(silent=True) or {}
    bullet = body.get("bullet")
    if not bullet:
        return jsonify({"error": "bullet is required"}), 400
        
    role = body.get("role", "")
    target_role = body.get("targetRole", "")
    improved = bullet_chain.invoke({
        "role": role,
        "targetRole": target_role,
        "bullet": bullet
    })
    return jsonify({"improved": improved.strip()})

@resumes_bp.route("/ai/summary", methods=["POST"])
def ai_summary():
    body = request.get_json(silent=True) or {}
    target_role = body.get("targetRole", "")
    skills = body.get("skills") or []
    experience = body.get("experience") or []
    
    exp_lines = []
    for e in experience:
        title = e.get("title", "")
        company = e.get("company", "")
        start = e.get("start", "")
        end = e.get("end", "")
        bullets = "; ".join(e.get("bullets") or [])
        exp_lines.append(f"{title} at {company} ({start}-{end}): {bullets}")
    exp_text = "\n".join(exp_lines)
    
    summary = summary_chain.invoke({
        "targetRole": target_role,
        "skills": ", ".join(skills),
        "experience": exp_text
    })
    return jsonify({"summary": summary.strip()})

@resumes_bp.route("/ai/from-jd", methods=["POST", "OPTIONS"])
@resumes_bp.route("/ai/from-jd/", methods=["POST", "OPTIONS"])
def ai_from_jd():
    if request.method == "OPTIONS":
        return "", 204
    body = request.get_json(silent=True) or {}
    job_description = body.get("jobDescription", "").strip()
    if not job_description:
        return jsonify({"error": "Job description is required"}), 400
        
    user_notes = body.get("userNotes", "")
    full_name = body.get("fullName", "") or "Your Name"
    target_title = body.get("targetTitle", "")
    page_count = int(body.get("pageCount", 1))
    save = bool(body.get("save", False))
    
    base_resume = body.get("baseResume")
    base_resume_id = body.get("baseResumeId")
    if base_resume_id and not base_resume:
        try:
            base_row = query("SELECT data FROM resumes WHERE id = %s", [base_resume_id], fetch_one=True)
            if base_row and base_row.get("data"):
                base_resume = base_row["data"]
        except Exception as e:
            print(f"[ai_from_jd] Note: could not load base resume {base_resume_id}: {e}")

    resume_data = generate_from_jd_chain.invoke({
        "jobDescription": job_description,
        "userNotes": user_notes,
        "fullName": full_name,
        "targetTitle": target_title,
        "pageCount": page_count,
        "baseResume": base_resume
    })
    
    result = resume_data.model_dump() if hasattr(resume_data, "model_dump") else dict(resume_data)
    
    if save:
        resume_title = body.get("title") or f"{target_title or 'Tailored'} Resume"
        try:
            row = query(
                "INSERT INTO resumes (title, data) VALUES (%s, %s) RETURNING id, updated_at",
                [resume_title, Json(result)],
                fetch_one=True,
                commit=True
            )
            if row:
                result["id"] = row["id"]
                result["savedTitle"] = resume_title
        except Exception as e:
            print(f"[ai_from_jd] Optional database save notice: {e}")
            
    return jsonify(result)

# Export structured resume directly as an ATS-compliant PDF
@resumes_bp.route("/export-pdf", methods=["POST", "OPTIONS"])
@resumes_bp.route("/export-pdf/", methods=["POST", "OPTIONS"])
def export_pdf():
    if request.method == "OPTIONS":
        return "", 204
    body = request.get_json(silent=True) or {}
    resume_data = body.get("resume")
    resume_id = body.get("resumeId")
    
    if not resume_data and resume_id:
        row = query("SELECT data FROM resumes WHERE id = %s", [resume_id], fetch_one=True)
        if row and row.get("data"):
            resume_data = row["data"]
            
    if not resume_data or not isinstance(resume_data, dict):
        return jsonify({"error": "No resume data provided to export"}), 400
        
    try:
        pdf_bytes = generate_ats_pdf(resume_data)
        cand_name = str(resume_data.get("fullName") or "Tailored").replace(" ", "_")
        filename = body.get("filename") or f"{cand_name}_Resume.pdf"
        
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Type": "application/pdf"
            }
        )
    except Exception as e:
        return jsonify({"error": f"Failed to generate PDF: {str(e)}"}), 500

@resumes_bp.route("/<int:resume_id>/pdf", methods=["GET"])
def download_resume_pdf(resume_id):
    row = query("SELECT title, data FROM resumes WHERE id = %s", [resume_id], fetch_one=True)
    if not row or not row.get("data"):
        return jsonify({"error": "Resume not found"}), 404
        
    try:
        resume_data = row["data"]
        pdf_bytes = generate_ats_pdf(resume_data)
        cand_name = str(resume_data.get("fullName") or row.get("title") or "Resume").replace(" ", "_")
        filename = f"{cand_name}.pdf"
        
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Type": "application/pdf"
            }
        )
    except Exception as e:
        return jsonify({"error": f"Failed to generate PDF: {str(e)}"}), 500
