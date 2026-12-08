/**
 * Shikhbe Shobai LMS - Courses & Video Lessons Client + Video URL Helpers
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : "";

export const DEMO_COURSE_FALLBACK = {
  id: 1,
  title: "Full Stack Web Development with Next.js & FastAPI (Demo Course)",
  slug: "full-stack-web-development-with-nextjs-fastapi-demo-course",
  description:
    "A complete hands-on demo course featuring YouTube video lectures, direct MP4 video streaming, and structured modules added via Admin.",
  category: "Web & Software Dev",
  instructor_name: "Engr. Tanvir Hasan",
  level: "Intermediate",
  price: 4500,
  is_free: false,
  thumbnail_url: "/images/video-learn-screen.jpg",
  is_published: true,
  lessons: [
    {
      id: 101,
      course_id: 1,
      title: "1.1 Introduction to Modern Full Stack Architecture",
      module_title: "Module 1: Foundations & Setup",
      order_index: 1,
      duration_label: "14:20",
      video_type: "youtube",
      video_url: "https://www.youtube.com/watch?v=SqcY0GlETPk",
      description:
        "Overview of React, Next.js App Router, and FastAPI backend communication.",
    },
    {
      id: 102,
      course_id: 1,
      title: "1.2 Building Interactive UI Components with Next.js",
      module_title: "Module 1: Foundations & Setup",
      order_index: 2,
      duration_label: "18:45",
      video_type: "youtube",
      video_url: "https://www.youtube.com/watch?v=wm5gMKuwSYk",
      description:
        "Creating reusable layouts, client/server components, and Tailwind styling.",
    },
    {
      id: 103,
      course_id: 1,
      title: "2.1 FastAPI REST APIs & MySQL Database Design",
      module_title: "Module 2: Backend & Database",
      order_index: 3,
      duration_label: "21:10",
      video_type: "youtube",
      video_url: "https://www.youtube.com/watch?v=0sOvCWFmrtA",
      description:
        "Designing SQLModel tables, async sessions, and JWT authentication.",
    },
    {
      id: 104,
      course_id: 1,
      title: "2.2 Direct Video Lecture Stream (MP4 Demo)",
      module_title: "Module 2: Backend & Database",
      order_index: 4,
      duration_label: "09:56",
      video_type: "upload",
      video_url:
        "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
      description:
        "Demonstration of direct MP4 video playback inside the student learning player.",
    },
  ],
};

/**
 * Convert any YouTube watch, share, shorts, or embed URL to an embeddable URL.
 */
export function getYouTubeEmbedUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== "string") return "";
  const url = rawUrl.trim();
  if (!url) return "";

  // Already an embed URL
  const embedMatch = url.match(/youtube\.com\/embed\/([a-zA-Z0-9_-]{6,})/);
  if (embedMatch) {
    return `https://www.youtube.com/embed/${embedMatch[1]}?rel=0`;
  }

  // Standard watch?v=
  const watchMatch = url.match(/[?&]v=([a-zA-Z0-9_-]{6,})/);
  if (watchMatch) {
    return `https://www.youtube.com/embed/${watchMatch[1]}?rel=0`;
  }

  // Short youtu.be/<id>
  const shortMatch = url.match(/youtu\.be\/([a-zA-Z0-9_-]{6,})/);
  if (shortMatch) {
    return `https://www.youtube.com/embed/${shortMatch[1]}?rel=0`;
  }

  // Shorts youtube.com/shorts/<id>
  const shortsMatch = url.match(/youtube\.com\/shorts\/([a-zA-Z0-9_-]{6,})/);
  if (shortsMatch) {
    return `https://www.youtube.com/embed/${shortsMatch[1]}?rel=0`;
  }

  return "";
}

/**
 * Convert a Google Drive share URL to an embeddable /preview URL.
 */
export function getGoogleDriveEmbedUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== "string") return "";
  const url = rawUrl.trim();
  if (!url) return "";

  const fileMatch = url.match(/drive\.google\.com\/file\/d\/([a-zA-Z0-9_-]+)/);
  if (fileMatch) {
    return `https://drive.google.com/file/d/${fileMatch[1]}/preview`;
  }

  const openMatch = url.match(/drive\.google\.com\/(?:open|uc)\?[^#]*id=([a-zA-Z0-9_-]+)/);
  if (openMatch) {
    return `https://drive.google.com/file/d/${openMatch[1]}/preview`;
  }

  return "";
}

/**
 * Resolve video source type + URL into a playable player configuration.
 */
export function resolveVideoSource(videoType, videoUrl) {
  const url = (videoUrl || "").trim();
  if (!url) return { kind: "empty", src: "" };

  if (videoType === "youtube") {
    const embed = getYouTubeEmbedUrl(url);
    return embed ? { kind: "iframe", src: embed } : { kind: "invalid", src: "" };
  }

  if (videoType === "gdrive") {
    const embed = getGoogleDriveEmbedUrl(url);
    return embed ? { kind: "iframe", src: embed } : { kind: "invalid", src: "" };
  }

  if (videoType === "upload") {
    return { kind: "video", src: url };
  }

  return { kind: "invalid", src: "" };
}

export async function fetchCourses() {
  const url = `${API_BASE_URL}/api/v1/courses`;
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error("Failed to fetch courses");
    const body = await res.json();
    const list = Array.isArray(body.data) ? body.data : [];
    return list.length > 0 ? list : [DEMO_COURSE_FALLBACK];
  } catch {
    return [DEMO_COURSE_FALLBACK];
  }
}

export async function fetchCourseById(courseId) {
  const url = `${API_BASE_URL}/api/v1/courses/${courseId}`;
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error("Course not found");
    const body = await res.json();
    return body.data;
  } catch {
    if (String(courseId) === String(DEMO_COURSE_FALLBACK.id)) {
      return DEMO_COURSE_FALLBACK;
    }
    return null;
  }
}

export async function createCourseApi(payload) {
  const url = `${API_BASE_URL}/api/v1/courses`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = body.error && typeof body.error === "string" ? ` (${body.error})` : "";
    throw new Error((body.message || body.detail || "Failed to create course.") + detail);
  }
  return body.data;
}

export async function addLessonApi(courseId, payload) {
  const url = `${API_BASE_URL}/api/v1/courses/${courseId}/lessons`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = body.error && typeof body.error === "string" ? ` (${body.error})` : "";
    throw new Error((body.message || body.detail || "Failed to add lesson.") + detail);
  }
  return body.data;
}

export async function uploadLessonVideo(file) {
  const url = `${API_BASE_URL}/api/v1/courses/upload-video`;
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(url, {
    method: "POST",
    body: formData,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(body.message || body.detail || "Failed to upload video.");
  }
  return body.data;
}

export async function deleteCourseApi(courseId) {
  const url = `${API_BASE_URL}/api/v1/courses/${courseId}`;
  const res = await fetch(url, { method: "DELETE" });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(body.message || body.detail || "Failed to delete course.");
  }
  return true;
}

export async function deleteLessonApi(lessonId) {
  const url = `${API_BASE_URL}/api/v1/courses/lessons/${lessonId}`;
  const res = await fetch(url, { method: "DELETE" });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(body.message || body.detail || "Failed to delete lesson.");
  }
  return true;
}
