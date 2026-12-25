import { StudentDashboardOverview } from "@/components/student/StudentDashboardOverview";
import { StudentDashboardShell } from "@/components/student/StudentDashboardShell";

export const metadata = {
  title: "Student Dashboard | Shikhbe Shobai LMS",
  description: "View your enrolled courses and track your learning progress.",
};

export default function StudentDashboardPage() {
  return (
    <StudentDashboardShell>
      <StudentDashboardOverview />
    </StudentDashboardShell>
  );
}
