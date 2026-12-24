import os
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from flask_cors import CORS
from models import init_db, get_db_session
from crud import query_jobs
from store import fetch_and_store_jobs
import traceback

load_dotenv()
app = Flask(__name__)
# Allow cross-origin requests from the frontend dev server during development
CORS(app)
init_db()

@app.route("/")
def home():
    return {"message": "Backend is running!"}

@app.route("/api/jobs", methods=["GET"])
def get_jobs():
    skill = request.args.get("skill")
    q = request.args.get("q")
    location = request.args.get("location")
    page = request.args.get("page", 0, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    offset = page * per_page

    db = get_db_session()
    jobs = query_jobs(db, limit=per_page, offset=offset, skill=skill, q=q, location=location)
    db.close()

    result = []
    for j in jobs:
        result.append({
            "title": j.title,
            "company": j.company,
            "location": j.location,
            "date_posted": j.date_posted.isoformat() if j.date_posted else None,
            "description": j.description[:500] if j.description else "",
            "url": j.url,
            "tags": j.tags.split(",") if j.tags else [],
            "source": j.source,
            "is_mock": j.source == "mock"
        })
    return jsonify(result)

@app.route("/api/scrape", methods=["POST"])
def scrape_jobs():
    body = request.get_json(silent=True) or {}
    query = body.get("query", "Software Engineer")
    location = body.get("location", "New York, NY")
    results_wanted = int(body.get("results_wanted", 50))
    hours_old = body.get("hours_old")  # leave out to include every open job

    db = get_db_session()
    try:
        summary = fetch_and_store_jobs(db, query=query, location=location, results_wanted=results_wanted, hours_old=hours_old)
        db.close()
        return jsonify({"status": "ok", "query": query, "location": location, **summary})
    except Exception as e:
        # Log traceback to console for debugging in the terminal where Flask is running
        traceback.print_exc()
        db.close()
        return jsonify({"status": "error", "error": str(e)}), 500

if __name__ == "__main__":
    # Port 5001 because macOS uses 5000 for AirPlay. Only this computer can
    # connect: debug mode lets anyone who can reach the page run code.
    app.run(host="127.0.0.1", port=5001, debug=True)
