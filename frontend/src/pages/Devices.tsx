import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get, send } from "../api";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection } from "../ui";

type Device = {
  material_id: string; name: string; location?: string | null;
  keeper_id?: string | null; keeper_name?: string | null;
  last_result?: string | null; last_issue_id?: string | null;
};

const RESULT: Record<string, [string, any]> = {
  ok: ["正常", "ok"], missing: ["缺件", "danger"], abnormal: ["异常", "warn"],
};

export default function Devices() {
  const [event, picker] = useEventSelection();
  const [items, setItems] = useState<Device[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = () => {
    if (!event) return;
    get<{ items: Device[] }>("/devices/" + event.id)
      .then((r) => setItems(r.items))
      .catch((e) => setError(String(e.message || e)));
  };
  useEffect(load, [event?.id]);

  const check = async (d: Device, result: string) => {
    setError(""); setNotice("");
    try {
      const out = await send<any>("/events/" + event!.id + "/device-checks", "POST", {
        material_id: d.material_id, result, round: 1, note: notes[d.material_id] || null,
      });
      setNotice(out.issue_id
        ? "已记录缺件，并自动生成现场问题（负责人：" + (d.keeper_name || "未指派") + "）。"
        : "已记录：设备正常。");
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  return (
    <div>
      <PageHead
        eyebrow="手机竖屏 · 375"
        title="试播勾选"
        desc="逐台设备勾选试播结果；勾“缺件/异常”会带着区域和保管人自动生成一条现场问题。"
        extra={picker}
      />
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      <div className="stack mt">
        {items.length === 0 && <Loading />}
        {items.map((d) => (
          <div className="card" key={d.material_id}>
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <div>
                <strong>{d.name}</strong>
                <div className="muted small">{d.location || "未标注位置"} · 保管人 {d.keeper_name || "未指派"}</div>
              </div>
              {d.last_result ? <Badge tone={RESULT[d.last_result]?.[1] || "plain"}>{RESULT[d.last_result]?.[0] || d.last_result}</Badge> : <Badge tone="plain">未试播</Badge>}
            </div>
            <input className="input" style={{ width: "100%", marginTop: 10 }} placeholder="备注（缺什么件 / 什么异常）" value={notes[d.material_id] || ""} onChange={(e) => setNotes({ ...notes, [d.material_id]: e.target.value })} />
            <div className="btn-row" style={{ marginTop: 10 }}>
              <button className="btn primary" onClick={() => check(d, "ok")}>正常</button>
              <button className="btn danger" onClick={() => check(d, "missing")}>缺件</button>
              <button className="btn" onClick={() => check(d, "abnormal")}>异常</button>
              {d.last_issue_id && <Link className="btn ghost" to="/m/issues">看已生成的问题</Link>}
            </div>
          </div>
        ))}
        {items.length === 0 && <Empty title="没有需要试播的设备">物料里勾了“需试播”的设备会出现在这里。</Empty>}
      </div>
    </div>
  );
}
