"use client";

import { createContext, useContext } from "react";

import type { AppUser } from "@/app/app-nav";

export const UpdateAuthUserContext = createContext<((user: AppUser) => void) | null>(null);

export function useUpdateAuthUser() {
  const updateUser = useContext(UpdateAuthUserContext);
  if (!updateUser) throw new Error("Account must be inside the app shell.");
  return updateUser;
}
