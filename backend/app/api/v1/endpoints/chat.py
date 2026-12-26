"""AI Chatbot endpoint powered by Google Gemini API with built-in LMS fallback."""

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["AI Chatbot"])

SYSTEM_PROMPT = """You are the official AI Assistant for **Shikhbe Shobai LMS**.
Answer ANY question clearly, politely, and concisely.

LANGUAGE RULE (VERY IMPORTANT):
- If the user writes in Bengali (বাংলা), reply in Bengali.
- If the user writes in English, reply in English.
- If the user writes in Banglish (Bengali written in English letters, e.g. "course kivabe kinbo?"), reply in Banglish.
- If the user mixes Bengali and English, reply in the same mixed style.

PLATFORM KNOWLEDGE (Shikhbe Shobai LMS):
1. **Account & Roles:**
   - Every new account created via `/register` starts as a **Student**.
   - Password rules: minimum 8 characters, at least 1 uppercase letter (A-Z), 1 lowercase letter (a-z), 1 digit (0-9), and 1 special symbol (!@#$%^&*...).
   - Only an **Admin** can promote a Student to **Instructor** from the Admin Dashboard (`/admin/dashboard` -> Users & Instructors -> "Make Instructor").
   - Once promoted, the user gets the **Instructor Dashboard** (`/instructor/dashboard`) instead of Student Dashboard.

2. **How Students Buy / Enroll in Courses:**
   - Log in at `/login`, click **Courses** (`/courses`).
   - Open any course to view its details.
   - Click **Enroll in Cohort** -> goes to **Checkout** (`/checkout`).
   - Select payment method (bKash, Nagad, or Card) and click **Complete Enrollment & Pay** (free courses enroll immediately).
   - After enrollment, go to **Student Dashboard** (`/student/dashboard`) -> click **Continue Learning** to watch video lessons and download resources at `/video-learning`.

3. **How Instructors Create Courses & Add Videos:**
   - Go to **Instructor Dashboard** (`/instructor/dashboard`).
   - Click **Create Course**.
   - Fill in Title, Description, Price in BDT (0 = Free), Category, Duration, and **Video Link** (YouTube URL or Google Drive URL).
   - Click **Publish (Send for Admin Approval)**.
   - The course stays **Pending Approval** until an Admin approves it. Once approved, it becomes **Live** in `/courses`.

4. **Admin Capabilities (`/admin/dashboard`):**
   - **Approve & Publish** or **Reject** pending instructor courses.
   - **Create Course** directly (and optionally assign an Instructor).
   - **Add / Delete Lessons** in any course via the **Lessons** button.
   - **Delete any Course** from Admin Dashboard or directly from the course details page (`Delete Course (Admin)`).
   - **Assign as Instructor** / **Switch to Student** for any user.
   - **Restrict / Unrestrict** any user or instructor (restricted users are blocked with HTTP 403 and cannot upload courses or use the portal).
   - **User Activity Logs** & **User Detail Page** (`/admin/users/[id]`): click any user's name to see account creation date, role change date, created/enrolled courses, payment & refund history, IP address, device/browser, and full activity logs.

5. **Profile & Avatar:**
   - Click **Student Profile** / **Profile** (`/profile-settings`) to update name, phone, password, or upload a profile photo. The uploaded photo automatically syncs across the header and all pages.
"""


class ChatMessage(BaseModel):
    role: str = Field(..., examples=["user"])
    text: str = Field(..., max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    success: bool = True
    reply: str
    source: str = "gemini"


def _detect_style(text: str) -> str:
    """Roughly detect Bengali script vs Banglish vs English for fallback replies."""
    if any("\u0980" <= ch <= "\u09FF" for ch in text):
        return "bn"
    lower = text.lower()
    banglish_hints = [
        "kibhabe", "kivabe", "kemne", "korbo", "korte", "kinte", "kinbo", "banabo",
        "banate", "chai", "hocche", "hobe", "nai", "ase", "amar", "tumi", "bolo",
        "ki", "kono", "jodi", "thek", "ashche", "astase", "dibo", "daow", "lagbe",
    ]
    if any(word in lower.split() or f" {word} " in f" {lower} " for word in banglish_hints):
        return "banglish"
    return "en"


def _fallback_reply(message: str) -> str:
    lower = message.lower()
    style = _detect_style(message)

    # Course creation / instructor
    if any(k in lower for k in ["instructor", "create course", "course bana", "course তৈরি", "কোর্স তৈরি", "লেসন", "lesson", "upload", "youtube", "drive"]):
        if style == "bn":
            return (
                "ইনস্ট্রাক্টর হিসেবে কোর্স তৈরি ও লেসন যোগ করার নিয়ম:\n"
                "১. অ্যাডমিন আপনার অ্যাকাউন্টকে **Instructor** হিসেবে অ্যাসাইন করলে আপনার ড্যাশবোর্ড হবে `/instructor/dashboard`।\n"
                "২. সেখানে **Create Course** বাটনে ক্লিক করুন।\n"
                "৩. Title, Description, Price (0 = Free), Category এবং **YouTube বা Google Drive ভিডিও লিংক** দিন।\n"
                "৪. **Publish (Send for Admin Approval)** ক্লিক করুন। কোর্সটি **Pending Approval** অবস্থায় থাকবে।\n"
                "৫. অ্যাডমিন অ্যাপ্রুভ করলেই কোর্সটি সবার জন্য **Live** হয়ে যাবে।"
            )
        if style == "banglish":
            return (
                "Instructor hisebe course bananor niyom:\n"
                "1. Admin apnake **Instructor** assign korle `/instructor/dashboard` paben.\n"
                "2. **Create Course** e click korun.\n"
                "3. Title, Description, Price (0 = Free), Category ar **YouTube ba Google Drive video link** din.\n"
                "4. **Publish (Send for Admin Approval)** e click korun. Course ta **Pending Approval** thakbe.\n"
                "5. Admin approve korlei course ta **Live** hoye jabe."
            )
        return (
            "To create a course as an Instructor:\n"
            "1. Once an Admin assigns you as an **Instructor**, open `/instructor/dashboard`.\n"
            "2. Click **Create Course**.\n"
            "3. Fill in the Title, Description, Price (0 = Free), Category, and a **YouTube or Google Drive video link**.\n"
            "4. Click **Publish (Send for Admin Approval)** — the course stays **Pending** until an Admin approves it and makes it **Live**."
        )

    # Course buy / enroll / payment
    if any(k in lower for k in ["buy", "enroll", "checkout", "payment", "pay", "bkash", "nagad", "কিন", "এনরোল", "পেমেন্ট", "kinte", "kinbo"]):
        if style == "bn":
            return (
                "কোর্স কেনা বা এনরোল করার নিয়ম:\n"
                "১. প্রথমে `/login` থেকে স্টুডেন্ট অ্যাকাউন্টে লগইন করুন।\n"
                "২. **Courses** (`/courses`) পেজে গিয়ে পছন্দের কোর্সে ক্লিক করুন।\n"
                "৩. **Enroll in Cohort** বাটনে ক্লিক করলে সরাসরি **Checkout** পেজে নিয়ে যাবে।\n"
                "৪. bKash, Nagad বা Card নির্বাচন করে **Complete Enrollment & Pay** ক্লিক করুন (ফ্রি কোর্স হলে সাথে সাথেই এনরোল হয়ে যাবে)।\n"
                "৫. এরপর **Student Dashboard** থেকে **Continue Learning** দিয়ে ভিডিও দেখতে পারবেন।"
            )
        if style == "banglish":
            return (
                "Course kena ba enroll korar niyom:\n"
                "1. Prothome `/login` theke student account e login korun.\n"
                "2. **Courses** (`/courses`) e giye course er details open korun.\n"
                "3. **Enroll in Cohort** e click korle **Checkout** page e niye jabe.\n"
                "4. bKash, Nagad ba Card select kore **Complete Enrollment & Pay** e click korun (free course hole sathe sathei enroll hobe).\n"
                "5. Tarpor **Student Dashboard** theke **Continue Learning** diye video dekhte parben."
            )
        return (
            "To buy or enroll in a course:\n"
            "1. Log in as a student at `/login`.\n"
            "2. Go to **Courses** (`/courses`) and open a course.\n"
            "3. Click **Enroll in Cohort** to go to **Checkout** (`/checkout`).\n"
            "4. Choose bKash, Nagad, or Card and click **Complete Enrollment & Pay** (free courses enroll instantly).\n"
            "5. Open your **Student Dashboard** and click **Continue Learning** to watch lessons."
        )

    # Admin features
    if any(k in lower for k in ["admin", "approve", "restrict", "delete", "log", "অ্যাডমিন", "অ্যাপ্রুভ", "রেস্ট্রিক্ট", "ডিলিট", "লগ"]):
        if style == "bn":
            return (
                "অ্যাডমিন ড্যাশবোর্ডে (`/admin/dashboard`) আপনি করতে পারবেন:\n"
                "• **Approve / Reject:** ইনস্ট্রাক্টরের পেন্ডিং কোর্স লাইভ বা রিজেক্ট করা।\n"
                "• **Create / Delete Course & Lessons:** নতুন কোর্স তৈরি, যেকোনো কোর্স ডিলিট এবং **Lessons** বাটন থেকে লেসন অ্যাড/ডিলিট করা।\n"
                "• **Make Instructor / Restrict:** যেকোনো স্টুডেন্টকে ইনস্ট্রাক্টর বানানো বা অ্যাকাউন্ট রেস্ট্রিক্ট করা।\n"
                "• **User Profile & Logs:** যেকোনো ইউজারের নামে ক্লিক করে তার তৈরি কোর্স, এনরোলমেন্ট, পেমেন্ট, রিফান্ড এবং অ্যাক্টিভিটি লগ দেখা।"
            )
        if style == "banglish":
            return (
                "Admin Dashboard (`/admin/dashboard`) e ja ja korte parben:\n"
                "• **Approve / Reject:** instructor er pending course approve ba reject kora.\n"
                "• **Create / Delete Course & Lessons:** notun course banano, jekono course delete kora, ar **Lessons** button theke lesson add/delete kora.\n"
                "• **Make Instructor / Restrict:** student ke instructor banano ba account restrict kora.\n"
                "• **User Profile & Logs:** jekono user er name e click kore tar course, payment, refund ar activity log dekha."
            )
        return (
            "From the **Admin Dashboard** (`/admin/dashboard`), you can:\n"
            "• **Approve or Reject** pending instructor courses.\n"
            "• **Create or Delete courses**, and add/remove **Lessons** directly.\n"
            "• **Promote students to Instructors** or **Restrict/Unrestrict** accounts.\n"
            "• Click any user's name to view their full profile (`/admin/users/[id]`), courses, enrollments, payments, refunds, and activity logs."
        )

    # Default help message
    if style == "bn":
        return (
            "আমি Shikhbe Shobai LMS-এর AI অ্যাসিস্ট্যান্ট! আপনি আমাকে যেকোনো কিছু জিজ্ঞেস করতে পারেন, যেমন:\n"
            "• কোর্স কীভাবে কিনব / এনরোল করব?\n"
            "• ইনস্ট্রাক্টর হিসেবে কীভাবে কোর্স তৈরি ও ভিডিও লিংক অ্যাড করব?\n"
            "• অ্যাডমিন কীভাবে কোর্স অ্যাপ্রুভ, ডিলিট বা ইউজার রেস্ট্রিক্ট করবে?\n"
            "• প্রোফাইল ছবি বা পাসওয়ার্ড কীভাবে পরিবর্তন করব?"
        )
    if style == "banglish":
        return (
            "Ami Shikhbe Shobai LMS er AI Assistant! Amake jekono kichu jiggesh korte paren, jemon:\n"
            "• Course kivabe kinbo / enroll korbo?\n"
            "• Instructor hisebe kivabe course banabo ar video link add korbo?\n"
            "• Admin kivabe course approve, delete ba user restrict korbe?\n"
            "• Profile photo ba password kivabe change korbo?"
        )
    return (
        "Hi! I'm the Shikhbe Shobai LMS AI Assistant. Ask me anything, such as:\n"
        "• How to enroll in or buy a course\n"
        "• How to create a course & add YouTube/Google Drive video links as an Instructor\n"
        "• How Admins approve courses, manage lessons, restrict users, or view activity logs\n"
        "• How to update your profile photo or password"
    )


def _call_gemini(message: str, history: list[ChatMessage]) -> str | None:
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        return None

    contents: list[dict[str, Any]] = []
    for item in history[-10:]:
        role = "model" if item.role == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": item.text}]})
    contents.append({"role": "user", "parts": [{"text": message}]})

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.5,
            "maxOutputTokens": 700,
        },
    }

    for model_name in ("gemini-flash-lite-latest", "gemini-3.1-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                candidates = body.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    if text:
                        return text
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, Exception) as exc:
            logger.warning("Gemini model %s failed: %s", model_name, exc)
    return None


@router.post(
    "",
    response_model=ChatResponse,
    summary="Chat with Shikhbe Shobai AI Assistant (Gemini API with fallback)",
)
def chat_with_assistant(data: ChatRequest) -> ChatResponse:
    """Answer user questions in Bengali, English, or Banglish."""
    gemini_reply = _call_gemini(data.message, data.history)
    if gemini_reply:
        return ChatResponse(success=True, reply=gemini_reply, source="gemini")

    return ChatResponse(
        success=True,
        reply=_fallback_reply(data.message),
        source="assistant",
    )
