import { useSeen } from "@/lib/motion"
import { cn } from "@/lib/utils"

const STEPS = [
  {
    title: "The chart finds the gap",
    text: "Medicine times, readings, and visits are already there, so a call starts with a reason.",
  },
  {
    title: "The call asks about it",
    text: "Your parent answers a normal phone call. Nothing to install and nothing to press.",
  },
  {
    title: "The answer lands on the chart",
    text: "Doses, readings, and concerns are saved as fields, labelled by how they are known.",
  },
  {
    title: "The right person follows up",
    text: "Family sees what needs a call. Urgent symptoms go to the care team’s list.",
  },
]

/** Four steps inside a closed line. The open point goes round it once, then rests at the start. */
export function LoopSteps() {
  const [ref, seen] = useSeen<HTMLDivElement>()
  return (
    <div ref={ref} className="relative rounded-3xl border-2 border-sage/35 px-6 pt-8 pb-10 md:px-8">
      <span aria-hidden="true" className={cn("loop-runner", seen && "loop-runner-play")} />
      <ol className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((step, index) => (
          <li key={step.title}>
            <h3 className="font-display text-lg leading-snug font-semibold">
              <span className="text-sage">{index + 1}. </span>
              {step.title}
            </h3>
            <p className="mt-2 leading-7 text-muted">{step.text}</p>
          </li>
        ))}
      </ol>
      <p className="absolute bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2 bg-canvas px-3 text-sm font-semibold whitespace-nowrap text-sage">
        Then the next call starts here
      </p>
    </div>
  )
}
