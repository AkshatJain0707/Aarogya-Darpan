import React, { useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import * as echarts from 'echarts/core'
import { ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import './styles.css'

echarts.use([ScatterChart, GridComponent, TooltipComponent, CanvasRenderer])

const NARANJO_QUESTIONS = [
  'Are there previous conclusive reports on this reaction?',
  'Did the event appear after the suspected drug was administered?',
  'Did the event improve when the drug was discontinued or an antagonist was given?',
  'Did the event reappear when the drug was readministered?',
  'Are there alternative causes that could on their own have caused the reaction?',
  'Did the reaction reappear when a placebo was given?',
  'Was the drug detected in fluids at toxic concentrations?',
  'Was the reaction more severe with increased dose or less severe with decreased dose?',
  'Did the patient have a similar reaction to the same or similar drugs previously?',
  'Was the adverse event confirmed by objective evidence?',
]

function SignalScatter({rows, onSelect, theme}) {
  const node=React.useRef(null)
  const [is3d,setIs3d]=useState(false)
  useEffect(()=>{
    let alive=true,chart=null,observer=null
    async function render(){
      if(!node.current||!rows.length)return
      if(is3d){try{await import('echarts-gl')}catch{if(alive)setIs3d(false);return}}
      if(!alive)return
      try{chart=echarts.init(node.current)}catch{if(is3d)setIs3d(false);return}
      const option=is3d
        ? {textStyle:{color:theme==='dark'?'#EAF0F7':'#17273A'},tooltip:{trigger:'item',formatter:p=>`${p.value?.[3] || p.data?.value?.[3]}<br/>PRR ${Number((p.value||p.data.value)[0]).toFixed(2)} ? a=${(p.value||p.data.value)[1]}`},grid3D:{viewControl:{distance:150}},xAxis3D:{name:'PRR'},yAxis3D:{name:'Cases (a)'},zAxis3D:{name:'Median onset (days)'},series:[{type:'scatter3D',symbolSize:9,data:rows.map(r=>({value:[Number(r.prr||0),r.a,Number(r.median_onset_days||0),r.event,r.signal_flag,r.drug],symbol:r.signal_flag?'diamond':'circle',itemStyle:{color:r.signal_flag?'#F2B134':'#5ED3E8'}}))}]}
        : {textStyle:{color:theme==='dark'?'#EAF0F7':'#17273A'},tooltip:{trigger:'item',formatter:p=>`${p.value?.[2] || p.data?.value?.[2]}<br/>PRR ${Number((p.value||p.data.value)[0]).toFixed(2)} ? a=${(p.value||p.data.value)[1]}`},xAxis:{name:'PRR',type:'value'},yAxis:{name:'Cases (a)',type:'value'},series:[{type:'scatter',symbolSize:10,data:rows.map(r=>({value:[Number(r.prr||0),r.a,r.event,r.drug],symbol:r.signal_flag?'diamond':'circle',itemStyle:{color:r.signal_flag?'#F2B134':'#5ED3E8'}}))}]}
      try{chart.setOption(option)}catch(error){chart.dispose();chart=null;if(is3d&&alive){setIs3d(false);return}throw error}
      chart.on('click',p=>{const value=p.value||p.data.value;const event=is3d?value[3]:value[2];const drug=is3d?value[5]:value[3];const row=rows.find(r=>r.event===event&&r.drug===drug);if(row)onSelect(row)})
      observer=new ResizeObserver(()=>chart?.resize());observer.observe(node.current)
    }
    render()
    return ()=>{alive=false;observer?.disconnect();chart?.dispose()}
  },[rows,onSelect,is3d,theme])
  return <><div className="chartbar"><span>Signal universe: association and evidence</span><button onClick={()=>setIs3d(v=>!v)}>{is3d?'Switch to 2D':'Switch to 3D'}</button></div><div ref={node} className="signal-chart" role="img" aria-label="Signal scatter plot of PRR and case count; the table below provides an accessible equivalent" /></>
}

function App() {
  const [signals, setSignals] = useState([])
  const [methods, setMethods] = useState([])
  const [dq, setDq] = useState(null)
  const [forecast, setForecast] = useState(null)
  const [triage, setTriage] = useState([])
  const [dojo, setDojo] = useState([])
  const [dojoMessage, setDojoMessage] = useState('')
  const [naranjo, setNaranjo] = useState(Object.fromEntries(Array.from({length:10},(_,i)=>[String(i+1),'unknown'])))
  const [causalityResult, setCausalityResult] = useState(null)
  const [presentation,setPresentation]=useState(false)
  const [selected, setSelected] = useState(null)
  const [theme,setTheme]=useState(()=>localStorage.getItem('sf-theme')||'dark')
  const [asOf,setAsOf]=useState(()=>new URLSearchParams(location.search).get('as_of')||'')
  const [query,setQuery]=useState(()=>new URLSearchParams(location.search).get('q')||'')
  const [paletteOpen,setPaletteOpen]=useState(false)
  const filteredSignals=signals.filter(row=>`${row.drug} ${row.event}`.toLowerCase().includes(query.toLowerCase()))
  const selectSignal=useCallback(row=>{setSelected(row);const params=new URLSearchParams(location.search);params.set('drug',row.drug);params.set('event',row.event);history.replaceState(null,'',`?${params}`)},[])
  const [loadState, setLoadState] = useState('loading')
  useEffect(() => {
    const controller=new AbortController()
    const params=new URLSearchParams({source:'synthetic'})
    if(asOf) params.set('as_of',asOf)
    fetch(`/api/signals?${params}`,{signal:controller.signal})
      .then(response=>{if(!response.ok)throw new Error('API unavailable');return response.json()})
      .then(rows=>{setSignals(rows);setLoadState(rows.length?'ready':'empty');const p=new URLSearchParams(location.search);const wanted=p.get('event');if(wanted){const row=rows.find(r=>r.event===wanted&&r.drug===p.get('drug'));if(row)setSelected(row)}})
      .catch(error=>{if(error.name!=='AbortError')setLoadState('unavailable')})
    fetch(`/api/scoreboard${asOf?`?as_of=${asOf}`:''}`).then(r=>r.ok?r.json():[]).then(setMethods).catch(()=>setMethods([]))
    fetch('/api/dq-scoreboard').then(r=>r.ok?r.json():[]).then(rows=>setDq(rows[0]||null)).catch(()=>{})
    fetch('/api/forecast/accrual').then(r=>r.ok?r.json():null).then(setForecast).catch(()=>{})
    fetch('/api/triage?limit=5').then(r=>r.ok?r.json():[]).then(setTriage).catch(()=>setTriage([]))
    fetch('/api/dojo/queue?limit=5').then(r=>r.ok?r.json():[]).then(setDojo).catch(()=>setDojo([]))
    return ()=>controller.abort()
  },[asOf])

  useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('sf-theme',theme)},[theme])
  useEffect(()=>{const p=new URLSearchParams(location.search);if(asOf)p.set('as_of',asOf);else p.delete('as_of');if(query)p.set('q',query);else p.delete('q');history.replaceState(null,'',`?${p}`)},[asOf,query])
  useEffect(()=>{const handler=e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setPaletteOpen(true)}if(e.key==='Escape')setPaletteOpen(false)};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler)},[])

  async function submitDojo(item, answer) {
    const response = await fetch('/api/dojo/attempt', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:'demo-learner',drug:item.drug,event:item.event,answer})})
    const result = await response.json()
    setDojoMessage(`${result.correct ? 'Correct' : 'Review the answer key'} ? ${result.is_planted_truth ? 'planted truth' : 'not planted'}`)
    setDojo(dojo.filter(row => row.event !== item.event))
  }
  async function saveCausality(event) {
    event.preventDefault()
    const response=await fetch('/api/causality',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:'synthetic',drug:selected?.drug || 'DRUG_A',event:selected?.event || 'Select a signal',answers:naranjo})})
    setCausalityResult(await response.json())
  }
  return <main className={`${presentation ? "shell presentation" : "shell"} theme-${theme}`}>
    <header className="topbar"><a className="brand" href="#">Aarogya Darpan <span>आरोग्य दर्पण · Safety Intelligence</span></a><nav aria-label="Main navigation"><a href="#overview">Overview</a><a href="#signals">Signals</a><a href="#methods">Methods</a></nav><div className="top-actions"><button className="mode" onClick={()=>setTheme(v=>v==='dark'?'light':'dark')}>{theme==='dark'?'Light theme':'Dark theme'}</button><button className="mode" onClick={()=>setPaletteOpen(true)}>Search / Ctrl K</button><button className="mode" onClick={()=>setPresentation(v=>!v)}>{presentation ? "Exit presentation" : "Presentation mode"}</button></div></header>
    <section className="hero" id="overview">
      <div><p className="eyebrow">Safety signal observatory</p><h1>Make the evidence<br/>easier to see.</h1><p className="intro">Explore how safety signals emerge, compare detection methods, and understand where evidence is uncertain.</p><div className="badges"><span className="badge synthetic">SYNTHETIC</span><span>Seeded study workspace Â· {signals.length} event pairs</span></div></div>
      <aside className="notice"><span className="star" aria-hidden="true">âœ³</span><h2>A lab for learning</h2><p>This workspace uses synthetic trial data. Its results describe the simulation, not clinical reality.</p><div className="notice-rule"/><p className="muted">Signal detection identifies statistical associations. It does not establish causation.</p></aside>
    </section>
    <section className="canvas" id="signals" aria-label="Synthetic signal results">
      <div className="canvas-head"><div><p className="eyebrow">Signal universe</p><h2>Evidence map / synthetic study</h2></div><div className="filters"><label>Find a signal<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Drug or event" /></label><label>As of<input type="date" value={asOf} onChange={e=>setAsOf(e.target.value)} /></label></div><span className="status"><i/>{loadState === "ready" ? `${signals.filter(s=>s.signal_flag).length} Evans flags` : loadState === "unavailable" ? "API unavailable" : "Loading SQL results"}</span></div>
      <SignalScatter rows={filteredSignals} onSelect={selectSignal} theme={theme} /><div className="signal-content"><div className="table-wrap"><table><caption>Drug-event pairs from the SQL analytics view</caption><thead><tr><th>Drug arm</th><th>Event</th><th>Cases (a)</th><th>PRR</th><th>Signal</th></tr></thead><tbody>{filteredSignals.map(row => <tr key={`${row.drug}-${row.event}`} onClick={() => selectSignal(row)} onKeyDown={e => e.key === 'Enter' && selectSignal(row)} tabIndex="0" aria-selected={selected?.event === row.event && selected?.drug === row.drug}><td>{row.drug}</td><td>{row.event}</td><td>{row.a}</td><td>{row.prr == null ? 'â€”' : Number(row.prr).toFixed(2)}</td><td>{row.signal_flag ? 'Evans flag' : 'Not flagged'}{row.unstable ? ' Â· Unstable' : ''}</td></tr>)}</tbody></table>
      {loadState === 'unavailable' && <p className="empty-state">Start the API with <code>python -m uvicorn api.main:app --reload</code>, then refresh.</p>}{loadState === 'empty' && <p className="empty-state">No synthetic rows yet. Generate a study with <code>python -m generator.cli --seed 42</code>.</p>}</div>
      <aside className="inspector"><p className="eyebrow">Inspector</p>{selected ? <><h3>{selected.event}</h3><p>{selected.drug} Â· Synthetic trial</p><div className="cells"><span>a <b>{selected.a}</b></span><span>b <b>{selected.b}</b></span><span>c <b>{selected.c}</b></span><span>d <b>{selected.d}</b></span></div><p className="inspector-method">PRR = (a / (a+b)) / (c / (c+d))</p><p className="inspector-method">ROR 95% CI: {Number(selected.ror_ci_lower).toFixed(2)}â€“{Number(selected.ror_ci_upper).toFixed(2)}</p><p className="inspector-method">Median onset: {selected.median_onset_days == null ? 'Not available' : `${Number(selected.median_onset_days).toFixed(1)} days`}</p><p className="inspector-method">Simplified IC: {Number(selected.simplified_ic).toFixed(2)} Â· Ï‡Â²: {Number(selected.chi_square).toFixed(2)}</p><p className="inspector-method">A flag uses PRR â‰¥ 2, Ï‡Â² â‰¥ 4, and a â‰¥ 3. This is a statistical association, not causation.</p></> : <p>Select a row to inspect its 2Ã—2 table and method.</p>}</aside></div>
      <footer className="canvas-foot"><span>Source <b>Synthetic trial</b></span><span>Method <b>Evans criteria</b></span><span className="dim">Counts and ratios come from SQL; the UI does not recalculate them.</span></footer>
    </section>
    <section className="arena" id="method-arena"><div className="arena-head"><div><p className="eyebrow">Method arena</p><h2>Compare methods against planted truth</h2></div><span className="badge synthetic">SYNTHETIC ANSWER KEY</span></div><p className="arena-note">Scores describe this seeded simulation. They are not evidence of real-world performance.</p><div className="arena-table"><table><thead><tr><th>Method</th><th>Sensitivity</th><th>Precision</th><th>False alerts / 1,000 pairs</th><th>TP / FP / FN</th></tr></thead><tbody>{methods.map(m => <tr key={m.method}><td>{m.method}</td><td>{Number(m.sensitivity).toFixed(2)}</td><td>{Number(m.precision).toFixed(2)}</td><td>{Number(m.false_alerts_per_1000_pairs).toFixed(1)}</td><td>{m.true_positive} / {m.false_positive} / {m.false_negative}</td></tr>)}</tbody></table>{!methods.length && <p className="empty-state">Seed a study and start the API to populate the method arena.</p>}</div></section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Story mode</p><h2>Guided review</h2></div></div><div className="story-actions"><button onClick={()=>{const row=signals.find(s=>s.event==='Hepatic enzyme increased');if(row)setSelected(row)}}>Find the planted liver signal</button><button onClick={()=>{const row=signals.find(s=>!s.signal_flag);if(row)setSelected(row)}}>Watch a method miss a weak signal</button><button onClick={()=>document.getElementById('faers-note')?.scrollIntoView({behavior:'smooth'})}>Real-world radar caveat</button></div></section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Data quality lab <span className="badge synthetic">SYNTHETIC</span></p><h2>Injected errors and edit-check results</h2></div></div><div className="metric-row">{dq ? <><span>Injected <b>{dq.injected}</b></span><span>Caught <b>{dq.caught}</b></span><span>Missed <b>{dq.missed}</b></span><span>False alarms <b>{dq.false_alarms}</b></span><span>Catch rate <b>{(dq.catch_rate*100).toFixed(0)}%</b></span></> : <span>Run <code>python -m generator.chaos --seed 42</code> to populate the DQ lab.</span>}</div></section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Accrual forecast <span className="badge synthetic">SYNTHETIC</span></p><h2>Forecast fan ? synthetic adverse events</h2></div></div><p className="arena-note">Forecast of reports, not risk. The backtest card compares the model with a seasonal-naive baseline.</p>{forecast?.periods?.length ? <><div className="forecast-row">{forecast.periods.map(p=><div className="forecast-card" key={p.period_start}><span>{p.period_start}</span><b>{Number(p.forecast_mean).toFixed(1)}</b><small>80%: {Number(p.lower_80).toFixed(1)}?{Number(p.upper_80).toFixed(1)}</small></div>)}</div><p className="arena-note">MASE {Number(JSON.parse(forecast.periods[0].metrics_json).mase).toFixed(2)} ? baseline MASE {Number(JSON.parse(forecast.periods[0].metrics_json).seasonal_naive_mase).toFixed(2)} ? {JSON.parse(forecast.periods[0].metrics_json).beats_baseline ? 'beats baseline' : 'does not beat baseline'}.</p></> : <p className="empty-state">Run <code>python -m models.forecast.accrual --seed 42</code> to create a backtested forecast.</p>}</section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Review suggestions</p><h2>Next signals to inspect</h2></div><span className="badge">HUMAN REVIEW</span></div><div className="arena-table"><table><thead><tr><th>Rank</th><th>Drug</th><th>Event</th><th>Priority</th><th>Reason</th></tr></thead><tbody>{triage.map(row=><tr key={`${row.drug}-${row.event}`}><td>{row.rank}</td><td>{row.drug}</td><td>{row.event}</td><td>{Number(row.priority_score).toFixed(2)}</td><td>{JSON.parse(row.explanation_json).suggestion} ? evidence, seriousness, case volume</td></tr>)}</tbody></table>{!triage.length && <p className="empty-state">Run <code>python -m models.recommenders.triage --seed 42</code> to create transparent review suggestions.</p>}</div></section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Signal dojo</p><h2>Review a signal before revealing truth</h2></div><span className="badge synthetic">SYNTHETIC</span></div><p className="arena-note">Choose a label; the answer key is revealed only after submission.</p>{dojo.slice(0,1).map(item=><div className="dojo-card" key={item.event}><b>{item.drug} ? {item.event}</b><span>{item.a} cases ? PRR {item.prr == null ? '?' : Number(item.prr).toFixed(2)}</span><div className="dojo-actions"><button onClick={()=>submitDojo(item,'true')}>True signal</button><button onClick={()=>submitDojo(item,'false')}>Not planted</button><button onClick={()=>submitDojo(item,'follow_up')}>Follow up</button></div></div>)}{dojoMessage && <p role="status">{dojoMessage}</p>}</section>
    <section className="arena"><div className="arena-head"><div><p className="eyebrow">Causality panel <span className="badge synthetic">SYNTHETIC</span></p><h2>Structured Naranjo assessment</h2></div></div><p className="arena-note">Educational scoring form only. A score does not establish causation and is not clinical advice.</p><form className="naranjo" onSubmit={saveCausality}>{NARANJO_QUESTIONS.map((q,i)=><label key={q}><span>{i+1}. {q}</span><select value={naranjo[String(i+1)]} onChange={e=>setNaranjo({...naranjo,[String(i+1)]:e.target.value})}><option value="unknown">Do not know</option><option value="yes">Yes</option><option value="no">No</option></select></label>)}<button type="submit">Save assessment</button></form>{causalityResult && <p role="status">Score {causalityResult.total_score} ? {causalityResult.category}. {causalityResult.notice}</p>}</section>
    <section className="bottom" id="methods"><article><p className="eyebrow">A transparent method</p><h2>Every signal has a trail.</h2><p>Each finding links back to its 2Ã—2 counts, method, and data source so reviewers can inspect how it was produced.</p></article><article className="method-card"><span className="method-icon">01</span><div><h3>Evidence before interpretation</h3><p>Small counts can make ratios unstable. Case counts stay visible beside every measure.</p></div><span aria-hidden="true">â†—</span></article></section>
    {paletteOpen && <div className="palette-backdrop" onClick={()=>setPaletteOpen(false)}><section className="palette" role="dialog" aria-modal="true" aria-label="Command palette" onClick={e=>e.stopPropagation()}><label>Search signals<input autoFocus value={query} onChange={e=>setQuery(e.target.value)} placeholder="Type a drug or event" /></label><div>{filteredSignals.slice(0,8).map(row=><button key={row.event} onClick={()=>{selectSignal(row);setPaletteOpen(false)}}>{row.drug} / {row.event} / a={row.a}</button>)}</div></section></div>}
    <footer className="site-footer" id="faers-note"><span>Aarogya Darpan Â· Pharmacovigilance intelligence lab</span><span>This software is not medical advice.</span></footer>
  </main>
}

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)


