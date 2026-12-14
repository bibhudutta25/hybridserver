import { Activity, ArrowUpRight, CheckCircle2, CircleAlert, Clock3, Server } from 'lucide-react'

const label = (value) => value?.replaceAll('_', ' ') ?? 'Unknown'

function Overview({ deployments, targets, onOpenDeployments, loading }) {
  const successful = deployments.filter((item) => item.status === 'success').length
  const active = deployments.filter((item) => ['queued', 'running'].includes(item.status)).length
  const failed = deployments.filter((item) => item.status === 'failed').length
  const recent = deployments.slice(0, 5)

  return (
    <div className="page-stack">
      <section className="metric-grid" aria-label="Deployment summary">
        <article className="metric metric-dark"><div className="metric-top"><span>Deployments</span><Activity size={17} /></div><strong>{loading ? '—' : deployments.length}</strong><span className="metric-foot">Recorded in BridgeOps</span></article>
        <article className="metric"><div className="metric-top"><span>Successful</span><CheckCircle2 size={17} /></div><strong>{loading ? '—' : successful}</strong><span className="metric-foot">Confirmed by pipeline callback</span></article>
        <article className="metric"><div className="metric-top"><span>In progress</span><Clock3 size={17} /></div><strong>{loading ? '—' : active}</strong><span className="metric-foot">Queued or running</span></article>
        <article className="metric"><div className="metric-top"><span>Failed</span><CircleAlert size={17} /></div><strong>{loading ? '—' : failed}</strong><span className="metric-foot">Requires attention</span></article>
      </section>

      <section className="overview-columns">
        <div className="section-block">
          <div className="section-heading"><div><p className="eyebrow">Control plane</p><h2>Target readiness</h2></div><Server size={19} /></div>
          <div className="target-list">
            {targets.map((target) => <div className="target-row" key={target.id}>
              <span className={`target-mark ${target.configured ? 'mark-configured' : ''}`} />
              <div className="target-copy"><strong>{target.name}</strong><span>{target.address || target.kind}</span></div>
              <span className={`readiness readiness-${target.status}`}>{label(target.status)}</span>
            </div>)}
            {!targets.length && <p className="empty-inline">No target configuration returned by the API.</p>}
          </div>
        </div>

        <div className="section-block recent-block">
          <div className="section-heading"><div><p className="eyebrow">Activity</p><h2>Recent deployments</h2></div><button className="icon-button" type="button" title="View deployments" onClick={onOpenDeployments}><ArrowUpRight size={17} /></button></div>
          <div className="recent-list">
            {recent.map((deployment) => <div className="recent-row" key={deployment.id}>
              <span className={`status-dot status-${deployment.status}`} />
              <div className="recent-copy"><strong>{deployment.project_name}</strong><span>{label(deployment.deployment_mode)} · {deployment.branch}</span></div>
              <time>{new Date(deployment.created_at).toLocaleDateString()}</time>
            </div>)}
            {!recent.length && <p className="empty-inline">No deployments have been submitted.</p>}
          </div>
        </div>
      </section>
    </div>
  )
}

export default Overview