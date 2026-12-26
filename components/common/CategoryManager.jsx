"use client";

import { CheckCircle2, PlusCircle, Tag, X, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import {
  createAdminCategory,
  createInstructorCategory,
  deleteAdminCategory,
  deleteInstructorCategory,
  fetchCourseCategories,
} from "@/lib/api";

function toSlug(name) {
  return name
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || `cat-${Date.now()}`;
}

export function CategoryManager({ mode = "instructor", onCategoriesChange }) {
  const isAdmin = mode === "admin";
  const [categories, setCategories] = useState([]);
  const [newName, setNewName] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState({ type: "", text: "" });

  const refresh = async () => {
    try {
      const list = await fetchCourseCategories();
      const safe = Array.isArray(list) ? list : [];
      setCategories(safe);
      if (onCategoriesChange) onCategoriesChange(safe);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const showMsg = (type, text) => {
    setNotice({ type, text });
    setTimeout(() => setNotice({ type: "", text: "" }), 3500);
  };

  const handleAdd = async (event) => {
    event.preventDefault();
    const trimmed = newName.trim();
    if (trimmed.length < 2) {
      showMsg("error", "Category name must be at least 2 characters.");
      return;
    }
    setBusy(true);
    try {
      const payload = { name: trimmed, slug: toSlug(trimmed), is_active: true };
      if (isAdmin) {
        await createAdminCategory(payload);
      } else {
        await createInstructorCategory(payload);
      }
      setNewName("");
      showMsg("success", `Category "${trimmed}" added!`);
      await refresh();
    } catch (err) {
      showMsg("error", err.message || "Failed to add category.");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (cat) => {
    if (!window.confirm(`Delete category "${cat.name}"?`)) return;
    setBusy(true);
    try {
      if (isAdmin) {
        await deleteAdminCategory(cat.id);
      } else {
        await deleteInstructorCategory(cat.id);
      }
      showMsg("success", `Category "${cat.name}" deleted.`);
      await refresh();
    } catch (err) {
      showMsg("error", err.message || "Cannot delete category (it may have active courses).");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded-xl bg-surface-container-lowest p-space-lg shadow-sm flex flex-col gap-space-md">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Tag className="w-5 h-5 text-primary" aria-hidden="true" />
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
            Course Categories
          </h2>
        </div>

        <form onSubmit={handleAdd} className="flex items-center gap-2 w-full sm:w-auto">
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="New category name..."
            className="flex-1 sm:w-64 px-3 py-2 rounded-lg bg-surface-container-low text-on-surface font-body-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
          />
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-primary-container text-on-primary font-label-sm font-semibold hover:bg-primary disabled:opacity-50 shrink-0"
          >
            <PlusCircle className="w-4 h-4" aria-hidden="true" />
            <span>Add</span>
          </button>
        </form>
      </div>

      {notice.text && (
        <div
          className={`p-3 rounded-xl font-body-sm font-semibold flex items-center gap-2 ${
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

      {categories.length === 0 ? (
        <p className="font-body-sm text-on-surface-variant">No categories yet.</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {categories.map((cat) => (
            <span
              key={cat.id}
              className="inline-flex items-center gap-2 pl-3 pr-1.5 py-1.5 rounded-full bg-surface-container text-on-surface font-label-sm font-semibold"
            >
              <span>{cat.name}</span>
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDelete(cat)}
                aria-label={`Delete ${cat.name}`}
                className="w-5 h-5 rounded-full hover:bg-error-container text-on-surface-variant hover:text-error flex items-center justify-center transition-colors disabled:opacity-50"
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
