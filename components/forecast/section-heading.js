import { CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function SectionHeading({ number, title, description, children }) {
  return (
    <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-4 border-b px-5 pb-5 sm:px-6">
      <div className="flex gap-3.5">
        <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md border bg-muted/40 font-mono text-xs text-muted-foreground" aria-hidden="true">{number}</span>
        <div>
          <CardTitle className="text-base font-semibold leading-7">{title}</CardTitle>
          <CardDescription className="mt-1 text-sm leading-relaxed">{description}</CardDescription>
        </div>
      </div>
      {children}
    </CardHeader>
  );
}
