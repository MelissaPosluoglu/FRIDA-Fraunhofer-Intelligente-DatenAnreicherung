/** Medtech site definition */
export type MedtechSite = {
  id: number; // site ID
  name: string; // site name
  topic: string; // topic/category
  url: string; // main URL
  label: string;
  created_at?: string; // creation timestamp
  updated_at?: string; // update timestamp
};
