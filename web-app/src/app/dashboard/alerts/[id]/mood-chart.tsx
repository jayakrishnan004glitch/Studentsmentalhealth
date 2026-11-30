import { formatDate } from "@/lib/format";
import type { DaySummary } from "@/lib/types";

/** Bars = mood average (1–5); dots = sleep hours. Empty days show as gaps. */
export function MoodChart({ days }: { days: DaySummary[] }) {
  const logged = days.filter((d) => d.entries > 0).length;
  if (logged === 0) {
    return <p className="mt-3 text-sm text-zinc-500">No mood entries in the last 14 days.</p>;
  }
  const W = 560;
  const H = 140;
  const pad = 4;
  const slot = W / days.length;
  const bar = slot * 0.55;
  const y = (mood: number) => H - (mood / 5) * (H - pad);
  const ySleep = (h: number) => H - (Math.min(h, 12) / 12) * (H - pad);

  return (
    <figure className="mt-4">
      <svg
        viewBox={`0 0 ${W} ${H + 18}`}
        className="w-full"
        role="img"
        aria-label={`Mood logged on ${logged} of ${days.length} days`}
      >
        {[1, 3, 5].map((m) => (
          <line
            key={m}
            x1={0}
            x2={W}
            y1={y(m)}
            y2={y(m)}
            className="stroke-zinc-200 dark:stroke-zinc-800"
            strokeDasharray="3 4"
          />
        ))}
        {days.map((d, i) => {
          const x = i * slot + (slot - bar) / 2;
          return (
            <g key={d.date}>
              <title>
                {`${formatDate(d.date)}: ${
                  d.mood_avg == null ? "no entry" : `mood ${d.mood_avg.toFixed(1)}/5`
                }${d.sleep_avg == null ? "" : `, sleep ${d.sleep_avg.toFixed(1)} h`}`}
              </title>
              {d.mood_avg != null && (
                <rect
                  x={x}
                  y={y(d.mood_avg)}
                  width={bar}
                  height={H - y(d.mood_avg)}
                  rx={3}
                  className={d.mood_avg <= 2 ? "fill-red-400" : d.mood_avg < 3.5 ? "fill-amber-400" : "fill-teal-500"}
                />
              )}
              {d.sleep_avg != null && (
                <circle cx={x + bar / 2} cy={ySleep(d.sleep_avg)} r={3.5} className="fill-indigo-600 dark:fill-indigo-400" />
              )}
              {(i === 0 || i === days.length - 1 || i % 4 === 0) && (
                <text
                  x={x + bar / 2}
                  y={H + 14}
                  textAnchor="middle"
                  className="fill-zinc-500 text-[10px]"
                >
                  {formatDate(d.date)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <figcaption className="mt-2 flex gap-4 text-xs text-zinc-500">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-teal-500" /> Mood (1 low – 5 high)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-indigo-600" /> Sleep (0–12 h)
        </span>
      </figcaption>
    </figure>
  );
}
