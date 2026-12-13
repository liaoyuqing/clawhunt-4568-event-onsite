import { ReactNode, useEffect, useMemo, useState } from "react";
import { get } from "./api";
import type { EventInfo, Person } from "./types";

let eventsPromise: Promise<EventInfo[]> | null = null;

export function useEvents(): EventInfo[] {
  const [events, setEvents] = useState<EventInfo[]>([]);
  useEffect(() => {
    if (!eventsPromise) {
      eventsPromise = get<{ items: EventInfo[] }>("/events").then((r) => r.items);
    }
    let alive = true;
    eventsPromise.then((items) => alive && setEvents(items)).catch(() => undefined);
    return () => { alive = false; };
  }, []);
  return events;
}

export function usePeople(eventId?: string): Person[] {
  const [people, setPeople] = useState<Person[]>([]);
  useEffect(() => {
    if (!eventId) return;
    let alive = true;
    get<{ items: Person[] }>("/events/" + eventId + "/people")
      .then((r) => alive && setPeople(r.items))
      .catch(() => alive && setPeople([]));
    return () => { alive = false; };
  }, [eventId]);
  return people;
}

export function useStored(key: string, fallback = ""): [string, (v: string) => void] {
  const [value, setValue] = useState(() => localStorage.getItem(key) || fallback);
  const set = (next: string) => {
    localStorage.setItem(key, next);
    setValue(next);
  };
  return [value, set];
}

export function useEventSelection(): [EventInfo | undefined, ReactNode] {
  const events = useEvents();
  const [eventId, setEventId] = useStored("evt06.event", "");
  useEffect(() => {
    if (!eventId && events.length) setEventId(events[0].id);
  }, [events, eventId]);
  const event = useMemo(() => events.find((e) => e.id === eventId), [events, eventId]);
  const picker = (
    <label className="toolbar small muted">
      活动
      <select className="select" value={eventId} onChange={(e) => setEventId(e.target.value)}>
        {events.map((e) => (
          <option key={e.id} value={e.id}>{e.name}</option>
        ))}
      </select>
    </label>
  );
  return [event, picker];
}

export function PageHead(props: { eyebrow: string; title: string; desc: string; extra?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <div className="eyebrow">{props.eyebrow}</div>
        <h1>{props.title}</h1>
        <p>{props.desc}</p>
      </div>
      {props.extra}
    </div>
  );
}

export function Badge(props: { tone?: "ok" | "warn" | "danger" | "info" | "plain"; children: ReactNode }) {
  return <span className={"badge " + (props.tone || "plain")}>{props.children}</span>;
}

export function Empty(props: { title: string; children?: ReactNode }) {
  return <div className="empty"><strong>{props.title}</strong>{props.children}</div>;
}

export function Loading(props: { label?: string }) {
  return <div className="empty">{props.label || "加载中…"}</div>;
}

export function ErrorBox(props: { error: string }) {
  if (!props.error) return null;
  return <div className="notice danger" style={{ marginTop: 12 }}>{props.error}</div>;
}

export function statusBadge(status: string): ReactNode {
  const map: Record<string, [any, string]> = {
    approved: ["ok", "审核通过"],
    pending_review: ["warn", "待审核"],
    rejected: ["danger", "已驳回"],
    draft: ["plain", "草稿"],
    open: ["warn", "待处理"],
    resolved: ["ok", "已完成"],
    handed_over: ["info", "已交接"],
    closed: ["plain", "已关闭"],
  };
  const entry = map[status] || ["plain", status];
  return <Badge tone={entry[0]}>{entry[1]}</Badge>;
}

export function fill(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const text = String(value);
  return text.trim() ? text : "—";
}
