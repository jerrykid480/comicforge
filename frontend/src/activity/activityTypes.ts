import type { JobItemStatus } from "../shared/appContract";
export type ActivityStatus = "running" | "success" | "error" | "cancelled";
export type AutoRunCounts = {
 saved:number;
 unchanged:number;
 unmatched:number;
 failed:number;
 skipped:number;
 pending:number;
 running:number;
};
export type AutoRunItem = {
 id:number;
 path:string;
 status:JobItemStatus;
 error?:string|null;
 result?:Record<string,unknown>|null;
};
export type ActivityMovedItem = { name:string; path:string; destination:string|null };
export type ActivityItem = {
 id:string;
 title:string;
 message:string;
 status:ActivityStatus;
 progress:number|null;
 startedAt:number;
 updatedAt:number;
 finishedAt?:number|null;
 detail?:string;
 jobId?:string;
 totalItems?:number;
 counts?:AutoRunCounts;
 movedItems?:ActivityMovedItem[];
};
