import type { Metadata } from "next";
import Onboarding from "@/features/f1_tracking/onboarding";

export const metadata: Metadata = { title: "Choose a fan" };

export default function StartPage() {
  return <Onboarding />;
}
