import { AdminUserDetailView } from "@/components/admin/AdminUserDetailView";

export const metadata = {
  title: "User Profile & Activity | Admin | Shikhbe Shobai LMS",
};

export default async function AdminUserDetailPage({ params }) {
  const { id } = await params;
  return <AdminUserDetailView userId={id} />;
}
