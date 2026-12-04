import type { Metadata } from "next";
import Workspace from "@/showcase/workspace";

export const metadata: Metadata = { title: "Experience" };

export default function ExperiencePage() {
  return <Workspace />;
}
