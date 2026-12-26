"use client";

import Link from "next/link";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Eye,
  FileVideo,
  Film,
  FolderOpen,
  HardDrive,
  Loader2,
  PlayCircle,
  Plus,
  Trash2,
  UploadCloud,
  Youtube,
} from "lucide-react";
import { useEffect, useState } from "react";
import { LessonVideoPlayer } from "@/components/courses/LessonVideoPlayer";
import {
  addLessonApi,
  createCourseApi,
  deleteCourseApi,
  deleteLessonApi,
  fetchCourses,
  resolveVideoSource,
  uploadLessonVideo,
} from "@/lib/courses";

const VIDEO_SOURCE_OPTIONS = [
  { id: "youtube", label: "YouTube Link", icon: Youtube },
  { id: "gdrive", label: "Google Drive Link", icon: HardDrive },
  { id: "upload", label: "Direct Upload", icon: UploadCloud },
];

const INITIAL_LESSON_DRAFT = {
  title: "",
  module_title: "Module 1: Core Lessons",
  duration_label: "15:00",
  video_type: "youtube",
  video_url: "",
  description: "",
};

export function AdminCourseManager() {
  const [courses, setCourses] = useState([]);
  const [loadingCourses, setLoadingCourses] = useState(true);

  // Course creation state
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Web & Software Dev");
  const [instructorName, setInstructorName] = useState("Engr. Tanvir Hasan");
  const [level, setLevel] = useState("Intermediate");
  const [price, setPrice] = useState("3500");
  const [isFree, setIsFree] = useState(false);
  const [description, setDescription] = useState("");

  // Lesson builder state
  const [lessonDraft, setLessonDraft] = useState(INITIAL_LESSON_DRAFT);
  const [draftLessons, setDraftLessons] = useState([]);
  const [uploadingVideo, setUploadingVideo] = useState(false);
  const [localPreviewUrl, setLocalPreviewUrl] = useState("");
  const [uploadedFileName, setUploadedFileName] = useState("");

  // Save & feedback state
  const [submittingCourse, setSubmittingCourse] = useState(false);
  const [notice, setNotice] = useState(null);

  // Existing course quick-add / preview state
  const [previewLesson, setPreviewLesson] = useState(null);
  const [targetCourseIdForLesson, setTargetCourseIdForLesson] = useState(null);
  const [addingExistingLesson, setAddingExistingLesson] = useState(false);

  const loadAllCourses = async () => {
    setLoadingCourses(true);
    const list = await fetchCourses();
    setCourses(list);
    setLoadingCourses(false);
  };

  useEffect(() => {
    loadAllCourses();
  }, []);

  const activePreviewUrl =
    lessonDraft.video_type === "upload" && localPreviewUrl && !lessonDraft.video_url
      ? localPreviewUrl
      : lessonDraft.video_url;

  const handleVideoFileChange = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setNotice(null);
    const objectUrl = URL.createObjectURL(file);
    setLocalPreviewUrl(objectUrl);
    setUploadedFileName(file.name);
    setUploadingVideo(true);

    try {
      const uploaded = await uploadLessonVideo(file);
      setLessonDraft((prev) => ({
        ...prev,
        video_type: "upload",
        video_url: uploaded.video_url,
      }));
      setNotice({
        type: "success",
        text: `Video "${file.name}" uploaded successfully and ready to preview.`,
      });
    } catch (err) {
      setNotice({
        type: "error",
        text:
          err.message ||
          "Video upload failed. Make sure the FastAPI backend is running on port 8000.",
      });
    } finally {
      setUploadingVideo(false);
    }
  };

  const handleAddLessonToDraft = () => {
    setNotice(null);
    if (!lessonDraft.title.trim()) {
      setNotice({ type: "error", text: "Please enter a Lesson Title before adding." });
      return;
    }

    const resolved = resolveVideoSource(lessonDraft.video_type, lessonDraft.video_url);
    if (resolved.kind === "empty" || resolved.kind === "invalid") {
      setNotice({
        type: "error",
        text: "Please provide a valid YouTube link, Google Drive link, or upload a video file.",
      });
      return;
    }

    const nextLesson = {
      ...lessonDraft,
      title: lessonDraft.title.trim(),
      module_title: lessonDraft.module_title.trim() || "Module 1: Core Lessons",
      duration_label: lessonDraft.duration_label.trim() || "15:00",
      order_index: draftLessons.length + 1,
      tempId: `${Date.now()}-${Math.random()}`,
    };

    setDraftLessons((prev) => [...prev, nextLesson]);
    setLessonDraft({
      ...INITIAL_LESSON_DRAFT,
      video_type: lessonDraft.video_type,
      module_title: lessonDraft.module_title,
    });
    setLocalPreviewUrl("");
    setUploadedFileName("");
    setNotice({
      type: "success",
      text: `Lesson "${nextLesson.title}" added to course draft.`,
    });
  };

  const handleCreateCourse = async (event) => {
    event.preventDefault();
    setNotice(null);

    if (!title.trim()) {
      setNotice({ type: "error", text: "Course Title is required." });
      return;
    }

    // If the user filled out a lesson in the builder without clicking "+ Add Lesson to Draft", include it automatically
    let lessonsToSubmit = draftLessons.map(({ tempId, ...rest }) => rest);
    if (lessonDraft.title.trim() && lessonDraft.video_url.trim()) {
      const resolved = resolveVideoSource(lessonDraft.video_type, lessonDraft.video_url);
      if (resolved.kind === "iframe" || resolved.kind === "video") {
        lessonsToSubmit.push({
          title: lessonDraft.title.trim(),
          module_title: lessonDraft.module_title.trim() || "Module 1: Core Lessons",
          duration_label: lessonDraft.duration_label.trim() || "15:00",
          video_type: lessonDraft.video_type,
          video_url: lessonDraft.video_url.trim(),
          description: lessonDraft.description.trim(),
          order_index: lessonsToSubmit.length + 1,
        });
      }
    }

    setSubmittingCourse(true);
    try {
      const created = await createCourseApi({
        title: title.trim(),
        description: description.trim(),
        category,
        instructor_name: instructorName.trim() || "Engr. Tanvir Hasan",
        level,
        price: isFree ? 0 : Number(price) || 0,
        is_free: isFree,
        thumbnail_url: "/images/video-learn-screen.jpg",
        is_published: true,
        lessons: lessonsToSubmit,
      });

      setNotice({
        type: "success",
        text: `Course "${created.title}" published with ${created.lessons?.length || 0} lesson(s)! Students can now watch it.`,
      });
      setTitle("");
      setDescription("");
      setDraftLessons([]);
      setLessonDraft(INITIAL_LESSON_DRAFT);
      setLocalPreviewUrl("");
      setUploadedFileName("");
      await loadAllCourses();
    } catch (err) {
      setNotice({
        type: "error",
        text: err.message || "Failed to publish course. Ensure FastAPI backend is running.",
      });
    } finally {
      setSubmittingCourse(false);
    }
  };

  const handleAddLessonToExistingCourse = async (courseId) => {
    setNotice(null);
    if (!lessonDraft.title.trim()) {
      setNotice({ type: "error", text: "Please enter a Lesson Title." });
      return;
    }
    const resolved = resolveVideoSource(lessonDraft.video_type, lessonDraft.video_url);
    if (resolved.kind === "empty" || resolved.kind === "invalid") {
      setNotice({
        type: "error",
        text: "Please enter a valid YouTube link, Google Drive link, or upload a video.",
      });
      return;
    }

    setAddingExistingLesson(true);
    try {
      await addLessonApi(courseId, {
        title: lessonDraft.title.trim(),
        module_title: lessonDraft.module_title.trim() || "Module 1: Core Lessons",
        duration_label: lessonDraft.duration_label.trim() || "15:00",
        video_type: lessonDraft.video_type,
        video_url: lessonDraft.video_url.trim(),
        description: lessonDraft.description.trim(),
        order_index: 1,
      });
      setLessonDraft(INITIAL_LESSON_DRAFT);
      setLocalPreviewUrl("");
      setUploadedFileName("");
      setTargetCourseIdForLesson(null);
      setNotice({ type: "success", text: "Lesson added to course successfully!" });
      await loadAllCourses();
    } catch (err) {
      setNotice({ type: "error", text: err.message || "Failed to add lesson." });
    } finally {
      setAddingExistingLesson(false);
    }
  };

  const handleDeleteCourse = async (courseId, courseTitle) => {
    try {
      await deleteCourseApi(courseId);
      setNotice({ type: "success", text: `Deleted course "${courseTitle}".` });
      await loadAllCourses();
    } catch (err) {
      setNotice({ type: "error", text: err.message || "Failed to delete course." });
    }
  };

  const handleDeleteLesson = async (lessonId) => {
    try {
      await deleteLessonApi(lessonId);
      if (previewLesson?.id === lessonId) setPreviewLesson(null);
      setNotice({ type: "success", text: "Lesson removed." });
      await loadAllCourses();
    } catch (err) {
      setNotice({ type: "error", text: err.message || "Failed to delete lesson." });
    }
  };

  return (
    <div className="flex flex-col gap-space-lg">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
        <div>
          <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-on-surface tracking-tight">
            Admin Course &amp; Video Manager
          </h1>
          <p className="font-body-md text-body-md text-on-surface-variant mt-1">
            Create courses, attach YouTube links, Google Drive links, or direct video uploads with live preview.
          </p>
        </div>

        <Link
          href="/courses"
          className="inline-flex items-center gap-2 px-space-md py-2.5 rounded-xl bg-surface-container-lowest text-on-surface hover:bg-surface-container-high shadow-sm font-label-md text-label-md font-semibold transition-colors"
        >
          <Eye className="w-4 h-4 text-primary" aria-hidden="true" />
          <span>View Student Catalog</span>
        </Link>
      </div>

      {/* Status Notification */}
      {notice && (
        <div
          role="status"
          className={`p-space-md rounded-xl flex items-start gap-3 font-body-sm text-body-sm ${
            notice.type === "error"
              ? "bg-error/10 text-error border border-error/20"
              : "bg-tertiary-fixed/60 text-on-tertiary-fixed border border-tertiary/20"
          }`}
        >
          {notice.type === "error" ? (
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="w-5 h-5 text-tertiary shrink-0 mt-0.5" aria-hidden="true" />
          )}
          <span>{notice.text}</span>
        </div>
      )}

      {/* Course Creation + Live Video Preview Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-space-lg">
        {/* Left: Form (7 cols) */}
        <form
          onSubmit={handleCreateCourse}
          className="xl:col-span-7 bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md"
        >
          <div className="flex items-center justify-between border-b border-surface-container-high pb-3">
            <h2 className="font-title-lg text-title-lg text-on-surface font-bold flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-primary" aria-hidden="true" />
              <span>
                {targetCourseIdForLesson
                  ? "Add Lesson to Existing Course"
                  : "Create New Course"}
              </span>
            </h2>
            {targetCourseIdForLesson && (
              <button
                type="button"
                onClick={() => setTargetCourseIdForLesson(null)}
                className="font-label-sm text-label-sm text-primary underline"
              >
                Switch to New Course
              </button>
            )}
          </div>

          {!targetCourseIdForLesson && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
              <div className="sm:col-span-2">
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Course Title *
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Complete Python & Django Bootcamp"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                />
              </div>

              <div>
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Category
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                >
                  <option value="Web & Software Dev">Web &amp; Software Dev</option>
                  <option value="UI/UX & Product Design">UI/UX &amp; Product Design</option>
                  <option value="Python & AI">Python &amp; AI</option>
                  <option value="Digital Marketing">Digital Marketing</option>
                </select>
              </div>

              <div>
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Instructor Name
                </label>
                <input
                  type="text"
                  value={instructorName}
                  onChange={(e) => setInstructorName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                />
              </div>

              <div>
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Level
                </label>
                <select
                  value={level}
                  onChange={(e) => setLevel(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                >
                  <option value="Beginner">Beginner</option>
                  <option value="Intermediate">Intermediate</option>
                  <option value="Advanced">Advanced</option>
                </select>
              </div>

              <div>
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Price (BDT)
                </label>
                <div className="flex items-center gap-3">
                  <input
                    type="number"
                    min="0"
                    disabled={isFree}
                    value={isFree ? "0" : price}
                    onChange={(e) => setPrice(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30 disabled:opacity-50"
                  />
                  <label className="flex items-center gap-1.5 font-label-sm text-label-sm text-on-surface shrink-0 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isFree}
                      onChange={(e) => setIsFree(e.target.checked)}
                      className="rounded"
                    />
                    Free
                  </label>
                </div>
              </div>

              <div className="sm:col-span-2">
                <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                  Course Description
                </label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe what students will learn in this course..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30 resize-none"
                />
              </div>
            </div>
          )}

          {/* Lesson & Video Source Builder */}
          <div className="rounded-xl bg-surface-container-low/60 p-space-md border border-surface-container-high flex flex-col gap-space-sm">
            <h3 className="font-title-md text-title-md text-on-surface font-semibold flex items-center gap-2">
              <FileVideo className="w-4 h-4 text-secondary" aria-hidden="true" />
              <span>Add Lesson Video (3 Options)</span>
            </h3>

            {/* 3 Video Source Tabs */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {VIDEO_SOURCE_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const active = lessonDraft.video_type === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => {
                      setLessonDraft((prev) => ({
                        ...prev,
                        video_type: opt.id,
                        video_url: "",
                      }));
                      setLocalPreviewUrl("");
                      setUploadedFileName("");
                    }}
                    className={`flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl font-label-sm text-label-sm font-semibold transition-all border ${
                      active
                        ? "bg-primary-container text-on-primary border-primary-container shadow-sm"
                        : "bg-surface-container-lowest text-on-surface-variant border-surface-container-high hover:bg-surface-container"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-space-sm mt-1">
              <div className="sm:col-span-2">
                <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                  Lesson Title *
                </label>
                <input
                  type="text"
                  value={lessonDraft.title}
                  onChange={(e) =>
                    setLessonDraft((prev) => ({ ...prev, title: e.target.value }))
                  }
                  placeholder="e.g. 1.1 Getting Started with React"
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                />
              </div>

              <div>
                <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                  Duration
                </label>
                <input
                  type="text"
                  value={lessonDraft.duration_label}
                  onChange={(e) =>
                    setLessonDraft((prev) => ({ ...prev, duration_label: e.target.value }))
                  }
                  placeholder="15:00"
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                />
              </div>

              <div className="sm:col-span-3">
                <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                  Module Name
                </label>
                <input
                  type="text"
                  value={lessonDraft.module_title}
                  onChange={(e) =>
                    setLessonDraft((prev) => ({ ...prev, module_title: e.target.value }))
                  }
                  placeholder="Module 1: Core Lessons"
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                />
              </div>

              {/* Source-specific input */}
              <div className="sm:col-span-3">
                {lessonDraft.video_type === "youtube" && (
                  <div>
                    <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                      YouTube Video Link *
                    </label>
                    <input
                      type="url"
                      value={lessonDraft.video_url}
                      onChange={(e) =>
                        setLessonDraft((prev) => ({ ...prev, video_url: e.target.value }))
                      }
                      placeholder="https://www.youtube.com/watch?v=..."
                      className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>
                )}

                {lessonDraft.video_type === "gdrive" && (
                  <div>
                    <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                      Google Drive Video Share Link *
                    </label>
                    <input
                      type="url"
                      value={lessonDraft.video_url}
                      onChange={(e) =>
                        setLessonDraft((prev) => ({ ...prev, video_url: e.target.value }))
                      }
                      placeholder="https://drive.google.com/file/d/FILE_ID/view?usp=sharing"
                      className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                    <p className="font-caption text-caption text-outline mt-1">
                      Note: Set Google Drive link sharing to &ldquo;Anyone with the link&rdquo;.
                    </p>
                  </div>
                )}

                {lessonDraft.video_type === "upload" && (
                  <div>
                    <label className="block font-caption text-caption font-semibold text-on-surface mb-1">
                      Direct Video File Upload (.mp4, .webm, .mov) *
                    </label>
                    <label className="flex items-center justify-center gap-2 w-full px-4 py-3 rounded-xl border-2 border-dashed border-primary-container/40 bg-surface-container-lowest hover:bg-surface-container cursor-pointer transition-colors">
                      {uploadingVideo ? (
                        <>
                          <Loader2 className="w-5 h-5 animate-spin text-primary" />
                          <span className="font-label-sm text-label-sm text-primary">
                            Uploading {uploadedFileName}...
                          </span>
                        </>
                      ) : (
                        <>
                          <UploadCloud className="w-5 h-5 text-primary" />
                          <span className="font-label-sm text-label-sm text-on-surface">
                            {uploadedFileName
                              ? `Uploaded: ${uploadedFileName}`
                              : "Click to choose a video file from your computer"}
                          </span>
                        </>
                      )}
                      <input
                        type="file"
                        accept="video/*"
                        onChange={handleVideoFileChange}
                        className="hidden"
                      />
                    </label>
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
              {targetCourseIdForLesson ? (
                <button
                  type="button"
                  disabled={addingExistingLesson || uploadingVideo}
                  onClick={() => handleAddLessonToExistingCourse(targetCourseIdForLesson)}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors disabled:opacity-60"
                >
                  {addingExistingLesson ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Plus className="w-4 h-4" />
                  )}
                  <span>Save Lesson to Course</span>
                </button>
              ) : (
                <button
                  type="button"
                  disabled={uploadingVideo}
                  onClick={handleAddLessonToDraft}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-secondary text-on-secondary font-label-md text-label-md font-semibold hover:opacity-95 transition-opacity disabled:opacity-60"
                >
                  <Plus className="w-4 h-4" />
                  <span>Add Lesson to Course Draft</span>
                </button>
              )}
            </div>
          </div>

          {/* Draft Lessons List */}
          {!targetCourseIdForLesson && draftLessons.length > 0 && (
            <div className="flex flex-col gap-2">
              <p className="font-label-sm text-label-sm font-semibold text-on-surface">
                Lessons in Draft ({draftLessons.length})
              </p>
              <div className="flex flex-col gap-2 max-h-48 overflow-y-auto pr-1">
                {draftLessons.map((item, idx) => (
                  <div
                    key={item.tempId}
                    className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-surface-container-low"
                  >
                    <div className="min-w-0">
                      <p className="font-label-sm text-label-sm font-semibold text-on-surface truncate">
                        {idx + 1}. {item.title}
                      </p>
                      <p className="font-caption text-caption text-outline">
                        {item.video_type.toUpperCase()} • {item.duration_label} • {item.module_title}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        setDraftLessons((prev) => prev.filter((l) => l.tempId !== item.tempId))
                      }
                      aria-label="Remove lesson"
                      className="p-1.5 text-error hover:bg-error/10 rounded-lg"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!targetCourseIdForLesson && (
            <button
              type="submit"
              disabled={submittingCourse || uploadingVideo}
              className="w-full py-3 px-space-lg rounded-xl bg-primary-container text-on-primary font-title-md text-title-md font-semibold hover:bg-primary transition-colors shadow-md flex items-center justify-center gap-2 disabled:opacity-60"
            >
              {submittingCourse ? (
                <>
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>Publishing Course...</span>
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-5 h-5" />
                  <span>Publish Course</span>
                </>
              )}
            </button>
          )}
        </form>

        {/* Right: Live Video Preview (5 cols) */}
        <div className="xl:col-span-5 bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md h-fit">
          <div className="flex items-center justify-between">
            <h2 className="font-title-md text-title-md text-on-surface font-bold flex items-center gap-2">
              <PlayCircle className="w-5 h-5 text-tertiary" aria-hidden="true" />
              <span>Live Video Preview</span>
            </h2>
            <span className="px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold uppercase">
              {previewLesson ? previewLesson.video_type : lessonDraft.video_type}
            </span>
          </div>

          <LessonVideoPlayer
            videoType={previewLesson ? previewLesson.video_type : lessonDraft.video_type}
            videoUrl={previewLesson ? previewLesson.video_url : activePreviewUrl}
            title={previewLesson ? previewLesson.title : lessonDraft.title || "Video Preview"}
          />

          <div className="rounded-xl bg-surface-container-low p-space-sm">
            <p className="font-label-sm text-label-sm font-semibold text-on-surface">
              {previewLesson
                ? `Previewing Saved Lesson: ${previewLesson.title}`
                : lessonDraft.title || "Draft Lesson Preview"}
            </p>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5 break-all">
              {(previewLesson ? previewLesson.video_url : activePreviewUrl) ||
                "Add a YouTube link, Google Drive link, or upload a video to preview it immediately."}
            </p>
            {previewLesson && (
              <button
                type="button"
                onClick={() => setPreviewLesson(null)}
                className="mt-2 font-caption text-caption text-primary font-semibold underline"
              >
                Back to Draft Preview
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Published Courses List */}
      <section className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md">
        <div className="flex items-center justify-between">
          <h2 className="font-title-lg text-title-lg text-on-surface font-bold flex items-center gap-2">
            <FolderOpen className="w-5 h-5 text-primary" aria-hidden="true" />
            <span>Published Courses &amp; Lessons ({courses.length})</span>
          </h2>
        </div>

        {loadingCourses ? (
          <div className="py-8 flex items-center justify-center gap-2 text-on-surface-variant">
            <Loader2 className="w-5 h-5 animate-spin" />
            <span>Loading courses...</span>
          </div>
        ) : (
          <div className="flex flex-col gap-space-md">
            {courses.map((course) => (
              <div
                key={course.id}
                className="rounded-xl border border-surface-container-high bg-surface-container-low/40 p-space-md flex flex-col gap-space-sm"
              >
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-caption text-caption font-semibold">
                        {course.category}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
                        {course.lessons?.length || 0} Lessons
                      </span>
                      <span className="font-caption text-caption text-outline">
                        {course.is_free ? "Free" : `৳${course.price}`}
                      </span>
                    </div>
                    <h3 className="font-title-md text-title-md text-on-surface font-bold">
                      {course.title}
                    </h3>
                    <p className="font-body-sm text-body-sm text-on-surface-variant">
                      Instructor: {course.instructor_name} • Level: {course.level}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Link
                      href={`/video-learning?courseId=${course.id}`}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold hover:bg-primary transition-colors"
                    >
                      <Film className="w-4 h-4" aria-hidden="true" />
                      <span>Watch as Student</span>
                    </Link>
                    <button
                      type="button"
                      onClick={() => {
                        setTargetCourseIdForLesson(course.id);
                        setPreviewLesson(null);
                        window.scrollTo({ top: 0, behavior: "smooth" });
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface hover:bg-surface-container font-label-sm text-label-sm font-semibold transition-colors"
                    >
                      <Plus className="w-4 h-4" aria-hidden="true" />
                      <span>Add Lesson</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteCourse(course.id, course.title)}
                      aria-label={`Delete ${course.title}`}
                      className="p-2 rounded-lg text-error hover:bg-error/10 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Lessons inside course */}
                {course.lessons && course.lessons.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-2 border-t border-surface-container-high">
                    {course.lessons.map((lesson, lIdx) => (
                      <div
                        key={lesson.id}
                        className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-surface-container-lowest"
                      >
                        <div className="min-w-0">
                          <p className="font-label-sm text-label-sm font-semibold text-on-surface truncate">
                            {lIdx + 1}. {lesson.title}
                          </p>
                          <p className="font-caption text-caption text-outline">
                            {lesson.video_type.toUpperCase()} • {lesson.duration_label}
                          </p>
                        </div>
                        <div className="flex items-center gap-1 shrink-0">
                          <button
                            type="button"
                            onClick={() => {
                              setPreviewLesson(lesson);
                              window.scrollTo({ top: 0, behavior: "smooth" });
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-tertiary-fixed/70 text-on-tertiary-fixed font-caption text-caption font-semibold hover:bg-tertiary-fixed"
                          >
                            <PlayCircle className="w-3.5 h-3.5" />
                            <span>Preview</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteLesson(lesson.id)}
                            aria-label="Delete lesson"
                            className="p-1.5 text-error hover:bg-error/10 rounded-md"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
