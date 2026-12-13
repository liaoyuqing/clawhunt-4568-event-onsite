import { useEffect, useState } from "react";
import { fmt, get } from "../api";
import type { Person } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection, usePeople, useStored } from "../ui";

type Mine = {
  shift_id: string; shift_name: string; role: string; duties?: string | null;
  start_at: string; end_at: string; task?: string | null;
  successor_person_id?: string | null; successor_name?: string | null;
};

export default function MyShifts() {
  const [event, picker] = useEventSelection();
  const people = usePeople(event?.id);
  const [personId, setPersonId] = useStored("evt06.person", "");
  const [items, setItems] = useState<Mine[]>([]);
  const [released, setReleased] = useState<any[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!personId && people.length) setPersonId(people[0].id);
  }, [people, personId]);

  useEffect(() => {
    if (!personId) return;
    get<any>("/me/shifts?person_id=" + personId)
      .then((r) => { setItems(r.items); setReleased(r.released); })
      .catch((e) => setError(String(e.message || e)));
  }, [personId]);

  return (
    <div>
      <PageHead
        eyebrow="手机竖屏 · 375"
        title="我的班次"
        desc="只看自己的任务、时间、地点与接手人；换出去的班会显示“已交给谁”。"
        extra={picker}
      />
      <div className="toolbar">
        <label className="small muted">我是
          <select className="select" value={personId} onChange={(e) => setPersonId(e.target.value)}>
            <option value="">选择本人…</option>
            {people.map((p: Person) => <option key={p.id} value={p.id}>{p.name}（{p.role}）</option>)}
          </select>
        </label>
      </div>
      <ErrorBox error={error} />
      <div className="stack mt">
        {!personId && <Loading label="请选择本人" />}
        {personId && items.length === 0 && <Empty title="今天没有排给你的班次">如果临时换班，记录会出现在下面。</Empty>}
        {items.map((s) => (
          <div className="card" key={s.shift_id}>
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <strong>{s.shift_name}</strong>
              <Badge tone="info">{s.role}</Badge>
            </div>
            <div className="kv" style={{ marginTop: 10 }}>
              <dt>时间</dt><dd>{fmt(s.start_at)} → {new Date(s.end_at).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Shanghai" })}</dd>
              <dt>我的任务</dt><dd>{s.task || "未填写"}</dd>
              <dt>职责</dt><dd>{s.duties || "—"}</dd>
              <dt>接手人</dt><dd>{s.successor_name || "—"}</dd>
            </div>
          </div>
        ))}
        {released.length > 0 && (
          <div className="card">
            <strong>已换出的班</strong>
            <div className="list" style={{ marginTop: 8 }}>
              {released.map((r, i) => (
                <div className="list-row" key={i}>
                  <div>
                    <div style={{ fontWeight: 600 }}>已交给 {r.to_person_name}</div>
                    <div className="muted small">{fmt(r.at)}</div>
                  </div>
                  <Badge tone="info">已交接</Badge>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}