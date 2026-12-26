import { AdminDashboardOverview } from "@/components/admin/AdminDashboardOverview";
import { AdminDashboardShell } from "@/components/admin/AdminDashboardShell";

export const metadata = {
  title: "Admin Dashboard | Shikhbe Shobai LMS",
  description: "Manage user roles and approve pending instructor courses.",
};

export default function AdminDashboardPage() {
  return (
    <AdminDashboardShell>
      <AdminDashboardOverview />
    </AdminDashboardShell>
  );
}
