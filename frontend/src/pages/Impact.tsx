import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { get, send } from "../api";
import type { Asset, ImpactList } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection, fill } from "../ui";

const LABEL: Record<string, string> = { reissue: "重出", reprint: "重印", void: "作废" };

export default function Impact() {
  const [event, picker] = useEventSelection();
  const [params] = useSearchParams();
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState(params.get("asset") || "");
  const [impact, setImpact] = useState<ImpactList | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!event) return;
    get<{ items: Asset[] }>("/events/" + event.id + "/assets")
      .then((r) => {
        setAssets(r.items);
        if (!assetId && r.items.length) setAssetId(r.items[0].id);
      })
      .catch((e) => setError(String(e.message || e)));
  }, [event?.id]);

  const load = () => {
    if (!assetId) return;
    get<ImpactList>("/assets/" + assetId + "/impact")
      .then(setImpact)
      .catch((e) => setError(String(e.message || e)));
  };
  useEffect(load, [assetId]);

  const decide = async (itemId: string, decision: string) => {
    setError(""); setNotice("");
    try {
      await send("/impact-items/" + itemId, "PATCH", { decision });
      setNotice("已登记处置：" + LABEL[decision] + "。");
      load();
    } catch (e: any) { setError(String(e.message || e)); }
  };

  const asset = assets.find((a) => a.id === assetId);

  return (
    <div>
      <PageHead
        eyebrow="素材替换"
        title="换新之后，哪些海报要跟着动"
        desc="发布新版本时自动把引用旧版本的海报/引导/待发布稿收进影响清单；逐份选择重出、重印或作废后清单才会关闭。"
        extra={picker}
      />
      <div className="toolbar">
        <label className="small muted">素材
          <select className="select" value={assetId} onChange={(e) => setAssetId(e.target.value)}>
            <option value="">选择素材…</option>
            {assets.map((a) => <option key={a.id} value={a.id}>{a.name}（{a.kind}）</option>)}
          </select>
        </label>
        <button className="btn" onClick={load}>刷新清单</button>
      </div>
      <ErrorBox error={error} />
      {notice && <div className="notice info mt">{notice}</div>}
      {!impact ? <Loading /> : (
        <>
          <div className="card mt">
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <div>
                <strong>{asset?.name || "素材"}</strong>
                <div className="muted small">当前版本 v{fill(impact.current_version_no as any)} · 待处理 {impact.open_count} 项</div>
              </div>
              {impact.status === "closed" ? <Badge tone="ok">清单已关闭</Badge> : impact.status === "empty" ? <Badge tone="plain">没有引用</Badge> : <Badge tone="warn">清单开启中</Badge>}
            </div>
            {impact.items.length === 0 ? (
              <Empty title="没有需要跟进的引用">发布新版本后，引用旧版本的海报会自动出现在这里。</Empty>
            ) : (
              <div className="stack" style={{ marginTop: 12 }}>
                {impact.items.map((item) => (
                  <div className="workbench-item" key={item.id}>
                    <div className="toolbar" style={{ justifyContent: "space-between" }}>
                      <div>
                        <strong>{item.ref_name}</strong>
                        <span className="muted small"> · {item.ref_type} · {item.ref_id}</span>
                        <div className="muted small">引用 v{item.referenced_version_no} → 当前 v{item.current_version_no}</div>
                      </div>
                      {item.decision ? <Badge tone="ok">已{item.decision === "reissue" ? "重出" : item.decision === "reprint" ? "重印" : "作废"}</Badge> : <Badge tone="warn">待处置</Badge>}
                    </div>
                    <div className="btn-row" style={{ marginTop: 10 }}>
                      {["reissue", "reprint", "void"].map((d) => (
                        <button key={d} className="btn" disabled={!!item.decision} onClick={() => decide(item.id, d)}>{LABEL[d]}</button>
                      ))}
                      {asset && (
                        <a className="btn ghost" href={"/api/v1/assets/" + asset.id + "/versions/" + item.referenced_version_no + "/file"} target="_blank" rel="noreferrer">
                          查看旧版 v{item.referenced_version_no} 原文件
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="notice info mt">
            已发布出去的旧图不回收：旧版本仍按原版本号保存，下载链接和 sha256 不变，便于对外解释“当时发的是哪一版”。
          </div>
        </>
      )}
    </div>
  );
}
