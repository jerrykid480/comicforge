import { useEffect, useState } from "react";
export type MetadataField = { field:string; label:string; xml_tag:string; group:string; control:string; multiline:boolean; editable:boolean; bulk_editable:boolean; read_only_extension?:boolean; options?:string[] };
export type MetadataFieldGroup = { name:string; bulk_title:string; fields:MetadataField[] };
export type MetadataFieldContract = { schema_version:string; fields:MetadataField[]; groups:MetadataFieldGroup[]; bulk_groups:{title:string; fields:MetadataField[]}[]; page_types:string[]; page_fields:{field:string; type:string; options?:string[]; minimum?:number; unique?:boolean}[]; options:Record<string,string[]> };
let request:Promise<MetadataFieldContract>|null=null;
function load():Promise<MetadataFieldContract>{
 if(!request) request=fetch("/api/comics/metadata-fields").then(async r=>{if(!r.ok)throw new Error("Unable to load metadata field definitions.");return r.json() as Promise<MetadataFieldContract>}).catch(e=>{request=null;throw e});
 return request;
}
export function useMetadataFieldContract(){
 const [contract,setContract]=useState<MetadataFieldContract|null>(null);
 const [error,setError]=useState<string|null>(null);
 useEffect(()=>{let active=true;load().then(v=>{if(active)setContract(v)},e=>{if(active)setError(e instanceof Error?e.message:"Unable to load metadata field definitions.")});return()=>{active=false}},[]);
 return {contract,error};
}
