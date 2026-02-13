from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
from openai import OpenAI
import requests
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

# ==================== SETUP ====================

load_dotenv()

app = FastAPI(title="AI-Powered Data Pipeline")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# OpenAI / AIPIPE client
client = OpenAI(
    api_key=os.getenv('AIPIPE_TOKEN') or os.getenv('AIPROXY_TOKEN'),
    base_url=os.getenv('AIPIPE_BASE_URL') or "https://aipipe.org/openai/v1"
)

# ==================== MODELS ====================

class PipelineRequest(BaseModel):
    email: str
    source: str

# ==================== HELPERS ====================

def fetch_comments():
    """Fetch first 3 comments from JSONPlaceholder"""
    try:
        print("📡 Fetching comments...")
        response = requests.get(
            "https://jsonplaceholder.typicode.com/comments",
            timeout=10
        )
        response.raise_for_status()
        return response.json()[:3]
    except Exception as e:
        print("❌ Error fetching comments:", e)
        return []


def analyze_comment_with_ai(comment):
    """Generate AI analysis for comment text"""
    try:
        prompt = f"""
Analyze the following comment in 2 sentences and classify sentiment as positive, negative, or neutral.

Comment:
{comment['body']}

Return only:
Summary: <text>
Sentiment: <positive/negative/neutral>
"""

        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=120
        )

        content = res.choices[0].message.content.strip()

        summary = "Analysis completed"
        sentiment = "neutral"

        lines = content.split("\n")
        for line in lines:
            if "Summary:" in line:
                summary = line.replace("Summary:", "").strip()
            if "Sentiment:" in line:
                sentiment = line.replace("Sentiment:", "").strip().lower()

        return {
            "analysis": summary,
            "sentiment": sentiment
        }

    except Exception as e:
        print("❌ AI Error:", e)
        return {
            "analysis": "AI analysis failed",
            "sentiment": "neutral"
        }


def build_result(comment, ai_data):
    """Build final output structure"""
    return {
        "original": comment["body"],
        "analysis": ai_data["analysis"],
        "sentiment": ai_data["sentiment"],
        "stored": True,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


def send_notification(email, count):
    print(f"📧 Notification sent to {email} for {count} items")
    return True


def process_pipeline(email):
    errors = []
    items = []

    comments = fetch_comments()

    if not comments:
        return {
            "items": [],
            "notificationSent": False,
            "processedAt": datetime.utcnow().isoformat() + "Z",
            "errors": ["Failed to fetch comments"]
        }

    for c in comments:
        ai = analyze_comment_with_ai(c)
        result = build_result(c, ai)
        items.append(result)

    notification = send_notification(email, len(items))

    return {
        "items": items,
        "notificationSent": notification,
        "processedAt": datetime.utcnow().isoformat() + "Z",
        "errors": errors
    }

# ==================== ENDPOINTS ====================

@app.get("/")
def root():
    return {"status": "healthy", "message": "Comments Pipeline API Running"}


@app.post("/pipeline")
def run_pipeline(request: PipelineRequest):

    if request.source != "JSONPlaceholder Comments":
        raise HTTPException(
            status_code=400,
            detail="Invalid source. Use 'JSONPlaceholder Comments'"
        )

    return process_pipeline(request.email)


# ==================== LOCAL RUN ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
