import { useState } from 'react'
import { ExternalLink, X } from 'lucide-react'

const humanize = (value) => value?.replaceAll('_', ' ') ?? '—'

function Deployments({ deployments, loading }) {
  const [selectedId, setSelectedId] = useState(null)
  const selected = deployments.find((deployment) => deployment.id === selectedId)

  return <div className="deployments-layout">
    <div className="table-wrap"><table className="data-table">
      <thead><tr><th>Project</th><th>Mode / target</th><th>Status</th><th>Image tag</th><th>Created</th><th /></tr></thead>
      <tbody>
        {deployments.map((deployment) => <tr key={deployment.id}>
          <td><strong>{deployment.project_name}</strong><span className="table-sub">{deployment.branch}</span></td>
          <td><span className="capitalize">{humanize(deployment.deployment_mode)}</span><span className="table-sub">{humanize(deployment.target)}</span></td>
          <td><span className={`status-pill status-${deployment.status}`}><i />{deployment.status}</span></td>
          <td><code>{deployment.image_tag}</code></td><td>{new Date(deployment.created_at).toLocaleString()}</td>
          <td><button className="text-button" type="button" onClick={() => setSelectedId(deployment.id)}>Details</button></td>
        </tr>)}
        {!deployments.length && <tr><td className="table-empty" colSpan="6">{loading ? 'Loading deployment history…' : 'No deployment records yet.'}</td></tr>}
      </tbody>
    </table></div>
    {selected && <div className="detail-backdrop" role="presentation" onClick={() => setSelectedId(null)}>
      <aside className="detail-panel" role="dialog" aria-modal="true" aria-label="Deployment details" onClick={(event) => event.stopPropagation()}>
        <div className="detail-heading"><div><p className="eyebrow">Deployment record</p><h2>{selected.project_name}</h2></div><button className="icon-button" type="button" title="Close details" onClick={() => setSelectedId(null)}><X size={18} /></button></div>
        <dl className="detail-list">
          <div><dt>Status</dt><dd><span className={`status-pill status-${selected.status}`}><i />{selected.status}</span></dd></div>
          <div><dt>Mode</dt><dd className="capitalize">{humanize(selected.deployment_mode)}</dd></div><div><dt>Target</dt><dd className="capitalize">{humanize(selected.target)}</dd></div>
          <div><dt>Repository</dt><dd className="break-word">{selected.repository_url}</dd></div><div><dt>Branch</dt><dd>{selected.branch}</dd></div>
          <div><dt>Image tag</dt><dd><code>{selected.image_tag}</code></dd></div><div><dt>Created</dt><dd>{new Date(selected.created_at).toLocaleString()}</dd></div>
          <div><dt>Updated</dt><dd>{new Date(selected.updated_at).toLocaleString()}</dd></div>
          {selected.completed_at && <div><dt>Completed</dt><dd>{new Date(selected.completed_at).toLocaleString()}</dd></div>}
          {selected.jenkins_build_number && <div><dt>Build</dt><dd>#{selected.jenkins_build_number}</dd></div>}
        </dl>
        {selected.error_message && <div className="error-box">{selected.error_message}</div>}
        {selected.target_result && <pre className="result-json">{JSON.stringify(selected.target_result, null, 2)}</pre>}
        {selected.jenkins_build_url && <a className="external-link" href={selected.jenkins_build_url} target="_blank" rel="noreferrer">Open Jenkins build <ExternalLink size={15} /></a>}
      </aside>
    </div>}
  </div>
}

export default Deployments