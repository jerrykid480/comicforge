import { useState } from "react";
import { Activity as ActivityIcon, CheckCircle2, CircleAlert, Clock3, ChevronDown, ChevronRight, X } from "lucide-react";
import { useActivity } from "./ActivityContext";
import type { ActivityItem, AutoRunItem } from "./activityTypes";

type JobSnapshot={items:AutoRunItem[]};
const outcomeLabel=(status:string)=>({saved:"Saved",unchanged:"Unchanged",unmatched:"Unmatched",failed:"Failed",skipped:"Skipped",pending:"Waiting",running:"Processing"}[status]??status);
const formatDate=(timestamp:number)=>new Date(timestamp).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});
const formatDuration=(start:number,end:number)=>{const seconds=Math.max(0,Math.floor((end-start)/1000));if(seconds<60)return `${seconds}s`;const minutes=Math.floor(seconds/60);return minutes<60?`${minutes}m ${seconds%60}s`:`${Math.floor(minutes/60)}h ${minutes%60}m`;};
function Count({label,value,tone}:{label:string;value:number;tone?:string}){return <div className={`activity-count ${tone??""}`}><strong>{value}</strong><span>{label}</span></div>;}
export default function ActivityCenter(){
 const {activities,dismissActivity,clearCompleted,refreshActivities}=useActivity();
 const [open,setOpen]=useState(false);
 const [expandedJob,setExpandedJob]=useState<string|null>(null);
 const [jobDetails,setJobDetails]=useState<Record<string,JobSnapshot>>({});
 const [loadingJobs,setLoadingJobs]=useState<Record<string,boolean>>({});
 const [jobErrors,setJobErrors]=useState<Record<string,string>>({});
 const active=activities.filter(a=>a.status==="running"&&!a.id.startsWith("auto-run-"));
 const autoRunHistory=activities.filter(a=>a.id.startsWith("auto-run-"));
 const otherCompleted=activities.filter(a=>a.status!=="running"&&!a.id.startsWith("auto-run-"));
 const activeCount=activities.filter(a=>a.status==="running").length;
 const needsAttention=activities.filter(a=>a.status==="error").length;
 const latest=activities.filter(a=>a.status==="running").sort((a,b)=>b.updatedAt-a.updatedAt)[0];
 const operationLabel=activeCount===1?latest?.title??"Activity":activeCount>1?`${activeCount} active operations`:"Activity";
 const loadJob=async(jobId:string)=>{
  if((jobDetails[jobId]&&jobDetails[jobId].items.length>0)||loadingJobs[jobId])return;
  setLoadingJobs(v=>({...v,[jobId]:true}));
  try{const response=await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);if(!response.ok)throw new Error("Unable to load job details.");const snapshot=await response.json();setJobDetails(v=>({...v,[jobId]:snapshot}));}
  catch{setJobErrors(v=>({...v,[jobId]:"Unable to load this job's comic results. Expand the job to try again."}));}
  finally{setLoadingJobs(v=>({...v,[jobId]:false}));}
 };
 const toggleJob=(jobId?:string)=>{
  if(!jobId)return;
  if(expandedJob===jobId){setExpandedJob(null);return;}
  setExpandedJob(jobId);setJobErrors(v=>({...v,[jobId]:""}));void loadJob(jobId);
 };
 const renderAutoRun=(a:ActivityItem)=>{
  const counts=a.counts;
  const expanded=expandedJob===a.jobId;
  const snapshot=a.jobId?jobDetails[a.jobId]:undefined;
  const statusLabel=a.status==="running"?"In progress":a.status==="error"?"Needs attention":"Completed";
  return <article className={`activity-item activity-result ${a.status} activity-job`} key={a.id}>
   <button type="button" className="activity-job-toggle" onClick={()=>toggleJob(a.jobId)} aria-expanded={expanded}>
    <span className="activity-job-icon">{a.status==="success"?<CheckCircle2 size={17}/>:a.status==="error"?<CircleAlert size={17}/>:<Clock3 size={17}/>}</span>
    <span className="activity-job-main"><strong>{a.title}</strong><span>{a.message}</span><small>{formatDate(a.startedAt)}{a.finishedAt? ` · ${formatDuration(a.startedAt,a.finishedAt)}`:""}</small></span>
    <span className={`activity-status-pill ${a.status}`}>{statusLabel}</span>
    {expanded?<ChevronDown size={17}/>:<ChevronRight size={17}/>}
   </button>
   {counts&&<div className="activity-counts">
    <Count label="Saved" value={counts.saved} tone="success"/>
    <Count label="Unchanged" value={counts.unchanged}/>
    <Count label="Unmatched" value={counts.unmatched}/>
    <Count label="Failed" value={counts.failed} tone="danger"/>
    {counts.skipped>0&&<Count label="Skipped" value={counts.skipped}/>}
    {a.status==="running"&&<Count label="Remaining" value={counts.pending+counts.running}/>}
   </div>}
   {a.detail&&<p className="activity-job-error">{a.detail}</p>}
   {expanded&&<div className="activity-job-details">
    {loadingJobs[a.jobId??""]&&<p className="muted">Loading comic results…</p>}
    {snapshot&&snapshot.items.length===0&&!loadingJobs[a.jobId??""]&&<p className="muted">Comic results could not be loaded. Try closing and expanding this job again.</p>}
    {snapshot&&snapshot.items.length>0&&snapshot.items.map(item=><div className="activity-job-item" key={item.id}>
      <div><strong>{item.path.split(/[\\/]/).pop()??item.path}</strong><small>{item.path}</small>{item.error&&<small className="activity-job-error">{item.error}</small>}</div>
      <span className={`activity-item-status ${item.status}`}>{outcomeLabel(item.status)}</span>
     </div>)}
   </div>}
  </article>;
 };
 return <>
 <button type="button" className={`activity-summary${activeCount?" is-running":""}`} onClick={()=>{setOpen(true);void refreshActivities();}} aria-label={`Open Activity Center. ${activeCount?operationLabel:"No active operations"}`}>
  <ActivityIcon size={16}/><span>{activeCount?operationLabel:"Activity"}</span><strong>{activeCount?`${activeCount} running`:needsAttention?`${needsAttention} need attention`:"No active work"}</strong>{latest?.progress!==null&&latest?.progress!==undefined&&<span className="activity-summary-percent">{latest.progress}%</span>}
 </button>
 {open&&<div className="modal-backdrop activity-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setOpen(false);}}>
  <section className="detail-modal activity-modal" role="dialog" aria-modal="true" aria-labelledby="activity-center-title">
   <header className="modal-header"><div><p className="eyebrow">COMICFORGE</p><h2 id="activity-center-title">Activity Center</h2><p className="modal-subtitle">A clear view of current work, recent results, and Auto Run history.</p></div><button className="icon-button" aria-label="Close Activity Center" onClick={()=>setOpen(false)}><X size={19}/></button></header>
   <div className="activity-overview">
    <Count label="Running" value={activeCount} tone="running"/>
    <Count label="Completed" value={activities.filter(a=>a.status==="success").length}/>
    <Count label="Needs attention" value={needsAttention} tone="danger"/>
   </div>
   <div className="activity-list">
    {active.length>0&&<><div className="activity-history-heading"><strong>In progress</strong><span>{active.length} operations</span></div>{active.map(a=><article className="activity-item" key={a.id}>
     <div className="activity-item-heading"><span className="activity-running-icon"><Clock3 size={16}/></span><div><strong>{a.title}</strong>{a.message&&<p>{a.message}</p>}<small>Running for {formatDuration(a.startedAt,Date.now())}</small></div><b>Running</b></div>
     {a.progress!==null&&<><div className="activity-progress-meta"><span>Progress</span><strong>{Math.round(a.progress)}%</strong></div><div className="activity-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={a.progress}><span style={{width:a.progress+"%"}}/></div></>}
     {a.detail&&<small>{a.detail}</small>}
    </article>)}</>}
    {autoRunHistory.length>0&&<><div className="activity-history-heading"><strong>Auto Run history</strong><span>{autoRunHistory.length} retained jobs</span></div>{autoRunHistory.map(renderAutoRun)}</>}
    {otherCompleted.length>0&&<><div className="activity-history-heading"><strong>Recent results</strong><button className="secondary-button" onClick={clearCompleted}>Clear completed</button></div>{otherCompleted.map(a=><article className={`activity-item activity-result ${a.status}`} key={a.id}>
     <div className="activity-item-heading">{a.status==="success"?<CheckCircle2 size={17}/>:<CircleAlert size={17}/>}<div><strong>{a.title}</strong><p>{a.message}</p><small>Finished {formatDate(a.finishedAt??a.updatedAt)} · {formatDuration(a.startedAt,a.finishedAt??a.updatedAt)}</small>{a.detail&&<small>{a.detail}</small>}</div><button className="icon-button" aria-label={`Dismiss ${a.title} notification`} onClick={()=>dismissActivity(a.id)}><X size={15}/></button></div>
    </article>)}</>}
    {activities.length===0&&<p className="muted activity-empty">No recent activity.</p>}
    <p className="activity-retention-note">Auto Run history is stored on this device's ComicForge server. Recent operation notifications are session-only.</p>
   </div>
  </section>
 </div>}
 </>;
}
