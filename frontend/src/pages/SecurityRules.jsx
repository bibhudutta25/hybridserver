import { useState } from 'react'
import { Check, Pencil, Play, Plus, Trash2, X } from 'lucide-react'

const emptyRule = { target: 'aws_ec2', name: '', protocol: 'tcp', port: 80, source_cidr: '', description: '', enabled: true }

function SecurityRules({ rules, targets, onSave, onDelete, onApply, busy }) {
  const [form, setForm] = useState(emptyRule)
  const [editingId, setEditingId] = useState(null)
  const [message, setMessage] = useState('')
  const targetAvailable = (targetId) => targets.find((target) => target.id === targetId)?.configured

  async function submit(event) {
    event.preventDefault(); setMessage('')
    try { await onSave(editingId, form); setForm(emptyRule); setEditingId(null) }
    catch (error) { setMessage(error.message) }
  }
  function edit(rule) {
    setEditingId(rule.id)
    setForm({ target: rule.target, name: rule.name, protocol: rule.protocol, port: rule.port, source_cidr: rule.source_cidr, description: rule.description, enabled: rule.enabled })
  }
  async function apply(rule) {
    const [address, prefix] = rule.source_cidr.split('/')
    const broad = Number(prefix) < (address.includes(':') ? 128 : 32)
    if (broad && !window.confirm(`Apply ${rule.protocol.toUpperCase()} ${rule.port} to ${rule.source_cidr}? This broadens network access.`)) return
    setMessage('')
    try { const result = await onApply(rule.id, broad); setMessage(result.message || 'Infrastructure acknowledged the rule.') }
    catch (error) { setMessage(error.message) }
  }

  return <div className="security-layout">
    <section className="section-block rules-block">
      <div className="section-heading"><div><p className="eyebrow">Saved policy</p><h2>Inbound rules</h2></div><span className="count-label">{rules.length} rules</span></div>
      {message && <div className="notice-box" role="status">{message}</div>}
      <div className="table-wrap"><table className="data-table security-table">
        <thead><tr><th>Rule</th><th>Target</th><th>Protocol / port</th><th>Source</th><th>Applied</th><th>Actions</th></tr></thead>
        <tbody>
          {rules.map((rule) => <tr key={rule.id}>
            <td><strong>{rule.name}</strong><span className="table-sub">{rule.description || (rule.enabled ? 'Enabled' : 'Disabled')}</span></td>
            <td className="capitalize">{rule.target.replaceAll('_', ' ')}</td><td className="uppercase">{rule.protocol} / {rule.port}</td><td><code>{rule.source_cidr}</code></td>
            <td><span className={`apply-state apply-${rule.last_apply_status || 'saved'}`}>{rule.last_apply_status || 'Saved only'}</span></td>
            <td><div className="table-actions">
              <button className="icon-button" type="button" title="Apply or reconcile rule" disabled={busy || !targetAvailable(rule.target)} onClick={() => apply(rule)}><Play size={15} /></button>
              <button className="icon-button" type="button" title="Edit rule" onClick={() => edit(rule)}><Pencil size={15} /></button>
              <button className="icon-button danger-icon" type="button" title="Delete rule" disabled={busy} onClick={() => window.confirm(`Delete rule ${rule.name}?`) && onDelete(rule.id)}><Trash2 size={15} /></button>
            </div></td>
          </tr>)}
          {!rules.length && <tr><td className="table-empty" colSpan="6">No saved security rules.</td></tr>}
        </tbody>
      </table></div>
    </section>
    <section className="section-block rule-editor">
      <div className="section-heading"><div><p className="eyebrow">Rule editor</p><h2>{editingId ? 'Edit rule' : 'Add inbound rule'}</h2></div>{editingId ? <button className="icon-button" title="Cancel editing" type="button" onClick={() => { setEditingId(null); setForm(emptyRule) }}><X size={17} /></button> : <Plus size={18} />}</div>
      <form className="rule-form" onSubmit={submit}>
        <label className="field"><span>Target</span><select value={form.target} onChange={(event) => setForm({ ...form, target: event.target.value })}><option value="aws_ec2">AWS EC2</option><option value="virtualbox">VirtualBox</option></select></label>
        <label className="field"><span>Name</span><input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} required maxLength={80} /></label>
        <div className="field-pair"><label className="field"><span>Protocol</span><select value={form.protocol} onChange={(event) => setForm({ ...form, protocol: event.target.value })}><option value="tcp">TCP</option><option value="udp">UDP</option></select></label><label className="field"><span>Port</span><input type="number" min="1" max="65535" value={form.port} onChange={(event) => setForm({ ...form, port: Number(event.target.value) })} required /></label></div>
        <label className="field"><span>Source CIDR</span><input value={form.source_cidr} onChange={(event) => setForm({ ...form, source_cidr: event.target.value })} placeholder="203.0.113.4/32" required /></label>
        <label className="field"><span>Description</span><input value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} maxLength={240} /></label>
        <label className="checkbox-row"><input type="checkbox" checked={form.enabled} onChange={(event) => setForm({ ...form, enabled: event.target.checked })} /><span>Enabled</span></label>
        <p className="field-note">TCP port 22 from 0.0.0.0/0 or ::/0 is rejected. Saving a rule does not apply it to infrastructure.</p>
        {message && <div className="error-box" role="alert">{message}</div>}
        <button className="primary-button full-button" type="submit" disabled={busy}>{editingId ? <Check size={16} /> : <Plus size={16} />}{editingId ? 'Save changes' : 'Save rule'}</button>
      </form>
    </section>
  </div>
}

export default SecurityRules