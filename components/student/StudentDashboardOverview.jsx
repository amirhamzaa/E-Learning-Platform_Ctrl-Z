"use client";

import Link from "next/link";
import { ArrowRight, BookOpen, CheckCircle2, Compass, PlayCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchStudentEnrollments, getCurrentUser } from "@/lib/api";

export function StudentDashboardOverview() {
  const [user, setUser] = useState(null);
  const [enrollments, setEnrollments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setUser(getCurrentUser());

    let active = true;
    fetchStudentEnrollments({ page: 1, page_size: 20 })
      .then((res) => {
        if (active && Array.isArray(res?.items)) {
          setEnrollments(res.items);
        }
      })
      .catch(() => {
        if (active) setEnrollments([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const averageProgress =
    enrollments.length > 0
      ? Math.round(
          enrollments.reduce((sum, item) => sum + Number(item.progress_percent || 0), 0) /
            enrollments.length
        )
      : 0;

  return (
    <div className="flex flex-col gap-space-lg">
      {/* Simple Welcome Header */}
      <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
        <div>
          <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary tracking-tight">
            Welcome{user?.full_name ? `, ${user.full_name}` : ""}
          </h1>
          <p className="font-body-md text-body-md text-on-surface-variant mt-1">
            View your enrolled courses and continue learning.
          </p>
        </div>

        <Link
          href="/courses"
          className="inline-flex items-center justify-center gap-2 px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm shrink-0"
        >
          <Compass className="w-4 h-4" aria-hidden="true" />
          <span>Browse Courses</span>
        </Link>
      </section>

      {/* Simple Summary Row */}
      <section className="grid grid-cols-1 sm:grid-cols-2 gap-space-md">
        <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
          <div>
            <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
              Enrolled Courses
            </p>
            <p className="font-headline-lg text-headline-lg text-on-surface font-bold mt-1">
              {loading ? "—" : enrollments.length}
            </p>
          </div>
          <div className="w-11 h-11 rounded-lg bg-secondary-fixed/50 flex items-center justify-center text-secondary">
            <BookOpen className="w-5 h-5" aria-hidden="true" />
          </div>
        </div>

        <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm flex items-center justify-between">
          <div>
            <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
              Average Progress
            </p>
            <p className="font-headline-lg text-headline-lg text-on-surface font-bold mt-1">
              {loading ? "—" : `${averageProgress}%`}
            </p>
          </div>
          <div className="w-11 h-11 rounded-lg bg-tertiary-fixed flex items-center justify-center text-tertiary">
            <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
          </div>
        </div>
      </section>

      {/* Enrolled Courses List */}
      <section className="flex flex-col gap-space-md">
        <div className="flex items-center justify-between">
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
            My Courses
          </h2>
          <Link
            href="/courses"
            className="inline-flex items-center gap-1 font-label-sm text-label-sm text-primary hover:underline font-semibold"
          >
            <span>All Courses</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>

        {loading ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant font-body-md">
            Loading your courses...
          </div>
        ) : enrollments.length === 0 ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl shadow-sm text-center flex flex-col items-center gap-space-md">
            <div className="w-14 h-14 rounded-full bg-surface-container flex items-center justify-center text-on-surface-variant">
              <BookOpen className="w-6 h-6" aria-hidden="true" />
            </div>
            <div>
              <h3 className="font-title-md text-title-md text-on-surface font-bold">
                No courses enrolled yet
              </h3>
              <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                Explore available courses and enroll to start learning.
              </p>
            </div>
            <Link
              href="/courses"
              className="inline-flex items-center gap-2 px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm"
            >
              <span>Browse Courses</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
            {enrollments.map((item) => {
              const progress = Math.round(Number(item.progress_percent || 0));
              const courseSlug = item.course_slug || "";
              return (
                <article
                  key={item.id || item.course_id}
                  className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col justify-between gap-space-md"
                >
                  <div>
                    <h3 className="font-title-md text-title-md text-on-surface font-bold">
                      {item.course_title || "Enrolled Course"}
                    </h3>
                    {item.last_lesson_title && (
                      <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                        Last lesson: {item.last_lesson_title}
                      </p>
                    )}

                    <div className="mt-space-md">
                      <div className="flex items-center justify-between font-caption text-caption text-on-surface-variant mb-1.5">
                        <span>Progress</span>
                        <span className="font-semibold text-on-surface">{progress}%</span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                        <div
                          className="h-full rounded-full bg-primary-container transition-all duration-300"
                          style={{ width: `${progress}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <Link
                      href={
                        courseSlug
                          ? `/video-learning?course=${courseSlug}`
                          : "/video-learning"
                      }
                      className="inline-flex items-center gap-2 px-space-md py-2 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm"
                    >
                      <PlayCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Continue Learning</span>
                    </Link>
                    {courseSlug && (
                      <Link
                        href={`/course-details?slug=${courseSlug}`}
                        className="inline-flex items-center px-space-md py-2 rounded-lg bg-surface-container text-on-surface font-label-md text-label-md font-semibold hover:bg-surface-container-high transition-colors"
                      >
                        Details
                      </Link>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
