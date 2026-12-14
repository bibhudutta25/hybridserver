import { useEffect, useState } from 'react'
import { Activity, Boxes, Cloud, LayoutDashboard, Plus, RefreshCw, Shield, SlidersHorizontal } from 'lucide-react'
import { api } from './api/client'
import Deployments from './pages/Deployments'
import NewDeployment from './pages/NewDeployment'
import Overview from './pages/Overview'
import SecurityRules from './pages/SecurityRules'
import Settings from './pages/Settings'
import './dashboard.css'

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'new', label: 'New deployment', icon: Plus },
  { id: 'deployments', label: 'Deployments', icon: Boxes },
  { id: 'security', label: 'Security rules', icon: Shield },
  { id: 'settings', label: 'Infrastructure', icon: SlidersHorizontal },
]
const pageTitles = {
  overview: ['Overview', 'Live view of deployment activity and configured targets.'],
  new: ['New deployment', 'Submit a repository revision to the configured pipeline.'],
  deployments: ['Deployments', 'History, results and Jenkins build references.'],
  security: ['Security rules', 'Save inbound policy separately from applying it to infrastructure.'],
  settings: ['Infrastructure', 'Configuration readiness for connected targets and services.'],
}

function App() {
  const [activePage, setActivePage] = useState('overview')
  const [deployments, setDeployments] = useState([])
  const [targets, setTargets] = useState([])
  const [rules, setRules] = useState([])
  const [config, setConfig] = useState(null)
  const [apiError, setApiError] = useState('')
  const [apiOnline, setApiOnline] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const activeDeploymentIds = deployments.filter((deployment) => ['queued', 'running'].includes(deployment.status)).map((deployment) => deployment.id).join(',')

  async function refreshDashboard() {
    try {
      const [nextDeployments, nextTargets, nextRules, nextConfig] = await Promise.all([
        api.listDeployments(), api.listTargets(), api.listRules(), api.getConfig(),
      ])
      setDeployments(nextDeployments); setTargets(nextTargets); setRules(nextRules); setConfig(nextConfig); setApiError(''); setApiOnline(true)
    } catch (error) { setApiError(error.message); setApiOnline(false) }
    finally { setLoading(false) }
  }

  useEffect(() => { refreshDashboard() }, [])
  useEffect(() => {
    if (!activeDeploymentIds) return undefined
    const timer = window.setInterval(() => {
      Promise.all(activeDeploymentIds.split(',').map((id) => api.getDeployment(id)))
        .then((updates) => setDeployments((current) => current.map((item) => updates.find((update) => update.id === item.id) || item)))
        .catch((error) => setApiError(error.message))
    }, 4000)
    return () => window.clearInterval(timer)
  }, [activeDeploymentIds])

  async function submitDeployment(payload) {
    setBusy(true)
    try {
      const deployment = await api.createDeployment(payload)
      setActivePage('deployments')
      await refreshDashboard()
      try { await api.triggerDeployment(deployment.id) }
      catch (error) { setApiError(`Deployment ${deployment.id.slice(0, 8)} was saved, but Jenkins did not start: ${error.message}`) }
      await refreshDashboard()
    } catch (error) {
      setApiError(error.message)
    } finally { setBusy(false) }
  }

  async function saveRule(id, payload) {
    setBusy(true)
    try { if (id) await api.updateRule(id, payload); else await api.createRule(payload); await refreshDashboard() }
    finally { setBusy(false) }
  }
  async function deleteRule(id) {
    setBusy(true)
    try { await api.deleteRule(id); await refreshDashboard() }
    finally { setBusy(false) }
  }
  async function applyRule(id, confirmed) {
    setBusy(true)
    try { const result = await api.applyRule(id, confirmed); await refreshDashboard(); return result }
    finally { setBusy(false) }
  }

  const [title, subtitle] = pageTitles[activePage]
  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#overview" onClick={(event) => { event.preventDefault(); setActivePage('overview') }}><span className="brand-symbol"><Cloud size={19} strokeWidth={2.2} /></span><span><strong>bridgeops</strong><small>DEPLOYMENT CONTROL</small></span></a>
      <div className="side-label">Workspace</div>
      <nav className="side-nav" aria-label="Main navigation">{navigation.map(({ id, label, icon: Icon }) => <button className={`nav-item ${activePage === id ? 'nav-active' : ''}`} type="button" key={id} onClick={() => { setActivePage(id); setApiError('') }}><Icon size={17} strokeWidth={1.8} /><span>{label}</span>{id === 'deployments' && activeDeploymentIds && <i className="nav-live" />}</button>)}</nav>
      <div className="sidebar-bottom"><div className={`connection-indicator ${apiOnline ? '' : 'connection-offline'}`}><i />{apiOnline ? 'API connected' : 'API unreachable'}</div><span>BridgeOps prototype · local</span></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div className="breadcrumb"><span>BridgeOps</span><span className="crumb-slash">/</span><strong>{title}</strong></div><div className="topbar-actions"><span className="live-label"><Activity size={14} /> LIVE DATA</span><button className="icon-button refresh-button" type="button" title="Refresh dashboard data" onClick={refreshDashboard} disabled={loading}><RefreshCw size={16} /></button><button className="primary-button top-deploy" type="button" onClick={() => setActivePage('new')}><Plus size={16} />Deploy</button></div></header>
      <div className="content-area">
        <div className="page-heading"><div><p className="eyebrow">Operations / {activePage}</p><h1>{title}</h1><p className="page-subtitle">{subtitle}</p></div>{activePage === 'overview' && <span className="date-stamp">{new Date().toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })}</span>}</div>
        {apiError && <div className="api-alert" role="alert"><span><Activity size={16} />{apiError}</span><button type="button" onClick={refreshDashboard}>Retry</button></div>}
        {activePage === 'overview' && <Overview deployments={deployments} targets={targets} loading={loading} onOpenDeployments={() => setActivePage('deployments')} />}
        {activePage === 'new' && <NewDeployment onDeploy={submitDeployment} busy={busy} targets={targets} />}
        {activePage === 'deployments' && <Deployments deployments={deployments} loading={loading} />}
        {activePage === 'security' && <SecurityRules rules={rules} targets={targets} onSave={saveRule} onDelete={deleteRule} onApply={applyRule} busy={busy} />}
        {activePage === 'settings' && <Settings config={config} targets={targets} />}
        <footer className="page-footer"><span><Activity size={13} />BridgeOps control plane</span><span>Deployment status is reported by Jenkins callbacks</span></footer>
      </div>
    </main>
  </div>
}

export default App
