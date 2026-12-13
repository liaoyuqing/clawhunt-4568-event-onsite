import { useEffect, useState } from "react";
import { get, send, fmt } from "../api";
import type { Issue, Person, Shift } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, statusBadge, useEventSelection, usePeople } from "../ui";

export default function Issues(props: { desktop?: boolean }) {
  const [event, picker] = useEventSelection();
  const people = usePeople(event?.id);
  const [pinned, setPinned] = useState<Issue[]>([]);
  const [items, setItems] = useState<Issue[]>([]);
  const [counts, setCounts] = useState<any>({});
  const [shifts, setShifts] = useState<Shift[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [measures, setMeasures] = useState<Record<string, string>>({});
  const [confirmBy, setConfirmBy] = useState<Record<string, string>>({});
  const [fromShift, setFromShift] = useState("");
  const [toShift, setToShift] = useState("");
  const [nextOwner, setNextOwner] = useState("");

  const load = () => {
    if (!event) return;
    get<any>("/events/" + event.id + "/issues?view=workbench")
      .then((r) => { setPinned(r.pinned); setItems(r.items); setCounts(r.counts); })
      .catch((e) => setError(String(e.message || e)));
    get<{ items: Shift[] }>("/events/" + event.id + "/shifts")
      .then((r) => setShifts(r.items))
      .catch(() => undefined);
  };
  useEffect(load, [event?.id]);

  const complete = async (issue: Issue) => {
    setError(""); setNotice("");
    try {
      const done = await send<Issue>("/issues/" + issue.id + "/complete", "POST", {
        measures: measures[issue.id] || "",
        confirmed_by: confirmBy[issue.id] || "",
      });
      setNotice("已完成：" + done.title + "（确认人：" + done.confirmed_by + "）");
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  const handover = async () => {
    if (!fromShift) return;
    setError(""); setNotice("");
    try {
      const unresolved = [...pinned, ...items].filter((i) => i.status !== "resolved");
      const record = await send<any>("/shifts/" + fromShift + "/handover", "POST", {
        to_shift_id: toShift || null,
        next_owner_id: nextOwner || null,
        issue_ids: unresolved.map((i) => i.id),
        note: "交下一班继续跟进",
      });
      setNotice("已交接 " + record.issue_ids.length + " 项给 " + (record.next_owner_name || "下一班") + "，记录已留痕。");
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  const renderIssue = (issue: Issue, urgent?: boolean) => (
    <div key={issue.id} className={"workbench-item" + (urgent ? " urgent" : "")}>
      <div className="toolbar" style={{ justifyContent: "space-between" }}>
        <div>
          <strong>{issue.title}</strong>
          <span className="muted small"> · {issue.area_name || "未标注区域"} · {issue.owner_name || "未指派"}</span>
          <div className="muted small">{issue.source === "device_check" ? "试播勾选自动生成" : "人工上报"} · {fmt(issue.created_at)}</div>
        </div>
        <div className="btn-row">
          {issue.severity === "urgent" && <Badge tone="danger">紧急</Badge>}
          {statusBadge(issue.status)}
        </div>
      </div>
      {issue.status !== "resolved" && (
        <div className="btn-row" style={{ marginTop: 10 }}>
          <input className="input" style={{ flex: "1 1 180px" }} placeholder="处理措施（必填）" value={measures[issue.id] || ""} onChange={(e) => setMeasures({ ...measures, [issue.id]: e.target.value })} />
          <input className="input" style={{ flex: "1 1 140px" }} placeholder="确认人（必填）" value={confirmBy[issue.id] || ""} onChange={(e) => setConfirmBy({ ...confirmBy, [issue.id]: e.target.value })} />
          <button className="btn primary" onClick={() => complete(issue)}>标记完成</button>
        </div>
      )}
      {issue.status === "resolved" && (
        <div className="muted small" style={{ marginTop: 8 }}>措施：{issue.measures} · 确认人：{issue.confirmed_by}</div>
      )}
    </div>
  );

  return (
    <div>
      <PageHead
        eyebrow="现场问题"
        title={props.desktop ? "现场问题与交接" : "手机工作台 · 现场问题"}
        desc="紧急问题永远置顶；完成必须填处理措施和确认人；未完成的事项交接下一班负责人并留下记录。"
        extra={picker}
      />
      <div className="grid grid-3">
        <div className="card stat"><span className="label">全部</span><span className="value">{counts.total ?? 0}</span></div>
        <div className="card stat"><span className="label">未解决</span><span className="value" style={{ color: "var(--warn)" }}>{counts.open ?? 0}</span></div>
        <div className="card stat"><span className="label">紧急</span><span className="value" style={{ color: "var(--danger)" }}>{counts.urgent ?? 0}</span></div>
      </div>
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      <div className="stack mt">
        {pinned.length === 0 && items.length === 0 && <Loading />}
        {pinned.map((i) => renderIssue(i, i.severity === "urgent"))}
        {items.map((i) => renderIssue(i))}
      </div>
      <div className="card mt">
        <strong>交接下一班</strong>
        <p className="muted small">把当前未完成的事项交给下一班，原负责人、接手人和时间都会留在交接记录里；不交接就关闭班次会被拒绝（409）。</p>
        <div className="btn-row">
          <select className="select" value={fromShift} onChange={(e) => setFromShift(e.target.value)}>
            <option value="">从哪个班次交出…</option>
            {shifts.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          <select className="select" value={toShift} onChange={(e) => setToShift(e.target.value)}>
            <option value="">交给哪个班次…</option>
            {shifts.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          <select className="select" value={nextOwner} onChange={(e) => setNextOwner(e.target.value)}>
            <option value="">下一班负责人（可选）…</option>
            {people.map((p: Person) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <button className="btn primary" disabled={!fromShift} onClick={handover}>交接并留痕</button>
        </div>
      </div>
    </div>
  );
}
