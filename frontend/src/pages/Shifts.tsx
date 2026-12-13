import { useEffect, useState } from "react";
import { get, send } from "../api";
import type { Person, Shift } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection, usePeople } from "../ui";

export default function Shifts() {
  const [event, picker] = useEventSelection();
  const people = usePeople(event?.id);
  const [items, setItems] = useState<Shift[]>([]);
  const [gaps, setGaps] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [choice, setChoice] = useState<Record<string, string>>({});
  const [swapTo, setSwapTo] = useState<Record<string, string>>({});

  const load = () => {
    if (!event) return;
    get<{ items: Shift[]; gaps: any[] }>("/events/" + event.id + "/shifts")
      .then((r) => { setItems(r.items); setGaps(r.gaps); })
      .catch((e) => setError(String(e.message || e)));
  };
  useEffect(load, [event?.id]);

  const assign = async (s: Shift) => {
    const personId = choice[s.id];
    if (!personId) return;
    setError(""); setNotice("");
    try {
      const a = await send<any>("/shifts/" + s.id + "/assignments", "POST", { person_id: personId });
      setNotice("已排班：" + a.person_name + " → " + s.name);
      load();
    } catch (e: any) {
      setError(String(e.message || e));
    }
  };

  const swap = async (s: Shift) => {
    const to = swapTo[s.id];
    if (!to) return;
    setError(""); setNotice("");
    try {
      const log = await send<any>("/shifts/" + s.id + "/swap", "POST", { to_person_id: to, note: "现场换班" });
      setNotice("已换班：" + log.from_person_name + " → " + log.to_person_name + "，记录已留痕");
      load();
    } catch (e: any) {
      setError(String(e.message || e));
    }
  };

  return (
    <div>
      <PageHead
        eyebrow="岗位"
        title="班次、到岗缺口与换班"
        desc="同一个班次应到几人、实到几人一眼可见；同一个人两个班次重叠会被拦下，换班留下原/新交接人记录。"
        extra={picker}
      />
      {gaps.length > 0 && (
        <div className="notice warn">
          还有 {gaps.reduce((n, g) => n + g.missing, 0)} 个到岗缺口：{gaps.map((g) => g.name + " 缺 " + g.missing + " 人").join("；")}
        </div>
      )}
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      <div className="stack mt">
        {items.length === 0 && <Loading />}
        {items.map((s) => (
          <div className="card" key={s.id}>
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <div>
                <strong style={{ fontSize: 16 }}>{s.name}</strong>
                <span className="muted small"> · {s.role} · {s.area_name || "未标注区域"}</span>
                <div className="muted small">{s.start_at.slice(0, 16).replace("T", " ")} → {s.end_at.slice(11, 16)}</div>
              </div>
              {s.missing > 0 ? <Badge tone="warn">缺 {s.missing} 人</Badge> : <Badge tone="ok">已到齐</Badge>}
            </div>
            <div className="list" style={{ marginTop: 10 }}>
              {s.assignments.map((a) => (
                <div className="list-row" key={a.id}>
                  <div className="toolbar">
                    <span className="person-dot">{a.person_name.slice(-2)}</span>
                    <div>
                      <div style={{ fontWeight: 600 }}>{a.person_name}</div>
                      <div className="muted small">{a.task || "未填任务"}{a.successor_name ? " · 接手：" + a.successor_name : ""}</div>
                    </div>
                  </div>
                  <span className="muted small mono">{a.id.slice(0, 8)}</span>
                </div>
              ))}
              {s.assignments.length === 0 && <Empty title="还没有人排进这个班次" />}
            </div>
            <div className="btn-row" style={{ marginTop: 12 }}>
              <select className="select" value={choice[s.id] || ""} onChange={(e) => setChoice({ ...choice, [s.id]: e.target.value })}>
                <option value="">排人…</option>
                {people.map((p: Person) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <button className="btn primary" disabled={!choice[s.id]} onClick={() => assign(s)}>加入班次</button>
              <span className="muted small">或换班给</span>
              <select className="select" value={swapTo[s.id] || ""} onChange={(e) => setSwapTo({ ...swapTo, [s.id]: e.target.value })}>
                <option value="">接手人…</option>
                {people.map((p: Person) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <button className="btn" disabled={!swapTo[s.id]} onClick={() => swap(s)}>换班并留痕</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
