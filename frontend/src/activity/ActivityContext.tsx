import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import type { ActivityItem, ActivityStatus } from "./activityTypes";
type Update = Partial<Pick<ActivityItem,"message"|"status"|"progress"|"detail">>;
type Value = { activities:ActivityItem[]; startActivity:(title:string,message:string)=>string; updateActivity:(id:string,update:Update)=>void; finishActivity:(id:string,status:Extract<ActivityStatus,"success"|"error">,message?:string,detail?:string)=>void; dismissActivity:(id:string)=>void; clearCompleted:()=>void };
const Context=createContext<Value|null>(null);
export function ActivityProvider({children}:{children:ReactNode}) {
 const [activities,setActivities]=useState<ActivityItem[]>([]);
 const startActivity=useCallback((title:string,message:string)=>{const id=`activity-${Date.now()}-${Math.random().toString(36).slice(2,8)}`;const now=Date.now();setActivities(v=>[{id,title,message,status:"running",progress:null,startedAt:now,updatedAt:now},...v]);return id;},[]);
 const updateActivity=useCallback((id:string,update:Update)=>setActivities(v=>v.map(a=>a.id===id&&a.status==="running"?{...a,...update,updatedAt:Date.now()}:a)),[]);
 const finishActivity=useCallback((id:string,status:"success"|"error",message?:string,detail?:string)=>setActivities(v=>v.map(a=>a.id===id?{...a,status,progress:status==="success"?100:a.progress,message:message??a.message,detail,updatedAt:Date.now()}:a)),[]);
 const dismissActivity=useCallback((id:string)=>setActivities(v=>v.filter(a=>a.id!==id||a.status==="running")),[]);
 const clearCompleted=useCallback(()=>setActivities(v=>v.filter(a=>a.status==="running")),[]);
 const value=useMemo(()=>({activities,startActivity,updateActivity,finishActivity,dismissActivity,clearCompleted}),[activities,startActivity,updateActivity,finishActivity,dismissActivity,clearCompleted]);
 return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useActivity(){const value=useContext(Context);if(!value)throw new Error("useActivity must be used inside ActivityProvider");return value;}
