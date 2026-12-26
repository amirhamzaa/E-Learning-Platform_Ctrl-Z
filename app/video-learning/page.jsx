import { Suspense } from "react";
import { VideoLearningView } from "@/components/learning/VideoLearningView";

export const metadata = {
  title: "Video Learning Player | Shikhbe Shobai",
  description:
    "Interactive HD lesson classroom with curriculum syllabus, code snippets, downloadable resources, and community Q&A.",
};

export default function VideoLearningPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-surface" />}>
      <VideoLearningView />
    </Suspense>
  );
}
