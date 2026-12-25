"use client";

import Link from "next/link";
import {
  Activity,
  Ban,
  BookOpen,
  CheckCircle2,
  Clock,
  ExternalLink,
  GraduationCap,
  ListVideo,
  PlusCircle,
  Search,
  ShieldCheck,
  Trash2,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  addAdminCourseLesson,
  approveAdminCourse,
  assignCourseInstructor,
  createAdminCourse,
  deleteAdminCourse,
  deleteAdminLesson,
  fetchAdminAuditLogs,
  fetchAdminCourseDetails,
  fetchAdminCourses,
  fetchAdminUsers,
  fetchCourseCategories,
  rejectAdminCourse,
  updateAdminUserRole,
  updateAdminUserStatus,
} from "@/lib/api";

export function AdminDashboardOverview() {
  const [users, setUsers] = useState([]);
  const [courses, setCourses] = useState([]);
  const [categories, setCategories] = useState([]);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState("");
  const [notice, setNotice] = useState({ type: "", text: "" });

  // Search filters
  const [logSearch, setLogSearch] = useState("");
  const [userSearch, setUserSearch] = useState("");

  // Create Course state
  const [showCreateCourse, setShowCreateCourse] = useState(false);
  const [courseTitle, setCourseTitle] = useState("");
  const [courseDesc, setCourseDesc] = useState("");
  const [coursePrice, setCoursePrice] = useState("0");
  const [courseCategoryId, setCourseCategoryId] = useState("");
  const [courseVideoUrl, setCourseVideoUrl] = useState("");
  const [assignInstructorId, setAssignInstructorId] = useState("");

  // Manage Lessons modal state
  const [managingCourse, setManagingCourse] = useState(null);
  const [courseLessons, setCourseLessons] = useState([]);
  const [newLessonTitle, setNewLessonTitle] = useState("");
  const [newLessonUrl, setNewLessonUrl] = useState("");

  const showNotice = (type, text) => {
    setNotice({ type, text });
    setTimeout(() => setNotice({ type: "", text: "" }), 3500);
  };

  const loadAll = async (overrideLogSearch, overrideUserSearch) => {
    setLoading(true);
    try {
      const [usersRes, coursesRes, logsRes, catsRes] = await Promise.allSettled([
        fetchAdminUsers({ page: 1, page_size: 100 }),
        fetchAdminCourses({ page: 1, page_size: 100 }),
        fetchAdminAuditLogs({
          search: overrideLogSearch !== undefined ? overrideLogSearch : logSearch,
          limit: 40,
        }),
        fetchCourseCategories(),
      ]);
      if (usersRes.status === "fulfilled" && Array.isArray(usersRes.value?.items)) {
        const list = usersRes.value.items;
        setUsers(list);
      }
      if (coursesRes.status === "fulfilled" && Array.isArray(coursesRes.value?.items)) {
        setCourses(coursesRes.value.items);
      }
      if (logsRes.status === "fulfilled" && Array.isArray(logsRes.value?.items)) {
        setLogs(logsRes.value.items);
      }
      if (catsRes.status === "fulfilled" && Array.isArray(catsRes.value)) {
        setCategories(catsRes.value);
        if (!courseCategoryId && catsRes.value.length > 0) {
          setCourseCategoryId(String(catsRes.value[0].id));
        }
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSearchLogs = async (event) => {
    event?.preventDefault();
    try {
      const res = await fetchAdminAuditLogs({ search: logSearch.trim(), limit: 50 });
      setLogs(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setLogs([]);
    }
  };

  const handleInspectUserLogs = async (u) => {
    setLogSearch(u.email);
    try {
      const res = await fetchAdminAuditLogs({ actorId: u.id, limit: 50 });
      setLogs(Array.isArray(res?.items) ? res.items : []);
      document.getElementById("activity-logs")?.scrollIntoView({ behavior: "smooth" });
    } catch {
      showNotice("error", "Could not load user activity logs.");
    }
  };

  const handleCreateCourse = async (event) => {
    event.preventDefault();
    if (courseTitle.trim().length < 3) {
      showNotice("error", "Course title must be at least 3 characters.");
      return;
    }
    setBusyKey("create-course");
    try {
      const created = await createAdminCourse({
        title: courseTitle.trim(),
        category_id: courseCategoryId ? Number(courseCategoryId) : undefined,
        short_description: courseDesc.trim() || null,
        description: courseDesc.trim() || null,
        price_bdt: Number(coursePrice) || 0,
      });

      if (created?.id) {
        if (courseVideoUrl.trim()) {
          await addAdminCourseLesson(created.id, {
            title: courseTitle.trim(),
            description: courseDesc.trim() || null,
            video_url: courseVideoUrl.trim(),
          });
        }
        if (assignInstructorId) {
          await assignCourseInstructor(created.id, {
            instructor_id: Number(assignInstructorId),
          }).catch(() => {});
        }
        await approveAdminCourse(created.id);
      }

      setCourseTitle("");
      setCourseDesc("");
      setCoursePrice("0");
      setCourseVideoUrl("");
      setAssignInstructorId("");
      setShowCreateCourse(false);
      showNotice("success", "Course created and published live!");
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to create course.");
    } finally {
      setBusyKey("");
    }
  };

  const handleDeleteCourse = async (course) => {
    if (!window.confirm(`Delete "${course.title}"? This action cannot be undone from the UI.`)) {
      return;
    }
    setBusyKey(`course-${course.id}`);
    try {
      await deleteAdminCourse(course.id);
      showNotice("success", `"${course.title}" deleted.`);
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to delete course.");
    } finally {
      setBusyKey("");
    }
  };

  const handleOpenLessons = async (course) => {
    setManagingCourse(course);
    setCourseLessons([]);
    try {
      const detail = await fetchAdminCourseDetails(course.id);
      const flat = [];
      (detail?.sections || []).forEach((sec) => {
        (sec.lessons || []).forEach((les) => {
          flat.push({ ...les, section_title: sec.title });
        });
      });
      setCourseLessons(flat);
    } catch {
      showNotice("error", "Failed to load course lessons.");
    }
  };

  const handleAddLesson = async (event) => {
    event.preventDefault();
    if (!managingCourse || !newLessonTitle.trim()) return;
    setBusyKey("add-lesson");
    try {
      await addAdminCourseLesson(managingCourse.id, {
        title: newLessonTitle.trim(),
        video_url: newLessonUrl.trim() || null,
      });
      setNewLessonTitle("");
      setNewLessonUrl("");
      showNotice("success", "Lesson added!");
      await handleOpenLessons(managingCourse);
    } catch (err) {
      showNotice("error", err.message || "Failed to add lesson.");
    } finally {
      setBusyKey("");
    }
  };

  const handleDeleteLesson = async (lessonId) => {
    if (!window.confirm("Delete this lesson?")) return;
    setBusyKey(`lesson-${lessonId}`);
    try {
      await deleteAdminLesson(lessonId);
      showNotice("success", "Lesson deleted.");
      if (managingCourse) await handleOpenLessons(managingCourse);
    } catch (err) {
      showNotice("error", err.message || "Failed to delete lesson.");
    } finally {
      setBusyKey("");
    }
  };

  const handleRoleChange = async (user, nextRole) => {
    setBusyKey(`user-${user.id}`);
    try {
      await updateAdminUserRole(user.id, nextRole);
      showNotice(
        "success",
        `${user.email} is now ${nextRole === "instructor" ? "an Instructor" : "a Student"}.`
      );
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to update user role.");
    } finally {
      setBusyKey("");
    }
  };

  const handleStatusToggle = async (user) => {
    const nextStatus = user.status === "suspended" ? "active" : "suspended";
    setBusyKey(`status-${user.id}`);
    try {
      await updateAdminUserStatus(
        user.id,
        nextStatus,
        nextStatus === "suspended" ? "Restricted by Admin" : "Restored by Admin"
      );
      showNotice(
        "success",
        `${user.email} has been ${nextStatus === "suspended" ? "restricted" : "reactivated"}.`
      );
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to update user status.");
    } finally {
      setBusyKey("");
    }
  };

  const handleApproveCourse = async (course) => {
    setBusyKey(`course-${course.id}`);
    try {
      await approveAdminCourse(course.id);
      showNotice("success", `"${course.title}" approved and published live!`);
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to approve course.");
    } finally {
      setBusyKey("");
    }
  };

  const handleRejectCourse = async (course) => {
    setBusyKey(`course-${course.id}`);
    try {
      await rejectAdminCourse(course.id);
      showNotice("success", `"${course.title}" has been rejected.`);
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to reject course.");
    } finally {
      setBusyKey("");
    }
  };

  const instructors = users.filter((u) => u.role === "instructor");
  const filteredUsers = userSearch.trim()
    ? users.filter((u) => {
        const q = userSearch.trim().toLowerCase();
        return (
          (u.email || "").toLowerCase().includes(q) ||
          (u.public_code || "").toLowerCase().includes(q) ||
          (u.profile?.full_name || u.full_name || "").toLowerCase().includes(q)
        );
      })
    : users;

  const pendingCourses = courses.filter(
    (c) =>
      c.approval_status === "pending_review" ||
      (c.publish_status !== "published" && c.approval_status !== "rejected")
  );
  const liveCourses = courses.filter((c) => c.publish_status === "published");

  return (
    <div className="flex flex-col gap-space-lg">
      {/* Header */}
      <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
        <div>
          <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary tracking-tight">
            Admin Dashboard
          </h1>
          <p className="font-body-md text-body-md text-on-surface-variant mt-1">
            Manage courses, lessons, instructors, user restrictions, and activity logs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreateCourse((prev) => !prev)}
          className="inline-flex items-center justify-center gap-2 px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm shrink-0"
        >
          {showCreateCourse ? (
            <>
              <X className="w-4 h-4" aria-hidden="true" />
              <span>Close Form</span>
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

      {/* Simple Summary Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-3 gap-space-md">
        <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
          <div>
            <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
              Total Users
            </p>
            <p className="font-headline-lg text-headline-lg text-on-surface font-bold mt-1">
              {loading ? "—" : users.length}
            </p>
          </div>
          <div className="w-11 h-11 rounded-lg bg-surface-container flex items-center justify-center text-primary">
            <Users className="w-5 h-5" aria-hidden="true" />
          </div>
        </div>

        <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
          <div>
            <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
              Pending Courses
            </p>
            <p className="font-headline-lg text-headline-lg text-secondary font-bold mt-1">
              {loading ? "—" : pendingCourses.length}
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
              {loading ? "—" : liveCourses.length}
            </p>
          </div>
          <div className="w-11 h-11 rounded-lg bg-tertiary-fixed flex items-center justify-center text-tertiary">
            <BookOpen className="w-5 h-5" aria-hidden="true" />
          </div>
        </div>
      </section>

      {/* Create Course Form (Admin) */}
      {showCreateCourse && (
        <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm">
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold mb-space-md">
            Create &amp; Publish Course
          </h2>
          <form onSubmit={handleCreateCourse} className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
            <div className="flex flex-col gap-1.5 md:col-span-2">
              <label htmlFor="adm-title" className="font-label-md text-label-md text-on-surface">
                Course Title *
              </label>
              <input
                id="adm-title"
                type="text"
                required
                value={courseTitle}
                onChange={(e) => setCourseTitle(e.target.value)}
                placeholder="e.g. Python Backend Mastery"
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
              />
            </div>
            <div className="flex flex-col gap-1.5 md:col-span-2">
              <label htmlFor="adm-desc" className="font-label-md text-label-md text-on-surface">
                Description
              </label>
              <textarea
                id="adm-desc"
                rows={2}
                value={courseDesc}
                onChange={(e) => setCourseDesc(e.target.value)}
                placeholder="Short course description..."
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25 resize-none"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adm-price" className="font-label-md text-label-md text-on-surface">
                Price (BDT)
              </label>
              <input
                id="adm-price"
                type="number"
                min="0"
                value={coursePrice}
                onChange={(e) => setCoursePrice(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adm-cat" className="font-label-md text-label-md text-on-surface">
                Category
              </label>
              <select
                id="adm-cat"
                value={courseCategoryId}
                onChange={(e) => setCourseCategoryId(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
              >
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adm-video" className="font-label-md text-label-md text-on-surface">
                First Lesson Video Link (YouTube / Google Drive)
              </label>
              <input
                id="adm-video"
                type="url"
                value={courseVideoUrl}
                onChange={(e) => setCourseVideoUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=..."
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adm-inst" className="font-label-md text-label-md text-on-surface">
                Assign Instructor (Optional)
              </label>
              <select
                id="adm-inst"
                value={assignInstructorId}
                onChange={(e) => setAssignInstructorId(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/25"
              >
                <option value="">— No Instructor —</option>
                {instructors.map((inst) => (
                  <option key={inst.id} value={inst.id}>
                    {inst.profile?.full_name || inst.email} ({inst.email})
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2 flex justify-end gap-2">
              <button
                type="submit"
                disabled={busyKey === "create-course"}
                className="px-space-lg py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary disabled:opacity-50"
              >
                {busyKey === "create-course" ? "Creating..." : "Create & Publish Course"}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Course Approvals & Courses Section */}
      <section
        id="kpi-bento"
        className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md"
      >
        <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
          Courses &amp; Pending Approvals
        </h2>

        {loading ? (
          <p className="text-on-surface-variant font-body-sm">Loading courses...</p>
        ) : courses.length === 0 ? (
          <p className="text-on-surface-variant font-body-sm">No courses found yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-surface-container text-on-surface-variant font-label-sm text-label-sm uppercase">
                  <th className="py-2.5 pr-4">Course</th>
                  <th className="py-2.5 pr-4">Price</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-container">
                {courses.map((course) => {
                  const isLive =
                    course.publish_status === "published" &&
                    course.approval_status === "approved";
                  const isRejected = course.approval_status === "rejected";
                  const isBusy = busyKey === `course-${course.id}`;

                  return (
                    <tr key={course.id} className="font-body-sm text-body-sm">
                      <td className="py-3 pr-4">
                        <p className="font-semibold text-on-surface">{course.title}</p>
                        {course.category_name && (
                          <p className="font-caption text-caption text-on-surface-variant">
                            {course.category_name}
                          </p>
                        )}
                      </td>
                      <td className="py-3 pr-4 font-semibold text-primary whitespace-nowrap">
                        {Number(course.price_bdt) === 0
                          ? "Free"
                          : `৳ ${Number(course.price_bdt).toLocaleString()}`}
                      </td>
                      <td className="py-3 pr-4 whitespace-nowrap">
                        {isLive ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                            Live
                          </span>
                        ) : isRejected ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container font-caption text-caption font-semibold">
                            <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                            Rejected
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-caption text-caption font-semibold">
                            <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                            Pending
                          </span>
                        )}
                      </td>
                      <td className="py-3 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleOpenLessons(course)}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-surface-container text-on-surface font-label-sm text-label-sm font-semibold hover:bg-surface-container-high"
                          >
                            <ListVideo className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>Lessons</span>
                          </button>
                          {!isLive && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleApproveCourse(course)}
                              className="px-2.5 py-1.5 rounded-lg bg-tertiary text-on-tertiary font-label-sm text-label-sm font-semibold hover:opacity-90 disabled:opacity-50"
                            >
                              Approve
                            </button>
                          )}
                          {!isLive && !isRejected && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleRejectCourse(course)}
                              className="px-2.5 py-1.5 rounded-lg bg-surface-container text-error font-label-sm text-label-sm font-semibold hover:bg-error-container disabled:opacity-50"
                            >
                              Reject
                            </button>
                          )}
                          {isLive && (
                            <Link
                              href={`/course-details?slug=${course.slug}`}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-surface-container text-on-surface font-label-sm text-label-sm font-semibold hover:bg-surface-container-high"
                            >
                              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                            </Link>
                          )}
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleDeleteCourse(course)}
                            aria-label="Delete course"
                            className="p-1.5 rounded-lg text-error hover:bg-error-container disabled:opacity-50"
                          >
                            <Trash2 className="w-4 h-4" aria-hidden="true" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Users, Roles & Restriction */}
      <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
            Users &amp; Instructors
          </h2>
          <div className="relative w-full sm:w-72">
            <Search
              className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant"
              aria-hidden="true"
            />
            <input
              type="text"
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
              placeholder="Search name, email, or ID..."
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-surface-container text-on-surface-variant font-label-sm text-label-sm uppercase">
                <th className="py-2.5 pr-4">User</th>
                <th className="py-2.5 pr-4">Role</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-container">
              {filteredUsers.map((u) => {
                const displayName = u.profile?.full_name || u.full_name || u.email;
                const isRestricted = u.status === "suspended";
                return (
                  <tr key={u.id} className="font-body-sm text-body-sm">
                    <td className="py-3 pr-4">
                      <Link
                        href={`/admin/users/${u.id}`}
                        className="text-left hover:underline block"
                      >
                        <p className="font-semibold text-primary">{displayName}</p>
                        <p className="font-caption text-caption text-on-surface-variant">
                          {u.email} • {u.public_code}
                        </p>
                      </Link>
                    </td>
                    <td className="py-3 pr-4 whitespace-nowrap">
                      {u.role === "admin" ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary font-caption text-caption font-semibold">
                          <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                          Admin
                        </span>
                      ) : u.role === "instructor" ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
                          <GraduationCap className="w-3.5 h-3.5" aria-hidden="true" />
                          Instructor
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-surface-container text-on-surface font-caption text-caption font-semibold">
                          Student
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-4 whitespace-nowrap">
                      {isRestricted ? (
                        <span className="px-2 py-0.5 rounded-full bg-error-container text-on-error-container font-caption text-caption font-semibold">
                          Restricted
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
                          Active
                        </span>
                      )}
                    </td>
                    <td className="py-3 text-right whitespace-nowrap">
                      {u.role !== "admin" ? (
                        <div className="inline-flex items-center gap-2">
                          <Link
                            href={`/admin/users/${u.id}`}
                            className="px-2.5 py-1.5 rounded-lg bg-surface-container text-on-surface font-label-sm text-label-sm font-semibold hover:bg-surface-container-high"
                          >
                            View Profile
                          </Link>
                          <button
                            type="button"
                            disabled={busyKey === `user-${u.id}`}
                            onClick={() =>
                              handleRoleChange(u, u.role === "student" ? "instructor" : "student")
                            }
                            className="px-2.5 py-1.5 rounded-lg bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold hover:bg-primary disabled:opacity-50"
                          >
                            {u.role === "student" ? "Make Instructor" : "Make Student"}
                          </button>
                          <button
                            type="button"
                            disabled={busyKey === `status-${u.id}`}
                            onClick={() => handleStatusToggle(u)}
                            className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg font-label-sm text-label-sm font-semibold disabled:opacity-50 ${
                              isRestricted
                                ? "bg-tertiary text-on-tertiary"
                                : "bg-error-container text-on-error-container"
                            }`}
                          >
                            <Ban className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>{isRestricted ? "Unrestrict" : "Restrict"}</span>
                          </button>
                        </div>
                      ) : (
                        <span className="font-caption text-caption text-outline">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* User Activity Logs */}
      <section
        id="activity-logs"
        className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-primary" aria-hidden="true" />
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
              User Activity Logs
            </h2>
          </div>
          <form onSubmit={handleSearchLogs} className="flex items-center gap-2 w-full sm:w-auto">
            <input
              type="text"
              value={logSearch}
              onChange={(e) => setLogSearch(e.target.value)}
              placeholder="Search user ID, name, email, or action..."
              className="w-full sm:w-72 px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
            />
            <button
              type="submit"
              className="px-3.5 py-2 rounded-lg bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold hover:bg-primary"
            >
              Search
            </button>
          </form>
        </div>

        {logs.length === 0 ? (
          <p className="text-on-surface-variant font-body-sm">No matching activity logs found.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-surface-container text-on-surface-variant font-label-sm text-label-sm uppercase">
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Action</th>
                  <th className="py-2 pr-4">IP Address</th>
                  <th className="py-2 pr-4">Device / Browser</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-container">
                {logs.map((log) => (
                  <tr key={log.id} className="font-body-sm text-body-sm">
                    <td className="py-2.5 pr-4 whitespace-nowrap">
                      {log.actor_user_id ? (
                        <Link
                          href={`/admin/users/${log.actor_user_id}`}
                          className="hover:underline block"
                        >
                          <p className="font-semibold text-primary">
                            {log.actor_name || log.actor_email || `User #${log.actor_user_id}`}
                          </p>
                          <p className="font-caption text-caption text-on-surface-variant">
                            {log.actor_role || "system"}
                            {log.actor_public_code ? ` • ${log.actor_public_code}` : ""}
                          </p>
                        </Link>
                      ) : (
                        <>
                          <p className="font-semibold text-on-surface">System</p>
                          <p className="font-caption text-caption text-on-surface-variant">system</p>
                        </>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-caption text-primary font-semibold">
                      {log.action}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-caption text-on-surface-variant whitespace-nowrap">
                      {log.ip_address || "—"}
                    </td>
                    <td className="py-2.5 pr-4 text-caption text-on-surface-variant max-w-xs truncate">
                      {log.user_agent || "—"}
                    </td>
                    <td className="py-2.5 text-caption text-on-surface-variant whitespace-nowrap">
                      {log.created_at ? new Date(log.created_at).toLocaleString() : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Manage Lessons Modal */}
      {managingCourse && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 backdrop-blur-sm p-4"
        >
          <div className="w-full max-w-xl rounded-2xl bg-surface-container-lowest p-space-lg shadow-2xl flex flex-col gap-space-md max-h-[85vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-headline-sm text-headline-sm text-on-surface font-bold">
                  Manage Lessons
                </h3>
                <p className="font-body-sm text-body-sm text-on-surface-variant">
                  {managingCourse.title}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setManagingCourse(null)}
                className="p-1.5 rounded-lg bg-surface-container text-on-surface hover:bg-surface-container-high"
              >
                <X className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleAddLesson} className="flex flex-col gap-2.5 p-3.5 rounded-xl bg-surface-container-low">
              <input
                type="text"
                required
                value={newLessonTitle}
                onChange={(e) => setNewLessonTitle(e.target.value)}
                placeholder="New lesson title"
                className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
              />
              <input
                type="url"
                value={newLessonUrl}
                onChange={(e) => setNewLessonUrl(e.target.value)}
                placeholder="YouTube or Google Drive video URL"
                className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
              />
              <button
                type="submit"
                disabled={busyKey === "add-lesson"}
                className="self-end px-4 py-1.5 rounded-lg bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold hover:bg-primary disabled:opacity-50"
              >
                + Add Lesson
              </button>
            </form>

            <div className="flex flex-col gap-2">
              {courseLessons.length === 0 ? (
                <p className="font-body-sm text-on-surface-variant text-center py-4">
                  No lessons yet.
                </p>
              ) : (
                courseLessons.map((les) => (
                  <div
                    key={les.id}
                    className="flex items-center justify-between gap-3 p-3 rounded-lg bg-surface-container-low"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-on-surface font-body-sm truncate">
                        {les.title}
                      </p>
                      {les.video_url && (
                        <p className="font-caption text-caption text-on-surface-variant truncate">
                          {les.video_url}
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      disabled={busyKey === `lesson-${les.id}`}
                      onClick={() => handleDeleteLesson(les.id)}
                      className="p-1.5 rounded-lg text-error hover:bg-error-container shrink-0"
                    >
                      <Trash2 className="w-4 h-4" aria-hidden="true" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
