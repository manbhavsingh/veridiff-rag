import { Hero } from "@/components/home/Hero";
import { Pipeline } from "@/components/home/Pipeline";
import { ProblemDemo } from "@/components/home/ProblemDemo";
import { Guarantees } from "@/components/home/Guarantees";
import { WorkspaceLinks } from "@/components/home/WorkspaceLinks";

export default function HomePage() {
  return (
    <div className="flex flex-col gap-24 lg:gap-32 pb-8">
      <Hero />
      <ProblemDemo />
      <Pipeline />
      <Guarantees />
      <WorkspaceLinks />
    </div>
  );
}
