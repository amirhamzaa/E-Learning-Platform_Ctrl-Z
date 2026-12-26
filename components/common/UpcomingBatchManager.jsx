"use client";

import { Calendar, CheckCircle2, Clock, PlusCircle, Trash2, X, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import {
  approveAdminUpcomingBatch,
  createAdminUpcomingBatch,
  createInstructorUpcomingBatch,
  deleteAdminUpcomingBatch,
  fetchAdminUpcomingBatches,
  fetchInstructorUpcomingBatches,
  rejectAdminUpcomingBatch,
} from "@/lib/api";

export function UpcomingBatchManager({ mode = "instructor" }) {
  const isAdmin = mode === "admin";
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [busyKey, setBusyKey] = useState("");
  const [notice, setNotice] = useState({ type: "", text: "" });

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [startsIn, setStartsIn] = useState("Starts in 7 Days");
  const [schedule, setSchedule] = useState("Sat & Tue, 8:00 PM");
  const [modeLabel, setModeLabel] = useState("Live Zoom");
  const [seatsTotal, setSeatsTotal] = useState("25");
  const [seatsFilled, setSeatsFilled] = useState("0");

  const loadBatches = async () => {
    setLoading(true);
    try {
      const res = isAdmin
        ? await fetchAdminUpcomingBatches()
        : await fetchInstructorUpcomingBatches();
      setBatches(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setBatches([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBatches();
  }, [isAdmin]);

  const showMsg = (type, text) => {
    setNotice({ type, text });
    setTimeout(() => setNotice({ type: "", text: "" }), 4000);
  };

  const handleCreate = async (event) => {
    event.preventDefault();
    if (title.trim().length < 3) {
      showMsg("error", "Batch title must be at least 3 characters.");
      return;
    }
    setBusyKey("create");
    try {
      const payload = {
        title: title.trim(),
        description: description.trim() || null,
        starts_in: startsIn.trim() || "Starts Soon",
        schedule: schedule.trim() || "TBA",
        mode: modeLabel.trim() || "Live Zoom",
        seats_total: Math.max(1, Number(seatsTotal) || 25),
        seats_filled: Math.max(0, Number(seatsFilled) || 0),
      };
      const res = isAdmin
        ? await createAdminUpcomingBatch(payload)
        : await createInstructorUpcomingBatch(payload);

      setBatches(Array.isArray(res?.items) ? res.items : []);
      setTitle("");
      setDescription("");
      setShowForm(false);
      showMsg(
        "success",
        isAdmin
          ? "Upcoming batch created and published live!"
          : "Upcoming batch submitted! It will go live after Admin approval."
      );
    } catch (err) {
      showMsg("error", err.message || "Failed to create upcoming batch.");
    } finally {
      setBusyKey("");
    }
  };

  const handleApprove = async (batch) => {
    setBusyKey(batch.id);
    try {
      const res = await approveAdminUpcomingBatch(batch.id);
      setBatches(Array.isArray(res?.items) ? res.items : []);
      showMsg("success", `"${batch.title}" approved and published live!`);
    } catch (err) {
      showMsg("error", err.message || "Failed to approve batch.");
    } finally {
      setBusyKey("");
    }
  };

  const handleReject = async (batch) => {
    setBusyKey(batch.id);
    try {
      const res = await rejectAdminUpcomingBatch(batch.id);
      setBatches(Array.isArray(res?.items) ? res.items : []);
      showMsg("success", `"${batch.title}" rejected.`);
    } catch (err) {
      showMsg("error", err.message || "Failed to reject batch.");
    } finally {
      setBusyKey("");
    }
  };

  const handleDelete = async (batch) => {
    if (!window.confirm(`Delete "${batch.title}"?`)) return;
    setBusyKey(batch.id);
    try {
      const res = await deleteAdminUpcomingBatch(batch.id);
      setBatches(Array.isArray(res?.items) ? res.items : []);
      showMsg("success", `"${batch.title}" deleted.`);
    } catch (err) {
      showMsg("error", err.message || "Failed to delete batch.");
    } finally {
      setBusyKey("");
    }
  };

  return (
    <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Calendar className="w-5 h-5 text-primary" aria-hidden="true" />
          <div>
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
              Upcoming Live Batches
            </h2>
            <p className="font-caption text-caption text-on-surface-variant">
              {isAdmin
                ? "Create live batches directly or approve/reject batches submitted by instructors."
                : "Submit an upcoming batch. It appears on the homepage after Admin approval."}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="inline-flex items-center justify-center gap-2 px-space-md py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary shrink-0"
        >
          {showForm ? (
            <>
              <X className="w-4 h-4" aria-hidden="true" />
              <span>Cancel</span>
            </>
          ) : (
            <>
              <PlusCircle className="w-4 h-4" aria-hidden="true" />
              <span>{isAdmin ? "Create Batch" : "Post Upcoming Batch"}</span>
            </>
          )}
        </button>
      </div>

      {notice.text && (
        <div
          className={`p-3.5 rounded-xl font-body-sm font-semibold flex items-center gap-2 ${
            notice.type === "error"
              ? "bg-error-container text-on-error-container"
              : "bg-tertiary-fixed text-on-tertiary-fixed"
          }`}
        >
          {notice.type === "error" ? (
            <XCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
          )}
          <span>{notice.text}</span>
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 rounded-xl bg-surface-container-low"
        >
          <div className="flex flex-col gap-1 md:col-span-2">
            <label className="font-label-sm font-semibold text-on-surface">Batch Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Cyber Security & Ethical Hacking Masterclass"
              className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1 md:col-span-2">
            <label className="font-label-sm font-semibold text-on-surface">Short Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief overview of what this live batch covers..."
              className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none resize-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="font-label-sm font-semibold text-on-surface">Starts In Badge</label>
            <input
              type="text"
              value={startsIn}
              onChange={(e) => setStartsIn(e.target.value)}
              placeholder="Starts in 4 Days"
              className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="font-label-sm font-semibold text-on-surface">Schedule</label>
            <input
              type="text"
              value={schedule}
              onChange={(e) => setSchedule(e.target.value)}
              placeholder="Sun & Wed, 8:00 PM"
              className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="font-label-sm font-semibold text-on-surface">Delivery Mode</label>
            <input
              type="text"
              value={modeLabel}
              onChange={(e) => setModeLabel(e.target.value)}
              placeholder="Live Zoom + Lab"
              className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div className="flex flex-col gap-1">
              <label className="font-label-sm font-semibold text-on-surface">Total Seats</label>
              <input
                type="number"
                min="1"
                value={seatsTotal}
                onChange={(e) => setSeatsTotal(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label-sm font-semibold text-on-surface">Filled Seats</label>
              <input
                type="number"
                min="0"
                value={seatsFilled}
                onChange={(e) => setSeatsFilled(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-container-lowest text-on-surface font-body-sm focus:outline-none"
              />
            </div>
          </div>
          <div className="md:col-span-2 flex justify-end pt-1">
            <button
              type="submit"
              disabled={busyKey === "create"}
              className="px-space-lg py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary disabled:opacity-50"
            >
              {busyKey === "create"
                ? "Submitting..."
                : isAdmin
                ? "Create & Publish Live"
                : "Submit for Admin Approval"}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="font-body-sm text-on-surface-variant">Loading upcoming batches...</p>
      ) : batches.length === 0 ? (
        <p className="font-body-sm text-on-surface-variant">No upcoming batches yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-surface-container text-on-surface-variant font-label-sm uppercase">
                <th className="py-2 pr-4">Batch</th>
                <th className="py-2 pr-4">Schedule</th>
                <th className="py-2 pr-4">Seats</th>
                <th className="py-2 pr-4">Status</th>
                {isAdmin && <th className="py-2 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-container">
              {batches.map((b) => (
                <tr key={b.id} className="font-body-sm">
                  <td className="py-2.5 pr-4">
                    <p className="font-semibold text-on-surface">{b.title}</p>
                    <p className="font-caption text-on-surface-variant">
                      #{b.batch_code} • {b.instructor_name} • {b.starts_in}
                    </p>
                  </td>
                  <td className="py-2.5 pr-4 whitespace-nowrap text-on-surface-variant">
                    {b.schedule}
                  </td>
                  <td className="py-2.5 pr-4 whitespace-nowrap font-semibold">
                    {b.seats_filled}/{b.seats_total}
                  </td>
                  <td className="py-2.5 pr-4 whitespace-nowrap">
                    {b.status === "published" ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed text-caption font-semibold">
                        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                        Live
                      </span>
                    ) : b.status === "rejected" ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-error-container text-on-error-container text-caption font-semibold">
                        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                        Rejected
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-caption font-semibold">
                        <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                        Pending
                      </span>
                    )}
                  </td>
                  {isAdmin && (
                    <td className="py-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-2">
                        {b.status !== "published" && (
                          <button
                            type="button"
                            disabled={busyKey === b.id}
                            onClick={() => handleApprove(b)}
                            className="px-2.5 py-1.5 rounded-lg bg-tertiary text-on-tertiary font-label-sm font-semibold hover:opacity-90 disabled:opacity-50"
                          >
                            Approve
                          </button>
                        )}
                        {b.status === "pending" && (
                          <button
                            type="button"
                            disabled={busyKey === b.id}
                            onClick={() => handleReject(b)}
                            className="px-2.5 py-1.5 rounded-lg bg-surface-container text-error font-label-sm font-semibold hover:bg-error-container disabled:opacity-50"
                          >
                            Reject
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={busyKey === b.id}
                          onClick={() => handleDelete(b)}
                          aria-label="Delete batch"
                          className="p-1.5 rounded-lg text-error hover:bg-error-container disabled:opacity-50"
                        >
                          <Trash2 className="w-4 h-4" aria-hidden="true" />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
