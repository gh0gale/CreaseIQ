import { redirect } from "next/navigation";

// Fan selection and custom setup moved into the #fans section of the single showcase page (M7–M8-R).
export default function StartPage() {
  redirect("/#fans");
}
