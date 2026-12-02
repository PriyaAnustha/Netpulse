import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type DeviceStatus = 'online' | 'offline'
type DeviceType = 'router' | 'switch' | 'server'

interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

const emptyForm = {
  device_id: '',
  name: '',
  device_type: 'router' as DeviceType,
  ip_address: '',
  status: 'online' as DeviceStatus,
}

function App() {
  const [fullInventory, setFullInventory] = useState<Device[]>([])
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const loadFullInventory = async () => {
    const response = await fetch('/devices')
    if (!response.ok) throw new Error(`Device API returned ${response.status}`)
    setFullInventory(await response.json() as Device[])
  }

  useEffect(() => {
    const loadInitialInventory = async () => {
      try {
        const response = await fetch('/devices')
        if (!response.ok) throw new Error(`Device API returned ${response.status}`)
        setFullInventory(await response.json() as Device[])
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load devices')
      }
    }

    void loadInitialInventory()
  }, [])

  useEffect(() => {
    const loadFilteredDevices = async () => {
      setLoading(true)
      setError(null)
      const params = new URLSearchParams()
      if (search.trim()) params.set('search', search.trim())
      if (statusFilter) params.set('status', statusFilter)
      if (typeFilter) params.set('device_type', typeFilter)

      try {
        const response = await fetch(`/devices${params.size ? `?${params}` : ''}`)
        if (!response.ok) throw new Error(`Device API returned ${response.status}`)
        setDevices(await response.json() as Device[])
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load devices')
      } finally {
        setLoading(false)
      }
    }

    const timer = window.setTimeout(() => void loadFilteredDevices(), 180)
    return () => window.clearTimeout(timer)
  }, [search, statusFilter, typeFilter])

  const onlineCount = fullInventory.filter((device) => device.status === 'online').length
  const offlineCount = fullInventory.filter((device) => device.status === 'offline').length

  const clearFilters = () => {
    setSearch('')
    setStatusFilter('')
    setTypeFilter('')
  }

  const submitDevice = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setFormError(null)

    try {
      const response = await fetch('/devices', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })

      if (!response.ok) {
        const body = await response.json().catch(() => null) as { detail?: string } | null
        throw new Error(body?.detail || `Registration failed (${response.status})`)
      }

      const registered = await response.json() as Device
      setSuccessMessage(`${registered.name} was registered successfully.`)
      setForm(emptyForm)
      setShowForm(false)
      await Promise.all([loadFullInventory(), (async () => {
        const params = new URLSearchParams()
        if (search.trim()) params.set('search', search.trim())
        if (statusFilter) params.set('status', statusFilter)
        if (typeFilter) params.set('device_type', typeFilter)
        const refreshed = await fetch(`/devices${params.size ? `?${params}` : ''}`)
        if (refreshed.ok) setDevices(await refreshed.json() as Device[])
      })()])
    } catch (requestError) {
      setFormError(requestError instanceof Error ? requestError.message : 'Unable to register device')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">Network operations</p>
          <h1>NetPulse</h1>
        </div>
        <button className="primary-button" type="button" onClick={() => setShowForm(true)}>+ Add Device</button>
      </header>

      {successMessage && <p className="success-message" role="status">{successMessage}</p>}

      <section className="summary-grid" aria-label="Device summary">
        <article className="summary-card"><p>Total Devices</p><strong>{fullInventory.length}</strong></article>
        <article className="summary-card online"><p>Online Devices</p><strong>{onlineCount}</strong></article>
        <article className="summary-card offline"><p>Offline Devices</p><strong>{offlineCount}</strong></article>
      </section>

      <section className="inventory" aria-labelledby="inventory-heading">
        <div className="inventory-heading">
          <div><p className="eyebrow">Inventory</p><h2 id="inventory-heading">Device list</h2></div>
          <span>{loading ? 'Loading...' : `${devices.length} records`}</span>
        </div>

        <div className="filter-bar" aria-label="Device filters">
          <label className="search-field">
            <span>Search</span>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name or IP address" />
          </label>
          <label><span>Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
          <label><span>Device type</span><select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}><option value="">All</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
          <button className="clear-button" type="button" onClick={clearFilters}>Clear Filters</button>
        </div>

        {loading && <p className="state-message" role="status">Loading devices...</p>}
        {error && <p className="state-message error" role="alert">Unable to load devices: {error}</p>}
        {!loading && !error && devices.length === 0 && <p className="state-message">No devices match the selected filters.</p>}

        {!loading && !error && devices.length > 0 && (
          <div className="table-wrap"><table><thead><tr><th scope="col">ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead><tbody>
            {devices.map((device) => <tr key={device.device_id}><td><span className="device-id">{device.device_id}</span></td><td>{device.name}</td><td><span className="type-label">{device.device_type}</span></td><td>{device.ip_address}</td><td><span className={`status ${device.status}`}><span aria-hidden="true" />{device.status}</span></td></tr>)}
          </tbody></table></div>
        )}
      </section>

      {showForm && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false) }}>
          <section className="device-modal" role="dialog" aria-modal="true" aria-labelledby="add-device-heading">
            <div className="modal-heading"><div><p className="eyebrow">Device registration</p><h2 id="add-device-heading">Add Device</h2></div><button className="icon-button" type="button" aria-label="Close registration form" onClick={() => setShowForm(false)}>×</button></div>
            <form onSubmit={submitDevice}>
              <label><span>Device ID</span><input required value={form.device_id} onChange={(event) => setForm({ ...form, device_id: event.target.value })} placeholder="RTR-106" /></label>
              <label><span>Device name</span><input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Chennai-Edge-Router" /></label>
              <label><span>Device type</span><select value={form.device_type} onChange={(event) => setForm({ ...form, device_type: event.target.value as DeviceType })}><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
              <label><span>IP address</span><input required value={form.ip_address} onChange={(event) => setForm({ ...form, ip_address: event.target.value })} placeholder="192.168.80.10" /></label>
              <label><span>Status</span><select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value as DeviceStatus })}><option value="online">Online</option><option value="offline">Offline</option></select></label>
              {formError && <p className="form-error" role="alert">{formError}</p>}
              <div className="modal-actions"><button className="clear-button" type="button" onClick={() => setShowForm(false)}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Registering...' : 'Register Device'}</button></div>
            </form>
          </section>
        </div>
      )}
    </main>
  )
}

export default App
