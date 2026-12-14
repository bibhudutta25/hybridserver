import { useState } from 'react'
import { ArrowRight, GitBranch, Globe2, Layers3, LockKeyhole, Zap } from 'lucide-react'

const modes = [
  { value: 'public', label: 'Public', detail: 'AWS EC2', icon: Globe2, target: 'aws_ec2' },
  { value: 'private', label: 'Private', detail: 'VirtualBox VM', icon: LockKeyhole, target: 'virtualbox' },
  { value: 'hybrid', label: 'Hybrid', detail: 'EC2 + VirtualBox', icon: Layers3, target: 'both' },
  { value: 'lambda', label: 'Lambda', detail: 'AWS Lambda', icon: Zap, target: 'aws_lambda' },
]

function NewDeployment({ onDeploy, busy, targets }) {
  const [form, setForm] = useState({ project_name: '', repository_url: '', branch: 'main', deployment_mode: 'public' })
  const selectedMode = modes.find((mode) => mode.value === form.deployment_mode)
  const target = targets.find((item) => item.id === selectedMode.target)

  function update(event) { setForm((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function submit(event) { event.preventDefault(); onDeploy({ ...form, target: selectedMode.target }) }

  return (
    <form className="deployment-form" onSubmit={submit}>
      <section className="form-section">
        <div className="form-section-title"><span className="step-number">01</span><div><h2>Source</h2><p>Choose the repository revision to build.</p></div></div>
        <div className="field-grid">
          <label className="field"><span>Project name</span><input name="project_name" value={form.project_name} onChange={update} placeholder="e.g. storefront-api" maxLength={80} required /></label>
          <label className="field"><span>Branch</span><div className="input-with-icon"><GitBranch size={16} /><input name="branch" value={form.branch} onChange={update} placeholder="main" maxLength={128} required /></div></label>
          <label className="field field-wide"><span>Git repository URL</span><input name="repository_url" type="url" value={form.repository_url} onChange={update} placeholder="https://github.com/organization/repository" required /></label>
        </div>
      </section>
      <section className="form-section">
        <div className="form-section-title"><span className="step-number">02</span><div><h2>Deployment mode</h2><p>The target is fixed by the selected mode.</p></div></div>
        <div className="mode-grid" role="radiogroup" aria-label="Deployment mode">
          {modes.map(({ value, label, detail, icon: Icon }) => <label className={`mode-option ${form.deployment_mode === value ? 'mode-selected' : ''}`} key={value}>
            <input type="radio" name="deployment_mode" value={value} checked={form.deployment_mode === value} onChange={update} /><Icon size={19} /><span><strong>{label}</strong><small>{detail}</small></span>
          </label>)}
        </div>
        <div className="target-confirmation"><span className={`target-mark ${target?.configured ? 'mark-configured' : ''}`} /><span>Selected target</span><strong>{selectedMode.detail}</strong><span className={`readiness readiness-${target?.status || 'unconfigured'}`}>{target?.status?.replaceAll('_', ' ') || 'unconfigured'}</span></div>
      </section>
      <div className="form-footer"><p>Submission creates a record, then requests a Jenkins build. No live result is shown until Jenkins reports it.</p><button className="primary-button" type="submit" disabled={busy}>{busy ? 'Submitting…' : 'Submit deployment'} <ArrowRight size={16} /></button></div>
    </form>
  )
}

export default NewDeployment