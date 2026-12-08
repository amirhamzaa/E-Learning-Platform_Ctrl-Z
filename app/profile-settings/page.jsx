import { StudentProfileSettingsView } from "@/components/student/StudentProfileSettingsView";

export const metadata = {
  title: "Student Profile Settings | Shikhbe Shobai LMS",
  description:
    "Manage your student profile, academic preferences, password security, and notification settings.",
};

export default function ProfileSettingsPage() {
  return <StudentProfileSettingsView />;
}
