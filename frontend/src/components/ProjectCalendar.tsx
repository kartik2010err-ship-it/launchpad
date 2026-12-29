import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { TimelineTask, WeeklyObjective } from "../api/types";
import { ErrorNote } from "./ui";
import { addDays, isoDay, mondayOf, sameDay } from "../lib/dates";

type Item =
  | { kind: "task"; key: string; label: string; done: boolean }
  | { kind: "fair" | "school"; key: string; label: string }
  | { kind: "objective"; key: string; label: string; done: boolean };

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/**
 * A month view of the project's real dates: timeline tasks on their due day,
 * the fair and school deadline, and each week's objectives on its Monday.
 */
export default function ProjectCalendar({
  projectId,
  tasks,
  competitionDate,
  competitionName,
  schoolDeadline,
}: {
  projectId: number;
  tasks: TimelineTask[];
  competitionDate: string | null | undefined;
  competitionName: string | null | undefined;
  schoolDeadline: string | null | undefined;
}) {
  const today = new Date();
  const [month, setMonth] = useState(() => new Date(today.getFullYear(), today.getMonth(), 1));
  const [objectives, setObjectives] = useState<WeeklyObjective[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Six rows of weeks, Monday first, covering the whole month.
  const days = useMemo(() => {
    const first = mondayOf(month);
    return Array.from({ length: 42 }, (_, i) => addDays(first, i));
  }, [month]);
  const gridStart = days[0];
  const gridEnd = days[days.length - 1];

  useEffect(() => {
    setError(null);
    api
      .objectivesBetween(projectId, isoDay(gridStart), isoDay(gridEnd))
      .then(setObjectives)
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load objectives."));
  }, [projectId, gridStart, gridEnd]);

  const byDay = useMemo(() => {
    const map = new Map<string, Item[]>();
    const push = (day: string, item: Item) => map.set(day, [...(map.get(day) ?? []), item]);
    for (const task of tasks) {
      if (task.due_date) {
        push(task.due_date.slice(0, 10), {
          kind: "task",
          key: `t${task.id}`,
          label: task.title,
          done: task.status === "complete",
        });
      }
    }
    if (competitionDate) push(competitionDate.slice(0, 10), { kind: "fair", key: "fair", label: competitionName || "Fair day" });
    if (schoolDeadline) push(schoolDeadline.slice(0, 10), { kind: "school", key: "school", label: "School deadline" });
    for (const objective of objectives) {
      push(objective.week_start, {
        kind: "objective",
        key: `o${objective.id}`,
        label: objective.text,
        done: Boolean(objective.done_at),
      });
    }
    return map;
  }, [tasks, competitionDate, competitionName, schoolDeadline, objectives]);

  const monthLabel = month.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  const anythingThisMonth = days.some(
    (day) => day.getMonth() === month.getMonth() && (byDay.get(isoDay(day))?.length ?? 0) > 0,
  );

  return (
    <div className="cal">
      <div className="cal__head">
        <h2 className="cal__month" aria-live="polite">
          {monthLabel}
        </h2>
        <div className="cal__nav" role="group" aria-label="Choose month">
          <button
            type="button"
            className="btn btn--quiet btn--small"
            aria-label="Previous month"
            onClick={() => setMonth((m) => new Date(m.getFullYear(), m.getMonth() - 1, 1))}
          >
            ‹
          </button>
          <button
            type="button"
            className="btn btn--quiet btn--small"
            onClick={() => setMonth(new Date(today.getFullYear(), today.getMonth(), 1))}
          >
            Today
          </button>
          <button
            type="button"
            className="btn btn--quiet btn--small"
            aria-label="Next month"
            onClick={() => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + 1, 1))}
          >
            ›
          </button>
        </div>
      </div>

      <ul className="cal__legend" aria-label="Key">
        <li><span className="cal__chip cal__chip--task">Task due</span></li>
        <li><span className="cal__chip cal__chip--objective">Week's objective</span></li>
        <li><span className="cal__chip cal__chip--fair">Fair / deadline</span></li>
      </ul>

      {error && <ErrorNote message={error} />}
      {!anythingThisMonth && <p className="muted cal__empty">Nothing scheduled in {monthLabel}.</p>}

      <div className="cal__grid" role="list">
        {WEEKDAYS.map((name) => (
          <div key={name} className="cal__weekday" aria-hidden="true">
            {name}
          </div>
        ))}
        {days.map((day) => {
          const items = byDay.get(isoDay(day)) ?? [];
          const outside = day.getMonth() !== month.getMonth();
          const classes = [
            "cal__day",
            outside ? "is-outside" : "",
            sameDay(day, today) ? "is-today" : "",
            items.length === 0 || outside ? "is-empty" : "",
          ]
            .filter(Boolean)
            .join(" ");
          return (
            <div key={isoDay(day)} className={classes} role="listitem">
              <div className="cal__date">
                <span className="cal__date-num">{day.getDate()}</span>
                <span className="cal__date-long">
                  {day.toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" })}
                </span>
                {sameDay(day, today) && <span className="sr-only"> (today)</span>}
              </div>
              {items.map((item) => (
                <div
                  key={item.key}
                  className={`cal__chip cal__chip--${item.kind === "school" ? "fair" : item.kind}${
                    "done" in item && item.done ? " is-done" : ""
                  }`}
                  title={item.label}
                >
                  {item.kind === "objective" ? "◎ " : ""}
                  {item.label}
                  {"done" in item && item.done && <span className="sr-only"> (done)</span>}
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

