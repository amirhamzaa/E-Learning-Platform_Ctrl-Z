"use client";

import Image from "next/image";
import Link from "next/link";
import {
  AlertCircle,
  Award,
  BadgeCheck,
  BellRing,
  BookOpen,
  Camera,
  CheckCircle2,
  GraduationCap,
  IdCard,
  Laptop,
  Link2,
  Loader2,
  LockKeyhole,
  Plus,
  Save,
  ShieldCheck,
  Smartphone,
  Trash2,
  Wallet,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PortalShell } from "@/components/dashboard/PortalShell";
import { changeUserPassword, updateUserProfile } from "@/lib/auth";
import { useAuthUser } from "@/lib/useAuthUser";

const STUDENT_TABS = [
  { id: "personal", label: "Personal Information", icon: IdCard },
  { id: "academic", label: "Academic & Learning", icon: GraduationCap },
  { id: "security", label: "Security & Password", icon: LockKeyhole },
  { id: "notifications", label: "Notifications & Billing", icon: BellRing },
];

const DEFAULT_PREFS = {
  targetTrack: "Full Stack Web Development",
  dailyGoal: "2 Hours / Day",
  preferredSchedule: "Evening (8:00 PM - 10:00 PM)",
  skills: ["HTML & CSS", "JavaScript", "React / Next.js", "Python"],
  twoFactorEnabled: true,
  paymentMethod: "bKash",
  walletNumber: "017XXXXXXXX",
  notifications: {
    liveClasses: { email: true, sms: true },
    assignments: { email: true, push: true },
    quizzes: { email: true, push: false },
    announcements: { email: true, sms: false },
  },
};

const INITIAL_SESSIONS = [
  {
    id: "sess-1",
    device: "Windows PC (Chrome Browser)",
    type: "laptop",
    location: "Dhaka, Bangladesh",
    lastActive: "Active Now",
    current: true,
  },
  {
    id: "sess-2",
    device: "Android Mobile (Chrome)",
    type: "phone",
    location: "Dhaka, Bangladesh",
    lastActive: "Yesterday, 9:30 PM",
    current: false,
  },
];

export function StudentProfileSettingsView() {
  const authUser = useAuthUser();
  const [activeTab, setActiveTab] = useState("personal");
  const avatarInputRef = useRef(null);

  // Profile fields persisted to backend User table
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    date_of_birth: "",
    gender: "",
    institution: "",
    address: "",
    headline: "",
    bio: "",
    linkedin_url: "",
    github_url: "",
    portfolio_url: "",
    facebook_url: "",
    avatar_url: "/images/header-avatar.jpg",
  });

  // Student preferences persisted per user in localStorage
  const [prefs, setPrefs] = useState(DEFAULT_PREFS);
  const [newSkill, setNewSkill] = useState("");
  const [sessions, setSessions] = useState(INITIAL_SESSIONS);

  // Password change state
  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });

  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    if (!authUser) return;
    setForm({
      full_name: authUser.full_name || "",
      email: authUser.email || "",
      phone: authUser.phone || "",
      date_of_birth: authUser.date_of_birth || "",
      gender: authUser.gender || "",
      institution: authUser.institution || "",
      address: authUser.address || "",
      headline: authUser.headline || "",
      bio: authUser.bio || "",
      linkedin_url: authUser.linkedin_url || "",
      github_url: authUser.github_url || "",
      portfolio_url: authUser.portfolio_url || "",
      facebook_url: authUser.facebook_url || "",
      avatar_url: authUser.avatar_url || "/images/header-avatar.jpg",
    });

    if (typeof window !== "undefined" && authUser.email) {
      const savedPrefs = localStorage.getItem(
        `shikhbe_shobai_student_prefs_${authUser.email}`
      );
      if (savedPrefs) {
        try {
          setPrefs({ ...DEFAULT_PREFS, ...JSON.parse(savedPrefs) });
        } catch {
          // Ignore malformed prefs
        }
      }
    }
  }, [authUser]);

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setNotice(null);
  };

  const savePrefsToStorage = (nextPrefs) => {
    setPrefs(nextPrefs);
    if (typeof window !== "undefined" && form.email) {
      localStorage.setItem(
        `shikhbe_shobai_student_prefs_${form.email}`,
        JSON.stringify(nextPrefs)
      );
    }
  };

  const handleAvatarUpload = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        updateField("avatar_url", reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleAddSkill = (event) => {
    event.preventDefault();
    const trimmed = newSkill.trim();
    if (!trimmed) return;
    if (!prefs.skills.includes(trimmed)) {
      savePrefsToStorage({ ...prefs, skills: [...prefs.skills, trimmed] });
    }
    setNewSkill("");
  };

  const handleRemoveSkill = (skill) => {
    savePrefsToStorage({
      ...prefs,
      skills: prefs.skills.filter((s) => s !== skill),
    });
  };

  const toggleNotification = (category, channel) => {
    const nextPrefs = {
      ...prefs,
      notifications: {
        ...prefs.notifications,
        [category]: {
          ...prefs.notifications[category],
          [channel]: !prefs.notifications[category]?.[channel],
        },
      },
    };
    savePrefsToStorage(nextPrefs);
  };

  const handleSaveProfile = async (event) => {
    event?.preventDefault();
    setNotice(null);

    if (!form.full_name.trim() || form.full_name.trim().length < 2) {
      setNotice({ type: "error", text: "Full Name must be at least 2 characters." });
      setActiveTab("personal");
      return;
    }

    savePrefsToStorage(prefs);
    setSavingProfile(true);
    try {
      await updateUserProfile({
        full_name: form.full_name.trim(),
        phone: form.phone.trim(),
        date_of_birth: form.date_of_birth,
        gender: form.gender,
        institution: form.institution.trim(),
        address: form.address.trim(),
        headline: form.headline.trim(),
        bio: form.bio.trim(),
        linkedin_url: form.linkedin_url.trim(),
        github_url: form.github_url.trim(),
        portfolio_url: form.portfolio_url.trim(),
        facebook_url: form.facebook_url.trim(),
        avatar_url: form.avatar_url,
      });

      setNotice({
        type: "success",
        text: "All student profile settings saved successfully!",
      });
    } catch (err) {
      setNotice({
        type: "error",
        text: err.message || "Could not save profile to backend. Preferences saved locally.",
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (event) => {
    event.preventDefault();
    setNotice(null);

    if (!passwords.current_password || !passwords.new_password) {
      setNotice({ type: "error", text: "Please fill in current and new password." });
      return;
    }
    if (passwords.new_password.length < 8) {
      setNotice({ type: "error", text: "New password must be at least 8 characters." });
      return;
    }
    if (passwords.new_password !== passwords.confirm_password) {
      setNotice({ type: "error", text: "New password and confirmation do not match." });
      return;
    }

    setSavingPassword(true);
    try {
      await changeUserPassword(passwords);
      setPasswords({ current_password: "", new_password: "", confirm_password: "" });
      setNotice({ type: "success", text: "Password updated successfully!" });
    } catch (err) {
      setNotice({ type: "error", text: err.message || "Failed to update password." });
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <PortalShell
      activeRole="student"
      activeNav="profile-settings"
      userName={form.full_name || "Student Learner"}
      userMeta={form.email || "Student Account"}
      userAvatar={form.avatar_url || "/images/header-avatar.jpg"}
    >
      <div className="max-w-6xl mx-auto w-full flex flex-col gap-space-lg">
        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
          <div>
            <h1 className="font-headline-lg text-headline-lg-mobile sm:text-headline-lg text-on-surface tracking-tight">
              Student Profile Settings
            </h1>
            <p className="font-body-md text-body-md text-on-surface-variant mt-1">
              Manage your personal details, academic preferences, password security, and notification channels.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/student/dashboard"
              className="px-space-md py-2.5 rounded-xl bg-surface-container-lowest text-on-surface hover:bg-surface-container-high font-label-md text-label-md font-semibold shadow-sm transition-colors"
            >
              Back to Dashboard
            </Link>
            <button
              type="button"
              disabled={savingProfile}
              onClick={handleSaveProfile}
              className="inline-flex items-center gap-2 px-space-lg py-2.5 rounded-xl bg-primary-container text-on-primary hover:bg-primary font-label-md text-label-md font-semibold shadow-md transition-all disabled:opacity-60"
            >
              {savingProfile ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              <span>{savingProfile ? "Saving..." : "Save Changes"}</span>
            </button>
          </div>
        </div>

        {/* Status Banner */}
        {notice && (
          <div
            role="status"
            className={`p-space-md rounded-xl flex items-start gap-3 font-body-sm text-body-sm ${
              notice.type === "error"
                ? "bg-error/10 text-error border border-error/20"
                : "bg-tertiary-fixed/60 text-on-tertiary-fixed border border-tertiary/20"
            }`}
          >
            {notice.type === "error" ? (
              <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
            ) : (
              <CheckCircle2 className="w-5 h-5 text-tertiary shrink-0 mt-0.5" />
            )}
            <span>{notice.text}</span>
          </div>
        )}

        {/* Settings Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-lg items-start">
          {/* Left Tab Navigation */}
          <aside className="lg:col-span-3 bg-surface-container-lowest rounded-2xl p-space-sm shadow-sm flex flex-col gap-1">
            {STUDENT_TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-3 px-space-md py-3 rounded-xl text-left font-label-md text-label-md transition-all ${
                    isActive
                      ? "bg-primary-container text-on-primary font-semibold shadow-sm"
                      : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
                  }`}
                >
                  <Icon className="w-5 h-5 shrink-0" aria-hidden="true" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </aside>

          {/* Right Tab Content */}
          <div className="lg:col-span-9 flex flex-col gap-space-lg">
            {/* TAB 1: PERSONAL INFORMATION */}
            {activeTab === "personal" && (
              <form
                onSubmit={handleSaveProfile}
                className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-lg"
              >
                {/* Avatar Banner */}
                <div className="flex flex-col sm:flex-row sm:items-center gap-space-md pb-space-md border-b border-surface-container-high">
                  <div className="relative w-20 h-20 rounded-full overflow-hidden ring-4 ring-primary-container/15 shrink-0">
                    <Image
                      src={form.avatar_url || "/images/header-avatar.jpg"}
                      alt={form.full_name || "Student Avatar"}
                      fill
                      className="object-cover"
                    />
                  </div>
                  <div className="flex-1">
                    <h2 className="font-title-md text-title-md font-bold text-on-surface">
                      {form.full_name || "Student Learner"}
                    </h2>
                    <p className="font-body-sm text-body-sm text-on-surface-variant">
                      {form.email || "Sign in to sync your account details"}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 mt-2">
                      <button
                        type="button"
                        onClick={() => avatarInputRef.current?.click()}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-container text-on-surface hover:bg-surface-container-high font-label-sm text-label-sm font-semibold transition-colors"
                      >
                        <Camera className="w-4 h-4 text-primary" />
                        <span>Change Photo</span>
                      </button>
                      <input
                        ref={avatarInputRef}
                        type="file"
                        accept="image/*"
                        onChange={handleAvatarUpload}
                        className="hidden"
                      />
                    </div>
                  </div>
                </div>

                {/* Personal Form Fields */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Full Name <span className="text-error">*</span>
                    </label>
                    <input
                      type="text"
                      value={form.full_name}
                      onChange={(e) => updateField("full_name", e.target.value)}
                      placeholder="Enter your full name"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="font-label-sm text-label-sm font-semibold text-on-surface">
                        Email Address
                      </label>
                      <span className="inline-flex items-center gap-1 font-caption text-caption text-tertiary font-semibold">
                        <BadgeCheck className="w-3.5 h-3.5" />
                        Verified
                      </span>
                    </div>
                    <input
                      type="email"
                      readOnly
                      value={form.email}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container text-on-surface-variant font-body-md text-body-md cursor-not-allowed"
                    />
                  </div>

                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Mobile Number
                    </label>
                    <div className="flex gap-2">
                      <span className="px-3 flex items-center rounded-xl bg-surface-container font-label-sm text-label-sm font-semibold text-on-surface">
                        +880
                      </span>
                      <input
                        type="tel"
                        value={form.phone}
                        onChange={(e) => updateField("phone", e.target.value)}
                        placeholder="17XXXXXXXX"
                        className="flex-1 px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Date of Birth
                    </label>
                    <input
                      type="date"
                      value={form.date_of_birth}
                      onChange={(e) => updateField("date_of_birth", e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>

                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Gender
                    </label>
                    <select
                      value={form.gender}
                      onChange={(e) => updateField("gender", e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    >
                      <option value="">Select gender</option>
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                      <option value="Other">Other</option>
                    </select>
                  </div>

                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Institution
                    </label>
                    <input
                      type="text"
                      value={form.institution}
                      onChange={(e) => updateField("institution", e.target.value)}
                      placeholder="University / College / School"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>

                  <div className="md:col-span-2">
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Street Address
                    </label>
                    <input
                      type="text"
                      value={form.address}
                      onChange={(e) => updateField("address", e.target.value)}
                      placeholder="House, Road, Area (e.g. Banani, Dhaka)"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>

                  <div className="md:col-span-2">
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Student Headline
                    </label>
                    <input
                      type="text"
                      value={form.headline}
                      onChange={(e) => updateField("headline", e.target.value)}
                      placeholder="e.g. Aspiring Full Stack Developer | CS Undergraduate"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30"
                    />
                  </div>

                  <div className="md:col-span-2">
                    <div className="flex items-center justify-between mb-1">
                      <label className="font-label-sm text-label-sm font-semibold text-on-surface">
                        Bio &amp; Learning Goals
                      </label>
                      <span className="font-caption text-caption text-outline">
                        {form.bio.length} / 600
                      </span>
                    </div>
                    <textarea
                      rows={3}
                      maxLength={600}
                      value={form.bio}
                      onChange={(e) => updateField("bio", e.target.value)}
                      placeholder="Write a short bio about your learning interests..."
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md focus:outline-none focus:ring-2 focus:ring-primary-container/30 resize-none"
                    />
                  </div>
                </div>

                {/* Social & Portfolio Links */}
                <div className="pt-space-sm border-t border-surface-container-high flex flex-col gap-space-sm">
                  <h3 className="font-label-md text-label-md font-bold text-on-surface flex items-center gap-2">
                    <Link2 className="w-4 h-4 text-primary" />
                    <span>Portfolio &amp; Social Profiles</span>
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-space-sm">
                    {[
                      { key: "github_url", label: "GH", placeholder: "GitHub Profile URL" },
                      { key: "linkedin_url", label: "IN", placeholder: "LinkedIn Profile URL" },
                      { key: "portfolio_url", label: "WB", placeholder: "Personal Portfolio URL" },
                      { key: "facebook_url", label: "FB", placeholder: "Facebook Profile URL" },
                    ].map((item) => (
                      <div
                        key={item.key}
                        className="flex items-center gap-2 px-3 py-2 rounded-xl bg-surface-container-low"
                      >
                        <span className="font-caption text-caption font-bold text-outline w-6">
                          {item.label}
                        </span>
                        <input
                          type="url"
                          value={form[item.key]}
                          onChange={(e) => updateField(item.key, e.target.value)}
                          placeholder={item.placeholder}
                          className="w-full bg-transparent outline-none font-body-sm text-body-sm text-on-surface"
                        />
                      </div>
                    ))}
                  </div>
                </div>
              </form>
            )}

            {/* TAB 2: ACADEMIC & LEARNING PREFERENCES */}
            {activeTab === "academic" && (
              <div className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-lg">
                <div>
                  <h2 className="font-title-lg text-title-lg font-bold text-on-surface flex items-center gap-2">
                    <BookOpen className="w-5 h-5 text-primary" />
                    <span>Academic &amp; Learning Preferences</span>
                  </h2>
                  <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                    Customize your study schedule, career track, and certificate display details.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-space-md">
                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Target Career Track
                    </label>
                    <select
                      value={prefs.targetTrack}
                      onChange={(e) =>
                        savePrefsToStorage({ ...prefs, targetTrack: e.target.value })
                      }
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                    >
                      <option value="Full Stack Web Development">Full Stack Web Development</option>
                      <option value="UI/UX & Product Design">UI/UX &amp; Product Design</option>
                      <option value="Python & AI Engineering">Python &amp; AI Engineering</option>
                      <option value="Digital Marketing & Freelancing">
                        Digital Marketing &amp; Freelancing
                      </option>
                    </select>
                  </div>

                  <div>
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Daily Study Goal
                    </label>
                    <select
                      value={prefs.dailyGoal}
                      onChange={(e) =>
                        savePrefsToStorage({ ...prefs, dailyGoal: e.target.value })
                      }
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                    >
                      <option value="1 Hour / Day">1 Hour / Day (Casual)</option>
                      <option value="2 Hours / Day">2 Hours / Day (Regular)</option>
                      <option value="4 Hours / Day">4 Hours / Day (Intensive)</option>
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                      Preferred Live Class Schedule
                    </label>
                    <select
                      value={prefs.preferredSchedule}
                      onChange={(e) =>
                        savePrefsToStorage({ ...prefs, preferredSchedule: e.target.value })
                      }
                      className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                    >
                      <option value="Morning (10:00 AM - 12:00 PM)">
                        Morning (10:00 AM - 12:00 PM)
                      </option>
                      <option value="Afternoon (3:00 PM - 5:00 PM)">
                        Afternoon (3:00 PM - 5:00 PM)
                      </option>
                      <option value="Evening (8:00 PM - 10:00 PM)">
                        Evening (8:00 PM - 10:00 PM)
                      </option>
                    </select>
                  </div>
                </div>

                {/* Skill Interests */}
                <div className="flex flex-col gap-3">
                  <label className="font-label-sm text-label-sm font-semibold text-on-surface">
                    Skills &amp; Learning Interests
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {prefs.skills.map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-label-sm text-label-sm font-semibold"
                      >
                        <span>{skill}</span>
                        <button
                          type="button"
                          onClick={() => handleRemoveSkill(skill)}
                          aria-label={`Remove ${skill}`}
                          className="hover:text-error"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <form onSubmit={handleAddSkill} className="flex gap-2 max-w-md">
                    <input
                      type="text"
                      value={newSkill}
                      onChange={(e) => setNewSkill(e.target.value)}
                      placeholder="Add a skill (e.g. TypeScript, SQL)..."
                      className="flex-1 px-3.5 py-2 rounded-xl bg-surface-container-low text-on-surface font-body-sm text-body-sm focus:outline-none"
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1 px-4 py-2 rounded-xl bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold hover:bg-primary"
                    >
                      <Plus className="w-4 h-4" />
                      <span>Add</span>
                    </button>
                  </form>
                </div>

                {/* Certificate Name Preview */}
                <div className="p-space-md rounded-xl bg-surface-container-low border border-surface-container-high flex items-center gap-3">
                  <Award className="w-8 h-8 text-primary shrink-0" />
                  <div>
                    <p className="font-label-sm text-label-sm font-bold text-on-surface">
                      Certificate Display Name Preview
                    </p>
                    <p className="font-body-sm text-body-sm text-on-surface-variant">
                      Your earned certificates will be issued to:{" "}
                      <strong className="text-primary">
                        {form.full_name || "Your Full Name"}
                      </strong>
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 3: SECURITY & PASSWORD */}
            {activeTab === "security" && (
              <div className="flex flex-col gap-space-lg">
                <form
                  onSubmit={handlePasswordChange}
                  className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md"
                >
                  <h2 className="font-title-lg text-title-lg font-bold text-on-surface flex items-center gap-2">
                    <LockKeyhole className="w-5 h-5 text-primary" />
                    <span>Change Account Password</span>
                  </h2>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-space-md">
                    <div>
                      <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                        Current Password
                      </label>
                      <input
                        type="password"
                        value={passwords.current_password}
                        onChange={(e) =>
                          setPasswords((p) => ({ ...p, current_password: e.target.value }))
                        }
                        className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                      />
                    </div>
                    <div>
                      <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                        New Password
                      </label>
                      <input
                        type="password"
                        value={passwords.new_password}
                        onChange={(e) =>
                          setPasswords((p) => ({ ...p, new_password: e.target.value }))
                        }
                        placeholder="Min 8 chars, letter & number"
                        className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                      />
                    </div>
                    <div>
                      <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                        Confirm New Password
                      </label>
                      <input
                        type="password"
                        value={passwords.confirm_password}
                        onChange={(e) =>
                          setPasswords((p) => ({ ...p, confirm_password: e.target.value }))
                        }
                        className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={savingPassword}
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary-container text-on-primary font-label-md text-label-md font-semibold hover:bg-primary disabled:opacity-60"
                    >
                      {savingPassword && <Loader2 className="w-4 h-4 animate-spin" />}
                      <span>Update Password</span>
                    </button>
                  </div>
                </form>

                {/* Two-Factor Authentication */}
                <div className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex items-center justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <ShieldCheck className="w-6 h-6 text-tertiary shrink-0 mt-0.5" />
                    <div>
                      <h3 className="font-title-md text-title-md font-bold text-on-surface">
                        Email OTP Two-Factor Verification
                      </h3>
                      <p className="font-body-sm text-body-sm text-on-surface-variant">
                        Protect your student account with a 6-digit verification code sent to{" "}
                        {form.email || "your email"}.
                      </p>
                    </div>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer shrink-0">
                    <input
                      type="checkbox"
                      checked={prefs.twoFactorEnabled}
                      onChange={(e) =>
                        savePrefsToStorage({
                          ...prefs,
                          twoFactorEnabled: e.target.checked,
                        })
                      }
                      className="sr-only peer"
                    />
                    <div className="w-11 h-6 bg-surface-container-high rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-tertiary" />
                  </label>
                </div>

                {/* Active Sessions */}
                <div className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-sm">
                  <div className="flex items-center justify-between">
                    <h3 className="font-title-md text-title-md font-bold text-on-surface">
                      Active Login Sessions
                    </h3>
                    <button
                      type="button"
                      onClick={() =>
                        setSessions((prev) => prev.filter((s) => s.current))
                      }
                      className="font-label-sm text-label-sm text-error font-semibold hover:underline"
                    >
                      Sign Out Other Devices
                    </button>
                  </div>
                  <div className="flex flex-col gap-2">
                    {sessions.map((sess) => (
                      <div
                        key={sess.id}
                        className="flex items-center justify-between p-3 rounded-xl bg-surface-container-low"
                      >
                        <div className="flex items-center gap-3">
                          {sess.type === "laptop" ? (
                            <Laptop className="w-5 h-5 text-primary" />
                          ) : (
                            <Smartphone className="w-5 h-5 text-secondary" />
                          )}
                          <div>
                            <p className="font-label-md text-label-md font-semibold text-on-surface">
                              {sess.device}
                            </p>
                            <p className="font-caption text-caption text-outline">
                              {sess.location} • {sess.lastActive}
                            </p>
                          </div>
                        </div>
                        {sess.current ? (
                          <span className="px-2.5 py-0.5 rounded-full bg-tertiary-fixed text-on-tertiary-fixed font-caption text-caption font-semibold">
                            Current
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() =>
                              setSessions((prev) => prev.filter((s) => s.id !== sess.id))
                            }
                            aria-label="Revoke session"
                            className="p-1.5 text-error hover:bg-error/10 rounded-lg"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* TAB 4: NOTIFICATIONS & BILLING */}
            {activeTab === "notifications" && (
              <div className="flex flex-col gap-space-lg">
                <div className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md">
                  <h2 className="font-title-lg text-title-lg font-bold text-on-surface flex items-center gap-2">
                    <BellRing className="w-5 h-5 text-primary" />
                    <span>Notification Preferences</span>
                  </h2>

                  {[
                    {
                      id: "liveClasses",
                      title: "Live Class & Zoom Reminders",
                      desc: "Get notified 15 minutes before your live batch session starts.",
                      channels: ["email", "sms"],
                    },
                    {
                      id: "assignments",
                      title: "Assignment Deadlines & Grades",
                      desc: "Alerts for upcoming submission deadlines and mentor feedback.",
                      channels: ["email", "push"],
                    },
                    {
                      id: "quizzes",
                      title: "Quizzes & Exam Results",
                      desc: "Instant updates when quiz results or certificates are published.",
                      channels: ["email", "push"],
                    },
                    {
                      id: "announcements",
                      title: "Course & Academy Announcements",
                      desc: "Important updates regarding schedule changes and new courses.",
                      channels: ["email", "sms"],
                    },
                  ].map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-surface-container-low"
                    >
                      <div>
                        <p className="font-label-md text-label-md font-bold text-on-surface">
                          {item.title}
                        </p>
                        <p className="font-body-sm text-body-sm text-on-surface-variant">
                          {item.desc}
                        </p>
                      </div>
                      <div className="flex items-center gap-4 shrink-0">
                        {item.channels.map((ch) => (
                          <label
                            key={ch}
                            className="inline-flex items-center gap-1.5 font-label-sm text-label-sm font-semibold text-on-surface cursor-pointer capitalize"
                          >
                            <input
                              type="checkbox"
                              checked={!!prefs.notifications[item.id]?.[ch]}
                              onChange={() => toggleNotification(item.id, ch)}
                              className="rounded"
                            />
                            <span>{ch}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Billing / Payment Method */}
                <div className="bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm flex flex-col gap-space-md">
                  <h3 className="font-title-md text-title-md font-bold text-on-surface flex items-center gap-2">
                    <Wallet className="w-5 h-5 text-secondary" />
                    <span>Preferred Payment Method</span>
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-md">
                    <div>
                      <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                        Payment Channel
                      </label>
                      <select
                        value={prefs.paymentMethod}
                        onChange={(e) =>
                          savePrefsToStorage({ ...prefs, paymentMethod: e.target.value })
                        }
                        className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                      >
                        <option value="bKash">bKash Mobile Wallet</option>
                        <option value="Nagad">Nagad Mobile Wallet</option>
                        <option value="Card">Visa / Mastercard (SSLCommerz)</option>
                      </select>
                    </div>
                    <div>
                      <label className="block font-label-sm text-label-sm font-semibold text-on-surface mb-1">
                        Wallet / Reference Number
                      </label>
                      <input
                        type="text"
                        value={prefs.walletNumber}
                        onChange={(e) =>
                          savePrefsToStorage({ ...prefs, walletNumber: e.target.value })
                        }
                        className="w-full px-3.5 py-2.5 rounded-xl bg-surface-container-low text-on-surface font-body-md text-body-md"
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
