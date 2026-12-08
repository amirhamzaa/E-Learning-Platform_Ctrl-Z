"use client";

import { useEffect, useState } from "react";
import {
  getCurrentUser,
  getStoredToken,
  getStoredUser,
  saveAuthSession,
} from "@/lib/auth";

/**
 * React hook that returns the currently authenticated user from localStorage
 * and refreshes it from /api/v1/auth/me when an access token is present.
 */
export function useAuthUser() {
  const [user, setUser] = useState(null);

  useEffect(() => {
    const stored = getStoredUser();
    if (stored) {
      setUser(stored);
    }

    const token = getStoredToken();
    if (token) {
      getCurrentUser()
        .then((freshUser) => {
          if (freshUser) {
            setUser(freshUser);
            saveAuthSession(null, freshUser);
          }
        })
        .catch(() => {
          // Ignore network/auth refresh errors and keep stored user
        });
    }
  }, []);

  return user;
}
