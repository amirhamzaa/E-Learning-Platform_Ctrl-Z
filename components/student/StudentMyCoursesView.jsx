"use client";

import Link from "next/link";
import { ArrowRight, BookOpen, Compass, PlayCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { PortalShell } from "@/components/dashboard/PortalShell";
import { fetchStudentEnrollments } from "@/lib/api";

export function StudentMyCoursesView() {
  const [enrollments, setEnrollments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetchStudentEnrollments({ page: 1, page_size: 50 })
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

  return (
    <PortalShell activeRole="student" activeNav="courses">
      <div className="flex flex-col gap-space-lg">
        {/* Header */}
        <section>
          <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary tracking-tight">
            My Courses
          </h1>
          <p className="font-body-md text-body-md text-on-surface-variant mt-1">
            All courses you have enrolled in or purchased.
          </p>
        </section>

        {/* Enrolled Courses Grid */}
        {loading ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant font-body-md shadow-sm">
            Loading your courses...
          </div>
        ) : enrollments.length === 0 ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl shadow-sm text-center flex flex-col items-center gap-space-md">
            <div className="w-14 h-14 rounded-full bg-surface-container flex items-center justify-center text-on-surface-variant">
              <BookOpen className="w-6 h-6" aria-hidden="true" />
            </div>
            <div>
              <h2 className="font-title-md text-title-md text-on-surface font-bold">
                You haven&apos;t purchased any courses yet
              </h2>
              <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                Explore our available courses and enroll to start learning.
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-space-md">
            {enrollments.map((item) => {
              const progress = Math.round(Number(item.progress_percent || 0));
              const courseSlug = item.course_slug || "";
              const thumb = item.course_thumbnail || null;

              return (
                <article
                  key={item.id || item.course_id}
                  className="rounded-xl bg-surface-container-lowest overflow-hidden shadow-sm flex flex-col justify-between"
                >
                  <div>
                    <div className="w-full h-40 bg-surface-container flex items-center justify-center overflow-hidden">
                      {thumb ? (
                        <img
                          src={thumb}
                          alt={item.course_title || "Course thumbnail"}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <BookOpen
                          className="w-10 h-10 text-outline"
                          aria-hidden="true"
                        />
                      )}
                    </div>

                    <div className="p-space-md">
                      <h2 className="font-title-md text-title-md text-on-surface font-bold line-clamp-2">
                        {item.course_title || "Enrolled Course"}
                      </h2>
                      {item.last_lesson_title && (
                        <p className="font-body-sm text-body-sm text-on-surface-variant mt-1 truncate">
                          Last lesson: {item.last_lesson_title}
                        </p>
                      )}

                      <div className="mt-space-md">
                        <div className="flex items-center justify-between font-caption text-caption text-on-surface-variant mb-1.5">
                          <span>Progress</span>
                          <span className="font-semibold text-on-surface">
                            {progress}%
                          </span>
                        </div>
                        <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                          <div
                            className="h-full rounded-full bg-primary-container transition-all duration-300"
                            style={{ width: `${progress}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="px-space-md pb-space-md">
                    <Link
                      href={
                        courseSlug
                          ? `/video-learning?course=${courseSlug}`
                          : "/video-learning"
                      }
                      className="w-full inline-flex items-center justify-center gap-2 px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-sm"
                    >
                      <PlayCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Continue Learning</span>
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* Browse Courses Button Below Enrolled Courses */}
        <div className="flex justify-center pt-space-sm">
          <Link
            href="/courses"
            className="inline-flex items-center gap-2 px-space-xl py-3 rounded-xl bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary transition-colors shadow-md"
          >
            <Compass className="w-5 h-5" aria-hidden="true" />
            <span>Browse Courses</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </PortalShell>
  );
}
