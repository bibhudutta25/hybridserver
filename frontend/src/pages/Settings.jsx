import { CheckCircle2, CircleAlert, CircleHelp, KeyRound } from 'lucide-react'

const integrations = [
  { key: 'jenkins_configured', name: 'Jenkins', detail: 'Pipeline trigger and callback configuration' },
  { key: 'aws_ec2_configured', name: 'AWS EC2', detail: 'Configured instance and SSH target' },
  { key: 'aws_security_group_configured', name: 'AWS Security Group', detail: 'Server-side selected security group' },
  { key: 'aws_lambda_configured', name: 'AWS Lambda', detail: 'Configured function and region' },
  { key: 'virtualbox_configured', name: 'VirtualBox', detail: 'Configured local VM and guest address' },
]

function Settings({ config, targets }) {
  return <div className="settings-layout">
    <section className="section-block settings-block">
      <div className="section-heading"><div><p className="eyebrow">Readiness</p><h2>Integration configuration</h2></div><KeyRound size={18} /></div>
      <div className="integration-list">{integrations.map((integration) => {
        const configured = Boolean(config?.[integration.key])
        return <div className="integration-row" key={integration.key}>
          {configured ? <CheckCircle2 className="icon-positive" size={19} /> : <CircleAlert className="icon-muted" size={19} />}
          <div><strong>{integration.name}</strong><span>{integration.detail}</span></div>
          <span className={`readiness readiness-${configured ? 'configured' : 'unconfigured'}`}>{configured ? 'Configured' : 'Missing configuration'}</span>
        </div>
      })}</div>
      <div className="secret-note"><CircleHelp size={17} /><span>Credential values are never returned by the API. Configure them in the backend environment or Jenkins Credentials store.</span></div>
    </section>
    <section className="section-block settings-block">
      <div className="section-heading"><div><p className="eyebrow">Targets</p><h2>Configured resources</h2></div></div>
      <div className="settings-targets">{targets.map((target) => <div className="settings-target" key={target.id}>
        <div><strong>{target.name}</strong><span>{target.kind}</span></div><span className={`readiness readiness-${target.status}`}>{target.status.replaceAll('_', ' ')}</span>
        {target.address && <code>{target.address}</code>}
      </div>)}{!targets.length && <p className="empty-inline">Target status is unavailable until the API responds.</p>}</div>
    </section>
    <p className="settings-footnote">Environment: {config?.app_env || 'unknown'} · This prototype is intended for a trusted local network and is not an authenticated multi-user control plane.</p>
  </div>
}

export default Settings