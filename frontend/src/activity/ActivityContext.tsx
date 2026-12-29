import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { ActivityItem, ActivityMovedItem, ActivityStatus, AutoRunCounts } from "./activityTypes";
import { useAppContract, type JobStatus } from "../shared/appContract";
type Update = Partial<Pick<ActivityItem,"message"|"status"|"progress"|"detail"|"movedItems">>;
type Value = { activities:ActivityItem[]; refreshActivities:()=>Promise<void>; startActivity:(title:string,message:string)=>string; upsertActivity:(id:string,title:string,update:Update)=>void; updateActivity:(id:string,update:Update)=>void; finishActivity:(id:string,status:Extract<ActivityStatus,"success"|"error"|"cancelled">,message?:string,detail?:string,movedItems?:ActivityMovedItem[])=>void; dismissActivity:(id:string)=>void; clearCompleted:()=>void };
const Context=createContext<Value|null>(null);
const timestamp=(value?:string|null,fallback=Date.now())=>value?Date.parse(value)||fallback:fallback;
export function ActivityProvider({children}:{children:ReactNode}) {
 const { contract } = useAppContract();
 const [activities,setActivities]=useState<ActivityItem[]>([]);
 const refreshActivities=useCallback(async()=>{
  try {
   const response=await fetch("/api/jobs?limit=100");
   if(!response.ok) return;
   const payload=await response.json();
   const restored:ActivityItem[]=(payload.jobs??[]).map((job:any)=>{
    const total=Number(job.total_items??0);
    const counts:AutoRunCounts={
     saved:Number(job.saved_items??0),
     unchanged:Number(job.unchanged_items??0),
     unmatched:Number(job.unmatched_items??0),
     failed:Number(job.failed_item_count??job.failed_items??0),
     skipped:Number(job.skipped_items??0),
     pending:Number(job.pending_items??0),
     running:Number(job.running_items??0),
    };
    const active=contract.auto_run.active_job_statuses.includes(job.status as JobStatus);
    const processed=Math.max(0,total-counts.pending-counts.running);
    const terminal=contract.auto_run.terminal_job_statuses.includes(job.status as JobStatus);
    const status:ActivityStatus=active?"running":contract.auto_run.error_job_statuses.includes(job.status as JobStatus)||counts.failed>0?"error":terminal?"success":"running";
    const created=timestamp(job.started_at??job.created_at);
    const updated=timestamp(job.updated_at??job.finished_at??job.created_at,created);
    const finishedAt=job.finished_at?timestamp(job.finished_at):null;
    return {
     id:`auto-run-${job.id}`,
     jobId:String(job.id),
     title:"Auto Run",
     message:active?(job.status==="queued"?"Queued for processing":`Processed ${processed} of ${total} comics`):`Processed ${processed} of ${total} comics`,
     status,
     progress:total?Math.round(processed/total*100):null,
     startedAt:created,
     updatedAt:updated,
     finishedAt,
     totalItems:total,
     counts,
     detail:counts.failed?(`${counts.failed} failed`):job.error??undefined,
    };
   });
   setActivities(current=>{
    const sessionActivities=current.filter(item=>!item.id.startsWith("auto-run-"));
    return [...restored,...sessionActivities].sort((a,b)=>b.updatedAt-a.updatedAt);
   });
  } catch { /* Activity history is supplementary; Auto Run performs its own recovery. */ }
 },[contract]);
 useEffect(()=>{void refreshActivities();},[refreshActivities]);
 const startActivity=useCallback((title:string,message:string)=>{const id=`activity-${Date.now()}-${Math.random().toString(36).slice(2,8)}`;const now=Date.now();setActivities(v=>[{id,title,message,status:"running",progress:null,startedAt:now,updatedAt:now},...v]);return id;},[]);
 const upsertActivity=useCallback((id:string,title:string,update:Update)=>setActivities(v=>{
  const now=Date.now();const existing=v.find(a=>a.id===id);
  const item:ActivityItem={id,title,message:update.message??existing?.message??"Working",status:update.status??existing?.status??"running",progress:update.progress??existing?.progress??null,startedAt:existing?.startedAt??now,updatedAt:now,detail:update.detail};
  return [item,...v.filter(a=>a.id!==id)];
 }),[]);
 const updateActivity=useCallback((id:string,update:Update)=>setActivities(v=>v.map(a=>a.id===id&&a.status==="running"?{...a,...update,updatedAt:Date.now()}:a).sort((a,b)=>b.updatedAt-a.updatedAt)),[]);
 const finishActivity=useCallback((id:string,status:"success"|"error"|"cancelled",message?:string,detail?:string,movedItems?:ActivityMovedItem[])=>setActivities(v=>v.map(a=>a.id===id?{...a,status,progress:status==="success"?100:a.progress,message:message??a.message,detail,movedItems,updatedAt:Date.now(),finishedAt:Date.now()}:a).sort((a,b)=>b.updatedAt-a.updatedAt)),[]);
 const dismissActivity=useCallback((id:string)=>setActivities(v=>v.filter(a=>a.id!==id||a.status==="running"||a.id.startsWith("auto-run-"))),[]);
 const clearCompleted=useCallback(()=>setActivities(v=>v.filter(a=>a.status==="running"||a.id.startsWith("auto-run-"))),[]);
 const value=useMemo(()=>({activities,refreshActivities,startActivity,upsertActivity,updateActivity,finishActivity,dismissActivity,clearCompleted}),[activities,refreshActivities,startActivity,upsertActivity,updateActivity,finishActivity,dismissActivity,clearCompleted]);
 return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useActivity(){const value=useContext(Context);if(!value)throw new Error("useActivity must be used inside ActivityProvider");return value;}
