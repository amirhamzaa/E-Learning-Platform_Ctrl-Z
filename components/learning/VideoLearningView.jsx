"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleDot,
  Download,
  FileText,
  FolderArchive,
  Loader2,
  Play,
  Search,
  SkipBack,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { LessonVideoPlayer } from "@/components/courses/LessonVideoPlayer";
import { PortalShell } from "@/components/dashboard/PortalShell";
import {
  fetchClassroomView,
  fetchCourseDetail,
  fetchCourses,
  getCurrentUser,
  toggleLessonCompletion as apiToggleCompletion,
  updatePlaybackProgress as apiUpdateProgress,
} from "@/lib/api";

function detectVideoType(url) {
  if (!url || typeof url !== "string") return "youtube";
  const lower = url.toLowerCase();
  if (lower.includes("youtube.com") || lower.includes("youtu.be")) return "youtube";
  if (lower.includes("drive.google.com")) return "google_drive";
  return "direct";
}

function formatDuration(seconds) {
  if (!seconds || seconds <= 0) return "";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export function VideoLearningView() {
  const searchParams = useSearchParams();
  const slugParam = searchParams.get("course");
  const courseIdParam = searchParams.get("courseId");

  const [userRole, setUserRole] = useState("student");
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [courseTitle, setCourseTitle] = useState("");
  const [courseSlug, setCourseSlug] = useState("");
  const [sections, setSections] = useState([]);
  const [activeLessonId, setActiveLessonId] = useState(null);
  const [completedLessons, setCompletedLessons] = useState([]);
  const [openModules, setOpenModules] = useState([]);
  const [curriculumSearch, setCurriculumSearch] = useState("");
  const [activeTab, setActiveTab] = useState("overview");
  const [toast, setToast] = useState("");

  useEffect(() => {
    const u = getCurrentUser();
    if (u?.role) setUserRole(u.role);
  }, []);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2600);
  };

  useEffect(() => {
    let cancelled = false;

    async function loadCourseData() {
      setLoading(true);
      setErrorMsg("");

      try {
        let targetSlug = slugParam;

        // If navigated via ?courseId=<id>, resolve slug from courses catalog
        if (!targetSlug && courseIdParam) {
          try {
            const listRes = await fetchCourses({ page_size: 100 });
            const items = listRes?.items || [];
            const found = items.find((c) => String(c.id) === String(courseIdParam));
            if (found?.slug) targetSlug = found.slug;
          } catch {
            // Fall through
          }
        }

        if (!targetSlug) {
          if (!cancelled) {
            setErrorMsg("No course selected. Please open a course from your dashboard or catalog.");
            setLoading(false);
          }
          return;
        }

        let classroom = null;
        try {
          classroom = await fetchClassroomView(targetSlug);
        } catch {
          // Fallback to public course detail (e.g. previewing before enrollment or as staff)
          classroom = null;
        }

        if (classroom && Array.isArray(classroom.sections)) {
          if (cancelled) return;
          const secs = classroom.sections;
          setCourseTitle(classroom.course_title || "");
          setCourseSlug(classroom.course_slug || targetSlug);
          setSections(secs);

          const done = [];
          let firstLessonId = null;
          secs.forEach((sec) => {
            (sec.lessons || []).forEach((l) => {
              if (firstLessonId === null) firstLessonId = l.id;
              if (l.is_completed) done.push(l.id);
            });
          });
          setCompletedLessons(done);
          setActiveLessonId(classroom.last_lesson_id || firstLessonId);
          if (secs.length > 0) setOpenModules([secs[0].id]);
          setLoading(false);
          return;
        }

        // Public course detail fallback
        const detail = await fetchCourseDetail(targetSlug);
        if (cancelled) return;
        const secs = detail?.sections || [];
        setCourseTitle(detail?.title || "");
        setCourseSlug(detail?.slug || targetSlug);
        setSections(secs);
        setCompletedLessons([]);

        let firstLessonId = null;
        secs.forEach((sec) => {
          (sec.lessons || []).forEach((l) => {
            if (firstLessonId === null) firstLessonId = l.id;
          });
        });
        setActiveLessonId(firstLessonId);
        if (secs.length > 0) setOpenModules([secs[0].id]);
      } catch (err) {
        if (!cancelled) {
          setErrorMsg(
            err.message ||
              "Could not load course modules. Make sure the course is approved and published."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadCourseData();
    return () => {
      cancelled = true;
    };
  }, [slugParam, courseIdParam]);

  const flatLessons = useMemo(() => {
    const list = [];
    sections.forEach((sec) => {
      (sec.lessons || []).forEach((lesson) => {
        list.push({ ...lesson, moduleTitle: sec.title, moduleId: sec.id });
      });
    });
    return list;
  }, [sections]);

  const activeLesson = useMemo(() => {
    if (flatLessons.length === 0) return null;
    return (
      flatLessons.find((l) => String(l.id) === String(activeLessonId)) ||
      flatLessons[0]
    );
  }, [flatLessons, activeLessonId]);

  const totalLessons = flatLessons.length;
  const completedCount = completedLessons.length;
  const progressPercent =
    totalLessons > 0 ? Math.round((completedCount / totalLessons) * 100) : 0;

  const filteredSections = useMemo(() => {
    const q = curriculumSearch.trim().toLowerCase();
    if (!q) return sections;
    return sections
      .map((sec) => {
        const modMatches = (sec.title || "").toLowerCase().includes(q);
        const matchingLessons = (sec.lessons || []).filter((l) =>
          (l.title || "").toLowerCase().includes(q)
        );
        if (modMatches) return sec;
        if (matchingLessons.length > 0) {
          return { ...sec, lessons: matchingLessons };
        }
        return null;
      })
      .filter(Boolean);
  }, [sections, curriculumSearch]);

  const allModulesOpen =
    sections.length > 0 && openModules.length >= sections.length;

  const toggleModule = (id) => {
    setOpenModules((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleToggleAllModules = () => {
    if (allModulesOpen) {
      setOpenModules([]);
    } else {
      setOpenModules(sections.map((s) => s.id));
    }
  };

  const activeIndex = activeLesson
    ? flatLessons.findIndex((l) => String(l.id) === String(activeLesson.id))
    : -1;

  const handlePreviousLesson = () => {
    if (activeIndex > 0) {
      const prev = flatLessons[activeIndex - 1];
      setActiveLessonId(prev.id);
      setOpenModules((cur) =>
        cur.includes(prev.moduleId) ? cur : [...cur, prev.moduleId]
      );
    }
  };

  const handleMarkCompleteAndNext = () => {
    if (!activeLesson) return;
    if (!completedLessons.includes(activeLesson.id)) {
      setCompletedLessons((prev) => [...prev, activeLesson.id]);
      if (typeof activeLesson.id === "number") {
        apiToggleCompletion(activeLesson.id, true).catch(() => {});
        apiUpdateProgress({ lessonId: activeLesson.id, watchedSeconds: 0 }).catch(() => {});
      }
      showToast("Lesson marked complete!");
    }
    if (activeIndex >= 0 && activeIndex < flatLessons.length - 1) {
      const next = flatLessons[activeIndex + 1];
      setActiveLessonId(next.id);
      setOpenModules((cur) =>
        cur.includes(next.moduleId) ? cur : [...cur, next.moduleId]
      );
    }
  };

  const backHref =
    userRole === "admin"
      ? "/admin/dashboard"
      : userRole === "instructor"
      ? "/instructor/dashboard"
      : "/student/dashboard";

  const resources = activeLesson?.materials || [];

  return (
    <PortalShell activeRole={userRole} activeNav="courses" flushMain>
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-xl bg-on-surface text-surface font-label-sm text-label-sm shadow-xl">
          {toast}
        </div>
      )}

      {/* Top Classroom Bar */}
      <div className="sticky top-16 z-30 w-full bg-surface-container-lowest shadow-sm px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-4 border-b border-surface-container">
        <nav
          aria-label="Lesson Breadcrumb"
          className="flex items-center gap-1.5 min-w-0 text-on-surface-variant font-caption text-caption overflow-x-auto"
        >
          <Link href="/courses" className="hover:text-primary transition-colors shrink-0">
            Courses
          </Link>
          {courseTitle && (
            <>
              <ChevronRight className="w-3.5 h-3.5 text-outline shrink-0" aria-hidden="true" />
              <span className="truncate max-w-[180px] font-medium text-on-surface">
                {courseTitle}
              </span>
            </>
          )}
          {activeLesson?.moduleTitle && (
            <>
              <ChevronRight className="hidden md:inline w-3.5 h-3.5 text-outline shrink-0" aria-hidden="true" />
              <span className="hidden md:inline truncate max-w-[180px]">
                {activeLesson.moduleTitle}
              </span>
            </>
          )}
          {activeLesson?.title && (
            <>
              <ChevronRight className="w-3.5 h-3.5 text-outline shrink-0" aria-hidden="true" />
              <span className="font-label-sm text-label-sm font-semibold text-primary truncate max-w-[240px]">
                {activeLesson.title}
              </span>
            </>
          )}
        </nav>

        <div className="flex items-center gap-4 shrink-0">
          {totalLessons > 0 && (
            <div className="hidden sm:flex flex-col items-end gap-1">
              <div className="flex items-center gap-2">
                <span className="font-label-sm text-label-sm font-bold text-tertiary">
                  {progressPercent}% Completed
                </span>
                <span className="font-caption text-caption text-on-surface-variant">
                  ({completedCount}/{totalLessons} lessons)
                </span>
              </div>
              <div className="w-40 h-1.5 bg-surface-container-high rounded-full overflow-hidden">
                <div
                  className="h-full bg-tertiary-container rounded-full transition-all duration-300"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
            </div>
          )}

          <Link
            href={backHref}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-container-low hover:bg-surface-container text-on-surface font-label-sm text-label-sm transition-colors"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span className="font-semibold">Back</span>
          </Link>
        </div>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="w-full min-h-[60vh] flex flex-col items-center justify-center gap-3 text-on-surface-variant">
          <Loader2 className="w-7 h-7 animate-spin text-primary" />
          <p className="font-body-md text-body-md">Loading course modules...</p>
        </div>
      )}

      {/* Error State */}
      {!loading && errorMsg && (
        <div className="w-full min-h-[60vh] flex flex-col items-center justify-center gap-4 p-6 text-center">
          <p className="font-title-md text-title-md text-on-surface font-semibold">
            {errorMsg}
          </p>
          <Link
            href="/courses"
            className="px-5 py-2.5 rounded-xl bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors"
          >
            Browse Courses
          </Link>
        </div>
      )}

      {/* Split Classroom Stage */}
      {!loading && !errorMsg && (
        <div className="w-full grid grid-cols-1 xl:grid-cols-12 min-h-[calc(100vh-120px)] bg-surface">
          {/* Left Video & Details Area */}
          <section className="xl:col-span-8 p-4 lg:p-6 flex flex-col gap-5 min-w-0">
            {activeLesson ? (
              <div className="flex flex-col gap-3">
                <h1 className="font-title-md text-title-md sm:text-headline-sm font-bold text-on-surface">
                  {activeLesson.title}
                </h1>
                <LessonVideoPlayer
                  videoType={detectVideoType(activeLesson.video_url)}
                  videoUrl={activeLesson.video_url}
                  title={activeLesson.title}
                />
              </div>
            ) : (
              <div className="w-full aspect-video rounded-2xl bg-surface-container flex flex-col items-center justify-center gap-2 p-6 text-center">
                <BookOpen className="w-10 h-10 text-outline" />
                <p className="font-title-md text-title-md font-semibold text-on-surface">
                  No lessons added yet
                </p>
                <p className="font-body-sm text-body-sm text-on-surface-variant max-w-md">
                  This course does not have any published lessons yet. Check back soon or add lessons from the Instructor/Admin dashboard.
                </p>
              </div>
            )}

            {/* Previous / Complete & Next */}
            {activeLesson && (
              <div className="flex flex-wrap items-center gap-3 p-4 rounded-xl bg-surface-container-lowest shadow-sm">
                <button
                  type="button"
                  disabled={activeIndex <= 0}
                  onClick={handlePreviousLesson}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-surface-container-low hover:bg-surface-container text-on-surface font-label-md text-label-md font-semibold transition-all disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <SkipBack className="w-4 h-4" aria-hidden="true" />
                  <span>Previous Lesson</span>
                </button>
                <button
                  type="button"
                  onClick={handleMarkCompleteAndNext}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-primary-container hover:bg-primary text-on-primary font-label-md text-label-md font-semibold shadow-sm transition-all"
                >
                  <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                  <span>
                    {activeIndex >= 0 && activeIndex < flatLessons.length - 1
                      ? "Mark as Complete & Next"
                      : "Mark as Complete"}
                  </span>
                </button>
              </div>
            )}

            {/* Description & Resources Only */}
            <div className="w-full bg-surface-container-lowest rounded-2xl shadow-sm p-5 sm:p-6 flex flex-col gap-5">
              <div className="flex flex-wrap items-center gap-2 p-1 bg-surface-container-low rounded-xl w-fit">
                <button
                  type="button"
                  onClick={() => setActiveTab("overview")}
                  className={
                    activeTab === "overview"
                      ? "px-4 py-2 rounded-lg font-label-md text-label-md font-semibold bg-surface-container-lowest text-primary shadow-sm transition-all flex items-center gap-2"
                      : "px-4 py-2 rounded-lg font-label-md text-label-md font-medium text-on-surface-variant hover:text-on-surface transition-all flex items-center gap-2"
                  }
                >
                  <FileText className="w-4 h-4" aria-hidden="true" />
                  <span>Description</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab("resources")}
                  className={
                    activeTab === "resources"
                      ? "px-4 py-2 rounded-lg font-label-md text-label-md font-semibold bg-surface-container-lowest text-primary shadow-sm transition-all flex items-center gap-2"
                      : "px-4 py-2 rounded-lg font-label-md text-label-md font-medium text-on-surface-variant hover:text-on-surface transition-all flex items-center gap-2"
                  }
                >
                  <FolderArchive className="w-4 h-4" aria-hidden="true" />
                  <span>Resources</span>
                </button>
              </div>

              {activeTab === "overview" && (
                <div className="flex flex-col gap-2">
                  <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold tracking-tight">
                    {activeLesson?.title || courseTitle || "Lesson Description"}
                  </h2>
                  <p className="font-body-md text-body-md text-on-surface-variant leading-relaxed whitespace-pre-line">
                    {activeLesson?.description ||
                      "No description provided for this lesson."}
                  </p>
                </div>
              )}

              {activeTab === "resources" && (
                <div>
                  {resources.length === 0 ? (
                    <p className="font-body-sm text-body-sm text-on-surface-variant">
                      No resources attached to this lesson yet.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {resources.map((res) => (
                        <div
                          key={res.id}
                          className="p-4 rounded-xl bg-surface-container-low flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <h4 className="font-title-md text-title-md font-semibold text-on-surface truncate">
                              {res.title}
                            </h4>
                          </div>
                          <a
                            href={res.file_path}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-surface-container-lowest text-primary font-label-sm text-label-sm font-semibold shadow-sm hover:shadow transition-all shrink-0"
                          >
                            <Download className="w-4 h-4" aria-hidden="true" />
                            <span>Open</span>
                          </a>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* Right Course Modules & Lessons Sidebar */}
          <aside className="xl:col-span-4 p-4 lg:p-6 bg-surface-container-low flex flex-col gap-4 xl:overflow-y-auto xl:max-h-[calc(100vh-120px)] xl:sticky xl:top-[120px]">
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <BookOpen className="w-5 h-5 text-primary" aria-hidden="true" />
                  <h2 className="font-title-md text-title-md font-bold text-on-surface">
                    Course Modules
                  </h2>
                </div>
                {sections.length > 0 && (
                  <button
                    type="button"
                    onClick={handleToggleAllModules}
                    className="font-caption text-caption font-semibold text-primary hover:text-primary-container"
                  >
                    {allModulesOpen ? "Collapse All" : "Expand All"}
                  </button>
                )}
              </div>

              {sections.length > 0 && (
                <div className="relative w-full">
                  <Search
                    aria-hidden="true"
                    className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none"
                  />
                  <input
                    type="text"
                    value={curriculumSearch}
                    onChange={(event) => setCurriculumSearch(event.target.value)}
                    aria-label="Search lessons in this course"
                    placeholder="Search lessons..."
                    className="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm placeholder:text-on-surface-variant focus:outline-none focus:ring-2 focus:ring-primary-container/20 shadow-sm"
                  />
                </div>
              )}
            </div>

            {filteredSections.length === 0 ? (
              <div className="p-4 rounded-xl bg-surface-container-lowest text-center font-body-sm text-body-sm text-on-surface-variant">
                {sections.length === 0
                  ? "No modules found for this course."
                  : "No matching lessons found."}
              </div>
            ) : (
              <div className="flex flex-col gap-2.5">
                {filteredSections.map((mod) => {
                  const isOpen = openModules.includes(mod.id);
                  const modLessons = mod.lessons || [];
                  const modDone = modLessons.filter((l) =>
                    completedLessons.includes(l.id)
                  ).length;
                  const modAllDone =
                    modLessons.length > 0 && modDone === modLessons.length;

                  return (
                    <div
                      key={mod.id}
                      className="rounded-xl bg-surface-container-lowest shadow-sm overflow-hidden"
                    >
                      <button
                        type="button"
                        onClick={() => toggleModule(mod.id)}
                        className="w-full flex items-center justify-between p-3.5 text-left hover:bg-surface-container-low transition-colors"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          {modAllDone ? (
                            <CheckCircle2
                              className="w-5 h-5 text-tertiary shrink-0"
                              aria-hidden="true"
                            />
                          ) : (
                            <CircleDot
                              className="w-5 h-5 text-primary shrink-0"
                              aria-hidden="true"
                            />
                          )}
                          <div className="min-w-0">
                            <h3 className="font-label-md text-label-md font-bold text-on-surface truncate">
                              {mod.title}
                            </h3>
                            <span className="font-caption text-caption font-semibold text-on-surface-variant">
                              {modLessons.length} Lesson{modLessons.length !== 1 ? "s" : ""}
                              {modDone > 0 ? ` • ${modDone} completed` : ""}
                            </span>
                          </div>
                        </div>
                        <ChevronDown
                          className={`w-4 h-4 text-on-surface-variant shrink-0 transition-transform ${
                            isOpen ? "rotate-180" : ""
                          }`}
                          aria-hidden="true"
                        />
                      </button>

                      {isOpen && modLessons.length > 0 && (
                        <div className="p-2 flex flex-col gap-1.5 border-t border-surface-container">
                          {modLessons.map((lesson) => {
                            const isCurrent =
                              activeLesson &&
                              String(activeLesson.id) === String(lesson.id);
                            const isDone = completedLessons.includes(lesson.id);
                            const dur = formatDuration(lesson.video_duration_seconds);

                            return (
                              <button
                                key={lesson.id}
                                type="button"
                                onClick={() => setActiveLessonId(lesson.id)}
                                className={
                                  isCurrent
                                    ? "p-2.5 rounded-lg bg-surface shadow-sm ring-1 ring-primary-container flex items-center justify-between gap-3 text-left"
                                    : "p-2.5 rounded-lg hover:bg-surface-container-low flex items-center justify-between gap-3 text-left transition-colors"
                                }
                              >
                                <div className="flex items-center gap-2.5 min-w-0">
                                  {isCurrent ? (
                                    <span className="flex items-center justify-center w-5 h-5 rounded-full bg-primary-container text-on-primary shrink-0">
                                      <Play
                                        className="w-3 h-3 fill-current"
                                        aria-hidden="true"
                                      />
                                    </span>
                                  ) : isDone ? (
                                    <CheckCircle2
                                      className="w-4 h-4 text-tertiary shrink-0"
                                      aria-hidden="true"
                                    />
                                  ) : (
                                    <Play
                                      className="w-4 h-4 text-primary shrink-0"
                                      aria-hidden="true"
                                    />
                                  )}
                                  <span
                                    className={`font-body-sm text-body-sm truncate ${
                                      isCurrent
                                        ? "text-primary font-bold"
                                        : "text-on-surface-variant"
                                    }`}
                                  >
                                    {lesson.title}
                                  </span>
                                </div>
                                {isCurrent ? (
                                  <span className="px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-caption text-caption font-bold shrink-0">
                                    Playing
                                  </span>
                                ) : dur ? (
                                  <span className="font-caption text-caption text-on-surface-variant shrink-0">
                                    {dur}
                                  </span>
                                ) : null}
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </aside>
        </div>
      )}
    </PortalShell>
  );
}
