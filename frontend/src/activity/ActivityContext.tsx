import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { ActivityItem, ActivityStatus } from "./activityTypes";
type Update = Partial<Pick<ActivityItem,"message"|"status"|"progress"|"detail">>;
type Value = { activities:ActivityItem[]; refreshActivities:()=>Promise<void>; startActivity:(title:string,message:string)=>string; upsertActivity:(id:string,title:string,update:Update)=>void; updateActivity:(id:string,update:Update)=>void; finishActivity:(id:string,status:Extract<ActivityStatus,"success"|"error">,message?:string,detail?:string)=>void; dismissActivity:(id:string)=>void; clearCompleted:()=>void };
const Context=createContext<Value|null>(null);
export function ActivityProvider({children}:{children:ReactNode}) {
 const [activities,setActivities]=useState<ActivityItem[]>([]);
 const refreshActivities=useCallback(async()=>{
  try {
   const response=await fetch("/api/jobs?limit=20");
   if(!response.ok) return;
   const payload=await response.json();
   const restored:ActivityItem[]=(payload.jobs??[]).map((job:any)=>{
    const total=Number(job.total_items??0);
    const completed=Number(job.completed_items??0);
    const failed=Number(job.failed_items??0);
    const active=["queued","running","cancel_requested"].includes(job.status);
    const status:ActivityStatus=active?"running":["failed","completed_with_errors","cancelled"].includes(job.status)||failed>0?"error":"success";
    const created=Date.parse(job.started_at??job.created_at??"")||Date.now();
    const updated=Date.parse(job.updated_at??job.finished_at??job.created_at??"")||created;
    return {
     id:`auto-run-${job.id}`,
     title:"Auto Run",
     message:active?`Processing comics, ${completed+failed} of ${total} completed`:`Completed ${completed+failed} of ${total} comics`,
     status,
     progress:total?Math.round((completed+failed)/total*100):null,
     startedAt:created,
     updatedAt:updated,
     detail:failed?`${failed} failed`:job.error??undefined,
    };
   });
   setActivities(current=>{
    const merged=new Map(restored.map(item=>[item.id,item]));
    current.forEach(item=>merged.set(item.id,item));
    return [...merged.values()].sort((a,b)=>b.updatedAt-a.updatedAt);
   });
  } catch { /* Activity history is supplementary; Auto Run performs its own recovery. */ }
 },[]);
 useEffect(()=>{void refreshActivities();},[refreshActivities]);
 const startActivity=useCallback((title:string,message:string)=>{const id=`activity-${Date.now()}-${Math.random().toString(36).slice(2,8)}`;const now=Date.now();setActivities(v=>[{id,title,message,status:"running",progress:null,startedAt:now,updatedAt:now},...v]);return id;},[]);
 const upsertActivity=useCallback((id:string,title:string,update:Update)=>setActivities(v=>{
  const now=Date.now();const existing=v.find(a=>a.id===id);
  const item:ActivityItem={id,title,message:update.message??existing?.message??"Working",status:update.status??existing?.status??"running",progress:update.progress??existing?.progress??null,startedAt:existing?.startedAt??now,updatedAt:now,detail:update.detail};
  return [item,...v.filter(a=>a.id!==id)];
 }),[]);
 const updateActivity=useCallback((id:string,update:Update)=>setActivities(v=>v.map(a=>a.id===id&&a.status==="running"?{...a,...update,updatedAt:Date.now()}:a)),[]);
 const finishActivity=useCallback((id:string,status:"success"|"error",message?:string,detail?:string)=>setActivities(v=>v.map(a=>a.id===id?{...a,status,progress:status==="success"?100:a.progress,message:message??a.message,detail,updatedAt:Date.now()}:a)),[]);
 const dismissActivity=useCallback((id:string)=>setActivities(v=>v.filter(a=>a.id!==id||a.status==="running")),[]);
 const clearCompleted=useCallback(()=>setActivities(v=>v.filter(a=>a.status==="running")),[]);
 const value=useMemo(()=>({activities,refreshActivities,startActivity,upsertActivity,updateActivity,finishActivity,dismissActivity,clearCompleted}),[activities,refreshActivities,startActivity,upsertActivity,updateActivity,finishActivity,dismissActivity,clearCompleted]);
 return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useActivity(){const value=useContext(Context);if(!value)throw new Error("useActivity must be used inside ActivityProvider");return value;}
