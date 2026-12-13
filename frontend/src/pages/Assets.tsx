import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get, send, fmt } from "../api";
import type { Asset, AssetVersion } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, statusBadge, useEventSelection } from "../ui";

export default function Assets() {
  const [event, picker] = useEventSelection();
  const [items, setItems] = useState<Asset[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [draft, setDraft] = useState<Record<string, string>>({});

  const load = () => {
    if (!event) return;
    get<{ items: Asset[] }>("/events/" + event.id + "/assets")
      .then((r) => setItems(r.items))
      .catch((e) => setError(String(e.message || e)));
  };
  useEffect(load, [event?.id]);

  const newVersion = async (a: Asset) => {
    const text = draft[a.id];
    if (!text) return;
    setError(""); setNotice("");
    try {
      const v = await send<AssetVersion>("/assets/" + a.id + "/versions", "POST", { content_text: text, filename: a.kind + ".txt" });
      setNotice("已上传第 " + v.version_no + " 版，状态为草稿；审核通过后才能被选为权益凭证。");
      setDraft({ ...draft, [a.id]: "" });
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  const approve = async (v: AssetVersion) => {
    setError(""); setNotice("");
    try {
      await send("/asset-versions/" + v.id + "/review", "POST", { status: "approved" });
      setNotice("第 " + v.version_no + " 版已审核通过。");
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  return (
    <div>
      <PageHead
        eyebrow="内容素材库"
        title="素材、版本与审核"
        desc="版本只追加、不覆盖；审核通过的版本才能用于品牌权益交付，历史版本仍可按原样查看和下载。"
        extra={picker}
      />
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      <div className="stack mt">
        {items.length === 0 && <Loading />}
        {items.map((a) => (
          <div className="card" key={a.id}>
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <div>
                <strong>{a.name}</strong>
                <span className="muted small"> · {a.kind} · {a.versions.length} 个版本</span>
              </div>
              <Link className="btn" to={"/impact?asset=" + a.id}>查看影响清单</Link>
            </div>
            <table style={{ marginTop: 8 }}>
              <thead><tr><th>版本</th><th>状态</th><th>sha256</th><th>发布</th><th>操作</th></tr></thead>
              <tbody>
                {a.versions.map((v) => (
                  <tr key={v.id}>
                    <td>v{v.version_no}</td>
                    <td>{statusBadge(v.status)}</td>
                    <td className="mono">{v.sha256.slice(0, 12)}…</td>
                    <td className="muted small">{v.published_at ? fmt(v.published_at) : "未发布"}</td>
                    <td>
                      <div className="btn-row">
                        {v.status !== "approved" && <button className="btn" onClick={() => approve(v)}>审核通过</button>}
                        <a className="btn ghost" href={"/api/v1/assets/" + a.id + "/versions/" + v.version_no + "/file"} target="_blank" rel="noreferrer">下载原文件</a>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="btn-row" style={{ marginTop: 10 }}>
              <input className="input" style={{ flex: 1, minWidth: 220 }} placeholder="粘贴新版本文本内容（例如新群二维码内容）" value={draft[a.id] || ""} onChange={(e) => setDraft({ ...draft, [a.id]: e.target.value })} />
              <button className="btn primary" disabled={!draft[a.id]} onClick={() => newVersion(a)}>追加新版本</button>
            </div>
          </div>
        ))}
        {items.length === 0 && <Empty title="还没有素材">先由运营登记素材，再上传版本。</Empty>}
      </div>
      <div className="notice info mt">
        审核状态是硬门槛：未审核或已驳回的版本，权益交付接口返回 422（asset_not_approved），在“可选用版本”里也查不到。
      </div>
    </div>
  );
}
