"use client";

import Link from "next/link";
import { CategoryManager } from "@/components/common/CategoryManager";
import { UpcomingBatchManager } from "@/components/common/UpcomingBatchManager";
import {
  Activity,
  Ban,
  BookOpen,
  CheckCircle2,
  Clock,
  ExternalLink,
  GraduationCap,
  ImageIcon,
  ListVideo,
  Pencil,
  PlusCircle,
  Search,
  ShieldCheck,
  Trash2,
  Upload,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  addAdminCourseLesson,
  approveAdminCourse,
  assignCourseInstructor,
  createAdminCourse,
  deleteAdminCourse,
  deleteAdminLesson,
  deleteHeroSlide,
  fetchAdminAuditLogs,
  fetchAdminCourseDetails,
  fetchAdminCourses,
  fetchAdminUsers,
  fetchCourseCategories,
  fetchHeroSlides,
  rejectAdminCourse,
  updateAdminCourse,
  updateAdminUserRole,
  updateAdminUserStatus,
  uploadHeroSlide,
  uploadHeroSlidesBatch,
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

  // Edit Course modal state
  const [editingCourse, setEditingCourse] = useState(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editPrice, setEditPrice] = useState("0");
  const [editCategoryId, setEditCategoryId] = useState("");
  const [editDuration, setEditDuration] = useState("");

  // Hero Slider state
  const [heroSlides, setHeroSlides] = useState([]);
  const [pendingSlides, setPendingSlides] = useState([]); // [{ id, file, previewUrl }]
  const [sliderNotice, setSliderNotice] = useState({ type: "", text: "" });
  const slideInputRef = useRef(null);

  const loadHeroSlides = async () => {
    try {
      const res = await fetchHeroSlides();
      setHeroSlides(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setHeroSlides([]);
    }
  };

  const compressSlideImage = (file) =>
    new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => {
        if (typeof reader.result !== "string") {
          resolve({ file, previewUrl: URL.createObjectURL(file) });
          return;
        }
        const img = new window.Image();
        img.onload = () => {
          const maxDim = 1200;
          let { width, height } = img;
          if (width > maxDim || height > maxDim) {
            if (width > height) {
              height = Math.round((height * maxDim) / width);
              width = maxDim;
            } else {
              width = Math.round((width * maxDim) / height);
              height = maxDim;
            }
          }
          const canvas = document.createElement("canvas");
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, width, height);
          canvas.toBlob(
            (blob) => {
              if (!blob) {
                resolve({ file, previewUrl: reader.result });
                return;
              }
              const compressedFile = new File(
                [blob],
                `${file.name.replace(/\.[^.]+$/, "")}.jpg`,
                { type: "image/jpeg" }
              );
              resolve({ file: compressedFile, previewUrl: canvas.toDataURL("image/jpeg", 0.78) });
            },
            "image/jpeg",
            0.82
          );
        };
        img.onerror = () => resolve({ file, previewUrl: reader.result });
        img.src = reader.result;
      };
      reader.onerror = () => resolve({ file, previewUrl: URL.createObjectURL(file) });
      reader.readAsDataURL(file);
    });

  const handleSelectSlides = async (event) => {
    const selected = Array.from(event.target.files || []);
    if (selected.length === 0) return;

    const prepared = await Promise.all(
      selected.map(async (file, idx) => {
        const result = await compressSlideImage(file);
        return {
          id: `${Date.now()}-${idx}-${Math.random().toString(36).slice(2, 6)}`,
          file: result.file,
          previewUrl: result.previewUrl,
        };
      })
    );
    setPendingSlides((prev) => [...prev, ...prepared]);
    if (slideInputRef.current) slideInputRef.current.value = "";
  };

  const handleRemovePendingSlide = (tempId) => {
    setPendingSlides((prev) => prev.filter((item) => item.id !== tempId));
  };

  const handlePublishSlides = async () => {
    if (pendingSlides.length === 0) return;
    setBusyKey("upload-slide");
    setSliderNotice({ type: "", text: "" });
    try {
      const files = pendingSlides.map((item) => item.file);
      const res = await uploadHeroSlidesBatch(files);
      setHeroSlides(Array.isArray(res?.items) ? res.items : []);
      setPendingSlides([]);
      const okMsg = `Successfully added ${files.length} image(s) to homepage slider!`;
      setSliderNotice({ type: "success", text: okMsg });
      showNotice("success", okMsg);
    } catch (err) {
      const errMsg = err.message || "Failed to publish slider images. Please check backend.";
      setSliderNotice({ type: "error", text: errMsg });
      showNotice("error", errMsg);
    } finally {
      setBusyKey("");
    }
  };

  const handleOpenEditCourse = (course) => {
    setEditingCourse(course);
    setEditTitle(course.title || "");
    setEditDesc(course.short_description || course.description || "");
    setEditPrice(String(course.price_bdt ?? 0));
    setEditCategoryId(course.category_id ? String(course.category_id) : "");
    setEditDuration(course.duration_label || "");
  };

  const handleSaveEditCourse = async (event) => {
    event.preventDefault();
    if (!editingCourse || editTitle.trim().length < 3) {
      showNotice("error", "Course title must be at least 3 characters.");
      return;
    }
    setBusyKey("edit-course");
    try {
      await updateAdminCourse(editingCourse.id, {
        title: editTitle.trim(),
        short_description: editDesc.trim() || null,
        description: editDesc.trim() || null,
        price_bdt: Number(editPrice) || 0,
        category_id: editCategoryId ? Number(editCategoryId) : undefined,
        duration_label: editDuration.trim() || null,
      });
      setEditingCourse(null);
      showNotice("success", "Course updated successfully!");
      await loadAll();
    } catch (err) {
      showNotice("error", err.message || "Failed to update course.");
    } finally {
      setBusyKey("");
    }
  };

  const handleUploadSlide = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusyKey("upload-slide");
    try {
      const res = await uploadHeroSlide(file);
      setHeroSlides(Array.isArray(res?.items) ? res.items : []);
      showNotice("success", "Slider image uploaded! It is now live on the homepage.");
    } catch (err) {
      showNotice("error", err.message || "Failed to upload slider image.");
    } finally {
      setBusyKey("");
      if (slideInputRef.current) slideInputRef.current.value = "";
    }
  };

  const handleDeleteSlide = async (slideId) => {
    if (!window.confirm("Remove this image from homepage slider?")) return;
    setBusyKey(`slide-${slideId}`);
    try {
      const res = await deleteHeroSlide(slideId);
      setHeroSlides(Array.isArray(res?.items) ? res.items : []);
      showNotice("success", "Slider image removed.");
    } catch (err) {
      showNotice("error", err.message || "Failed to remove slider image.");
    } finally {
      setBusyKey("");
    }
  };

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
    loadHeroSlides();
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
                            onClick={() => handleOpenEditCourse(course)}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-surface-container text-primary font-label-sm text-label-sm font-semibold hover:bg-surface-container-high"
                          >
                            <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>Edit</span>
                          </button>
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
          <div className="max-h-72 overflow-y-auto overflow-x-auto pr-1 rounded-lg border border-surface-container">
            <table className="w-full text-left border-collapse">
              <thead className="sticky top-0 bg-surface-container-lowest z-10 shadow-[0_1px_0_0_rgba(0,0,0,0.06)]">
                <tr className="border-b border-surface-container text-on-surface-variant font-label-sm text-label-sm uppercase">
                  <th className="py-2 pl-2 pr-4">User</th>
                  <th className="py-2 pr-4">Action</th>
                  <th className="py-2 pr-4">IP Address</th>
                  <th className="py-2 pr-4">Device / Browser</th>
                  <th className="py-2 pr-2">Time</th>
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

      {/* Course Categories (Create & Delete) */}
      <CategoryManager
        mode="admin"
        onCategoriesChange={(list) => {
          setCategories(list);
          if (!courseCategoryId && list.length > 0) setCourseCategoryId(String(list[0].id));
        }}
      />

      {/* Homepage Hero Slider Manager */}
      <UpcomingBatchManager mode="admin" />

      <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ImageIcon className="w-5 h-5 text-primary" aria-hidden="true" />
            <div>
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
                Homepage Hero Slider
              </h2>
              <p className="font-caption text-caption text-on-surface-variant">
                Upload images to show in the auto-sliding banner on the homepage.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={slideInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              multiple
              onChange={handleSelectSlides}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => slideInputRef.current?.click()}
              className="inline-flex items-center gap-2 px-space-md py-2 rounded-lg bg-surface-container text-on-surface font-label-sm font-semibold hover:bg-surface-container-high"
            >
              <PlusCircle className="w-4 h-4" aria-hidden="true" />
              <span>{pendingSlides.length > 0 ? "Add More Images" : "Select Images"}</span>
            </button>
            {pendingSlides.length > 0 && (
              <button
                type="button"
                disabled={busyKey === "upload-slide"}
                onClick={handlePublishSlides}
                className="inline-flex items-center gap-2 px-space-md py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary disabled:opacity-50"
              >
                <Upload className="w-4 h-4" aria-hidden="true" />
                <span>
                  {busyKey === "upload-slide"
                    ? "Publishing..."
                    : `Publish Slider (${pendingSlides.length})`}
                </span>
              </button>
            )}
          </div>
        </div>

        {/* Inline Slider Notification */}
        {sliderNotice.text && (
          <div
            className={`p-3.5 rounded-xl font-body-sm font-semibold flex items-center gap-2 ${
              sliderNotice.type === "error"
                ? "bg-error-container text-on-error-container"
                : "bg-tertiary-fixed text-on-tertiary-fixed"
            }`}
          >
            {sliderNotice.type === "error" ? (
              <XCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
            )}
            <span>{sliderNotice.text}</span>
          </div>
        )}

        {/* Queued / Selected Images Preview (Before Publish) */}
        {pendingSlides.length > 0 && (
          <div className="p-3.5 rounded-xl bg-secondary-fixed/30 flex flex-col gap-2.5">
            <p className="font-label-sm font-semibold text-on-surface">
              Selected Images Ready to Publish ({pendingSlides.length})
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
              {pendingSlides.map((item, idx) => (
                <div
                  key={item.id}
                  className="relative rounded-xl overflow-hidden bg-surface-container-low aspect-[4/5] shadow-sm"
                >
                  <img
                    src={item.previewUrl}
                    alt={`Selected Slide ${idx + 1}`}
                    className="w-full h-full object-cover"
                  />
                  <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full bg-primary-container text-on-primary text-[11px] font-semibold">
                    Draft #{idx + 1}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleRemovePendingSlide(item.id)}
                    aria-label="Remove selected image"
                    className="absolute top-2 right-2 p-1 rounded-full bg-black/70 text-white hover:bg-error"
                  >
                    <X className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Currently Published Slides */}
        <div className="flex flex-col gap-2">
          {heroSlides.length > 0 && (
            <p className="font-label-sm font-semibold text-on-surface-variant">
              Published Live Slides ({heroSlides.length})
            </p>
          )}
          {heroSlides.length === 0 ? (
            <p className="font-body-sm text-on-surface-variant">
              No custom slider images published yet. Select one or more images and click &ldquo;Publish Slider&rdquo;.
            </p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
              {heroSlides.map((slide, idx) => (
                <div
                  key={slide.id}
                  className="relative rounded-xl overflow-hidden bg-surface-container-low aspect-[4/5] shadow-sm group"
                >
                  <img
                    src={slide.url}
                    alt={`Hero Slide ${idx + 1}`}
                    className="w-full h-full object-cover"
                  />
                  <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full bg-black/60 text-white text-[11px] font-semibold">
                    #{idx + 1}
                  </span>
                  <button
                    type="button"
                    disabled={busyKey === `slide-${slide.id}`}
                    onClick={() => handleDeleteSlide(slide.id)}
                    aria-label="Delete slider image"
                    className="absolute top-2 right-2 p-1.5 rounded-full bg-error text-on-error shadow-md hover:opacity-90 disabled:opacity-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Edit Course Modal */}
      {editingCourse && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 backdrop-blur-sm p-4"
        >
          <div className="w-full max-w-lg rounded-2xl bg-surface-container-lowest p-space-lg shadow-2xl flex flex-col gap-space-md">
            <div className="flex items-start justify-between gap-2">
              <h3 className="font-headline-sm text-headline-sm text-on-surface font-bold">
                Edit Course
              </h3>
              <button
                type="button"
                onClick={() => setEditingCourse(null)}
                className="p-1.5 rounded-lg bg-surface-container text-on-surface hover:bg-surface-container-high"
              >
                <X className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>
            <form onSubmit={handleSaveEditCourse} className="flex flex-col gap-3">
              <div className="flex flex-col gap-1">
                <label className="font-label-sm font-semibold text-on-surface">Course Title *</label>
                <input
                  type="text"
                  required
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label className="font-label-sm font-semibold text-on-surface">Description</label>
                <textarea
                  rows={3}
                  value={editDesc}
                  onChange={(e) => setEditDesc(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25 resize-none"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="flex flex-col gap-1">
                  <label className="font-label-sm font-semibold text-on-surface">Price (BDT)</label>
                  <input
                    type="number"
                    min="0"
                    value={editPrice}
                    onChange={(e) => setEditPrice(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label className="font-label-sm font-semibold text-on-surface">Category</label>
                  <select
                    value={editCategoryId}
                    onChange={(e) => setEditCategoryId(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                  >
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex flex-col gap-1">
                <label className="font-label-sm font-semibold text-on-surface">Duration</label>
                <input
                  type="text"
                  value={editDuration}
                  onChange={(e) => setEditDuration(e.target.value)}
                  placeholder="e.g. 6 Weeks"
                  className="w-full px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingCourse(null)}
                  className="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-sm font-semibold hover:bg-surface-container-high"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busyKey === "edit-course"}
                  className="px-4 py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary disabled:opacity-50"
                >
                  {busyKey === "edit-course" ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
