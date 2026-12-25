"use client";

import Image from "next/image";
import Link from "next/link";
import { Bell, Menu, Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { SITE_ASSETS } from "@/data/homepage";
<<<<<<< HEAD
import { getCurrentUser, fetchUnreadNotificationCount, logoutUser } from "@/lib/api";
=======
import { useAuthUser } from "@/lib/useAuthUser";
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503

const PUBLIC_NAV_ITEMS = [
  { label: "Home", href: "/", key: "home" },
  { label: "Courses", href: "/courses", key: "courses" },
  { label: "Upcoming Batches", href: "/courses#batches", key: "upcoming-courses" },
  { label: "Instructors", href: "/instructor/dashboard", key: "instructors" },
  { label: "About", href: "/#career-transformation", key: "about-us" },
  { label: "Blog", href: "/blog", key: "blog" },
  { label: "Contact", href: "/#footer-contact", key: "contact" },
];

export function SiteHeader({ activePath = "", initialSearch = "", onSearchSubmit }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchValue, setSearchValue] = useState(initialSearch);
<<<<<<< HEAD
  const [currentUser, setCurrentUser] = useState(null);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    const syncUser = () => {
      const u = getCurrentUser();
      if (u) {
        const localAvatar = u.email ? localStorage.getItem(`ss_avatar_${u.email}`) : null;
        setCurrentUser(localAvatar ? { ...u, avatar_path: localAvatar } : u);
        fetchUnreadNotificationCount()
          .then((res) => {
            if (res && typeof res.unread_count === "number") {
              setUnreadCount(res.unread_count);
            }
          })
          .catch(() => { });
      } else {
        setCurrentUser(null);
      }
    };
    syncUser();
    window.addEventListener("ss-profile-updated", syncUser);
    window.addEventListener("storage", syncUser);
    return () => {
      window.removeEventListener("ss-profile-updated", syncUser);
      window.removeEventListener("storage", syncUser);
    };
  }, []);
=======
  const authUser = useAuthUser();
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const handleSubmit = (event) => {
    event.preventDefault();
    setMobileMenuOpen(false);
    if (onSearchSubmit) {
      onSearchSubmit(searchValue);
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    setCurrentUser(null);
    if (typeof window !== "undefined") {
      window.location.href = "/";
    }
  };

  const dashboardUrl = currentUser
    ? currentUser.role === "admin"
      ? "/admin/dashboard"
      : currentUser.role === "instructor"
        ? "/instructor/dashboard"
        : "/student/dashboard"
    : "/login";

  const dashboardLabel = currentUser
    ? currentUser.role === "admin"
      ? "Admin Panel"
      : currentUser.role === "instructor"
        ? "Instructor Hub"
        : "Dashboard"
    : "Login";

  return (
    <header className="fixed top-0 left-0 right-0 w-full z-50 bg-surface/90 backdrop-blur-xl shadow-[0_1px_8px_rgba(107,66,38,0.05)]">
      <div className="h-20 max-w-7xl mx-auto px-gutter-mobile sm:px-gutter flex items-center justify-between gap-space-md">
        <div className="flex items-center gap-space-md shrink-0">
          <Link
            href="/"
            aria-label="Shikhbe Shobai Home"
            className="flex items-center gap-space-sm"
          >
            <Image
              src={SITE_ASSETS.logo}
              alt="Shikhbe Shobai Logo"
              width={160}
              height={66}
              priority
              className="w-auto object-contain h-10 sm:h-11"
            />
          </Link>
        </div>

        <nav
          aria-label="Primary Navigation"
          className="hidden xl:flex items-center gap-space-xs"
        >
          {PUBLIC_NAV_ITEMS.map((item) => {
            const isActive = activePath === item.key;
            const classes = isActive
              ? "px-space-md py-space-sm rounded-lg font-title-md text-label-md bg-primary-container text-on-primary shadow-sm transition-colors"
              : "px-space-md py-space-sm rounded-lg font-label-md text-label-md text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface transition-colors";

            if (item.href.startsWith("#")) {
              return (
                <a key={item.key} href={item.href} className={classes}>
                  {item.label}
                </a>
              );
            }

            return (
              <Link
                key={item.key}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className={classes}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-space-sm sm:gap-space-md">
          <form
            onSubmit={handleSubmit}
            className="relative hidden lg:block w-48 xl:w-60"
            role="search"
          >
            <Search
              aria-hidden="true"
              className="w-[18px] h-[18px] absolute left-space-sm top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none"
            />
            <input
              type="text"
              value={searchValue}
              onChange={(event) => setSearchValue(event.target.value)}
              aria-label="Search courses"
              placeholder="Search courses..."
              className="w-full pl-9 pr-space-sm py-1.5 rounded-lg bg-surface-container-low text-on-surface font-body-sm text-body-sm placeholder:text-on-surface-variant focus:outline-none focus:ring-2 focus:ring-primary-container/20 transition-all"
            />
          </form>

<<<<<<< HEAD
          <div className="flex items-center gap-space-xs sm:gap-space-sm">
            {currentUser ? (
              <>
                <Link
                  href={dashboardUrl}
                  className="px-3 sm:px-space-md py-space-sm rounded-lg bg-primary-container text-on-primary font-label-md text-label-md hover:bg-primary transition-colors shadow-sm font-semibold"
                >
                  {dashboardLabel}
                </Link>
                <Link
                  href={`${dashboardUrl}#announcements`}
                  aria-label={unreadCount > 0 ? `${unreadCount} unread notifications` : "Notifications"}
                  className="relative p-2 text-on-surface-variant hover:text-on-surface transition-colors"
                >
                  <Bell className="w-5 h-5" />
                  {unreadCount > 0 && (
                    <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-error text-on-error text-[10px] font-bold flex items-center justify-center">
                      {unreadCount > 9 ? "9+" : unreadCount}
                    </span>
                  )}
                </Link>
                <Link
                  href="/profile-settings"
                  aria-label="Profile Settings"
                  className="hidden sm:block shrink-0"
                  title={currentUser.full_name || currentUser.email}
                >
                  <img
                    src={currentUser.avatar_path || SITE_ASSETS.headerAvatar}
                    alt={currentUser.full_name || "Profile"}
                    className="w-8 h-8 rounded-full object-cover ring-2 ring-primary-container/40 ml-space-xs"
                  />
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="hidden md:inline-flex px-2.5 py-1 rounded-lg text-on-surface-variant hover:text-error hover:bg-error-container/20 font-caption text-caption font-semibold transition-colors"
                >
                  Sign Out
                </button>
              </>
=======
          <div className="flex items-center gap-space-sm">
            {authUser ? (
              <Link
                href="/student/dashboard"
                className="hidden sm:inline-flex items-center gap-2 px-space-md py-space-sm rounded-lg bg-surface-container-low text-on-surface font-label-md text-label-md font-semibold hover:bg-surface-container-high transition-colors"
              >
                <span>{authUser.full_name}</span>
              </Link>
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
            ) : (
              <>
                <Link
                  href="/login"
                  className="hidden sm:inline-flex px-space-md py-space-sm rounded-lg font-label-md text-label-md text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface transition-colors"
                >
                  Login
                </Link>
                <Link
                  href="/register"
                  className="px-3.5 sm:px-space-md py-space-sm rounded-lg bg-primary-container text-on-primary font-label-md text-label-md hover:bg-primary transition-colors shadow-sm"
                >
                  Register
                </Link>
              </>
            )}
<<<<<<< HEAD
=======
            <Link
              href="/student/dashboard"
              aria-label="Student Dashboard"
              className="hidden sm:block shrink-0"
            >
              <Image
                src={SITE_ASSETS.headerAvatar}
                alt="Profile"
                width={32}
                height={32}
                className="w-8 h-8 rounded-full object-cover ring-2 ring-surface-container-high ml-space-xs"
              />
            </Link>
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileMenuOpen}
              className="xl:hidden inline-flex items-center justify-center w-10 h-10 rounded-lg bg-surface-container-low text-on-surface hover:bg-surface-container-high transition-colors"
            >
              {mobileMenuOpen ? (
                <X className="w-5 h-5" aria-hidden="true" />
              ) : (
                <Menu className="w-5 h-5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="xl:hidden border-t border-outline-variant/40 bg-surface/95 backdrop-blur-xl shadow-lg">
          <div className="max-w-7xl mx-auto px-gutter-mobile sm:px-gutter py-space-md flex flex-col gap-space-md">
            <form onSubmit={handleSubmit} className="relative lg:hidden" role="search">
              <Search
                aria-hidden="true"
                className="w-[18px] h-[18px] absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none"
              />
              <input
                type="text"
                value={searchValue}
                onChange={(event) => setSearchValue(event.target.value)}
                aria-label="Search courses"
                placeholder="Search courses..."
                className="w-full pl-10 pr-space-md py-2.5 rounded-lg bg-surface-container-low text-on-surface font-body-md text-body-md placeholder:text-on-surface-variant focus:outline-none focus:ring-2 focus:ring-primary-container/20"
              />
            </form>

            <nav aria-label="Mobile Navigation" className="flex flex-col gap-1">
              {PUBLIC_NAV_ITEMS.map((item) => {
                const isActive = activePath === item.key;
                const classes = isActive
                  ? "px-space-md py-2.5 rounded-lg font-title-md text-label-md bg-primary-container text-on-primary shadow-sm"
                  : "px-space-md py-2.5 rounded-lg font-label-md text-label-md text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface transition-colors";

                if (item.href.startsWith("#")) {
                  return (
                    <a
                      key={item.key}
                      href={item.href}
                      onClick={() => setMobileMenuOpen(false)}
                      className={classes}
                    >
                      {item.label}
                    </a>
                  );
                }

                return (
                  <Link
                    key={item.key}
                    href={item.href}
                    onClick={() => setMobileMenuOpen(false)}
                    className={classes}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>

            <div className="flex sm:hidden items-center gap-space-sm pt-space-sm border-t border-outline-variant/40">
              {currentUser ? (
                <>
                  <Link
                    href={dashboardUrl}
                    onClick={() => setMobileMenuOpen(false)}
                    className="flex-1 text-center px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md hover:bg-primary transition-colors shadow-sm font-semibold"
                  >
                    {dashboardLabel}
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setMobileMenuOpen(false);
                      handleLogout();
                    }}
                    className="flex-1 text-center px-space-md py-2.5 rounded-lg bg-surface-container text-error font-label-md text-label-md hover:bg-error-container/20 transition-colors font-semibold"
                  >
                    Sign Out
                  </button>
                </>
              ) : (
                <>
                  <Link
                    href="/login"
                    onClick={() => setMobileMenuOpen(false)}
                    className="flex-1 text-center px-space-md py-2.5 rounded-lg bg-surface-container text-on-surface font-label-md text-label-md hover:bg-surface-container-high transition-colors"
                  >
                    Login
                  </Link>
                  <Link
                    href="/register"
                    onClick={() => setMobileMenuOpen(false)}
                    className="flex-1 text-center px-space-md py-2.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md hover:bg-primary transition-colors shadow-sm"
                  >
                    Register
                  </Link>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
