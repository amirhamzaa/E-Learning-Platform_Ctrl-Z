"use client";

import Link from "next/link";
import {
  Activity,
  ArrowLeft,
  Ban,
  BookOpen,
  Calendar,
  CheckCircle2,
  Clock,
  CreditCard,
  GraduationCap,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { AdminDashboardShell } from "@/components/admin/AdminDashboardShell";
import {
  fetchAdminUserDetails,
  updateAdminUserRole,
  updateAdminUserStatus,
} from "@/lib/api";

function fmtDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

export function AdminUserDetailView({ userId }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAdminUserDetails(userId);
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load user details.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (userId) load();
  }, [userId]);

  const handleRoleToggle = async () => {
    if (!data?.user) return;
    const nextRole = data.user.role === "student" ? "instructor" : "student";
    setBusy(true);
    try {
      await updateAdminUserRole(data.user.id, nextRole);
      setNotice(`Role updated to ${nextRole}.`);
      await load();
    } catch (err) {
      setError(err.message || "Failed to update role.");
    } finally {
      setBusy(false);
    }
  };

  const handleStatusToggle = async () => {
    if (!data?.user) return;
    const nextStatus = data.user.status === "suspended" ? "active" : "suspended";
    setBusy(true);
    try {
      await updateAdminUserStatus(
        data.user.id,
        nextStatus,
        nextStatus === "suspended" ? "Restricted by Admin" : "Restored by Admin"
      );
      setNotice(`Account status updated to ${nextStatus}.`);
      await load();
    } catch (err) {
      setError(err.message || "Failed to update status.");
    } finally {
      setBusy(false);
    }
  };

  const user = data?.user;

  return (
    <AdminDashboardShell>
      <div className="flex flex-col gap-space-lg">
        <div>
          <Link
            href="/admin/dashboard"
            className="inline-flex items-center gap-1.5 font-label-md text-label-md text-primary hover:underline font-semibold"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
        </div>

        {notice && (
          <div className="p-3.5 rounded-xl bg-tertiary-fixed text-on-tertiary-fixed font-body-sm font-medium">
            {notice}
          </div>
        )}
        {error && (
          <div className="p-3.5 rounded-xl bg-error-container text-on-error-container font-body-sm font-medium">
            {error}
          </div>
        )}

        {loading ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant">
            Loading user profile...
          </div>
        ) : !user ? (
          <div className="rounded-xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant">
            User not found.
          </div>
        ) : (
          <>
            {/* Profile Summary Card */}
            <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-space-md">
              <div className="flex flex-col gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary tracking-tight">
                    {user.full_name}
                  </h1>
                  <span className="px-2.5 py-0.5 rounded-full bg-surface-container font-mono text-caption font-semibold text-on-surface-variant">
                    {user.public_code}
                  </span>
                  {user.role === "admin" ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary font-caption font-semibold">
                      <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                      Admin
                    </span>
                  ) : user.role === "instructor" ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption font-semibold">
                      <GraduationCap className="w-3.5 h-3.5" aria-hidden="true" />
                      Instructor
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-caption font-semibold">
                      Student
                    </span>
                  )}
                  <span
                    className={`px-2.5 py-0.5 rounded-full font-caption font-semibold ${
                      user.status === "suspended"
                        ? "bg-error-container text-on-error-container"
                        : "bg-tertiary-fixed text-on-tertiary-fixed"
                    }`}
                  >
                    {user.status === "suspended" ? "Restricted" : user.status}
                  </span>
                </div>
                <p className="font-body-md text-on-surface-variant">
                  {user.email}
                  {user.phone ? ` • ${user.phone}` : ""}
                </p>
                {user.headline && (
                  <p className="font-body-sm text-on-surface-variant">{user.headline}</p>
                )}
              </div>

              {user.role !== "admin" && (
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleRoleToggle}
                    className="px-4 py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary disabled:opacity-50"
                  >
                    {user.role === "student" ? "Assign as Instructor" : "Switch to Student"}
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleStatusToggle}
                    className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg font-label-sm font-semibold disabled:opacity-50 ${
                      user.status === "suspended"
                        ? "bg-tertiary text-on-tertiary"
                        : "bg-error-container text-on-error-container"
                    }`}
                  >
                    <Ban className="w-4 h-4" aria-hidden="true" />
                    <span>{user.status === "suspended" ? "Unrestrict" : "Restrict Account"}</span>
                  </button>
                </div>
              )}
            </section>

            {/* Key Account Timeline Cards */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-md">
              <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
                <p className="font-caption text-on-surface-variant uppercase flex items-center gap-1.5">
                  <Calendar className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
                  Account Created
                </p>
                <p className="font-body-sm font-semibold text-on-surface mt-1">
                  {fmtDate(user.created_at)}
                </p>
              </div>
              <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
                <p className="font-caption text-on-surface-variant uppercase flex items-center gap-1.5">
                  <GraduationCap className="w-3.5 h-3.5 text-tertiary" aria-hidden="true" />
                  Last Role Change
                </p>
                <p className="font-body-sm font-semibold text-on-surface mt-1">
                  {user.last_role_change_at ? fmtDate(user.last_role_change_at) : "Never changed"}
                </p>
              </div>
              <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
                <p className="font-caption text-on-surface-variant uppercase flex items-center gap-1.5">
                  <BookOpen className="w-3.5 h-3.5 text-secondary" aria-hidden="true" />
                  Courses Created / Enrolled
                </p>
                <p className="font-headline-sm font-bold text-on-surface mt-1">
                  {data.created_courses.length} / {data.enrollments.length}
                </p>
              </div>
              <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
                <p className="font-caption text-on-surface-variant uppercase flex items-center gap-1.5">
                  <CreditCard className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
                  Payments / Refunds
                </p>
                <p className="font-headline-sm font-bold text-on-surface mt-1">
                  {data.payments.length} / {data.refunds.length}
                </p>
              </div>
            </section>

            {/* Created Courses */}
            <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
              <h2 className="font-headline-sm text-on-surface font-bold">
                Created / Assigned Courses ({data.created_courses.length})
              </h2>
              {data.created_courses.length === 0 ? (
                <p className="font-body-sm text-on-surface-variant">No courses created yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-surface-container text-on-surface-variant font-label-sm uppercase">
                        <th className="py-2 pr-4">Course</th>
                        <th className="py-2 pr-4">Price</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2">Created</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-container">
                      {data.created_courses.map((c) => (
                        <tr key={c.id} className="font-body-sm">
                          <td className="py-2.5 pr-4 font-semibold text-on-surface">
                            <Link href={`/course-details?slug=${c.slug}`} className="hover:underline">
                              {c.title}
                            </Link>
                          </td>
                          <td className="py-2.5 pr-4 text-primary font-semibold">
                            {c.price_bdt === 0 ? "Free" : `৳ ${c.price_bdt.toLocaleString()}`}
                          </td>
                          <td className="py-2.5 pr-4">
                            {c.publish_status === "published" ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed text-caption font-semibold">
                                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                                Live
                              </span>
                            ) : c.approval_status === "rejected" ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-error-container text-on-error-container text-caption font-semibold">
                                <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                                Rejected
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-caption font-semibold">
                                <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                                Pending
                              </span>
                            )}
                          </td>
                          <td className="py-2.5 text-caption text-on-surface-variant">
                            {fmtDate(c.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {/* Enrolled Courses */}
            <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
              <h2 className="font-headline-sm text-on-surface font-bold">
                Enrolled Courses ({data.enrollments.length})
              </h2>
              {data.enrollments.length === 0 ? (
                <p className="font-body-sm text-on-surface-variant">Not enrolled in any courses yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-surface-container text-on-surface-variant font-label-sm uppercase">
                        <th className="py-2 pr-4">Course</th>
                        <th className="py-2 pr-4">Source</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4">Progress</th>
                        <th className="py-2">Enrolled At</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-container">
                      {data.enrollments.map((e) => (
                        <tr key={e.id} className="font-body-sm">
                          <td className="py-2.5 pr-4 font-semibold text-on-surface">{e.course_title}</td>
                          <td className="py-2.5 pr-4 text-caption text-on-surface-variant">{e.access_source}</td>
                          <td className="py-2.5 pr-4 text-caption font-semibold">{e.status}</td>
                          <td className="py-2.5 pr-4 font-semibold">{Math.round(e.progress_percent)}%</td>
                          <td className="py-2.5 text-caption text-on-surface-variant">{fmtDate(e.enrolled_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {/* Payments & Refund / Cancellation History */}
            <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
              <h2 className="font-headline-sm text-on-surface font-bold">
                Payment &amp; Refund History
              </h2>
              {data.payments.length === 0 && data.refunds.length === 0 ? (
                <p className="font-body-sm text-on-surface-variant">No payment or refund records found.</p>
              ) : (
                <div className="flex flex-col gap-4">
                  {data.payments.length > 0 && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left border-collapse">
                        <thead>
                          <tr className="border-b border-surface-container text-on-surface-variant font-label-sm uppercase">
                            <th className="py-2 pr-4">Order #</th>
                            <th className="py-2 pr-4">Course</th>
                            <th className="py-2 pr-4">Amount</th>
                            <th className="py-2 pr-4">Gateway</th>
                            <th className="py-2 pr-4">Status</th>
                            <th className="py-2">Date</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-surface-container">
                          {data.payments.map((p) => (
                            <tr key={p.id} className="font-body-sm">
                              <td className="py-2.5 pr-4 font-mono text-caption">{p.order_number}</td>
                              <td className="py-2.5 pr-4 font-semibold text-on-surface">{p.course_title}</td>
                              <td className="py-2.5 pr-4 font-semibold text-primary">
                                {p.currency} {p.amount.toLocaleString()}
                              </td>
                              <td className="py-2.5 pr-4 text-caption uppercase">{p.gateway}</td>
                              <td className="py-2.5 pr-4 text-caption font-semibold">{p.status}</td>
                              <td className="py-2.5 text-caption text-on-surface-variant">
                                {fmtDate(p.paid_at || p.created_at)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {data.refunds.length > 0 && (
                    <div className="pt-2">
                      <h3 className="font-title-md font-bold text-on-surface mb-2">
                        Refunds / Cancellations ({data.refunds.length})
                      </h3>
                      <div className="space-y-2">
                        {data.refunds.map((r) => (
                          <div key={r.id} className="p-3 rounded-lg bg-surface-container-low font-body-sm flex flex-wrap justify-between gap-2">
                            <div>
                              <p className="font-semibold text-on-surface">{r.course_title}</p>
                              <p className="text-caption text-on-surface-variant">{r.reason}</p>
                            </div>
                            <div className="text-right">
                              <p className="font-semibold text-error">৳ {r.amount.toLocaleString()}</p>
                              <p className="text-caption text-on-surface-variant">
                                {r.status} • {fmtDate(r.requested_at)}
                              </p>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </section>

            {/* Full Activity Logs for this User */}
            <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
              <div className="flex items-center gap-2">
                <Activity className="w-5 h-5 text-primary" aria-hidden="true" />
                <h2 className="font-headline-sm text-on-surface font-bold">
                  Activity Logs ({data.activity_logs.length})
                </h2>
              </div>
              {data.activity_logs.length === 0 ? (
                <p className="font-body-sm text-on-surface-variant">No activity recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-surface-container text-on-surface-variant font-label-sm uppercase">
                        <th className="py-2 pr-4">Action</th>
                        <th className="py-2 pr-4">Role</th>
                        <th className="py-2 pr-4">IP Address</th>
                        <th className="py-2 pr-4">Device / Browser</th>
                        <th className="py-2">Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-container">
                      {data.activity_logs.map((log) => (
                        <tr key={log.id} className="font-body-sm">
                          <td className="py-2 pr-4 font-mono text-caption text-primary font-semibold">
                            {log.action}
                          </td>
                          <td className="py-2 pr-4 text-caption text-on-surface-variant">
                            {log.actor_role || "system"}
                          </td>
                          <td className="py-2 pr-4 font-mono text-caption text-on-surface-variant whitespace-nowrap">
                            {log.ip_address || "—"}
                          </td>
                          <td className="py-2 pr-4 text-caption text-on-surface-variant max-w-xs truncate">
                            {log.user_agent || "—"}
                          </td>
                          <td className="py-2 text-caption text-on-surface-variant whitespace-nowrap">
                            {fmtDate(log.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </AdminDashboardShell>
  );
}
