export type ActivityStatus = "running" | "success" | "error";
export type ActivityItem = { id:string; title:string; message:string; status:ActivityStatus; progress:number|null; startedAt:number; updatedAt:number; detail?:string };
