import { redirect } from "next/navigation";

// The evaluator workspace became the #simulation section of the single showcase page (M7–M8-R).
export default function ExperiencePage() {
  redirect("/#simulation");
}
