import { useState } from "react";
import { createPortal } from "react-dom";
import ComicVineUsage from "./ComicVineUsage";
import { CheckCircle2, CircleAlert, Clock3, ChevronDown, ChevronRight, X } from "lucide-react";
import { MENU_OPTION_LIBRARY } from "../navigation/menuOptionLibrary";
import { createMenuActionRegistry, dispatchMenuAction } from "../navigation/menuActionRegistry";
import { useActivity } from "./ActivityContext";
import type { ActivityItem, AutoRunItem } from "./activityTypes";

const ActivityIcon = MENU_OPTION_LIBRARY["activity-center"].icon;

type JobSnapshot={job?:{options?:{dry_run?:boolean}};items:AutoRunItem[]};
const outcomeDetails=(item:AutoRunItem,dryRun:boolean)=>{
 const changed=item.status==="unchanged"&&dryRun&&item.result?.outcome==="changes";
 const status=changed?"changes":item.status;
 const labels:Record<string,string>={saved:"Saved",changes:"Changes",unchanged:"Unchanged",unmatched:"Unmatched",failed:"Failed",skipped:"Skipped",pending:"Queued",running:"Identifying"};
 return {label:labels[status]??status,className:status==="running"?"identifying":status==="pending"?"queued":status};
};
const formatDate=(timestamp:number)=>new Date(timestamp).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});
const formatDuration=(start:number,end:number)=>{const seconds=Math.max(0,Math.floor((end-start)/1000));if(seconds<60)return `${seconds}s`;const minutes=Math.floor(seconds/60);return minutes<60?`${minutes}m ${seconds%60}s`:`${Math.floor(minutes/60)}h ${minutes%60}m`;};
function Count({label,value,tone,status,active=false,onClick,disabled=false}:{label:string;value:number;tone?:string;status?:string;active?:boolean;onClick?:()=>void;disabled?:boolean}){
 const labelNode=status?<span className={`auto-run-file-status ${status}`}>{label}</span>:<span>{label}</span>;
 if(!onClick)return <div className={`activity-count ${tone??""}`}><strong>{value}</strong>{labelNode}</div>;
 return <button type="button" className={`activity-count activity-count-filter ${tone??""}`} onClick={onClick} aria-pressed={active} aria-label={`Filter Auto Run history by ${label} (${value})`} disabled={disabled}><strong>{value}</strong>{labelNode}</button>;
}
export default function ActivityCenter({redesigned=false}:{redesigned?:boolean}){
 const {activities,dismissActivity,clearCompleted,refreshActivities}=useActivity();
 const [open,setOpen]=useState(false);
 const [expandedJob,setExpandedJob]=useState<string|null>(null);
 const [jobFilter,setJobFilter]=useState<{jobId:string;status:string}|null>(null);
 const [expandedMove,setExpandedMove]=useState<string|null>(null);
 const [jobDetails,setJobDetails]=useState<Record<string,JobSnapshot>>({});
 const [loadingJobs,setLoadingJobs]=useState<Record<string,boolean>>({});
 const [jobErrors,setJobErrors]=useState<Record<string,string>>({});
 const [retryingItems,setRetryingItems]=useState<Record<string,boolean>>({});
 const menuActionRegistry=createMenuActionRegistry({ "open-activity-center":()=>{setOpen(true);void refreshActivities();} });
 const active=activities.filter(a=>a.status==="running");
 const autoRunHistory=activities.filter(a=>a.id.startsWith("auto-run-")&&a.status!=="running");
 const otherCompleted=activities.filter(a=>a.status!=="running"&&!a.id.startsWith("auto-run-"));
 const activeCount=activities.filter(a=>a.status==="running").length;
 const needsAttention=activities.filter(a=>a.status==="error").length;
 const latest=activities.filter(a=>a.status==="running").sort((a,b)=>b.updatedAt-a.updatedAt)[0];
 const operationLabel=latest?.title==="Identify"?latest.message:activeCount===1?latest?.title??"Activity":activeCount>1?`${activeCount} active operations`:"Activity";
 const fetchJobSnapshot=async(jobId:string):Promise<JobSnapshot>=>{
  const response=await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
  if(!response.ok)throw new Error("Unable to load job details.");
  return response.json();
 };
 const loadJob=async(jobId:string)=>{
  if((jobDetails[jobId]&&jobDetails[jobId].items.length>0)||loadingJobs[jobId])return;
  setLoadingJobs(v=>({...v,[jobId]:true}));
  try{const snapshot=await fetchJobSnapshot(jobId);setJobDetails(v=>({...v,[jobId]:snapshot}));}
  catch{setJobErrors(v=>({...v,[jobId]:"Unable to load this job's comic results. Expand the job to try again."}));}
  finally{setLoadingJobs(v=>({...v,[jobId]:false}));}
 };
 const retryJobItem=async(jobId:string,item:AutoRunItem)=>{
  const retryKey=`${jobId}:${item.id}`;
  if(item.status!=="failed"||retryingItems[retryKey])return;
  const name=item.path.split(/[\\/]/).pop()??item.path;
  if(!window.confirm(`Retry ${name}? ComicForge will inspect the current archive and use its current metadata as the new baseline. This avoids replaying an old save over newer archive contents.`))return;
  setRetryingItems(v=>({...v,[retryKey]:true}));
  setJobErrors(v=>({...v,[jobId]:""}));
  try{
   const response=await fetch(`/api/jobs/${encodeURIComponent(jobId)}/items/${item.id}/retry`,{method:"POST"});
   if(!response.ok){
    let message="The failed comic could not be queued for retry.";
    try{const payload=await response.json();if(typeof payload.detail==="string")message=payload.detail;}catch{}
    throw new Error(message);
   }
   setJobFilter(null);
   await refreshActivities();
   try{
    const snapshot=await fetchJobSnapshot(jobId);
    setJobDetails(v=>({...v,[jobId]:snapshot}));
   }catch{
    setJobErrors(v=>({...v,[jobId]:"Retry was queued, but the job details could not be refreshed."}));
   }
  }catch(reason){
   setJobErrors(v=>({...v,[jobId]:reason instanceof Error?reason.message:"The failed comic could not be queued for retry."}));
  }finally{
   setRetryingItems(v=>{const next={...v};delete next[retryKey];return next;});
  }
 };
 const toggleJob=(jobId?:string)=>{
  if(!jobId)return;
  if(expandedJob===jobId){setExpandedJob(null);setJobFilter(null);return;}
  setExpandedJob(jobId);setJobFilter(null);setJobErrors(v=>({...v,[jobId]:""}));void loadJob(jobId);
 };
 const filterJob=(jobId:string|undefined,status:string)=>{
  if(!jobId)return;
  const same=jobFilter?.jobId===jobId&&jobFilter.status===status;
  setExpandedJob(jobId);
  setJobFilter(same?null:{jobId,status});
  setJobErrors(v=>({...v,[jobId]:""}));
  void loadJob(jobId);
 };
 const renderMoveActivity=(a:ActivityItem)=>{
  const expanded=expandedMove===a.id;
  return <article className="activity-item activity-result success activity-job" key={a.id}>
   <button type="button" className="activity-job-toggle" onClick={()=>setExpandedMove(expanded?null:a.id)} aria-expanded={expanded}>
    <span className="activity-job-icon"><CheckCircle2 size={17}/></span>
    <span className="activity-job-main"><strong>{a.title}</strong><span>{a.message}</span><small>Finished {formatDate(a.finishedAt??a.updatedAt)} · {formatDuration(a.startedAt,a.finishedAt??a.updatedAt)}</small></span>
    <span className="activity-status-pill">Completed</span>
    {expanded?<ChevronDown size={17}/>:<ChevronRight size={17}/>}
   </button>
   {expanded&&<div className="activity-job-details">
    {(a.movedItems??[]).map((item,index)=><div className="activity-job-item" key={item.path+"-"+index}>
     <div><strong>{item.name}</strong><small>{item.path}</small>{item.destination&&<small>Destination: {item.destination}</small>}</div>
     <span className="activity-item-status saved">Moved</span>
    </div>)}
   </div>}
  </article>;
 };
 const renderAutoRun=(a:ActivityItem)=>{
  const counts=a.counts;
  const expanded=expandedJob===a.jobId;
  const snapshot=a.jobId?jobDetails[a.jobId]:undefined;
  const activeFilter=jobFilter&&jobFilter.jobId===a.jobId?jobFilter.status:null;
  const dryRun=Boolean(snapshot?.job?.options?.dry_run);
  const visibleItems=snapshot?.items.filter(item=>{
   if(!activeFilter)return true;
   if(activeFilter==="changes")return dryRun&&item.status==="unchanged"&&item.result?.outcome==="changes";
   if(activeFilter==="unchanged"&&dryRun)return item.status==="unchanged"&&item.result?.outcome!=="changes";
   return item.status===activeFilter;
  })??[];
  const displayCounts=counts?{
   ...counts,
   unchanged:dryRun&&snapshot?snapshot.items.filter(item=>item.status==="unchanged"&&item.result?.outcome!=="changes").length:counts.unchanged,
   changes:dryRun&&snapshot?snapshot.items.filter(item=>item.status==="unchanged"&&item.result?.outcome==="changes").length:0,
  }:undefined;
  const activeFilterLabel=activeFilter?({saved:"Saved",changes:"Changes",unchanged:"Unchanged",unmatched:"Unmatched",failed:"Failed",skipped:"Skipped"}[activeFilter]??activeFilter):"";
  const statusLabel=a.status==="running"?"In progress":a.status==="error"?"Needs attention":"Completed";
  return <article className={`activity-item activity-result ${a.status} activity-job`} key={a.id}>
   <button type="button" className="activity-job-toggle" onClick={()=>toggleJob(a.jobId)} aria-expanded={expanded}>
    <span className="activity-job-icon">{a.status==="success"?<CheckCircle2 size={17}/>:a.status==="error"?<CircleAlert size={17}/>:<Clock3 size={17}/>}</span>
    <span className="activity-job-main"><strong>{a.title}</strong><span>{a.message}</span><small>{formatDate(a.startedAt)}{a.finishedAt? ` · ${formatDuration(a.startedAt,a.finishedAt)}`:""}</small></span>
    <span className={`activity-status-pill ${a.status}`}>{statusLabel}</span>
    {expanded?<ChevronDown size={17}/>:<ChevronRight size={17}/>}
   </button>
   {counts&&<div className="activity-counts">
    <Count label="Saved" value={displayCounts?.saved??0} tone="success" status="saved" active={activeFilter==="saved"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"saved")}/>
    {dryRun&&snapshot&&<Count label="Changes" value={displayCounts?.changes??0} status="changes" active={activeFilter==="changes"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"changes")}/>}
    <Count label="Unchanged" value={displayCounts?.unchanged??0} status="unchanged" active={activeFilter==="unchanged"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"unchanged")}/>
    <Count label="Unmatched" value={displayCounts?.unmatched??0} status="unmatched" active={activeFilter==="unmatched"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"unmatched")}/>
    <Count label="Failed" value={displayCounts?.failed??0} tone="danger" status="failed" active={activeFilter==="failed"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"failed")}/>
    {(displayCounts?.skipped??0)>0&&<Count label="Skipped" value={displayCounts?.skipped??0} status="skipped" active={activeFilter==="skipped"} disabled={!a.jobId} onClick={()=>filterJob(a.jobId,"skipped")}/>}
    {a.status==="running"&&<Count label="Remaining" value={counts.pending+counts.running}/>}
   </div>}
   {a.detail&&<p className="activity-job-error">{a.detail}</p>}
   {expanded&&<div className="activity-job-details">
    {loadingJobs[a.jobId??""]&&<p className="muted">Loading comic results…</p>}
    {jobErrors[a.jobId??""]&&<p className="activity-job-error">{jobErrors[a.jobId??""]}</p>}
    {activeFilter&&<div className="activity-filter-state"><span>Showing {activeFilterLabel} comics</span><button type="button" className="secondary-button" onClick={()=>setJobFilter(null)}>Show all</button></div>}
    {snapshot&&visibleItems.length>0&&visibleItems.map(item=>{
     const outcome=outcomeDetails(item,dryRun);
     const name=item.path.split(/[\\/]/).pop()??item.path;
     const retryKey=a.jobId?`${a.jobId}:${item.id}`:"";
     const canRetry=item.status==="failed"&&a.status!=="running"&&Boolean(a.jobId);
     return <div className="activity-job-item" key={item.id}>
      <div><strong>{name}</strong><small>{item.path}</small>{item.error&&<small className="activity-job-error">{item.error}</small>}</div>
      <div className="activity-job-item-actions">
       <span className={`auto-run-file-status ${outcome.className}`}>{outcome.label}</span>
       {canRetry&&<button type="button" className="secondary-button activity-retry-button" aria-label={`Retry ${name}`} disabled={Boolean(retryingItems[retryKey])} onClick={()=>void retryJobItem(a.jobId!,item)}>{retryingItems[retryKey]?"Queuing...":"Retry"}</button>}
      </div>
     </div>;
    })}
    {snapshot&&visibleItems.length===0&&<p className="muted">{activeFilter?"No comics match this filter.":"No comic results available."}</p>}
   </div>}
  </article>;
 };
 return <>
 <button type="button" className={`activity-summary${activeCount?" is-running":""}`} onClick={()=>dispatchMenuAction(menuActionRegistry,MENU_OPTION_LIBRARY["activity-center"].actionId)} aria-label={`Open ${MENU_OPTION_LIBRARY["activity-center"].label}. ${activeCount?operationLabel:"No active operations"}`}>
  <ActivityIcon size={16}/><span>{activeCount?operationLabel:"Activity"}</span><strong>{activeCount?`${activeCount} running`:needsAttention?`${needsAttention} need attention`:"No active work"}</strong>{latest?.progress!==null&&latest?.progress!==undefined&&<span className="activity-summary-percent">{latest.progress}%</span>}
 </button>
 {open&&createPortal(<div className="modal-backdrop activity-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setOpen(false);}}>
  <section className="detail-modal activity-modal" role="dialog" aria-modal="true" aria-labelledby="activity-center-title">
   <header className="modal-header"><div><p className="eyebrow">COMICFORGE</p><h2 id="activity-center-title">Activity Center</h2><p className="modal-subtitle">A clear view of current work, recent results, and Auto Run history.</p></div><button className="icon-button" aria-label="Close Activity Center" onClick={()=>setOpen(false)}><X size={19}/></button></header>
   <div className="activity-list">
    <ComicVineUsage open={open} redesigned={redesigned}/>
    {active.length>0&&<><div className="activity-history-heading"><strong>Active operations</strong><span>{active.length} operations</span></div>{active.map(a=><article className="activity-item" key={a.id}>
     <div className="activity-item-heading"><span className="activity-running-icon"><Clock3 size={16}/></span><div><strong>{a.title}</strong>{a.message&&<p>{a.message}</p>}<small>Running for {formatDuration(a.startedAt,Date.now())}</small></div><b>Running</b></div>
     {a.progress!==null&&<><div className="activity-progress-meta"><span>Progress</span><strong>{Math.round(a.progress)}%</strong></div><div className="activity-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={a.progress}><span style={{width:a.progress+"%"}}/></div></>}
     {a.detail&&<p className="activity-detail">{a.detail}</p>}
    </article>)}</>}
    {autoRunHistory.length>0&&<><div className="activity-history-heading"><strong>Auto Run history</strong><span>Latest finished run</span></div>{autoRunHistory.map(renderAutoRun)}</>}
    {otherCompleted.length>0&&<><div className="activity-history-heading"><strong>Recent results</strong><button className="secondary-button" onClick={clearCompleted}>Clear notifications</button></div>{otherCompleted.map(a=>a.movedItems?.length?renderMoveActivity(a):<article className={`activity-item activity-result ${a.status}`} key={a.id}>
     <div className="activity-item-heading">{a.status==="success"?<CheckCircle2 size={17}/>:a.status==="cancelled"?<Clock3 size={17}/>:<CircleAlert size={17}/>}<div><strong>{a.title}</strong><p>{a.message}</p><small>Finished {formatDate(a.finishedAt??a.updatedAt)} · {formatDuration(a.startedAt,a.finishedAt??a.updatedAt)}</small>{a.detail&&<p className="activity-detail">{a.detail}</p>}</div><button className="icon-button" aria-label={`Dismiss ${a.title} notification`} onClick={()=>dismissActivity(a.id)}><X size={15}/></button></div>
    </article>)}</>}
    {activities.length===0&&<p className="muted activity-empty">No recent activity.</p>}
    <p className="activity-retention-note">Auto Run history is stored on this device's ComicForge server. Recent operation notifications are session-only.</p>
   </div>
  </section>
 </div>,document.body)}
 </>;
}
