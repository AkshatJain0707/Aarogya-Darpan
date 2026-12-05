import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import * as echarts from 'echarts/core'
import { BarChart, HeatmapChart, LineChart, PieChart, RadarChart, ScatterChart } from 'echarts/charts'
import { GridComponent, LegendComponent, RadarComponent, TooltipComponent, VisualMapComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import './styles.css'

echarts.use([BarChart, HeatmapChart, LineChart, PieChart, RadarChart, ScatterChart, GridComponent, LegendComponent, RadarComponent, TooltipComponent, VisualMapComponent, CanvasRenderer])

const PRESETS = ['Paracetamol', 'Metformin', 'Amoxicillin', 'Ibuprofen', 'Atorvastatin']
const number = value => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value || 0))
const pct = value => `${Math.round(Number(value || 0) * 100)}%`
const dateText = value => value ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Not provided by source'
const rows = values => (values || []).filter(item => Number(item.value) > 0).map(item => ({ name: item.name, value: Number(item.value) }))

function chartRows(type, data) {
  if (type === 'radar') return (data.indicators || []).map((indicator, index) => ({ Dimension: indicator.name, Score: data.values?.[index] ?? 0, Scale: '0–100' }))
  if (type === 'heatmap') return (data.cells || []).map(cell => ({ Year: cell.year, Month: cell.month, Reports: cell.reports }))
  if (type === 'stacked') return (data.categories || []).map((category, index) => Object.fromEntries([
    ['Category', category], ...(data.series || []).map(series => [series.name, series.values[index] ?? 0]),
  ]))
  if (type === 'grouped') return (data.categories || []).map((category, index) => Object.fromEntries([
    ['Event', category], ...(data.series || []).map(series => [series.name, series.values[index] ?? 0]),
  ]))
  if (type === 'line') return (data.categories || []).map((category, index) => Object.fromEntries([
    ['Period', category], ...(data.series || []).map(series => [series.name, series.values[index] ?? '']),
  ]))
  if (type === 'scatter') return data.map(item => ({ Event: item.name, 'PRR': item.prr, 'Co-reports': item.reports,
    'ROR lower 95%': item.ror_lower95, 'Review score': item.score }))
  return data.map(item => ({ Category: item.name, Value: item.value,
    ...(item.coverage_pct === undefined ? {} : { 'Coverage %': item.coverage_pct, Denominator: item.denominator }),
    ...(item.mae === undefined ? {} : { 'MAE': item.mae, 'MASE': item.mase, Baseline: item.is_baseline ? 'Yes' : 'No', 'Beats baseline': item.beats_baseline ? 'Yes' : 'No', 'Backtest folds': item.folds }) }))
}

function ChartCard({ title, subtitle, type = 'bar', data = [], onPoint, mode = 'vertical', height = 248, is3d = false }) {
  const element = useRef(null)
  const selectPoint = useCallback(point => {
    const value = point.value || point.data?.value || []
    const name = point.name || point.data?.name || (Array.isArray(value) ? value[2] : '')
    onPoint?.({ title, name: String(name || 'Selected point'), value: Array.isArray(value) ? (type === 'heatmap' ? value[2] : value[1] ?? value[0]) : value, raw: value })
  }, [onPoint, title, type])
  useEffect(() => {
    let chart
    let observer
    let alive = true
    async function render() {
      if (!element.current) return
      if (is3d) {
        try { await import('echarts-gl') } catch { return }
      }
      if (!alive || !element.current) return
      chart = echarts.init(element.current)
      const axisText = '#93A7BD'
      const gridColor = 'rgba(130,157,184,.13)'
      const teal = getComputedStyle(element.current).getPropertyValue('--teal').trim() || '#70e7df'
      const blue = getComputedStyle(element.current).getPropertyValue('--blue').trim() || '#7195ff'
      let option
      const hasData = Array.isArray(data) ? data.length > 0
        : type === 'radar' ? Boolean(data.indicators?.length && data.values?.length)
        : type === 'line' ? Boolean(data.categories?.length && data.series?.length)
          : type === 'heatmap' ? Boolean(data.xLabels?.length && data.yLabels?.length && data.values?.length)
            : type === 'stacked' || type === 'grouped' ? Boolean(data.categories?.length && data.series?.length)
              : false
      if (!hasData) {
        option = { title: { text: 'No values in this view', left: 'center', top: 'middle', textStyle: { color: axisText, fontSize: 12, fontWeight: 400 } } }
      } else if (type === 'radar') {
        option = { tooltip: { trigger: 'item', formatter: p => `${p.name}<br/>${p.value.map((value, index) => `${data.indicators[index]?.name}: ${number(value)}`).join('<br/>')}` }, radar: { indicator: data.indicators, center: ['50%', '54%'], radius: '68%', axisName: { color: axisText, fontSize: 9 }, splitNumber: 4, axisLine: { lineStyle: { color: gridColor } }, splitLine: { lineStyle: { color: gridColor } }, splitArea: { areaStyle: { color: ['rgba(13,27,42,.1)','rgba(37,65,83,.18)'] } } }, series: [{ type: 'radar', data: [{ name: data.name || 'Signal signature', value: data.values, symbol: 'circle', symbolSize: 5, lineStyle: { color: teal, width: 2 }, itemStyle: { color: teal }, areaStyle: { color: teal, opacity: .2 } }] }] }
      } else if (type === 'pie') {
        option = { tooltip: { trigger: 'item', formatter: p => `${p.name}: ${number(p.value)} (${p.percent}%)` }, series: [{ type: 'pie', radius: ['48%', '75%'], center: ['50%', '52%'], minAngle: 3, itemStyle: { borderColor: '#101a2b', borderWidth: 3, borderRadius: 5 }, label: { color: axisText, fontSize: 10, formatter: p => p.percent > 5 ? `${p.name}\n${p.percent}%` : '' }, data }] }
      } else if (type === 'line') {
        option = { tooltip: { trigger: 'axis' }, legend: { top: 0, textStyle: { color: axisText, fontSize: 10 } }, grid: { left: 45, right: 18, top: 30, bottom: 42 }, xAxis: { type: 'category', data: data.categories, axisLabel: { color: axisText, fontSize: 9, rotate: 35 }, axisLine: { lineStyle: { color: gridColor } } }, yAxis: { type: 'value', name: 'Reports', nameTextStyle: { color: axisText }, axisLabel: { color: axisText, fontSize: 9 }, splitLine: { lineStyle: { color: gridColor } } }, series: data.series.map((series, i) => ({ name: series.name, type: 'line', smooth: .28, connectNulls: false, showSymbol: i !== 0, symbolSize: 5, data: series.values, lineStyle: { width: i === 0 ? 2.5 : 2, type: i ? 'dashed' : 'solid' }, areaStyle: i === 0 ? { opacity: .08 } : undefined })) }
      } else if (type === 'scatter') {
        if (is3d) {
          option = { tooltip: { formatter: p => `${p.data.name}<br/>PRR ${Number(p.value[0]).toFixed(2)} · Co-reports ${number(p.value[1])}<br/>ROR lower 95% ${Number(p.value[2]).toFixed(2)}` }, grid3D: { viewControl: { distance: 155 }, light: { main: { intensity: 1.4 } } }, xAxis3D: { name: 'PRR' }, yAxis3D: { name: 'Co-reports' }, zAxis3D: { name: 'ROR lower 95%' }, series: [{ type: 'scatter3D', symbolSize: p => 8 + Math.min(20, Math.sqrt(p[1]) / 3), data: data.map(d => ({ name: d.name, value: [d.prr, d.reports, d.ror_lower95], itemStyle: { color: d.score >= 70 ? '#ffbd69' : '#6ee7df' } })) }] }
        } else {
          option = { tooltip: { formatter: p => `${p.data.name}<br/>PRR ${Number(p.value[0]).toFixed(2)}<br/>Co-reports ${number(p.value[1])}<br/>ROR lower 95% ${Number(p.value[2]).toFixed(2)}<br/>Review priority ${p.value[3]}/100` }, grid: { left: 48, right: 20, top: 18, bottom: 42 }, xAxis: { name: 'PRR', type: 'value', axisLabel: { color: axisText }, nameTextStyle: { color: axisText }, splitLine: { lineStyle: { color: gridColor } } }, yAxis: { name: 'Co-reports', type: 'value', axisLabel: { color: axisText }, nameTextStyle: { color: axisText }, splitLine: { lineStyle: { color: gridColor } } }, series: [{ type: 'scatter', symbolSize: p => 10 + Math.min(22, Math.sqrt(p[1]) / 3), data: data.map(d => ({ name: d.name, value: [d.prr, d.reports, d.ror_lower95, d.score], itemStyle: { color: d.score >= 70 ? '#ffbd69' : '#6ee7df', opacity: .86 } })) }] }
        }
      } else if (type === 'heatmap') {
        option = { tooltip: { position: 'top', formatter: p => `${data.yLabels[p.value[1]]} ${data.xLabels[p.value[0]]}<br/><b>${number(p.value[2])}</b> reports` }, grid: { left: 48, right: 24, top: 10, bottom: 45 }, xAxis: { type: 'category', data: data.xLabels, splitArea: { show: true }, axisLabel: { color: axisText, fontSize: 9 } }, yAxis: { type: 'category', data: data.yLabels, splitArea: { show: true }, axisLabel: { color: axisText, fontSize: 9 } }, visualMap: { min: 0, max: Math.max(1, ...data.values.map(item => Array.isArray(item) ? item[2] : item.value[2])), calculable: true, orient: 'horizontal', left: 'center', bottom: 0, textStyle: { color: axisText, fontSize: 8 }, inRange: { color: ['#132338', blue, teal] } }, series: [{ type: 'heatmap', data: data.values, label: { show: false }, emphasis: { itemStyle: { shadowBlur: 8, shadowColor: '#000' } } }] }
      } else if (type === 'stacked' || type === 'grouped') {
        option = { tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } }, legend: { top: 0, textStyle: { color: axisText, fontSize: 9 } }, grid: { left: 125, right: 16, top: 30, bottom: 18 }, xAxis: { type: 'value', axisLabel: { color: axisText, fontSize: 9 }, splitLine: { lineStyle: { color: gridColor } } }, yAxis: { type: 'category', data: data.categories, axisLabel: { color: axisText, fontSize: 9, width: 112, overflow: 'truncate' } }, series: data.series.map((series, index) => ({ name: series.name, type: 'bar', ...(type === 'stacked' ? { stack: 'sample' } : {}), data: series.values, itemStyle: { color: [teal, blue, '#ffbd69'][index % 3] } })) }
      } else {
        const list = data.slice(0, mode === 'horizontal' ? 10 : 12)
        const unit = list[0]?.coverage_pct !== undefined ? 'coverage' : title.toLowerCase().includes('backtest') ? 'MAE' : 'reports'
        option = { tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: p => `${p[0]?.name}<br/><b>${number(p[0]?.value)}${unit === 'coverage' ? '%' : ''}</b> ${unit === 'coverage' ? '' : unit}` }, grid: { left: mode === 'horizontal' ? 128 : 42, right: 18, top: 14, bottom: mode === 'horizontal' ? 20 : 58, containLabel: false }, xAxis: mode === 'horizontal' ? { type: 'value', axisLabel: { color: axisText }, splitLine: { lineStyle: { color: gridColor } } } : { type: 'category', data: list.map(item => item.name), axisLabel: { color: axisText, fontSize: 9, rotate: 32, interval: 0 }, axisLine: { lineStyle: { color: gridColor } } }, yAxis: mode === 'horizontal' ? { type: 'category', data: list.map(item => item.name), axisLabel: { color: axisText, fontSize: 9, width: 110, overflow: 'truncate' }, axisLine: { lineStyle: { color: gridColor } } } : { type: 'value', axisLabel: { color: axisText, fontSize: 9 }, splitLine: { lineStyle: { color: gridColor } } }, series: [{ type: 'bar', data: list.map((item, i) => ({ name: item.name, value: item.value, itemStyle: { color: item.color || (i === 0 ? '#6ee7df' : '#6585ff'), borderRadius: mode === 'horizontal' ? [0, 5, 5, 0] : [5, 5, 0, 0] } })), barMaxWidth: 22, label: { show: list.length < 7, position: mode === 'horizontal' ? 'right' : 'top', color: axisText, fontSize: 9 } }] }
      }
      chart.setOption({ backgroundColor: 'transparent', textStyle: { fontFamily: 'Inter, system-ui, sans-serif' }, ...option })
      chart.on('click', selectPoint)
      observer = new ResizeObserver(() => chart?.resize())
      observer.observe(element.current)
    }
    render()
    return () => { alive = false; observer?.disconnect(); chart?.dispose() }
  }, [data, is3d, mode, selectPoint, type])
  const table = chartRows(type, data)
  const summaryRows = type === 'heatmap' ? data.cells || [] : type === 'stacked' || type === 'grouped' ? (data.categories || []).map((name, index) => ({ name, reports: (data.series || []).reduce((sum, series) => sum + Number(series.values[index] || 0), 0) })) : Array.isArray(data) ? data : []
  const highest = summaryRows.reduce((best, row) => Number(row.value ?? row.reports ?? 0) > Number(best?.value ?? best?.reports ?? -1) ? row : best, null)
  const narrative = highest ? `Largest displayed value: ${highest.name || `${highest.year}-${highest.month}`} (${number(highest.value ?? highest.reports)}).` : `${table.length} source-derived rows are available in this view.`
  const methodNote = type === 'radar' ? 'Each axis maps to 0–100: PRR, ROR lower bound, co-report count, and chi-square use log scaling; event-in-sample and forecast readiness are binary; report momentum compares the latest three months with the previous three and is product-level; data coverage is the mean of populated sample fields. These mixed-level descriptors form a review signature, not a risk or causality score.' : subtitle
  return <article className="chart-card"><div className="chart-title"><div><h3>{title}</h3><p>{subtitle}</p></div>{onPoint && <span className="chart-hint">Select a mark</span>}</div><div ref={element} className="chart-canvas" style={{ height }} role="img" aria-label={`${title}. Interactive chart with an expandable data table and method note.`} /><details className="chart-inspector"><summary>Inspect data, method & summary</summary><p className="chart-narrative">{narrative}</p><p className="chart-method"><b>Method:</b> {methodNote}</p><div className="chart-table-wrap"><table><thead><tr>{Object.keys(table[0] || { Status: 'No data' }).map(key => <th key={key}>{key}</th>)}</tr></thead><tbody>{table.length ? table.map((row, index) => <tr key={index}>{Object.values(row).map((value, cellIndex) => <td key={cellIndex}>{typeof value === 'number' ? number(value) : String(value)}</td>)}</tr>) : <tr><td>No rows available for this view.</td></tr>}</tbody></table></div></details></article>
}

function App() {
  const initialQuery = new URLSearchParams(location.search)
  const initialDrug = initialQuery.get('drug') || initialQuery.get('q') || 'paracetamol'
  const [drugInput, setDrugInput] = useState(initialDrug)
  const [analysis, setAnalysis] = useState(null)
  const [compareInput, setCompareInput] = useState('')
  const [compareData, setCompareData] = useState(null)
  const [compareLoading, setCompareLoading] = useState(false)
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [selected, setSelected] = useState(null)
  const [aiBusy, setAiBusy] = useState(false)
  const [aiOutput, setAiOutput] = useState('')
  const [aiError, setAiError] = useState('')
  const [windowMonths, setWindowMonths] = useState(36)
  const [sortBy, setSortBy] = useState('score')
  const [minimumScore, setMinimumScore] = useState(0)
  const [graph3d, setGraph3d] = useState(false)
  const [copied, setCopied] = useState(false)
  const [announcement, setAnnouncement] = useState('')
  const [filterText, setFilterText] = useState('')
  const [reviewWorkspace, setReviewWorkspace] = useState(() => {
    try { return JSON.parse(localStorage.getItem('aarogya-darpan-review-workspace-v1') || '{}') }
    catch { return {} }
  })

  useEffect(() => {
    try { localStorage.setItem('aarogya-darpan-review-workspace-v1', JSON.stringify(reviewWorkspace)) }
    catch { setAnnouncement('Local review workspace could not be saved in this browser.') }
  }, [reviewWorkspace])

  const runAnalysis = useCallback(async (value = drugInput, refresh = false, comparison = false) => {
    const search = String(value || '').trim()
    if (search.length < 2) { setLoadError('Enter a medicine name with at least two letters.'); return null }
    if (comparison) { setCompareData(null); setCompareLoading(true) } else { setLoading(true); setLoadError(''); setSelected(null); setAiOutput(''); setAiError('') }
    try {
      const response = await fetch(`/api/live/analyze?drug=${encodeURIComponent(search)}${refresh ? '&refresh=true' : ''}`)
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'Could not load the live FDA reports.')
      if (body.status === 'no_matches') throw new Error(body.message)
      if (comparison) setCompareData(body); else { setAnalysis(body); const params = new URLSearchParams(location.search); params.set('drug', search); history.replaceState(null, '', `?${params}`) }
      return body
    } catch (error) {
      if (!comparison) setLoadError(error.message || 'The public data service is unavailable. Try refresh again shortly.')
      else setAnnouncement(`Comparison could not load: ${error.message}`)
      return null
    } finally { if (comparison) setCompareLoading(false); else setLoading(false) }
  }, [drugInput])

  useEffect(() => { runAnalysis(initialDrug) }, [])

  const recommendations = useMemo(() => {
    const filtered = (analysis?.recommendations || []).filter(row => row.score >= minimumScore && (!filterText || row.event.toLowerCase().includes(filterText.toLowerCase())))
    return [...filtered].sort((a, b) => sortBy === 'volume' ? b.co_reports - a.co_reports : sortBy === 'prr' ? b.prr - a.prr : b.score - a.score)
  }, [analysis, filterText, minimumScore, sortBy])
  const eventCount = analysis?.top_reactions?.length || 0
  const seriousSample = useMemo(() => {
    const items = analysis?.profile?.seriousness || []
    const serious = items.find(row => row.name === 'Serious')?.value || 0
    return analysis?.sample_size ? serious / analysis.sample_size : 0
  }, [analysis])
  const currentTimeline = useMemo(() => (analysis?.timeline || []).slice(-windowMonths), [analysis, windowMonths])
  const mergedTrend = useMemo(() => {
    const forecast = analysis?.forecast?.points || []
    const categories = [...currentTimeline.map(row => row.month), ...forecast.map(row => row.month)]
    const actualValues = [...currentTimeline.map(row => row.reports), ...forecast.map(() => null)]
    const predicted = [...currentTimeline.map(() => null), ...forecast.map(row => row.forecast)]
    const lower = [...currentTimeline.map(() => null), ...forecast.map(row => row.lower80)]
    const upper = [...currentTimeline.map(() => null), ...forecast.map(row => row.upper80)]
    return { categories, series: [{ name: 'Observed reports', values: actualValues }, { name: 'Forecast', values: predicted }, { name: '80% interval floor', values: lower }, { name: '80% interval ceiling', values: upper }] }
  }, [analysis, currentTimeline])

  const handlePoint = useCallback(point => {
    setSelected(point)
    setAnnouncement(`${point.name} selected from ${point.title}. See the evidence card below the charts.`)
    document.getElementById('evidence-detail')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [])

  async function runAI() {
    if (!analysis) return
    setAiBusy(true); setAiError(''); setAiOutput('')
    try {
      const evidence = { report_count: analysis.report_count, sample_size: analysis.sample_size,
        source_updated_through: analysis.source_updated_through, recommendations: analysis.recommendations.slice(0, 8),
        timeline: analysis.timeline.slice(-24), forecast: analysis.forecast,
        seriousness_sample: analysis.profile.seriousness, sample_basis: analysis.sample_basis }
      const response = await fetch('/api/live/ai-analyzer', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ product: analysis.product, evidence }) })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail || 'AI Analyzer could not complete this review.')
      setAiOutput(body.analysis)
    } catch (error) { setAiError(error.message) }
    finally { setAiBusy(false) }
  }

  async function compareMedicine(event) {
    event.preventDefault()
    if (!compareInput.trim()) return
    await runAnalysis(compareInput, false, true)
  }

  async function shareView() {
    const url = new URL(location.href); url.searchParams.set('drug', analysis?.product || drugInput)
    try { await navigator.clipboard.writeText(url.toString()); setCopied(true); setTimeout(() => setCopied(false), 1800) }
    catch { setAnnouncement(`Copy this share link: ${url.toString()}`) }
  }

  function exportCSV() {
    const head = ['product', 'event', 'priority_score', 'priority', 'co_reports', 'PRR', 'ROR', 'ROR_lower_95', 'serious_share_in_sample']
    const lines = [head.join(','), ...recommendations.map(row => [analysis.product, row.event, row.score, row.priority, row.co_reports, row.prr, row.ror, row.ror_lower95, row.serious_share_sample].map(value => `"${String(value ?? '').replaceAll('"', '""')}"`).join(','))]
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' })
    const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = `${analysis.product.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}-review-priorities.csv`; link.click(); URL.revokeObjectURL(link.href)
    setAnnouncement(`Exported ${recommendations.length} review recommendations.`)
  }

  function workflowKey(product, event) { return `${String(product || '').toLowerCase()}::${String(event || '')}` }
  function updateWorkflow(product, event, update) {
    const key = workflowKey(product, event)
    setReviewWorkspace(current => ({ ...current, [key]: { ...(current[key] || { status: 'To review', note: '' }), ...update, updatedAt: new Date().toISOString() } }))
  }

  function exportEvidencePack() {
    if (!analysis) return
    const pack = { product: analysis.product, exported_at: new Date().toISOString(), source: analysis.source,
      retrieved_at: analysis.retrieved_at, source_updated_through: analysis.source_updated_through,
      interpretation_note: analysis.source_note, sample_basis: analysis.sample_basis,
      report_count: analysis.report_count, sample_size: analysis.sample_size,
      timeline: analysis.timeline, forecast: analysis.forecast, data_quality: analysis.profile.completeness,
      review_candidates: analysis.recommendations.map(row => ({ ...row,
        local_workflow: reviewWorkspace[workflowKey(analysis.product, row.event)] || { status: 'To review', note: '' } })),
      limitations: ['Public spontaneous reports do not establish causality, incidence, or patient-level risk.',
        'Profile charts summarize a bounded report sample, not a population estimate.', 'Forecasts describe report volume only.'] }
    const blob = new Blob([JSON.stringify(pack, null, 2)], { type: 'application/json;charset=utf-8' })
    const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = `${analysis.product.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}-evidence-pack.json`; link.click(); URL.revokeObjectURL(link.href)
    setAnnouncement('Exported aggregate evidence, methods, and review notes as a JSON evidence pack.')
  }

  const timelineClick = useCallback(point => {
    const month = point.name
    const observed = analysis?.timeline?.find(row => row.month === month)
    const future = analysis?.forecast?.points?.find(row => row.month === month)
    handlePoint({ title: 'Report volume and forecast', name: month, value: observed?.reports ?? future?.forecast ?? 0 })
  }, [analysis, handlePoint])
  const profile = analysis?.profile || {}
  const signalRows = analysis?.signal_map || []
  const universeNodes = recommendations.slice(0, 4)
  const signalSignature = useMemo(() => {
    const top = analysis?.recommendations?.[0]
    if (!analysis || !top) return { indicators: [], values: [] }
    const sampleEvents = profile.sample_reactions || {}
    const eventSample = sampleEvents[top.event]
    const completeness = (profile.completeness || []).filter(row => row.name !== 'Drug role')
    const coverage = completeness.length ? completeness.reduce((sum, row) => sum + Number(row.coverage || 0), 0) / completeness.length : 0
    const timeline = analysis.timeline || []
    const recent = timeline.slice(-3).reduce((sum, row) => sum + Number(row.reports || 0), 0)
    const previous = timeline.slice(-6, -3).reduce((sum, row) => sum + Number(row.reports || 0), 0)
    const momentum = previous ? Math.max(0, Math.min(100, 50 + 50 * ((recent - previous) / Math.max(previous, 1)))) : 50
    const score = value => Math.max(0, Math.min(100, Number(value || 0)))
    const values = [
      score(100 * Math.log1p(top.prr) / Math.log(101)),
      score(100 * Math.log1p(top.ror_lower95) / Math.log(101)),
      score(100 * Math.log1p(top.co_reports) / Math.log1p(Math.max(20, analysis.report_count * .02))),
      score(100 * Math.log1p(top.chi_square) / Math.log(101)),
      eventSample ? 100 : 0,
      momentum,
      score(coverage * 100),
      analysis.forecast?.status === 'ready' ? 100 : 0,
    ]
    return { name: top.event, indicators: [
      { name: 'PRR association', max: 100 }, { name: 'ROR lower bound', max: 100 },
      { name: 'Co-report volume', max: 100 }, { name: 'Chi-square', max: 100 },
      { name: 'Event in sample', max: 100 }, { name: 'Product momentum*', max: 100 },
      { name: 'Field coverage', max: 100 }, { name: 'Forecast ready', max: 100 },
    ], values }
  }, [analysis, profile])
  const chartInputs = useMemo(() => ({
    reactions: rows(analysis?.top_reactions?.map(row => ({ name: row.name, value: row.co_reports ?? row.value })) || []),
    seriousness: rows(profile.seriousness), age: rows(profile.age), sex: rows(profile.sex),
    geography: rows(profile.geography), roles: rows(profile.drug_roles), outcomes: rows(profile.outcomes),
    completeness: (profile.completeness || []).map(row => ({ name: row.name, value: row.coverage_pct, coverage_pct: row.coverage_pct })),
    timelineHeatmap: { xLabels: analysis?.timeline_heatmap?.years || [], yLabels: analysis?.timeline_heatmap?.months || [],
      cells: (analysis?.timeline_heatmap?.cells || []).map(cell => ({ year: cell.year, month: cell.month, reports: cell.reports })),
      values: (analysis?.timeline_heatmap?.cells || []).map(cell => ({ name: `${cell.year}-${cell.month}`, value: [(analysis.timeline_heatmap.years || []).indexOf(cell.year), (analysis.timeline_heatmap.months || []).indexOf(cell.month), cell.reports] })) },
    ageSex: { xLabels: ['Female', 'Male', 'Unknown', 'Not reported'], yLabels: ['0–17', '18–44', '45–64', '65+', 'Not reported'],
      cells: (profile.age_sex || []).map(row => ({ year: row.age, month: row.sex, reports: row.reports })),
      values: (profile.age_sex || []).map(row => ({ name: `${row.age} · ${row.sex}`, value: [['Female', 'Male', 'Unknown', 'Not reported'].indexOf(row.sex), ['0–17', '18–44', '45–64', '65+', 'Not reported'].indexOf(row.age), row.reports] })) },
    eventSeverity: { categories: (profile.reaction_severity || []).map(row => row.name), series: [
      { name: 'Serious', values: (profile.reaction_severity || []).map(row => row.serious) },
      { name: 'Non-serious', values: (profile.reaction_severity || []).map(row => row.non_serious) },
      { name: 'Unknown', values: (profile.reaction_severity || []).map(row => row.unknown) },
    ] },
    forecastModels: (analysis?.forecast?.models || []).map(row => ({ name: row.name, value: row.mae, ...row })),
    forecastCoverage: (analysis?.forecast?.models || []).filter(row => row.interval_coverage80 !== null && row.interval_coverage80 !== undefined).map(row => ({ name: row.name, value: Number(row.interval_coverage80) * 100, coverage_pct: Number(row.interval_coverage80) * 100 })),
    scoreDrivers: { categories: (analysis?.recommendations || []).map(row => row.event), series: [
      { name: 'Association strength', values: (analysis?.recommendations || []).map(row => row.score_components?.strength || 0) },
      { name: 'Confidence', values: (analysis?.recommendations || []).map(row => row.score_components?.confidence || 0) },
      { name: 'Report volume', values: (analysis?.recommendations || []).map(row => row.score_components?.volume || 0) },
      { name: 'Sample severity', values: (analysis?.recommendations || []).map(row => row.score_components?.sample_severity || 0) },
    ] },
    comparison: (() => {
      if (!analysis || !compareData) return { categories: [], series: [] }
      const events = [...new Set([...(analysis.recommendations || []).map(row => row.event), ...(compareData.recommendations || []).map(row => row.event)])].slice(0, 10)
      return { categories: events, series: [
        { name: analysis.product, values: events.map(event => analysis.recommendations?.find(row => row.event === event)?.co_reports || 0) },
        { name: compareData.product, values: events.map(event => compareData.recommendations?.find(row => row.event === event)?.co_reports || 0) },
      ] }
    })(),
  }), [analysis, compareData])
  const selectedRecommendation = recommendations.find(row => row.event === selected?.name) || analysis?.recommendations?.find(row => row.event === selected?.name)
  const recommendationData = recommendations
  const selectedWorkflowKey = workflowKey(analysis?.product, selectedRecommendation?.event)
  const selectedWorkflow = reviewWorkspace[selectedWorkflowKey] || { status: 'To review', note: '' }

  return <main className="app-shell">
    <header className="topbar"><a className="brand" href="#top"><span className="brand-mark">A</span><span>AAROGYA <b>DARPAN</b><small>PHARMACOVIGILANCE INTELLIGENCE</small></span></a><nav><a href="#signals">Signal landscape</a><a href="#recommendations">Review queue</a><a href="#forecast">Forecast</a><a href="#analyzer">AI analyzer</a></nav><div className="source-pill"><span className="live-dot"/> OPENFDA · FAERS</div></header>

    <section className="hero" id="top"><div className="hero-copy"><p className="eyebrow">PUBLIC SAFETY DATA · HUMAN REVIEW FIRST</p><h1>See the signal.<br/><em>Understand the evidence.</em></h1><p>Explore post-market adverse-event reporting patterns with transparent statistics, inspectable evidence, and decision support designed for pharmacovigilance teams.</p><div className="hero-pills"><span>{number(analysis?.report_count)} medicine-matched reports</span><span>{eventCount} reaction groups</span><span>Source updated {analysis?.source_updated_through || 'date unavailable'}</span></div><button className="button button-primary" onClick={() => document.getElementById('product-search')?.focus()}>Analyze a medicine <span>↓</span></button></div>
      <div className="hero-visual cosmos-scene" aria-label="Pharmacovigilance signal multiverse visualization">
        <div className="cosmos-halo"/><div className="orbit orbit-1"/><div className="orbit orbit-2"/><div className="orbit orbit-3"/>
        <div className="world-sphere"><span className="sphere-latitude latitude-a"/><span className="sphere-latitude latitude-b"/><span className="sphere-longitude longitude-a"/><span className="sphere-longitude longitude-b"/><span className="sphere-continent continent-a"/><span className="sphere-continent continent-b"/><span className="sphere-continent continent-c"/><span className="sphere-glow"/></div>
        <div className="sphere-caption"><b>SAFETY MULTIVERSE</b><span>8 dimensions · evidence-linked</span></div>
        {universeNodes.map((node,index)=><button key={node.event} className={`universe-node universe-node-${index+1}`} onClick={()=>handlePoint({title:'Signal multiverse',name:node.event,value:node.co_reports})} aria-label={`Inspect ${node.event}, ${number(node.co_reports)} co-reports`}><i/><span>{node.event}<b>{number(node.co_reports)}</b></span></button>)}
      </div>
    </section>

    <section className="workspace" aria-label="Live public safety analytics"><div className="workspace-heading"><div><p className="eyebrow">LIVE PRODUCT WORKSPACE</p><h2>Medicine safety intelligence</h2><p>Search a product, compare public reporting patterns, and inspect the evidence behind each review priority.</p></div><div className="retrieval"><span className="live-dot"/> Retrieved {analysis ? dateText(analysis.retrieved_at) : 'Waiting for first analysis'}</div></div>
      <form className="search-panel" onSubmit={event => { event.preventDefault(); runAnalysis(drugInput, true) }}><label className="search-label" htmlFor="product-search">MEDICINE / GENERIC NAME</label><div className="search-row"><div className="search-input-wrap"><span className="search-icon">⌕</span><input id="product-search" value={drugInput} onChange={event => setDrugInput(event.target.value)} list="medicine-presets" placeholder="e.g. paracetamol, metformin"/><datalist id="medicine-presets">{PRESETS.map(item => <option key={item} value={item}/>)}</datalist></div><button className="button button-primary" type="submit" disabled={loading}>{loading ? <><i className="spinner"/> Querying public data…</> : 'Run live analysis'}</button><button className="button button-secondary" type="button" disabled={loading || !analysis} onClick={() => runAnalysis(analysis?.product || drugInput, true)}>↻ Refresh</button></div><div className="search-foot"><span>Popular searches</span>{PRESETS.map(item => <button key={item} type="button" className="query-chip" onClick={() => { setDrugInput(item); runAnalysis(item, true) }}>{item}</button>)}</div>{loadError && <p role="alert" className="error-banner">{loadError}</p>}</form>

      {analysis && <><div className="metric-grid"><article className="metric-card metric-emphasis"><span>MEDICINE-MATCHED REPORTS</span><b>{number(analysis.report_count)}</b><small>All public records matching searched product terms</small></article><article className="metric-card"><span>PROFILE SAMPLE</span><b>{number(analysis.sample_size)}</b><small>Bounded openFDA sample; capped at {number(analysis.sample_limit)}</small></article><article className="metric-card"><span>SERIOUS IN SAMPLE</span><b>{pct(seriousSample)}</b><small>Descriptive share of this bounded sample</small></article><article className="metric-card"><span>REVIEW CANDIDATES</span><b>{analysis.recommendations.length}</b><small>Statistical screening; not confirmed safety signals</small></article></div>

      <div className="control-row" id="signals"><div><p className="eyebrow">SIGNAL LANDSCAPE · 8D EVIDENCE SPACE</p><h2>Signals across the safety multiverse.</h2><p className="section-help">Traverse evidence, reporting behaviour, data quality, and forecast performance. Every view remains linked to its source method and denominator.</p></div><div className="control-actions"><label>History window <select value={windowMonths} onChange={event => setWindowMonths(Number(event.target.value))}><option value={12}>12 months</option><option value={24}>24 months</option><option value={36}>36 months</option><option value={60}>60 months</option></select></label><button className={`button ${graph3d ? 'button-active' : 'button-secondary'}`} onClick={() => setGraph3d(value => !value)}>{graph3d ? '3D view on' : 'Enable 3D'}</button><button className="button button-secondary" onClick={shareView}>{copied ? 'Link copied' : 'Share view'}</button></div></div>
      {announcement && <div className="action-toast" role="status">{announcement}<button onClick={() => setAnnouncement('')} aria-label="Dismiss message">×</button></div>}

      <div className="chart-grid">
        <ChartCard title="Signal landscape" subtitle="PRR × co-report volume × ROR lower bound · select a bubble" type="scatter" data={signalRows} is3d={graph3d} onPoint={handlePoint} height={300}/>
        <ChartCard title="8D signal signature" subtitle={`${signalSignature.name || 'Leading candidate'} · eight normalized evidence dimensions · *product-level context; sample presence is explicit`} type="radar" data={signalSignature}/>
        <ChartCard title="Most reported reactions" subtitle="Drug-matched report counts by coded reaction" data={chartInputs.reactions} mode="horizontal" onPoint={handlePoint}/>
        <ChartCard title="Report trend & forecast" subtitle={`Observed monthly reports · ${analysis.forecast?.model || 'forecast unavailable'} · 80% interval`} type="line" data={mergedTrend} onPoint={timelineClick}/>
        <ChartCard title="Seriousness profile" subtitle={`Latest ${number(profile.sample_size)}-report sample · report-level field`} type="pie" data={chartInputs.seriousness} onPoint={handlePoint}/>
        <ChartCard title="Reported age bands" subtitle="Age at event as reported · missing values shown" data={chartInputs.age} onPoint={handlePoint}/>
        <ChartCard title="Reported sex" subtitle="Report-level field · not population demographics" type="pie" data={chartInputs.sex} onPoint={handlePoint}/>
        <ChartCard title="Reporter geography" subtitle="Country recorded on recent sampled reports" mode="horizontal" data={chartInputs.geography} onPoint={handlePoint}/>
        <ChartCard title="Role of medicine in report" subtitle="FDA-coded drug role · labels reflect submitted reports" type="pie" data={chartInputs.roles} onPoint={handlePoint}/>
        <ChartCard title="Serious-event criteria" subtitle="Overlapping seriousness flags · not mutually exclusive" data={chartInputs.outcomes} onPoint={handlePoint}/>
        <ChartCard title="Reporting seasonality" subtitle="Monthly report counts by year · openFDA timeline" type="heatmap" data={chartInputs.timelineHeatmap} onPoint={timelineClick}/>
        <ChartCard title="Age × reported sex" subtitle="Cross-tab of report-level fields in the bounded sample" type="heatmap" data={chartInputs.ageSex} onPoint={handlePoint}/>
        <ChartCard title="Sample field completeness" subtitle="Provided values as a share of each field denominator" data={chartInputs.completeness} mode="horizontal" onPoint={handlePoint}/>
        <ChartCard title="Reaction severity mix" subtitle="Seriousness flags across sampled reaction mentions · not risk by event" type="stacked" data={chartInputs.eventSeverity} onPoint={handlePoint}/>
        <ChartCard title="Forecast model backtest" subtitle="Rolling-origin mean absolute error · lower is better" data={chartInputs.forecastModels} mode="horizontal" onPoint={handlePoint}/>
        <ChartCard title="Forecast interval calibration" subtitle="Rolling-origin 80% interval coverage · target is 80%" data={chartInputs.forecastCoverage} mode="horizontal" onPoint={handlePoint}/>
        <ChartCard title="Review score drivers" subtitle="Backend scoring contributions · score components sum to review priority" type="stacked" data={chartInputs.scoreDrivers} onPoint={handlePoint}/>
      </div>

      <div className="insight-grid"><article className="evidence-card" id="evidence-detail"><div className="card-overline">INTERACTIVE INSPECTOR</div><h3>{selected?.name || 'Select a chart mark to inspect it'}</h3><p>{selected ? `${selected.title} · ${number(selected.value)} reported observations in this view.` : 'Chart selections and review-queue selections appear here with context.'}</p>{selectedRecommendation && <><div className="evidence-stats"><span>PRR <b>{selectedRecommendation.prr.toFixed(2)}</b></span><span>ROR <b>{selectedRecommendation.ror.toFixed(2)}</b></span><span>95% lower <b>{selectedRecommendation.ror_lower95.toFixed(2)}</b></span><span>Chi-square <b>{number(selectedRecommendation.chi_square)}</b></span><span>Priority <b>{selectedRecommendation.score}/100</b></span><span>Evans screen <b>{selectedRecommendation.evans_flag ? 'Meets criteria' : 'Does not meet'}</b></span></div><div className="contingency-card"><b>Observed 2×2 table</b><span>Drug + event <strong>{number(selectedRecommendation.contingency_table.a_drug_event)}</strong></span><span>Drug + other event <strong>{number(selectedRecommendation.contingency_table.b_drug_other)}</strong></span><span>Other drugs + event <strong>{number(selectedRecommendation.contingency_table.c_other_drug_event)}</strong></span><span>Other drugs + other event <strong>{number(selectedRecommendation.contingency_table.d_other_drug_other)}</strong></span></div><div className="review-workflow"><label>Local review state<select value={selectedWorkflow.status} onChange={event => updateWorkflow(analysis.product, selectedRecommendation.event, { status: event.target.value })}><option>To review</option><option>In review</option><option>Reviewed</option><option>Deferred</option></select></label><label>Analyst note<textarea value={selectedWorkflow.note || ''} onChange={event => updateWorkflow(analysis.product, selectedRecommendation.event, { note: event.target.value })} placeholder="Record an aggregate review question only; no identifiers or case narratives" rows={3}/></label><small>Do not enter patient identifiers or case narratives. Saved only in this browser · last updated {selectedWorkflow.updatedAt ? dateText(selectedWorkflow.updatedAt) : 'not yet edited'}</small><p className="next-action"><b>Suggested next step:</b> {selectedRecommendation.suggested_action}. This is a workflow prompt, not a medical or regulatory conclusion.</p></div></>}{selected && <button className="text-button" onClick={() => setSelected(null)}>Clear selection ×</button>}</article>
        <article className="evidence-card data-provenance"><div className="card-overline">DATA PROVENANCE & LIMITS</div><h3>Public reports, stated plainly</h3><ul><li><b>Source:</b> {analysis.source}; latest API retrieval {dateText(analysis.retrieved_at)}.</li><li><b>Data through:</b> {analysis.source_updated_through || 'Not published in this response'}. FDA says openFDA updates quarterly and can lag by months.</li><li><b>Sample-derived graphs:</b> {analysis.sample_basis}</li><li><b>Interpretation:</b> a drug and event in one report is a co-report. It does not establish causality, incidence, or patient-level risk.</li></ul></article></div>

      <section className="recommendations" id="recommendations"><div className="section-heading"><div><p className="eyebrow">TRANSPARENT REVIEW PRIORITIZATION</p><h2>What should a safety reviewer inspect next?</h2><p>Review scores combine association, confidence, volume, and sample seriousness where the event appears in the bounded sample. Select a candidate for its 2×2 table and workflow.</p></div><div className="recommendation-tools"><label>Rank by <select value={sortBy} onChange={event => setSortBy(event.target.value)}><option value="score">Review score</option><option value="prr">PRR</option><option value="volume">Co-report volume</option></select></label><button className="button button-secondary" onClick={exportCSV}>Export CSV</button><button className="button button-secondary" onClick={exportEvidencePack}>Export evidence pack</button></div></div><div className="threshold-row"><label htmlFor="score-threshold">Minimum review score <b>{minimumScore}</b></label><input id="score-threshold" type="range" min="0" max="90" step="5" value={minimumScore} onChange={event => setMinimumScore(Number(event.target.value))}/><input className="filter-input" value={filterText} onChange={event => setFilterText(event.target.value)} placeholder="Filter reaction term" aria-label="Filter recommendation reaction"/></div><div className="recommendation-list">{recommendationData.length ? recommendationData.map((row, index) => { const local = reviewWorkspace[workflowKey(analysis.product, row.event)]; return <button key={row.event} className={`recommendation-row ${selected?.name === row.event ? 'is-selected' : ''}`} onClick={() => handlePoint({ title: 'Review recommendation', name: row.event, value: row.co_reports })}><span className="rank">{String(index + 1).padStart(2, '0')}</span><span className="rec-main"><b>{row.event}</b><small>{row.reasons.join(' · ')}{local ? ` · Workspace: ${local.status}` : ''}</small></span><span className={`priority priority-${row.priority.toLowerCase()}`}>{row.priority}</span><span className="score"><b>{row.score}</b><small>/ 100</small></span></button>}) : <p className="empty-state">No candidate meets this score and text filter. Lower the threshold or clear the filter.</p>}</div><p className="method-note"><b>Statistical screen:</b> Evans criteria shown as PRR ≥ 2, chi-square ≥ 4, and at least 3 co-reports. Scores omit sample seriousness when no matching sampled event is available and renormalize remaining weights. These prompts organize human review; they are not regulatory decisions.</p></section>

      <section className="forecast-panel" id="forecast"><div className="forecast-copy"><p className="eyebrow">8-MODEL FORECAST COUNCIL</p><h2>Forecast report volume, not risk.</h2><p>{analysis.forecast?.note || 'Not enough history to fit a forecast.'}</p>{analysis.forecast?.status === 'ready' && <div className="forecast-method"><span>Selected model <b>{analysis.forecast.model}</b></span><span>Rolling-origin MASE <b>{analysis.forecast.mase}</b></span><span>Backtest MAE <b>{number(analysis.forecast.backtest_mae)}</b></span><span>80% interval coverage <b>{analysis.forecast.interval_coverage80 === null ? 'Insufficient folds' : pct(analysis.forecast.interval_coverage80)}</b></span><span>Baseline result <b>{analysis.forecast.beats_baseline ? 'Matched or beat' : 'Did not beat'}</b></span><span>Models tested <b>{analysis.forecast.models?.length || 0}</b></span></div>}</div><div className="forecast-values">{(analysis.forecast?.points || []).map(point => <div key={point.month}><span>{point.month}</span><b>{number(point.forecast)}</b><small>80% range {number(point.lower80)}–{number(point.upper80)}</small></div>)}</div></section>

      <section className="compare-panel"><div><p className="eyebrow">SIDE-BY-SIDE COMPARISON</p><h2>Compare a second medicine</h2><p>Compare the top coded-event reporting profiles. Exposures, indication, and reporting behavior differ, so counts are not relative risk.</p></div><form onSubmit={compareMedicine}><input value={compareInput} onChange={event => setCompareInput(event.target.value)} placeholder="e.g. ibuprofen" aria-label="Second medicine to compare"/><button className="button button-secondary" type="submit" disabled={!compareInput.trim() || compareLoading}>{compareLoading ? 'Loading…' : 'Compare'}</button></form>{compareData && <><div className="compare-result"><span>{analysis.product} <b>{number(analysis.report_count)}</b> reports</span><span>{compareData.product} <b>{number(compareData.report_count)}</b> reports</span><span>Counts are public report matches, not incidence or comparative risk.</span></div><div className="compare-chart"><ChartCard title="Top coded-event reporting profiles" subtitle="Top 10 review candidates · co-report counts · descriptive comparison only" type="grouped" data={chartInputs.comparison} onPoint={handlePoint}/></div></>}</section>

      <section className="ai-panel" id="analyzer"><div className="ai-badge">✦</div><div className="ai-copy"><p className="eyebrow">EVIDENCE-BOUND AI ANALYZER</p><h2>Turn the evidence into a review brief.</h2><p>The analyzer receives aggregate statistics only. It is instructed to cite input facts, separate observations from hypotheses, and surface uncertainty. It cannot decide causality.</p>{!analysis.ai_available && <p className="ai-setup-note">AI provider key not configured in this Vercel deployment. The statistical review queue is active; add <code>OPENAI_API_KEY</code> in Vercel Project Settings → Environment Variables to enable model-generated briefs.</p>}{aiError && <p className="error-banner" role="alert">{aiError}</p>}{aiOutput && <div className="ai-output">{aiOutput.split('\n').map((line, index) => line.trim() ? <p key={index}>{line}</p> : null)}<small>AI-generated. Check each statement against the evidence above.</small></div>}</div><button className="button button-primary" onClick={runAI} disabled={aiBusy || !analysis}>{aiBusy ? <><i className="spinner"/> Analyzing evidence…</> : analysis.ai_available ? 'Generate evidence brief' : 'Check AI connection'}</button></section>

      <div className="medical-note">This product is an exploratory pharmacovigilance analytics workspace. It is not a medical device or a substitute for validated signal management, medical review, regulatory assessment, or clinical judgement.</div>
      </>}
    </section>
    <footer className="footer"><span>AAROGYA DARPAN · SAFETY INTELLIGENCE</span><span>Built for evidence inspection and human review</span><span>Source cadence: quarterly</span></footer>
    <div className="sr-only" aria-live="polite">{announcement}</div>
  </main>
}

createRoot(document.getElementById('root')).render(<React.StrictMode><App/></React.StrictMode>)
