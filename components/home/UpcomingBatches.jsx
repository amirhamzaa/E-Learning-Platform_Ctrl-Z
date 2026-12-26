"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, Calendar, Timer } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { fetchUpcomingBatches } from "@/lib/api";
import { Container } from "@/components/ui/Container";

export function UpcomingBatches() {
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [startIndex, setStartIndex] = useState(0);

  useEffect(() => {
    fetchUpcomingBatches()
      .then((res) => {
        setBatches(Array.isArray(res?.items) ? res.items : []);
      })
      .catch(() => setBatches([]))
      .finally(() => setLoading(false));
  }, []);

  const orderedBatches = useMemo(() => {
    const count = batches.length;
    if (count === 0) return [];
    return Array.from({ length: count }, (_, offset) => batches[(startIndex + offset) % count]);
  }, [batches, startIndex]);

  const handlePrev = () => {
    if (batches.length === 0) return;
    setStartIndex((prev) => (prev - 1 + batches.length) % batches.length);
  };

  const handleNext = () => {
    if (batches.length === 0) return;
    setStartIndex((prev) => (prev + 1) % batches.length);
  };

  return (
    <section
      id="upcoming-batches"
      className="w-full py-space-xl px-gutter-mobile sm:px-gutter bg-surface"
    >
      <Container>
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-space-md mb-space-lg">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-error opacity-75" />
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-error" />
              </span>
              <span className="font-label-sm text-label-sm text-error font-bold uppercase tracking-wider">
                Fast Filling Batches
              </span>
            </div>
            <h2 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-primary">
              Upcoming Live Interactive Batches
            </h2>
          </div>

          {batches.length > 1 && (
            <div className="flex items-center gap-2">
              <button
                id="batch-prev-btn"
                type="button"
                onClick={handlePrev}
                aria-label="Previous upcoming batch"
                className="w-10 h-10 rounded-full bg-surface-container flex items-center justify-center text-on-surface hover:bg-primary-container hover:text-on-primary transition-colors"
              >
                <ArrowLeft className="w-5 h-5" aria-hidden="true" />
              </button>
              <button
                id="batch-next-btn"
                type="button"
                onClick={handleNext}
                aria-label="Next upcoming batch"
                className="w-10 h-10 rounded-full bg-surface-container flex items-center justify-center text-on-surface hover:bg-primary-container hover:text-on-primary transition-colors"
              >
                <ArrowRight className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>

        {loading ? (
          <div className="rounded-2xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant">
            Loading upcoming batches...
          </div>
        ) : orderedBatches.length === 0 ? (
          <div className="rounded-2xl bg-surface-container-lowest p-space-xl text-center text-on-surface-variant shadow-sm">
            No upcoming live batches announced yet. Check back soon!
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-space-lg">
            {orderedBatches.slice(0, 6).map((batch) => {
              const total = Math.max(1, Number(batch.seats_total || 25));
              const filled = Math.min(total, Number(batch.seats_filled || 0));
              const pct = Math.round((filled / total) * 100);
              return (
                <article
                  key={batch.id}
                  className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col justify-between gap-space-md"
                >
                  <div className="flex flex-col gap-space-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-secondary-fixed text-on-secondary-fixed font-label-sm text-label-sm font-semibold">
                        <Timer className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{batch.starts_in}</span>
                      </span>
                      <span className="font-caption text-caption text-outline uppercase font-mono">
                        BATCH #{batch.batch_code}
                      </span>
                    </div>

                    <h3 className="font-headline-sm text-headline-sm text-on-surface font-bold leading-snug">
                      {batch.title}
                    </h3>
                    {batch.description && (
                      <p className="font-body-sm text-body-sm text-on-surface-variant line-clamp-2">
                        {batch.description}
                      </p>
                    )}

                    <div className="p-2.5 rounded-lg bg-surface-container-low flex items-center justify-between gap-2 font-caption text-caption text-on-surface-variant">
                      <span className="flex items-center gap-1.5 font-medium text-on-surface">
                        <Calendar className="w-4 h-4 text-primary shrink-0" aria-hidden="true" />
                        {batch.schedule}
                      </span>
                      <span className="shrink-0">{batch.mode}</span>
                    </div>

                    <div>
                      <div className="flex items-center justify-between font-caption text-caption mb-1">
                        <span className="text-on-surface-variant">Seat Availability</span>
                        <span className="font-semibold text-on-surface">
                          {filled} of {total} seats filled
                        </span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            pct >= 80 ? "bg-error" : pct >= 60 ? "bg-primary-container" : "bg-tertiary"
                          }`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-space-xs">
                    <div className="min-w-0">
                      <p className="font-label-md text-label-md font-bold text-on-surface truncate">
                        {batch.instructor_name}
                      </p>
                      <p className="font-caption text-caption text-on-surface-variant truncate">
                        {batch.instructor_role}
                      </p>
                    </div>
                    <Link
                      href="/courses"
                      className="px-4 py-2 rounded-lg bg-primary-container hover:bg-primary text-on-primary font-label-sm text-label-sm font-semibold transition-colors shadow-sm shrink-0"
                    >
                      Book Seat
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </Container>
    </section>
  );
}
