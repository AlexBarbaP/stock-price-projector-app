import { Card, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

const bars = (widths: number[]) =>
  widths.map((w, i) => <Skeleton key={i} className="h-4" style={{ width: `${w}%` }} />);

/** D07 Box3-loading: the value table, the rates and the calculation as skeletons in their final shape. */
export function Box3Skeleton() {
  return (
    <div className="grid grid-cols-12 items-start gap-4">
      <div className="col-span-7 flex flex-col gap-4">
        <section
          aria-busy="true"
          aria-label="Value on 1 jan loading"
          className="rounded-lg border border-border bg-card"
        >
          <div className="flex min-h-[52px] items-center border-b border-border p-3">
            <Skeleton className="h-[18px] w-[170px]" />
          </div>
          <div className="flex flex-col gap-[22px] px-3 py-4">{bars([90, 94, 88, 92, 86])}</div>
        </section>
        <Card aria-busy="true" aria-label="Rates loading" className="p-5">
          <Skeleton className="h-[18px] w-[140px]" />
          <div className="mt-4 grid grid-cols-3 gap-4">
            <Skeleton className="h-11" />
            <Skeleton className="h-11" />
            <Skeleton className="h-11" />
          </div>
        </Card>
      </div>
      <Card aria-busy="true" aria-label="Calculation loading" className="col-span-5 gap-4 p-5">
        <div>
          <CardTitle>Calculation</CardTitle>
          <Skeleton className="mt-1.5 h-3.5 w-[360px] max-w-full" />
        </div>
        <div className="flex flex-col gap-[22px]">
          {[50, 62, 45, 56].map((w, i) => (
            <div key={i} className="flex items-center gap-3">
              <Skeleton className="size-6 rounded-full" />
              <div className="flex-1">
                <Skeleton className="h-4" style={{ width: `${w}%` }} />
                <Skeleton className="mt-1.5 h-[13px] w-[55%]" />
              </div>
              <Skeleton className="h-5 w-[90px]" />
            </div>
          ))}
        </div>
        <Skeleton className="h-20" />
      </Card>
    </div>
  );
}
