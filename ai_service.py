import os
import json

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()

_client = None

def get_openai_client():
    global _client
    if _client is not None:
        return _client

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if api_key:
        try:
            from openai import OpenAI
            _client = OpenAI(api_key=api_key)
            return _client
        except Exception as e:
            print(f"[OpenAI] Initialization error: {e}")
            return None
    return None

def is_chatgpt_enabled():
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    return bool(api_key and get_openai_client())

# ----------------- 1. Career Assistant Chatbot -----------------

def ask_career_assistant(message, history=None):
    if not message or not message.strip():
        return "Please ask a question regarding your career, resume, or interview preparation."

    history = history or []
    client = get_openai_client()

    system_prompt = (
        "You are CareerAI Coach, an expert AI career mentor and interview coach. "
        "Your goal is to guide students and job seekers with clear, actionable, and encouraging advice. "
        "Provide professional tips on resumes, portfolio building, technical interviews (HR, Tech, System Design), "
        "communication skills, salary negotiation, and career transitions. "
        "Keep responses structured, concise, and easy to read using markdown bullet points when helpful."
    )

    if client:
        try:
            messages = [{"role": "system", "content": system_prompt}]
            for item in history[-6:]:
                role = item.get("role", "user")
                content = item.get("content", "")
                if role in ["user", "assistant"] and content:
                    messages.append({"role": role, "content": content})

            messages.append({"role": "user", "content": message})

            response = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                temperature=0.7,
                max_tokens=600
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"[OpenAI Chat error]: {e}")

    msg_lower = message.lower()
    if "resume" in msg_lower:
        return (
            "**CareerAI Coach Tip on Resumes:**\n\n"
            "• Use the **STAR method** (Situation, Task, Action, Result) for bullet points.\n"
            "• Quantify your achievements (e.g. *'Improved query speed by 35%'*).\n"
            "• Match keywords from the job description to pass Applicant Tracking Systems (ATS).\n"
            "• Try uploading your resume to our **Resume Analyzer** tab to check your keyword match score!\n\n"
            "*(💡 To unlock live ChatGPT answers, add your `OPENAI_API_KEY` to your environment variables).* "
        )
    elif "interview" in msg_lower:
        return (
            "**CareerAI Coach Tip on Interviews:**\n\n"
            "• For **HR questions**, practice your 60-second *'Tell me about yourself'* elevator pitch.\n"
            "• For **Technical questions**, always clarify edge cases and explain your reasoning out loud.\n"
            "• Visit the **Mock Interview** section in the sidebar to practice with timed prompts!\n\n"
            "*(💡 To unlock live ChatGPT answers, add your `OPENAI_API_KEY` to your environment variables).* "
        )
    else:
        return (
            f"Hello! I am your **CareerAI Coach**.\n\n"
            f"You asked: *\"{message}\"*\n\n"
            f"Here are key steps to succeed in your career:\n"
            f"1. **Continuous Learning:** Build 2-3 solid end-to-end projects demonstrating your core skills.\n"
            f"2. **Mock Practice:** Practice answering common behavioral and technical questions.\n"
            f"3. **Networking:** Connect with professionals on LinkedIn and contribute to open-source.\n\n"
            f"*(💡 Notice: To connect live ChatGPT responses, set your `OPENAI_API_KEY` in your `.env` or Vercel environment variables).* "
        )

# ----------------- 2. AI Interview Question Generator -----------------

def generate_interview_questions(category="Technical", difficulty="Beginner", count=5):
    client = get_openai_client()

    if client:
        try:
            prompt = (
                f"Generate exactly {count} realistic, modern {difficulty}-level {category} interview questions "
                f"for a software/tech role. Return ONLY a valid JSON array of strings, without code fences or formatting. "
                f"Example: [\"Question 1\", \"Question 2\"]"
            )
            response = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8,
                max_tokens=400
            )
            content = response.choices[0].message.content.strip()
            if content.startswith("```"):
                content = content.strip("`")
                if content.startswith("json"):
                    content = content[4:].strip()
            questions = json.loads(content)
            if isinstance(questions, list) and len(questions) > 0:
                return questions[:count]
        except Exception as e:
            print(f"[OpenAI Question Gen error]: {e}")

    defaults = {
        "HR": [
            "Tell me about a challenging project and how you handled obstacles.",
            "Where do you see your career heading in the next 3 to 5 years?",
            "How do you prioritize deadlines when juggling multiple responsibilities?",
            "Describe a time you received constructive criticism and adapted.",
            "Why are you interested in joining our team specifically?"
        ],
        "Technical": [
            "Explain the difference between SQL and NoSQL databases with use cases.",
            "What is REST architecture and what are the primary HTTP methods?",
            "How do you handle error logging and exception monitoring in production?",
            "Explain how indexing works in databases and when it should be used.",
            "Describe a time you optimized a slow query or slow application endpoint."
        ],
        "Communication": [
            "How would you explain a complex technical bug to a non-technical stakeholder?",
            "Describe how you handle conflicting opinions in team code reviews.",
            "How do you ensure clear handoffs when collaborating asynchronously?",
            "Tell me about a time you had to deliver difficult feedback to a peer.",
            "How do you advocate for your ideas while staying open to compromise?"
        ]
    }
    return defaults.get(category, defaults["Technical"])[:count]

# ----------------- 3. AI Interview Answer Evaluation -----------------

def evaluate_interview_answer(question, answer, category="Technical", difficulty="Beginner"):
    client = get_openai_client()

    if client and answer and len(answer.strip()) > 10:
        try:
            prompt = (
                f"Evaluate this candidate's interview response.\n\n"
                f"Category: {category}\n"
                f"Difficulty: {difficulty}\n"
                f"Question: {question}\n"
                f"Candidate Answer: {answer}\n\n"
                f"Return a JSON object with:\n"
                f"- score (integer from 0 to 100)\n"
                f"- strengths (short string)\n"
                f"- improvements (short string with actionable suggestions)\n"
                f"- sample_answer (a high-quality 2-3 sentence model answer)\n"
                f"Return ONLY valid JSON."
            )
            response = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5,
                max_tokens=400
            )
            content = response.choices[0].message.content.strip()
            if content.startswith("```"):
                content = content.strip("`")
                if content.startswith("json"):
                    content = content[4:].strip()
            data = json.loads(content)
            return {
                "score": int(data.get("score", 70)),
                "strengths": data.get("strengths", "Good clear communication."),
                "improvements": data.get("improvements", "Include more quantitative results."),
                "sample_answer": data.get("sample_answer", "")
            }
        except Exception as e:
            print(f"[OpenAI Evaluation error]: {e}")

    words = len(answer.strip().split())
    score = min(100, max(20, words * 2))
    return {
        "score": score,
        "strengths": "Answer submitted and length evaluated.",
        "improvements": "Structure with the STAR method (Situation, Task, Action, Result).",
        "sample_answer": "Focus on the problem you faced, your specific action, and the outcome achieved."
    }
