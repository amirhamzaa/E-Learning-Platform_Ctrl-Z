"use client";

import Link from "next/link";
import {
  BookOpen,
  CheckCircle2,
  Clock,
  ExternalLink,
  PlusCircle,
  Video,
  X,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  createInstructorCourse,
  fetchCourseCategories,
  fetchInstructorCourses,
  getCurrentUser,
} from "@/lib/api";
import { PortalShell } from "@/components/dashboard/PortalShell";

function renderStatusBadge(course) {
  if (course.publish_status === "published" && course.approval_status === "approved") {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
        Live
      </span>
    );
  }
  if (course.approval_status === "rejected") {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-error-container text-on-error-container font-caption text-caption font-semibold">
        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
        Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-secondary-fixed text-on-secondary-fixed font-caption text-caption font-semibold">
      <Clock className="w-3.5 h-3.5" aria-hidden="true" />
      Pending Approval
    </span>
  );
}

export function InstructorDashboardView() {
  const [user, setUser] = useState(null);
  const [courses, setCourses] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState({ type: "", text: "" });

  const [title, setTitle] = useState("");
  const [shortDescription, setShortDescription] = useState("");
  const [priceBdt, setPriceBdt] = useState("0");
  const [videoUrl, setVideoUrl] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [durationLabel, setDurationLabel] = useState("");

  const loadCourses = async () => {
    setLoading(true);
    try {
      const res = await fetchInstructorCourses({ page: 1, page_size: 50 });
      setCourses(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setCourses([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setUser(getCurrentUser());
    loadCourses();
    fetchCourseCategories()
      .then((res) => {
        if (Array.isArray(res) && res.length > 0) {
          setCategories(res);
          setCategoryId(String(res[0].id));
        }
      })
      .catch(() => {});
  }, []);

  const handleCreateCourse = async (event) => {
    event.preventDefault();
    setNotice({ type: "", text: "" });

    if (title.trim().length < 3) {
      setNotice({ type: "error", text: "Course title must be at least 3 characters." });
      return;
    }

    const numericPrice = Number(priceBdt);
    if (Number.isNaN(numericPrice) || numericPrice < 0) {
      setNotice({ type: "error", text: "Please enter a valid price (0 or higher)." });
      return;
    }

    setSubmitting(true);
    try {
      await createInstructorCourse({
        title: title.trim(),
        short_description: shortDescription.trim() || null,
        price_bdt: numericPrice,
        video_url: videoUrl.trim() || null,
        category_id: categoryId ? Number(categoryId) : null,
        duration_label: durationLabel.trim() || null,
      });

      setTitle("");
      setShortDescription("");
      setPriceBdt("0");
      setVideoUrl("");
      setDurationLabel("");
      setShowCreateForm(false);
      setNotice({
        type: "success",
        text: "Course submitted! It is now Pending Admin Approval before going live.",
      });
      await loadCourses();
    } catch (err) {
      setNotice({
        type: "error",
        text: err.message || "Failed to create course. Please try again.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const pendingCount = courses.filter(
    (c) => c.approval_status === "pending_review" || c.publish_status !== "published"
  ).length;
  const liveCount = courses.filter(
    (c) => c.publish_status === "published" && c.approval_status === "approved"
  ).length;

  return (
    <PortalShell
      activeRole="instructor"
      activeNav="overview"
      userName={user?.full_name || "Instructor"}
      userMeta={user?.public_code || "Instructor"}
    >
      <div className="flex flex-col gap-space-lg">
        {/* Header */}
        <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
          <div>
            <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary tracking-tight">
              Instructor Dashboard
            </h1>
            <p className="font-body-md text-body-md text-on-surface-variant mt-1">
              Create courses with YouTube or Google Drive video links. Courses go live after Admin
              approval.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setShowCreateForm((prev) => !prev);
              setNotice({ type: "", text: "" });
            }}
            className="inline-flex items-center justify-center gap-2 px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm shrink-0"
          >
            {showCreateForm ? (
              <>
                <X className="w-4 h-4" aria-hidden="true" />
                <span>Cancel</span>
              </>
            ) : (
              <>
                <PlusCircle className="w-4 h-4" aria-hidden="true" />
                <span>Create Course</span>
              </>
            )}
          </button>
        </section>

        {/* Notice */}
        {notice.text && (
          <div
            className={`p-4 rounded-xl font-body-sm text-body-sm font-medium ${
              notice.type === "error"
                ? "bg-error-container text-on-error-container"
                : "bg-tertiary-fixed text-on-tertiary-fixed"
            }`}
          >
            {notice.text}
          </div>
        )}

        {/* Summary Cards */}
        <section className="grid grid-cols-1 sm:grid-cols-3 gap-space-md">
          <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
            <div>
              <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
                Total Courses
              </p>
              <p className="font-headline-lg text-headline-lg text-on-surface font-bold mt-1">
                {loading ? "—" : courses.length}
              </p>
            </div>
            <div className="w-11 h-11 rounded-lg bg-surface-container flex items-center justify-center text-primary">
              <BookOpen className="w-5 h-5" aria-hidden="true" />
            </div>
          </div>

          <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
            <div>
              <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
                Pending Approval
              </p>
              <p className="font-headline-lg text-headline-lg text-secondary font-bold mt-1">
                {loading ? "—" : pendingCount}
              </p>
            </div>
            <div className="w-11 h-11 rounded-lg bg-secondary-fixed/60 flex items-center justify-center text-secondary">
              <Clock className="w-5 h-5" aria-hidden="true" />
            </div>
          </div>

          <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
            <div>
              <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
                Live Courses
              </p>
              <p className="font-headline-lg text-headline-lg text-tertiary font-bold mt-1">
                {loading ? "—" : liveCount}
              </p>
            </div>
            <div className="w-11 h-11 rounded-lg bg-tertiary-fixed flex items-center justify-center text-tertiary">
              <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
            </div>
          </div>
        </section>

        {/* Simple Create Course Form */}
        {showCreateForm && (
          <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold mb-space-md">
              Create New Course
            </h2>
            <form onSubmit={handleCreateCourse} className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
              <div className="flex flex-col gap-1.5 md:col-span-2">
                <label htmlFor="inst-title" className="font-label-md text-label-md text-on-surface">
                  Course Title <span className="text-error">*</span>
                </label>
                <input
                  id="inst-title"
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Complete JavaScript Mastery"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                />
              </div>

              <div className="flex flex-col gap-1.5 md:col-span-2">
                <label htmlFor="inst-desc" className="font-label-md text-label-md text-on-surface">
                  Description
                </label>
                <textarea
                  id="inst-desc"
                  rows={3}
                  value={shortDescription}
                  onChange={(e) => setShortDescription(e.target.value)}
                  placeholder="Write a short description of what students will learn..."
                  className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25 resize-none"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="inst-price" className="font-label-md text-label-md text-on-surface">
                  Price (BDT) <span className="text-on-surface-variant font-normal">(0 = Free)</span>
                </label>
                <input
                  id="inst-price"
                  type="number"
                  min="0"
                  step="1"
                  value={priceBdt}
                  onChange={(e) => setPriceBdt(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="inst-cat" className="font-label-md text-label-md text-on-surface">
                  Category
                </label>
                <select
                  id="inst-cat"
                  value={categoryId}
                  onChange={(e) => setCategoryId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                >
                  {categories.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5 md:col-span-2">
                <label htmlFor="inst-video" className="font-label-md text-label-md text-on-surface">
                  Video Link (YouTube or Google Drive)
                </label>
                <div className="relative">
                  <Video
                    className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-on-surface-variant"
                    aria-hidden="true"
                  />
                  <input
                    id="inst-video"
                    type="url"
                    value={videoUrl}
                    onChange={(e) => setVideoUrl(e.target.value)}
                    placeholder="https://www.youtube.com/watch?v=... or https://drive.google.com/file/d/..."
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                  />
                </div>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="inst-duration" className="font-label-md text-label-md text-on-surface">
                  Duration (Optional)
                </label>
                <input
                  id="inst-duration"
                  type="text"
                  value={durationLabel}
                  onChange={(e) => setDurationLabel(e.target.value)}
                  placeholder="e.g. 6 Weeks"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                />
              </div>

              <div className="md:col-span-2 flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateForm(false)}
                  className="px-space-md py-2.5 rounded-lg bg-surface-container text-on-surface font-label-md text-label-md font-semibold hover:bg-surface-container-high transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-space-lg py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm disabled:opacity-50"
                >
                  {submitting ? "Submitting..." : "Publish (Send for Admin Approval)"}
                </button>
              </div>
            </form>
          </section>
        )}

        {/* Instructor's Courses List */}
        <section className="flex flex-col gap-space-md">
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
            My Courses
          </h2>

          {loading ? (
            <div className="rounded-xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant font-body-md">
              Loading courses...
            </div>
          ) : courses.length === 0 ? (
            <div className="rounded-xl bg-surface-container-lowest p-space-xl shadow-sm text-center flex flex-col items-center gap-space-md">
              <div className="w-14 h-14 rounded-full bg-surface-container flex items-center justify-center text-on-surface-variant">
                <BookOpen className="w-6 h-6" aria-hidden="true" />
              </div>
              <div>
                <h3 className="font-title-md text-title-md text-on-surface font-bold">
                  No courses created yet
                </h3>
                <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                  Click &ldquo;Create Course&rdquo; to submit your first course for Admin approval.
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
              {courses.map((course) => (
                <article
                  key={course.id}
                  className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col justify-between gap-space-md"
                >
                  <div className="flex flex-col gap-2">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-title-md text-title-md text-on-surface font-bold">
                        {course.title}
                      </h3>
                      {renderStatusBadge(course)}
                    </div>
                    {course.short_description && (
                      <p className="font-body-sm text-body-sm text-on-surface-variant line-clamp-2">
                        {course.short_description}
                      </p>
                    )}
                    <div className="flex flex-wrap items-center gap-3 pt-1 font-label-sm text-label-sm text-on-surface-variant">
                      <span className="font-bold text-primary">
                        {Number(course.price_bdt) === 0
                          ? "Free"
                          : `৳ ${Number(course.price_bdt).toLocaleString()} BDT`}
                      </span>
                      {course.category_name && <span>• {course.category_name}</span>}
                      {course.duration_label && <span>• {course.duration_label}</span>}
                    </div>
                  </div>

                  {course.publish_status === "published" && (
                    <div className="flex items-center justify-end">
                      <Link
                        href={`/course-details?slug=${course.slug}`}
                        className="inline-flex items-center gap-1.5 font-label-sm text-label-sm text-primary font-semibold hover:underline"
                      >
                        <span>View Live Course</span>
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </Link>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </PortalShell>
  );
}
