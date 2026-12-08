import { AdminCourseManager } from "@/components/admin/AdminCourseManager";
import { AdminDashboardShell } from "@/components/admin/AdminDashboardShell";

export const metadata = {
  title: "Manage Courses & Video Lessons | Admin Dashboard",
  description:
    "Add courses, attach YouTube or Google Drive links, upload videos directly, and preview lessons.",
};

export default function AdminCoursesPage() {
  return (
    <AdminDashboardShell>
      <AdminCourseManager />
    </AdminDashboardShell>
  );
}
