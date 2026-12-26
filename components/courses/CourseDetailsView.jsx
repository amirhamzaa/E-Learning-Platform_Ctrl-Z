"use client";

import Link from "next/link";
import {
  ArrowLeft,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Clock,
  Loader2,
  Lock,
  Play,
  Trash2,
  User,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { LessonVideoPlayer } from "@/components/courses/LessonVideoPlayer";
import {
  deleteAdminCourse,
  fetchCourseDetails,
  fetchCourseEnrollmentStatus,
  getCurrentUser,
} from "@/lib/api";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { Footer } from "@/components/layout/Footer";

function detectVideoType(url) {
  if (!url || typeof url !== "string") return "youtube";
  const lower = url.toLowerCase();
  if (lower.includes("youtube.com") || lower.includes("youtu.be")) return "youtube";
  if (lower.includes("drive.google.com")) return "google_drive";
  return "direct";
}

export function CourseDetailsView() {
  const router = useRouter();
  const [currentUser, setCurrentUser] = useState(null);
  const [isEnrolled, setIsEnrolled] = useState(false);
  const [liveCourse, setLiveCourse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [openModules, setOpenModules] = useState([]);
  const [deleting, setDeleting] = useState(false);
  const [previewLesson, setPreviewLesson] = useState(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const user = getCurrentUser();
    setCurrentUser(user);

    const params = new URLSearchParams(window.location.search);
    const slug = params.get("slug");
    if (!slug) {
      setErrorMsg("No course selected.");
      setLoading(false);
      return;
    }

    fetchCourseDetails(slug)
      .then((data) => {
        if (!data) {
          setErrorMsg("Course not found.");
          return;
        }
        setLiveCourse(data);
        if (data.sections?.length > 0) {
          setOpenModules([data.sections[0].id]);
        }
        if (user && data.id) {
          fetchCourseEnrollmentStatus(data.id)
            .then((statusRes) => {
              if (statusRes && statusRes.is_enrolled) {
                setIsEnrolled(true);
              }
            })
            .catch(() => {});
        }
      })
      .catch((err) => {
        setErrorMsg(err.message || "Failed to load course details.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const handleEnrollClick = () => {
    if (!liveCourse) return;
    if (isEnrolled) {
      router.push(`/video-learning?course=${liveCourse.slug}`);
      return;
    }
    if (!currentUser) {
      router.push(`/login`);
      return;
    }
    router.push(`/checkout?course=${liveCourse.slug}&course_id=${liveCourse.id}`);
  };

  const handleAdminDelete = async () => {
    if (!liveCourse?.id) return;
    if (!window.confirm(`Delete "${liveCourse.title}" permanently?`)) return;
    setDeleting(true);
    try {
      await deleteAdminCourse(liveCourse.id);
      router.push("/courses");
    } catch (err) {
      alert(err.message || "Failed to delete course.");
      setDeleting(false);
    }
  };

  const toggleModule = (id) => {
    setOpenModules((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const instructor = liveCourse?.instructors?.[0] || null;
  const instructorAvatar =
    instructor?.avatar_path &&
    !instructor.avatar_path.includes("header-avatar.jpg")
      ? instructor.avatar_path
      : null;

  const sections = liveCourse?.sections || [];
  const priceValue = Number(liveCourse?.price_bdt || 0);
  const priceLabel =
    priceValue === 0 ? "Free" : `৳ ${priceValue.toLocaleString()}`;

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col">
      <SiteHeader activePath="courses" />

      <main className="w-full pt-20 flex-1">
        {loading ? (
          <div className="max-w-7xl mx-auto px-gutter-mobile sm:px-gutter py-20 flex flex-col items-center justify-center gap-3 text-on-surface-variant">
            <Loader2 className="w-7 h-7 animate-spin text-primary" />
            <p className="font-body-md text-body-md">Loading course details...</p>
          </div>
        ) : errorMsg || !liveCourse ? (
          <div className="max-w-7xl mx-auto px-gutter-mobile sm:px-gutter py-20 flex flex-col items-center justify-center gap-4 text-center">
            <p className="font-title-md text-title-md font-semibold text-on-surface">
              {errorMsg || "Course not found."}
            </p>
            <Link
              href="/courses"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Courses</span>
            </Link>
          </div>
        ) : (
          <>
            {/* Course Hero Header */}
            <section className="bg-surface-container-low border-b border-outline-variant/30">
              <div className="max-w-7xl mx-auto px-gutter-mobile sm:px-gutter py-space-xl">
                <nav
                  aria-label="Breadcrumb"
                  className="flex items-center gap-1.5 font-caption text-caption text-on-surface-variant mb-4"
                >
                  <Link href="/" className="hover:text-primary transition-colors">
                    Home
                  </Link>
                  <ChevronRight className="w-3.5 h-3.5 text-outline" />
                  <Link
                    href="/courses"
                    className="hover:text-primary transition-colors"
                  >
                    Courses
                  </Link>
                  <ChevronRight className="w-3.5 h-3.5 text-outline" />
                  <span className="text-on-surface font-medium truncate max-w-xs">
                    {liveCourse.title}
                  </span>
                </nav>

                {liveCourse.category_name && (
                  <span className="inline-block px-3 py-1 rounded-full bg-primary-container/10 text-primary font-label-sm text-label-sm font-semibold mb-3">
                    {liveCourse.category_name}
                  </span>
                )}

                <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-on-surface font-bold tracking-tight max-w-3xl">
                  {liveCourse.title}
                </h1>

                <div className="flex flex-wrap items-center gap-5 mt-4 text-on-surface-variant font-body-sm text-body-sm">
                  {liveCourse.duration_label && (
                    <span className="inline-flex items-center gap-1.5">
                      <Clock className="w-4 h-4 text-primary" aria-hidden="true" />
                      <span>{liveCourse.duration_label}</span>
                    </span>
                  )}

                  {instructor && (
                    <div className="inline-flex items-center gap-2">
                      {instructorAvatar ? (
                        <img
                          src={instructorAvatar}
                          alt={instructor.name || "Instructor"}
                          className="w-7 h-7 rounded-full object-cover shrink-0"
                        />
                      ) : (
                        <span className="w-7 h-7 rounded-full bg-surface-container flex items-center justify-center text-on-surface-variant shrink-0">
                          <User className="w-4 h-4" aria-hidden="true" />
                        </span>
                      )}
                      <span className="font-medium text-on-surface">
                        {instructor.name || "Instructor"}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* Main Content */}
            <section className="max-w-7xl mx-auto px-gutter-mobile sm:px-gutter py-space-xl">
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-xl items-start">
                {/* Left Column: Description & Modules */}
                <div className="lg:col-span-8 flex flex-col gap-space-lg">
                  {/* Course Description */}
                  <div className="rounded-2xl bg-surface-container-lowest p-space-lg sm:p-space-xl shadow-sm">
                    <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold mb-3">
                      Course Description
                    </h2>
                    <p className="font-body-md text-body-md text-on-surface-variant leading-relaxed whitespace-pre-line">
                      {liveCourse.description ||
                        liveCourse.short_description ||
                        "No description provided for this course."}
                    </p>
                  </div>

                  {/* Course Modules */}
                  {sections.length > 0 && (
                    <div className="rounded-2xl bg-surface-container-lowest p-space-lg sm:p-space-xl shadow-sm">
                      <div className="flex items-center gap-2 mb-4">
                        <BookOpen className="w-5 h-5 text-primary" aria-hidden="true" />
                        <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
                          Course Modules
                        </h2>
                      </div>

                      <div className="flex flex-col gap-3">
                        {(() => {
                          let globalLessonIndex = 0;
                          return sections.map((sec) => {
                            const isOpen = openModules.includes(sec.id);
                            const lessons = sec.lessons || [];
                            const indexedLessons = lessons.map((les) => ({
                              ...les,
                              _globalIndex: globalLessonIndex++,
                            }));

                            return (
                              <div
                                key={sec.id}
                                className="rounded-xl border border-outline-variant/40 overflow-hidden"
                              >
                                <button
                                  type="button"
                                  onClick={() => toggleModule(sec.id)}
                                  className="w-full flex items-center justify-between p-4 text-left bg-surface-container-low hover:bg-surface-container transition-colors"
                                >
                                  <div className="min-w-0">
                                    <h3 className="font-title-md text-title-md font-bold text-on-surface truncate">
                                      {sec.title}
                                    </h3>
                                    <span className="font-caption text-caption text-on-surface-variant">
                                      {lessons.length} Lesson
                                      {lessons.length !== 1 ? "s" : ""}
                                    </span>
                                  </div>
                                  <ChevronDown
                                    className={`w-4 h-4 text-on-surface-variant shrink-0 transition-transform ${
                                      isOpen ? "rotate-180" : ""
                                    }`}
                                    aria-hidden="true"
                                  />
                                </button>

                                {isOpen && indexedLessons.length > 0 && (
                                  <ul className="divide-y divide-outline-variant/20 bg-surface-container-lowest">
                                    {indexedLessons.map((les) => {
                                      const isUnlockedPreview = les._globalIndex === 0;
                                      return (
                                        <li key={les.id}>
                                          {isUnlockedPreview ? (
                                            <button
                                              type="button"
                                              onClick={() => setPreviewLesson(les)}
                                              className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left hover:bg-primary-container/5 transition-colors"
                                            >
                                              <span className="flex items-center gap-3 min-w-0 font-body-sm text-body-sm font-medium text-on-surface">
                                                <span className="w-6 h-6 rounded-full bg-primary-container text-on-primary flex items-center justify-center shrink-0">
                                                  <Play
                                                    className="w-3.5 h-3.5 fill-current"
                                                    aria-hidden="true"
                                                  />
                                                </span>
                                                <span className="truncate">
                                                  {les.title}
                                                </span>
                                              </span>
                                              <span className="px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold shrink-0">
                                                Preview
                                              </span>
                                            </button>
                                          ) : (
                                            <div className="px-4 py-3 flex items-center justify-between gap-3 opacity-70 cursor-not-allowed">
                                              <span className="flex items-center gap-3 min-w-0 font-body-sm text-body-sm text-on-surface-variant">
                                                <Lock
                                                  className="w-4 h-4 text-outline shrink-0"
                                                  aria-hidden="true"
                                                />
                                                <span className="truncate">
                                                  {les.title}
                                                </span>
                                              </span>
                                              <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-on-surface-variant font-caption text-caption font-semibold shrink-0">
                                                Locked
                                              </span>
                                            </div>
                                          )}
                                        </li>
                                      );
                                    })}
                                  </ul>
                                )}
                              </div>
                            );
                          });
                        })()}
                      </div>
                    </div>
                  )}
                </div>

                {/* Right Sticky Sidebar Card */}
                <aside className="lg:col-span-4 lg:sticky lg:top-24">
                  <div className="rounded-2xl bg-surface-container-lowest shadow-md overflow-hidden border border-outline-variant/30">
                    {/* Thumbnail */}
                    <div className="w-full aspect-video bg-surface-container flex items-center justify-center overflow-hidden">
                      {liveCourse.thumbnail_path ? (
                        <img
                          src={liveCourse.thumbnail_path}
                          alt={liveCourse.title}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <BookOpen
                          className="w-12 h-12 text-outline"
                          aria-hidden="true"
                        />
                      )}
                    </div>

                    <div className="p-space-lg flex flex-col gap-space-md">
                      <div className="font-headline-lg text-headline-lg font-bold text-primary">
                        {priceLabel}
                      </div>

                      <button
                        type="button"
                        onClick={handleEnrollClick}
                        className={`w-full py-3 px-space-md rounded-xl font-label-md text-label-md font-semibold shadow-sm transition-all flex items-center justify-center gap-2 ${
                          isEnrolled
                            ? "bg-tertiary text-on-tertiary hover:opacity-90"
                            : "bg-primary-container text-on-primary hover:bg-primary"
                        }`}
                      >
                        {isEnrolled ? "Go to Classroom" : "Enroll Now"}
                      </button>

                      {currentUser?.role === "admin" && (
                        <button
                          type="button"
                          disabled={deleting}
                          onClick={handleAdminDelete}
                          className="w-full py-2.5 px-space-md rounded-xl border border-error/40 text-error hover:bg-error/10 font-label-md text-label-md font-semibold transition-colors flex items-center justify-center gap-2 disabled:opacity-60"
                        >
                          <Trash2 className="w-4 h-4" aria-hidden="true" />
                          <span>
                            {deleting ? "Deleting..." : "Delete Course (Admin)"}
                          </span>
                        </button>
                      )}
                    </div>
                  </div>
                </aside>
              </div>
            </section>
          </>
        )}
      </main>

      <Footer />

      {/* Preview Video Modal for 1st Lesson */}
      {previewLesson && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setPreviewLesson(null)}
        >
          <div
            className="w-full max-w-3xl bg-surface-container-lowest rounded-2xl overflow-hidden shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-outline-variant/30">
              <div className="min-w-0">
                <span className="font-caption text-caption text-primary font-semibold uppercase">
                  Free Preview
                </span>
                <h3 className="font-title-md text-title-md font-bold text-on-surface truncate">
                  {previewLesson.title}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setPreviewLesson(null)}
                aria-label="Close preview"
                className="p-2 rounded-lg hover:bg-surface-container text-on-surface-variant transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4 bg-black">
              <LessonVideoPlayer
                videoType={detectVideoType(previewLesson.video_url)}
                videoUrl={previewLesson.video_url}
                title={previewLesson.title}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
