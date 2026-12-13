import { useEffect, useState } from "react";
import { get, send } from "../api";
import type { Material, Person } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection, usePeople } from "../ui";

const PROVIDER_TONE: Record<string, any> = {
  organizer_stock: "info", partner: "plain", contestant_self: "warn",
};

export default function Materials() {
  const [event, picker] = useEventSelection();
  const people = usePeople(event?.id);
  const [view, setView] = useState<"purchase" | "setup">("purchase");
  const [items, setItems] = useState<Material[]>([]);
  const [warnings, setWarnings] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [keeper, setKeeper] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");

  const load = () => {
    if (!event) return;
    get<{ items: Material[]; warnings: any[] }>("/events/" + event.id + "/materials?view=" + view)
      .then((r) => { setItems(r.items); setWarnings(r.warnings || []); })
      .catch((e) => setError(String(e.message || e)));
  };
  useEffect(load, [event?.id, view]);

  const transfer = async (m: Material) => {
    const to = keeper[m.id];
    if (!to) return;
    setError(""); setNotice("");
    try {
      const log = await send<any>("/materials/" + m.id + "/custody", "POST", { keeper_to_id: to, note: "现场工作台交接" });
      setNotice("已交接：" + (log.keeper_from_name || "未登记") + " → " + log.keeper_to_name + "（" + new Date(log.at).toLocaleString("zh-CN") + "）");
      load();
    } catch (e: any) {
      setError(String(e.message || e));
    }
  };

  return (
    <div>
      <PageHead
        eyebrow="物料"
        title="采购清单与布展核对表"
        desc="同一份物料数据的两个视图：采购清单只含主办方备货；布展核对表包含选手自备与未分类历史数据。"
        extra={picker}
      />
      <div className="toolbar">
        <div className="tabs">
          <button className={view === "purchase" ? "on" : ""} onClick={() => setView("purchase")}>采购清单</button>
          <button className={view === "setup" ? "on" : ""} onClick={() => setView("setup")}>布展核对表</button>
        </div>
        <span className="muted small">共 {items.length} 项</span>
      </div>
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      {view === "setup" && warnings.length > 0 && (
        <div className="notice warn mt">
          有 {warnings.length} 项历史物料未分类，采购清单不会包含它们，请在布展核对表里补齐提供方：{warnings.map((w) => w.name).join("、")}
        </div>
      )}
      <div className="card mt">
        {items.length === 0 ? <Loading /> : (
          <table>
            <thead>
              <tr>
                <th>物料</th><th>提供方</th><th>保管人</th><th>位置</th><th>状态</th>
                {view === "setup" && <th>交接给</th>}
              </tr>
            </thead>
            <tbody>
              {items.map((m) => (
                <tr key={m.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{m.name} <span className="muted small">× {m.quantity}</span></div>
                    {m.is_device && <Badge tone="info">需试播</Badge>}
                  </td>
                  <td><Badge tone={PROVIDER_TONE[m.provider_type || ""] || "plain"}>{m.provider_label}</Badge></td>
                  <td>{m.keeper_name || <span className="muted">未指派</span>}</td>
                  <td className="muted small">{m.location || "—"}</td>
                  <td><Badge tone={m.status === "arrived" ? "ok" : "plain"}>{m.status}</Badge></td>
                  {view === "setup" && (
                    <td>
                      <div className="btn-row">
                        <select className="select" value={keeper[m.id] || ""} onChange={(e) => setKeeper({ ...keeper, [m.id]: e.target.value })}>
                          <option value="">选人…</option>
                          {people.map((p: Person) => <option key={p.id} value={p.id}>{p.name}</option>)}
                        </select>
                        <button className="btn" disabled={!keeper[m.id]} onClick={() => transfer(m)}>交接</button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div className="notice info mt">
        选手自备的海报不计入采购清单，但布展当天仍要在核对表里确认到位；交接保管人会留下“原保管人 / 新保管人 / 时间”记录，直接改保管人会被拒绝。
      </div>
    </div>
  );
}
