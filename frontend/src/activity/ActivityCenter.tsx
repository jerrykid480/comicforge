import { useState } from "react";
import { Activity as ActivityIcon, CheckCircle2, CircleAlert, Clock3, X } from "lucide-react";
import { useActivity } from "./ActivityContext";
export default function ActivityCenter(){
 const {activities,dismissActivity,clearCompleted}=useActivity();const [open,setOpen]=useState(false);
 const active=activities.filter(a=>a.status==="running"),completed=activities.filter(a=>a.status!=="running"),latest=active[0];
 const operationLabel=latest?.title??"Activity";
 return <>
 <button type="button" className={`activity-summary${active.length?" is-running":""}`} onClick={()=>setOpen(true)} aria-label={`Open Activity Center. ${active.length?operationLabel+", "+active.length+" active operations":"Idle"}`}>
 <ActivityIcon size={16}/><span>{active.length?operationLabel:"Activity"}</span><strong>{active.length?(latest?.message??"Working"):"Idle"}</strong>{active.length>1&&<small>{active.length} active</small>}{latest?.progress!==null&&latest?.progress!==undefined&&<span className="activity-summary-percent">{latest.progress}%</span>}
 </button>
 {open&&<div className="modal-backdrop activity-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setOpen(false);}}>
 <section className="detail-modal activity-modal" role="dialog" aria-modal="true" aria-labelledby="activity-center-title">
 <header className="modal-header"><div><p className="eyebrow">COMICFORGE</p><h2 id="activity-center-title">Activity Center</h2><p className="modal-subtitle">Background operations and recent results.</p></div><button className="icon-button" aria-label="Close Activity Center" onClick={()=>setOpen(false)}><X size={19}/></button></header>
 <div className="activity-list">{!activities.length&&<p className="muted activity-empty">No recent activity.</p>}
 {active.map(a=><article className="activity-item" key={a.id}><div className="activity-item-heading"><span className="activity-running-icon"><Clock3 size={16}/></span><div><strong>{a.title}</strong><p>{a.message}</p></div><b>Running</b></div>{a.progress!==null&&<div className="activity-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={a.progress}><span style={{width:a.progress+"%"}}/></div>}{a.detail&&<small>{a.detail}</small>}</article>)}
 {completed.length>0&&<div className="activity-history-heading"><strong>Recent results</strong><button className="secondary-button" onClick={clearCompleted}>Clear completed</button></div>}
 {completed.map(a=><article className={`activity-item activity-result ${a.status}`} key={a.id}><div className="activity-item-heading">{a.status==="success"?<CheckCircle2 size={17}/>:<CircleAlert size={17}/>}<div><strong>{a.title}</strong><p>{a.message}</p>{a.detail&&<small>{a.detail}</small>}</div><button className="icon-button" aria-label={`Dismiss ${a.title} notification`} onClick={()=>dismissActivity(a.id)}><X size={15}/></button></div></article>)}
 </div></section></div>}
 </>;
}
