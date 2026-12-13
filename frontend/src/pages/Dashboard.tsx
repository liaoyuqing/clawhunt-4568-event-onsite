import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get } from "../api";
import type { Shift, Summary } from "../types";
import { Badge, Empty, ErrorBox, Loading, PageHead, useEventSelection } from "../ui";

export default function Dashboard(props: { mobile?: boolean }) {
  const [event, picker] = useEventSelection();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [shifts, setShifts] = useState<Shift[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!event) return;
    setError("");
    Promise.all([
      get<Summary>("/events/" + event.id + "/summary"),
      get<{ items: Shift[] }>("/events/" + event.id + "/shifts"),
    ])
      .then(([sum, sh]) => { setSummary(sum); setShifts(sh.items); })
      .catch((e) => setError(String(e.message || e)));
  }, [event?.id]);

  const missing = summary ? summary.gaps.reduce((n, g) => n + (g.missing || 0), 0) : 0;

  return (
    <div>
      <PageHead
        eyebrow={props.mobile ? "现场手机端" : "指挥席总览"}
        title={props.mobile ? "今天现场，一眼看清" : "活动现场运行总览"}
        desc="到岗缺口、未解决现场问题与紧急阻塞项；紧急问题会作为阻塞项一直留在最上面。"
        extra={picker}
      />
      <ErrorBox error={error} />
      {!summary ? <Loading /> : (
        <>
          <div className="grid grid-3">
            <div className="card stat">
              <span className="label">到岗缺口</span>
              <span className="value" style={{ color: missing ? "var(--warn)" : "var(--ok)" }}>{missing}</span>
              <span className="hint">{summary.gaps.length} 个班次尚缺人，点“岗位排班”补位</span>
            </div>
            <div className="card stat">
              <span className="label">未解决现场问题</span>
              <span className="value">{summary.unresolved_issues}</span>
              <span className="hint">含已交接下一班、尚未完成的事项</span>
            </div>
            <div className="card stat">
              <span className="label">紧急阻塞项</span>
              <span className="value" style={{ color: summary.urgent_unresolved ? "var(--danger)" : "var(--ok)" }}>{summary.urgent_unresolved}</span>
              <span className="hint">紧急且未完成，手机工作台置顶</span>
            </div>
          </div>

          <div className="card mt">
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <strong>紧急阻塞项</strong>
              <Link className="btn" to={props.mobile ? "/m/issues" : "/issues"}>去处理</Link>
            </div>
            {summary.blockers.length === 0 ? (
              <Empty title="没有紧急阻塞项">现场可以按计划推进。</Empty>
            ) : (
              <div className="stack" style={{ marginTop: 12 }}>
                {summary.blockers.map((b: any) => (
                  <div key={b.issue_id} className="workbench-item urgent">
                    <div className="toolbar" style={{ justifyContent: "space-between" }}>
                      <strong>{b.title}</strong>
                      <Badge tone="danger">紧急</Badge>
                    </div>
                    <div className="muted small" style={{ marginTop: 6 }}>
                      区域：{b.area || "未标注"} · 负责人：{b.owner_name || "未指派"}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card mt">
            <div className="toolbar" style={{ justifyContent: "space-between" }}>
              <strong>今日班次</strong>
              <span className="muted small">交接中 {summary.pending_handovers} 次 · 共 {summary.shifts_total} 班</span>
            </div>
            <div className="stack" style={{ marginTop: 12 }}>
              {shifts.map((s) => (
                <div key={s.id} className="list-row" style={{ alignItems: "center" }}>
                  <div>
                    <div style={{ fontWeight: 600 }}>{s.name} <span className="muted small">· {s.role}</span></div>
                    <div className="muted small">{s.area_name || "未标注区域"} · 应到 {s.required_count} 人 / 已排 {s.assigned_count} 人</div>
                  </div>
                  {s.missing > 0
                    ? <Badge tone="warn">缺 {s.missing} 人</Badge>
                    : <Badge tone="ok">人到齐</Badge>}
                </div>
              ))}
              {shifts.length === 0 && <Empty title="还没有班次">先在“岗位排班”里创建班次。</Empty>}
            </div>
          </div>

          <div className="grid grid-2 mt">
            <Link className="card" to="/materials">
              <strong>物料两张清单</strong>
              <p className="muted small">采购清单只列主办方备货；“选手自备”不算采购，但布展核对表仍可查。</p>
            </Link>
            <Link className="card" to="/impact">
              <strong>素材替换影响清单</strong>
              <p className="muted small">群二维码换新后，引用旧码的海报逐份选择重出 / 重印 / 作废。</p>
            </Link>
          </div>
        </>
      )}
    </div>
  );
}
