"use client";

import { Film, AlertCircle } from "lucide-react";
import { resolveVideoSource } from "@/lib/courses";

export function LessonVideoPlayer({
  videoType,
  videoUrl,
  title = "Lesson Video Preview",
  className = "",
}) {
  const resolved = resolveVideoSource(videoType, videoUrl);

  if (resolved.kind === "empty") {
    return (
      <div
        className={`w-full aspect-video rounded-xl bg-surface-container flex flex-col items-center justify-center gap-2 p-6 text-center border border-dashed border-outline-variant ${className}`}
      >
        <Film className="w-10 h-10 text-on-surface-variant/60" aria-hidden="true" />
        <p className="font-label-md text-label-md text-on-surface-variant">
          No video selected yet
        </p>
        <p className="font-caption text-caption text-outline max-w-sm">
          Paste a YouTube link, Google Drive link, or upload a video file to see the live preview here.
        </p>
      </div>
    );
  }

  if (resolved.kind === "invalid") {
    return (
      <div
        className={`w-full aspect-video rounded-xl bg-error/5 flex flex-col items-center justify-center gap-2 p-6 text-center border border-error/20 ${className}`}
      >
        <AlertCircle className="w-9 h-9 text-error" aria-hidden="true" />
        <p className="font-label-md text-label-md text-error font-semibold">
          Invalid {videoType === "youtube" ? "YouTube" : "Google Drive"} Link
        </p>
        <p className="font-caption text-caption text-on-surface-variant max-w-md">
          {videoType === "youtube"
            ? "Please enter a valid URL like https://www.youtube.com/watch?v=... or https://youtu.be/..."
            : "Please enter a valid Google Drive share URL like https://drive.google.com/file/d/.../view"}
        </p>
      </div>
    );
  }

  if (resolved.kind === "iframe") {
    return (
      <div
        className={`relative w-full aspect-video rounded-xl overflow-hidden bg-black shadow-lg ${className}`}
      >
        <iframe
          key={resolved.src}
          src={resolved.src}
          title={title}
          className="w-full h-full border-0"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          allowFullScreen
        />
      </div>
    );
  }

  return (
    <div
      className={`relative w-full aspect-video rounded-xl overflow-hidden bg-black shadow-lg ${className}`}
    >
      <video
        key={resolved.src}
        src={resolved.src}
        controls
        playsInline
        preload="metadata"
        className="w-full h-full object-contain"
      >
        Your browser does not support the HTML5 video tag.
      </video>
    </div>
  );
}
